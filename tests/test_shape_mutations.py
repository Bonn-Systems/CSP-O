"""Mutationstest der Shapes der neuen Module: Meldet jede Bedingung einen Fehler, der genau sie verletzt?

tools/check_shapes.py prüft, dass jede Node Shape von einem Testknoten ausgelöst wird. Das sagt
nichts über die einzelnen Bedingungen einer Shape (Review vom 11.11.2026: etwa 60 Bedingungen ohne
Fehlerfall). Dieser Test baut die Fehlerfälle selbst:
- Für jede Property Shape mit einfachem Pfad und jede ihrer Bedingungen nimmt er ein gültiges
  Einzelding der Zielklasse aus tests/*-valid.ttl, kopiert es unter neuer IRI und baut genau einen
  Fehler ein (Wert entfernen, einen Wert zu viel, falscher Datentyp, Literal statt IRI, Wert außerhalb
  der Werteliste oder des Wertebereichs, Wert nicht kleiner, Muster verfehlt, fremde Klasse).
- Alle Kopien werden in einem Lauf geprüft, mit denselben Einstellungen wie tools/check_shapes.py
  (RDFS-Inferenz über die klassifizierte TBox). Jede Kopie muss von ihrer Property Shape gemeldet
  werden; sonst prüft die Bedingung nichts („überlebt“).
Nicht automatisch: Bedingungen mit zusammengesetztem Pfad, sh:or, qualifizierte Anzahlen, SPARQL-
Bedingungen und Shapes mit SPARQL-Ziel. Sie zählt der Test als „übersprungen“; ihre Fehlerfälle
stehen von Hand in tests/*-invalid.ttl.

Mit --kern dasselbe für die Shapes von Kern und Resilienzmodul (csp-o-shapes.ttl,
csp-o-resilience-shapes.ttl). Unterschiede:
- Die gültigen Einzeldinge kommen aus csp-o-examples.ttl, csp-o-resilience-examples.ttl und
  tests/resilience-valid.ttl; für den Kern gibt es keine tests/*-valid.ttl.
- Ein Einzelding darf ein leerer Knoten sein (Mengenangaben stehen in den Beispielen als [ ]); die
  Kopie bekommt eine IRI. Unterklassen kommen auch aus den Beispielen (ex:Ripening ⊑
  cspo:ConditioningActivity).
- Gezählt werden auch die Bedingungen der Node Shapes selbst (SPARQL, sh:xone), die der Test nicht
  mutieren kann; sie prüft tests/test_fehlerklassen.py an Fehlerfällen.
- Überlebende sind Befunde an den Shapes. Die bekannten stehen mit Grund in KERN_KNOWN und werden bei
  jedem Lauf genannt; Exit-Code 1 nur bei neuen Überlebenden oder Bedingungen ohne Einzelding.

Aufruf: python3 tests/test_shape_mutations.py [klassifizierte TBox] [--kern]   (Exit-Code 1, wenn
eine Bedingung überlebt oder kein gültiges Einzelding hat)
"""
import datetime
import sys
from collections import Counter
from decimal import Decimal
from pathlib import Path

from pyshacl import validate
from rdflib import BNode, Graph, Literal, Namespace, URIRef
from rdflib.collection import Collection
from rdflib.namespace import RDF, RDFS, XSD

ROOT = Path(__file__).resolve().parent.parent
SH = Namespace("http://www.w3.org/ns/shacl#")
MUT = Namespace("https://w3id.org/csp-o/test/mutation#")
NEW_SHAPES = ("csp-o-shapes-reference.ttl", "csp-o-shapes-provenance.ttl", "csp-o-shapes-statistics.ttl",
              "csp-o-shapes-assessment.ttl", "csp-o-shapes-hazard.ttl")
ALL_SHAPES = ("csp-o-shapes.ttl", "csp-o-resilience-shapes.ttl") + NEW_SHAPES
VALID = [ROOT / f"tests/{n}-valid.ttl" for n in ("reference", "provenance", "statistics", "assessment",
                                                  "resilience", "hazard")]
CONSTRAINTS = (SH.minCount, SH.maxCount, SH.datatype, SH.nodeKind, SH["in"], SH.minInclusive,
               SH.maxInclusive, SH.minExclusive, SH.maxExclusive, SH.lessThan, SH.pattern, SH["class"],
               SH.hasValue, SH.disjoint)
