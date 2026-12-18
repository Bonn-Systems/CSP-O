"""Fehlerklassen für E2 (Kern und Resilienz): Welche eingebauten Fehler erkennen OWL und SHACL?

Das Paper beschreibt ein Korpus fehlerhafter Graphen in zehn Fehlerklassen (E2, „error-injection corpus“).
Dieser Test baut es aus den Beispielen csp-o-examples.ttl und csp-o-resilience-examples.ttl:
- Jeder Fall ist das unveränderte Beispiel (beide Dateien) mit genau einem eingebauten Fehler. Der
  Fehler steht als SPARQL Update im Fall, mit Begründung, was ihn erkennen soll oder warum nichts ihn
  erkennen kann. Ein Fall, der den Graphen nicht ändert, ist ein Fehler im Test.
- OWL: HermiT prüft die Konsistenz von TBox aller Module + Fall (tools/Consistency.java). Die TBox
  kommt aus `robot merge` (ohne owl:imports, sonst lädt die OWL API über das Netz) und steht mit dem
  Fall in einer Datei. Erkannt heißt: inkonsistent. Unerfüllbare Klassen zählen mit, soweit sie ein
  Einzelding haben (das gilt für den einzigen Fall, der eine Klassenaussage ändert, K8.5).
- SHACL: alle Shapes mit denselben Einstellungen wie tools/check_shapes.py (klassifizierte TBox als
  ont_graph, RDFS-Inferenz, csp-o-align.ttl im Datengraphen). Erkannt heißt: ein Verstoß
  (sh:Violation), den die unveränderten Beispiele nicht auch haben. Neue Warnungen werden genannt,
  zählen aber nicht.
- Ein Prüfer erkennt einen Fall nur, wenn er dort etwas meldet, was er an den unveränderten Graphen
  nicht meldet. Falsch-Positive: Meldungen an den unveränderten Graphen (Kernbeispiele allein;
  Kern- und Resilienzbeispiele zusammen).
- Dazu nennt der Test, welche Bedingungen der Kern- und Resilienz-Shapes, die
  tests/test_shape_mutations.py --kern nicht mutieren kann (SPARQL, sh:xone, sh:or, zusammengesetzter
  Pfad), das Korpus auslöst.
- Sollklassen: Pflichtverstoß, erwartete Warnung oder
  zulässiger Zustand (SOLL). Die Erkennungsraten zählen nur die Pflichtverstöße; eine erwartete
  Warnung muss als Warnung kommen, ein zulässiger Zustand ohne Meldung bleiben.
- Mit --inferenzvergleich läuft SHACL zusätzlich wie in E4 auf großen Graphen (Oberklassen aus der
  klassifizierten TBox materialisiert, keine Inferenz); der Test nennt je Graph, ob Fokus-Knoten,
  Bedingungen und Schweregrade gleich sind.
Je Fall ist dokumentiert, was erwartet wird (owl, shacl mit den Shapes, die melden sollen). Der Test
schlägt fehl (Exit-Code 1), wenn ein Prüfer einen erwarteten Fall nicht erkennt, eine SHACL-Erkennung
nicht von einer der genannten Shapes kommt, die unveränderten Graphen etwas melden oder ein Fall den
Graphen nicht ändert. Mehr Erkennung als dokumentiert meldet er, ohne fehlzuschlagen.

Aufruf: python3 tests/test_fehlerklassen.py [klassifizierte TBox] [--java <java eines JDK>]
            [--robot-jar <robot.jar>] [--jobs N] [--arbeitsordner <Ordner>] [-v] [--markdown]
            [--inferenzvergleich]
  --java           Java mit Compiler (für tools/Consistency.java); Standard: java im PATH
  --jobs           parallele SHACL-Prozesse (Standard: Kerne − 2, höchstens 8); HermiT läuft daneben
                   mit --java-jobs Prozessen (Standard 2)
  --arbeitsordner  dort bleiben TBox und Fälle für HermiT liegen (Standard: temporär)
  -v               je Fall die neuen Meldungen
  --markdown       die Fallliste als Markdown-Tabelle (für docs/fehlerklassen-e2.md)
"""
import argparse
import os
import re
import subprocess
import sys
import tempfile
import time
from collections import Counter, namedtuple
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from pathlib import Path

from pyshacl import validate
from rdflib import BNode, Graph, Namespace, URIRef
from rdflib.collection import Collection
from rdflib.namespace import OWL, RDF, RDFS

ROOT = Path(__file__).resolve().parent.parent
SH = Namespace("http://www.w3.org/ns/shacl#")
SHAPES = ("csp-o-shapes.ttl", "csp-o-resilience-shapes.ttl", "csp-o-shapes-reference.ttl",
          "csp-o-shapes-provenance.ttl", "csp-o-shapes-statistics.ttl", "csp-o-shapes-assessment.ttl",
          "csp-o-shapes-hazard.ttl")
CSPO_SHAPES = ("csp-o-shapes.ttl", "csp-o-resilience-shapes.ttl")
CORE = ("csp-o-examples.ttl",)
BASE = ("csp-o-examples.ttl", "csp-o-resilience-examples.ttl")
PREFIXES = """PREFIX ex:   <https://w3id.org/csp-o/example#>
PREFIX cspo: <https://w3id.org/csp-o#>
PREFIX iof:  <https://spec.industrialontologies.org/ontology/construct/>
PREFIX owl:  <http://www.w3.org/2002/07/owl#>
PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
PREFIX xsd:  <http://www.w3.org/2001/XMLSchema#>
PREFIX cbv:  <https://ref.gs1.org/cbv/>
"""
CLASSES = {
    "K1": "Kategorienfehler",
    "K2": "Ebenenkonflikte",
    "K3": "Verkehrsträgerkonflikte",
    "K4": "Kontinuitätsbrüche in Transportketten",
    "K5": "Zeitinversionen",
    "K6": "falsche Multi- oder Intermodalität",
    "K7": "Transformation ohne Identitätswechsel",
    "K8": "Konditionierung mit neuer Charge",
    "K9": "inkonsistente Störungsangaben",
    "K10": "fehlende Pflichtangaben",
}

# owl: erwartet HermiT-Inkonsistenz; shacl: Node Shapes, von denen mindestens eine einen neuen Verstoß
# meldet (leer: SHACL erkennt den Fall nicht); warum: Begründung, bei „keine“ warum nicht.
Case = namedtuple("Case", "id title update owl shacl why")
# Sollklassen: Jeder Fall ist ein Pflichtverstoß, den mindestens ein
# Prüfer melden soll, außer den hier genannten. Erwartete Warnung: SHACL meldet eine neue Warnung und
# keinen neuen Verstoß, HermiT findet den Graphen konsistent. Zulässiger Zustand: keine neue Meldung,
# konsistent. Die Erkennungsraten beziehen sich auf die Pflichtverstöße.
SOLL = {"K1.12": "Warnung", "K9.9": "Warnung", "K10.15": "zulässig"}


def replace(s, p, new):
    """Alle Werte von s p durch new ersetzen."""
    return f"DELETE {{ {s} {p} ?o }} INSERT {{ {s} {p} {new} }} WHERE {{ {s} {p} ?o }}"


def swap(s, p, old, new):
    """Einen Wert von s p ersetzen (ändert nichts, wenn es ihn nicht gibt)."""
    return f"DELETE {{ {s} {p} {old} }} INSERT {{ {s} {p} {new} }} WHERE {{ {s} {p} {old} }}"


def add(triples):
    return f"INSERT DATA {{ {triples} }}"


