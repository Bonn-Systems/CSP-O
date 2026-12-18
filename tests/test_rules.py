"""Test der Regeln (rules/) an kleinen, von Hand gebauten Netzen und auf den Fällen A und B.

1. Knotenklassen und Kurzformen an einem kleinen Netz (DATA).
2. Exposition gegenüber Gefährdungslagen (rules/exposure.rq) an kleinen Fällen: Einfuhren und Ströme,
   Schwelle aus dem Datengraphen, Zeiträume, mehrere Lagen eines Landes. Die Zahlen sind in den
   Kommentaren von Hand hergeleitet, nicht aus einem Regellauf übernommen.
3. Auf den Fällen A und B des Datenraums (tests/faelle/): die abgeleiteten Expositionen und
   cspo:considersExposure gegen die Sollergebnisse in tests/faelle/erwartet.json: die Ergebnisse
   der ursprünglichen Regeln des Datenraums auf denselben Exporten. Zahlen gelten bis auf 10⁻⁶
   relativ als gleich.
Jeder Graph wird auch mit rdflib statt Oxigraph abgeleitet; beide müssen dieselben Tripel geben,
Zahlen nach Wert. Dazu: Jede Regeldatei in rules/ läuft in tools/apply_rules.py und hat eine
cspo:DerivationRule (oder eine Unterklasse) mit dieser cspo:ruleFile in den Modulen. Die
Vorgabeschwellen in rules/exposure.rq passen zur TBox.

Aufruf: python3 tests/test_rules.py   (Exit-Code 1 bei einem Fehler)
"""
import math
import sys
from collections import Counter
from pathlib import Path

from rdflib import Graph, Literal, Namespace, URIRef
from rdflib.namespace import RDF, RDFS, SKOS, XSD

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
from apply_rules import RULES, apply_rules  # noqa: E402
from check_data import functional_findings  # noqa: E402
import json  # noqa: E402

CSPO = Namespace("https://w3id.org/csp-o#")
PROV = Namespace("http://www.w3.org/ns/prov#")
T = Namespace("https://test.example.org/")
MODULES = ("csp-o-core.ttl", "csp-o-reference.ttl", "csp-o-provenance.ttl", "csp-o-statistics.ttl",
           "csp-o-assessment.ttl", "csp-o-resilience.ttl", "csp-o-hazard.ttl")

