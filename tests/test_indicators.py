"""Regeln R1–R2 und Indikatoren I1–I8 (indicators/) auf den Beispielen, wie im Paper beschrieben.

Abschnitt „Results on the running example“ des Papers nennt, was die Regeln und Indikatoren auf
dem Kaffeebeispiel ergeben; die Resilienz-Beispiele fügen eine Bananenkette über CTA/CTB mit einem
Streik am CTB hinzu. Dieser Test hält beides fest, damit Paper und Daten nicht auseinanderlaufen:
- R1: Schiene und Straße zwischen Zolllager und Rösterei sind Ausweichrelationen (dazu die
  parallelen Relationen der Bananenkette über CTA und CTB).
- R2 und I4: Abschnitt 3 und die Chargen 4711, 0815 und 0815-P sind der Streckensperrung
  ausgesetzt; Umschlag und Charge der Banane dem Streik.
- I1: fünf Übergänge des Kaffeenetzes mit nur einer Relation, darunter die Seestrecke
  Santos–Hamburg (CT02), nicht Zolllager–Rösterei (CT05); im Bananennetz zwei.
- I2 und I6: die Senke NRW; I3: Kaffee- und Bananennetz mit je einem Ursprung; I5: die Straße.
- I7: die Kaffeekette hat keinen überfälligen Abschnitt; der Lkw-Abschnitt der Banane ab CTB ist
  zum Stichzeitpunkt überfällig. Gegenproben: ohne seine Abfahrtsmeldung meldet I7 nichts, und
  eine Ankunft der Seestrecke nach Regellaufzeit (21 Tage) plus 25 % meldet I7 als verspätet. Eine
  rechtzeitige, aber spät erfasste Ankunft (cspo:recordTime) gilt bis zu ihrer Erfassung als
  unbestätigt, danach meldet I7 nichts.
- Erklärungsabfrage (Belegfall): für die Packungen 0815-P die Sperrung mit Basis und Gültigkeit,
  Leg3 mit Charge 4711 und die Transformationen Roast1 und Pack1; für die Vergleichscharge 0814,
  deren Bahnfahrt vor der Sperrung endete, keine Zeile.
- I8 (kritische Senken ohne unbetroffenen Weg, CQ6): am 13.09. keine, denn die Straße hält NRW
  erreichbar; ohne die Straße NRW. An kleinen Netzen (I8_CASES) die Gegenbeispiele zu I6 und das
  Paar 90 % / 0 % Restkapazität mit und ohne Ausfallvariante.
- Erklärungsabfrage: je Schritt, ob die Überlappung dokumentiert oder wegen einer offenen Grenze nur
  möglich ist, und die Grundlage belegter Herkunft wie in R5; für das Röstmuster aus 4711 vom 08.09.
  (Gegenfall in der Genealogie) keine Zeile, und R2 leitet es nicht als exponiert ab.
- R2 an einem kleinen Netz (R2_CASES): Das Erzeugnis einer exponierten Tätigkeit ist exponiert
  (Ernte am betroffenen Knoten). Ein Erzeugnis, das vor Beginn der Exposition aus der Charge
  entstand, ist es nicht, und was aus ihm folgt, auch nicht; ein Erzeugnis danach und dessen
  Folgeerzeugnis ohne Zeitangabe sind es. Eine Tätigkeit ohne Güter ist selbst exponiert. Eine
  Tätigkeit, die genau bei Beginn der Wirkung endet, ist es nicht (Grenzfall); eine ohne Ende ist es,
  die Erklärung nennt die Überlappung dann nur möglich.
Jede Abfrage läuft in Oxigraph und in rdflib; beide müssen dasselbe ergeben.

Aufruf: python3 tests/test_indicators.py   (Exit-Code 1 bei einem Fehler)
"""
import sys
from pathlib import Path

import pyoxigraph as ox
from rdflib import Graph, Literal, Namespace
from rdflib.namespace import XSD

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
from apply_rules import OxigraphCopy, from_ox  # noqa: E402

EX = Namespace("https://w3id.org/csp-o/example#")
CSPO = Namespace("https://w3id.org/csp-o#")
IND = ROOT / "indicators"
I7_NOW = '"2026-09-19T18:00:00+02:00"^^xsd:dateTime'  # Auswertungszeitpunkt in I7-overdue-legs.rq
EXAMPLES = ("csp-o-examples.ttl", "csp-o-resilience-examples.ttl")


