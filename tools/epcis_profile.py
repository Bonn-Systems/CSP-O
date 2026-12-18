"""Referenzimplementierung des EPCIS-Anwendungsprofils (docs/epcis-profile.md), Zuordnungsregeln 1–5.

Bildet die ObjectEvents eines EPCIS-2.0-Dokuments (JSON-LD) mit action OBSERVE und bizStep departing
bzw. arriving auf cspo:EventRecord ab: cspo:eventTime, cspo:recordTime, cspo:hasBizStep (CBV-IRI),
cspo:readPoint (Anlage aus einer Zuordnungstabelle SGLN → Anlage) und cspo:epcisEventID.
cspo:recordsStartOf (departing) bzw. cspo:recordsEndOf (arriving) bekommt ein Datensatz nur, wenn
genau ein Abschnitt infrage kommt:
1. Die betroffenen Güter: Chargen über ihre LGTIN (quantityList, epcList), Sendungen über ihre SSCC
   (epcList).
2. Infrage kommen die Abschnitte (cspo:TransportLeg), die eines dieser Güter befördern
   (cspo:transportsGoods) oder eine Sendung, die eine der genannten Chargen umfasst
   (cspo:includesLot), und deren Abgangs- bzw. Bestimmungsanlage die Anlage des Lesepunkts ist oder
   sie enthält (cspo:partOfFacility, transitiv).
3. Genau ein Abschnitt: Zuordnung.
4. Mehrere: Nennt das Ereignis ein Ziel (destinationList, Typ location, SGLN), bleiben die Abschnitte
   mit dieser Bestimmungsanlage; bleibt dann genau einer, wird zugeordnet. Sonst bleibt der Datensatz
   ohne Zuordnung („mehrdeutig“).
5. Keiner: ohne Zuordnung („kein Abschnitt“; ohne bekannten Lesepunkt „Lesepunkt unbekannt“).
Ein Datensatz ohne Zuordnung wird mit Ereigniszeit gespeichert, dokumentiert aber keinen Abschnitt.

Lesart des Profils, wo der Text offen ist:
- Eine SSCC bezeichnet die Sendung, die sie in den Stammdaten trägt (cspo:sscc als SSCC-18). Wörtlich
  führen die Regeln 1 und 2 von der SSCC über die Aggregationsereignisse zu den Chargen und von dort zu
  allen Abschnitten, die „diese Chargen oder ihre Sendung“ befördern; bei einer auf zwei Sendungen
  verteilten Charge wären das beide Abschnitte, obwohl Regel 4 gerade die SSCC als Ausweg nennt. Die
  Aggregationsereignisse (ADD minus DELETE bis zur eventTime) nutzt diese Implementierung darum nur für
  eine SSCC, die in den Stammdaten keine Sendung hat.
- LGTIN → Charge über GTIN (cspo:gtin der Charge, GTIN-14) und Chargennummer (cspo:lotNumber); eine
  Charge ohne cspo:gtin passt über die Chargennummer allein.
- Abschnitte sind Einzeldinge von cspo:TransportLeg (oder einer seiner Verkehrsträger-Klassen), keine
  Transportketten. Die Stammdaten gelten als vorab bekannt; Zeiten der Abschnitte nutzt das Profil
  nicht.
- bizStep als CBV-Kurzform (departing), als URN (urn:epcglobal:cbv:bizstep:departing) oder als
  Web-URI (https://ref.gs1.org/cbv/BizStep-departing). Kennungen als EPC-URN; GS1 Digital Link wird
  nicht gelesen.
Andere Ereignistypen, andere Geschäftsschritte und action ≠ OBSERVE nimmt das Profil nicht auf.

Aufruf: python3 tools/epcis_profile.py <epcis.jsonld> <stammdaten.nt|ttl> <sgln.json> <aus.nt>
            [--basis https://w3id.org/csp-o/example/e3#]
"""
import argparse
import hashlib
import json
import sys
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from urllib.parse import unquote

from rdflib import Graph, URIRef
from rdflib.namespace import RDF

