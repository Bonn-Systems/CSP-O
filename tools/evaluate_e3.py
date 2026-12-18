"""E3 (Frühindikation): Indikator I7 auf erzeugten EPCIS-Strömen, gemessen an der Wahrheit des Generators.

Je Konfiguration:
1. tools/generate_epcis_e3.py erzeugt Stammdaten, EPCIS-Dokument, SGLN-Tabelle und Wahrheit in
   build/e3/<konfiguration>/.
2. tools/epcis_profile.py bildet die Ereignisse nach dem Profil auf cspo:EventRecord ab
   (datensaetze.nt).
3. Stammdaten und Datensätze kommen in einen Oxigraph-Speicher. I7 (indicators/I7-overdue-legs.rq,
   unverändert bis auf ?now in der VALUES-Zeile) läuft stündlich vom Beginn des Abfahrtsfensters bis
   zur ersten vollen Stunde nach der letzten Erfassung und der letzten Fälligkeit; diese letzte
   Stunde ist der Endzeitpunkt. Welche Datensätze zu einem Zeitpunkt erfasst sind, entscheidet I7
   selbst über cspo:recordTime. Jede Stunde wird ausgewertet; eine Auswahl der Stunden, in die eine
   Erfassung oder Fälligkeit fällt, gäbe dasselbe, ist aber nicht nötig (etwa 13 ms je Abfrage).
4. Kennzahlen gegen die Wahrheit:
   - Zuordnung: richtig zugeordnete unter den zuordenbaren Datensätzen, ohne Zuordnung gebliebene
     unter den mehrdeutigen, falsch zugeordnete (erwartet 0).
   - verspätet angekommen am Endzeitpunkt: Precision und Recall gegen „physische Ankunft nach D“.
   - überfällig (unbestätigt), zweierlei:
     (A) gegen den Informationsstand zu jedem Zeitpunkt: Aus der Wahrheit folgt, welche Abschnitte
         I7 bei richtiger Zuordnung melden muss (Abfahrt zuordenbar und erfasst, D vorbei, keine
         zuordenbare Ankunft erfasst; verspätet angekommen: Ankunft zuordenbar, erfasst, nach D).
         Verglichen werden ganze Zeilen (Abschnitt, Status, Abfahrt, D, Ankunft). Erwartet ist
         volle Übereinstimmung; jede Abweichung wäre ein Fehler in I7 oder in der Abbildung.
     (B) gegen die physische Verspätung, je Abschnitt mit mindestens einer Warnung: Anteil physisch
         verspätet, pünktlich aber spät erfasst, pünktlich ohne Ankunftsmeldung. Recall: Anteil der
         physisch verspäteten Abschnitte, die vor der Erfassung ihrer Ankunftsmeldung gewarnt wurden
         (ohne Ankunftsmeldung: überhaupt gewarnt).
   - Vorlauf: erste Warnung bis zur Erfassung der Ankunftsmeldung (recordTime), für physisch
     verspätete, gewarnte Abschnitte; Median und Quartile in Stunden. Zum Vergleich auch bis zur
     physischen Ankunft (eventTime), die eine späte Erfassung nicht verlängert. Ohne
     Ankunftsmeldung ist kein Vorlauf beobachtbar; diese Abschnitte werden gezählt.
   I7 läuft außerdem in rdflib (etwa 15 s je Abfrage), in der Hauptkonfiguration an drei Zeitpunkten
   (meiste Warnungen „überfällig“, Endzeitpunkt, Mitte), sonst an dem mit den meisten Warnungen;
   beide Engines müssen dieselben Zeilen geben. tests/test_e3.py vergleicht beide an jedem Zeitpunkt,
   an dem sich das Ergebnis ändern kann, auf einem kleinen Strom.
Konfigurationen: Hauptkonfiguration (2000 Abschnitte, p_delay 0,10, p_capture 0,10, p_missing 0,03,
p_split 0,03, Seed 1) und je ein Faktor verändert: p_capture 0 und 0,30, p_missing 0 und 0,10,
p_delay 0,05 und 0,20.

Ergebnisse: build/e3/e3-ergebnisse.tsv (eine Zeile je Konfiguration), build/e3/e3-ergebnisse.json
(alle Kennzahlen), build/e3/<konfiguration>/zeitreihe.tsv (Zeilen von I7 und Erwartung je Zeitpunkt).
Exit-Code 1, wenn eine Prüfung scheitert: falsche Zuordnung, Abweichung vom Informationsstand oder
verschiedene Zeilen in Oxigraph und rdflib.

Aufruf: python3 tools/evaluate_e3.py [--aus build/e3] [--seed 1] [--legs 2000] [--nur-haupt]
            [--rdflib-zeitpunkte 3]
"""
import argparse
import json
import statistics
import sys
import time
from bisect import bisect_left, bisect_right
from collections import Counter
from datetime import datetime
from functools import lru_cache
from pathlib import Path

import pyoxigraph as ox
from rdflib import Graph

