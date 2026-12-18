"""Belegte Herkunft (Regel R5) und ihre Erklärung (explain-derivation.rq) an kleinen Fällen.

Paper, Abschnitt „Execution level“ und Tabelle der Regeln: Ein- und Ausgaben einer Transformation
ergeben nur potenzielle Herkunft. R5 bestätigt ein Paar aus Eingabe und Ausgabe auf einer von drei
Grundlagen: dokumentierte Zuordnung, dokumentierte vollständige Mischung oder einziger Eingang einer
Transformation, deren Eingänge als vollständig erklärt sind (cspo:inputsComplete). Geprüft wird:
- Ein einziger erfasster Eingang ohne Vollständigkeitsangabe bleibt potenziell (keine voreilige
  Bestätigung).
- Mit Vollständigkeitsangabe ist er belegt (cspo:SingleCompleteInput).
- Kommt unter derselben transformationID später ein zweiter Eingang hinzu, entfällt die Bestätigung
  beim nächsten Lauf (Rücknahme): R5 leitet aus den Daten neu ab, und mit zwei Eingängen trägt die
  Vollständigkeitsangabe keine Bestätigung mehr.
- Vollständige Mischung bestätigt alle Paare aus Ein- und Ausgaben, eine dokumentierte Zuordnung nur
  die genannten.
- R5 liefert genau die Paare, denen explain-derivation.rq eine Grundlage gibt, mit derselben
  Grundlage; beides in Oxigraph und rdflib.
- shp:TransformationShape nimmt die Vollständigkeitsangabe mit Endzeit an und meldet sie ohne
  Endzeit (abgeschlossen ist eine Transformation erst mit Endzeit).

Aufruf: python3 tests/test_genealogy.py   (Exit-Code 1 bei einem Fehler)
"""
import sys
from pathlib import Path

from pyshacl import validate
from rdflib import Graph, Namespace, URIRef

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
from apply_rules import OxigraphCopy, from_ox  # noqa: E402

CSPO = Namespace("https://w3id.org/csp-o#")
IND = ROOT / "indicators"
PREFIXES = """@prefix cspo: <https://w3id.org/csp-o#> . @prefix x: <https://w3id.org/csp-o/example#> .
@prefix xsd: <http://www.w3.org/2001/XMLSchema#> .
"""
# T1: ein erfasster Eingang A, noch offen; T2: zwei Eingänge, vollständig gemischt; T3: zwei Eingänge,
# Zuordnung nur für X ← A
OPEN = """
x:T1 a cspo:TransformationActivity ; cspo:hasMaterialInput x:A ; cspo:hasMaterialOutput x:X ;
    cspo:endTime "2026-09-08T12:00:00Z"^^xsd:dateTime .
x:T2 a cspo:TransformationActivity ; cspo:hasMaterialInput x:C , x:D ; cspo:hasMaterialOutput x:U , x:V .
x:MixT2 a cspo:InputOutputAssignment ; cspo:assignmentOfTransformation x:T2 ; cspo:assignmentBasis cspo:CompleteMixing .
x:T3 a cspo:TransformationActivity ; cspo:hasMaterialInput x:E , x:F ; cspo:hasMaterialOutput x:Y , x:Z .
x:AsgT3 a cspo:InputOutputAssignment ; cspo:assignmentOfTransformation x:T3 ;
    cspo:assignmentBasis cspo:DocumentedAssignment ; cspo:assignsInput x:E ; cspo:assignsOutput x:Y .
"""
COMPLETE = 'x:T1 cspo:inputsComplete true .\n'
LATE_SECOND_INPUT = 'x:T1 cspo:hasMaterialInput x:B .\n'   # später unter derselben transformationID gemeldet


def transformation_shape():
    """shp:TransformationShape aus csp-o-shapes.ttl samt Präfixerklärung."""
    full = Graph().parse(ROOT / "csp-o-shapes.ttl")
    shapes = Graph()
    for node in (URIRef("https://w3id.org/csp-o/shapes#TransformationShape"), URIRef("https://w3id.org/csp-o/shapes#")):
        for t in full.cbd(node):
            shapes.add(t)
    return shapes


def local(t):
    return None if t is None else str(t).rsplit("#", 1)[-1]


