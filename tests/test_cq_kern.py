"""Die 20 CQs des Papers (cq/kern/CQ01–CQ20) auf den Beispielen, in Oxigraph und rdflib.

Daten: csp-o-examples.ttl und csp-o-resilience-examples.ttl, dazu Kern, Ausrichtung und
Resilienzmodul (für rdfs:subClassOf* und cspo:correspondingBizStep) und die Regeln R1, R2 und R5
(indicators/). Jede CQ muss in beiden Engines dieselben Zeilen geben, und zwar die von Hand aus den
Beispielen hergeleiteten (siehe EXPECTED). Für CQs, die auf den Beispielen leer bleiben oder deren
Gegenprobe zählt, gibt es Abwandlungen der Daten (VARIANTS):
- CQ6: eine zweite Sperrung auf der Relation Zentrallager–Filialen macht die hoch kritische Senke NRW
  nur noch über Betroffenes erreichbar;
- CQ13: der Lkw-Abschnitt ab CTB kommt eine Stunde nach der Fälligkeit an und ist gemeldet; er ist
  dann „verspätet angekommen“, nicht „überfällig“;
- CQ14: zwei verspätete Seeläufe Santos–Hamburg im September;
- CQ15: eine Ankunftsmeldung mit dem Geschäftsschritt „storing“;
- CQ4 und CQ17: Chargen zweier Betriebe gehen in eine Transformation mit zwei Ausgaben, und nur eine
  Zuordnung ist belegt. Vorwärts sind beide Ausgaben potenziell exponiert; rückwärts sind beide
  Betriebe mögliche Herkunft jeder Packung, belegt nur der eine;
- CQ9: ein zweiter Erzeuger im Kaffeenetz (dann hängt es nicht mehr an einem Ursprung);
- CQ10: eine Wirkung auf der Straßenrelation, die genau mit dem Ende der Bahnsperrung beginnt
  (keine Überschneidung, halboffene Intervalle), und eine, die sich mit ihr überschneidet.
Dazu hat jede CQ einen Negativfall (NEGATIVE): einen ähnlichen Fall in den Daten, den die Abfrage
nicht melden darf, etwa für CQ4 das Röstmuster aus 4711, das vor der Exposition entstand. Ein
Negativfall nennt entweder einen Namen, der in keiner Zeile vorkommen darf (und in den Daten
vorkommen muss, sonst prüft er nichts), oder eine Zeile, die nicht vorkommen darf. Dokumentiert sind
alle 20 CQs mit Fakten, Ableitungen, Sollantwort und Negativfall in cq/kern/README.md.

Aufruf: python3 tests/test_cq_kern.py [--zeigen]   (Exit-Code 1 bei einem Fehler)
"""
import sys
from pathlib import Path

from rdflib import BNode, Graph, Literal, Namespace
from rdflib.namespace import RDF, XSD

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
from apply_rules import OxigraphCopy, from_ox  # noqa: E402

EX = Namespace("https://w3id.org/csp-o/example#")
CSPO = Namespace("https://w3id.org/csp-o#")
CBV = Namespace("https://ref.gs1.org/cbv/")
FILES = ("csp-o-examples.ttl", "csp-o-resilience-examples.ttl", "csp-o-core.ttl", "csp-o-align.ttl",
         "csp-o-resilience.ttl")
RULES = ("R1-alternative-lanes.rq", "R2-exposure.rq", "R5-confirmed-derivation.rq")

