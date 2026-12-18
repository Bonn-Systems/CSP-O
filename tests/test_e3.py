"""E3 (Frühindikation): Generator, EPCIS-Profil und I7 an einem kleinen erzeugten Strom.

Der Strom (TINY: 40 Abschnitte, Seed 1, viele Teilungen, Verzögerungen und späte Erfassungen) läuft
durch tools/generate_epcis_e3.py, tools/epcis_profile.py und I7, wie in tools/evaluate_e3.py.
Geprüft wird:
- Der Generator schreibt bei gleichem Seed dieselben vier Dateien, Byte für Byte; Seed 2 gibt einen
  anderen Strom.
- Eine auf zwei Abschnitte geteilte Charge, deren Datensätze nur die LGTIN nennen: Jede Abfahrt passt
  auf beide Abschnitte und bleibt ohne Zuordnung, und I7 meldet keinen der beiden. Die Ankünfte
  bleiben ohne Zuordnung, wenn beide Abschnitte an derselben Anlage ankommen; sonst (CTA/CTB)
  entscheidet der Lesepunkt.
- Nennen die Datensätze einer geteilten Charge die SSCC, bekommt jeder den richtigen Abschnitt.
- Kein zuordenbarer Datensatz bleibt ohne Abschnitt oder bekommt einen falschen.
- Ein pünktlich angekommener Abschnitt, dessen Ankunftsmeldung spät erfasst wird: I7 meldet ihn eine
  Minute vor der Erfassung als überfällig und ab der Erfassung nicht mehr.
- I7 stimmt zu jedem stündlichen Auswertungszeitpunkt mit dem Informationsstand der Wahrheit überein
  (ganze Zeilen: Abschnitt, Status, Abfahrt, D, Ankunft).
- Oxigraph und rdflib geben dieselben Zeilen an jedem Zeitpunkt, an dem sich das Ergebnis ändern
  kann; dazwischen bleibt es gleich (auch geprüft), also stimmen sie an allen Zeitpunkten überein.
- shp:EventRecordShape nimmt die Datensätze des Profils an, auch die als offen gekennzeichneten
  (cspo:leftUnattached, Regeln 4 und 5); ohne die Kennzeichnung meldet sie genau diese.

Aufruf: python3 tests/test_e3.py   (Exit-Code 1 bei einem Fehler)
"""
import json
import sys
import tempfile
from pathlib import Path

from pyshacl import validate
from rdflib import Graph, Namespace, URIRef

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
from epcis_profile import AMBIGUOUS, ATTACHED, map_files  # noqa: E402
from evaluate_e3 import (I7, LATE, OVERDUE, attachment, change_points, expected_rows, i7_query,  # noqa: E402
                         i7_rows, i7_rows_rdflib, load_store, minutes, time_grid)
from generate_epcis_e3 import generate  # noqa: E402

TINY = {"seed": 1, "legs": 40, "p_delay": 0.2, "p_capture": 0.3, "p_missing": 0.1, "p_split": 0.3,
        "window_days": 4}
FILES = ("stammdaten.nt", "epcis.jsonld", "sgln.json", "wahrheit.json")
CSPO = Namespace("https://w3id.org/csp-o#")
SHP = "https://w3id.org/csp-o/shapes#"


def event_record_shape():
    """shp:EventRecordShape aus csp-o-shapes.ttl samt Präfixerklärung, ohne die übrigen Shapes."""
    full = Graph().parse(ROOT / "csp-o-shapes.ttl")
    shapes = Graph()
    for node in (URIRef(SHP + "EventRecordShape"), URIRef(SHP)):
        for t in full.cbd(node):
            shapes.add(t)
    return shapes


