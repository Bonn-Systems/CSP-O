"""Prüft einen Datengraphen gegen CSP-O: Shapes und die OWL-Axiome, die bei Daten am ehesten brechen.

Für große Graphen (Fall A hat über eine Million Tripel) ist HermiT zu langsam. Geprüft wird darum:
1. funktionale Properties mit mehr als einem Wert an einem Subjekt (bei Objekt-Properties
   folgt daraus owl:sameAs der Werte, bei Daten-Properties mit verschiedenen Werten eine
   Inkonsistenz);
2. Literale mit anderem Datentyp als dem Wertebereich der Property (xsd:double gegen
   xsd:decimal ist in OWL 2 inkonsistent) und Literale an Objekt-Properties;
3. Einzeldinge in zwei disjunkten Klassen (paarweise und AllDisjointClasses, über die
   klassifizierte TBox); die Typen kommen aus den Daten und aus Domäne und Wertebereich der
   verwendeten Properties;
4. alle Shapes (CSP-O und neue Module), ohne RDFS-Inferenz (zu langsam für diese Größe), aber mit
   allen Oberklassen der Typen aus der TBox, damit SPARQL-Ziele auch Unterklassen treffen.

Aufruf: python3 tools/check_data.py <daten.nt|ttl> [klassifizierte TBox] [--no-shacl]
"""
import sys
from collections import Counter, defaultdict
from pathlib import Path

from pyshacl import validate
from rdflib import BNode, Graph, Literal, Namespace
from rdflib.collection import Collection
from rdflib.namespace import OWL, RDF, RDFS, XSD

ROOT = Path(__file__).resolve().parent.parent
SH = Namespace("http://www.w3.org/ns/shacl#")
SHAPES = ("csp-o-shapes.ttl", "csp-o-shapes-reference.ttl", "csp-o-shapes-provenance.ttl",
          "csp-o-shapes-statistics.ttl", "csp-o-shapes-assessment.ttl", "csp-o-resilience-shapes.ttl",
          "csp-o-shapes-hazard.ttl")


def short(g, t):
    return t.n3(g.namespace_manager) if not isinstance(t, BNode) else "[]"


def functional_findings(data, tbox):
    """[(Subjekt, Property, Werte)] für funktionale Properties mit mehr als einem Wert."""
    out = []
    for p in sorted(set(tbox.subjects(RDF.type, OWL.FunctionalProperty))):
        per = defaultdict(set)
        for s, o in data.subject_objects(p):
            per[s].add(o)
        out += [(s, p, v) for s, v in per.items() if len(v) > 1]
    return out


def datatype_findings(data, tbox):
    """[(Subjekt, Property, Datentyp, Wertebereich)] für Literale außerhalb des Wertebereichs."""
    ranges = {p: r for p, r in tbox.subject_objects(RDFS.range)
              if (p, RDF.type, OWL.DatatypeProperty) in tbox and str(r).startswith(str(XSD))}
    out = []
    for p, r in ranges.items():
        for s, o in data.subject_objects(p):
            if not isinstance(o, Literal):
                continue
            # RDF 1.1: ein Literal ohne Datentyp ist xsd:string, eines mit Sprache rdf:langString
            dt = o.datatype or (RDF.langString if o.language else XSD.string)
            if dt != r and not (r == XSD.decimal and dt == XSD.integer):
                out.append((s, p, dt, r))
    return out


def literal_object_findings(data, tbox):
    """[(Subjekt, Property)] für Literale an Objekt-Properties (in OWL 2 DL nicht zulässig)."""
    props = set(tbox.subjects(RDF.type, OWL.ObjectProperty))
    return [(s, p) for s, p, o in data if p in props and isinstance(o, Literal)]