# Erwartete Zeilen je CQ, als lokale Namen bzw. Literaltexte (None = ungebunden)
EXPECTED = {
    "CQ01": {
        ("ClosureRailHHRuhr", "L_Bonded_Roastery", "lane", "Outage", "2026-09-12T00:00:00+02:00",
         "2026-09-15T00:00:00+02:00", "0", "Tonne", "Month"),
        ("StrikeCTB", "NB_CTB", "node", "CapacityReduction", "2026-09-17T06:00:00+02:00",
         "2026-09-19T06:00:00+02:00", "2400", "TEU", "Day"),
    },
    "CQ02": {
        ("ClosureRailHHRuhr", "L_Bonded_Roastery", "Leg3", "leg", "2026-09-11T20:00:00+02:00",
         "2026-09-12T16:00:00+02:00"),
        ("StrikeCTB", "NB_CTB", "TSB88", "stationary", "2026-09-17T06:00:00+02:00", "2026-09-19T05:00:00+02:00"),
    },
    "CQ03": {
        ("ClosureRailHHRuhr", "Leg3", "LotGC4711", "lot"),
        ("StrikeCTB", "TSB88", "LotBan88", "lot"),
    },
    "CQ04": {
        ("ClosureRailHHRuhr", "LotGC4711", "LotRC0815"),
        ("ClosureRailHHRuhr", "LotGC4711", "LotRCPack"),
    },
    "CQ05": {
        ("ClosureRailHHRuhr", "LotGC4711", "RoasterRheinRuhr", "TC2"),
        ("ClosureRailHHRuhr", "LotRCPack", "RetailerWest", "TC3"),
        ("StrikeCTB", "LotBan88", "FruitImportRhein", "TCB88"),
    },
    "CQ06": set(),
    "CQ07": {
        ("NetworkCoffeeNRW", "CT01", "Erzeugung (ergänzt)", "Exporthafen (ergänzt)", "1"),
        ("NetworkCoffeeNRW", "CT02", "Exporthafen (ergänzt)", "Hafenterminal", "1"),
        ("NetworkCoffeeNRW", "CT03", "Hafenterminal", "Zolllager", "1"),
        ("NetworkCoffeeNRW", "CT11", "Verpackung", "Zwischenlagerung (Fertigware)", "1"),
        ("NetworkCoffeeNRW", "CT16", "Zwischenlagerung (Fertigware)", "Lebensmitteleinzelhandel", "1"),
        ("NetworkBananaNRW", "BT04", "Reifecenter mit Sortierung und Verpackung", "Zentrallager LEH", "1"),
        ("NetworkBananaNRW", "BT05", "Zentrallager LEH", "Lebensmitteleinzelhandel", "1"),
    },
    "CQ08": {("NetworkCoffeeNRW", "N_RetailNRW", "1")},
    "CQ09": {("NetworkCoffeeNRW", "GreenCoffee RoastedCoffee", "1"), ("NetworkBananaNRW", "Bananas", "1")},
    "CQ10": {("ClosureRailHHRuhr", "L_Bonded_Roastery", "L_Bonded_Roastery_Road", "Road", "false")},
    "CQ11": {("NetworkCoffeeNRW", "CT05", "InlandWaterway")},
    "CQ12": {("NetworkCoffeeNRW", "CT02", "ShippingLineAtlantic", "1")},
    "CQ13": {("LegB88_2", "LB_CTB_Koeln", "2026-09-19T05:10:00+02:00", "2026-09-19T15:10:00+02:00", None,
              "überfällig")},
    "CQ14": set(),
    "CQ15": set(),
    "CQ16": {("ClosureRailHHRuhr", "L_Bonded_Roastery", "Leg3", "LotGC4711")},
    "CQ17": {("LotRCPack", "FarmBV", "LotGC4711", "evidenced")},
    "CQ18": {
        ("LotGC4711", "BondedWHHamburg", "BondedStorage1", "CustomsWarehousing"),
        ("LotGC4711", "BondedWHHamburg", "Clearance1", "ReleaseForFreeCirculation"),
        ("LotGC4711", "BondedWHHamburg", "SampleRoast4711", None),  # Musterröstung, Gegenfall zu R2
        ("LotGC4711", "BondedWHHamburg", "Stripping", None),
    },
    "CQ19": {
        ("LotBan77", "Ripen1", "conditioned", None),
        ("LotBan77", "SortPack1", "transformed", "LotBan77A"),
        ("LotGC4710", "Roast0", "transformed", "LotRC0814"),  # Vergleichscharge zum Belegfall
        ("LotGC4711", "Roast1", "transformed", "LotRC0815"),
        ("LotGC4711", "SampleRoast4711", "transformed", "LotSample4711"),  # Gegenfall zu R2
        ("LotRC0815", "Pack1", "transformed", "LotRCPack"),
    },
    "CQ20": {
        ("LotGC4711", "Leg1", "EvtLeg1Departing", "BizStep-departing", "2026-08-03T10:05:00-03:00"),
        ("LotGC4711", "Leg1", "EvtLeg1Arriving", "BizStep-arriving", "2026-08-24T06:55:00+02:00"),
    },
}