SKIPPED = (SH["or"], SH.qualifiedValueShape, SH.sparql)
KERN_SHAPES = ("csp-o-shapes.ttl", "csp-o-resilience-shapes.ttl")
KERN_VALID = [ROOT / "csp-o-examples.ttl", ROOT / "csp-o-resilience-examples.ttl", ROOT / "tests/resilience-valid.ttl"]
# Überlebende Bedingungen der Shapes von Kern und Resilienz: Befunde, die die Shapes selbst betreffen
# (Shape-Dateien hier nicht geändert). Steht eine hier, die gemeldet wird, nennt der Test das.
KERN_KNOWN = {
    "shp:DisruptionImpactShape cspo:impactOf sh:class":
        "cspo:impactOf hat den Wertebereich cspo:DisruptiveEvent; unter RDFS-Inferenz wird jedes Ziel zum "
        "Störereignis, sh:class ist immer erfüllt (wie in csp-o-shapes-reference.ttl beschrieben). Zeigt die "
        "Angabe auf etwas Disjunktes (etwa einen Knoten, eine Informationsentität), erkennt das OWL.",
}


def load(*paths):
    g = Graph()
    for p in paths:
        g.parse(p)
    return g


def shift(v, delta):
    """Ein Zahlenliteral um delta verschoben, im selben Datentyp."""
    n = Decimal(str(v)) + delta
    return Literal(int(n) if v.datatype in (XSD.integer, XSD.int, XSD.long, XSD.nonNegativeInteger) else n,
                   datatype=v.datatype)


def other(v, i):
    """Ein anderes gültiges Literal im Datentyp von v (das i-te)."""
    py = v.toPython()
    if isinstance(py, bool):
        return Literal(not py) if i == 1 else Literal(f"{v}-{i}")
    if isinstance(py, (int, float, Decimal)):
        return shift(v, i)
    if isinstance(py, datetime.datetime):
        return Literal((py + datetime.timedelta(days=i)).isoformat(), datatype=v.datatype)
    return Literal(f"{v} ({i})", lang=v.language, datatype=v.datatype)


def mutate(clone, p, kind, arg, shapes, ps, data):
    """Die Tripel, die die Kopie statt ihrer Werte für p bekommt, oder None, wenn der Fall nicht
    gebaut werden kann."""
    values = list(data.objects(clone, p))
    if kind == SH.minCount or kind == SH.hasValue:
        return []
    if kind == SH.maxCount:
        k = int(arg) + 1
        if values and isinstance(values[0], Literal):
            extra = [other(values[0], i + 1) for i in range(k)]
        elif shapes.value(ps, SH.datatype) is not None:
            extra = [Literal(str(i + 1), datatype=shapes.value(ps, SH.datatype)) for i in range(k)]
        else:
            extra = [MUT[f"extra{i}"] for i in range(k)]
        return values + extra
    if kind == SH.datatype:
        return [MUT.keinLiteral] if arg == XSD.string else [Literal("kein Wert")]
    if kind == SH.nodeKind:
        return [Literal("kein Ding")] if arg in (SH.IRI, SH.BlankNodeOrIRI) else [MUT.einDing]
    if kind == SH["in"]:
        allowed = list(Collection(shapes, arg))
        return [Literal("nicht in der Liste")] if allowed and isinstance(allowed[0], Literal) else [MUT.nichtInDerListe]
    if kind in (SH.minInclusive, SH.minExclusive):
        return [shift(arg, -1 if kind == SH.minInclusive else 0)]
    if kind in (SH.maxInclusive, SH.maxExclusive):
        return [shift(arg, 1 if kind == SH.maxInclusive else 0)]
    if kind == SH.pattern:
        return [Literal("!!! kein Muster")]
    if kind == SH["class"]:
        return [MUT.fremd]
    if kind in (SH.lessThan, SH.disjoint):
        others = list(data.objects(clone, arg))
        return others[:1] if others else None
    return None