CSPO = "https://w3id.org/csp-o#"
CBV = "https://ref.gs1.org/cbv/"
XSD = "http://www.w3.org/2001/XMLSchema#"
BASE = "https://w3id.org/csp-o/example/e3#"
BIZSTEP_PREFIXES = ("urn:epcglobal:cbv:bizstep:", CBV + "BizStep-", "cbv:BizStep-", "gs1:BizStep-")
PROPERTY = {"departing": "recordsStartOf", "arriving": "recordsEndOf"}
LEG_CLASSES = tuple(CSPO + c for c in ("TransportLeg", "RoadLeg", "RailLeg", "MaritimeLeg", "InlandWaterwayLeg",
                                       "AirLeg"))
ATTACHED, AMBIGUOUS, NO_LEG, NO_READ_POINT = "zugeordnet", "mehrdeutig", "kein Abschnitt", "Lesepunkt unbekannt"


@dataclass
class Record:
    """Ein abgebildeter Datensatz: Ereignis, Kandidaten nach Regel 2 und das Ergebnis."""
    event_id: str
    iri: str
    biz_step: str            # departing | arriving
    event_time: str          # lexikalisch wie im Dokument
    record_time: str | None
    read_point: str | None   # Anlage
    candidates: tuple        # Abschnitte nach Regel 2, sortiert
    leg: str | None          # zugeordneter Abschnitt
    status: str              # ATTACHED, AMBIGUOUS, NO_LEG oder NO_READ_POINT

    @property
    def prop(self):
        return PROPERTY[self.biz_step]


# ---------------------------------------------------------------------------------------------------
#  GS1-Kennungen
# ---------------------------------------------------------------------------------------------------

def check_digit(body):
    s = sum(int(c) * (3 if i % 2 == 0 else 1) for i, c in enumerate(reversed(body)))
    return str((10 - s % 10) % 10)


def parse_epc(uri):
    """('lgtin', (GTIN-14, Charge)) oder ('sscc', SSCC-18) einer EPC-URN; sonst (None, None)."""
    if not isinstance(uri, str):
        return None, None
    if uri.startswith("urn:epc:class:lgtin:"):
        parts = uri[len("urn:epc:class:lgtin:"):].split(".", 2)
        if len(parts) == 3 and (parts[0] + parts[1]).isdigit() and len(parts[0] + parts[1]) == 13:
            body = parts[1][0] + parts[0] + parts[1][1:]
            return "lgtin", (body + check_digit(body), unquote(parts[2]))
    if uri.startswith("urn:epc:id:sscc:"):
        parts = uri[len("urn:epc:id:sscc:"):].split(".")
        if len(parts) == 2 and (parts[0] + parts[1]).isdigit() and len(parts[0] + parts[1]) == 17:
            body = parts[1][0] + parts[0] + parts[1][1:]
            return "sscc", body + check_digit(body)
    return None, None


def biz_step(value):
    if not isinstance(value, str):
        return None
    for prefix in BIZSTEP_PREFIXES:
        if value.startswith(prefix):
            return value[len(prefix):]
    return value


def instant(lexical):
    return datetime.fromisoformat(lexical)


# ---------------------------------------------------------------------------------------------------
#  Stammdaten und Aggregationen
# ---------------------------------------------------------------------------------------------------

class Stammdaten:
    """Indizes über die Stammdaten: Chargen nach LGTIN, Sendungen nach SSCC, Sendungen je Charge,
    Abschnitte je Gut, Abgangs- und Bestimmungsanlage je Abschnitt, Anlagen, die eine Anlage enthalten."""

    def __init__(self, g):
        c = lambda x: URIRef(CSPO + x)
        self.lots = defaultdict(set)              # (GTIN-14 oder None, Chargennummer) → Chargen
        for lot, number in g.subject_objects(c("lotNumber")):
            gtin = g.value(lot, c("gtin"))
            self.lots[(str(gtin) if gtin is not None else None, str(number))].add(str(lot))
        self.consignments = defaultdict(set)      # SSCC-18 → Sendungen
        for cons, code in g.subject_objects(c("sscc")):
            self.consignments[str(code)].add(str(cons))
        self.containing = defaultdict(set)        # Charge → Sendungen, die sie umfassen
        for cons, lot in g.subject_objects(c("includesLot")):
            self.containing[str(lot)].add(str(cons))
        legs = {str(s) for k in LEG_CLASSES for s in g.subjects(RDF.type, URIRef(k))}
        self.legs_by_goods = defaultdict(set)
        for leg, goods in g.subject_objects(c("transportsGoods")):
            if str(leg) in legs:
                self.legs_by_goods[str(goods)].add(str(leg))
        self.departs = {str(s): str(o) for s, o in g.subject_objects(c("departsFrom")) if str(s) in legs}
        self.arrives = {str(s): str(o) for s, o in g.subject_objects(c("arrivesAt")) if str(s) in legs}
        parents = defaultdict(set)
        for a, b in g.subject_objects(c("partOfFacility")):
            parents[str(a)].add(str(b))
        self._parents, self._within = parents, {}

    def lots_for(self, gtin, number):
        return self.lots.get((gtin, number), set()) | self.lots.get((None, number), set())

    def within(self, facility):
        """Die Anlage selbst und alle Anlagen, die sie enthalten."""
        if facility not in self._within:
            seen, todo = set(), [facility]
            while todo:
                x = todo.pop()
                if x not in seen:
                    seen.add(x)
                    todo += self._parents.get(x, ())
            self._within[facility] = seen
        return self._within[facility]


