"""Prüft die SHACL-Shapes der neuen Module an Testdaten und die Beispiele von CSP-O.

Voraussetzung ist die klassifizierte TBox aller Module (das oberste ist das Bewertungsmodul;
make reason erzeugt sie):

    robot merge --catalog catalog-v001.xml --input csp-o-assessment.ttl \
      reason --reasoner HermiT --axiom-generators SubClass --include-indirect true \
      --output build/csp-o-all-tbox-inferred.owl

Geprüft wird, mit denselben pyshacl-Einstellungen wie in build.sh:
1. tests/*-valid.ttl erfüllen alle Shapes.
2. In tests/*-invalid.ttl melden die Shapes genau die Knoten, die sie mit ex:violates nennen; Shapes
   mit Schweregrad Warnung melden die Knoten, die sie mit ex:warns nennen, als Warnung.
3. Jede Node Shape der neuen Module und des Resilienzmoduls wird von mindestens einem Testknoten
   ausgelöst. Jede Property Shape der neuen Module, die tests/test_shape_mutations.py nicht prüfen
   kann (Shape mit SPARQL-Ziel, zusammengesetzter Pfad, sh:or, qualifizierte Anzahl), wird von
   mindestens einem Testknoten ausgelöst, der diese Node Shape verletzen soll. Alle übrigen
   Bedingungen prüft der Mutationstest einzeln.
4. csp-o-examples.ttl erfüllt weiter alle Shapes, auch die neuen.

Aufruf: python3 tools/check_shapes.py [Pfad der klassifizierten TBox]
"""
import sys
from pathlib import Path

from pyshacl import validate
from rdflib import BNode, Graph, Namespace, URIRef
from rdflib.namespace import RDF

ROOT = Path(__file__).resolve().parent.parent
SH = Namespace("http://www.w3.org/ns/shacl#")
EX = Namespace("https://w3id.org/csp-o/test#")
NEW_SHAPES = ("csp-o-shapes-reference.ttl", "csp-o-shapes-provenance.ttl", "csp-o-shapes-statistics.ttl",
              "csp-o-shapes-assessment.ttl", "csp-o-shapes-hazard.ttl")
# Shapes aus CSP-O: Sie prüfen alle Daten mit. Die Abdeckung durch Testknoten gilt für die neuen
# Module und das Resilienzmodul (tests/resilience-*.ttl), nicht für den Kern.
CSPO_SHAPES = ("csp-o-shapes.ttl", "csp-o-resilience-shapes.ttl")
COVERED_SHAPES = NEW_SHAPES + ("csp-o-resilience-shapes.ttl",)
TESTS = ("reference", "provenance", "statistics", "assessment", "resilience", "hazard")


def load(*paths):
    g = Graph()
    for p in paths:
        g.parse(p)
    return g


def violations(data_files, shapes, tbox):
    """(Paare (Knoten, Node Shape), Paare (Knoten, Property Shape)) der Verstöße einer oder mehrerer
    Dateien."""
    files = data_files if isinstance(data_files, list) else [data_files]
    data = load(*files, ROOT / "csp-o-align.ttl")
    ont = Graph()
    ont += tbox
    for f in files:
        ont.parse(f)
    _, report, _ = validate(data, shacl_graph=shapes, ont_graph=ont, inference="rdfs",
                            advanced=True, allow_warnings=True)
    owner = {ps: ns for ns, ps in shapes.subject_objects(SH.property)}
    found, props, warned = set(), set(), set()
    for r in report.subjects(RDF.type, SH.ValidationResult):
        shape = report.value(r, SH.sourceShape)
        node = report.value(r, SH.focusNode)
        if (r, SH.resultSeverity, SH.Violation) not in report:
            warned.add((node, owner.get(shape, shape)))
            continue
        found.add((node, owner.get(shape, shape)))
        if shape in owner:
            props.add((node, shape))
    violations.warned = warned
    return found, props


