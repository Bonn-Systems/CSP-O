"""Synthetische Ausführungsgraphen für E4: N Chargen über der Topologie des laufenden Beispiels.

E4 im Paper misst die Prüfungen auf Ausführungsgraphen mit 10^2 bis 10^5 Chargen. Dieses Skript
erzeugt sie als N-Triples, ohne owl:imports (für HermiT wird die TBox davorgehängt).

Übernommen aus csp-o-examples.ttl und csp-o-resilience-examples.ttl wird alles außer der
Ausführungsebene: Muster (Kaffee, Banane), Netzwerke (Kaffee über CTH mit Schiene und Straße
Zolllager–Rösterei, Banane über CTA und CTB), geplante Ströme und Bedarfe, Akteure, Orte, Anlagen,
Transportmittel, Ladungsträger, Kritikalitätseinstufungen und die Klassen der Domänenerweiterung
(ex:Roasting, ex:Ripening …). Weg fallen die Aktivitäten, Güter und Ereignisdatensätze der Beispiele
(alles unter cspo:SupplyChainActivity, cspo:Goods, cspo:EventRecord), die Ist-Ströme, die
Störereignisse samt Wirkungen und die Ontologie-Köpfe. Laufzeiten und Anlagen der Relationen liest das
Skript aus den Beispielen.

Neu erzeugt wird, nach dem Vorbild der Beispielchargen:
- Kaffee wie Charge 4711: Ernte, Vorlauf, Stuffing, intermodale Kette Santos–Hamburg mit Sendung,
  Umschlag am CTH und Nachlauf, Stripping, Zolllager, Überlassung, Schiene (70 %) oder Straße zur
  Rösterei, Röstung und Verpackung (Transformationen), Distribution, Verkauf. Drei Chargen.
- Banane wie Charge 088: intermodale Kette Guayaquil–CTA (weiter auf der Schiene) oder –CTB (weiter
  auf der Straße) nach Köln mit Umschlag, Stripping, Reifung (Konditionierung), Sortierung und
  Verpackung (Transformation), Distribution zum Zentrallager, Verkauf. Zwei Chargen.
- N ist genau die Zahl der cspo:MaterialLot: N = 3 × Kaffee + 2 × Banane, Ausführungen je etwa zur
  Hälfte, in zufälliger Folge.
- Zeit: 20 Ausführungen je Tag, Beginn gleichverteilt. Das Fenster wächst mit N und endet 100 Tage
  vor dem Stichzeitpunkt von I7 (19.09.2026, 18:00 MESZ); alle Ausführungen sind bis dahin
  abgeschlossen. Die Dichte je Tag ist so von N unabhängig: Ab etwa 10^3 Chargen (Fenster länger als
  eine Kette) trifft eine Störung im Mittel gleich viele Aktivitäten, und die Zahl der Expositionen
  wächst linear mit N.
- Ereignisdatensätze (EPCIS departing/arriving) für Abfahrt und Ankunft jedes Abschnitts,
  Erfassungsort = Abgangs- bzw. Bestimmungsanlage, Zeit = Beginn bzw. Ende des Abschnitts. 3 % der
  Abschnitte brauchen 130–200 % der Regellaufzeit (I7: verspätet), bei 1 % fehlt die Ankunftsmeldung
  (I7: überfällig); sonst 90–115 %.
- Je 100 Ausführungen ein Störereignis (0,2 je Tag, im Mittel knapp 4 je genutztem Netzelement und
  Jahr), mindestens zwei, jedes mit einer Wirkung. Die Wirkung liegt auf dem
  Element (Knoten oder Relation) einer zufällig gezogenen Aktivität und überlappt sie zeitlich,
  trifft also sicher etwas (R2, I4). Wie im Beispiel trifft das erste Ereignis eine Relation mit
  Ausweichrelation (I5), das zweite ein Terminal. Streik → Kapazitätsminderung am Knoten
  (Restkapazität 20–60 % der Kapazität des Knotens, in deren Einheit und Bezugsperiode), Sperrung →
  Ausfall einer Landrelation, Sturm → Wirkung auf eine Seerelation.
- Transportmittel aus Pools (Lkw, Züge, Schiffe, Wechselbrücken), die mit N wachsen; Container und
  Reefer je Ausführung, mit gültiger Prüfziffer nach ISO 6346, Schiffe mit gültiger IMO-Nummer.

Gleiches N und gleicher Seed geben dieselbe Datei, Byte für Byte. Die erzeugten Einzeldinge liegen
unter https://w3id.org/csp-o/example/e4#.

Aufruf: python3 tools/generate_lots.py <N> <aus.nt> [--seed 1] [--ausfuehrungen-je-stoerung 100]
"""
import argparse
import hashlib
import math
import random
import sys
import uuid
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