class Aggregationen:
    """Inhalt der Ladeeinheiten aus AggregationEvents (ADD/DELETE, parentID = SSCC), für Regel 1."""

    def __init__(self, events):
        self.by_parent = defaultdict(list)
        for ev in events:
            if ev.get("type") != "AggregationEvent" or ev.get("action") not in ("ADD", "DELETE"):
                continue
            kind, sscc = parse_epc(ev.get("parentID"))
            if kind != "sscc" or "eventTime" not in ev:
                continue
            children = [q.get("epcClass") for q in ev.get("childQuantityList", [])] + list(ev.get("childEPCs", []))
            lgtins = {key for k, key in map(parse_epc, children) if k == "lgtin"}
            self.by_parent[sscc].append((instant(ev["eventTime"]), ev["action"], lgtins))
        for v in self.by_parent.values():
            v.sort(key=lambda x: (x[0], x[1] == "ADD"))

    def content(self, sscc, at):
        """LGTINs in der Ladeeinheit zur Zeit at (ADD minus DELETE bis dahin)."""
        inside = set()
        for t, action, lgtins in self.by_parent.get(sscc, ()):
            if t > at:
                break
            inside = inside | lgtins if action == "ADD" else inside - lgtins
        return inside


# ---------------------------------------------------------------------------------------------------
#  Abbildung
# ---------------------------------------------------------------------------------------------------

def event_list(doc):
    """Die Ereignisse eines EPCISDocument oder EPCISQueryDocument."""
    body = doc.get("epcisBody", {})
    if "eventList" in body:
        return body["eventList"]
    return body.get("queryResults", {}).get("resultsBody", {}).get("eventList", [])


def record_iri(ev, base):
    eid = ev.get("eventID")
    if isinstance(eid, str) and eid.startswith("urn:uuid:"):
        return f"{base}Evt-{eid[len('urn:uuid:'):]}"
    key = eid if isinstance(eid, str) else json.dumps(ev, sort_keys=True, ensure_ascii=False)
    return f"{base}Evt-{hashlib.sha256(key.encode()).hexdigest()[:32]}"


def goods(ev, master, aggregations):
    """Regel 1: die genannten Güter, Chargen samt der Sendungen, die sie umfassen."""
    found = set()

    def add_lot(gtin, number):
        for lot in master.lots_for(gtin, number):
            found.add(lot)
            found.update(master.containing.get(lot, ()))

    ids = list(ev.get("epcList", [])) + [q.get("epcClass") for q in ev.get("quantityList", [])]
    for uri in ids:
        kind, key = parse_epc(uri)
        if kind == "lgtin":
            add_lot(*key)
        elif kind == "sscc":
            if master.consignments.get(key):
                found.update(master.consignments[key])
            else:
                for gtin, number in aggregations.content(key, instant(ev["eventTime"])):
                    add_lot(gtin, number)
    return found


