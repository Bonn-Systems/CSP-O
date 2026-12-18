"""Gegenproben zu R2 und R5 über aufeinanderfolgende Datenstände.

R2 und R5 werden aus dem jeweiligen Datenstand neu abgeleitet, nicht fortgeschrieben. Der Test prüft
an kleinen Graphen, was das für vorläufige Aussagen heißt, die eine Nachmeldung widerlegt oder besser
belegt, und ob Regel und Erklärung dabei übereinstimmen:
- A, Ende nachgemeldet: Ein Abschnitt auf der betroffenen Relation beginnt am 11.09. um 20:00, sein Ende
  ist zunächst unbekannt; die Wirkung beginnt am 12.09. um 00:00. Stand 1: möglicher Treffer, R2 markiert
  Abschnitt, Charge und beide Folgechargen, die Erklärung nennt die Überlappung „possible“. Stand 2: Das
  Ende wird mit 11.09., 23:00 gemeldet; R2 markiert nichts mehr, auch keine Folgecharge, und die Erklärung
  gibt keine Zeile.
- B, zweiter Pfad: Dieselbe Charge lagert zudem während der Wirkung an einem Knoten, auf den dasselbe
  Ereignis wirkt (dokumentierte Überlappung). Nach der Nachmeldung aus A bleibt das Paar aus Folgecharge
  und Ereignis erhalten; die Erklärung nennt dann nur noch die Lagerung, in Stand 1 beide Pfade.
- Je Stand ist die Menge der von R2 markierten Güter gleich der Menge der Güter, für die die
  Erklärungsabfrage ohne die Bindung an cspo:exposedTo mindestens einen Pfad liefert. So leitet die
  Erklärung unabhängig von R2 ab und muss trotzdem dieselben Güter treffen; ebenso für alle Chargen
  der Beispiele.
- C, R5 nach Nachmeldung: Eine Transformation mit vollständig erklärten Eingängen hat zunächst nur den
  Eingang A und die Ausgaben X und Y; für X ← A liegt zusätzlich eine dokumentierte Zuordnung vor.
  Stand 1: X ← A (Zuordnung) und Y ← A (einziger Eingang) belegt. Stand 2: Eingang B wird nachgemeldet;
  die Grundlage „einziger vollständiger Eingang“ entfällt, X ← A bleibt über die Zuordnung belegt, alles
  andere ist potenziell.
- D, zeitlich unvereinbarer Pfad: Der erste Schritt ist zeitlich möglich, der folgende endet laut Daten,
  bevor der erste begann, der seinen Eingang erzeugt. Die Validierung weist den Graphen zurück
  (shp:TransformationShape meldet genau diesen Schritt); R2 und die Erklärung prüfen die Zeit nur am
  ersten Schritt und setzen für die folgenden validierte Daten voraus, wie der Test ebenfalls festhält.
- E, Beutelcharge: Vollständig erklärte Eingänge meinen alle Materialeingänge (cspo:inputsComplete).
  Geht beim Verpacken außer dem Röstkaffee eine eigens erfasste Beutelcharge ein, belegt der einzige
  Eingang nichts mehr; die Packungen stammen nur potenziell aus dem Röstkaffee, wie bei einem EPCIS-
  Transformationsereignis mit gemeinsamer transformationID. Eine dokumentierte Zuordnung Röstkaffee →
  Packungen bestätigt das Paar. R2 markiert die Packungen in beiden Fällen (potenzielle Herkunft genügt).
Alle Abfragen laufen in Oxigraph und rdflib; beide müssen dasselbe ergeben.

Aufruf: python3 tests/test_datenstaende.py   (Exit-Code 1 bei einem Fehler)
"""
import sys
from pathlib import Path

from pyshacl import validate
from rdflib import Graph, Namespace, URIRef

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "tests"))
from apply_rules import OxigraphCopy  # noqa: E402
from test_genealogy import run as r5_run, transformation_shape  # noqa: E402
from test_indicators import graph as example_graph, local, rows, with_rules  # noqa: E402