def run(data):
    """R5 und explain-derivation.rq in beiden Engines: (bestätigte Paare, Paare mit Grundlage)."""
    g = Graph()
    g.parse(data=PREFIXES + data, format="turtle")
    store = OxigraphCopy(g)
    r5 = (IND / "R5-confirmed-derivation.rq").read_text()
    rd = {(local(s), local(o)) for s, _, o in g.query(r5)}
    ox = {(local(s), local(o)) for s, _, o in store.construct(r5)}
    if rd != ox:
        raise AssertionError(f"R5: Oxigraph {sorted(ox)} ≠ rdflib {sorted(rd)}")
    q = (IND / "explain-derivation.rq").read_text()
    rd_rows = {(local(r.transformation), local(r.input), local(r.output), local(r.basis)) for r in g.query(q)}
    res = store.store.query(q)
    ox_rows = {tuple(local(from_ox(s[v])) if s[v] is not None else None
                     for v in ("transformation", "input", "output", "basis")) for s in res}
    if rd_rows != ox_rows:
        raise AssertionError(f"explain-derivation: Oxigraph {sorted(ox_rows, key=str)} ≠ rdflib {sorted(rd_rows, key=str)}")
    return rd, rd_rows


def run_test():
    failures = []

    def expect(cond, msg):
        if not cond:
            failures.append(msg)

    try:
        cases = {
            "offen": (OPEN, {("U", "C"), ("U", "D"), ("V", "C"), ("V", "D"), ("Y", "E")}),
            "vollständig": (OPEN + COMPLETE, {("X", "A"), ("U", "C"), ("U", "D"), ("V", "C"), ("V", "D"), ("Y", "E")}),
            "zweiter Eingang später": (OPEN + COMPLETE + LATE_SECOND_INPUT,
                                       {("U", "C"), ("U", "D"), ("V", "C"), ("V", "D"), ("Y", "E")}),
        }
        for name, (data, expected) in cases.items():
            confirmed, rows = run(data)
            expect(confirmed == expected, f"R5 ({name}): erwartet {sorted(expected)}, bekommen {sorted(confirmed)}")
            with_basis = {(o, i) for _, i, o, b in rows if b is not None}
            expect(with_basis == confirmed,
                   f"R5 und explain-derivation ({name}): bestätigt {sorted(confirmed)}, mit Grundlage {sorted(with_basis)}")
        _, rows = run(OPEN + COMPLETE)
        basis = {(t, i, o): b for t, i, o, b in rows}
        expect(basis[("T1", "A", "X")] == "SingleCompleteInput", f"T1: einziger Eingang, vollständig; bekommen {basis}")
        expect(basis[("T2", "C", "U")] == "CompleteMixing", f"T2: vollständige Mischung; bekommen {basis}")
        expect(basis[("T3", "E", "Y")] == "DocumentedAssignment" and basis[("T3", "F", "Y")] is None
               and basis[("T3", "E", "Z")] is None,
               f"T3: nur das zugeordnete Paar belegt, der Rest potenziell; bekommen {basis}")
        _, rows = run(OPEN)
        expect({b for t, i, o, b in rows if t == "T1"} == {None},
               f"T1 offen: einziger erfasster Eingang ohne Vollständigkeitsangabe nur potenziell; bekommen {rows}")

        # Shape: Vollständigkeit nur mit Endzeit
        shapes = transformation_shape()
        g = Graph()
        g.parse(data=PREFIXES + OPEN + COMPLETE, format="turtle")
        conforms, _, text = validate(g, shacl_graph=shapes, advanced=True)
        expect(conforms, f"TransformationShape: Vollständigkeit mit Endzeit gemeldet: {text[:300]}")
        g.remove((URIRef("https://w3id.org/csp-o/example#T1"), CSPO.endTime, None))
        conforms, report, _ = validate(g, shacl_graph=shapes, advanced=True)
        focus = {local(f) for f in report.objects(None, URIRef("http://www.w3.org/ns/shacl#focusNode"))}
        expect(not conforms and focus == {"T1"},
               f"TransformationShape: Vollständigkeit ohne Endzeit soll genau T1 melden, meldet {sorted(focus)}")
    except AssertionError as e:
        failures.append(str(e))
    return failures


if __name__ == "__main__":
    failures = run_test()
    for f in failures:
        print("FEHLER", f)
    print("ok: R5 und explain-derivation wie im Paper, beide Engines gleich" if not failures else f"{len(failures)} Fehler")
    sys.exit(1 if failures else 0)