R2_CASES = """
@prefix cspo: <https://w3id.org/csp-o#> . @prefix x: <https://w3id.org/csp-o/example#> .
@prefix xsd: <http://www.w3.org/2001/XMLSchema#> .
x:Imp cspo:impactOf x:E ; cspo:impactOn x:N ; cspo:validFrom "2026-01-01T00:00:00Z"^^xsd:dateTime .
x:Harvest cspo:executesNode x:N ; cspo:startTime "2026-01-05T00:00:00Z"^^xsd:dateTime ;
    cspo:hasMaterialOutput x:LotH .
x:Move cspo:executesNode x:N ; cspo:startTime "2026-02-01T00:00:00Z"^^xsd:dateTime ;
    cspo:transportsGoods x:LotA .
x:Before cspo:endTime "2025-06-02T00:00:00Z"^^xsd:dateTime ;
    cspo:hasMaterialInput x:LotA ; cspo:hasMaterialOutput x:LotB .
x:BeforeNext cspo:hasMaterialInput x:LotB ; cspo:hasMaterialOutput x:LotB2 .
x:After cspo:endTime "2026-03-02T00:00:00Z"^^xsd:dateTime ;
    cspo:hasMaterialInput x:LotA ; cspo:hasMaterialOutput x:LotC .
x:AfterNext cspo:hasMaterialInput x:LotC ; cspo:hasMaterialOutput x:LotD .
x:NoGoods cspo:executesNode x:N ; cspo:startTime "2026-02-01T00:00:00Z"^^xsd:dateTime .
x:Edge cspo:executesNode x:N ; cspo:startTime "2025-12-31T12:00:00Z"^^xsd:dateTime ;
    cspo:endTime "2026-01-01T00:00:00Z"^^xsd:dateTime ; cspo:transportsGoods x:LotE .
x:Open cspo:executesNode x:N ; cspo:startTime "2026-01-10T00:00:00Z"^^xsd:dateTime ; cspo:transportsGoods x:LotO .
"""


# I8 an kleinen Netzen, alle Senken hoch kritisch, Auswertung am 01.02.2026:
# NetA: ein einziger, ungestörter Weg O1 → M1 → S1 (I6 meldet S1 wegen des einen Zulaufs, I8 nicht).
# NetB: O2 → M2 ist ausgefallen; dahinter zwei ungestörte Zuläufe M2 → P1/P2 → S2 (I8 meldet S2,
#       I6 nicht).
# NetC und NetD: gleiche Topologie O → S, einmal 90 % Restkapazität (Kapazitätsminderung), einmal
#       Ausfall; I8 meldet beide, in der Ausfallvariante nur NetD.
I8_CASES = """
@prefix cspo: <https://w3id.org/csp-o#> . @prefix x: <https://w3id.org/csp-o/example#> .
@prefix xsd: <http://www.w3.org/2001/XMLSchema#> .
x:NetA cspo:hasLane x:A1 , x:A2 .
x:A1 cspo:fromNode x:O1 ; cspo:toNode x:M1 .  x:A2 cspo:fromNode x:M1 ; cspo:toNode x:S1 .
x:NetB cspo:hasLane x:B0 , x:B1 , x:B2 , x:B3 , x:B4 .
x:B0 cspo:fromNode x:O2 ; cspo:toNode x:M2 .
x:B1 cspo:fromNode x:M2 ; cspo:toNode x:P1 .  x:B2 cspo:fromNode x:M2 ; cspo:toNode x:P2 .
x:B3 cspo:fromNode x:P1 ; cspo:toNode x:S2 .  x:B4 cspo:fromNode x:P2 ; cspo:toNode x:S2 .
x:ImpB a cspo:Outage ; cspo:impactOn x:B0 ; cspo:validFrom "2026-01-01T00:00:00Z"^^xsd:dateTime .
x:NetC cspo:hasLane x:C1 .  x:C1 cspo:fromNode x:O3 ; cspo:toNode x:S3 .
x:ImpC a cspo:CapacityReduction ; cspo:impactOn x:C1 ; cspo:validFrom "2026-01-01T00:00:00Z"^^xsd:dateTime ;
    cspo:remainingCapacity [ a cspo:QuantityValue ; cspo:numericValue 90.0 ] .
x:NetD cspo:hasLane x:D1 .  x:D1 cspo:fromNode x:O4 ; cspo:toNode x:S4 .
x:ImpD a cspo:Outage ; cspo:impactOn x:D1 ; cspo:validFrom "2026-01-01T00:00:00Z"^^xsd:dateTime ;
    cspo:remainingCapacity [ a cspo:QuantityValue ; cspo:numericValue 0.0 ] .
x:RS1 cspo:ratesEntity x:S1 ; cspo:hasCriticalityLevel cspo:CriticalityHigh .
x:RS2 cspo:ratesEntity x:S2 ; cspo:hasCriticalityLevel cspo:CriticalityHigh .
x:RS3 cspo:ratesEntity x:S3 ; cspo:hasCriticalityLevel cspo:CriticalityHigh .
x:RS4 cspo:ratesEntity x:S4 ; cspo:hasCriticalityLevel cspo:CriticalityHigh .
"""
I8_PARAMS = '("2026-09-13T12:00:00+02:00"^^xsd:dateTime false)'  # in I8-helper-graph.rq
I6_AT = '"2026-09-13T12:00:00+02:00"^^xsd:dateTime'  # in I6-critical-sinks-at-risk.rq