# Netz mit Fokusregion R1 (in DE). P ist ein Hafen in R1, A ein Hafen in NL, R2 eine Region in DE
# außerhalb des Fokus. H ist ein Krankenhaus, D ein Dialysezentrum und I eine Industrieanlage in R1,
# H2 ein Krankenhaus in R2, C ein Pflegeheim in R1. Q ist ein Hafen in NL an einem Strom ohne Netz.
DATA = """
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
@prefix owl:  <http://www.w3.org/2002/07/owl#> .
@prefix cspo: <https://w3id.org/csp-o#> .
@prefix :     <https://test.example.org/> .

:case a owl:Ontology .
:DE a cspo:Country . :NL a cspo:Country .
:R1 a cspo:AdministrativeRegion ; cspo:locatedIn :DE ; rdfs:label "Region 1"@de .
:R2 a cspo:AdministrativeRegion ; cspo:locatedIn :DE .
:P a cspo:PortLocation ; cspo:locatedIn :R1 .
:A a cspo:PortLocation ; cspo:locatedIn :NL .
:Q a cspo:PortLocation ; cspo:locatedIn :NL .
:H a cspo:Hospital ; cspo:locatedIn :R1 ; rdfs:label "Krankenhaus H"@de .
:H2 a cspo:Hospital ; cspo:locatedIn :R2 .
:D a cspo:DialysisCenter ; cspo:locatedIn :R1 .
:I a cspo:IndustrialFacility ; cspo:locatedIn :R1 .
:C a cspo:CareHome ; cspo:locatedIn :R1 .

:net a cspo:ObservedNetwork ; cspo:focusRegion :R1 .
:Pn a cspo:Node ; cspo:representsArea :P .
:An a cspo:Node ; cspo:representsArea :A .
:Qn a cspo:Node ; cspo:representsArea :Q .
:R2n a cspo:Node ; cspo:representsArea :R2 .

# f1 See A → P, GT071   f2 Straße R2 → P, ohne Warenart   f3 Schiene P → R2, GT08
# f4 See P → A, GT081   f5 See Q → P, GT07, in keinem Netz
:f1 cspo:belongsToNetwork :net ; cspo:flowMode cspo:Maritime ; cspo:fromNode :An ; cspo:toNode :Pn ; cspo:ofCommodity :GT071 .
:f2 cspo:belongsToNetwork :net ; cspo:flowMode cspo:Road ; cspo:fromNode :R2n ; cspo:toNode :Pn ; cspo:ofCommodity cspo:UnclassifiedGoods .
:f3 cspo:belongsToNetwork :net ; cspo:flowMode cspo:Rail ; cspo:fromNode :Pn ; cspo:toNode :R2n ; cspo:ofCommodity :GT08 .
:f4 cspo:belongsToNetwork :net ; cspo:flowMode cspo:Maritime ; cspo:fromNode :Pn ; cspo:toNode :An ; cspo:ofCommodity :GT081 .
:f5 cspo:flowMode cspo:Maritime ; cspo:fromNode :Qn ; cspo:toNode :Pn ; cspo:ofCommodity :GT07 .

# Abhängigkeiten: d1 Vorleistung, d2 Transport, d3 Herkunft, d4 Bedarf, d5 ohne Art; c1 Brücke
:d1 a cspo:Dependency ; cspo:dependent :GT21 ; cspo:dependee :GT20 ; cspo:hasDependencyType cspo:InputDependency .
:d2 a cspo:Dependency ; cspo:dependent :R1 ; cspo:dependee cspo:Rail ; cspo:hasDependencyType cspo:TransportDependency .
:d3 a cspo:Dependency ; cspo:dependent :GT21 ; cspo:dependee :NL ; cspo:hasDependencyType cspo:ImportOriginDependency .
:d4 a cspo:Dependency ; cspo:dependent :H ; cspo:dependee :GT21 ; cspo:hasDependencyType cspo:DemandDependency .
:d5 a cspo:Dependency ; cspo:dependent :X ; cspo:dependee :Y .
:c1 a cspo:CodeCorrespondence ; cspo:fromCode :GT20 ; cspo:toCode :CPA20 .
"""

NODE_CLASSES = (CSPO.SourceNode, CSPO.TransshipmentNode, CSPO.SinkNode, CSPO.ProductionNode)


def node(place):
    return URIRef(f"{place}/node")


def classes(g, n):
    return {c for c in g.objects(n, RDF.type) if c in NODE_CLASSES}