def dt(text):
    return Literal(text, datatype=XSD.dateTime)


def second_closure(g):
    """Eine zweite Sperrung trifft die einzige Relation in die Senke NRW zum Stichzeitpunkt."""
    imp = EX.ImpactClosureDCRetail
    q = BNode()
    g.add((EX.ClosureDCRetail, RDF.type, CSPO.InfrastructureClosure))
    g.add((EX.ClosureDCRetail, CSPO.eventStart, dt("2026-09-13T00:00:00+02:00")))
    for p, o in ((RDF.type, CSPO.Outage), (CSPO.impactOf, EX.ClosureDCRetail), (CSPO.impactOn, EX.L_DC_Retail),
                 (CSPO.impactBasis, CSPO.ObservedImpact), (CSPO.remainingCapacity, q),
                 (CSPO.validFrom, dt("2026-09-13T00:00:00+02:00")), (CSPO.validUntil, dt("2026-09-14T00:00:00+02:00"))):
        g.add((imp, p, o))
    for p, o in ((RDF.type, CSPO.QuantityValue), (CSPO.numericValue, Literal("0.0", datatype=XSD.decimal)),
                 (CSPO.hasUnit, CSPO.Tonne), (CSPO.perPeriod, CSPO.Month)):
        g.add((q, p, o))


def late_sea_legs(g):
    """Zwei Seeläufe Santos–Hamburg im September, beide länger als 504 h × 1,25 = 630 h."""
    for i, (dep, arr) in enumerate((("2026-08-20T10:00:00-03:00", "2026-09-18T10:00:00+02:00"),
                                    ("2026-08-25T10:00:00-03:00", "2026-09-24T10:00:00+02:00"))):
        leg = EX[f"LegLate{i}"]
        g.add((leg, RDF.type, CSPO.TransportLeg))
        g.add((leg, CSPO.executesLane, EX.L_Santos_CTH))
        for kind, prop, t, step in (("Dep", CSPO.recordsStartOf, dep, CBV["BizStep-departing"]),
                                    ("Arr", CSPO.recordsEndOf, arr, CBV["BizStep-arriving"])):
            rec = EX[f"EvtLate{i}{kind}"]
            g.add((rec, RDF.type, CSPO.EventRecord))
            g.add((rec, prop, leg))
            g.add((rec, CSPO.hasBizStep, step))
            g.add((rec, CSPO.eventTime, dt(t)))


def wrong_bizstep(g):
    g.remove((EX.EvtLeg1Arriving, CSPO.hasBizStep, None))
    g.add((EX.EvtLeg1Arriving, CSPO.hasBizStep, CBV["BizStep-storing"]))


LATE_ARRIVAL = """
@prefix cspo: <https://w3id.org/csp-o#> . @prefix ex: <https://w3id.org/csp-o/example#> .
@prefix cbv: <https://ref.gs1.org/cbv/> . @prefix xsd: <http://www.w3.org/2001/XMLSchema#> .
ex:EvtB88Arriving a cspo:EventRecord ; cspo:recordsEndOf ex:LegB88_2 ; cspo:hasBizStep cbv:BizStep-arriving ;
    cspo:readPoint ex:RipeningCenterKoeln ;
    cspo:eventTime "2026-09-19T16:10:00+02:00"^^xsd:dateTime ; cspo:recordTime "2026-09-19T16:15:00+02:00"^^xsd:dateTime .
"""


def late_arrival(g):
    """Der Lkw-Abschnitt LegB88_2 (fällig 15:10) kommt um 16:10 an, die Meldung ist um 16:15 erfasst. Zu
    t = 18:00 ist er dann „verspätet angekommen“, nicht mehr „überfällig“; eine Abfrage nach Abschnitten
    ohne Ankunftsmeldung fände ihn nicht mehr (E1, CQ13 getrennt nach beiden Status)."""
    g.parse(data=LATE_ARRIVAL, format="turtle")