CSPO = Namespace("https://w3id.org/csp-o#")
IND = ROOT / "indicators"
RDF_TYPE = "http://www.w3.org/1999/02/22-rdf-syntax-ns#type"
PREFIXES = """@prefix cspo: <https://w3id.org/csp-o#> . @prefix x: <https://w3id.org/csp-o/example#> .
@prefix xsd: <http://www.w3.org/2001/XMLSchema#> .
"""
TARGET = "VALUES ?target { ex:LotRCPack }"
ANCHOR = "  ?target cspo:exposedTo ?event .\n"
GOODS = ("LotA", "LotB", "LotC")
ACTIVITIES = {"LegA", "StoreB", "T1", "T2"}

BASE = """
x:E a cspo:InfrastructureClosure .
x:I a cspo:Outage ; cspo:impactOf x:E ; cspo:impactOn x:La ;
    cspo:validFrom "2026-09-12T00:00:00+02:00"^^xsd:dateTime ; cspo:validUntil "2026-09-15T00:00:00+02:00"^^xsd:dateTime .
x:LegA a cspo:TransportLeg ; cspo:executesLane x:La ; cspo:transportsGoods x:LotA ;
    cspo:startTime "2026-09-11T20:00:00+02:00"^^xsd:dateTime .
x:T1 a cspo:TransformationActivity ; cspo:hasMaterialInput x:LotA ; cspo:hasMaterialOutput x:LotB ;
    cspo:startTime "2026-09-14T06:00:00+02:00"^^xsd:dateTime ; cspo:endTime "2026-09-14T22:00:00+02:00"^^xsd:dateTime .
x:T2 a cspo:TransformationActivity ; cspo:hasMaterialInput x:LotB ; cspo:hasMaterialOutput x:LotC ;
    cspo:startTime "2026-09-15T06:00:00+02:00"^^xsd:dateTime ; cspo:endTime "2026-09-15T20:00:00+02:00"^^xsd:dateTime .
"""
END_REPORTED = 'x:LegA cspo:endTime "2026-09-11T23:00:00+02:00"^^xsd:dateTime .\n'
SECOND_PATH = """
x:I2 a cspo:Outage ; cspo:impactOf x:E ; cspo:impactOn x:Nb ;
    cspo:validFrom "2026-09-12T00:00:00+02:00"^^xsd:dateTime ; cspo:validUntil "2026-09-15T00:00:00+02:00"^^xsd:dateTime .
x:StoreB a cspo:StorageActivity ; cspo:executesNode x:Nb ; cspo:stores x:LotA ;
    cspo:startTime "2026-09-12T02:00:00+02:00"^^xsd:dateTime ; cspo:endTime "2026-09-13T10:00:00+02:00"^^xsd:dateTime .
"""
# D: Abschnitt mit dokumentiertem Ende in der Wirkung; T2 endet am 13.09., bevor T1 (14.09.) begann
INCOMPATIBLE = BASE.replace(
    'x:T2 a cspo:TransformationActivity ; cspo:hasMaterialInput x:LotB ; cspo:hasMaterialOutput x:LotC ;\n'
    '    cspo:startTime "2026-09-15T06:00:00+02:00"^^xsd:dateTime ; cspo:endTime "2026-09-15T20:00:00+02:00"^^xsd:dateTime .',
    'x:T2 a cspo:TransformationActivity ; cspo:hasMaterialInput x:LotB ; cspo:hasMaterialOutput x:LotC ;\n'
    '    cspo:startTime "2026-09-13T06:00:00+02:00"^^xsd:dateTime ; cspo:endTime "2026-09-13T10:00:00+02:00"^^xsd:dateTime .'
) + 'x:LegA cspo:endTime "2026-09-12T16:00:00+02:00"^^xsd:dateTime .\n'

R5_STATE1 = """
x:TC a cspo:TransformationActivity ; cspo:hasMaterialInput x:A ; cspo:hasMaterialOutput x:X , x:Y ;
    cspo:inputsComplete true ; cspo:endTime "2026-09-14T22:00:00+02:00"^^xsd:dateTime .
x:AsgTC a cspo:InputOutputAssignment ; cspo:assignmentOfTransformation x:TC ;
    cspo:assignmentBasis cspo:DocumentedAssignment ; cspo:assignsInput x:A ; cspo:assignsOutput x:X .
"""
R5_LATE_B = "x:TC cspo:hasMaterialInput x:B .\n"