def run_test():
    failures = []

    def expect(cond, msg):
        if not cond:
            failures.append(msg)

    g = apply_rules(Graph().parse(data=DATA, format="turtle"))

    # Umschlag: See-Enden an Häfen, also A (f1, f4) und P (f1, f4); f3 ist Schiene, f5 in keinem Netz.
    # Quelle: A ist Herkunft von f1 nach P in R1 und liegt außerhalb; R2 ist Herkunft von f2 nach P.
    # P ist Herkunft von f3 und f4, liegt aber selbst im Fokus. Q liegt an f5 ohne Netz.
    got = {n: classes(g, n) for n in (T.An, T.Pn, T.R2n, T.Qn)}
    expect(got == {T.An: {CSPO.TransshipmentNode, CSPO.SourceNode}, T.Pn: {CSPO.TransshipmentNode},
                   T.R2n: {CSPO.SourceNode}, T.Qn: set()},
           f"Umschlag und Quelle an den Strom-Enden, bekommen {got}")
    # Waren: A aus f1 (Quelle und Umschlag) und f4 (Umschlag), P aus f1 und f4; GT08 von f3 nicht
    # (Schiene, P keine Quelle); R2 nur ohne Warenart; GT07 von f5 nicht.
    goods = {n: set(g.objects(n, CSPO.ofCommodity)) for n in (T.An, T.Pn, T.R2n)}
    expect(goods == {T.An: {T.GT071, T.GT081}, T.Pn: {T.GT071, T.GT081}, T.R2n: set()},
           f"Waren am Knoten aus den Strömen hinter der Klasse, ohne cspo:UnclassifiedGoods, bekommen {goods}")

    # Senke: die Fokusregion R1, das Krankenhaus H und das Dialysezentrum D in R1; Produktion: I in R1.
    # Nicht H2 (R2), nicht C (Pflegeheime fragen im Datenraum nichts nach).
    new = {node(T.R1): ({CSPO.SinkNode}, CSPO.representsArea, T.R1),
           node(T.H): ({CSPO.SinkNode}, CSPO.representsFacility, T.H),
           node(T.D): ({CSPO.SinkNode}, CSPO.representsFacility, T.D),
           node(T.I): ({CSPO.ProductionNode}, CSPO.representsFacility, T.I)}
    for n, (cls, prop, place) in new.items():
        expect(classes(g, n) == cls and (n, RDF.type, CSPO.Node) in g and (n, prop, place) in g,
               f"{n}: angelegter Knoten {cls} mit {prop.n3()} {place.n3()}, bekommen {classes(g, n)}")
    expect(not classes(g, node(T.H2)) and not classes(g, node(T.C)),
           "kein Knoten für ein Krankenhaus außerhalb des Fokus oder ein Pflegeheim")
    expect(g.value(node(T.R1), RDFS.label) == Literal("Region 1", lang="de"),
           "der angelegte Knoten trägt das Label seines Orts")
    members = set(g.objects(T.net, CSPO.includesNode))
    expect(members == {T.An, T.Pn, T.R2n} | set(new),
           f"das Netz enthält genau die klassifizierten Knoten, bekommen {sorted(members)}")

    # Herkunft: nur die vier angelegten Knoten stammen aus dem Lauf von node-roles; die
    # Kurzformen legen nichts an und haben keinen Lauf.
    run = URIRef(str(T.case) + "/derivation/rule/node-roles")
    generated = set(g.subjects(PROV.wasGeneratedBy, run))
    expect(generated == set(new), f"prov:wasGeneratedBy nur an den angelegten Knoten, bekommen {sorted(generated)}")
    expect((run, RDF.type, CSPO.DeductiveInference) in g and g.value(run, RDFS.label) == Literal("rules/node-roles.rq"),
           "der Lauf ist eine cspo:DeductiveInference mit der Regeldatei als Label")
    expect(len(set(g.subjects(RDF.type, CSPO.DeductiveInference))) == 1, "genau ein Regellauf")

    # Kurzformen: dependsOn für alle fünf, dazu je eine Unterproperty für d1, d3, d4; c1 → closeMatch.
    expect(set(g.subject_objects(CSPO.dependsOn)) == {(T.GT21, T.GT20), (T.R1, CSPO.Rail), (T.GT21, T.NL),
                                                      (T.H, T.GT21), (T.X, T.Y)}, "cspo:dependsOn für jede Abhängigkeit")
    expect(set(g.subject_objects(CSPO.requiresInput)) == {(T.GT21, T.GT20)}
           and set(g.subject_objects(CSPO.importsFrom)) == {(T.GT21, T.NL)}
           and set(g.subject_objects(CSPO.demands)) == {(T.H, T.GT21)},
           "Unterproperty nur für Vorleistung, Herkunft und Bedarf")
    expect(set(g.subject_objects(SKOS.closeMatch)) == {(T.GT20, T.CPA20)}, "skos:closeMatch aus der Brücke")

    # Beide Engines geben dieselben Tripel (der Commit im Kommentar ist in beiden gleich).
    h = apply_rules(Graph().parse(data=DATA, format="turtle"), engine="rdflib")
    diff = set(g) ^ set(h)
    expect(not diff, f"Oxigraph und rdflib unterscheiden sich in {len(diff)} Tripeln, z. B. {sorted(diff)[:3]}")

    # Jede Regeldatei läuft und hat genau eine Ableitungsregel in den Modulen.
    tbox = Graph()
    for m in MODULES:
        tbox.parse(ROOT / m)
    files = {p.relative_to(ROOT).as_posix() for p in (ROOT / "rules").glob("*.rq")}
    expect(files == {r.relative_to(ROOT).as_posix() for r in RULES},
           f"tools/apply_rules.py führt genau die Dateien in rules/ aus, nicht {sorted(files)}")
    rule_classes = set(tbox.transitive_subjects(RDFS.subClassOf, CSPO.DerivationRule))
    for f in sorted(files):
        rules = [r for r in tbox.subjects(CSPO.ruleFile, Literal(f))
                 if any((r, RDF.type, c) in tbox for c in rule_classes)]
        expect(rules, f"{f}: keine cspo:DerivationRule mit dieser Regeldatei in den Modulen")
    for r, f in tbox.subject_objects(CSPO.ruleFile):
        expect(str(f) in files, f"{r.n3()} nennt {f}, die es in rules/ nicht gibt")

    # Die Vorgabeschwellen in rules/exposure.rq passen zu cspo:defaultExposureThreshold in
    # csp-o-assessment; die funktionale cspo:exposureThreshold setzt nur ein Datengraph.
    text = (ROOT / "rules" / "exposure.rq").read_text()
    expect(not list(tbox.subject_objects(CSPO.exposureThreshold)),
           "die Module setzen keine cspo:exposureThreshold (sonst widerspricht ihr jeder Sensitivitätslauf)")
    for rule in (CSPO.ImportOriginExposureRule, CSPO.FlowOriginExposureRule):
        value = tbox.value(rule, CSPO.defaultExposureThreshold)
        marker = f"BIND (cspo:{rule.split('#')[-1]} AS ?rule)\n    BIND ({value} AS ?default)"
        expect(value is not None and marker in text,
               f"Vorgabeschwelle von {rule.split('#')[-1]} in rules/exposure.rq weicht von der TBox ab ({value})")

    hazard_cases(expect)
    against_cases(expect)
    expect(not ENGINE_DIFFS, f"Oxigraph und rdflib unterscheiden sich auf {len(ENGINE_DIFFS)} Graphen: {ENGINE_DIFFS[:3]}")
    expect(not FUNCTIONAL, f"funktionale Properties mit mehreren Werten an abgeleiteten Dingen: {FUNCTIONAL[:3]}")
    return failures