sys.path.insert(0, str(Path(__file__).resolve().parent))
from epcis_profile import Stammdaten, map_events, ntriples  # noqa: E402
from generate_epcis_e3 import DEFAULTS, generate, iso_utc, to_minutes  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "build" / "e3"
I7 = ROOT / "indicators" / "I7-overdue-legs.rq"
I7_VALUES = '("2026-09-19T18:00:00+02:00"^^xsd:dateTime 0.25)'   # VALUES-Zeile in I7-overdue-legs.rq
OVERDUE, LATE = "überfällig", "verspätet angekommen"
HOUR = 60
CONFIGS = (("haupt", {}),
           ("p_capture-0.00", {"p_capture": 0.0}), ("p_capture-0.30", {"p_capture": 0.30}),
           ("p_missing-0.00", {"p_missing": 0.0}), ("p_missing-0.10", {"p_missing": 0.10}),
           ("p_delay-0.05", {"p_delay": 0.05}), ("p_delay-0.20", {"p_delay": 0.20}))


@lru_cache(maxsize=None)
def minutes(lexical):
    """Minuten seit 1970 (UTC) eines xsd:dateTime mit Zeitzone."""
    return to_minutes(datetime.fromisoformat(lexical))


# ---------------------------------------------------------------------------------------------------
#  I7 in beiden Engines
# ---------------------------------------------------------------------------------------------------

def i7_query(template, now):
    """I7 mit ?now = now (Minuten, UTC); sonst unverändert."""
    if I7_VALUES not in template:
        raise AssertionError(f"I7: {I7_VALUES} nicht in der Abfrage")
    return template.replace(I7_VALUES, f'("{iso_utc(now)}"^^xsd:dateTime 0.25)')


def i7_rows(store, query):
    """Zeilen von I7 in Oxigraph als (Abschnitt, Status, Abfahrt, D, Ankunft oder None), Zeiten in
    Minuten (UTC)."""
    out = set()
    for s in store.query(query):
        arr = s["arr"]
        out.add((s["leg"].value, s["status"].value, minutes(s["dep"].value), minutes(s["due"].value),
                 minutes(arr.value) if arr is not None else None))
    return out


def i7_rows_rdflib(g, query):
    return {(str(r.leg), str(r.status), minutes(str(r.dep)), minutes(str(r.due)),
             minutes(str(r.arr)) if r.arr is not None else None) for r in g.query(query)}


def load_store(*paths):
    store = ox.Store()
    for p in paths:
        store.bulk_load(path=str(p), format=ox.RdfFormat.N_TRIPLES)
    return store


# ---------------------------------------------------------------------------------------------------
#  Wahrheit
# ---------------------------------------------------------------------------------------------------

def records_of(leg):
    """(Schlüssel, Geschäftsschritt, Datensatz) der gesendeten Datensätze eines Abschnitts."""
    return [(k, step, leg[k]) for k, step in (("abfahrtsmeldung", "departing"), ("ankunftsmeldung", "arriving"))
            if leg[k]]