def main():
    args = [a for a in sys.argv[1:] if a != "--kern"]
    kern = len(args) < len(sys.argv) - 1
    tbox_path = Path(args[0]) if args else ROOT / "build/csp-o-all-tbox-inferred.owl"
    tbox = load(tbox_path)
    shapes = load(*(ROOT / f for f in ALL_SHAPES))
    own_files, valid_files = (KERN_SHAPES, KERN_VALID) if kern else (NEW_SHAPES, VALID)
    # Node Shapes der neuen Module; ihre Property Shapes aus demselben Graphen wie für die Prüfung,
    # sonst haben die anonymen Property Shapes andere IDs als in den Meldungen
    own = {ns for f in own_files for ns in load(ROOT / f).subjects(RDF.type, SH.NodeShape)}
    mine = shapes
    valid = load(*valid_files, ROOT / "csp-o-align.ttl")
    classes = tbox + valid if kern else tbox
    subclasses = lambda c: set(classes.transitive_subjects(RDFS.subClassOf, c)) | {c}
    short = lambda t: t.n3(shapes.namespace_manager) if not isinstance(t, BNode) else "[]"
    if kern:
        # leere Knoten zulassen, IRIs zuerst; leere Knoten nach der Kante, die auf sie zeigt (ihre IDs
        # wechseln von Lauf zu Lauf)
        named = lambda s: min(f"{a} {p}" for a, p in valid.subject_predicates(s)) if isinstance(s, BNode) else str(s)
        order = lambda found: sorted(found, key=lambda s: (isinstance(s, BNode), named(s)))
        usable = lambda s: isinstance(s, (URIRef, BNode))
    else:
        order, usable = sorted, lambda s: isinstance(s, URIRef)

    data = Graph()
    data += valid
    data.add((MUT.fremd, RDF.type, MUT.FremdeKlasse))
    cases, skipped, missing = [], Counter(), []
    n = 0
    for ns in sorted(own):
        if kern:
            for kind, what in ((SH.sparql, "SPARQL-Bedingung"), (SH.xone, "sh:xone"), (SH["or"], "sh:or"),
                               (SH["and"], "sh:and"), (SH["not"], "sh:not")):
                count = sum(1 for _ in mine.objects(ns, kind))
                if count:
                    skipped[f"{what} der Node Shape"] += count
        if mine.value(ns, SH.targetClass) is not None:
            seeds = order({s for c in mine.objects(ns, SH.targetClass) for k in subclasses(c)
                           for s in valid.subjects(RDF.type, k) if usable(s)})
        elif mine.value(ns, SH.targetSubjectsOf) is not None:
            seeds = order({s for p in mine.objects(ns, SH.targetSubjectsOf) for s in valid.subjects(p, None)
                           if usable(s)})
        else:
            skipped["Shape mit SPARQL-Ziel"] += 1
            continue
        for ps in mine.objects(ns, SH.property):
            p = mine.value(ps, SH.path)
            for kind in SKIPPED:
                if mine.value(ps, kind) is not None:
                    skipped[short(kind)] += 1
            if isinstance(p, BNode):
                skipped["zusammengesetzter Pfad"] += sum(1 for k in CONSTRAINTS if mine.value(ps, k) is not None)
                continue
            for kind in CONSTRAINTS:
                arg = mine.value(ps, kind)
                if arg is None:
                    continue
                label = f"{short(ns)} {short(p)} {short(kind)}"
                # ein gültiges Einzelding, das p hat, sonst irgendeins (für Bedingungen ohne Wert)
                with_p = [s for s in seeds if (s, p, None) in valid
                          and (kind not in (SH.lessThan, SH.disjoint) or (s, arg, None) in valid)]
                seed = (with_p or seeds or [None])[0]
                if seed is None or (kind in (SH.minCount, SH.hasValue, SH.lessThan, SH.disjoint) and not with_p):
                    missing.append(label)
                    continue
                n += 1
                clone = MUT[f"m{n}"]
                for pp, o in valid.predicate_objects(seed):
                    data.add((clone, pp, o))
                new = mutate(clone, p, kind, arg, shapes, ps, data)
                if new is None:
                    missing.append(label)
                    continue
                data.remove((clone, p, None))
                for o in new:
                    data.add((clone, p, o))
                cases.append((clone, ps, label))

    ont = Graph()
    ont += tbox
    ont += data
    _, report, _ = validate(data, shacl_graph=shapes, ont_graph=ont, inference="rdfs", advanced=True,
                            allow_warnings=True)
    hit = {(report.value(r, SH.focusNode), report.value(r, SH.sourceShape))
           for r in report.subjects(RDF.type, SH.ValidationResult)}
    survivors = [label for clone, ps, label in cases if (clone, ps) not in hit]
    for label in survivors:
        print("ÜBERLEBT", label, *([f"(bekannt: {KERN_KNOWN[label]})"] if kern and label in KERN_KNOWN else []))
    for label in missing:
        print("KEIN FALL", label)
    print(f"{len(cases) - len(survivors)} von {len(cases)} Mutationen gemeldet; übersprungen: {dict(skipped)}")
    if kern:
        new = [s for s in survivors if s not in KERN_KNOWN]
        for label in sorted(set(KERN_KNOWN) - set(survivors)):
            print("Hinweis: bekannter Überlebender wird jetzt gemeldet oder fehlt, KERN_KNOWN nachführen:", label)
        print(f"Kern und Resilienz: {len(cases)} Bedingungen mit Mutation, {len(survivors)} überleben "
              f"({len(survivors) - len(new)} bekannt), {len(missing)} ohne gültiges Einzelding; nicht mutierbar: "
              f"{sum(skipped.values())} ({', '.join(f'{k} {v}' for k, v in sorted(skipped.items()))})")
        sys.exit(1 if new or missing else 0)
    if not survivors and not missing:
        print("ok: jede Bedingung der Shapes der neuen Module meldet ihren Fehler")
    sys.exit(1 if survivors or missing else 0)


if __name__ == "__main__":
    main()