# --- Exposition gegenüber Gefährdungslagen ---

SC = """
@prefix xsd:  <http://www.w3.org/2001/XMLSchema#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
@prefix skos: <http://www.w3.org/2004/02/skos/core#> .
@prefix sosa: <http://www.w3.org/ns/sosa/> .
@prefix cspo: <https://w3id.org/csp-o#> .
@prefix :     <https://test.example.org/> .

# Netz mit Fokusregion R1 (in DE), Hafen P in R1, Hafen Q in R2 (DE), Hafen A in NL. Amtliche
# Ströme von 2024, Modellströme von 2023. Je Ort ein Knoten <Ort/node>.
:DE a cspo:Country . :NL a cspo:Country .
:R1 a cspo:AdministrativeRegion ; cspo:locatedIn :DE .
:R2 a cspo:AdministrativeRegion ; cspo:locatedIn :DE .
:P a cspo:PortLocation ; cspo:locatedIn :R1 .
:Q a cspo:PortLocation ; cspo:locatedIn :R2 ; rdfs:label "Hafen Q"@de .
:A a cspo:PortLocation ; cspo:locatedIn :NL .
:net a cspo:ObservedNetwork ; cspo:focusRegion :R1 .
:sea a cspo:StatisticalSurvey ; cspo:weightBasis cspo:GrossWeightInclContainer .
:iww a cspo:StatisticalSurvey ; cspo:weightBasis cspo:GoodsWeight .
:model a cspo:EstimationModel ; cspo:weightBasis cspo:GoodsWeight .
:GT07 cspo:inScheme cspo:NST2007 . :GT071 cspo:inScheme cspo:NST2007 ; skos:broader :GT07 .
:GT08 cspo:inScheme cspo:NST2007 . :GT081 cspo:inScheme cspo:NST2007 ; skos:broader :GT08 .
:GT085 cspo:inScheme cspo:NST2007 ; skos:broader :GT08 .
"""
PLACES = ("R1", "R2", "P", "Q", "A", "B")


def year(y):
    return (f'cspo:validFrom "{y}-01-01T00:00:00"^^xsd:dateTime ; '
            f'cspo:validUntil "{y + 1}-01-01T00:00:00"^^xsd:dateTime')


def nd(place):
    return f"<{T}{place}/node>"