def i8(g, at="2026-09-13T12:00:00+02:00", outage=False):
    """I8 in beiden Engines: Hilfsgraph bauen (I8-helper-graph.rq), dann die Senken abfragen."""
    q = (IND / "I8-helper-graph.rq").read_text()
    q = q.replace(I8_PARAMS, f'("{at}"^^xsd:dateTime {"true" if outage else "false"})')
    store = OxigraphCopy(g)
    ox_helper = store.construct(q)
    rd_helper = list(g.query(q))
    if set(ox_helper) != set(rd_helper):
        raise AssertionError("I8-helper-graph.rq: Oxigraph und rdflib bauen verschiedene Hilfsgraphen")
    store.add(ox_helper)
    h = Graph()
    for t in g:
        h.add(t)
    for t in rd_helper:
        h.add(t)
    _, found = rows(h, store, "I8-critical-sinks-without-unaffected-path.rq")
    return found


def local(t):
    return str(t).split("#")[-1] if t is not None else None


def value(t):
    """Lokaler Name; eine GROUP_CONCAT-Liste von IRIs als sortierte Namen (die Reihenfolge der
    Verkettung ist Sache der Engine)."""
    if t is None:
        return None
    if isinstance(t, Literal) and " " in str(t) and "#" in str(t):
        return " ".join(sorted(local(x) for x in str(t).split(" ")))
    return local(t)


DISCARDED_BRANCH = """
@prefix cspo: <https://w3id.org/csp-o#> . @prefix ex: <https://w3id.org/csp-o/example#> .
@prefix xsd: <http://www.w3.org/2001/XMLSchema#> .
ex:E a cspo:InfrastructureClosure .
ex:I a cspo:Outage ; cspo:impactOf ex:E ; cspo:impactOn ex:Lane ;
    cspo:validFrom "2026-09-12T00:00:00Z"^^xsd:dateTime ; cspo:validUntil "2026-09-15T00:00:00Z"^^xsd:dateTime .
ex:Leg cspo:executesLane ex:Lane ; cspo:transportsGoods ex:L0 ;
    cspo:startTime "2026-09-11T00:00:00Z"^^xsd:dateTime ; cspo:endTime "2026-09-13T00:00:00Z"^^xsd:dateTime .
ex:A1 cspo:hasMaterialInput ex:L0 ; cspo:hasMaterialOutput ex:Y1 ; cspo:endTime "2026-09-08T00:00:00Z"^^xsd:dateTime .
ex:A2 cspo:hasMaterialInput ex:Y1 ; cspo:hasMaterialOutput ex:T ; cspo:endTime "2026-09-16T00:00:00Z"^^xsd:dateTime .
ex:B1 cspo:hasMaterialInput ex:L0 ; cspo:hasMaterialOutput ex:Z1 ; cspo:endTime "2026-09-14T00:00:00Z"^^xsd:dateTime .
ex:B2 cspo:hasMaterialInput ex:Z1 ; cspo:hasMaterialOutput ex:T ; cspo:endTime "2026-09-16T00:00:00Z"^^xsd:dateTime .
"""