MIXING = """
@prefix cspo: <https://w3id.org/csp-o#> . @prefix ex: <https://w3id.org/csp-o/example#> .
@prefix xsd: <http://www.w3.org/2001/XMLSchema#> .
ex:ProdA a cspo:PrimaryProduction ; cspo:occursAtFacility ex:FarmA ; cspo:hasMaterialOutput ex:LotA .
ex:ProdB a cspo:PrimaryProduction ; cspo:occursAtFacility ex:FarmB ; cspo:hasMaterialOutput ex:LotB .
ex:LotA a cspo:MaterialLot . ex:LotB a cspo:MaterialLot .
ex:MoveA a cspo:TransportLeg ; cspo:executesLane ex:L_Bonded_Roastery ; cspo:transportsGoods ex:LotA ;
    cspo:startTime "2026-09-12T02:00:00+02:00"^^xsd:dateTime ; cspo:endTime "2026-09-12T20:00:00+02:00"^^xsd:dateTime .
ex:Mix a cspo:ProcessingActivity ; cspo:hasMaterialInput ex:LotA , ex:LotB ; cspo:hasMaterialOutput ex:LotX , ex:LotY ;
    cspo:startTime "2026-09-13T06:00:00+02:00"^^xsd:dateTime ; cspo:endTime "2026-09-13T12:00:00+02:00"^^xsd:dateTime .
ex:AsgX a cspo:InputOutputAssignment ; cspo:assignmentOfTransformation ex:Mix ; cspo:assignsInput ex:LotA ;
    cspo:assignsOutput ex:LotX ; cspo:assignmentBasis cspo:DocumentedAssignment .
ex:PackX a cspo:PackagingActivity ; cspo:hasMaterialInput ex:LotX ; cspo:hasMaterialOutput ex:PackLotX ;
    cspo:inputsComplete true ; cspo:endTime "2026-09-14T12:00:00+02:00"^^xsd:dateTime .
ex:PackY a cspo:PackagingActivity ; cspo:hasMaterialInput ex:LotY ; cspo:hasMaterialOutput ex:PackLotY ;
    cspo:inputsComplete true ; cspo:endTime "2026-09-14T12:00:00+02:00"^^xsd:dateTime .
"""


SAMPLE_ON_RAIL = """
@prefix cspo: <https://w3id.org/csp-o#> . @prefix ex: <https://w3id.org/csp-o/example#> .
@prefix xsd: <http://www.w3.org/2001/XMLSchema#> .
ex:LegSample a cspo:TransportLeg ; cspo:executesLane ex:L_Bonded_Roastery ; cspo:transportsGoods ex:LotSample4711 ;
    cspo:startTime "2026-09-13T08:00:00+02:00"^^xsd:dateTime ; cspo:endTime "2026-09-13T20:00:00+02:00"^^xsd:dateTime .
"""


def sample_on_rail(g):
    """Das Röstmuster (am 08.09. aus 4711 entstanden) fährt am 13.09. selbst auf der gesperrten Bahnrelation.
    Es ist dann exponiert, aber nicht als Ableitung aus 4711: Die Röstung endete vor dessen Exposition."""
    g.parse(data=SAMPLE_ON_RAIL, format="turtle")


def mixing(g):
    """Zwei Betriebe, eine Transformation mit zwei Ein- und zwei Ausgaben; belegt ist nur LotX ← LotA.
    LotA fuhr während der Sperrung auf der Bahnrelation."""
    g.parse(data=MIXING, format="turtle")


def second_origin(g):
    """Ein zweiter Erzeuger ohne Zulauf liefert über eine eigene Relation nach Santos."""
    g.add((EX.N_Farm2, RDF.type, CSPO.Node))
    g.add((EX.NetworkCoffeeNRW, CSPO.hasNode, EX.N_Farm2))
    g.add((EX.L_Farm2_Santos, RDF.type, CSPO.Lane))
    g.add((EX.NetworkCoffeeNRW, CSPO.hasLane, EX.L_Farm2_Santos))
    g.add((EX.L_Farm2_Santos, CSPO.fromNode, EX.N_Farm2))
    g.add((EX.L_Farm2_Santos, CSPO.toNode, EX.N_Santos))