def run_test():
    failures = []

    def expect(cond, msg):
        if not cond:
            failures.append(msg)

    try:
        with tempfile.TemporaryDirectory() as tmp:
            a, b, c = Path(tmp, "a"), Path(tmp, "b"), Path(tmp, "c")
            generate(a, **TINY)
            generate(b, **TINY)
            for f in FILES:
                expect((a / f).read_bytes() == (b / f).read_bytes(), f"Generator: {f} bei gleichem Seed verschieden")
            generate(c, **dict(TINY, seed=2))
            expect((a / "epcis.jsonld").read_bytes() != (c / "epcis.jsonld").read_bytes(),
                   "Generator: Seed 2 gibt denselben Strom wie Seed 1")

            records = map_files(a / "epcis.jsonld", a / "stammdaten.nt", a / "sgln.json", a / "datensaetze.nt")
            truth = json.loads((a / "wahrheit.json").read_text(encoding="utf-8"))
            legs = {leg["abschnitt"]: leg for leg in truth["abschnitte"]}
            by_id = {r.event_id: r for r in records}
            att = attachment(records, truth)
            expect(att["falsch_zugeordnet"] == 0 and att["zuordenbar_ohne_zuordnung"] == 0
                   and att["nicht_abgebildet"] == 0 and att["richtig_zugeordnet"] == att["zuordenbar"]
                   and att["mehrdeutig_ohne_zuordnung"] == att["mehrdeutig"] > 0,
                   f"Zuordnung: jeder zuordenbare Datensatz richtig, jeder mehrdeutige ohne; bekommen {att}")

            store = load_store(a / "stammdaten.nt", a / "datensaetze.nt")
            template = I7.read_text(encoding="utf-8")
            times = time_grid(truth)
            actual = [i7_rows(store, i7_query(template, t)) for t in times]
            reported = {r[0] for rows in actual for r in rows}

            # Geteilte Charge, Datensätze nur mit LGTIN
            lgtin = [leg for leg in legs.values() if leg["geteilt_mit"] and leg["kennung"] == "LGTIN"]
            expect(lgtin, "Strom ohne geteilte Charge, deren Datensätze nur die LGTIN nennen")
            for leg in lgtin:
                iri, other = leg["abschnitt"], legs[leg["geteilt_mit"]]
                r = by_id[leg["abfahrtsmeldung"]["eventID"]]
                expect(r.status == AMBIGUOUS and r.leg is None and set(r.candidates) == {iri, other["abschnitt"]},
                       f"{iri}: Abfahrt nur mit LGTIN soll ohne Zuordnung bleiben, Kandidaten beide Abschnitte; "
                       f"bekommen {r.status} {r.leg} {r.candidates}")
                expect(iri not in reported, f"{iri}: I7 meldet einen Abschnitt ohne zugeordnete Abfahrt")
                if leg["ankunftsmeldung"]:
                    r = by_id[leg["ankunftsmeldung"]["eventID"]]
                    if other["ziel"] == leg["ziel"]:
                        expect(r.status == AMBIGUOUS and r.leg is None,
                               f"{iri}: Ankunft nur mit LGTIN, beide an {leg['ziel']}: soll ohne Zuordnung bleiben, "
                               f"bekommen {r.status} {r.leg}")
                    else:
                        expect(r.status == ATTACHED and r.leg == iri and r.prop == "recordsEndOf",
                               f"{iri}: Ankunft nur mit LGTIN an {leg['ziel']}: der Lesepunkt soll entscheiden, "
                               f"bekommen {r.status} {r.leg}")
            expect(any(legs[leg["geteilt_mit"]]["ziel"] != leg["ziel"] and leg["ankunftsmeldung"] for leg in lgtin),
                   "Strom ohne geteilte LGTIN-Charge mit verschiedenen Bestimmungsanlagen (CTA/CTB)")

            # Geteilte Charge, Datensätze mit SSCC
            sscc = [leg for leg in legs.values() if leg["geteilt_mit"] and leg["kennung"] == "SSCC"]
            expect(sscc, "Strom ohne geteilte Charge, deren Datensätze die SSCC nennen")
            for leg in sscc:
                for key, prop in (("abfahrtsmeldung", "recordsStartOf"), ("ankunftsmeldung", "recordsEndOf")):
                    if leg[key]:
                        r = by_id[leg[key]["eventID"]]
                        expect(r.status == ATTACHED and r.leg == leg["abschnitt"] and r.prop == prop,
                               f"{leg['abschnitt']}: {key} mit SSCC soll {prop} {leg['abschnitt']} bekommen, "
                               f"bekommen {r.status} {r.leg}")

            # Pünktliche Ankunft, spät erfasst: eine Minute vorher überfällig, ab der Erfassung still
            cases = 0
            for leg in legs.values():
                arr, dep = leg["ankunftsmeldung"], leg["abfahrtsmeldung"]
                if leg["verspaetet"] or not arr or not arr["spaet_erfasst"] or dep["mehrdeutig"]:
                    continue
                captured = minutes(arr["recordTime"])
                if captured - 1 <= max(minutes(leg["faellig"]), minutes(dep["recordTime"])):
                    continue
                cases += 1
                before = i7_rows(store, i7_query(template, captured - 1))
                at = i7_rows(store, i7_query(template, captured))
                expect((leg["abschnitt"], OVERDUE) in {r[:2] for r in before},
                       f"{leg['abschnitt']}: pünktlich, Ankunft spät erfasst; eine Minute vor der Erfassung "
                       f"soll I7 ihn als überfällig melden")
                expect(leg["abschnitt"] not in {r[0] for r in at},
                       f"{leg['abschnitt']}: pünktlich, Ankunft erfasst; I7 soll nichts melden, bekommen "
                       f"{[r for r in at if r[0] == leg['abschnitt']]}")
            expect(cases > 0, "Strom ohne pünktlichen Abschnitt, dessen Ankunft erst nach D erfasst wird")

            # I7 = Informationsstand, zu jedem Zeitpunkt
            expected = expected_rows(truth, times)
            bad = [(k, sorted(actual[k] ^ expected[k], key=str)[:2]) for k in range(len(times))
                   if actual[k] != expected[k]]
            expect(not bad, f"I7 weicht an {len(bad)} von {len(times)} Zeitpunkten vom Informationsstand ab, "
                            f"etwa {bad[:2]}")
            statuses = {r[1] for rows in actual for r in rows}
            expect(statuses == {OVERDUE, LATE}, f"I7 soll im kleinen Strom beide Status melden, bekommen {statuses}")

            # Oxigraph = rdflib an jedem Zeitpunkt, an dem sich das Ergebnis ändern kann
            points = change_points(truth, times)
            between = set(range(len(times))) - set(points)
            expect(all(actual[k] == actual[k - 1] for k in between),
                   "I7 ändert sich zwischen zwei Erfassungen oder Fälligkeiten")
            g = Graph()
            g.parse(a / "stammdaten.nt")
            g.parse(a / "datensaetze.nt")
            diff = [times[k] for k in points if i7_rows_rdflib(g, i7_query(template, times[k])) != actual[k]]
            expect(not diff, f"I7: Oxigraph und rdflib verschieden an {len(diff)} von {len(points)} Zeitpunkten, "
                             f"etwa {diff[:3]}")

            # Shapes: offen gelassene Datensätze sind gekennzeichnet und werden angenommen
            shapes = event_record_shape()
            open_records = {URIRef(r.iri) for r in records if r.leg is None}
            expect(open_records, "Strom ohne offen gelassenen Datensatz")
            conforms, _, text = validate(g, shacl_graph=shapes, advanced=True)
            expect(conforms, f"shp:EventRecordShape meldet Datensätze des Profils: {text[:400]}")
            g.remove((None, CSPO.leftUnattached, None))
            conforms, report, _ = validate(g, shacl_graph=shapes, advanced=True)
            focus = set(report.objects(None, URIRef("http://www.w3.org/ns/shacl#focusNode")))
            expect(not conforms and focus == open_records,
                   f"ohne cspo:leftUnattached soll shp:EventRecordShape genau die {len(open_records)} offenen "
                   f"Datensätze melden, meldet {len(focus)}")
    except AssertionError as e:
        failures.append(str(e))
    return failures


if __name__ == "__main__":
    failures = run_test()
    for f in failures:
        print("FEHLER", f)
    print("ok: E3 an einem kleinen Strom (Generator fest, Profil, I7 = Informationsstand, beide Engines gleich)"
          if not failures else f"{len(failures)} Fehler")
    sys.exit(1 if failures else 0)