BAG = """
x:PackB a cspo:TransformationActivity ; cspo:hasMaterialInput x:Coffee , x:Bags ; cspo:hasMaterialOutput x:Packs ;
    cspo:inputsComplete true ; cspo:startTime "2026-09-15T06:00:00+02:00"^^xsd:dateTime ;
    cspo:endTime "2026-09-15T20:00:00+02:00"^^xsd:dateTime .
x:LegCoffee a cspo:TransportLeg ; cspo:executesLane x:La ; cspo:transportsGoods x:Coffee ;
    cspo:startTime "2026-09-11T20:00:00+02:00"^^xsd:dateTime ; cspo:endTime "2026-09-12T16:00:00+02:00"^^xsd:dateTime .
x:E a cspo:InfrastructureClosure .
x:I a cspo:Outage ; cspo:impactOf x:E ; cspo:impactOn x:La ;
    cspo:validFrom "2026-09-12T00:00:00+02:00"^^xsd:dateTime ; cspo:validUntil "2026-09-15T00:00:00+02:00"^^xsd:dateTime .
"""
BAG_ASSIGNMENT = """
x:AsgPackB a cspo:InputOutputAssignment ; cspo:assignmentOfTransformation x:PackB ;
    cspo:assignmentBasis cspo:DocumentedAssignment ; cspo:assignsInput x:Coffee ; cspo:assignsOutput x:Packs .
"""


def derive(data):
    """Graph mit R2, in beiden Engines abgeleitet: (rdflib-Graph, Oxigraph-Speicher)."""
    g = Graph()
    g.parse(data=PREFIXES + data, format="turtle")
    store = OxigraphCopy(g)
    q = (IND / "R2-exposure.rq").read_text()
    ox_t, rd_t = store.construct(q), list(g.query(q))
    if set(ox_t) != set(rd_t):
        raise AssertionError("R2: Oxigraph und rdflib leiten anderes ab")
    store.add(ox_t)
    for t in rd_t:
        g.add(t)
    return g, store


def exposed(g):
    return {local(s) for s, _, _ in g.triples((None, CSPO.exposedTo, None))}


def explain(g, store, target, anchored=True):
    subst = {TARGET: f"VALUES ?target {{ ex:{target} }}"}
    if not anchored:
        subst[ANCHOR] = ""
    _, found = rows(g, store, "explain-exposure.rq", subst)
    return found