def road_impact(g, valid_from, valid_until):
    imp = EX.ImpactRoadWorks
    g.add((EX.RoadWorksA3, RDF.type, CSPO.DisruptiveEvent))
    for p, o in ((RDF.type, CSPO.CapacityReduction), (CSPO.impactOf, EX.RoadWorksA3),
                 (CSPO.impactOn, EX.L_Bonded_Roastery_Road), (CSPO.impactBasis, CSPO.ObservedImpact),
                 (CSPO.validFrom, dt(valid_from)), (CSPO.validUntil, dt(valid_until))):
        g.add((imp, p, o))


def road_works_after(g):
    """Baustelle auf der Straßenrelation ab genau dem Ende der Bahnsperrung (15.09., 0 Uhr)."""
    road_impact(g, "2026-09-15T00:00:00+02:00", "2026-09-16T00:00:00+02:00")


def road_works_during(g):
    """Baustelle auf der Straßenrelation ab dem 14.09., während der Bahnsperrung."""
    road_impact(g, "2026-09-14T00:00:00+02:00", "2026-09-16T00:00:00+02:00")


VARIANTS = {
    "CQ06": (second_closure, {("NetworkCoffeeNRW", "N_RetailNRW", "1")}),
    "CQ09": (second_origin, {("NetworkBananaNRW", "Bananas", "1")}),
    # Ausweichrelationen: eine anschließende Wirkung zählt nicht, eine überschneidende schon
    "CQ10": [(road_works_after, {("ClosureRailHHRuhr", "L_Bonded_Roastery", "L_Bonded_Roastery_Road", "Road", "false"),
                                 ("RoadWorksA3", "L_Bonded_Roastery_Road", "L_Bonded_Roastery", "Rail", "false")}),
             (road_works_during, {("ClosureRailHHRuhr", "L_Bonded_Roastery", "L_Bonded_Roastery_Road", "Road", "true"),
                                  ("RoadWorksA3", "L_Bonded_Roastery_Road", "L_Bonded_Roastery", "Rail", "true")})],
    # Spät angekommen und erfasst: nicht mehr unbestätigt, sondern verspätet angekommen
    "CQ13": (late_arrival, {("LegB88_2", "LB_CTB_Koeln", "2026-09-19T05:10:00+02:00", "2026-09-19T15:10:00+02:00",
                             "2026-09-19T16:10:00+02:00", "verspätet angekommen")}),
    "CQ14": (late_sea_legs, {("L_Santos_CTH", "2", "2")}),
    "CQ15": (wrong_bizstep, {("EvtLeg1Arriving", "BizStep-storing", "Leg1")}),
    # Vorwärts: beide Ausgaben der Mischung und ihre Packungen sind potenziell exponiert; das selbst
    # exponierte Röstmuster gilt nicht als aus 4711 abgeleitet exponiert (Zeit je Paar, nicht je Charge)
    "CQ04": [(sample_on_rail, {("ClosureRailHHRuhr", "LotGC4711", "LotRC0815"), ("ClosureRailHHRuhr", "LotGC4711", "LotRCPack")}),
             (mixing, {("ClosureRailHHRuhr", "LotGC4711", "LotRC0815"), ("ClosureRailHHRuhr", "LotGC4711", "LotRCPack"),
                      ("ClosureRailHHRuhr", "LotA", "LotX"), ("ClosureRailHHRuhr", "LotA", "LotY"),
                      ("ClosureRailHHRuhr", "LotA", "PackLotX"), ("ClosureRailHHRuhr", "LotA", "PackLotY")})],
    # Rückwärts: beide Betriebe sind mögliche Herkunft jeder Packung, belegt nur PackLotX ← FarmA
    "CQ17": (mixing, {("LotRCPack", "FarmBV", "LotGC4711", "evidenced"),
                      ("PackLotX", "FarmA", "LotA", "evidenced"), ("PackLotX", "FarmB", "LotB", "possible"),
                      ("PackLotY", "FarmA", "LotA", "possible"), ("PackLotY", "FarmB", "LotB", "possible")}),
}