def map_events(doc, master, sgln, base=BASE):
    """Die Datensätze (Record) der departing- und arriving-ObjectEvents eines Dokuments, in
    Dokumentreihenfolge."""
    events = event_list(doc)
    aggregations = Aggregationen(events)
    out = []
    for ev in events:
        step = biz_step(ev.get("bizStep"))
        if ev.get("type") != "ObjectEvent" or ev.get("action") != "OBSERVE" or step not in PROPERTY:
            continue
        facility = sgln.get((ev.get("readPoint") or {}).get("id"))
        candidates = ()
        if facility is not None:
            place = master.departs if step == "departing" else master.arrives
            here = master.within(facility)
            legs = {leg for g in goods(ev, master, aggregations) for leg in master.legs_by_goods.get(g, ())}
            candidates = tuple(sorted(leg for leg in legs if place.get(leg) in here))
        chosen = candidates
        if len(chosen) > 1:
            targets = {sgln.get(d.get("destination")) for d in ev.get("destinationList", [])
                       if d.get("type") in ("location", "urn:epcglobal:cbv:sdt:location", CBV + "SDT-location")}
            targets.discard(None)
            if targets:
                chosen = tuple(leg for leg in chosen if any(master.arrives.get(leg) in master.within(t) for t in targets))
        leg = chosen[0] if len(chosen) == 1 else None
        if len(chosen) == 1:
            status = ATTACHED
        elif len(chosen) > 1:
            status = AMBIGUOUS
        else:
            status = NO_READ_POINT if facility is None else NO_LEG
        out.append(Record(event_id=ev.get("eventID"), iri=record_iri(ev, base), biz_step=step,
                          event_time=ev["eventTime"], record_time=ev.get("recordTime"), read_point=facility,
                          candidates=candidates, leg=leg, status=status))
    return out


def ntriples(records):
    """N-Triples-Zeilen der Datensätze; ohne Zuordnung ohne cspo:recordsStartOf/-EndOf, aber mit
    cspo:leftUnattached true (Regeln 4 und 5), damit die Shapes den Datensatz annehmen."""
    lit = lambda s: json.dumps(s, ensure_ascii=False)
    lines = []
    for r in records:
        s = f"<{r.iri}>"
        lines.append(f"{s} <http://www.w3.org/1999/02/22-rdf-syntax-ns#type> <{CSPO}EventRecord> .")
        if r.event_id:
            lines.append(f"{s} <{CSPO}epcisEventID> {lit(r.event_id)} .")
        lines.append(f"{s} <{CSPO}eventTime> {lit(r.event_time)}^^<{XSD}dateTime> .")
        if r.record_time:
            lines.append(f"{s} <{CSPO}recordTime> {lit(r.record_time)}^^<{XSD}dateTime> .")
        lines.append(f"{s} <{CSPO}hasBizStep> <{CBV}BizStep-{r.biz_step}> .")
        if r.read_point:
            lines.append(f"{s} <{CSPO}readPoint> <{r.read_point}> .")
        if r.leg:
            lines.append(f"{s} <{CSPO}{r.prop}> <{r.leg}> .")
        else:
            lines.append(f"{s} <{CSPO}leftUnattached> \"true\"^^<{XSD}boolean> .")
    return lines


def map_files(epcis_path, master_path, sgln_path, out_path=None, base=BASE):
    """Liest Dokument, Stammdaten und SGLN-Tabelle, schreibt die Datensätze (falls out_path) und gibt
    sie zurück."""
    doc = json.loads(Path(epcis_path).read_text(encoding="utf-8"))
    g = Graph().parse(master_path)
    sgln = json.loads(Path(sgln_path).read_text(encoding="utf-8"))
    records = map_events(doc, Stammdaten(g), sgln, base)
    if out_path:
        Path(out_path).write_text("\n".join(ntriples(records)) + "\n", encoding="utf-8")
    return records


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("epcis", help="EPCIS-2.0-Dokument (JSON-LD)")
    ap.add_argument("stammdaten", help="CSP-O-Stammdaten (N-Triples oder Turtle)")
    ap.add_argument("sgln", help="Zuordnungstabelle SGLN → Anlage (JSON)")
    ap.add_argument("aus", help="Datensätze (N-Triples)")
    ap.add_argument("--basis", default=BASE, help="Namensraum der Datensätze (Standard %(default)s)")
    a = ap.parse_args()
    records = map_files(a.epcis, a.stammdaten, a.sgln, a.aus, a.basis)
    counts = Counter(r.status for r in records)
    parts = ", ".join(f"{counts[s]} {s}" for s in (ATTACHED, AMBIGUOUS, NO_LEG, NO_READ_POINT))
    print(f"{len(records)} Datensätze: {parts}", file=sys.stderr)


if __name__ == "__main__":
    main()