def run_test():
    failures = []

    def expect(cond, msg):
        if not cond:
            failures.append(msg)

    try:
        # A und B: je zwei Datenstände
        states = {
            ("A", 1): (BASE, {"LegA", "LotA", "LotB", "LotC"},
                       {("1 exposure", "LegA", "possible"), ("2 derivation", "T1", None), ("2 derivation", "T2", None)}),
            ("A", 2): (BASE + END_REPORTED, set(), set()),
            ("B", 1): (BASE + SECOND_PATH, {"LegA", "StoreB", "LotA", "LotB", "LotC"},
                       {("1 exposure", "LegA", "possible"), ("1 exposure", "StoreB", "documented"),
                        ("2 derivation", "T1", None), ("2 derivation", "T2", None)}),
            ("B", 2): (BASE + SECOND_PATH + END_REPORTED, {"StoreB", "LotA", "LotB", "LotC"},
                       {("1 exposure", "StoreB", "documented"), ("2 derivation", "T1", None),
                        ("2 derivation", "T2", None)}),
        }
        for (case, n), (data, want_r2, want_expl) in states.items():
            g, store = derive(data)
            got = exposed(g)
            expect(got == want_r2, f"R2 {case}, Stand {n}: erwartet {sorted(want_r2)}, bekommen {sorted(got)}")
            expl = {(r[0], r[7], r[12]) for r in explain(g, store, "LotC")}
            expect(expl == want_expl,
                   f"Erklärung LotC {case}, Stand {n}: erwartet {sorted(want_expl, key=str)}, bekommen {sorted(expl, key=str)}")
            with_path = {t for t in GOODS if explain(g, store, t, anchored=False)}
            expect(with_path == got - ACTIVITIES,
                   f"R2 und Erklärung ohne Bindung {case}, Stand {n}: R2 {sorted(got - ACTIVITIES)}, "
                   f"Erklärung {sorted(with_path)}")
            if (case, n) == ("B", 2):
                events = {local(e) for e in g.objects(URIRef("https://w3id.org/csp-o/example#LotC"), CSPO.exposedTo)}
                expect(events == {"E"}, f"B, Stand 2: Paar (LotC, E) bleibt, bekommen {events}")

        # Dasselbe auf den Beispielen: jede Charge, die R2 markiert, und nur sie hat einen Pfad
        g, store = with_rules(example_graph())
        lots = {local(s) for s in g.subjects(URIRef(str(RDF_TYPE)), CSPO.MaterialLot)}
        with_path = {t for t in lots if explain(g, store, t, anchored=False)}
        expect(with_path == exposed(g) & lots and len(lots) > 5,
               f"Beispiele: R2 {sorted(exposed(g) & lots)}, Erklärung ohne Bindung {sorted(with_path)} "
               f"(von {len(lots)} Chargen)")

        # C: R5 mit Nachmeldung und dokumentierter Einzelzuordnung
        confirmed, basis = r5_run(R5_STATE1)
        expect(confirmed == {("X", "A"), ("Y", "A")}, f"R5 C, Stand 1: erwartet X←A, Y←A; bekommen {sorted(confirmed)}")
        expect(basis == {("TC", "A", "X", "DocumentedAssignment"), ("TC", "A", "Y", "SingleCompleteInput")},
               f"Grundlagen C, Stand 1: bekommen {sorted(basis, key=str)}")
        confirmed, basis = r5_run(R5_STATE1 + R5_LATE_B)
        expect(confirmed == {("X", "A")}, f"R5 C, Stand 2: erwartet nur X←A; bekommen {sorted(confirmed)}")
        expect(basis == {("TC", "A", "X", "DocumentedAssignment"), ("TC", "A", "Y", None),
                         ("TC", "B", "X", None), ("TC", "B", "Y", None)},
               f"Grundlagen C, Stand 2: bekommen {sorted(basis, key=str)}")

        # D: zeitlich unvereinbarer Folgeschritt
        shapes = transformation_shape()
        for name, data, want in (("zulässig", BASE + 'x:LegA cspo:endTime "2026-09-12T16:00:00+02:00"^^xsd:dateTime .\n', set()),
                                 ("unvereinbar", INCOMPATIBLE, {"T2"})):
            g = Graph()
            g.parse(data=PREFIXES + data, format="turtle")
            conforms, report, _ = validate(g, shacl_graph=shapes, advanced=True)
            focus = {local(f) for f in report.objects(None, URIRef("http://www.w3.org/ns/shacl#focusNode"))}
            expect(focus == want, f"TransformationShape ({name}): erwartet {sorted(want)}, meldet {sorted(focus)}")
        g, store = derive(INCOMPATIBLE)
        expect("LotC" in exposed(g),
               "D: R2 prüft die Zeit nur am ersten Schritt und markiert LotC auf dem unvalidierten Graphen "
               "(die Validierung ist die Schranke)")

        # E: Beutelcharge beim Verpacken
        for name, data, want in (("ohne Zuordnung", BAG, set()),
                                 ("mit Zuordnung", BAG + BAG_ASSIGNMENT, {("Packs", "Coffee")})):
            confirmed, basis = r5_run(data)
            expect(confirmed == want, f"R5 Beutelcharge {name}: erwartet {sorted(want)}, bekommen {sorted(confirmed)}")
            expect(not any(b == "SingleCompleteInput" for *_, b in basis),
                   f"Beutelcharge {name}: kein einziger vollständiger Eingang; bekommen {sorted(basis, key=str)}")
            g, _ = derive(data)
            expect("Packs" in exposed(g), f"R2 Beutelcharge {name}: Packungen über potenzielle Herkunft exponiert")
    except AssertionError as e:
        failures.append(str(e))
    return failures


if __name__ == "__main__":
    failures = run_test()
    for f in failures:
        print("FEHLER", f)
    print("ok: R2 und R5 über Datenstände, Erklärung gleich R2, zeitlich unvereinbarer Pfad, Beutelcharge"
          if not failures else f"{len(failures)} Fehler")
    sys.exit(1 if failures else 0)