def drop(s, p):
    return f"DELETE WHERE {{ {s} {p} ?o }}"


def set_quantity(s, p, q, new):
    """In der Mengenangabe s p [ ] den Wert von q ersetzen."""
    return (f"DELETE {{ ?v {q} ?o }} INSERT {{ ?v {q} {new} }} "
            f"WHERE {{ {s} {p} ?v . ?v {q} ?o }}")


NEW_LOT = ('ex:LotBan77R a cspo:MaterialLot ; rdfs:label "Bananen EC-2026-077, gereift"@de ; '
           'cspo:ofCommodity ex:Bananas ; cspo:lotNumber "EC-2026-077-R" ; '
           'cspo:hasQuantity [ a cspo:QuantityValue ; cspo:numericValue 21.5 ; cspo:hasUnit cspo:Tonne ] .')

CASES = [
    # --- K1 Kategorienfehler: ein Ding der falschen BFO-Kategorie (Informationsentität, materielle
    #     Entität, Ort, Prozess). Grundlage: Disjunktheit aus BFO und CSP-O.
    Case("K1.1", "Knoten zusätzlich als Containerterminal typisiert",
         add("ex:N_CTH a cspo:ContainerTerminal ."), True, (),
         "Knoten ⊑ Informationsentität, Anlage ⊑ materielle Entität: disjunkt (BFO). SHACL sieht als "
         "Anlage nur ein fehlendes cspo:locatedIn, und das ist eine Warnung."),
    Case("K1.2", "Umschlag findet in einem Ort statt statt in einer Anlage",
         replace("ex:TS1", "cspo:occursAtFacility", "ex:Hamburg"), True,
         ("TransshipmentShape", "StationaryActivityShape"),
         "Wertebereich iof:Facility gegen cspo:Location (Ort ⊑ Site): disjunkt. SHACL: Abschnitte und "
         "Knoten passen nicht zur Anlage des Umschlags."),
    Case("K1.3", "EPCIS-Ereignisdatensatz als Transportabschnitt typisiert",
         add("ex:EvtLeg1Departing a cspo:TransportLeg ."), True, ("TransportLegShape",),
         "Ereignisdatensatz ⊑ Informationsentität gegen Prozess: disjunkt (Entscheidung (d) im Kern). "
         "SHACL: dem „Abschnitt“ fehlen Abgangs-, Bestimmungsort und Verkehrsträger."),
    Case("K1.4", "Abschnitt befördert die Ware (Warenart) statt der Charge",
         replace("ex:Leg3", "cspo:transportsGoods", "ex:GreenCoffee"), True, (),
         "cspo:transportsGoods ⊑ cspo:involvesGoods mit Wertebereich cspo:Goods (materiell) gegen "
         "cspo:Commodity (Informationsentität). SHACL: Unter RDFS-Inferenz wird die Ware zum Gut; für "
         "Güter gibt es keine Shape."),
    Case("K1.5", "Ist-Strom nennt die Charge als Ware",
         replace("ex:F_Actual_GC_Rail_2026_09", "cspo:ofCommodity", "ex:LotGC4711"), True,
         ("CommodityCodeShape",),
         "Wertebereich cspo:Commodity (Informationsentität) gegen Charge (materiell). SHACL: Die Charge "
         "wird über den Wertebereich zur Ware und hat keinen HS-Code."),
    Case("K1.6", "Knoten repräsentiert den Knoten eines anderen Netzes statt der Anlage",
         replace("ex:N_DC", "cspo:representsFacility", "ex:NB_DC"), True, ("TransportLegShape",),
         "Wertebereich iof:Facility gegen cspo:Node. SHACL: Der Bestimmungsort von Leg4 liegt nicht in "
         "der „Anlage“ des Zielknotens der Relation."),
    Case("K1.7", "Anlage als Betreiber eines Knotens",
         replace("ex:N_CTH", "cspo:operatedBy", "ex:CTHamburg"), False, (),
         "Nicht erkennbar: iof:Agent ist nur materielle Entität, iof:Facility und iof:Organization sind "
         "beide Objektaggregate; nichts macht Akteur und Anlage disjunkt. Die Anlage hat ein Label und "
         "erfüllt so shp:AgentShape. Vorschlag: Disjunktheit iof:Agent/iof:Facility in CSP-O erwägen."),
    Case("K1.8", "Zug als Ladungsträger eines Abschnitts",
         replace("ex:Leg3", "cspo:usesLoadCarrier", "ex:Train01"), False, (),
         "Nicht erkennbar: Transportmittel und Ladungsträger sind beide iof:MaterialArtifact und nicht "
         "disjunkt; der Wertebereich ist eine Vereinigung, die die RDFS-Inferenz nicht auswertet. Vorschlag: "
         "cspo:TransportMeans und cspo:LoadCarrier disjunkt (iof:Trailer ist kein Transportmittel, "
         "Sattelauflieger blieben gültig)."),
    Case("K1.9", "Stufe nennt eine Anlagenklasse als Tätigkeitstyp",
         swap("ex:CS_Packaging", "cspo:stageActivityType", "cspo:PackagingActivity", "cspo:ProcessingPlant"),
         False, ("StageShape",),
         "SPARQL-Bedingung an shp:StageShape. OWL: Typverweise sind Annotationen (kein Punning), mit Absicht "
         "ohne logische Wirkung."),
    Case("K1.10", "Stufe nennt eine Rollenklasse als Anlagentyp",
         swap("ex:CS_Retail", "cspo:stageFacilityType", "cspo:RetailOutlet", "iof:RetailerRole"), False,
         ("StageShape",), "Wie K1.9."),
    Case("K1.11", "Stufe nennt eine Anlagenklasse als Rollentyp",
         swap("ex:CS_Retail", "cspo:stageRoleType", "iof:RetailerRole", "cspo:RetailOutlet"), False,
         ("StageShape",), "Wie K1.9."),
    Case("K1.12", "Abfahrtsdatensatz mit dem Geschäftsschritt einer Erzeugung",
         swap("ex:EvtLeg1Departing", "cspo:hasBizStep", "cbv:BizStep-departing", "cbv:BizStep-commissioning"),
         False, (),
         "Nur Warnung, mit Absicht: shp:EventRecordBizStepShape hat sh:severity sh:Warning, weil CBV-Schritte "
         "nicht eindeutig einem Aktivitätstyp entsprechen. Zählt hier nicht als erkannt."),
    Case("K1.13", "Kritikalitätseinstufung einer Relation",
         replace("ex:RatingRetailNRW", "cspo:ratesEntity", "ex:L_DC_Retail"), True, ("CriticalityRatingShape",),
         "Wertebereich Ware ⊔ Knoten; Relation, Knoten und Ware sind disjunkt (AllDisjointClasses). SHACL: "
         "sh:or der Klassen."),

    # --- K2 Ebenenkonflikte: Konformität (Ausführung → Netz → Muster) zeigt aus dem Muster oder Netz
    #     heraus oder überspringt eine Ebene.
    Case("K2.1", "Knoten des Kaffeenetzes entspricht einer Stufe des Bananenmusters",
         swap("ex:N_Roastery", "cspo:conformsToStage", "ex:CS_IndustrialRoasting", "ex:BS_Ripening"), False,
         ("NodeShape", "LaneShape"),
         "shp:NodeShape: Stufe nicht im Muster des Netzes; dazu passen die Relationen nicht mehr zu "
         "ihren Übergängen."),
    Case("K2.2", "Terminalknoten des Bananennetzes entspricht der Terminalstufe des Kaffeemusters",
         replace("ex:NB_CTA", "cspo:conformsToStage", "ex:CS_ImportTerminal"), False,
         ("NodeShape", "LaneShape"), "Wie K2.1 (Kopierfehler zwischen zwei Netzen)."),
    Case("K2.3", "Netz entspricht dem Muster einer anderen Ware",
         replace("ex:NetworkBananaNRW", "cspo:conformsToPattern", "ex:PatternCoffee"), False,
         ("NodeShape",), "shp:NodeShape an jedem Knoten des Netzes: Stufen nicht im Muster."),
    Case("K2.4", "Relation entspricht einem Übergang des fremden Musters",
         replace("ex:LB_CTB_Koeln", "cspo:conformsToTransition", "ex:CT03"), False, ("LaneShape",),
         "Erkannt nur mittelbar: Die Knoten der Relation entsprechen nicht den Stufen von CT03. Ob der "
         "Übergang zum Muster des Netzes gehört, prüft keine Shape."),
    Case("K2.5", "Ausführung der Bananencharge folgt dem Kaffeenetz",
         replace("ex:Exec_Ban88", "cspo:conformsToNetwork", "ex:NetworkCoffeeNRW"), False, (),
         "Nicht erkannt: Keine Shape prüft, ob die befahrenen Relationen und realisierten Knoten einer "
         "Ausführung zu dem Netz gehören, dem sie folgt. Vorschlag: SPARQL-Bedingung an "
         "cspo:SupplyChainExecution (executesLane/executesNode der Schritte ∈ hasLane/hasNode des Netzes)."),
    Case("K2.6", "Abschnitt befährt eine Relation des fremden Netzes",
         replace("ex:LegB88_2", "cspo:executesLane", "ex:L_CTH_Bonded"), False, ("TransportLegShape",),
         "Erkannt über die Orte: CTB und Köln passen nicht zu den Knoten der Relation. Die "
         "Netzzugehörigkeit selbst prüft keine Shape (wie K2.5)."),
    Case("K2.7", "Röstung realisiert die Musterstufe statt des Netzknotens",
         replace("ex:Roast1", "cspo:executesNode", "ex:CS_IndustrialRoasting"), True, ("NodeShape",),
         "Ebene übersprungen: Wertebereich cspo:Node gegen cspo:StageSpecification (AllDisjointClasses). "
         "SHACL: Die Stufe wird zum Knoten ohne Anlage oder Gebiet."),
    Case("K2.8", "Planstrom über einen Musterübergang statt über eine Relation",
         replace("ex:F_Plan_GC_Rail", "cspo:viaLane", "ex:CT05"), True, ("LaneShape", "FlowShape"),
         "Ebene übersprungen: Wertebereich cspo:Lane gegen cspo:StageTransition. SHACL: Der Übergang "
         "wird zur Relation ohne Knoten und Verkehrsträger."),
    Case("K2.9", "Musterübergang als standortintern markiert, das Netz hat dafür eine Relation",
         add("ex:CT11 cspo:requiresExternalTransport false ."), False, ("LaneShape",),
         "SPARQL-Bedingung an shp:LaneShape (L_Roastery_DC realisiert CT11)."),
    Case("K2.10", "Ist-Strom der Schiene aggregiert den Straßennachlauf",
         add("ex:F_Actual_GC_Rail_2026_09 cspo:summarizes ex:Leg2 ."), False, ("ActualFlowShape",),
         "Aggregierte Aktivität befährt eine andere Relation als der Strom."),

    # --- K3 Verkehrsträgerkonflikte: Abschnitt, Relation, Transportmittel und Muster nennen
    #     verschiedene Verkehrsträger.
    Case("K3.1", "Schienenabschnitt als Straßenabschnitt erfasst",
         replace("ex:Leg3", "cspo:hasTransportMode", "cspo:Road"), False, ("TransportLegShape",),
         "Zug und Relation verkehren auf der Schiene. OWL: ein Wert, also nichts Widersprüchliches."),
    Case("K3.2", "Seeabschnitt mit einem Lkw als Transportmittel",
         replace("ex:Leg1", "cspo:usesTransportMeans", "ex:Truck01"), False, ("TransportLegShape",),
         "shp:TransportLegShape: Transportmittel verkehrt nicht auf dem Verkehrsträger des Abschnitts."),
    Case("K3.3", "Relation mit unzulässigem Verkehrsträger, auf dem ein Straßenabschnitt fährt",
         replace("ex:L_CTH_Bonded", "cspo:hasTransportMode", "cspo:Rail"), False,
         ("LaneShape", "TransportLegShape"),
         "CT03 erlaubt nur Straße; Leg2 fährt auf der Straße."),
    Case("K3.4", "Abschnitt mit zwei Verkehrsträgern",
         add("ex:Leg1 cspo:hasTransportMode cspo:Road ."), True, ("TransportLegShape",),
         "cspo:hasTransportMode ist funktional, Seeverkehr und Straße sind verschieden (AllDifferent). "
         "SHACL: sh:maxCount 1."),
    Case("K3.5", "Seeschiff in den Stammdaten auf der Straße",
         replace("ex:VesselPacific", "cspo:operatesInMode", "cspo:Road"), False, ("TransportLegShape",),
         "Beide Seeabschnitte des Schiffs werden gemeldet."),
    Case("K3.6", "Relation mit einem Verkehrsträger, den der Übergang nicht erlaubt (ohne Abschnitt)",
         replace("ex:LB_CTA_Koeln", "cspo:hasTransportMode", "cspo:InlandWaterway"), False, ("LaneShape",),
         "BT03 erlaubt Straße und Schiene; kein Abschnitt befährt die Relation."),
    Case("K3.7", "Straßenfahrzeug ohne Verkehrsträgerangabe auf dem Schienenabschnitt",
         "DELETE { ex:Leg3 cspo:usesTransportMeans ex:Train01 } "
         "INSERT { ex:Leg3 cspo:usesTransportMeans ex:Truck09 . ex:Truck09 a cspo:RoadVehicle } WHERE { }",
         False, (),
         "Nicht erkannt: Die Shape vergleicht nur mit cspo:operatesInMode; die Klasse "
         "cspo:RoadVehicle legt keinen Verkehrsträger fest. Vorschlag: eine Shape, die auch die Klasse "
         "des Transportmittels auswertet; ein hasValue-Axiom an cspo:RoadVehicle allein hilft SHACL "
         "nicht (keine OWL-Schlüsse)."),

    # --- K4 Kontinuitätsbrüche: aufeinanderfolgende Abschnitte, Umschläge, Relationen und
    #     Ereignisdatensätze treffen sich nicht am selben Ort.
    Case("K4.1", "Nachlauf beginnt an einem anderen Terminal als dem des Umschlags",
         replace("ex:Leg2", "cspo:departsFrom", "ex:CTA"), False,
         ("TransshipmentShape", "TransportLegShape"), "Umschlag TS1 an CTHamburg, Leg2 ab CTA."),
    Case("K4.2", "Umschlag zwischen Haupt- und Nachlauf fehlt",
         "DELETE WHERE { ex:TS1 ?p ?o } ; DELETE WHERE { ?s ?p ex:TS1 } ; "
         "INSERT DATA { ex:Leg1 cspo:nextStep ex:Leg2 }", False, ("TransportChainShape",),
         "shp:TransportChainShape: Leg2 folgt auf Leg1 ohne Umschlag in der Kette."),
    Case("K4.3", "Seeabschnitt endet an CTA, der Umschlag ist an CTB",
         replace("ex:LegB88_1", "cspo:arrivesAt", "ex:CTA"), False,
         ("TransshipmentShape", "TransportLegShape"),
         "Umgeleitetes Schiff, Umschlag nicht nachgeführt."),
    Case("K4.4", "Transportkette endet woanders als ihr letzter Abschnitt",
         replace("ex:TC1", "cspo:arrivesAt", "ex:RoasteryDuisburg"), False, (),
         "Nicht erkannt: Keine Shape vergleicht Abgangs- und Bestimmungsort einer Kette mit ihrem "
         "ersten und letzten Abschnitt. Vorschlag: SPARQL-Bedingung an shp:TransportChainShape."),
    Case("K4.5", "Schienenabschnitt beginnt am Terminal statt am Zolllager",
         replace("ex:Leg3", "cspo:departsFrom", "ex:CTHamburg"), False, ("TransportLegShape",),
         "Erkannt nur über die Relation (Quellknoten repräsentiert das Zolllager). Ohne cspo:executesLane "
         "fiele der Bruch nicht auf: Abfolge über Kettengrenzen (TC1 → Stripping → … → TC2) prüft keine "
         "Shape."),
    Case("K4.6", "Umschlag der Bananen an einem anderen Terminal als Ende und Beginn der Abschnitte",
         replace("ex:TSB1", "cspo:occursAtFacility", "ex:CTA"), False, ("TransshipmentShape",),
         "Abschnitte ohne Relation: Erkannt nur über den Umschlag."),
    Case("K4.7", "Ereignisdatensatz der Ankunft an einem anderen Terminal",
         replace("ex:EvtLeg1Arriving", "cspo:readPoint", "ex:CTA"), False, ("EventRecordShape",),
         "Erfassungsort passt nicht zum Bestimmungsort des dokumentierten Abschnitts."),
    Case("K4.8", "Abfahrtsdatensatz des Nachlaufs an CTA, der Abschnitt beginnt an CTB",
         replace("ex:EvtB88Departing", "cspo:readPoint", "ex:CTA"), False, ("EventRecordShape",),
         "Erfassungsort passt nicht zum Abgangsort des dokumentierten Abschnitts."),

    # --- K5 Zeitinversionen
    Case("K5.1", "Abschnitt endet vor seinem Beginn",
         "DELETE { ex:Leg1 cspo:startTime ?s ; cspo:endTime ?e } "
         "INSERT { ex:Leg1 cspo:startTime ?e ; cspo:endTime ?s } "
         "WHERE { ex:Leg1 cspo:startTime ?s ; cspo:endTime ?e }", False, ("ActivityTimeShape",),
         "sh:lessThan. OWL kennt keine Ordnung zwischen Datenwerten zweier Properties."),
    Case("K5.2", "Röstung beginnt, bevor der Rohkaffee angekommen ist",
         replace("ex:Roast1", "cspo:startTime", '"2026-09-12T06:00:00+02:00"^^xsd:dateTime'), False, (),
         "Nicht erkannt: Keine Shape prüft die Zeiten entlang cspo:nextStep (Leg3 endet 12.09. 16:00). "
         "Vorschlag: SPARQL-Bedingung „Nachfolger beginnt nicht vor dem Ende des Vorgängers“."),
    Case("K5.3", "Ankunftsdatensatz vor dem Abfahrtsdatensatz desselben Abschnitts",
         replace("ex:EvtLeg1Arriving", "cspo:eventTime", '"2026-08-03T09:00:00-03:00"^^xsd:dateTime'),
         False, (),
         "Nicht erkannt: Ereigniszeiten werden weder untereinander noch mit Beginn und Ende des "
         "Abschnitts verglichen. Für I7 (Frühindikation) ist das relevant."),
    Case("K5.4", "Planstrom gilt bis vor seinem Beginn",
         replace("ex:F_Plan_GC_Rail", "cspo:validUntil", '"2026-01-01T00:00:00Z"^^xsd:dateTime'), False,
         ("FlowShape",), "sh:lessThan an cspo:validFrom."),
    Case("K5.5", "Störereignis endet vor seinem Beginn",
         replace("ex:StrikeCTB", "cspo:eventEnd", '"2026-09-16T06:00:00+02:00"^^xsd:dateTime'), False,
         ("DisruptiveEventShape",), "sh:lessThan an cspo:eventStart."),
    Case("K5.6", "Wirkungsangabe gilt bis vor ihrem Beginn",
         replace("ex:ImpactStrikeCTB", "cspo:validUntil", '"2026-09-16T06:00:00+02:00"^^xsd:dateTime'),
         False, ("DisruptionImpactShape",), "sh:lessThan an cspo:validFrom."),
    Case("K5.7", "Netz gilt bis vor seinem Beginn",
         add('ex:NetworkCoffeeNRW cspo:validUntil "2025-07-01T00:00:00Z"^^xsd:dateTime .'), False, (),
         "Nicht erkannt: Für Netze (cspo:SupplyNetwork) gibt es keine Shape, also auch kein sh:lessThan "
         "für den Gültigkeitszeitraum. Vorschlag: Shape für Netze oder allgemein für cspo:validFrom."),

    # --- K6 Falsche Multi- oder Intermodalität
    Case("K6.1", "Kette mit einem Schienenabschnitt als multimodal typisiert",
         add("ex:TC2 a cspo:MultimodalTransportChain ."), False, ("MultimodalChainShape",),
         "Ein Verkehrsträger. OWL: Multimodalität ist nicht als Klassenaxiom ausdrückbar "
         "(Anmerkung an der Klasse)."),
    Case("K6.2", "Vorlauf mit einem Straßenabschnitt als intermodal typisiert",
         add("ex:TC0 a cspo:IntermodalTransportChain ."), False,
         ("MultimodalChainShape", "IntermodalChainShape"),
         "Ein Verkehrsträger, kein Ladungsträger."),
    Case("K6.3", "Intermodale Kette: Nachlauf in einer Wechselbrücke statt im Container",
         replace("ex:Leg2", "cspo:usesLoadCarrier", "ex:SwapBody01"), False, ("IntermodalChainShape",),
         "Die Ware wechselt die Ladeeinheit; kein Ladungsträger in allen Abschnitten."),
    Case("K6.4", "Intermodale Kette: Nachlauf ohne Ladungsträger",
         drop("ex:LegB2", "cspo:usesLoadCarrier"), False, ("IntermodalChainShape",),
         "Wie K6.3; der Reefer fehlt im Nachlauf."),
    Case("K6.5", "Seeabschnitt als intermodale Transportkette typisiert",
         add("ex:Leg1 a cspo:IntermodalTransportChain ."), True, ("TransportChainShape",),
         "cspo:TransportChain und cspo:TransportLeg sind disjunkt. SHACL: Die „Kette“ hat keinen "
         "Abschnitt."),

    # --- K7 Transformation ohne Identitätswechsel
    Case("K7.1", "Röstung gibt die Rohkaffeecharge wieder aus",
         replace("ex:Roast1", "cspo:hasMaterialOutput", "ex:LotGC4711"), False, ("TransformationShape",),
         "sh:disjoint Input/Output. OWL: Kein Axiom verbietet, dass ein Gut Input und Output desselben "
         "Prozesses ist."),
    Case("K7.2", "Sortierung und Verpackung geben die Eingangscharge aus",
         replace("ex:SortPack1", "cspo:hasMaterialOutput", "ex:LotBan77"), False, ("TransformationShape",),
         "Wie K7.1, Banane."),
    Case("K7.3", "Verpackung gibt neben der neuen Charge auch die Eingangscharge aus",
         add("ex:Pack1 cspo:hasMaterialOutput ex:LotRC0815 ."), False, ("TransformationShape",),
         "Wie K7.1, teilweise."),
    Case("K7.4", "Neue Charge per owl:sameAs mit der Eingangscharge gleichgesetzt",
         add("ex:LotRCPack owl:sameAs ex:LotRC0815 ."), True, (),
         "OWL erkennt es über die Mengen: cspo:hasQuantity, cspo:hasUnit und cspo:numericValue sind "
         "funktional, Stück und Tonne verschieden. SHACL wertet owl:sameAs nicht aus (keine "
         "OWL-Inferenz)."),
    Case("K7.5", "Röstung ohne neue Charge",
         drop("ex:Roast1", "cspo:hasMaterialOutput"), False, ("TransformationShape",),
         "sh:minCount 1. OWL: offene Welt (∃hasMaterialOutput ist erfüllbar)."),

    # --- K8 Konditionierung mit neuer Charge
    Case("K8.1", "Reifung erzeugt eine neue Charge",
         add("ex:Ripen1 cspo:hasMaterialOutput ex:LotBan77R . " + NEW_LOT), False, ("ConditioningShape",),
         "sh:maxCount 0. OWL: Keine Einschränkung des Outputs von Konditionierungen."),
    Case("K8.2", "Reifung gibt die spätere sortierte Charge aus",
         add("ex:Ripen1 cspo:hasMaterialOutput ex:LotBan77A ."), False, ("ConditioningShape",),
         "Wie K8.1, mit vorhandener Charge."),
    Case("K8.3", "Reifung wie eine Transformation modelliert (Input/Output statt cspo:affects)",
         "DELETE DATA { ex:Ripen1 cspo:affects ex:LotBan77 } ; "
         "INSERT DATA { ex:Ripen1 cspo:hasMaterialInput ex:LotBan77 ; cspo:hasMaterialOutput ex:LotBan77R . "
         + NEW_LOT + " }", False, ("ConditioningShape",), "sh:minCount für cspo:affects, sh:maxCount 0."),
    Case("K8.4", "Reifung zusätzlich als Verarbeitung typisiert",
         add("ex:Ripen1 a cspo:ProcessingActivity ."), True, ("TransformationShape",),
         "Transformation und Konditionierung sind disjunkt. SHACL: Der Verarbeitung fehlen Input und "
         "Output."),
    Case("K8.5", "Reifungsklasse der Domänenerweiterung unter Verarbeitung eingeordnet",
         add("ex:Ripening rdfs:subClassOf cspo:ProcessingActivity ."), True, ("TransformationShape",),
         "ex:Ripening wird unerfüllbar; mit ex:Ripen1 ist die Ontologie inkonsistent. SHACL wie K8.4."),

    # --- K9 Inkonsistente Störungsangaben
    Case("K9.1", "Restkapazität in Tonnen, Nennkapazität des Knotens in TEU",
         set_quantity("ex:ImpactStrikeCTB", "cspo:remainingCapacity", "cspo:hasUnit", "cspo:Tonne"), False,
         ("CapacityReductionShape",), "SPARQL-Bedingung Einheit/Periode."),
    Case("K9.2", "Restkapazität je Tag, Nennkapazität der Relation je Monat",
         set_quantity("ex:ImpactClosureRail", "cspo:remainingCapacity", "cspo:perPeriod", "cspo:Day"), False,
         ("CapacityReductionShape",), "SPARQL-Bedingung Einheit/Periode."),
    Case("K9.3", "Restkapazität über der Nennkapazität",
         set_quantity("ex:ImpactStrikeCTB", "cspo:remainingCapacity", "cspo:numericValue", "9000.0"), False,
         ("CapacityReductionShape",), "SPARQL-Bedingung; CTB hat 8000 TEU je Tag."),
    Case("K9.4", "Ausfall mit Restkapazität größer null",
         set_quantity("ex:ImpactClosureRail", "cspo:remainingCapacity", "cspo:numericValue", "500.0"), False,
         ("OutageShape",), "sh:maxInclusive 0 am Pfad (remainingCapacity numericValue)."),
    Case("K9.5", "Wirkung beginnt vor dem Störereignis",
         replace("ex:ImpactClosureRail", "cspo:validFrom", '"2026-09-11T00:00:00+02:00"^^xsd:dateTime'),
         False, ("DisruptionImpactShape",), "SPARQL-Bedingung an shp:DisruptionImpactShape."),
    Case("K9.6", "Negative Restkapazität",
         set_quantity("ex:ImpactStrikeCTB", "cspo:remainingCapacity", "cspo:numericValue",
                      '"-400.0"^^xsd:decimal'), False,
         ("CapacityReductionShape",), "sh:minInclusive 0."),
    Case("K9.7", "Wirkung auf die Anlage statt auf den Knoten",
         replace("ex:ImpactStrikeCTB", "cspo:impactOn", "ex:CTB"), True, ("DisruptionImpactShape",),
         "Wertebereich Knoten ⊔ Relation (Informationsentitäten) gegen Anlage (materiell). SHACL: sh:or "
         "der Klassen (die RDFS-Inferenz wertet die Vereinigung nicht aus)."),
    Case("K9.8", "Eine Wirkungsangabe für zwei Störereignisse",
         add("ex:ImpactStrikeCTB cspo:impactOf ex:ClosureRailHHRuhr ."), True, ("DisruptionImpactShape",),
         "cspo:impactOf ist funktional: Beide Ereignisse wären dasselbe, haben aber verschiedene "
         "Beginne (cspo:eventStart funktional). SHACL: sh:maxCount 1."),
    Case("K9.9", "Kritikalitätseinstufung eines Umschlagknotens statt einer Senke",
         replace("ex:RatingRetailNRW", "cspo:ratesEntity", "ex:N_CTH"), False, (),
         "Nur Warnung, mit Absicht: shp:CriticalityRatingSinkShape hat sh:severity sh:Warning. Bis 24.11.2026 "
         "stand der Schweregrad an der SPARQL-Bedingung, die SHACL nicht so liest; der Fall zählte als Verstoß."),

    # --- K10 Fehlende Pflichtangaben. OWL erkennt unter der Annahme der offenen Welt keine fehlenden
    #     Angaben (∃-Restriktionen sind erfüllbar); das ist die Aufgabe von SHACL.
    Case("K10.1", "Relation ohne Verkehrsträger", drop("ex:L_Santos_CTH", "cspo:hasTransportMode"), False,
         ("LaneShape",), "sh:minCount 1."),
    Case("K10.2", "Planstrom ohne Bezugsperiode der Rate",
         "DELETE { ?q cspo:perPeriod ?p } WHERE { ex:F_Plan_GC_Rail cspo:flowRate ?q . ?q cspo:perPeriod ?p }",
         False, ("FlowShape",), "sh:minCount am Pfad (flowRate perPeriod)."),
    Case("K10.3", "Menge einer Charge ohne Einheit",
         "DELETE { ?q cspo:hasUnit ?u } WHERE { ex:LotGC4711 cspo:hasQuantity ?q . ?q cspo:hasUnit ?u }",
         False, ("QuantityValueShape",), "sh:minCount 1."),
    Case("K10.4", "Abschnitt ohne Abgangsort", drop("ex:Leg4", "cspo:departsFrom"), False,
         ("TransportLegShape",), "sh:minCount 1."),
    Case("K10.5", "Ereignisdatensatz ohne Ereigniszeit", drop("ex:EvtLeg1Departing", "cspo:eventTime"),
         False, ("EventRecordShape",), "sh:minCount 1."),
    Case("K10.6", "Charge ohne Ware", drop("ex:LotBan88", "cspo:ofCommodity"), False, ("LotShape",),
         "sh:minCount 1."),
    Case("K10.7", "Knoten ohne Anlage und ohne Gebiet", drop("ex:N_DC", "cspo:representsFacility"), False,
         ("NodeShape",), "sh:xone."),
    Case("K10.8", "Ausführung ohne verfolgte Charge", drop("ex:Exec_Ban88", "cspo:tracesGoods"), False,
         ("ExecutionShape",), "sh:minCount 1."),
    Case("K10.9", "Wirkungsangabe ohne Störereignis", drop("ex:ImpactClosureRail", "cspo:impactOf"), False,
         ("DisruptionImpactShape",), "sh:minCount 1 (dazu eine Warnung am Ereignis ohne Wirkung)."),
    Case("K10.10", "Kritikalitätseinstufung ohne Stufe", drop("ex:RatingRetailNRW", "cspo:hasCriticalityLevel"),
         False, ("CriticalityRatingShape",), "sh:minCount 1."),
    Case("K10.11", "Umschlag ohne Anlage", drop("ex:TSB1", "cspo:occursAtFacility"), False,
         ("TransshipmentShape",), "sh:minCount 1."),
    Case("K10.12", "Bedarfsstrom ohne Status", drop("ex:F_Demand_RC", "cspo:hasFlowStatus"), False,
         ("FlowShape",), "sh:minCount 1."),
    Case("K10.13", "Stufe ohne Tätigkeitstyp", drop("ex:CS_Packaging", "cspo:stageActivityType"), False,
         ("StageShape",), "sh:minCount 1."),
    Case("K10.14", "Ereignisdatensatz ohne dokumentierte Aktivität",
         drop("ex:EvtLeg1Arriving", "cspo:recordsEndOf"), False, ("EventRecordShape",),
         "SPARQL-Bedingung: keine dokumentierte Aktivität und nicht als offen gekennzeichnet (cspo:leftUnattached)."),
    Case("K10.15", "Störereignis ohne Beginn", drop("ex:StrikeCTB", "cspo:eventStart"), False, (),
         "Nicht erkannt, weil kein Pflichtwert: shp:DisruptiveEventShape verlangt cspo:eventStart nicht "
         "(nur höchstens einen). Ohne Beginn prüft auch „Wirkung vor dem Ereignis“ nichts, und die "
         "Exposition (R2) braucht Zeiten. Vorschlag: sh:minCount 1, mindestens als Warnung."),
]