def time_grid(truth):
    """Stündliche Auswertungszeitpunkte (Minuten, UTC) vom Fensterbeginn bis zur ersten vollen Stunde
    nach der letzten Erfassung und der letzten Fälligkeit (Endzeitpunkt)."""
    legs = truth["abschnitte"]
    start = minutes(truth["parameter"]["fenster_beginn"])
    last = max([minutes(r["recordTime"]) for leg in legs for _, _, r in records_of(leg)] +
               [minutes(leg["faellig"]) for leg in legs])
    return list(range(start, (last // HOUR + 1) * HOUR + 1, HOUR))


def change_points(truth, times):
    """Indizes der Zeitpunkte, an denen sich das Ergebnis von I7 ändern kann: der erste Zeitpunkt ab
    jeder Erfassung und der erste nach jeder Fälligkeit, dazu der erste Zeitpunkt. ?now geht in I7 nur
    über diese Vergleiche ein; dazwischen bleibt das Ergebnis gleich."""
    out = {0}
    for leg in truth["abschnitte"]:
        out.add(bisect_right(times, minutes(leg["faellig"])))
        out.update(bisect_left(times, minutes(r["recordTime"])) for _, _, r in records_of(leg))
    return sorted(k for k in out if k < len(times))


def boundary_cases(truth, times, doc):
    """Grenzfälle im Strom, an denen I7 und Informationsstand übereinstimmen müssen."""
    legs, grid = truth["abschnitte"], set(times)
    return {
        "erfassung_genau_auf_zeitpunkt": sum(1 for leg in legs for _, _, r in records_of(leg)
                                             if minutes(r["recordTime"]) in grid),
        "faelligkeit_genau_auf_zeitpunkt": sum(1 for leg in legs if minutes(leg["faellig"]) in grid),
        "abfahrt_erst_nach_faelligkeit_erfasst": sum(1 for leg in legs if minutes(leg["abfahrtsmeldung"]["recordTime"])
                                                     > minutes(leg["faellig"])),
        "ankunft_vor_abfahrt_erfasst": sum(1 for leg in legs if leg["ankunftsmeldung"] and
                                           minutes(leg["ankunftsmeldung"]["recordTime"])
                                           < minutes(leg["abfahrtsmeldung"]["recordTime"])),
        "zeitzonen_der_ereignisse": dict(sorted(Counter(ev["eventTimeZoneOffset"] for ev in doc["epcisBody"]["eventList"]
                                                        if ev["type"] == "ObjectEvent").items()))}


def expected_rows(truth, times):
    """Je Zeitpunkt die Zeilen, die I7 nach dem Informationsstand melden muss, wenn jeder zuordenbare
    Datensatz richtig und jeder mehrdeutige gar nicht zugeordnet ist."""
    exp = [set() for _ in times]
    for leg in truth["abschnitte"]:
        d = leg["abfahrtsmeldung"]
        if d["mehrdeutig"]:
            continue       # Abfahrt ohne Zuordnung: I7 sieht den Abschnitt nicht
        iri, dep, due = leg["abschnitt"], minutes(d["eventTime"]), minutes(leg["faellig"])
        seen = bisect_left(times, minutes(d["recordTime"]))
        a = leg["ankunftsmeldung"]
        confirmed = bisect_left(times, minutes(a["recordTime"])) if a and not a["mehrdeutig"] else len(times)
        for k in range(max(seen, bisect_right(times, due)), confirmed):
            exp[k].add((iri, OVERDUE, dep, due, None))
        if a and not a["mehrdeutig"] and minutes(a["eventTime"]) > due:
            for k in range(max(seen, confirmed), len(times)):
                exp[k].add((iri, LATE, dep, due, minutes(a["eventTime"])))
    return exp


def attachment(records, truth):
    """Zuordnung der abgebildeten Datensätze gegen die Wahrheit."""
    exp = {r["eventID"]: (leg["abschnitt"], step, r["mehrdeutig"])
           for leg in truth["abschnitte"] for _, step, r in records_of(leg)}
    c = Counter()
    seen = set()
    for rec in records:
        leg, step, ambiguous = exp[rec.event_id]
        seen.add(rec.event_id)
        c["datensaetze"] += 1
        if ambiguous:
            c["mehrdeutig"] += 1
            c["mehrdeutig_ohne_zuordnung" if rec.leg is None else "falsch_zugeordnet"] += 1
        else:
            c["zuordenbar"] += 1
            if rec.leg == leg and rec.biz_step == step:
                c["richtig_zugeordnet"] += 1
            else:
                c["zuordenbar_ohne_zuordnung" if rec.leg is None else "falsch_zugeordnet"] += 1
    c["nicht_abgebildet"] = len(set(exp) - seen)
    # Geteilte Chargen nur mit LGTIN, Ankunft an verschiedenen Anlagen (CTA/CTB): Der Lesepunkt entscheidet
    by_id = {rec.event_id: rec for rec in records}
    for leg in truth["abschnitte"]:
        a = leg["ankunftsmeldung"]
        if leg["geteilt_mit"] and leg["kennung"] == "LGTIN" and a and not a["mehrdeutig"]:
            c["lgtin_teilung_ankunft_ueber_lesepunkt"] += 1
            c["lgtin_teilung_ankunft_ueber_lesepunkt_richtig"] += by_id[a["eventID"]].leg == leg["abschnitt"]
    out = {k: c[k] for k in ("datensaetze", "zuordenbar", "richtig_zugeordnet", "zuordenbar_ohne_zuordnung",
                             "mehrdeutig", "mehrdeutig_ohne_zuordnung", "falsch_zugeordnet", "nicht_abgebildet",
                             "lgtin_teilung_ankunft_ueber_lesepunkt",
                             "lgtin_teilung_ankunft_ueber_lesepunkt_richtig")}
    out["anteil_richtig"] = share(c["richtig_zugeordnet"], c["datensaetze"])
    out["anteil_mehrdeutig_ohne_zuordnung"] = share(c["mehrdeutig_ohne_zuordnung"], c["datensaetze"])
    out["anteil_richtig_von_zuordenbar"] = share(c["richtig_zugeordnet"], c["zuordenbar"])
    out["anteil_ohne_von_mehrdeutig"] = share(c["mehrdeutig_ohne_zuordnung"], c["mehrdeutig"])
    return out


def share(a, b):
    return round(a / b, 4) if b else None


def spread(values):
    """Anzahl, Median, Quartile, Minimum und Maximum (Stunden, zwei Stellen)."""
    if not values:
        return {"n": 0}
    v = sorted(values)
    q = statistics.quantiles(v, n=4, method="inclusive") if len(v) > 1 else [v[0]] * 3
    return {"n": len(v), "median": round(q[1], 2), "q1": round(q[0], 2), "q3": round(q[2], 2),
            "min": round(v[0], 2), "max": round(v[-1], 2)}


# ---------------------------------------------------------------------------------------------------
#  Eine Konfiguration
# ---------------------------------------------------------------------------------------------------

def evaluate(name, params, out_root=OUT, rdflib_points=1):
    """Erzeugt, bildet ab, wertet I7 aus; gibt die Kennzahlen zurück."""
    t_start = time.perf_counter()
    d = Path(out_root) / name
    generate(d, **params)
    truth = json.loads((d / "wahrheit.json").read_text(encoding="utf-8"))
    doc = json.loads((d / "epcis.jsonld").read_text(encoding="utf-8"))
    sgln = json.loads((d / "sgln.json").read_text(encoding="utf-8"))
    g = Graph().parse(d / "stammdaten.nt")
    records = map_events(doc, Stammdaten(g), sgln)
    (d / "datensaetze.nt").write_text("\n".join(ntriples(records)) + "\n", encoding="utf-8")
    att = attachment(records, truth)

    store = load_store(d / "stammdaten.nt", d / "datensaetze.nt")
    times = time_grid(truth)
    template = I7.read_text(encoding="utf-8")
    t0 = time.perf_counter()
    actual = [i7_rows(store, i7_query(template, t)) for t in times]
    t_i7 = time.perf_counter() - t0
    expected = expected_rows(truth, times)

    # (A) Informationsstand, ganze Zeilen
    deviations, examples = 0, []
    for k, t in enumerate(times):
        extra, missing = actual[k] - expected[k], expected[k] - actual[k]
        deviations += len(extra) + len(missing)
        listed = [(r, "nur I7") for r in sorted(extra, key=str)] + [(r, "nur erwartet") for r in sorted(missing, key=str)]
        for row, kind in listed:
            if len(examples) < 10:
                examples.append({"zeitpunkt": iso_utc(t), "art": kind, "zeile": [row[0], row[1]] +
                                 [iso_utc(x) if x is not None else None for x in row[2:]]})
    pairs = {s: sum(1 for rows in actual for r in rows if r[1] == s) for s in (OVERDUE, LATE)}

    legs = {leg["abschnitt"]: leg for leg in truth["abschnitte"]}
    delayed = {iri for iri, leg in legs.items() if leg["verspaetet"]}

    # verspätet angekommen am Endzeitpunkt
    late_final = {r[0] for r in actual[-1] if r[1] == LATE}
    fn = delayed - late_final
    fn_reason = Counter()
    for iri in fn:
        leg = legs[iri]
        if leg["abfahrtsmeldung"]["mehrdeutig"]:
            fn_reason["abfahrt_mehrdeutig"] += 1
        elif leg["ankunftsmeldung"] is None:
            fn_reason["ankunft_fehlt"] += 1
        elif leg["ankunftsmeldung"]["mehrdeutig"]:
            fn_reason["ankunft_mehrdeutig"] += 1
        else:
            fn_reason["sonst"] += 1
    tp, fp = len(late_final & delayed), len(late_final - delayed)
    observable = {iri for iri in delayed if not legs[iri]["abfahrtsmeldung"]["mehrdeutig"]
                  and legs[iri]["ankunftsmeldung"] and not legs[iri]["ankunftsmeldung"]["mehrdeutig"]}
    late = {"wahr_verspaetet": len(delayed), "gemeldet": len(late_final), "tp": tp, "fp": fp, "fn": len(fn),
            "precision": share(tp, tp + fp), "recall": share(tp, len(delayed)),
            "fn_gruende": dict(sorted(fn_reason.items())),
            "recall_beobachtbar": share(len(late_final & observable), len(observable)),
            "beobachtbar": len(observable)}

    # (B) überfällig gegen die physische Verspätung
    first = {}
    for k, rows in enumerate(actual):
        for r in rows:
            if r[1] == OVERDUE and r[0] not in first:
                first[r[0]] = k
    category = Counter()
    for iri in first:
        leg = legs[iri]
        a = leg["ankunftsmeldung"]
        if leg["verspaetet"]:
            category["verspaetet"] += 1
            category["verspaetet_davon_ohne_ankunftsmeldung"] += a is None
        elif a is None:
            category["puenktlich_ankunftsmeldung_fehlt"] += 1
        elif a["spaet_erfasst"]:
            category["puenktlich_spaet_erfasst"] += 1
        else:
            category["sonst"] += 1
    n_warned = len(first)
    # Vor der physischen Ankunft gewarnt (Zeit aus der Wahrheit, auch ohne Ankunftsmeldung): Das sagt,
    # ob die Warnung operativ vor dem Eintreffen der Ware lag, nicht nur vor ihrer Bestätigung.
    warned_before_physical = {iri for iri in delayed if iri in first
                              and times[first[iri]] < minutes(legs[iri]["ankunft"])}
    warned_before, not_warned = set(), Counter()
    lead, lead_by_mode, lead_physical, false_alarm = [], {}, [], []
    lead_physical_by_mode = {}
    for iri in delayed:
        leg = legs[iri]
        a = leg["ankunftsmeldung"]
        if iri in first:
            t_warn = times[first[iri]]
            if a is None or t_warn < minutes(a["recordTime"]):
                warned_before.add(iri)
            if a is not None and not a["mehrdeutig"]:
                h = (minutes(a["recordTime"]) - t_warn) / HOUR
                lead.append(h)
                lead_by_mode.setdefault(leg["verkehrstraeger"], []).append(h)
                lead_physical.append((minutes(a["eventTime"]) - t_warn) / HOUR)
                lead_physical_by_mode.setdefault(leg["verkehrstraeger"], []).append(lead_physical[-1])
        elif leg["abfahrtsmeldung"]["mehrdeutig"]:
            not_warned["abfahrt_mehrdeutig"] += 1
        else:
            # Warnfenster: nach D, ab Erfassung der Abfahrt, vor Erfassung der Ankunft. Leer, wenn die
            # Abfahrt erst nach der Ankunft erfasst wurde (auch bei Auswertung in jeder Minute); sonst
            # liegt vielleicht nur kein voller Stundenzeitpunkt darin.
            r_dep = minutes(leg["abfahrtsmeldung"]["recordTime"])
            if a and r_dep >= minutes(a["recordTime"]):
                not_warned["abfahrt_erst_nach_ankunft_erfasst"] += 1
            else:
                lo = max(bisect_left(times, r_dep), bisect_right(times, minutes(leg["faellig"])))
                hi = bisect_left(times, minutes(a["recordTime"])) if a else len(times)
                not_warned["kein_zeitpunkt_im_warnfenster" if lo >= hi else "sonst"] += 1
    for iri, k in first.items():
        a = legs[iri]["ankunftsmeldung"]
        if not legs[iri]["verspaetet"] and a is not None:
            false_alarm.append((minutes(a["recordTime"]) - times[k]) / HOUR)
    # Pünktlich, Ankunft spät erfasst (beide Datensätze zuordenbar): wie oft gibt das eine Warnung, je
    # Verkehrsträger? Die Toleranz ist relativ (25 % der Regellaufzeit), die Erfassungsverzögerung nicht.
    late_capture_by_mode = {}
    for iri, leg in sorted(legs.items()):
        a = leg["ankunftsmeldung"]
        if leg["verspaetet"] or not a or not a["spaet_erfasst"] or a["mehrdeutig"] or leg["abfahrtsmeldung"]["mehrdeutig"]:
            continue
        m = late_capture_by_mode.setdefault(leg["verkehrstraeger"], {"puenktlich_spaet_erfasst": 0, "davon_gewarnt": 0})
        m["puenktlich_spaet_erfasst"] += 1
        m["davon_gewarnt"] += iri in first
    unconfirmed = {
        "zeilen_gesamt": pairs[OVERDUE], "abschnitte_gewarnt": n_warned,
        "verspaetet": category["verspaetet"],
        "verspaetet_davon_ohne_ankunftsmeldung": category["verspaetet_davon_ohne_ankunftsmeldung"],
        "puenktlich_spaet_erfasst": category["puenktlich_spaet_erfasst"],
        "puenktlich_ankunftsmeldung_fehlt": category["puenktlich_ankunftsmeldung_fehlt"],
        "sonst": category["sonst"],
        "anteil_verspaetet": share(category["verspaetet"], n_warned),
        "anteil_puenktlich_spaet_erfasst": share(category["puenktlich_spaet_erfasst"], n_warned),
        "anteil_puenktlich_ankunftsmeldung_fehlt": share(category["puenktlich_ankunftsmeldung_fehlt"], n_warned),
        "recall_vor_erfassung": share(len(warned_before), len(delayed)),
        "verspaetet_gewarnt_vor_erfassung": len(warned_before),
        "verspaetet_gewarnt_vor_physischer_ankunft": len(warned_before_physical),
        "anteil_vor_physischer_ankunft": share(len(warned_before_physical), len(delayed)),
        "verspaetet_nicht_gewarnt": dict(sorted(not_warned.items())),
        "fehlalarm_dauer_h_puenktlich": spread(false_alarm),
        "puenktlich_spaet_erfasst_je_verkehrstraeger": dict(sorted(late_capture_by_mode.items()))}
    lead_out = {"bis_erfassung_der_ankunft_h": spread(lead),
                "je_verkehrstraeger": {m: spread(v) for m, v in sorted(lead_by_mode.items())},
                "bis_physischer_ankunft_h": spread(lead_physical),
                # Bezugsgruppe rechtzeitig: vor der physischen Ankunft gewarnt (Vorlauf > 0)
                "bis_physischer_ankunft_rechtzeitig_h": spread([h for h in lead_physical if h > 0]),
                "je_verkehrstraeger_physisch_rechtzeitig": {m: spread([h for h in v if h > 0])
                                                            for m, v in sorted(lead_physical_by_mode.items())},
                "erste_warnung_nach_physischer_ankunft": sum(1 for h in lead_physical if h <= 0),
                "verspaetet_gewarnt_ohne_ankunftsmeldung": category["verspaetet_davon_ohne_ankunftsmeldung"],
                "gewarnt_ohne_ankunftsmeldung": sum(1 for iri in first if legs[iri]["ankunftsmeldung"] is None)}

    # rdflib an einigen Zeitpunkten
    g.parse(d / "datensaetze.nt")
    k_max = max(range(len(times)), key=lambda k: (sum(1 for r in actual[k] if r[1] == OVERDUE), -k))
    picks = [k_max, len(times) - 1, len(times) // 2][:max(rdflib_points, 0)]
    engines = []
    t0 = time.perf_counter()
    for k in dict.fromkeys(picks):
        rd = i7_rows_rdflib(g, i7_query(template, times[k]))
        engines.append({"zeitpunkt": iso_utc(times[k]), "zeilen": len(actual[k]), "gleich": rd == actual[k]})
    t_rdflib = time.perf_counter() - t0

    def n(rows, status):
        return sum(1 for r in rows if r[1] == status)

    with open(d / "zeitreihe.tsv", "w", encoding="utf-8") as fh:
        fh.write("zeitpunkt\tueberfaellig\tverspaetet_angekommen\terwartet_ueberfaellig\terwartet_verspaetet\t"
                 "abweichungen\n")
        for k, t in enumerate(times):
            fh.write(f"{iso_utc(t)}\t{n(actual[k], OVERDUE)}\t{n(actual[k], LATE)}\t{n(expected[k], OVERDUE)}\t"
                     f"{n(expected[k], LATE)}\t{len(actual[k] ^ expected[k])}\n")

    return {"konfiguration": name, "parameter": truth["parameter"], "zaehlung": truth["zaehlung"],
            "zuordnung": att,
            "auswertung": {"zeitpunkte": len(times), "erster": iso_utc(times[0]), "endzeitpunkt": iso_utc(times[-1]),
                           "zeitpunkte_mit_moeglicher_aenderung": len(change_points(truth, times)),
                           "zeilen_ueberfaellig": pairs[OVERDUE], "zeilen_verspaetet": pairs[LATE],
                           "grenzfaelle": boundary_cases(truth, times, doc)},
            "informationsstand": {"abweichungen": deviations, "beispiele": examples},
            "verspaetet_angekommen": late, "ueberfaellig": unconfirmed, "vorlauf": lead_out,
            "rdflib": engines,
            "laufzeit_s": {"gesamt": round(time.perf_counter() - t_start, 1), "i7_oxigraph": round(t_i7, 1),
                           "i7_je_abfrage_ms": round(1000 * t_i7 / len(times), 1), "rdflib": round(t_rdflib, 1)}}


# ---------------------------------------------------------------------------------------------------
#  Ausgabe
# ---------------------------------------------------------------------------------------------------

COLUMNS = (
    ("konfiguration", lambda r: r["konfiguration"]),
    ("abschnitte", lambda r: r["parameter"]["legs"]),
    ("p_delay", lambda r: r["parameter"]["p_delay"]),
    ("p_capture", lambda r: r["parameter"]["p_capture"]),
    ("p_missing", lambda r: r["parameter"]["p_missing"]),
    ("p_split", lambda r: r["parameter"]["p_split"]),
    ("seed", lambda r: r["parameter"]["seed"]),
    ("datensaetze", lambda r: r["zuordnung"]["datensaetze"]),
    ("zuordenbar", lambda r: r["zuordnung"]["zuordenbar"]),
    ("richtig_zugeordnet", lambda r: r["zuordnung"]["richtig_zugeordnet"]),
    ("mehrdeutig", lambda r: r["zuordnung"]["mehrdeutig"]),
    ("mehrdeutig_ohne_zuordnung", lambda r: r["zuordnung"]["mehrdeutig_ohne_zuordnung"]),
    ("falsch_zugeordnet", lambda r: r["zuordnung"]["falsch_zugeordnet"]),
    ("anteil_richtig", lambda r: r["zuordnung"]["anteil_richtig"]),
    ("anteil_mehrdeutig_ohne_zuordnung", lambda r: r["zuordnung"]["anteil_mehrdeutig_ohne_zuordnung"]),
    ("zeitpunkte", lambda r: r["auswertung"]["zeitpunkte"]),
    ("abweichungen_informationsstand", lambda r: r["informationsstand"]["abweichungen"]),
    ("verspaetet_wahr", lambda r: r["verspaetet_angekommen"]["wahr_verspaetet"]),
    ("verspaetet_tp", lambda r: r["verspaetet_angekommen"]["tp"]),
    ("verspaetet_fp", lambda r: r["verspaetet_angekommen"]["fp"]),
    ("verspaetet_fn", lambda r: r["verspaetet_angekommen"]["fn"]),
    ("verspaetet_precision", lambda r: r["verspaetet_angekommen"]["precision"]),
    ("verspaetet_recall", lambda r: r["verspaetet_angekommen"]["recall"]),
    ("ueberfaellig_abschnitte", lambda r: r["ueberfaellig"]["abschnitte_gewarnt"]),
    ("ueberfaellig_verspaetet", lambda r: r["ueberfaellig"]["verspaetet"]),
    ("ueberfaellig_puenktlich_spaet_erfasst", lambda r: r["ueberfaellig"]["puenktlich_spaet_erfasst"]),
    ("ueberfaellig_puenktlich_fehlt", lambda r: r["ueberfaellig"]["puenktlich_ankunftsmeldung_fehlt"]),
    ("ueberfaellig_sonst", lambda r: r["ueberfaellig"]["sonst"]),
    ("ueberfaellig_anteil_verspaetet", lambda r: r["ueberfaellig"]["anteil_verspaetet"]),
    ("ueberfaellig_recall_vor_erfassung", lambda r: r["ueberfaellig"]["recall_vor_erfassung"]),
    ("ueberfaellig_vor_physischer_ankunft", lambda r: r["ueberfaellig"]["verspaetet_gewarnt_vor_physischer_ankunft"]),
    ("ueberfaellig_anteil_vor_physischer_ankunft", lambda r: r["ueberfaellig"]["anteil_vor_physischer_ankunft"]),
    ("vorlauf_n", lambda r: r["vorlauf"]["bis_erfassung_der_ankunft_h"]["n"]),
    ("vorlauf_median_h", lambda r: r["vorlauf"]["bis_erfassung_der_ankunft_h"].get("median")),
    ("vorlauf_q1_h", lambda r: r["vorlauf"]["bis_erfassung_der_ankunft_h"].get("q1")),
    ("vorlauf_q3_h", lambda r: r["vorlauf"]["bis_erfassung_der_ankunft_h"].get("q3")),
    ("vorlauf_physisch_median_h", lambda r: r["vorlauf"]["bis_physischer_ankunft_h"].get("median")),
    ("vorlauf_physisch_q1_h", lambda r: r["vorlauf"]["bis_physischer_ankunft_h"].get("q1")),
    ("vorlauf_physisch_q3_h", lambda r: r["vorlauf"]["bis_physischer_ankunft_h"].get("q3")),
    ("vorlauf_physisch_rechtzeitig_n", lambda r: r["vorlauf"]["bis_physischer_ankunft_rechtzeitig_h"]["n"]),
    ("vorlauf_physisch_rechtzeitig_median_h", lambda r: r["vorlauf"]["bis_physischer_ankunft_rechtzeitig_h"].get("median")),
    ("vorlauf_see_median_h", lambda r: r["vorlauf"]["je_verkehrstraeger"].get("Maritime", {}).get("median")),
    ("vorlauf_schiene_median_h", lambda r: r["vorlauf"]["je_verkehrstraeger"].get("Rail", {}).get("median")),
    ("vorlauf_strasse_median_h", lambda r: r["vorlauf"]["je_verkehrstraeger"].get("Road", {}).get("median")),
    ("vorlauf_strasse_n", lambda r: r["vorlauf"]["je_verkehrstraeger"].get("Road", {}).get("n")),
    ("vorlauf_strasse_physisch_rechtzeitig_median_h",
     lambda r: r["vorlauf"]["je_verkehrstraeger_physisch_rechtzeitig"].get("Road", {}).get("median")),
    ("verspaetet_gewarnt_ohne_ankunftsmeldung", lambda r: r["vorlauf"]["verspaetet_gewarnt_ohne_ankunftsmeldung"]),
    ("rdflib_gleich", lambda r: all(e["gleich"] for e in r["rdflib"]) if r["rdflib"] else None),
    ("laufzeit_s", lambda r: r["laufzeit_s"]["gesamt"]),
)


def failures_of(r):
    out = []
    z = r["zuordnung"]
    if z["falsch_zugeordnet"] or z["zuordenbar_ohne_zuordnung"] or z["nicht_abgebildet"]:
        out.append(f"{r['konfiguration']}: Zuordnung falsch {z['falsch_zugeordnet']}, zuordenbar ohne Zuordnung "
                   f"{z['zuordenbar_ohne_zuordnung']}, nicht abgebildet {z['nicht_abgebildet']}")
    if r["informationsstand"]["abweichungen"]:
        out.append(f"{r['konfiguration']}: {r['informationsstand']['abweichungen']} Abweichungen vom Informationsstand, "
                   f"etwa {r['informationsstand']['beispiele'][:3]}")
    for e in r["rdflib"]:
        if not e["gleich"]:
            out.append(f"{r['konfiguration']}: Oxigraph und rdflib verschieden am {e['zeitpunkt']}")
    return out


def summary(r):
    z, v, u = r["zuordnung"], r["verspaetet_angekommen"], r["ueberfaellig"]
    lead = r["vorlauf"]["bis_erfassung_der_ankunft_h"]
    return (f"{r['konfiguration']}: {z['datensaetze']} Datensätze, richtig zugeordnet {z['richtig_zugeordnet']}/"
            f"{z['zuordenbar']}, mehrdeutig ohne Zuordnung {z['mehrdeutig_ohne_zuordnung']}/{z['mehrdeutig']}, falsch "
            f"{z['falsch_zugeordnet']}; {r['auswertung']['zeitpunkte']} Zeitpunkte, Abweichungen vom Informationsstand "
            f"{r['informationsstand']['abweichungen']}; verspätet P {v['precision']} R {v['recall']} "
            f"(TP {v['tp']}, FP {v['fp']}, FN {v['fn']} {v['fn_gruende']}); überfällig {u['abschnitte_gewarnt']} "
            f"Abschnitte: verspätet {u['verspaetet']}, pünktlich spät erfasst {u['puenktlich_spaet_erfasst']}, "
            f"pünktlich ohne Ankunft {u['puenktlich_ankunftsmeldung_fehlt']}, sonst {u['sonst']}; Recall vor Erfassung "
            f"{u['recall_vor_erfassung']} {u['verspaetet_nicht_gewarnt']}, vor physischer Ankunft "
            f"{u['verspaetet_gewarnt_vor_physischer_ankunft']}/{v['wahr_verspaetet']}; Vorlauf n {lead['n']} Median "
            f"{lead.get('median')} h (Q1 {lead.get('q1')}, Q3 {lead.get('q3')}); verspätet ohne Ankunftsmeldung "
            f"{r['vorlauf']['verspaetet_gewarnt_ohne_ankunftsmeldung']}; rdflib "
            f"{[(e['zeitpunkt'], e['gleich']) for e in r['rdflib']]}; {r['laufzeit_s']['gesamt']} s")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--aus", default=str(OUT), help="Ausgabeverzeichnis (Standard %(default)s)")
    ap.add_argument("--seed", type=int, default=DEFAULTS["seed"])
    ap.add_argument("--legs", type=int, default=DEFAULTS["legs"])
    ap.add_argument("--nur-haupt", action="store_true", help="nur die Hauptkonfiguration")
    ap.add_argument("--seeds", help="Hauptkonfiguration für mehrere Seeds, etwa 1-10; Ergebnisse in <aus>/seeds/, "
                                    "Übersicht <aus>/e3-seeds.tsv (eine Zeile je Seed, dazu Median, Minimum, Maximum)")
    ap.add_argument("--rdflib-zeitpunkte", type=int, default=3,
                    help="Zeitpunkte für rdflib in der Hauptkonfiguration (die übrigen: 1; Standard %(default)s)")
    a = ap.parse_args()
    out = Path(a.aus)
    out.mkdir(parents=True, exist_ok=True)
    started = time.perf_counter()
    if a.seeds:
        lo, _, hi = a.seeds.partition("-")
        seeds = range(int(lo), int(hi or lo) + 1)
        results, failures = [], []
        for s in seeds:
            r = evaluate(f"haupt-seed-{s}", dict(DEFAULTS, seed=s, legs=a.legs), out / "seeds", 1)
            results.append(r)
            failures += failures_of(r)
            print(summary(r), flush=True)
        rows = [[f(r) for _, f in COLUMNS] for r in results]
        with open(out / "e3-seeds.tsv", "w", encoding="utf-8") as fh:
            fh.write("\t".join(c for c, _ in COLUMNS) + "\n")
            for row in rows:
                fh.write("\t".join("" if v is None else str(v) for v in row) + "\n")
            for label, agg in (("median", statistics.median), ("min", min), ("max", max)):
                vals = []
                for i, (c, _) in enumerate(COLUMNS):
                    col = [row[i] for row in rows if isinstance(row[i], (int, float)) and not isinstance(row[i], bool)]
                    vals.append(label if c == "konfiguration" else (round(agg(col), 3) if col else ""))
                fh.write("\t".join(str(v) for v in vals) + "\n")
        for f in failures:
            print("FEHLER", f)
        print(f"{len(results)} Seeds in {time.perf_counter() - started:.0f} s; Übersicht in {out / 'e3-seeds.tsv'}")
        sys.exit(1 if failures else 0)
    results, failures = [], []
    for name, change in CONFIGS[:1] if a.nur_haupt else CONFIGS:
        params = dict(DEFAULTS, seed=a.seed, legs=a.legs, **change)
        r = evaluate(name, params, out, a.rdflib_zeitpunkte if name == "haupt" else min(1, a.rdflib_zeitpunkte))
        results.append(r)
        failures += failures_of(r)
        print(summary(r), flush=True)
    with open(out / "e3-ergebnisse.tsv", "w", encoding="utf-8") as fh:
        fh.write("\t".join(c for c, _ in COLUMNS) + "\n")
        for r in results:
            fh.write("\t".join("" if f(r) is None else str(f(r)) for _, f in COLUMNS) + "\n")
    (out / "e3-ergebnisse.json").write_text(json.dumps(results, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    for f in failures:
        print("FEHLER", f)
    print(f"{len(results)} Konfigurationen in {time.perf_counter() - started:.0f} s; Ergebnisse in "
          f"{out / 'e3-ergebnisse.tsv'} und {out / 'e3-ergebnisse.json'}"
          + ("" if not failures else f"; {len(failures)} Fehler"))
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