NODES = "".join(f"{nd(p)} a cspo:Node ; cspo:representsArea :{p} .\n" for p in PLACES)


def flow(name, origin, dest, mode, method, tonnes, goods, y=2024):
    goods = goods if ":" in goods else ":" + goods
    return (f":{name} a cspo:MaterialFlow ; cspo:belongsToNetwork :net ; cspo:fromNode {nd(origin)} ; "
            f"cspo:toNode {nd(dest)} ; cspo:flowMode cspo:{mode} ; cspo:accordingTo :{method} ; "
            f"cspo:ofCommodity {goods} ; cspo:flowRate :{name}_rate ; {year(y)} .\n"
            f":{name}_rate a cspo:QuantityValue ; cspo:numericValue {tonnes:.1f} ; cspo:hasUnit cspo:Tonne ; "
            f"cspo:perPeriod cspo:Year .\n")


NUMBERS = {XSD.decimal, XSD.double, XSD.integer, XSD.float}
ENGINE_DIFFS = []   # Graphen, auf denen rdflib anderes ableitet als Oxigraph


def by_value(g):
    """Die Tripel von g, Zahlen nach Wert: Die Engines schreiben Dezimalzahlen verschieden lang."""
    return {tuple(("Zahl", round(float(x), 9)) if isinstance(x, Literal) and x.datatype in NUMBERS else x
                  for x in t) for t in g}


FUNCTIONAL = []     # (Subjekt, Property, Werte) aus den Regeln mit mehreren Werten einer funktionalen Property
_TBOX = []


def tbox():
    if not _TBOX:
        g = Graph()
        for m in MODULES:
            g.parse(ROOT / m)
        _TBOX.append(g)
    return _TBOX[0]


def check_functional(g, before):
    """Funktionale Properties an dem, was die Regeln abgeleitet haben (Subjekte neuer Tripel)."""
    new = {s for s, p, o in g if (s, p, o) not in before}
    FUNCTIONAL.extend((s, p, v) for s, p, v in functional_findings(g, tbox()) if s in new)


def derive(*parts):
    """Die Regeln auf SC + Knoten + parts, in Oxigraph; rdflib zum Vergleich."""
    text = SC + NODES + "".join(parts)
    before = Graph().parse(data=text, format="turtle")
    g = apply_rules(Graph().parse(data=text, format="turtle"))
    h = apply_rules(Graph().parse(data=text, format="turtle"), engine="rdflib")
    a, b = by_value(g), by_value(h)
    if a != b:
        ENGINE_DIFFS.append(f"{len(a - b)} Tripel nur aus Oxigraph, {len(b - a)} nur aus rdflib")
    check_functional(g, before)
    return g


RISK = """
:cpa cspo:inScheme cspo:CPA21 .
:US a cspo:Country . :B a cspo:PortLocation ; cspo:locatedIn :US .
:hzNL a cspo:HazardSituation ; cspo:hazardIn :NL ; """ + year(2024) + """ .
:hzUS a cspo:HazardSituation ; cspo:hazardIn :US ; """ + year(2024) + """ .
:hzDE a cspo:HazardSituation ; cspo:hazardIn :DE ; """ + year(2024) + """ .
:raNL a cspo:RiskAssessment ; cspo:assesses :NL ; cspo:hasIndicatorValue :vNL .
:vNL cspo:ofIndicator cspo:EventRiskScore ; cspo:numericValue 0.6 .
:raUS a cspo:RiskAssessment ; cspo:assesses :US ; cspo:hasIndicatorValue :vUS .
:vUS cspo:ofIndicator cspo:EventRiskScore ; cspo:numericValue 0.15 .
:raDE a cspo:RiskAssessment ; cspo:assesses :DE ; cspo:hasIndicatorValue :vDE .
:vDE cspo:ofIndicator cspo:EventRiskScore ; cspo:numericValue 0.9 .
:dNL a cspo:Dependency ; cspo:hasDependencyType cspo:ImportOriginDependency ; cspo:dependent :cpa ; cspo:dependee :NL ;
     cspo:share 0.3 ; """ + year(2024) + """ .
:dUS a cspo:Dependency ; cspo:hasDependencyType cspo:ImportOriginDependency ; cspo:dependent :cpa ; cspo:dependee :US ;
     cspo:share 0.6 ; """ + year(2024) + """ .
:raDepNL a cspo:RiskAssessment ; cspo:assesses :dNL .
"""


