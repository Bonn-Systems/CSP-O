"""Erzeugte EPCIS-Ereignisströme für E3 (Frühindikation) über den Relationen der Beispielnetze.

E3 im Paper (Abschnitt 5): „A generator produces event streams conforming to the EPCIS profile for
the network and varies three factors independently: physical delay of a leg, delayed capture of its
records, and permanently missing records. Each stream also contains records that fit two legs
equally …“ Dieses Skript erzeugt einen solchen Strom, die Stammdaten dazu und die Wahrheit, gegen die
tools/evaluate_e3.py den Indikator I7 prüft.

Netz: die Relationen aus csp-o-examples.ttl und csp-o-resilience-examples.ttl, deren beide Knoten
eine Anlage vertreten (cspo:representsFacility), also elf. Die Relationen zu den LEH-Filialen NRW
(Zonenknoten, cspo:representsArea) fallen weg. Übernommen wird der Teil der Beispiele ohne
Ausführungsebene, wie in tools/generate_lots.py (static_part, Topology).

Je Abschnitt:
- Relation gleichverteilt, Abfahrt gleichverteilt im Fenster (Standard 30 Tage ab dem 01.09.2026,
  00:00 UTC), auf die Minute.
- Physische Dauer: Regellaufzeit × U(0,9; 1,1), mit Wahrscheinlichkeit p_delay × U(1,3; 2,0). Die
  Fälligkeit rechnet wie I7: D = Abfahrt + Regellaufzeit × 1,25, in ganzen Minuten. Nach D kommen
  also genau die verzögerten Abschnitte an.
- Eine Charge (LGTIN = GTIN + Chargennummer; Ware nach Netz: Rohkaffee, ab der Rösterei Röstkaffee,
  Bananen) in einer Sendung mit SSCC. Ein AggregationEvent (ADD) packt die Charge vor der Abfahrt in
  die SSCC (Profil, Regel 1).
- Zwei ObjectEvents, action OBSERVE, bizStep departing bzw. arriving, readPoint = SGLN der Abgangs-
  bzw. Bestimmungsanlage, eventTime = physische Zeit in der Ortszeit der Anlage. Je Charge nennen
  sie mit Wahrscheinlichkeit 0,5 nur die LGTIN (quantityList), sonst die SSCC (epcList). Ein
  ObjectEvent hat in EPCIS 2.0 kein parentID/childEPCs; die SSCC steht darum in der epcList, und das
  AggregationEvent trägt parentID = SSCC und childQuantityList mit der LGTIN.
- Erfassung je Datensatz: recordTime = eventTime + U(0; 10 min), mit Wahrscheinlichkeit p_capture
  eventTime + U(2 h; 48 h); auf die Minute.
- Mit Wahrscheinlichkeit p_missing wird die Ankunftsmeldung nie gesendet.
- Mit Wahrscheinlichkeit p_split (je Charge) wird die Charge auf zwei Abschnitte verteilt, die zur
  selben Minute an derselben Anlage abfahren: zwei Sendungen, zwei SSCC. Die zweite Relation hat
  dieselbe Abgangsanlage (dieselbe Relation oder, am Zolllager und in Guayaquil, auch die
  parallele). Nennen die Datensätze nur die LGTIN, passen beide Abfahrten auf beide Abschnitte;
  nach Regel 4 bleiben sie ohne Zuordnung. Die Ankünfte ebenso, wenn beide Abschnitte an derselben
  Anlage ankommen; bei CTA/CTB entscheidet der Lesepunkt. Mit SSCC ist jeder Datensatz zuordenbar.
  Ob ein Datensatz mehrdeutig ist, folgt hier aus der Konstruktion, nicht aus tools/epcis_profile.py.
Physische Verzögerung, Erfassung und fehlende Meldungen ziehen aus je eigener Zufallsfolge, mit
fester Zahl an Zügen je Abschnitt. Ändert man nur eine der drei Wahrscheinlichkeiten, bleibt alles
andere gleich.

Ausgaben im Ausgabeverzeichnis:
  stammdaten.nt  CSP-O-Stammdaten: der übernommene Teil der Beispiele (Netze, Relationen mit
                 Regellaufzeit, Knoten, Anlagen …) und je Abschnitt ein cspo:TransportLeg mit
                 cspo:hasTransportMode, cspo:executesLane, cspo:departsFrom, cspo:arrivesAt und
                 cspo:transportsGoods (die Sendung); Sendung mit cspo:sscc und cspo:includesLot;
                 Charge mit cspo:lotNumber, cspo:gtin und cspo:ofCommodity. Ohne Zeiten: Wann ein
                 Abschnitt fährt, sagen nur die Ereignisse.
  epcis.jsonld   EPCIS-2.0-Dokument (JSON-LD), Ereignisse nach recordTime
  sgln.json      Zuordnungstabelle SGLN → Anlage, urn:epc:id:sgln:4012345.<nnnnn>.0, die Anlagen
                 nach IRI sortiert und durchnummeriert
  wahrheit.json  je Abschnitt physische Abfahrt und Ankunft, D, verspätet ja/nein, Erfassung beider
                 Datensätze, fehlende Ankunftsmeldung und welche Datensätze mehrdeutig sind
Gleiche Parameter und gleicher Seed geben dieselben Dateien, Byte für Byte. Die erzeugten
Einzeldinge liegen unter https://w3id.org/csp-o/example/e3#; die GS1-Kennungen nutzen das
Beispiel-Firmenpräfix 4012345 aus den GS1-Unterlagen.

Aufruf: python3 tools/generate_epcis_e3.py <ausgabeverzeichnis> [--seed 1] [--legs 2000]
            [--p-delay 0.10] [--p-capture 0.10] [--p-missing 0.03] [--p-split 0.03]
            [--fenster-tage 30]
"""
import argparse
import json
import random
import sys
import uuid
from datetime import datetime, timedelta, timezone
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