# ---------------------------------------------------------------------------------------------
# Graphen

def load(*paths):
    g = Graph()
    for p in paths:
        g.parse(ROOT / p if not Path(p).is_absolute() else p)
    return g


def case_graph(base, update):
    """Kopie von base, mit update geändert (None: unverändert)."""
    g = Graph()
    g += base
    if update:
        g.update(PREFIXES + update)
    return g


def owl_ntriples(g):
    """Der Graph ohne Ontologiekopf und owl:imports als N-Triples (für die OWL API)."""
    h = Graph()
    h += g
    for s in list(h.subjects(RDF.type, OWL.Ontology)):
        h.remove((s, None, None))
    h.remove((None, OWL.imports, None))
    return h.serialize(format="nt", encoding="utf-8").decode("utf-8")


# ---------------------------------------------------------------------------------------------
# SHACL (in eigenen Prozessen, je Prozess TBox, Shapes und Beispiele einmal geladen)

Result = namedtuple("Result", "severity focus shape component value message")
_W = {}


def _init(tbox_path):
    _W["tbox"] = load(tbox_path)
    _W["shapes"] = load(*SHAPES)
    _W["align"] = load("csp-o-align.ttl")
    _W["bases"] = {}


def describe(t, g, nsm, depth=0):
    """Kurzname eines Terms; ein leerer Knoten über die Kante, die auf ihn zeigt (in jedem Prozess
    gleich, anders als die ID)."""
    if isinstance(t, BNode):
        for s, p in g.subject_predicates(t):
            if depth < 3:
                return f"{describe(s, g, nsm, depth + 1)}/{p.n3(nsm)}"
        return "[]"
    return t.n3(nsm) if t is not None else ""


