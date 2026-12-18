"""Wendet die CONSTRUCT-Regeln in rules/ auf einen Datengraphen an, in fester Reihenfolge.

- Jedes Einzelding, das eine Regel anlegt (ein Subjekt, das seinen rdf:type erst von der Regel
  bekommt), bekommt prov:wasGeneratedBy einen Lauf dieser Regel. Der Lauf ist eine
  cspo:DeductiveInference mit der Regeldatei als Label und dem Commit dieses Repos als Kommentar
  ("csp-o <commit>"), so wie shp:RuleRunShape es verlangt. Die IRI des Laufs hängt unter der
  owl:Ontology-IRI des Graphen.
- Die Regeln laufen in Oxigraph (pyoxigraph): Der Graph wird in einen Speicher kopiert, jede Regel
  läuft dort, und ihre Tripel gehen in Graph und Speicher, damit spätere Regeln lesen, was frühere
  abgeleitet haben. rdflib ist auf echten Daten zu langsam (Stunden statt einer Minute).
  engine="rdflib" läuft zum Vergleich; tests/test_rules.py verlangt dieselben Tripel.

Aufruf: python3 tools/apply_rules.py <ein.ttl|nt> <aus.ttl|nt>
"""
import subprocess
import sys
import time
from functools import lru_cache
from pathlib import Path

import pyoxigraph as ox
from rdflib import BNode, Graph, Literal, Namespace, URIRef
from rdflib.namespace import OWL, RDF, RDFS, XSD

ROOT = Path(__file__).resolve().parent.parent
PROV = Namespace("http://www.w3.org/ns/prov#")
CSPO = Namespace("https://w3id.org/csp-o#")
# Feste Reihenfolge: Spätere Regeln lesen, was frühere abgeleitet haben (die Expositionen lesen
# die Knotenklassen und die Kurzformen).
RULES = [ROOT / "rules" / name for name in (
    "node-roles.rq", "dependency-shortcuts.rq", "exposure.rq")]
ENGINES = ("oxigraph", "rdflib")


def repo_commit():
    """Kurzer Commit dieses Repos, '+changes', wenn rules/ oder diese Datei davon abweichen."""
    try:
        head = subprocess.run(["git", "-C", str(ROOT), "rev-parse", "--short", "HEAD"],
                              capture_output=True, text=True, check=True).stdout.strip()
        dirty = subprocess.run(["git", "-C", str(ROOT), "status", "--porcelain", "rules", "tools/apply_rules.py"],
                               capture_output=True, text=True, check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return None
    return head + ("+changes" if dirty else "")


@lru_cache(maxsize=1 << 20)
def to_ox(term):
    if isinstance(term, URIRef):
        return ox.NamedNode(str(term))
    if isinstance(term, BNode):
        return ox.BlankNode(str(term))
    if term.language:
        return ox.Literal(str(term), language=term.language)
    if term.datatype:
        return ox.Literal(str(term), datatype=ox.NamedNode(str(term.datatype)))
    return ox.Literal(str(term))


@lru_cache(maxsize=1 << 20)
def from_ox(term):
    """Ein Oxigraph-Term als rdflib-Term; xsd:string bleibt ein schlichtes Literal, wie rdflib es schreibt."""
    if isinstance(term, ox.NamedNode):
        return URIRef(term.value)
    if isinstance(term, ox.BlankNode):
        return BNode(term.value)
    if term.language:
        return Literal(term.value, lang=term.language)
    if term.datatype.value == str(XSD.string):
        return Literal(term.value)
    return Literal(term.value, datatype=URIRef(term.datatype.value))


class OxigraphCopy:
    """Der Graph in einem Oxigraph-Speicher; CONSTRUCT-Ergebnisse kommen als rdflib-Tripel zurück."""

    def __init__(self, triples):
        self.store = ox.Store()
        self.store.bulk_extend(self._quads(triples))

    def construct(self, query):
        return [(from_ox(t.subject), from_ox(t.predicate), from_ox(t.object)) for t in self.store.query(query)]

    def add(self, triples):
        self.store.extend(self._quads(triples))

    @staticmethod
    def _quads(triples):
        return (ox.Quad(to_ox(s), to_ox(p), to_ox(o), ox.DefaultGraph()) for s, p, o in triples)


def apply_rules(g, engine="oxigraph", timings=None, rules=None):
    """Fügt g die Tripel jeder Regel hinzu, Regel für Regel, mit Herkunft. Gibt g zurück.
    timings, wenn eine Liste, bekommt je Regel (Dateiname, abgeleitete Tripel, Sekunden)."""
    if engine not in ENGINES:
        raise ValueError(f"engine muss eine von {ENGINES} sein, nicht {engine!r}")
    onto = next(iter(g.subjects(RDF.type, OWL.Ontology)), None)
    base = str(onto) if onto is not None else "https://w3id.org/csp-o/data/rules"
    commit = repo_commit()
    copy = OxigraphCopy(g) if engine == "oxigraph" else None
    for rule in rules or RULES:
        rel = rule.relative_to(ROOT).as_posix()
        start = time.perf_counter()
        derived = copy.construct(rule.read_text()) if copy else list(g.query(rule.read_text()))
        created = {s for s, p, o in derived if p == RDF.type and (s, RDF.type, None) not in g}
        added = list(derived)
        if created:
            run = URIRef(f"{base}/derivation/rule/{rule.stem}")
            added += [(run, RDF.type, CSPO.DeductiveInference), (run, RDFS.label, Literal(rel))]
            if commit:
                added.append((run, RDFS.comment, Literal(f"csp-o {commit}")))
            added += [(s, PROV.wasGeneratedBy, run) for s in created]
        for t in added:
            g.add(t)
        if copy:
            copy.add(added)
        if timings is not None:
            timings.append((rule.name, len(derived), time.perf_counter() - start))
    return g


if __name__ == "__main__":
    src, dst = sys.argv[1:3]
    g = Graph().parse(src)
    before = len(g)
    timings = []
    apply_rules(g, timings=timings)
    Path(dst).parent.mkdir(parents=True, exist_ok=True)
    g.serialize(dst, format="nt" if dst.endswith(".nt") else "turtle", encoding="utf-8")
    for name, n, secs in timings:
        print(f"  {name}: {n} Tripel, {secs:.1f} s")
    print(f"{src}: {before} → {len(g)} Tripel ({dst})")