def hazard_cases(expect):
    # W14: Exposition gegenüber der Gefährdungslage eines Landes, Stärke = Anteil × Ereignisrisiko.
    # Einfuhren von :cpa aus NL (Anteil 0,3) und US (0,6); Ströme A (NL) → P und B (US) → P ins
    # Netz; Ereignisrisiko NL 0,6, US 0,15.
    exp_q = """PREFIX cspo: <https://w3id.org/csp-o#>
        SELECT ?item ?hz ?level WHERE { ?e a cspo:Exposure ; cspo:exposedItem ?item ; cspo:exposureSource ?hz ;
                                            cspo:exposureLevel ?level }"""

    def exposures(g):
        return sorted((str(i).rsplit("/", 1)[-1], str(h).rsplit("/", 1)[-1], round(float(l), 3)) for i, h, l in g.query(exp_q))

    flows_ab = (flow("fa", "A", "P", "Maritime", "sea", 100, "GT071")
                + flow("fb", "B", "P", "Maritime", "sea", 100, "GT071")
                + flow("fd", "R2", "P", "Road", "iww", 100, "GT071"))
    # Einfuhren: NL 0,3 · 0,6 = 0,18 ≥ 0,1; US 0,6 · 0,15 = 0,09 < 0,1.
    # Ströme: aus NL 0,6 ≥ 0,5; aus US 0,15 < 0,5; aus R2 (Heimatland DE) nie.
    g = derive(RISK, flows_ab)
    got = exposures(g)
    expect(got == [("cpa", "hzNL", 0.18), ("fa", "hzNL", 0.6)],
           f"W14: nur die Einfuhren aus NL (0,18) und der Strom aus NL (0,6) erreichen 0,1 / 0,5; bekommen {got}")
    e_nl = g.value(None, CSPO.exposureVia, T.dNL)
    e_fa = g.value(None, CSPO.exposedItem, T.fa)
    expect(e_nl is not None and (T.raDepNL, CSPO.considersExposure, e_nl) in g,
           "W14: die Risikobewertung der Abhängigkeit berücksichtigt ihre Exposition")
    expect(e_fa is not None and g.value(e_fa, CSPO.exposureVia) is None,
           "W14: die Einfuhr-Exposition nennt die Abhängigkeit, die Strom-Exposition keine")
    # Sensitivität: Ein Datengraph senkt die Einfuhrschwelle auf 0,05 → die US-Einfuhren (0,09) zählen.
    g = derive(RISK, flows_ab, "cspo:ImportOriginExposureRule cspo:exposureThreshold 0.05 .\n")
    got = exposures(g)
    expect(("cpa", "hzUS", 0.09) in got, f"W14: die Schwelle im Datengraphen ersetzt die Vorgabe; bekommen {got}")
    # Eine Gefährdungslage eines anderen Zeitraums zählt nicht.
    hz = ":hzNL a cspo:HazardSituation ; cspo:hazardIn :NL ; "
    g = derive(RISK.replace(hz + year(2024), hz + year(2023)), flows_ab)
    expect(not [x for x in exposures(g) if x[1] == "hzNL"],
           "W14: die Gefährdungslage 2023 setzt Einfuhren und Ströme 2024 nicht aus")

    ts = lambda d: f'"{d}T00:00:00"^^xsd:dateTime'

    # Zwei Gefährdungslagen für NL (2023, 2024) und eine Abhängigkeit ohne Zeitraum: zwei
    # Expositionen mit je einer Lage. Zwei Bewertungen für NL (2023: 0,6, 2024: 0,8): die Lage
    # 2024 nimmt 0,8, also 0,3 · 0,8 = 0,24; die Lage 2023 nimmt 0,6, also 0,18.
    risk = (RISK.split(":dNL a cspo:Dependency")[0]
            + ":dNL a cspo:Dependency ; cspo:hasDependencyType cspo:ImportOriginDependency ; cspo:dependent :cpa ; "
              "cspo:dependee :NL ; cspo:share 0.3 .\n"
            + ":raNL cspo:validFrom " + ts("2023-01-01") + " ; cspo:validUntil " + ts("2024-01-01") + " .\n"
            + ":raNL24 a cspo:RiskAssessment ; cspo:assesses :NL ; cspo:hasIndicatorValue :vNL24 ; " + year(2024) + " .\n"
            + ":vNL24 cspo:ofIndicator cspo:EventRiskScore ; cspo:numericValue 0.8 .\n"
            + ":hzNL23 a cspo:HazardSituation ; cspo:hazardIn :NL ; " + year(2023) + " .\n")
    g = derive(risk)
    q = """PREFIX cspo: <https://w3id.org/csp-o#>
           SELECT ?hz ?level WHERE { ?e cspo:exposedItem <https://test.example.org/cpa> ; cspo:exposureSource ?hz ;
                                        cspo:exposureLevel ?level }"""
    got = sorted((str(h).rsplit("/", 1)[-1], round(float(l), 3)) for h, l in g.query(q))
    expect(got == [("hzNL", 0.24), ("hzNL23", 0.18)], f"zwei Lagen, je eine Exposition mit der Bewertung ihres Jahres; bekommen {got}")