def path_name(p, shapes, nsm):
    if isinstance(p, URIRef):
        return p.n3(nsm)
    if (p, RDF.first, None) in shapes:
        return "(" + " ".join(path_name(x, shapes, nsm) for x in Collection(shapes, p)) + ")"
    if shapes.value(p, SH.inversePath) is not None:
        return "^" + path_name(shapes.value(p, SH.inversePath), shapes, nsm)
    if shapes.value(p, SH.alternativePath) is not None:
        return "|".join(path_name(x, shapes, nsm) for x in Collection(shapes, shapes.value(p, SH.alternativePath)))
    return "[]"


def shacl_run(files, update, modus="rdfs"):
    """Meldungen der Shapes am Graphen files + update.
    modus "rdfs": wie tools/check_shapes.py (klassifizierte TBox als ont_graph, RDFS-Inferenz, Align-Modul
    im Datengraphen). modus "obertypen": wie E4 auf großen Graphen (tools/measure_scaling.py): die
    Oberklassen der Typen aus der klassifizierten TBox materialisiert, keine Inferenz."""
    if files not in _W["bases"]:
        _W["bases"][files] = load(*files)
    g = case_graph(_W["bases"][files], update)
    shapes, tbox = _W["shapes"], _W["tbox"]
    if modus == "rdfs":
        data = Graph()
        data += g
        data += _W["align"]
        ont = Graph()
        ont += tbox
        ont += g
        _, report, _ = validate(data, shacl_graph=shapes, ont_graph=ont, inference="rdfs", advanced=True,
                                allow_warnings=True)
    else:
        sys.path.insert(0, str(ROOT / "tools"))
        from check_data import with_supertypes
        hierarchy = Graph()
        hierarchy += tbox
        for tr in g.triples((None, RDFS.subClassOf, None)):
            hierarchy.add(tr)
        _, report, _ = validate(with_supertypes(g, hierarchy), shacl_graph=shapes, ont_graph=tbox,
                                inference="none", advanced=True, allow_warnings=True)
    nsm = shapes.namespace_manager
    for prefix, ns in g.namespaces():
        nsm.bind(prefix, ns, override=False)
    owner = {ps: ns for ns, ps in shapes.subject_objects(SH.property)}
    out = set()
    for r in report.subjects(RDF.type, SH.ValidationResult):
        src = report.value(r, SH.sourceShape)
        if src in owner:
            shape = f"{owner[src].n3(nsm)} {path_name(shapes.value(src, SH.path), shapes, nsm)}"
        else:
            shape = describe(src, shapes, nsm)
        out.add(Result(str(report.value(r, SH.resultSeverity)).split("#")[-1],
                       describe(report.value(r, SH.focusNode), g, nsm), shape,
                       str(report.value(r, SH.sourceConstraintComponent)).split("#")[-1],
                       describe(report.value(r, SH.value), g, nsm),
                       str(report.value(r, SH.resultMessage) or "")))
    # einfache Tupel: Klassen aus dem Hauptmodul kommen nicht sicher durch pickle
    return {tuple(r) for r in out}