from rdflib import BNode, Graph, URIRef
from rdflib.namespace import OWL, RDF, RDFS

ROOT = Path(__file__).resolve().parent.parent
CSPO = "https://w3id.org/csp-o#"
EX = "https://w3id.org/csp-o/example#"
GEN = "https://w3id.org/csp-o/example/e4#"
IOF = "https://spec.industrialontologies.org/ontology/construct/"
CBV = "https://ref.gs1.org/cbv/"
XSD = "http://www.w3.org/2001/XMLSchema#"
EXAMPLES = ("csp-o-examples.ttl", "csp-o-resilience-examples.ttl")
# Die Klassenhierarchie, nach der die Ausführungsebene der Beispiele erkannt wird
HIERARCHY = ("csp-o-core.ttl", "csp-o-resilience.ttl")
DROP_ROOTS = {URIRef(CSPO + c) for c in ("SupplyChainActivity", "Goods", "EventRecord", "DisruptiveEvent",
                                         "DisruptionImpact")} | {OWL.Ontology}

NOW = datetime(2026, 9, 19, 16, 0, tzinfo=timezone.utc)   # ?now in I7 (18:00 MESZ)
LAST_START = NOW - timedelta(days=100)
PER_DAY = 20            # Ausführungen je Tag
EXEC_PER_EVENT = 100    # Ausführungen je Störereignis
MIN_EVENTS = 2
P_LATE = 0.03
P_MISSING_ARRIVAL = 0.01
P_COFFEE_ROAD = 0.3     # Kaffee Zolllager → Rösterei auf der Straße statt der Schiene
P_BANANA_CTB = 0.5

A = "<http://www.w3.org/1999/02/22-rdf-syntax-ns#type>"
LABEL = "<http://www.w3.org/2000/01/rdf-schema#label>"


def C(x):
    return f"<{CSPO}{x}>"


def X(x):
    return f"<{EX}{x}>"


def G(x):
    return f"<{GEN}{x}>"


def I(x):
    return f"<{IOF}{x}>"


def dt(t):
    return f'"{t.strftime("%Y-%m-%dT%H:%M:%SZ")}"^^<{XSD}dateTime>'


def dec(v, places=2):
    return f'"{v:.{places}f}"^^<{XSD}decimal>'


def text(v):
    return f'"{v}"'


def de(v):
    return f'"{v}"@de'


def minutes(t):
    """t auf die Minute gerundet (Zeiten und Dauern in ganzen Minuten, damit I7 eindeutig bleibt)."""
    return t.replace(second=0, microsecond=0) + timedelta(minutes=1 if t.second >= 30 else 0)


def hours(h):
    return timedelta(minutes=round(h * 60))


def iso6346(owner, serial):
    """Containernummer mit Prüfziffer (ISO 6346): Eigentümer (4 Buchstaben, auf U), 6 Ziffern, Prüfziffer."""
    values, v = {}, 10
    for ch in "ABCDEFGHIJKLMNOPQRSTUVWXYZ":
        if v % 11 == 0:
            v += 1
        values[ch] = v
        v += 1
    code = f"{owner}{serial:06d}"
    s = sum((values[c] if c.isalpha() else int(c)) * 2 ** i for i, c in enumerate(code))
    return code + str(s % 11 % 10)


def imo(base):
    """IMO-Nummer mit Prüfziffer: Summe der ersten sechs Ziffern mal 7 … 2, letzte Stelle."""
    d = f"{base:06d}"
    return d + str(sum(int(c) * w for c, w in zip(d, range(7, 1, -1))) % 10)


# ---------------------------------------------------------------------------------------------------
#  Übernommener Teil der Beispiele
# ---------------------------------------------------------------------------------------------------