def _disjointness(tbox):
    """(Paare disjunkter Klassen, Oberklassen-Funktion mit transitiver Hülle) aus der TBox."""
    pairs = set()
    for a, b in tbox.subject_objects(OWL.disjointWith):
        pairs.add(frozenset((a, b)))
    for node in tbox.subjects(RDF.type, OWL.AllDisjointClasses):
        members = list(Collection(tbox, tbox.value(node, OWL.members)))
        pairs |= {frozenset((a, b)) for i, a in enumerate(members) for b in members[i + 1:]}
    direct = defaultdict(set)
    for c, d in tbox.subject_objects(RDFS.subClassOf):
        if not isinstance(d, BNode):
            direct[c].add(d)
    # transitive Hülle: die klassifizierte TBox nennt nur die direkten Oberklassen
    sup = {}

    def ancestors(c):
        if c not in sup:
            sup[c] = set()
            out = set(direct.get(c, ()))
            for d in direct.get(c, ()):
                out |= ancestors(d)
            sup[c] = out
        return sup[c]
    return pairs, ancestors


def _union_members(tbox, c):
    """Die Klassen einer owl:unionOf-Klasse (leer, wenn c keine ist)."""
    if not isinstance(c, BNode):
        return []
    lst = tbox.value(c, OWL.unionOf)
    return [m for m in Collection(tbox, lst) if not isinstance(m, BNode)] if lst is not None else []


def _asserted_types(data, tbox):
    """Typen je Einzelding: aus den Daten und aus Domäne und Wertebereich (benannte Klassen)."""
    domain = defaultdict(set)
    for p, c in tbox.subject_objects(RDFS.domain):
        if not isinstance(c, BNode):
            domain[p].add(c)
    rng = defaultdict(set)
    for p, c in tbox.subject_objects(RDFS.range):
        if not isinstance(c, BNode) and (p, RDF.type, OWL.ObjectProperty) in tbox:
            rng[p].add(c)
    asserted = defaultdict(set)
    for s, p, o in data:
        if p == RDF.type:
            asserted[s].add(o)
        else:
            asserted[s] |= domain.get(p, set())
            if not isinstance(o, Literal):
                asserted[o] |= rng.get(p, set())
    return asserted


def disjoint_findings(data, tbox):
    """[(Einzelding, Klasse, Klasse)] für Einzeldinge in zwei disjunkten Klassen. Die Typen kommen
    aus den Daten und aus Domäne und Wertebereich der Properties, an denen das Einzelding steht
    (benannte Klassen; die Oberklassen aus der klassifizierten TBox)."""
    pairs, ancestors = _disjointness(tbox)
    out = []
    for s, ts in _asserted_types(data, tbox).items():
        types = set()
        for t in ts:
            types |= {t} | ancestors(t)
        out += [(s, *sorted(pair)) for pair in pairs if pair <= types]
    return out


def union_findings(data, tbox):
    """[(Einzelding, Property, Rolle)] für Domänen und Wertebereiche aus einer Vereinigung von
    Klassen (owl:unionOf), zu deren keiner das Einzelding gehören kann: Jede Klasse der Vereinigung
    ist disjunkt zu einem seiner Typen. Rolle ist "Domäne" oder "Wertebereich"."""
    pairs, ancestors = _disjointness(tbox)
    asserted = _asserted_types(data, tbox)
    unions = defaultdict(list)       # Property → [(Rolle, Klassen)]
    for p, c in tbox.subject_objects(RDFS.domain):
        if _union_members(tbox, c):
            unions[p].append(("Domäne", _union_members(tbox, c)))
    for p, c in tbox.subject_objects(RDFS.range):
        if _union_members(tbox, c):
            unions[p].append(("Wertebereich", _union_members(tbox, c)))

    def closure(c):
        return {c} | ancestors(c)

    def excluded(types, m):
        return any(frozenset((a, b)) in pairs for a in types for b in closure(m))
    out = set()
    for p, constraints in unions.items():
        for s, o in data.subject_objects(p):
            for role, members in constraints:
                x = s if role == "Domäne" else o
                if isinstance(x, Literal):
                    continue
                types = set()
                for t in asserted.get(x, ()):
                    types |= closure(t)
                if types and all(excluded(types, m) for m in members):
                    out.add((x, p, role))
    return sorted(out)


def functional(data, tbox, report):
    per = defaultdict(list)
    for s, p, v in functional_findings(data, tbox):
        per[p].append((s, v))
    for p, items in sorted(per.items()):
        s, v = items[0]
        report.append(f"funktional {short(tbox, p)}: {len(items)} Subjekte mit mehreren Werten, z. B. {s} → {len(v)} Werte")