def unmutable(shapes):
    """Die Bedingungen der Shapes von Kern und Resilienz, die tests/test_shape_mutations.py --kern nicht
    mutieren kann (SPARQL, sh:xone, sh:or, zusammengesetzter Pfad), je mit einer Prüfung, ob eine Meldung
    von ihr kommt."""
    nsm = shapes.namespace_manager
    own = {ns for f in CSPO_SHAPES for ns in load(f).subjects(RDF.type, SH.NodeShape)}
    items = []
    for ns in sorted(own):
        name = ns.n3(nsm)
        for sp in shapes.objects(ns, SH.sparql):
            text = str(shapes.value(sp, SH.message))
            rx = re.compile(re.sub(r"\\\{\\\?\w+\\\}", ".*", re.escape(text)), re.S)
            items.append((f"{name} SPARQL „{text}“",
                          lambda r, name=name, rx=rx: r.shape == name and r.component == "SPARQLConstraintComponent"
                          and rx.fullmatch(r.message) is not None))
        if shapes.value(ns, SH.xone) is not None:
            items.append((f"{name} sh:xone",
                          lambda r, name=name: r.shape == name and r.component == "XoneConstraintComponent"))
        for ps in shapes.objects(ns, SH.property):
            path = shapes.value(ps, SH.path)
            label = f"{name} {path_name(path, shapes, nsm)}"
            kinds = ["or"] if shapes.value(ps, SH["or"]) is not None else []
            if isinstance(path, BNode):
                kinds += [k for k in ("minCount", "maxCount", "minInclusive", "maxInclusive", "minExclusive",
                                      "maxExclusive", "datatype", "class", "in", "lessThan")
                          if shapes.value(ps, SH[k]) is not None]
            for k in kinds:
                comp = k[0].upper() + k[1:] + "ConstraintComponent"
                items.append((f"{label} sh:{k}",
                              lambda r, label=label, comp=comp: r.shape == label and r.component == comp))
    return items