def graph(change=None):
    g = Graph()
    for f in EXAMPLES:
        g.parse(ROOT / f)
    if change:
        change(g)
    return g


def with_rules(g):
    """g samt R1 und R2, in Oxigraph und in rdflib abgeleitet: (rdflib-Graph, Oxigraph-Speicher)."""
    store = OxigraphCopy(g)
    for rule in ("R1-alternative-lanes.rq", "R2-exposure.rq"):
        q = (IND / rule).read_text()
        ox_triples = store.construct(q)
        rd_triples = list(g.query(q))
        if set(ox_triples) != set(rd_triples):
            raise AssertionError(f"{rule}: Oxigraph und rdflib leiten anderes ab")
        store.add(ox_triples)
        for t in rd_triples:
            g.add(t)
    return g, store


def rows(g, store, name, subst=None):
    """Zeilen einer Abfrage, als Mengen von Tupeln der lokalen Namen; beide Engines gleich.
    subst ersetzt Text in der Abfrage, etwa einen Parameter in VALUES."""
    q = (IND / name).read_text()
    for old, new in (subst or {}).items():
        if old not in q:
            raise AssertionError(f"{name}: {old} nicht in der Abfrage")
        q = q.replace(old, new)
    res = store.store.query(q)
    names = [v.value for v in res.variables]
    ox_rows = {tuple(value(from_ox(s[n])) if s[n] is not None else None for n in names) for s in res}
    rd_rows = {tuple(value(r[n]) for n in names) for r in g.query(q)}
    if ox_rows != rd_rows:
        raise AssertionError(f"{name}: Oxigraph {sorted(ox_rows, key=str)} ≠ rdflib {sorted(rd_rows, key=str)}")
    return names, ox_rows