# --- Fälle A und B des Datenraums ---

def describe(g, s):
    """Was g über ein abgeleitetes Ding sagt, ohne Herkunft: (Aussagen ohne Zahlen, Zahlen).
    Eine Mengenangabe steht für Einheit und Zeitbezug; ihre Zahl kommt getrennt, damit Zahlen mit
    Toleranz verglichen werden."""
    facts, numbers = set(), []
    for p, o in g.predicate_objects(s):
        if p == PROV.wasGeneratedBy:
            continue
        if (o, RDF.type, CSPO.QuantityValue) in g:
            facts.add((p, g.value(o, CSPO.hasUnit), g.value(o, CSPO.perPeriod)))
            numbers.append((str(p), float(g.value(o, CSPO.numericValue))))
        elif isinstance(o, Literal) and o.datatype in NUMBERS:
            numbers.append((str(p), float(o)))
        else:
            facts.add((p, o))
    return frozenset(facts), tuple(sorted(numbers))


def same_numbers(a, b):
    return len(a) == len(b) and all(p == q and math.isclose(v, w, rel_tol=1e-6) for (p, v), (q, w) in zip(a, b))


def as_n3(fact):
    return [x.n3() if x is not None else None for x in fact]


def against_cases(expect):
    """Die Expositionen und cspo:considersExposure auf Fall A und B gegen die Sollergebnisse."""
    expected = json.loads((ROOT / "tests" / "faelle" / "erwartet.json").read_text(encoding="utf-8"))["regeln"]
    for case in ("hamburg", "rhein"):
        base = Graph().parse(ROOT / "tests" / "faelle" / f"{case}.ttl")
        before = Graph()
        before += base
        own = apply_rules(base)
        check_functional(own, before)
        want = [(sorted(map(tuple, f)), tuple(map(tuple, nums))) for f, nums in expected[case]["Exposure"]]
        rest = [(sorted(map(tuple, map(as_n3, f))), nums) for f, nums in
                (describe(own, s) for s in own.subjects(RDF.type, CSPO.Exposure))]
        for facts, numbers in want:
            match = next((x for x in rest if x[0] == facts and same_numbers(numbers, x[1])), None)
            if match is None:
                expect(False, f"Fall {case}: erwartete Exposition fehlt: {facts[:4]} {numbers}")
            else:
                rest.remove(match)
        for facts, numbers in rest:
            expect(False, f"Fall {case}: nicht erwartete Exposition: {facts[:4]} {numbers}")
        got = sorted([str(ra), sorted(map(str, describe(own, e)[0]))]
                     for ra, e in own.subject_objects(CSPO.considersExposure))
        want_c = sorted([ra, sorted(f)] for ra, f in expected[case]["considersExposure"])
        expect(got == want_c, f"Fall {case}: cspo:considersExposure weicht ab ({len(got)} statt {len(want_c)})")


if __name__ == "__main__":
    failures = run_test()
    for f in failures:
        print("FEHLER", f)
    print("ok: Regeln wie erwartet, beide Engines gleich" if not failures else f"{len(failures)} Fehler")
    sys.exit(1 if failures else 0)