# Negativfälle je CQ: (Abwandlung oder None für die Beispiele, was nicht vorkommen darf, warum).
# Ein Name (str) darf in keiner Zeile vorkommen und muss in den Daten vorkommen; eine Zeile (tuple)
# darf nicht vorkommen.
NEGATIVE = {
    "CQ01": [(None, "L_Bonded_Roastery_Road", "verbindet dieselben Knoten wie die gesperrte Bahnrelation, ohne Wirkung")],
    "CQ02": [(None, "Leg3b", "fuhr auf der gesperrten Relation, endete aber vor Beginn der Sperrung")],
    "CQ03": [(None, "LotGC4710", "fuhr auf Leg3b, vor der Sperrung")],
    "CQ04": [(None, "LotSample4711", "aus der exponierten Charge 4711 abgeleitet, aber am 08.09., vor der Exposition"),
             (None, "LotRC0814", "aus 4710 geröstet, deren Bahnfahrt vor der Sperrung endete"),
             (sample_on_rail, ("ClosureRailHHRuhr", "LotGC4711", "LotSample4711"),
              "das Röstmuster ist selbst exponiert, aber vor der Exposition von 4711 entstanden")],
    "CQ05": [(None, "ImporterHanse", "Empfänger einer Kette mit 4711, deren Abschnitte im August endeten"),
             (None, "ExportadoraSantos", "Empfänger der Vorlaufkette mit 4711 im Juli")],
    "CQ06": [(None, "N_RetailNRW", "hoch kritisch, aber ihr Zulauf ist zum Zeitpunkt unbetroffen; I8 findet "
                                   "zudem die Straßenrelation, die die gesperrte Bahnrelation umgeht")],
    "CQ07": [(None, "CT05", "zwei Relationen (Bahn und Straße)")],
    "CQ08": [(None, "N_DC", "nur ein Zulauf, aber keine Senke")],
    "CQ09": [(second_origin, "NetworkCoffeeNRW", "zweiter Erzeuger ohne Zulauf")],
    "CQ10": [(road_works_after, ("ClosureRailHHRuhr", "L_Bonded_Roastery", "L_Bonded_Roastery_Road", "Road", "true"),
              "die Wirkung auf der Straßenrelation beginnt genau mit dem Ende der Sperrung")],
    "CQ11": [(None, "CT04", "zulässiger Verkehrsträger ohne Relation, aber der Übergang ist im Netz nicht realisiert")],
    "CQ12": [(None, "CT05", "zwei Anbieter")],
    "CQ13": [(None, "Leg1", "Ankunft vor der Fälligkeit gemeldet"),
             (late_arrival, ("LegB88_2", "LB_CTB_Koeln", "2026-09-19T05:10:00+02:00", "2026-09-19T15:10:00+02:00",
                             None, "überfällig"), "die Ankunft ist erfasst; der Abschnitt ist verspätet angekommen")],
    "CQ14": [(None, "L_Santos_CTH", "eine pünktliche Ankunft, im August, außerhalb des Zeitraums"),
             (late_sea_legs, ("L_Santos_CTH", "3", "2"), "die Ankunft vom August zählt nicht mit")],
    "CQ15": [(None, "EvtLeg1Departing", "Geschäftsschritt passt zur Aktivität")],
    "CQ16": [(None, "LotGC4710", "auf derselben Relation, aber der Abschnitt endete vor dem Zeitpunkt")],
    "CQ17": [(mixing, ("PackLotY", "FarmA", "LotA", "evidenced"), "möglich, aber ohne Zuordnung LotY ← LotA nicht belegt")],
    "CQ18": [(None, "LotBan77", "im Reifezentrum entladen, in keinem Zolllager")],
    "CQ19": [(None, ("LotBan77", "Ripen1", "transformed", None), "Reifung erhält die Identität der Charge")],
    "CQ20": [(None, "EvtB88Departing", "Datensatz eines Abschnitts, der eine andere Charge befördert")],
}