# ---------------------------------------------------------------------------------------------
# OWL (HermiT über tools/Consistency.java)

def hermit(java, robot_jar, path):
    """True: konsistent, False: inkonsistent; sonst RuntimeError."""
    p = subprocess.run([java, "-Xmx3g", "-cp", robot_jar, "tools/Consistency.java", str(ROOT), str(path)],
                       cwd=ROOT, capture_output=True, text=True, timeout=1200)
    for line in p.stdout.splitlines():
        if line.startswith("consistent="):
            return line.split()[0] == "consistent=true"
    raise RuntimeError(f"HermiT ohne Ergebnis für {path}:\n{p.stdout[-2000:]}\n{p.stderr[-2000:]}")


# ---------------------------------------------------------------------------------------------

def short_shape(shape):
    return shape.split(" ")[0].replace("shp:", "")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("tbox", nargs="?", default=str(ROOT / "build/csp-o-all-tbox-inferred.owl"))
    ap.add_argument("--java", default="java")
    ap.add_argument("--robot-jar", default=str(ROOT / "robot.jar"))
    ap.add_argument("--jobs", type=int, default=max(1, min(8, (os.cpu_count() or 4) - 2)))
    ap.add_argument("--java-jobs", type=int, default=2)
    ap.add_argument("--arbeitsordner")
    ap.add_argument("-v", action="store_true")
    ap.add_argument("--markdown", action="store_true")
    ap.add_argument("--inferenzvergleich", action="store_true",
                    help="SHACL zusätzlich wie in E4 (Oberklassen materialisiert, keine Inferenz) und vergleichen")
    a = ap.parse_args()
    if not Path(a.tbox).exists():
        sys.exit(f"{a.tbox} fehlt; erst die TBox klassifizieren (make reason).")
    if not Path(a.robot_jar).exists():
        sys.exit(f"{a.robot_jar} fehlt (--robot-jar).")
    t0 = time.time()
    tmp = None if a.arbeitsordner else tempfile.TemporaryDirectory(prefix="fehlerklassen-")
    work = Path(a.arbeitsordner or tmp.name)
    work.mkdir(parents=True, exist_ok=True)
    failures = []

    # Die Fälle bauen; jeder muss den Graphen ändern
    base = load(*BASE)
    graphs, diffs = {}, {}
    for c in CASES:
        g = case_graph(base, c.update)
        removed, added = len(base - g), len(g - base)
        if not removed and not added:
            failures.append(f"{c.id}: Das Update ändert den Graphen nicht")
        graphs[c.id], diffs[c.id] = g, (removed, added)
    assert len({c.id for c in CASES}) == len(CASES)

    # OWL: TBox aller Module (robot merge) + Fall in einer Datei
    tbox_ttl = work / "tbox-alle.ttl"
    subprocess.run([a.java, "-Xmx4g", "-jar", a.robot_jar, "merge", "--catalog", "catalog-v001.xml",
                    "--input", "csp-o-assessment.ttl", "--output", str(tbox_ttl)], cwd=ROOT, check=True,
                   capture_output=True)
    tbox_text = tbox_ttl.read_text(encoding="utf-8")
    owl_files = {}
    for key, g in [("Kern", load(*CORE)), ("Kern+Resilienz", base)] + list(graphs.items()):
        f = work / f"owl-{key.replace('+', '-')}.ttl"
        f.write_text(tbox_text + "\n" + owl_ntriples(g), encoding="utf-8")
        owl_files[key] = f

    with ProcessPoolExecutor(a.jobs, initializer=_init, initargs=(a.tbox,)) as procs, \
            ThreadPoolExecutor(a.java_jobs) as threads:
        owl_jobs = {k: threads.submit(hermit, a.java, a.robot_jar, f) for k, f in owl_files.items()}
        shacl_jobs = {"Kern": procs.submit(shacl_run, CORE, None),
                      "Kern+Resilienz": procs.submit(shacl_run, BASE, None)}
        shacl_jobs.update({c.id: procs.submit(shacl_run, BASE, c.update) for c in CASES})
        if a.inferenzvergleich:
            e4_jobs = {"Kern": procs.submit(shacl_run, CORE, None, "obertypen"),
                       "Kern+Resilienz": procs.submit(shacl_run, BASE, None, "obertypen")}
            e4_jobs.update({c.id: procs.submit(shacl_run, BASE, c.update, "obertypen") for c in CASES})
        consistent = {k: j.result() for k, j in owl_jobs.items()}
        shacl = {k: {Result(*t) for t in j.result()} for k, j in shacl_jobs.items()}
        shacl_e4 = {k: {Result(*t) for t in j.result()} for k, j in e4_jobs.items()} if a.inferenzvergleich else {}

    # Falsch-Positive an den unveränderten Graphen
    fp_lines = []
    for key in ("Kern", "Kern+Resilienz"):
        viol = [r for r in shacl[key] if r.severity == "Violation"]
        warn = [r for r in shacl[key] if r.severity != "Violation"]
        fp_lines.append(f"  {key:<15} OWL {'konsistent' if consistent[key] else 'INKONSISTENT'}; "
                        f"SHACL {len(viol)} Verstöße, {len(warn)} Warnungen")
        if not consistent[key]:
            failures.append(f"unveränderte Beispiele ({key}) sind inkonsistent")
        failures += [f"unveränderte Beispiele ({key}): {r.focus} verletzt {r.shape} ({r.message})" for r in viol]
        fp_lines += [f"    Warnung: {r.focus} {r.shape}: {r.message}" for r in warn]

    # Fälle auswerten
    # Vergleich ohne Meldungstext, außer bei SPARQL-Bedingungen (dort unterscheidet er die Bedingungen
    # einer Shape); die Standardtexte von pySHACL können leere Knoten ausschreiben
    key = lambda r: r if r.component == "SPARQLConstraintComponent" else r._replace(message="")
    baseline = {key(r) for r in shacl["Kern+Resilienz"]}
    rows, per_class, others = [], {k: Counter() for k in CLASSES}, []
    for c in CASES:
        new = {r for r in shacl[c.id] if key(r) not in baseline}
        viol = sorted(r for r in new if r.severity == "Violation")
        warn = sorted(r for r in new if r.severity != "Violation")
        owl_hit, shacl_hit = not consistent[c.id], bool(viol)
        fired = sorted({short_shape(r.shape) for r in viol})
        kind = {(True, True): "beide", (True, False): "OWL", (False, True): "SHACL",
                (False, False): "keine"}[(owl_hit, shacl_hit)]
        soll = SOLL.get(c.id, "Verstoß")
        if soll == "Verstoß":
            per_class[c.id.split(".")[0]][kind] += 1
        else:
            got = "Warnung" if warn and not viol and not owl_hit else \
                "zulässig" if not new and not owl_hit else kind
            others.append((c, soll, got))
            if got != soll:
                failures.append(f"{c.id}: Sollklasse {soll}, gemeldet {got}")
        if c.owl and not owl_hit:
            failures.append(f"{c.id}: OWL erkennt den Fall nicht mehr")
        if c.shacl and not shacl_hit:
            failures.append(f"{c.id}: SHACL erkennt den Fall nicht mehr")
        if c.shacl and shacl_hit and not set(c.shacl) & set(fired):
            failures.append(f"{c.id}: SHACL erkennt den Fall, aber nicht über {', '.join(c.shacl)} "
                            f"(sondern {', '.join(fired)})")
        better = [n for n, exp, got in (("OWL", c.owl, owl_hit), ("SHACL", bool(c.shacl), shacl_hit))
                  if got and not exp]
        rows.append((c, kind, fired, viol, warn, better))

    # Ausgabe
    print(f"Fehlerklassen E2 (Kern und Resilienz): {len(CASES)} Fälle aus {' + '.join(BASE)}\n")
    head = f"{'Klasse':<46} {'Fälle':>5} {'nur OWL':>8} {'nur SHACL':>10} {'beide':>6} {'keine':>6}" \
           f" {'OWL':>6} {'SHACL':>6}"
    print(head)
    print("-" * len(head))
    total = Counter()
    for k, name in CLASSES.items():
        n = sum(per_class[k].values())
        total.update(per_class[k])
        o, s, b, x = (per_class[k][t] for t in ("OWL", "SHACL", "beide", "keine"))
        print(f"{k + ' ' + name:<46} {n:>5} {o:>8} {s:>10} {b:>6} {x:>6} {o + b:>6} {s + b:>6}")
    n = sum(total.values())
    o, s, b, x = (total[t] for t in ("OWL", "SHACL", "beide", "keine"))
    print("-" * len(head))
    print(f"{'Summe':<46} {n:>5} {o:>8} {s:>10} {b:>6} {x:>6} {o + b:>6} {s + b:>6}")
    print(f"Sollklassen: {n} Pflichtverstöße (Tabelle), "
          f"{sum(1 for _, s_, _ in others if s_ == 'Warnung')} erwartete Warnungen, "
          f"{sum(1 for _, s_, _ in others if s_ == 'zulässig')} zulässige Zustände")
    for c, soll, got in others:
        print(f"  {c.id:<6} {soll:<9} gemeldet: {got:<9} {c.title}")
    print(f"Erkennungsrate der Pflichtverstöße: OWL {(o + b) / n:.0%}, SHACL {(s + b) / n:.0%}, "
          f"zusammen {(n - x) / n:.0%}\n")
    print("Falsch-Positive an den unveränderten Graphen (2 Kontrollgraphen):")
    print("\n".join(fp_lines))
    # Was der Mutationstest nicht prüfen kann: Welche dieser Bedingungen löst das Korpus aus?
    items = unmutable(load(*SHAPES))
    found = [r for *_, viol, warn, _ in rows for r in viol + warn]
    as_viol = [label for label, hits in items if any(hits(r) for r in found if r.severity == "Violation")]
    as_warn = [label for label, hits in items if label not in as_viol and any(hits(r) for r in found)]
    print(f"\nNicht mutierbare Bedingungen von Kern und Resilienz (SPARQL, sh:xone, sh:or, zusammengesetzter "
          f"Pfad): {len(items)}; das Korpus löst {len(as_viol) + len(as_warn)} aus ({len(as_warn)} nur als "
          f"Warnung)")
    for label, _ in items:
        if label not in as_viol:
            print(f"  {'nur Warnung' if label in as_warn else 'nicht ausgelöst'}: {label}")
    print("\nNicht erkannte Pflichtverstöße:")
    for c, kind, *_ in rows:
        if kind == "keine" and SOLL.get(c.id, "Verstoß") == "Verstoß":
            print(f"  {c.id:<6} {c.title}")
    if a.inferenzvergleich:
        # Gleiche Meldungen heißt: gleiche Fokus-Knoten, Bedingungen (Shape, Komponente, Wert) und
        # Schweregrade; die Meldungstexte zählen wie oben nur bei SPARQL-Bedingungen
        def norm(rs):
            return {key(r) for r in rs}
        same = [k for k in shacl if norm(shacl[k]) == norm(shacl_e4[k])]
        print(f"\nInferenzvergleich SHACL (RDFS-Inferenz wie E2 gegen Oberklassen wie E4): "
              f"{len(same)} von {len(shacl)} Graphen gleich ({len(CASES)} Fälle, 2 Kontrollgraphen)")
        for k in shacl:
            if k in same:
                continue
            only_rdfs, only_e4 = norm(shacl[k]) - norm(shacl_e4[k]), norm(shacl_e4[k]) - norm(shacl[k])
            print(f"  {k}: nur mit RDFS-Inferenz {len(only_rdfs)}, nur mit Oberklassen {len(only_e4)}")
            for r in sorted(only_rdfs)[:6]:
                print(f"    nur RDFS   {r.severity} {r.focus} {r.shape} {r.component} {r.value}")
            for r in sorted(only_e4)[:6]:
                print(f"    nur E4     {r.severity} {r.focus} {r.shape} {r.component} {r.value}")
    for c, kind, fired, viol, warn, better in rows:
        if better:
            print(f"Hinweis: {c.id} erkennt mehr als dokumentiert ({', '.join(better)}); Fall und Doku nachführen")
    if a.v:
        print("\nJe Fall (entfernt/hinzugefügt: Tripel):")
        for c, kind, fired, viol, warn, better in rows:
            r, ad = diffs[c.id]
            print(f"{c.id} {c.title} [−{r}/+{ad}] → {kind}")
            for v in viol:
                print(f"    Verstoß {v.focus} {v.shape} {v.component}: {v.message}")
            for v in warn:
                print(f"    Warnung {v.focus} {v.shape}: {v.message}")
    if a.markdown:
        print("\n| Fall | Fehler | Soll | erkannt | SHACL-Meldung von | Begründung |\n|---|---|---|---|---|---|")
        for c, kind, fired, viol, warn, better in rows:
            why = c.why.replace("|", "\\|")
            print(f"| {c.id} | {c.title} | {SOLL.get(c.id, 'Verstoß')} | {kind} | {', '.join(fired) or '–'} | {why} |")
    print(f"\nLaufzeit {time.time() - t0:.0f} s")
    if failures:
        print("\nFEHLER:\n" + "\n".join(failures))
    else:
        print("ok: alle dokumentierten Erkennungen erreicht, keine Meldung an den unveränderten Graphen")
    if tmp:
        tmp.cleanup()
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