def static_part():
    """(sortierte N-Triples-Zeilen, Graph) der Beispiele ohne Ausführungsebene, Ist-Ströme und Störungen.
    Leere Knoten bekommen feste Namen aus ihrem Inhalt, damit die Ausgabe nicht vom Lauf abhängt."""
    g = Graph()
    for f in EXAMPLES:
        g.parse(ROOT / f)
    direct = defaultdict(set)
    for f in HIERARCHY:
        h = Graph().parse(ROOT / f)
        for c, d in h.subject_objects(RDFS.subClassOf):
            if isinstance(d, URIRef):
                direct[c].add(d)
    for c, d in g.subject_objects(RDFS.subClassOf):
        if isinstance(d, URIRef):
            direct[c].add(d)
    memo = {}

    def ancestors(c):
        if c not in memo:
            memo[c] = set()
            out = set(direct.get(c, ()))
            for d in list(out):
                out |= ancestors(d)
            memo[c] = out
        return memo[c]

    drop = {s for s, t in g.subject_objects(RDF.type) if t in DROP_ROOTS or ancestors(t) & DROP_ROOTS}
    drop |= set(g.subjects(URIRef(CSPO + "hasFlowStatus"), URIRef(CSPO + "Actual")))
    for t in list(g):
        if t[0] in drop or t[2] in drop:
            g.remove(t)
    while True:   # leere Knoten, auf die nichts mehr zeigt (Mengen der entfernten Chargen …)
        orphans = {s for s in set(g.subjects()) if isinstance(s, BNode) and next(g.subjects(None, s), None) is None}
        if not orphans:
            break
        for b in orphans:
            g.remove((b, None, None))

    def key(b):
        inc = sorted(f"{s.n3()} {p.n3()}" for s, p in g.subject_predicates(b))
        out = sorted(f"{p.n3()} {o.n3() if not isinstance(o, BNode) else '[]'}" for p, o in g.predicate_objects(b))
        return hashlib.md5("|".join(inc + out).encode()).hexdigest()[:16]
    names, seen = {}, defaultdict(int)
    for b in sorted({t for tr in g for t in (tr[0], tr[2]) if isinstance(t, BNode)}, key=key):
        k = key(b)
        names[b] = BNode(f"s{k}{seen[k] or ''}")
        seen[k] += 1
    canon = Graph()
    for s, p, o in g:
        canon.add((names.get(s, s), p, names.get(o, o)))
    lines = sorted(line for line in canon.serialize(format="nt").splitlines() if line.strip())
    return lines, canon


class Topology:
    """Relationen, Knoten und Kapazitäten aus dem übernommenen Teil."""

    def __init__(self, g):
        c = lambda x: URIRef(CSPO + x)
        local = lambda t: str(t)[len(EX):]
        self.lanes, self.nodes, self.capacity = {}, {}, {}
        # Relationen mit Ausweichrelation (wie R1: gleiches Netz, gleicher Übergang) und Terminals
        by_transition = defaultdict(set)
        for net, lane in g.subject_objects(c("hasLane")):
            for t in g.objects(lane, c("conformsToTransition")):
                by_transition[(net, t)].add(local(lane))
        self.with_alternative = {lane for lanes in by_transition.values() if len(lanes) > 1 for lane in lanes}
        self.terminals = {local(n) for n in g.subjects(RDF.type, c("TransshipmentNode"))}
        for n in set(g.subjects(c("representsFacility"), None)) | set(g.subjects(c("representsArea"), None)):
            if str(n).startswith(EX):
                f = g.value(n, c("representsFacility"))
                self.nodes[local(n)] = {"facility": local(f) if f is not None else None,
                                        "types": {str(t) for t in g.objects(n, RDF.type)}}
        for lane in g.subjects(RDF.type, c("Lane")):
            a, b = g.value(lane, c("fromNode")), g.value(lane, c("toNode"))
            self.lanes[local(lane)] = {
                "mode": str(g.value(lane, c("hasTransportMode")))[len(CSPO):],
                "hours": float(g.value(lane, c("transitTimeHours"))),
                "from": self.nodes[local(a)]["facility"], "to": self.nodes[local(b)]["facility"]}
        for el, q in g.subject_objects(c("hasCapacity")):
            if str(el).startswith(EX) and (local(el) in self.nodes or local(el) in self.lanes):
                period = g.value(q, c("perPeriod"))
                self.capacity[local(el)] = (float(g.value(q, c("numericValue"))),
                                            str(g.value(q, c("hasUnit")))[len(CSPO):],
                                            str(period)[len(CSPO):] if period is not None else None)


# ---------------------------------------------------------------------------------------------------
#  Erzeugter Teil
# ---------------------------------------------------------------------------------------------------