def datatypes(data, tbox, report):
    wrong = Counter((short(tbox, p), short(tbox, r), short(tbox, dt)) for _, p, dt, r in datatype_findings(data, tbox))
    for (p, r, dt), n in wrong.most_common():
        report.append(f"Datentyp {p}: {n} Werte als {dt}, Wertebereich {r}")


def literal_objects(data, tbox, report):
    found = Counter(short(tbox, p) for _, p in literal_object_findings(data, tbox))
    for p, n in found.most_common():
        report.append(f"Literal an Objekt-Property {p}: {n}×")


def unions(data, tbox, report):
    found = Counter((short(tbox, p), role) for _, p, role in union_findings(data, tbox))
    for (p, role), n in found.most_common():
        report.append(f"{role} von {p} (Vereinigung): {n} Einzeldinge passen zu keiner ihrer Klassen")


def disjoint(data, tbox, report):
    found = Counter(tuple(short(tbox, c) for c in (a, b)) for _, a, b in disjoint_findings(data, tbox))
    for pair, n in found.most_common():
        report.append(f"disjunkt {pair[0]} / {pair[1]}: {n} Einzeldinge in beiden")


def with_supertypes(data, tbox):
    """Die Daten samt allen Oberklassen der Typen (aus der klassifizierten TBox). Ersetzt für große
    Graphen die RDFS-Inferenz, soweit SHACL sie braucht: SPARQL-Ziele und -Bedingungen, die nach
    einer Oberklasse fragen (etwa ?this a cspo:Flow), treffen dann auch Unterklassen."""
    direct = defaultdict(set)
    for c, d in tbox.subject_objects(RDFS.subClassOf):
        if not isinstance(d, BNode):
            direct[c].add(d)
    memo = {}

    def ancestors(c):
        if c not in memo:
            memo[c] = set()
            out = set(direct.get(c, ()))
            for d in direct.get(c, ()):
                out |= ancestors(d)
            memo[c] = out
        return memo[c]
    g = Graph()
    g += data
    for s, t in list(data.subject_objects(RDF.type)):
        for a in ancestors(t):
            g.add((s, RDF.type, a))
    return g


def shacl(data, tbox, report):
    shapes = Graph()
    for f in SHAPES:
        shapes.parse(ROOT / f)
    _, rep, _ = validate(with_supertypes(data, tbox), shacl_graph=shapes, ont_graph=tbox, inference="none",
                         advanced=True, allow_warnings=True)
    owner = {ps: ns for ns, ps in shapes.subject_objects(SH.property)}
    count, example = Counter(), {}
    for r in rep.subjects(RDF.type, SH.ValidationResult):
        sev = str(rep.value(r, SH.resultSeverity)).rsplit("#", 1)[-1]
        shape = rep.value(r, SH.sourceShape)
        path = rep.value(r, SH.resultPath)
        component = str(rep.value(r, SH.sourceConstraintComponent)).rsplit("#", 1)[-1]
        key = (sev, short(shapes, owner.get(shape, shape)), short(shapes, path) if path is not None else "", component)
        count[key] += 1
        example.setdefault(key, (rep.value(r, SH.focusNode), str(rep.value(r, SH.resultMessage))))
    for key, n in count.most_common():
        sev, shape, path, component = key
        node, msg = example[key]
        report.append(f"SHACL {sev} {shape} {path} {component}: {n}×, z. B. {node}: {msg}")


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    data = Graph()
    data.parse(args[0])
    tbox = Graph()
    tbox.parse(args[1] if len(args) > 1 else ROOT / "build/csp-o-all-tbox-inferred.owl")
    report = []
    for check in (functional, datatypes, literal_objects, disjoint, unions) + (() if "--no-shacl" in sys.argv else (shacl,)):
        n = len(report)
        check(data, tbox, report)
        print(f"{check.__name__}: {len(report) - n} Befunde", flush=True)
    print("\n".join(report))


if __name__ == "__main__":
    main()