def local(t):
    if t is None:
        return None
    s = str(t)
    if isinstance(t, Literal):
        if t.datatype == XSD.boolean:
            return s.lower()
        if t.datatype in (XSD.decimal, XSD.double, XSD.float):   # Oxigraph schreibt 2400, rdflib 2400.0
            return format(float(t), "g")
        if s.startswith("http"):   # GROUP_CONCAT von IRIs: sortierte lokale Namen
            return " ".join(sorted(x.rsplit("#", 1)[-1] for x in s.split(" ")))
        return s
    return s.rsplit("#", 1)[-1].rsplit("/", 1)[-1]


def graph(change=None):
    g = Graph()
    for f in FILES:
        g.parse(ROOT / f)
    if change:
        change(g)
    return g


def with_rules(g):
    store = OxigraphCopy(g)
    for rule in RULES:
        q = (ROOT / "indicators" / rule).read_text()
        ox_triples = store.construct(q)
        rd_triples = list(g.query(q))
        if set(ox_triples) != set(rd_triples):
            raise AssertionError(f"{rule}: Oxigraph und rdflib leiten anderes ab")
        store.add(ox_triples)
        for t in rd_triples:
            g.add(t)
    return g, store


def rows(g, store, name):
    q = (ROOT / "cq/kern" / f"{name}.rq").read_text()
    res = store.store.query(q)
    names = [v.value for v in res.variables]
    ox_rows = {tuple(local(from_ox(s[n])) if s[n] is not None else None for n in names) for s in res}
    rd_rows = {tuple(local(r[n]) for n in names) for r in g.query(q)}
    return names, ox_rows, rd_rows


def run_test(show=False):
    failures = []
    base = with_rules(graph())
    cases = [(name, base, expected, None) for name, expected in EXPECTED.items()]
    for name, variants in VARIANTS.items():
        for change, expected in (variants if isinstance(variants, list) else [variants]):
            cases.append((name, with_rules(graph(change)), expected, change))
    negatives_checked = set()
    for name, (g, store), expected, change in cases:
        label = "Beispiele" if change is None else f"Abwandlung {change.__name__}"
        names, ox_rows, rd_rows = rows(g, store, name)
        if show:
            print(f"{name} ({label}): {names}")
            for r in sorted(ox_rows, key=str):
                print("   ", r)
        if ox_rows != rd_rows:
            failures.append(f"{name} ({label}): Oxigraph {sorted(ox_rows, key=str)} ≠ rdflib {sorted(rd_rows, key=str)}")
        elif ox_rows != expected:
            failures.append(f"{name} ({label}): erwartet {sorted(expected, key=str)}, bekommen {sorted(ox_rows, key=str)}")
        for i, (neg_change, forbidden, why) in enumerate(NEGATIVE.get(name, [])):
            if neg_change is not change:
                continue
            negatives_checked.add((name, i))
            if isinstance(forbidden, tuple):
                if forbidden in ox_rows or forbidden in rd_rows:
                    failures.append(f"{name} ({label}): Negativfall {forbidden} gemeldet ({why})")
            else:
                if (EX[forbidden], None, None) not in g and (None, None, EX[forbidden]) not in g:
                    failures.append(f"{name} ({label}): Negativfall {forbidden} fehlt in den Daten, prüft also nichts")
                if any(forbidden in r for r in ox_rows | rd_rows):
                    failures.append(f"{name} ({label}): Negativfall {forbidden} gemeldet ({why})")
    missing = [n for n in EXPECTED if n not in NEGATIVE]
    unchecked = [(n, i) for n, items in NEGATIVE.items() for i in range(len(items)) if (n, i) not in negatives_checked]
    if missing or unchecked:
        failures.append(f"Negativfälle: ohne Negativfall {missing}, nicht ausgewertet {unchecked}")
    return failures


if __name__ == "__main__":
    failures = run_test(show="--zeigen" in sys.argv)
    for f in failures:
        print("FEHLER", f)
    print("ok: CQ1–CQ20 auf den Beispielen wie erwartet, Negativfälle nicht gemeldet, beide Engines gleich" if not failures
          else f"{len(failures)} Fehler")
    sys.exit(1 if failures else 0)