class Generator:
    def __init__(self, fh, topo, rng, executions):
        self.fh, self.topo, self.rng = fh, topo, rng
        self.buf, self.triples, self.qv = [], 0, 0
        self.activities = []   # (Element, ist Relation, Beginn, Ende) für die Störungen
        self.stats = defaultdict(int)
        e = executions
        self.trucks = [G(f"Truck-{k:04d}") for k in range(5 + e // 10)]
        self.trains = [G(f"Train-{k:03d}") for k in range(2 + e // 100)]
        self.swapbodies = [G(f"SwapBody-{k:04d}") for k in range(5 + e // 20)]
        self.vessels_br = [G(f"Vessel-BR-{k:03d}") for k in range(2 + e // 400)]
        self.vessels_ec = [G(f"Vessel-EC-{k:03d}") for k in range(2 + e // 400)]

    def t(self, s, p, o):
        self.buf.append(f"{s} {p} {o} .\n")
        self.triples += 1
        if len(self.buf) >= 100000:
            self.flush()

    def flush(self):
        self.fh.write("".join(self.buf))
        self.buf = []

    def quantity(self, s, prop, value, unit, period=None, places=2):
        self.qv += 1
        q = f"_:q{self.qv}"
        self.t(s, C(prop), q)
        self.t(q, A, C("QuantityValue"))
        self.t(q, C("numericValue"), dec(value, places))
        self.t(q, C("hasUnit"), C(unit))
        if period:
            self.t(q, C("perPeriod"), C(period))

    def pools(self):
        for v in self.trucks:
            self.t(v, A, C("RoadVehicle"))
            self.t(v, C("operatesInMode"), C("Road"))
        for v in self.trains:
            self.t(v, A, C("RailVehicle"))
            self.t(v, C("operatesInMode"), C("Rail"))
        for v in self.swapbodies:
            self.t(v, A, C("SwapBody"))
        for k, v in enumerate(self.vessels_br + self.vessels_ec):
            self.t(v, A, C("SeaVessel"))
            self.t(v, LABEL, de(f"MV Synthetic {k + 1:03d} (fiktiv)"))
            self.t(v, C("imoNumber"), text(imo(970000 + k)))
            self.t(v, C("operatesInMode"), C("Maritime"))

    def lot(self, iri, label, commodity, number, value, unit, places=2):
        self.t(iri, A, C("MaterialLot"))
        self.t(iri, LABEL, de(label))
        self.t(iri, C("ofCommodity"), X(commodity))
        self.t(iri, C("lotNumber"), text(number))
        self.quantity(iri, "hasQuantity", value, unit, places=places)
        self.stats["Chargen"] += 1

    def stationary(self, iri, types, start, end, facility, node, performer, nxt=None, **objects):
        """Aktivität an einer Anlage, die einen Knoten ausführt; objects: Property → Wert oder Werte."""
        for c in types:
            self.t(iri, A, c)
        self.t(iri, C("occursAtFacility"), X(facility))
        self.t(iri, C("executesNode"), X(node))
        self.t(iri, C("performedBy"), X(performer))
        for p, vs in objects.items():
            for v in (vs if isinstance(vs, (list, tuple)) else [vs]):
                self.t(iri, C(p), v)
        self.t(iri, C("startTime"), dt(start))
        self.t(iri, C("endTime"), dt(end))
        if nxt:
            self.t(iri, C("nextStep"), nxt)
        self.activities.append((node, False, start, end))

    def leg(self, iri, lane, legtype, start, means, carrier, goods, carriers=(), nxt=None):
        """Transportabschnitt auf einer Relation, mit Ereignisdatensätzen; gibt das Ende zurück."""
        L = self.topo.lanes[lane]
        late = self.rng.random() < P_LATE
        factor = self.rng.uniform(1.3, 2.0) if late else self.rng.uniform(0.9, 1.15)
        end = start + hours(L["hours"] * factor)
        self.t(iri, A, C("TransportLeg"))
        self.t(iri, C("hasTransportMode"), C(L["mode"]))
        self.t(iri, C("hasLegType"), C(legtype))
        self.t(iri, C("departsFrom"), X(L["from"]))
        self.t(iri, C("arrivesAt"), X(L["to"]))
        self.t(iri, C("executesLane"), X(lane))
        self.t(iri, C("usesTransportMeans"), means)
        for lc in carriers:
            self.t(iri, C("usesLoadCarrier"), lc)
        self.t(iri, C("carrier"), X(carrier))
        self.t(iri, C("transportsGoods"), goods)
        self.t(iri, C("startTime"), dt(start))
        self.t(iri, C("endTime"), dt(end))
        if nxt:
            self.t(iri, C("nextStep"), nxt)
        self.activities.append((lane, True, start, end))
        self.stats["Abschnitte"] += 1
        self.stats["Abschnitte verspätet"] += late
        base = iri[:-1]
        self.event(base + '-ab>', "recordsStartOf", iri, "departing", L["from"], start)
        if self.rng.random() < P_MISSING_ARRIVAL:
            self.stats["Ankunftsmeldung fehlt"] += 1
        else:
            self.event(base + '-an>', "recordsEndOf", iri, "arriving", L["to"], end)
        return end

    def event(self, iri, prop, leg, bizstep, facility, time):
        self.t(iri, A, C("EventRecord"))
        self.t(iri, C(prop), leg)
        self.t(iri, C("hasBizStep"), f"<{CBV}BizStep-{bizstep}>")
        self.t(iri, C("readPoint"), X(facility))
        self.t(iri, C("eventTime"), dt(time))
        self.t(iri, C("epcisEventID"), text(f"urn:uuid:{uuid.UUID(int=self.rng.getrandbits(128), version=4)}"))
        self.stats["Ereignisdatensätze"] += 1

    def u(self, a, b):
        return self.rng.uniform(a, b)

    def coffee(self, i, start):
        """Eine Kaffee-Ausführung nach Charge 4711; start = Abfahrt des Vorlaufs."""
        r, P = self.rng, f"K{i:06d}"
        n = lambda x: G(f"{P}-{x}")
        year = start.year
        sacks = r.randint(250, 320)
        gc_t = sacks * 0.06
        rc_t = round(gc_t * 0.83, 2)
        self.lot(n("GC"), f"Rohkaffee-Charge BR-MG-{year}-{i:06d}", "GreenCoffee", f"BR-MG-{year}-{i:06d}", gc_t, "Tonne")
        self.lot(n("RC"), f"Röstkaffee-Charge RRR-{year}-{i:06d}", "RoastedCoffee", f"RRR-{year}-{i:06d}", rc_t, "Tonne")
        self.lot(n("RCP"), f"Röstkaffee 500 g, Charge RRR-{year}-{i:06d}-P", "RoastedCoffee", f"RRR-{year}-{i:06d}-P",
                 round(rc_t * 2000), "Piece", places=1)
        self.t(n("Cons"), A, C("Consignment"))
        self.t(n("Cons"), C("includesLot"), n("GC"))
        ctr = n("Ctr")
        self.t(ctr, A, I("FreightContainer"))
        self.t(ctr, C("containerNumber"), text(iso6346("CSPU", i)))
        truck = lambda: r.choice(self.trucks)

        hv_end = minutes(start - timedelta(days=self.u(1, 8)))
        hv_start = minutes(hv_end - timedelta(days=self.u(20, 40)))
        self.stationary(n("Harvest"), [C("PrimaryProduction")], hv_start, hv_end, "FarmBV", "N_Farm", "FazendaBoaVista",
                        nxt=n("TC0"), hasMaterialOutput=n("GC"))
        self.chain(n("TC0"), [n("Leg0")], "FarmBV", "TerminalSantos", "FazendaBoaVista", "ExportadoraSantos", n("GC"),
                   nxt=n("Stuffing"))
        t = self.leg(n("Leg0"), "L_Farm_Santos", "PreCarriage", start, truck(), "TransportesMineiros", n("GC"))
        s = minutes(t + timedelta(days=self.u(2, 8)))
        e = s + hours(3)
        self.stationary(n("Stuffing"), [C("ConsolidationActivity")], s, e, "TerminalSantos", "N_Santos",
                        "ExportadoraSantos", nxt=n("TC1"), handles=n("GC"), usesLoadCarrier=ctr)
        self.chain(n("TC1"), [n("Leg1"), n("Leg2")], "TerminalSantos", "BondedWHHamburg", "ExportadoraSantos",
                   "ImporterHanse", n("Cons"), intermodal=True, transshipment=n("TS1"), carrier=ctr, nxt=n("Stripping"))
        s = minutes(e + timedelta(days=self.u(3, 7)))
        t = self.leg(n("Leg1"), "L_Santos_CTH", "MainCarriage", s, r.choice(self.vessels_br), "ShippingLineAtlantic",
                     n("Cons"), carriers=[ctr], nxt=n("TS1"))
        e = t + hours(self.u(12, 48))
        self.stationary(n("TS1"), [C("TransshipmentActivity")], t, e, "CTHamburg", "N_CTH", "TerminalOperatorHH",
                        nxt=n("Leg2"), fromLeg=n("Leg1"), toLeg=n("Leg2"), usesLoadCarrier=ctr)
        t = self.leg(n("Leg2"), "L_CTH_Bonded", "OnCarriage", e, truck(), "HaulierNord", n("Cons"), carriers=[ctr])
        s = t + hours(self.u(0.5, 3))
        e = s + hours(2)
        self.stationary(n("Stripping"), [C("DeconsolidationActivity")], s, e, "BondedWHHamburg", "N_Bonded",
                        "ImporterHanse", nxt=n("Storage"), handles=n("GC"), usesLoadCarrier=ctr)
        s, e = e, e + hours(24 * self.u(5, 20))
        self.stationary(n("Storage"), [C("StorageActivity")], s, e, "BondedWHHamburg", "N_Bonded", "ImporterHanse",
                        nxt=n("Clearance"), stores=n("GC"), underProcedure=C("CustomsWarehousing"))
        s, e = e, e + hours(2)
        self.stationary(n("Clearance"), [C("CustomsClearance")], s, e, "BondedWHHamburg", "N_Bonded", "ImporterHanse",
                        nxt=n("TC2"), involvesAgent=X("CustomsDE"), involvesGoods=n("GC"),
                        underProcedure=C("ReleaseForFreeCirculation"))
        self.chain(n("TC2"), [n("Leg3")], "BondedWHHamburg", "RoasteryDuisburg", "ImporterHanse", "RoasterRheinRuhr",
                   n("GC"), nxt=n("Roast"))
        s = e + hours(self.u(10, 36))
        if r.random() < P_COFFEE_ROAD:
            t = self.leg(n("Leg3"), "L_Bonded_Roastery_Road", "MainCarriage", s, truck(), "HaulierNord", n("GC"))
        else:
            t = self.leg(n("Leg3"), "L_Bonded_Roastery", "MainCarriage", s, r.choice(self.trains), "RailOperatorWest",
                         n("GC"), carriers=[r.choice(self.swapbodies)])
        s = t + hours(self.u(12, 60))
        e = s + hours(16)
        self.stationary(n("Roast"), [X("Roasting")], s, e, "RoasteryDuisburg", "N_Roastery", "RoasterRheinRuhr",
                        nxt=n("Pack"), hasMaterialInput=n("GC"), hasMaterialOutput=n("RC"))
        s = e + hours(self.u(6, 12))
        e = s + hours(14)
        self.stationary(n("Pack"), [C("PackagingActivity")], s, e, "RoasteryDuisburg", "N_Roastery", "RoasterRheinRuhr",
                        nxt=n("TC3"), hasMaterialInput=n("RC"), hasMaterialOutput=n("RCP"))
        self.chain(n("TC3"), [n("Leg4")], "RoasteryDuisburg", "DCDortmund", "RoasterRheinRuhr", "RetailerWest",
                   n("RCP"), nxt=n("Sale"))
        t = self.leg(n("Leg4"), "L_Roastery_DC", "MainCarriage", e + hours(self.u(6, 12)), truck(), "HaulierNord",
                     n("RCP"))
        self.sale(n("Sale"), "RoasterRheinRuhr", "RetailerWest", n("RCP"), t)
        self.execution(n("Exec"), "NetworkCoffeeNRW", n("GC"),
                       [n(x) for x in ("Harvest", "TC0", "Stuffing", "TC1", "Stripping", "Storage", "Clearance", "TC2",
                                       "Roast", "Pack", "TC3", "Sale")])
        self.stats["Ausführungen Kaffee"] += 1

    def banana(self, i, start):
        """Eine Bananen-Ausführung nach Charge 088 (CTB) bzw. über CTA; start = Abfahrt in Guayaquil."""
        r, P = self.rng, f"B{i:06d}"
        n = lambda x: G(f"{P}-{x}")
        year = start.year
        ban_t = round(self.u(18, 22), 1)
        self.lot(n("Ban"), f"Bananen-Charge EC-{year}-{i:06d}", "Bananas", f"EC-{year}-{i:06d}", ban_t, "Tonne", places=1)
        self.lot(n("BanA"), f"Bananen Klasse I, Charge EC-{year}-{i:06d}-A", "Bananas", f"EC-{year}-{i:06d}-A",
                 round(ban_t * self.u(0.95, 0.98), 1), "Tonne", places=1)
        reefer = n("Reefer")
        self.t(reefer, A, C("ReeferContainer"))
        self.t(reefer, C("containerNumber"), text(iso6346("CSRU", i)))
        self.t(reefer, C("hasHandlingRequirement"), X("ReqBananaReefer"))
        via_ctb = r.random() < P_BANANA_CTB
        term, node = ("CTB", "NB_CTB") if via_ctb else ("CTA", "NB_CTA")
        self.chain(n("TC"), [n("Leg1"), n("Leg2")], "TerminalGuayaquil", "RipeningCenterKoeln", None,
                   "FruitImportRhein", n("Ban"), intermodal=True, transshipment=n("TS"), carrier=reefer,
                   nxt=n("Stripping"))
        t = self.leg(n("Leg1"), f"LB_GYE_{term}", "MainCarriage", start, r.choice(self.vessels_ec),
                     "ShippingLineAtlantic", n("Ban"), carriers=[reefer], nxt=n("TS"))
        e = t + hours(self.u(12, 48))
        self.stationary(n("TS"), [C("TransshipmentActivity")], t, e, term, node, "TerminalOperatorHH", nxt=n("Leg2"),
                        fromLeg=n("Leg1"), toLeg=n("Leg2"), usesLoadCarrier=reefer, handles=n("Ban"))
        if via_ctb:
            t = self.leg(n("Leg2"), "LB_CTB_Koeln", "OnCarriage", e, r.choice(self.trucks), "HaulierNord", n("Ban"),
                         carriers=[reefer])
        else:
            t = self.leg(n("Leg2"), "LB_CTA_Koeln", "OnCarriage", e, r.choice(self.trains), "RailOperatorWest", n("Ban"),
                         carriers=[reefer])
        s = t + hours(self.u(0.5, 2))
        e = s + hours(1)
        self.stationary(n("Stripping"), [C("DeconsolidationActivity")], s, e, "RipeningCenterKoeln", "NB_Ripening",
                        "FruitImportRhein", nxt=n("Ripen"), handles=n("Ban"), usesLoadCarrier=reefer)
        s, e = e, e + hours(24 * self.u(4, 6))
        self.stationary(n("Ripen"), [X("Ripening")], s, e, "RipeningCenterKoeln", "NB_Ripening", "FruitImportRhein",
                        nxt=n("SortPack"), affects=n("Ban"))
        s, e = e, e + hours(6)
        self.stationary(n("SortPack"), [C("SortingActivity"), C("PackagingActivity")], s, e, "RipeningCenterKoeln",
                        "NB_Ripening", "FruitImportRhein", nxt=n("TC3"), hasMaterialInput=n("Ban"),
                        hasMaterialOutput=n("BanA"))
        self.chain(n("TC3"), [n("Leg3")], "RipeningCenterKoeln", "DCDortmund", "FruitImportRhein", "RetailerWest",
                   n("BanA"), nxt=n("Sale"))
        t = self.leg(n("Leg3"), "LB_Koeln_DC", "MainCarriage", e + hours(self.u(2, 12)), r.choice(self.trucks),
                     "HaulierNord", n("BanA"))
        self.sale(n("Sale"), "FruitImportRhein", "RetailerWest", n("BanA"), t)
        self.execution(n("Exec"), "NetworkBananaNRW", n("Ban"),
                       [n(x) for x in ("TC", "Stripping", "Ripen", "SortPack", "TC3", "Sale")])
        self.stats["Ausführungen Banane"] += 1

    def chain(self, iri, legs, dep, arr, consignor, consignee, goods, intermodal=False, transshipment=None,
              carrier=None, nxt=None):
        self.t(iri, A, C("IntermodalTransportChain" if intermodal else "TransportChain"))
        for leg in legs:
            self.t(iri, C("hasLeg"), leg)
        if transshipment:
            self.t(iri, C("hasTransshipment"), transshipment)
        self.t(iri, C("departsFrom"), X(dep))
        self.t(iri, C("arrivesAt"), X(arr))
        if consignor:
            self.t(iri, C("consignor"), X(consignor))
        self.t(iri, C("consignee"), X(consignee))
        self.t(iri, C("transportsGoods"), goods)
        if carrier:
            self.t(iri, C("usesLoadCarrier"), carrier)
        if nxt:
            self.t(iri, C("nextStep"), nxt)

    def sale(self, iri, seller, buyer, goods, time):
        self.t(iri, A, C("TradeTransaction"))
        self.t(iri, C("seller"), X(seller))
        self.t(iri, C("buyer"), X(buyer))
        self.t(iri, C("transfersOwnershipOf"), goods)
        self.t(iri, C("startTime"), dt(time))

    def execution(self, iri, network, goods, steps):
        self.t(iri, A, C("SupplyChainExecution"))
        self.t(iri, C("conformsToNetwork"), X(network))
        self.t(iri, C("tracesGoods"), goods)
        for s in steps:
            self.t(iri, C("hasStep"), s)

    def disruption(self, k):
        """Ein Störereignis mit einer Wirkung auf dem Element einer zufälligen Aktivität, überlappend."""
        r = self.rng
        if k == 0:     # wie die Streckensperrung im Beispiel: Relation mit Ausweichrelation
            pool = [x for x in self.activities if x[1] and x[0] in self.topo.with_alternative]
        elif k == 1:   # wie der Streik am CTB: ein Terminal
            pool = [x for x in self.activities if not x[1] and x[0] in self.topo.terminals]
        else:
            pool = self.activities
        element, is_lane, a_start, a_end = pool[r.randrange(len(pool))]
        ev, imp = G(f"S{k:05d}"), G(f"S{k:05d}-Wirkung")
        if not is_lane:
            kind, cls, impact_cls, dur = "Warnstreik", "LabourAction", "CapacityReduction", self.u(12, 72)
        elif self.topo.lanes[element]["mode"] == "Maritime":
            kind, cls, impact_cls, dur = "Sturm", "SevereWeatherEvent", "DisruptionImpact", self.u(24, 96)
        else:
            kind, cls, impact_cls, dur = "Streckensperrung", "InfrastructureClosure", "Outage", self.u(24, 120)
        vf = minutes(a_start + (a_end - a_start) * r.random() - hours(dur * r.uniform(0, 0.5)))
        vu = vf + hours(dur)
        es = vf - hours(r.uniform(0, 6))
        ee = vu + hours(r.uniform(0, 6))
        self.t(ev, A, C(cls))
        self.t(ev, LABEL, de(f"{kind} {k:05d} (synthetisch)"))
        if not is_lane:
            self.t(ev, C("eventOccursIn"), X(self.topo.nodes[element]["facility"]))
        self.t(ev, C("eventStart"), dt(es))
        self.t(ev, C("eventEnd"), dt(ee))
        self.t(imp, A, C(impact_cls))
        self.t(imp, C("impactOf"), ev)
        self.t(imp, C("impactOn"), X(element))
        self.t(imp, C("impactBasis"), C("ObservedImpact"))
        if impact_cls != "DisruptionImpact":
            value, unit, period = self.topo.capacity.get(element, (None, "Tonne", "Day" if not is_lane else "Month"))
            remaining = 0.0 if impact_cls == "Outage" else (value * r.uniform(0.2, 0.6) if value else r.uniform(50, 500))
            self.quantity(imp, "remainingCapacity", round(remaining), unit, period, places=1)
        self.t(imp, C("validFrom"), dt(vf))
        self.t(imp, C("validUntil"), dt(vu))
        self.stats["Störereignisse"] += 1
        self.stats[f"Wirkungen auf {'Relationen' if is_lane else 'Knoten'}"] += 1


def split(n_lots):
    """(Kaffee, Banane) mit 3 × Kaffee + 2 × Banane = n_lots und etwa gleich vielen Ausführungen."""
    if n_lots < 2:
        raise ValueError("N muss mindestens 2 sein (eine Bananen-Ausführung hat zwei Chargen)")
    coffee = round(n_lots / 5)
    if (n_lots - 3 * coffee) % 2:
        coffee -= 1
    return coffee, (n_lots - 3 * coffee) // 2


def generate(n_lots, out, seed=1, per_event=EXEC_PER_EVENT):
    """Schreibt den Graphen nach out (N-Triples) und gibt die Zählung zurück."""
    rng = random.Random(seed)
    coffee, banana = split(n_lots)
    executions = coffee + banana
    kinds = ["K"] * coffee + ["B"] * banana
    rng.shuffle(kinds)
    span = executions / PER_DAY
    first = LAST_START - timedelta(days=span)
    starts = sorted(rng.uniform(0, span) for _ in range(executions))
    lines, g = static_part()
    topo = Topology(g)
    with open(out, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
        gen = Generator(fh, topo, rng, executions)
        gen.triples += len(lines)
        gen.pools()
        for i, (kind, s) in enumerate(zip(kinds, starts)):
            start = minutes(first + timedelta(days=s))
            (gen.coffee if kind == "K" else gen.banana)(i, start)
        for k in range(max(MIN_EVENTS, math.ceil(executions / per_event))):
            gen.disruption(k)
        gen.flush()
    stats = dict(gen.stats)
    stats.update({"Tripel": gen.triples, "Tripel übernommen": len(lines),
                  "Zeitraum": f"{first:%Y-%m-%d} bis {LAST_START:%Y-%m-%d} (Beginn der Ausführungen)"})
    assert stats["Chargen"] == n_lots
    return stats


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("n", type=int, help="Zahl der Chargen (cspo:MaterialLot), mindestens 2")
    ap.add_argument("out", help="Ausgabe (N-Triples)")
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--ausfuehrungen-je-stoerung", type=int, default=EXEC_PER_EVENT,
                    help="Ausführungen je Störereignis (Dichte der Störungen; Standard %(default)s)")
    a = ap.parse_args()
    stats = generate(a.n, a.out, a.seed, a.ausfuehrungen_je_stoerung)
    for k, v in stats.items():
        print(f"{k}: {v}", file=sys.stderr)


if __name__ == "__main__":
    main()