def run_test():
    failures = []

    def expect(cond, msg):
        if not cond:
            failures.append(msg)

    try:
        g, store = with_rules(graph())
        alt = {(local(a), local(b)) for a, b in g.subject_objects(CSPO.alternativeLaneTo)}
        expect(alt == {("L_Bonded_Roastery", "L_Bonded_Roastery_Road"), ("L_Bonded_Roastery_Road", "L_Bonded_Roastery"),
                       ("LB_GYE_CTA", "LB_GYE_CTB"), ("LB_GYE_CTB", "LB_GYE_CTA"),
                       ("LB_CTA_Koeln", "LB_CTB_Koeln"), ("LB_CTB_Koeln", "LB_CTA_Koeln")},
               f"R1: Ausweichrelationen, bekommen {sorted(alt)}")
        exposed = {(local(a), local(e)) for a, e in g.subject_objects(CSPO.exposedTo)}
        expect(exposed == {("Leg3", "ClosureRailHHRuhr"), ("LotGC4711", "ClosureRailHHRuhr"),
                           ("LotRC0815", "ClosureRailHHRuhr"), ("LotRCPack", "ClosureRailHHRuhr"),
                           ("TSB88", "StrikeCTB"), ("LotBan88", "StrikeCTB")},
               f"R2: Exposition, bekommen {sorted(exposed)}")

        _, i1 = rows(g, store, "I1-transition-without-alternative.rq")
        coffee = {r[1] for r in i1 if r[0] == "NetworkCoffeeNRW"}
        banana = {r[1] for r in i1 if r[0] == "NetworkBananaNRW"}
        expect(coffee == {"CT01", "CT02", "CT03", "CT11", "CT16"} and banana == {"BT04", "BT05"},
               f"I1: Kaffee fünf Übergänge mit CT02 ohne CT05, Banane zwei; bekommen {sorted(coffee)} / {sorted(banana)}")
        _, i2 = rows(g, store, "I2-sink-single-inflow.rq")
        expect({(r[0], r[1]) for r in i2} == {("NetworkCoffeeNRW", "N_RetailNRW")}, f"I2: Senke NRW, bekommen {i2}")
        _, i3 = rows(g, store, "I3-single-origin.rq")
        expect({(r[0], r[1]) for r in i3} == {("NetworkCoffeeNRW", "GreenCoffee RoastedCoffee"),
                                              ("NetworkBananaNRW", "Bananas")},
               f"I3: Kaffeenetz (Farm) und Bananennetz (Guayaquil) mit einem Ursprung, bekommen {i3}")
        _, i4 = rows(g, store, "I4-affected-lots.rq")
        expect({(r[0], r[2]) for r in i4} == {("ClosureRailHHRuhr", "BR-MG-2026-4711"), ("ClosureRailHHRuhr", "RRR-2026-0815"),
                                              ("ClosureRailHHRuhr", "RRR-2026-0815-P"), ("StrikeCTB", "EC-2026-088")},
               f"I4: exponierte Chargen, bekommen {sorted(i4, key=str)}")
        _, i5 = rows(g, store, "I5-alternatives-for-impacted-lanes.rq")
        expect(i5 == {("ClosureRailHHRuhr", "L_Bonded_Roastery", "L_Bonded_Roastery_Road", "Road")},
               f"I5: die Straße als unbetroffene Ausweichrelation, bekommen {i5}")
        _, i6 = rows(g, store, "I6-critical-sinks-at-risk.rq")
        expect({r[1] for r in i6} == {"N_RetailNRW"}, f"I6: Senke NRW, bekommen {i6}")
        _, i7 = rows(g, store, "I7-overdue-legs.rq")
        expect({(r[0], r[5]) for r in i7} == {("LegB88_2", "überfällig")},
               f"I7: Lkw-Abschnitt der Banane überfällig, sonst nichts; bekommen {i7}")

        # Gegenproben zu I7
        def without_banana_departure(h):
            h.remove((EX.EvtB88Departing, None, None))
        g2, store2 = with_rules(graph(without_banana_departure))
        _, i7b = rows(g2, store2, "I7-overdue-legs.rq")
        expect(not i7b, f"I7 ohne Abfahrtsmeldung der Banane: kein überfälliger Abschnitt, bekommen {i7b}")

        def late_sea_arrival(h):
            for e in list(h.subjects(CSPO.recordsEndOf, EX.Leg1)):
                h.set((e, CSPO.eventTime, Literal("2026-09-05T06:55:00+02:00", datatype=XSD.dateTime)))
            h.remove((EX.EvtB88Departing, None, None))
        g3, store3 = with_rules(graph(late_sea_arrival))
        _, i7c = rows(g3, store3, "I7-overdue-legs.rq")
        expect({(r[0], r[5]) for r in i7c} == {("Leg1", "verspätet angekommen")},
               f"I7 mit Ankunft der Seestrecke nach Regellaufzeit + 25 %: verspätet, bekommen {i7c}")

        # I7 mit Erfassungszeit: Die Seestrecke kommt rechtzeitig an (24.08.), die Meldung wird aber
        # erst am 01.09. erfasst. Am 31.08., nach der Fälligkeit, ist der Abschnitt unbestätigt und
        # damit überfällig; am 02.09. ist die Meldung da, und I7 meldet nichts. Die Abfahrt der Banane
        # (17.09.) ist an beiden Tagen noch nicht erfasst und zählt nicht.
        def late_capture(h):
            for e in list(h.subjects(CSPO.recordsEndOf, EX.Leg1)):
                h.set((e, CSPO.recordTime, Literal("2026-09-01T00:00:00+02:00", datatype=XSD.dateTime)))
        g5, store5 = with_rules(graph(late_capture))
        _, i7d = rows(g5, store5, "I7-overdue-legs.rq", {I7_NOW: '"2026-08-31T12:00:00+02:00"^^xsd:dateTime'})
        expect({(r[0], r[5]) for r in i7d} == {("Leg1", "überfällig")},
               f"I7 am 31.08. mit spät erfasster Ankunft: Seestrecke unbestätigt, bekommen {i7d}")
        _, i7e = rows(g5, store5, "I7-overdue-legs.rq", {I7_NOW: '"2026-09-02T12:00:00+02:00"^^xsd:dateTime'})
        expect(not i7e, f"I7 am 02.09., Ankunft erfasst und rechtzeitig: nichts, bekommen {i7e}")

        # Erklärungsabfrage (Belegfall im Paper): Packungen 0815-P über die Wirkung der Sperrung, Leg3
        # mit Charge 4711 und die beiden Transformationen; jede Zeile trägt Ereignis, Wirkung, Basis,
        # Gültigkeit und Element. Die Vergleichscharge 0814, deren Bahnfahrt vor der Sperrung endete,
        # bekommt keine Zeile.
        _, expl = rows(g, store, "explain-exposure.rq")
        steps = {(r[0], r[7], r[10], r[11]) for r in expl}
        expect(steps == {("1 exposure", "Leg3", "LotGC4711", None),
                         ("2 derivation", "Roast1", "LotGC4711", "LotRC0815"),
                         ("2 derivation", "Pack1", "LotRC0815", "LotRCPack")},
               f"Erklärung für 0815-P: Leg3, Roast1, Pack1; bekommen {sorted(steps, key=str)}")
        context = {r[1:7] for r in expl}
        expect(context == {("ClosureRailHHRuhr", "ImpactClosureRail", "ObservedImpact", "2026-09-12T00:00:00+02:00",
                            "2026-09-15T00:00:00+02:00", "L_Bonded_Roastery")},
               f"Erklärung für 0815-P: Sperrung, beobachteter Ausfall der Bahnrelation; bekommen {context}")
        evidence = {(r[0], r[12], r[13]) for r in expl}
        expect(evidence == {("1 exposure", "documented", None), ("2 derivation", None, "SingleCompleteInput")},
               f"Erklärung für 0815-P: Überlappung dokumentiert, Herkunft je Schritt durch einzigen Eingang "
               f"bei vollständigen Eingängen belegt; bekommen {sorted(evidence, key=str)}")
        _, expl_cmp = rows(g, store, "explain-exposure.rq",
                           {"VALUES ?target { ex:LotRCPack }": "VALUES ?target { ex:LotRC0814 }"})
        expect(not expl_cmp, f"Erklärung für die Vergleichscharge 0814: keine Zeile, bekommen {expl_cmp}")
        # Zeitlicher Gegenfall in der Genealogie: Das Röstmuster aus 4711 entstand am 08.09., vor der
        # Exposition von 4711; R2 leitet es nicht als exponiert ab, die Erklärung gibt keine Zeile
        expect((EX.LotSample4711, CSPO.exposedTo, EX.ClosureRailHHRuhr) not in g,
               "R2: das Röstmuster aus 4711 (08.09.) ist nicht exponiert")
        _, expl_sample = rows(g, store, "explain-exposure.rq",
                              {"VALUES ?target { ex:LotRCPack }": "VALUES ?target { ex:LotSample4711 }"})
        expect(not expl_sample, f"Erklärung für das Röstmuster: keine Zeile, bekommen {expl_sample}")
        # Fährt das Röstmuster am 13.09. selbst auf der gesperrten Bahnrelation, ist es exponiert; die
        # Erklärung nennt dann nur diesen Abschnitt, nicht Leg3 mit 4711 (aus 4711 entstand es vor dessen
        # Exposition)
        def sample_on_rail(h):
            h.add((EX.LegSample, CSPO.executesLane, EX.L_Bonded_Roastery))
            h.add((EX.LegSample, CSPO.transportsGoods, EX.LotSample4711))
            h.add((EX.LegSample, CSPO.startTime, Literal("2026-09-13T08:00:00+02:00", datatype=XSD.dateTime)))
            h.add((EX.LegSample, CSPO.endTime, Literal("2026-09-13T20:00:00+02:00", datatype=XSD.dateTime)))
        g7, store7 = with_rules(graph(sample_on_rail))
        _, expl_rail = rows(g7, store7, "explain-exposure.rq",
                            {"VALUES ?target { ex:LotRCPack }": "VALUES ?target { ex:LotSample4711 }"})
        expect({(r[0], r[7], r[10]) for r in expl_rail} == {("1 exposure", "LegSample", "LotSample4711")},
               f"Erklärung für das selbst exponierte Röstmuster: nur sein eigener Abschnitt; bekommen {expl_rail}")

        # Verworfener erster Schritt: Aus L0 entstand Y1 vor der Exposition (A1), aus Y1 dann T (A2);
        # T ist trotzdem exponiert, über Z1 (B1 nach der Exposition, B2). Die Erklärung nennt B1 und B2,
        # nicht A2, das hinter dem verworfenen Schritt liegt.
        g8 = Graph()
        g8.parse(data=DISCARDED_BRANCH, format="turtle")
        g8, store8 = with_rules(g8)
        _, expl_branch = rows(g8, store8, "explain-exposure.rq",
                              {"VALUES ?target { ex:LotRCPack }": "VALUES ?target { ex:T }"})
        expect({(r[0], r[7]) for r in expl_branch} == {("1 exposure", "Leg"), ("2 derivation", "B1"), ("2 derivation", "B2")},
               f"Erklärung mit verworfenem ersten Schritt: Leg, B1, B2, nicht A2; bekommen {sorted(expl_branch, key=str)}")

        # I8 auf den Beispielen: Am 13.09. hält die Straße die Senke NRW erreichbar; ohne sie nicht
        expect(not i8(graph()), f"I8 am 13.09.: keine Senke, bekommen {i8(graph())}")

        def without_road_lane(h):
            for t in list(h.triples((EX.L_Bonded_Roastery_Road, None, None))) + \
                     list(h.triples((None, None, EX.L_Bonded_Roastery_Road))):
                h.remove(t)
        found = i8(graph(without_road_lane))
        expect(found == {("NetworkCoffeeNRW", "N_RetailNRW")}, f"I8 ohne Straße: Senke NRW, bekommen {found}")

        # I8 und I6 an kleinen Netzen (I8_CASES)
        g6 = Graph()
        g6.parse(data=I8_CASES, format="turtle")
        feb = "2026-02-01T00:00:00Z"
        found = i8(g6, at=feb)
        expect(found == {("NetB", "S2"), ("NetC", "S3"), ("NetD", "S4")},
               f"I8: S2 hinter gemeinsamer Störung, S3 (90 %) und S4 (Ausfall), nicht S1; bekommen {sorted(found)}")
        found = i8(g6, at=feb, outage=True)
        expect(found == {("NetB", "S2"), ("NetD", "S4")},
               f"I8 nur Ausfälle: S2 und S4, nicht S3 (90 %); bekommen {sorted(found)}")
        _, i6c = rows(g6, OxigraphCopy(g6), "I6-critical-sinks-at-risk.rq", {I6_AT: f'"{feb}"^^xsd:dateTime'})
        i6c = {r[1] for r in i6c}
        expect("S1" in i6c and "S2" not in i6c,
               f"I6: meldet S1 (ein Zulauf), nicht S2 (zwei ungestörte Zuläufe); bekommen {sorted(i6c)}")

        # R2 an einem kleinen Netz: Erzeugnisse und Zeit in der Genealogie
        g4 = Graph()
        g4.parse(data=R2_CASES, format="turtle")
        q = (IND / "R2-exposure.rq").read_text()
        rd = {local(a) for a, _, _ in g4.query(q)}
        oxi = {local(a) for a, _, _ in OxigraphCopy(g4).construct(q)}
        expect(rd == oxi, f"R2 am kleinen Netz: Oxigraph {sorted(oxi)} ≠ rdflib {sorted(rd)}")
        expect(rd == {"Harvest", "LotH", "Move", "LotA", "LotC", "LotD", "NoGoods", "Open", "LotO"},
               f"R2 am kleinen Netz: Erzeugnis der Ernte und Erzeugnisse nach der Exposition, nicht LotB und LotB2, "
               f"nicht Edge (endet genau bei Beginn der Wirkung); bekommen {sorted(rd)}")
        # Offene Grenze: Aktivität ohne Ende, Wirkung ohne Ende; R2 liest beides als andauernd, die
        # Erklärung kennzeichnet die Überlappung als nur möglich
        for t4 in g4.query(q):
            g4.add(t4)
        _, expl_open = rows(g4, OxigraphCopy(g4), "explain-exposure.rq",
                            {"VALUES ?target { ex:LotRCPack }": "VALUES ?target { ex:LotO }"})
        expect({(r[0], r[7], r[12]) for r in expl_open} == {("1 exposure", "Open", "possible")},
               f"Erklärung bei offener Grenze: Überlappung nur möglich; bekommen {expl_open}")
    except AssertionError as e:
        failures.append(str(e))
    return failures


if __name__ == "__main__":
    failures = run_test()
    for f in failures:
        print("FEHLER", f)
    print("ok: R1, R2 und I1–I8 wie im Paper, beide Engines gleich" if not failures else f"{len(failures)} Fehler")
    sys.exit(1 if failures else 0)