def main():
    tbox_path = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "build/csp-o-all-tbox-inferred.owl"
    if not tbox_path.exists():
        sys.exit(f"{tbox_path} fehlt; erst die TBox klassifizieren (siehe Kopf dieses Skripts).")
    tbox = load(tbox_path)
    shapes = load(*(ROOT / f for f in CSPO_SHAPES + NEW_SHAPES))
    new_shapes = {s for f in COVERED_SHAPES for s in load(ROOT / f).subjects(RDF.type, SH.NodeShape)}
    short = lambda t: t.n3(shapes.namespace_manager) if not isinstance(t, BNode) else "[]"
    failures, covered, covered_props = [], set(), set()
    owner = {ps: ns for ns, ps in shapes.subject_objects(SH.property)}
    label = lambda ps: f"{short(owner[ps])} {short(shapes.value(ps, SH.path))}"

    for name in TESTS:
        valid, _ = violations(ROOT / f"tests/{name}-valid.ttl", shapes, tbox)
        failures += [f"{name}-valid: {short(n)} verletzt {short(s)}" for n, s in sorted(valid)]

        invalid_file = ROOT / f"tests/{name}-invalid.ttl"
        expected = {(n, s) for n, s in load(invalid_file).subject_objects(EX.violates)}
        found, props = violations(invalid_file, shapes, tbox)
        covered_props |= {ps for n, ps in props if (n, owner[ps]) in expected}
        failures += [f"{name}-invalid: {short(n)} sollte {short(s)} verletzen, tut es nicht"
                     for n, s in sorted(expected - found)]
        failures += [f"{name}-invalid: {short(n)} verletzt unerwartet {short(s)}"
                     for n, s in sorted(found - expected)]
        covered |= {s for _, s in expected & found}
        # Shapes mit sh:severity sh:Warning: ex:warns nennt, was sie melden müssen (als Warnung)
        expected_warn = {(n, s) for n, s in load(invalid_file).subject_objects(EX.warns)}
        failures += [f"{name}-invalid: {short(n)} sollte {short(s)} als Warnung melden, tut es nicht"
                     for n, s in sorted(expected_warn - violations.warned)]
        covered |= {s for _, s in expected_warn & violations.warned}

    failures += [f"Shape {short(s)} wird von keinem Testknoten ausgelöst" for s in sorted(new_shapes - covered)]
    # Property Shapes: aus den Dateien der Shapes gelesen, also als (Node Shape, Pfad) verglichen
    have = {label(ps) for ps in covered_props}
    def mutable(g, ns, ps):
        return ((g.value(ns, SH.targetClass) is not None or g.value(ns, SH.targetSubjectsOf) is not None)
                and isinstance(g.value(ps, SH.path), URIRef)
                and all(g.value(ps, k) is None for k in (SH["or"], SH.qualifiedValueShape, SH.sparql)))
    want = {f"{short(ns)} {short(path)}" for f in NEW_SHAPES for g in [load(ROOT / f)]
            for ns, ps in g.subject_objects(SH.property) for path in [g.value(ps, SH.path)]
            if not mutable(g, ns, ps)}
    res = load(ROOT / "csp-o-resilience-shapes.ttl")
    res_want = {f"{short(ns)} {short(res.value(ps, SH.path))}" for ns, ps in res.subject_objects(SH.property)}
    failures += [f"Property Shape {p} wird von keinem Testknoten ausgelöst" for p in sorted(want - have)]

    examples, _ = violations(ROOT / "csp-o-examples.ttl", shapes, tbox)
    failures += [f"csp-o-examples: {short(n)} verletzt {short(s)}" for n, s in sorted(examples)]
    # Die Resilienz-Beispiele bauen auf den Kernbeispielen auf (owl:imports), daher beide zusammen.
    resilience, _ = violations([ROOT / "csp-o-resilience-examples.ttl", ROOT / "csp-o-examples.ttl"], shapes, tbox)
    failures += [f"csp-o-resilience-examples: {short(n)} verletzt {short(s)}" for n, s in sorted(resilience)]

    print("\n".join(failures) if failures else
          f"ok: {len(new_shapes)} Node Shapes (neue Module, Resilienz) ausgelöst, dazu die {len(want)} Property "
          f"Shapes der neuen Module, die der Mutationstest nicht prüft; {len(res_want & have)} von "
          f"{len(res_want)} Property Shapes des Resilienzmoduls; gültige Testdaten und Beispiele (Kern, "
          f"Resilienz) ohne Verstoß")
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