from rdflib import URIRef

sys.path.insert(0, str(Path(__file__).resolve().parent))
from generate_lots import Topology, static_part  # noqa: E402

CSPO = "https://w3id.org/csp-o#"
EX = "https://w3id.org/csp-o/example#"
GEN = "https://w3id.org/csp-o/example/e3#"
A = "<http://www.w3.org/1999/02/22-rdf-syntax-ns#type>"
EPCIS_CONTEXT = "https://ref.gs1.org/standards/epcis/2.0.0/epcis-context.jsonld"

EPOCH = datetime(1970, 1, 1, tzinfo=timezone.utc)
START = datetime(2026, 9, 1, tzinfo=timezone.utc)   # Beginn des Abfahrtsfensters
TOL = Decimal("0.25")                               # ?tol in I7
COMPANY = "4012345"                                 # GS1-Firmenpräfix (Beispiel aus den GS1-Unterlagen)

# Ware je Netz; was die Rösterei verlässt, ist Röstkaffee
COMMODITY = {"NetworkCoffeeNRW": "GreenCoffee", "NetworkBananaNRW": "Bananas"}
COMMODITY_FROM = {"RoasteryDuisburg": "RoastedCoffee"}
ITEM_REF = {"GreenCoffee": "010001", "RoastedCoffee": "010002", "Bananas": "010003"}   # Indikator + Artikel
LOT_KG = {"GreenCoffee": 19200, "RoastedCoffee": 15936, "Bananas": 21600}
COUNTRIES = ("Brazil", "Ecuador", "Germany")

DEFAULTS = {"seed": 1, "legs": 2000, "p_delay": 0.10, "p_capture": 0.10, "p_missing": 0.03,
            "p_split": 0.03, "window_days": 30}


# ---------------------------------------------------------------------------------------------------
#  Zeit und GS1-Kennungen
# ---------------------------------------------------------------------------------------------------

def to_minutes(t):
    """Minuten seit 1970 (UTC) eines Zeitpunkts mit Zeitzone."""
    return int((t - EPOCH).total_seconds() // 60)


def iso_utc(m):
    return (EPOCH + timedelta(minutes=m)).strftime("%Y-%m-%dT%H:%M:%SZ")


def iso_local(m, offset):
    """Zeitpunkt m (Minuten, UTC) in der Ortszeit mit Versatz offset (Minuten), etwa ...-03:00."""
    return (EPOCH + timedelta(minutes=m + offset)).strftime("%Y-%m-%dT%H:%M:%S") + fmt_offset(offset)


def fmt_offset(offset):
    sign = "+" if offset >= 0 else "-"
    return f"{sign}{abs(offset) // 60:02d}:{abs(offset) % 60:02d}"


def last_sunday(year, month):
    """Letzter Sonntag eines Monats, 01:00 UTC (Beginn bzw. Ende der Sommerzeit in der EU)."""
    first_next = datetime(year + (month == 12), month % 12 + 1, 1, 1, tzinfo=timezone.utc)
    d = first_next - timedelta(days=1)
    return d - timedelta(days=(d.weekday() - 6) % 7)


def utc_offset(country, m):
    """Versatz der Ortszeit in Minuten: Brasilien −03:00 (ohne Sommerzeit seit 2019), Ecuador −05:00,
    Deutschland MEZ/MESZ nach der EU-Regel. Ohne Land UTC."""
    if country == "Brazil":
        return -180
    if country == "Ecuador":
        return -300
    if country == "Germany":
        t = EPOCH + timedelta(minutes=m)
        return 120 if last_sunday(t.year, 3) <= t < last_sunday(t.year, 10) else 60
    return 0


def check_digit(body):
    """GS1-Prüfziffer (Modulo 10, von rechts abwechselnd × 3 und × 1)."""
    s = sum(int(c) * (3 if i % 2 == 0 else 1) for i, c in enumerate(reversed(body)))
    return str((10 - s % 10) % 10)


def gtin14(item_ref):
    """GTIN-14 aus Indikator + Artikelnummer (6 Stellen, Indikator vorn) und dem Firmenpräfix."""
    body = item_ref[0] + COMPANY + item_ref[1:]
    return body + check_digit(body)


def lgtin_uri(item_ref, lot):
    return f"urn:epc:class:lgtin:{COMPANY}.{item_ref}.{lot}"


def sscc_uri(serial):
    return f"urn:epc:id:sscc:{COMPANY}.0{serial:09d}"


def sscc18(serial):
    body = "0" + COMPANY + f"{serial:09d}"
    return body + check_digit(body)


def sgln_uri(k):
    return f"urn:epc:id:sgln:{COMPANY}.{k:05d}.0"


def due_minutes(hours):
    """Regellaufzeit × (1 + Toleranz) in ganzen Minuten, gerundet wie ROUND in I7."""
    return int((Decimal(str(hours)) * (1 + TOL) * 60).quantize(Decimal(1), rounding=ROUND_HALF_UP))


def whole(x):
    """Auf ganze Minuten, halbe aufgerundet."""
    return int(Decimal(repr(x)).quantize(Decimal(1), rounding=ROUND_HALF_UP))


def lit(s):
    return json.dumps(s, ensure_ascii=False)


# ---------------------------------------------------------------------------------------------------
#  Netz
# ---------------------------------------------------------------------------------------------------

class Netz:
    """Relationen der Beispielnetze zwischen zwei Anlagen, mit Netz, Ware, SGLN und Land der Anlagen."""

    def __init__(self, g):
        loc = lambda t: str(t)[len(EX):]
        topo = Topology(g)
        network = {loc(lane): loc(net) for net, lane in g.subject_objects(URIRef(CSPO + "hasLane"))}
        self.lanes = {}
        for name in sorted(topo.lanes):
            L = topo.lanes[name]
            if L["from"] and L["to"]:
                self.lanes[name] = dict(L, commodity=COMMODITY_FROM.get(L["from"], COMMODITY[network[name]]))
        self.names = sorted(self.lanes)
        facilities = sorted({L[k] for L in self.lanes.values() for k in ("from", "to")})
        self.sgln = {f: sgln_uri(k + 1) for k, f in enumerate(facilities)}
        self.country = {f: self._country(g, URIRef(EX + f)) for f in facilities}

    @staticmethod
    def _country(g, facility):
        """Das Land, in dem eine Anlage liegt (über cspo:locatedIn und cspo:partOfFacility)."""
        seen, todo = set(), [facility]
        while todo:
            x = todo.pop()
            if x in seen:
                continue
            seen.add(x)
            if str(x).startswith(EX) and str(x)[len(EX):] in COUNTRIES:
                return str(x)[len(EX):]
            todo += sorted(g.objects(x, URIRef(CSPO + "locatedIn"))) + sorted(g.objects(x, URIRef(CSPO + "partOfFacility")))
        return None


# ---------------------------------------------------------------------------------------------------
#  Erzeugung
# ---------------------------------------------------------------------------------------------------

def generate(out, seed=1, legs=2000, p_delay=0.10, p_capture=0.10, p_missing=0.03, p_split=0.03,
             window_days=30):
    """Schreibt stammdaten.nt, epcis.jsonld, sgln.json und wahrheit.json nach out; gibt die Zählung
    zurück."""
    if legs < 1:
        raise ValueError("legs muss mindestens 1 sein")
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    lines, g = static_part()
    net = Netz(g)
    # Eigene Zufallsfolgen je Faktor (Seed als Text: über SHA-512, unabhängig von PYTHONHASHSEED)
    rs = random.Random(f"e3:{seed}:struktur")      # Relation, Abfahrt, Teilung, Kennung, Packen, IDs
    rd = random.Random(f"e3:{seed}:verzoegerung")  # 2 Züge je Abschnitt
    rc = random.Random(f"e3:{seed}:erfassung")     # 4 Züge je Abschnitt
    rm = random.Random(f"e3:{seed}:fehlt")         # 1 Zug je Abschnitt
    start = to_minutes(START)
    window = window_days * 24 * 60

    def new_id():
        return f"urn:uuid:{uuid.UUID(int=rs.getrandbits(128), version=4)}"

    def local_time(facility, m):
        off = utc_offset(net.country[facility], m)
        return iso_local(m, off), fmt_offset(off)

    nt, events, truth = [], [], []
    stats = {"Abschnitte": 0, "Chargen": 0, "geteilte Chargen": 0, "davon nur LGTIN": 0,
             "Abschnitte verspätet": 0, "Ankunftsmeldung fehlt": 0, "Datensätze": 0,
             "davon spät erfasst": 0, "davon mehrdeutig": 0, "AggregationEvents": 0}
    n_leg = n_lot = 0
    while n_leg < legs:
        n_lot += 1
        split = rs.random() < p_split and legs - n_leg >= 2
        lane1 = net.names[rs.randrange(len(net.names))]
        dep = start + rs.randrange(window)
        variant = "LGTIN" if rs.random() < 0.5 else "SSCC"
        lanes = [lane1]
        if split:
            same_origin = [n for n in net.names if net.lanes[n]["from"] == net.lanes[lane1]["from"]]
            lanes.append(same_origin[rs.randrange(len(same_origin))])
            first = round(LOT_KG[net.lanes[lane1]["commodity"]] * rs.uniform(0.3, 0.7))
        commodity = net.lanes[lane1]["commodity"]
        lot_no = f"E3-{n_lot:06d}"
        lot = f"{GEN}Lot-{n_lot:06d}"
        lgtin = lgtin_uri(ITEM_REF[commodity], lot_no)
        nt += [f"<{lot}> {A} <{CSPO}MaterialLot> .",
               f"<{lot}> <{CSPO}ofCommodity> <{EX}{commodity}> .",
               f"<{lot}> <{CSPO}lotNumber> {lit(lot_no)} .",
               f"<{lot}> <{CSPO}gtin> {lit(gtin14(ITEM_REF[commodity]))} ."]
        stats["Chargen"] += 1
        stats["geteilte Chargen"] += split
        stats["davon nur LGTIN"] += split and variant == "LGTIN"
        total_kg = LOT_KG[commodity]
        group = []
        for part, lane in enumerate(lanes):
            n_leg += 1
            L = net.lanes[lane]
            kg = total_kg if not split else (first if part == 0 else total_kg - first)
            leg, cons = f"{GEN}Leg-{n_leg:06d}", f"{GEN}Cons-{n_leg:06d}"
            sscc = sscc_uri(n_leg)
            nt += [f"<{leg}> {A} <{CSPO}TransportLeg> .",
                   f"<{leg}> <{CSPO}hasTransportMode> <{CSPO}{L['mode']}> .",
                   f"<{leg}> <{CSPO}executesLane> <{EX}{lane}> .",
                   f"<{leg}> <{CSPO}departsFrom> <{EX}{L['from']}> .",
                   f"<{leg}> <{CSPO}arrivesAt> <{EX}{L['to']}> .",
                   f"<{leg}> <{CSPO}transportsGoods> <{cons}> .",
                   f"<{cons}> {A} <{CSPO}Consignment> .",
                   f"<{cons}> <{CSPO}includesLot> <{lot}> .",
                   f"<{cons}> <{CSPO}sscc> {lit(sscc18(n_leg))} ."]
            # Struktur: Packen vor der Abfahrt und die IDs, immer gezogen
            pack = dep - whole(rs.uniform(60, 720))
            pack_rec = pack + whole(rs.uniform(0, 10))
            ids = (new_id(), new_id(), new_id())
            # Physische Verzögerung
            u_flag, u_factor = rd.random(), rd.random()
            delayed = u_flag < p_delay
            factor = 1.3 + 0.7 * u_factor if delayed else 0.9 + 0.2 * u_factor
            arr = dep + whole(L["hours"] * factor * 60)
            due = dep + due_minutes(L["hours"])
            # Erfassung
            c = [rc.random() for _ in range(4)]
            capture = []
            for flag, size in ((c[0], c[1]), (c[2], c[3])):
                late = flag < p_capture
                capture.append((late, whole(120 + size * (48 * 60 - 120)) if late else whole(size * 10)))
            # Fehlende Ankunftsmeldung
            missing = rm.random() < p_missing

            when, off = local_time(L["from"], pack)
            events.append(({"type": "AggregationEvent", "eventTime": when, "eventTimeZoneOffset": off,
                            "recordTime": iso_utc(pack_rec), "eventID": ids[0], "parentID": sscc,
                            "childQuantityList": [{"epcClass": lgtin, "quantity": kg, "uom": "KGM"}],
                            "action": "ADD", "bizStep": "packing",
                            "readPoint": {"id": net.sgln[L["from"]]}}, pack_rec))
            stats["AggregationEvents"] += 1
            records = {}
            for kind, step, disp, fac, t, eid, (late, delay) in (
                    ("abfahrt", "departing", "in_transit", L["from"], dep, ids[1], capture[0]),
                    ("ankunft", "arriving", "in_progress", L["to"], arr, ids[2], capture[1])):
                if kind == "ankunft" and missing:
                    records[kind] = None
                    continue
                when, off = local_time(fac, t)
                ev = {"type": "ObjectEvent", "eventTime": when, "eventTimeZoneOffset": off,
                      "recordTime": iso_utc(t + delay), "eventID": eid}
                if variant == "SSCC":
                    ev["epcList"] = [sscc]
                else:
                    ev["quantityList"] = [{"epcClass": lgtin, "quantity": kg, "uom": "KGM"}]
                ev.update({"action": "OBSERVE", "bizStep": step, "disposition": disp,
                           "readPoint": {"id": net.sgln[fac]}})
                events.append((ev, t + delay))
                records[kind] = {"eventID": eid, "eventTime": iso_utc(t), "recordTime": iso_utc(t + delay),
                                 "erfassung_min": delay, "spaet_erfasst": late, "mehrdeutig": False}
                stats["Datensätze"] += 1
                stats["davon spät erfasst"] += late
            truth.append({"abschnitt": leg, "relation": EX + lane, "verkehrstraeger": L["mode"],
                          "regellaufzeit_h": L["hours"], "abgang": EX + L["from"], "ziel": EX + L["to"],
                          "charge": lot, "lgtin": lgtin, "sendung": cons, "sscc": sscc, "kennung": variant,
                          "geteilt_mit": None, "abfahrt": iso_utc(dep), "ankunft": iso_utc(arr),
                          "faellig": iso_utc(due), "verspaetet": arr > due,
                          "abfahrtsmeldung": records["abfahrt"], "ankunftsmeldung": records["ankunft"],
                          "ankunftsmeldung_fehlt": missing})
            group.append(truth[-1])
            stats["Abschnitte"] += 1
            stats["Abschnitte verspätet"] += arr > due
            stats["Ankunftsmeldung fehlt"] += missing
        if split:
            a, b = group
            a["geteilt_mit"], b["geteilt_mit"] = b["abschnitt"], a["abschnitt"]
            if variant == "LGTIN":
                # Beide Abschnitte befördern die Charge ab derselben Anlage: Die Abfahrten passen auf
                # beide, die Ankünfte nur, wenn auch die Bestimmungsanlage dieselbe ist.
                for leg_truth in group:
                    leg_truth["abfahrtsmeldung"]["mehrdeutig"] = True
                    stats["davon mehrdeutig"] += 1
                    if a["ziel"] == b["ziel"] and leg_truth["ankunftsmeldung"]:
                        leg_truth["ankunftsmeldung"]["mehrdeutig"] = True
                        stats["davon mehrdeutig"] += 1

    events.sort(key=lambda e: (e[1], e[0]["eventID"]))
    last = max(m for _, m in events)
    doc = {"@context": [EPCIS_CONTEXT], "type": "EPCISDocument", "schemaVersion": "2.0",
           "creationDate": iso_utc((last // 60 + 1) * 60), "epcisBody": {"eventList": [e for e, _ in events]}}
    params = {"seed": seed, "legs": legs, "p_delay": p_delay, "p_capture": p_capture, "p_missing": p_missing,
              "p_split": p_split, "fenster_tage": window_days, "fenster_beginn": iso_utc(start),
              "toleranz": float(TOL)}
    (out / "stammdaten.nt").write_text("\n".join(lines + nt) + "\n", encoding="utf-8")
    (out / "epcis.jsonld").write_text(json.dumps(doc, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    (out / "sgln.json").write_text(json.dumps({s: EX + f for f, s in sorted(net.sgln.items(), key=lambda x: x[1])},
                                              ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    (out / "wahrheit.json").write_text(json.dumps({"parameter": params, "zaehlung": stats, "abschnitte": truth},
                                                  ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return stats


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("out", help="Ausgabeverzeichnis")
    ap.add_argument("--seed", type=int, default=DEFAULTS["seed"])
    ap.add_argument("--legs", type=int, default=DEFAULTS["legs"], help="Zahl der Abschnitte (Standard %(default)s)")
    ap.add_argument("--p-delay", type=float, default=DEFAULTS["p_delay"], help="physisch verzögert (%(default)s)")
    ap.add_argument("--p-capture", type=float, default=DEFAULTS["p_capture"],
                    help="spät erfasst, je Datensatz (%(default)s)")
    ap.add_argument("--p-missing", type=float, default=DEFAULTS["p_missing"],
                    help="Ankunftsmeldung fehlt (%(default)s)")
    ap.add_argument("--p-split", type=float, default=DEFAULTS["p_split"],
                    help="Charge auf zwei Abschnitte geteilt (%(default)s)")
    ap.add_argument("--fenster-tage", type=int, default=DEFAULTS["window_days"],
                    help="Abfahrtsfenster in Tagen (%(default)s)")
    a = ap.parse_args()
    stats = generate(a.out, a.seed, a.legs, a.p_delay, a.p_capture, a.p_missing, a.p_split, a.fenster_tage)
    for k, v in stats.items():
        print(f"{k}: {v}", file=sys.stderr)


if __name__ == "__main__":
    main()
