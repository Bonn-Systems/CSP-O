# Fehlerklassen für E2 (Kern und Resilienz)

Stand 24.11.2026.

**Frage:** Welche Fehler der zehn Fehlerklassen aus dem Paper (E2) erkennt CSP-O mit OWL-Reasoning,
welche mit SHACL? Und meldet einer der beiden etwas an korrekten Daten?

**Vorgehen:** [`tests/test_fehlerklassen.py`](../tests/test_fehlerklassen.py), etwa 7 min (Aufruf
siehe unten).
- **Korpus:** 84 Fälle. Jeder Fall besteht aus den unveränderten Beispielen
  [`csp-o-examples.ttl`](../csp-o-examples.ttl) und
  [`csp-o-resilience-examples.ttl`](../csp-o-resilience-examples.ttl) mit genau einem eingebauten
  Fehler.
  - Der Fehler steht als SPARQL Update im Test, mit Begründung, was ihn erkennen soll oder warum
    nichts ihn erkennt.
  - Ein Fall, der den Graphen nicht ändert, lässt den Test fehlschlagen.
  - Synthetische Graphen gehören nicht zum Korpus.
- **OWL:** HermiT (`tools/Consistency.java`) prüft die Konsistenz von TBox aller Module + Fall.
  - Die TBox kommt aus `robot merge`, ohne `owl:imports`, und steht mit dem Fall in einer Datei.
  - Erkannt heißt: inkonsistent.
  - Unerfüllbare Klassen zählen nur, soweit sie ein Einzelding haben. Das trifft auf den einzigen
    Fall mit geänderter Klassenaussage zu (K8.5).
- **SHACL:** alle Shapes mit den Einstellungen von `tools/check_shapes.py`: klassifizierte TBox als
  `ont_graph`, RDFS-Inferenz.
  - Erkannt heißt: ein Verstoß (`sh:Violation`), den die unveränderten Beispiele nicht auch haben.
  - Warnungen zählen nicht.
- **Regressionstest:** Je Fall stehen im Test
  - ob HermiT ihn erkennen soll;
  - welche Shapes ihn melden sollen.

  Exit-Code 1, wenn
  - eine dokumentierte Erkennung ausbleibt;
  - eine SHACL-Erkennung von keiner der genannten Shapes kommt;
  - die unveränderten Beispiele etwas melden.

  Erkennt ein Prüfer mehr als dokumentiert, sagt der Test das, ohne fehlzuschlagen.

## Ergebnis

**Sollklassen** (seit 24.11.2026): 81 Pflichtverstöße, die ein Prüfer melden soll; 2 erwartete Warnungen
(K1.12, K9.9: SHACL meldet eine Warnung, keinen Verstoß, HermiT findet den Graphen konsistent); 1 zulässiger
Zustand (K10.15: keine Meldung). Die Tabelle zählt nur die Pflichtverstöße.

| Klasse | Pflichtverstöße | nur OWL | nur SHACL | beide | keine | OWL gesamt | SHACL gesamt |
|---|---:|---:|---:|---:|---:|---:|---:|
| K1 Kategorienfehler | 12 | 2 | 3 | 5 | 2 | 7 | 8 |
| K2 Ebenenkonflikte | 10 | 0 | 7 | 2 | 1 | 2 | 9 |
| K3 Verkehrsträgerkonflikte (Abschnitt, Relation, Transportmittel) | 7 | 0 | 5 | 1 | 1 | 1 | 6 |
| K4 Kontinuitätsbrüche in Transportketten | 8 | 0 | 7 | 0 | 1 | 0 | 7 |
| K5 Zeitinversionen | 7 | 0 | 4 | 0 | 3 | 0 | 4 |
| K6 falsche Multi- oder Intermodalität | 5 | 0 | 4 | 1 | 0 | 1 | 5 |
| K7 Transformation ohne Identitätswechsel | 5 | 1 | 4 | 0 | 0 | 1 | 4 |
| K8 Konditionierung mit neuer Charge | 5 | 0 | 3 | 2 | 0 | 2 | 5 |
| K9 inkonsistente Störungsangaben | 8 | 0 | 6 | 2 | 0 | 2 | 8 |
| K10 fehlende Pflichtangaben | 14 | 0 | 14 | 0 | 0 | 0 | 14 |
| **Summe** | **81** | **3** | **57** | **13** | **8** | **16 (20 %)** | **70 (86 %)** |

**Zusammen erkannt:** 73 von 81 Pflichtverstößen (90 %). Beide erwarteten Warnungen kommen als Warnung, der
zulässige Zustand bleibt ohne Meldung. Bis 17.11. zählte die Tabelle alle 84 Fälle (74 erkannt, 88 %);
dabei galt K9.9 als erkannt, weil die als Warnung gedachte Bedingung einen Verstoß meldete (Schweregrad an
der SPARQL-Bedingung statt an der Shape, seit 24.11. in `shp:CriticalityRatingSinkShape` behoben).

**Funktionale Properties:** OWL erkennt zwei Werte nur, wenn sie nachweislich verschieden sind. Verschiedene
IRIs allein genügen nicht (keine Annahme eindeutiger Namen). Im Korpus sind die Werte verschieden, weil die
Wertelisten paarweise verschieden erklärt sind (`owl:AllDifferent`, etwa Verkehrsträger und Einheiten) oder
weil zwei Ereignisse verschiedene Beginne an der funktionalen `cspo:eventStart` haben (K9.8). K7.4 setzt zwei
Chargen ausdrücklich per `owl:sameAs` gleich.

**Falsch-Positive: keine.** Beide unveränderten Graphen (die zwei Kontrollgraphen) sind konsistent und bekommen von SHACL weder
Verstoß noch Warnung:
- die Kernbeispiele allein;
- Kern- und Resilienzbeispiele zusammen.

**Was OWL erkennt:** Verletzte Disjunktheit oder Funktionalität.
- Kategorienfehler zwischen den BFO-Kategorien: Informationsentität, materielle Entität, Ort,
  Prozess. Beispiele: Knoten als Terminal, Ort als Anlage, EPCIS-Datensatz als Abschnitt.
- Übersprungene Ebenen über die Disjunktheit der Spezifikationsklassen: eine Aktivität realisiert
  eine Stufe statt eines Knotens (K2.7), ein Strom läuft über einen Übergang statt über eine
  Relation (K2.8).
- Zwei Werte an funktionalen Properties: zwei Verkehrsträger, zwei Störereignisse einer Wirkung,
  zwei per `owl:sameAs` gleichgesetzte Chargen.
- Die unerfüllbare Klasse in K8.5.

**Nur OWL erkennt drei Fälle:**
- K1.1, Knoten zusätzlich als Terminal: SHACL gibt nur die Warnung „Anlage ohne Ort“.
- K1.4, Ware statt Charge befördert: Für Güter gibt es keine Shape.
- K7.4, `owl:sameAs`: SHACL rechnet ohne OWL-Inferenz.

**In K4, K5 und K10 erkennt OWL nichts, mit Absicht.**
- Fehlende Angaben widersprechen unter der Annahme der offenen Welt nichts.
- OWL vergleicht keine Werte zweier Properties (Beginn vor Ende) und keine Orte entlang von Pfaden.
- Diesen Teil sieht das Paper für SHACL vor.

**In K6 erkennt OWL nur K6.5** (Kette und Abschnitt sind disjunkt). Multimodalität ist in OWL 2 DL
nicht als Klasse definierbar; so steht es an der Klasse.

**K7 und K8 könnte OWL erkennen, die Axiome fehlen aber.** Beides ist in OWL 2 DL ausdrückbar, die
Fehler sind ja ausdrücklich angegebene Werte:
- `cspo:hasMaterialInput owl:propertyDisjointWith cspo:hasMaterialOutput` (beide sind einfache
  Rollen) würde K7.1–K7.3 erkennen.
- `cspo:ConditioningActivity ⊑ hasMaterialOutput max 0` würde K8.1–K8.3 erkennen; so ist es schon
  bei `cspo:ODFlow` mit `viaLane` gelöst.
- Ob man das will oder SHACL allein lässt, ist eine Entwurfsentscheidung. Mit Axiom meldet HermiT
  den Fehler, ohne zu sagen, wo er liegt.

**SHACL erkennt die meisten Kategorienfehler mittelbar.** Die RDFS-Inferenz gibt dem falschen Ziel den
Typ aus dem Wertebereich; dann meldet die Shape dieses Typs. Beispiele:
- K1.5: Die Charge wird zur Ware ohne HS-Code.
- K2.7: Die Stufe wird zum Knoten ohne Anlage.

**Nur mittelbar erkannt, also anfällig, sind K2.4, K2.6 und K4.5.** SHACL meldet sie, weil Stufen
oder Orte nicht passen.
- K2.4, K2.6: Ob ein Übergang zum Muster des Netzes gehört oder eine Relation zum Netz der
  Ausführung, prüft keine Shape. Verbände die fremde Relation zufällig dieselben Orte, fiele der
  Fehler nicht auf.
- K4.5: Die Abfolge über Kettengrenzen (Zolllager → Schienenkette) prüft keine Shape. Erkannt wird
  der Fehler nur, weil der Abschnitt eine Relation nennt.

### Inferenzvergleich (seit 24.11.2026)

`--inferenzvergleich` prüft alle 84 Fälle und beide Kontrollgraphen zusätzlich wie E4 auf großen Graphen:
Oberklassen aus der klassifizierten TBox materialisiert, keine Inferenz, Align-Modul nicht im Datengraphen.
Verglichen werden Fokus-Knoten, Bedingung (Shape, Komponente, Wert) und Schweregrad.

- **81 von 86 Graphen gleich**, darunter beide Kontrollgraphen.
- **Fünf verschieden**, jedes Mal mit Meldungen, die nur unter RDFS-Inferenz kommen. Sie brauchen einen Typ,
  der erst aus dem Wertebereich einer Property folgt (`x p y`, `p rdfs:range C` ⇒ `y a C`); die
  Materialisierung der Oberklassen bereits typisierter Einzeldinge liefert ihn nicht.
  - K1.5: `shp:CommodityCodeShape` (die Charge wird über den Wertebereich zur Ware). Einzige SHACL-Meldung des
    Falls; OWL erkennt ihn weiter.
  - K2.7: `shp:NodeShape`, `sh:xone` (die Stufe wird zum Knoten). Einzige SHACL-Meldung; OWL erkennt ihn weiter.
  - K2.8: drei Bedingungen von `shp:LaneShape`; `shp:FlowShape` meldet den Fall in beiden Einstellungen.
  - K1.6: eine Warnung von `shp:FacilityShape`; der Verstoß von `shp:TransportLegShape` bleibt.
  - K1.12: die erwartete Warnung von `shp:EventRecordBizStepShape` fehlt ohne Inferenz.
- **Folge für E4:** In der Einstellung der großen Läufe erkennt SHACL 68 statt 70 Pflichtverstöße; zusammen
  mit OWL bleiben es 73. Eine erwartete Warnung fehlt. Das ist die Reichweite der großen SHACL-Läufe.

### Nicht erkannt: 8 Pflichtverstöße; dazu 2 Warnungen und 1 zulässiger Zustand

**Mit Absicht nur Warnung (2, Sollklasse Warnung):**
- K1.12, Geschäftsschritt passt nicht zur Aktivität. `shp:EventRecordBizStepShape` meldet mit
  `sh:Warning`.
- K9.9, Kritikalitätseinstufung eines Umschlagknotens. `shp:CriticalityRatingSinkShape` meldet mit
  `sh:Warning`.

**Lücken in den Shapes (6), mit Vorschlag:**
- K2.5, Ausführung folgt einem fremden Netz: Keine Shape prüft, ob befahrene Relationen und
  realisierte Knoten zum Netz gehören.
  - Vorschlag: SPARQL-Bedingung an `cspo:SupplyChainExecution`. Sie würde auch K2.6 unmittelbar
    erkennen.
- K3.7, Straßenfahrzeug ohne `cspo:operatesInMode` auf einem Schienenabschnitt: Die Shape vergleicht
  nur mit `operatesInMode`; die Klasse des Fahrzeugs legt keinen Verkehrsträger fest.
  - Vorschlag: Die Shape wertet auch die Klasse des Transportmittels aus (Straßenfahrzeug → Straße,
    Schienenfahrzeug → Schiene, Seeschiff → See).
  - Ein Axiom `cspo:RoadVehicle ⊑ operatesInMode value Road` allein reicht nicht: SHACL sieht keine
    OWL-Schlüsse, und kein Axiom verlangt, dass Fahrzeug und Abschnitt denselben Verkehrsträger
    haben.
- K4.4, Kette endet woanders als ihr letzter Abschnitt: Abgangs- und Bestimmungsort einer Kette
  werden nicht mit ihren Abschnitten verglichen.
- K5.2, Röstung beginnt vor Ankunft des Rohkaffees: Zeiten entlang `cspo:nextStep` prüft niemand.
  - Vorschlag: „Nachfolger beginnt nicht vor dem Ende des Vorgängers“.
- K5.3, Ankunftsdatensatz vor dem Abfahrtsdatensatz: Ereigniszeiten werden weder untereinander noch
  mit dem Abschnitt verglichen. Für die Frühindikation (I7) ist das relevant.
- K5.7, Netz gilt bis vor seinem Beginn: Für `cspo:SupplyNetwork` gibt es keine Shape.

**Lücken in den Axiomen (2):**
- K1.7, Anlage als Betreiber: `iof:Agent` ist nur materielle Entität; `iof:Facility` und
  `iof:Organization` sind beide Objektaggregate.
  - Vorschlag: `iof:Agent` und `iof:Facility` in CSP-O disjunkt erklären.
- K1.8, Zug als Ladungsträger: Transportmittel und Ladungsträger sind beide `iof:MaterialArtifact`,
  aber nicht disjunkt.
  - Vorschlag: `cspo:TransportMeans` und `cspo:LoadCarrier` disjunkt erklären. Sattelauflieger
    blieben gültig, denn `iof:Trailer` ist kein Transportmittel.

**Kein Pflichtwert (1, Sollklasse zulässig):**
- K10.15, Störereignis ohne Beginn: `shp:DisruptiveEventShape` verlangt `cspo:eventStart` nicht.
  - Ohne Beginn prüft auch „Wirkung vor dem Ereignis“ nichts.
  - Die Exposition (R2) braucht Zeiten.
  - Vorschlag: `sh:minCount 1`, mindestens als Warnung.

## Mutationstest der Shapes von Kern und Resilienz

`tests/test_shape_mutations.py --kern` macht für `csp-o-shapes.ttl` und
`csp-o-resilience-shapes.ttl`, was der Test bisher für die neuen Module macht: je Bedingung einer
Property Shape mit einfachem Pfad ein Fehlerfall. Ohne `--kern` läuft er unverändert (292 von 292).

Unterschiede bei `--kern`:
- Die gültigen Einzeldinge kommen aus den Kern- und Resilienzbeispielen und aus
  `tests/resilience-valid.ttl`; für den Kern gibt es keine `tests/*-valid.ttl`.
- Leere Knoten dürfen Vorlage sein (Mengenangaben stehen in den Beispielen als `[ ]`).
- Unterklassen kommen auch aus den Beispielen (`ex:Ripening`).

| | Bedingungen |
|---|---:|
| mit Mutation geprüft | 77 |
| davon gemeldet | 76 |
| davon überlebt | 1 |
| ohne gültiges Einzelding | 0 |
| nicht mutierbar: SPARQL-Bedingung einer Node Shape | 25 |
| nicht mutierbar: `sh:xone` einer Node Shape | 1 |
| nicht mutierbar: `sh:or` | 2 |
| nicht mutierbar: Bedingung an zusammengesetztem Pfad | 5 |

**Von den 33 nicht mutierbaren Bedingungen löst das Korpus 32 aus**, 2 davon nur als Warnung, beide
mit Absicht:
- der fehlende Bezug eines Störereignisses (`shp:DisruptiveEventShape`);
- der unpassende Geschäftsschritt (`shp:EventRecordBizStepShape`).

Nicht ausgelöst wird „Quelle und Ziel des Stroms sind derselbe Knoten“ (`shp:FlowShape`). Dieser
Fehler passt in keine der zehn Klassen. Der Test druckt diese Abdeckung bei jedem Lauf.

**Überlebt:** `shp:DisruptionImpactShape cspo:impactOf sh:class cspo:DisruptiveEvent`.
- `cspo:impactOf` hat diesen Wertebereich. Unter RDFS-Inferenz wird jedes Ziel zum Störereignis,
  die Bedingung ist also immer erfüllt.
- [`csp-o-shapes-reference.ttl`](../csp-o-shapes-reference.ttl) lässt `sh:class` deshalb an Properties
  mit Wertebereich weg.
- Ein Ziel einer disjunkten Kategorie, etwa einen Knoten, erkennt OWL.
- Vorschlag: `sh:class` streichen. Eine Werteliste wie bei der Kritikalitätsstufe passt hier nicht,
  Störereignisse sind keine feste Menge.
- Der Test führt den Überlebenden mit Grund in `KERN_KNOWN` und schlägt nur bei neuen Überlebenden
  fehl.

## Befunde an Shapes und Axiomen

Außer Nr. 1 nicht geändert; zu entscheiden.

1. **Behoben am 24.11.2026: Schweregrad der Kritikalitätswarnung.** `sh:severity sh:Warning` stand am
   `sh:sparql`-Knoten von `shp:CriticalityRatingShape`; SHACL liest den Schweregrad nur an Shapes, also
   meldete pySHACL einen Verstoß (K9.9). Die Bedingung steht jetzt in `shp:CriticalityRatingSinkShape` mit
   `sh:severity sh:Warning`; `tests/resilience-invalid.ttl` prüft sie mit `ex:warns`.
2. **`sh:class` an `cspo:impactOf`** prüft nichts (siehe Mutationstest).
3. **Lücken in den Shapes:** Netzzugehörigkeit von Ausführungen und Übergängen (K2.4–K2.6),
   Verkehrsträger aus der Fahrzeugklasse (K3.7), Endpunkte von Ketten (K4.4), Zeiten entlang der
   Schrittfolge und der Ereignisdatensätze (K5.2, K5.3), Gültigkeit von Netzen (K5.7), Beginn von
   Störereignissen (K10.15).
4. **Fehlende Disjunktheit:** Akteur/Anlage (K1.7), Transportmittel/Ladungsträger (K1.8).
5. **Möglich, aber nicht nötig:** OWL-Axiome für K7 und K8 (disjunkte Input-/Output-Properties,
   `max 0` für den Output von Konditionierungen). SHACL erkennt diese Fälle bereits.

## Aufruf und Laufzeit

```make
fehlerklassen: $(TBOX)
	$(PYTHON) -I tests/test_fehlerklassen.py $(TBOX) --java $(or $(JDK),java) --robot-jar $(ROBOT_JAR)
```

- `--java` muss ein JDK sein, denn `tools/Consistency.java` wird als Quelltext gestartet.
- Gemessen auf 10 Kernen in zwei Läufen: 7 min 3 s und 7 min 12 s. Der Rechner war mit anderen
  Läufen voll ausgelastet (Last 7 bis 36); ohne sie dürfte es schneller gehen.
- Rechenzeit insgesamt etwa 54 CPU-Minuten:
  - SHACL je Fall 25–40 s, zu 95 % RDFS-Inferenz (owlrl) über TBox und Fall;
  - HermiT je Fall etwa 4 s.
- Der Mutationstest mit `--kern` dauert etwa 30 s. Er kann als zweite Zeile unter `mutations`.

Die Ergebnisse gelten für den Arbeitsstand vom 17.11.2026, einschließlich der nicht eingecheckten
Änderung an `shp:DisruptiveEventShape`: Gefährdungslage als zweiter Bezug, nur Warnung.

## Fälle

Erzeugt mit `--markdown` (Lauf vom 24.11.2026). „Soll“: Sollklasse; „erkannt“ heißt: OWL, SHACL, beide oder keine.

| Fall | Fehler | Soll | erkannt | SHACL-Meldung von | Begründung |
|---|---|---|---|---|---|
| K1.1 | Knoten zusätzlich als Containerterminal typisiert | Verstoß | OWL | – | Knoten ⊑ Informationsentität, Anlage ⊑ materielle Entität: disjunkt (BFO). SHACL sieht als Anlage nur ein fehlendes cspo:locatedIn, und das ist eine Warnung. |
| K1.2 | Umschlag findet in einem Ort statt statt in einer Anlage | Verstoß | beide | StationaryActivityShape, TransshipmentShape | Wertebereich iof:Facility gegen cspo:Location (Ort ⊑ Site): disjunkt. SHACL: Abschnitte und Knoten passen nicht zur Anlage des Umschlags. |
| K1.3 | EPCIS-Ereignisdatensatz als Transportabschnitt typisiert | Verstoß | beide | TransportLegShape | Ereignisdatensatz ⊑ Informationsentität gegen Prozess: disjunkt (Entscheidung (d) im Kern). SHACL: dem „Abschnitt“ fehlen Abgangs-, Bestimmungsort und Verkehrsträger. |
| K1.4 | Abschnitt befördert die Ware (Warenart) statt der Charge | Verstoß | OWL | – | cspo:transportsGoods ⊑ cspo:involvesGoods mit Wertebereich cspo:Goods (materiell) gegen cspo:Commodity (Informationsentität). SHACL: Unter RDFS-Inferenz wird die Ware zum Gut; für Güter gibt es keine Shape. |
| K1.5 | Ist-Strom nennt die Charge als Ware | Verstoß | beide | CommodityCodeShape | Wertebereich cspo:Commodity (Informationsentität) gegen Charge (materiell). SHACL: Die Charge wird über den Wertebereich zur Ware und hat keinen HS-Code. |
| K1.6 | Knoten repräsentiert den Knoten eines anderen Netzes statt der Anlage | Verstoß | beide | TransportLegShape | Wertebereich iof:Facility gegen cspo:Node. SHACL: Der Bestimmungsort von Leg4 liegt nicht in der „Anlage“ des Zielknotens der Relation. |
| K1.7 | Anlage als Betreiber eines Knotens | Verstoß | keine | – | Nicht erkennbar: iof:Agent ist nur materielle Entität, iof:Facility und iof:Organization sind beide Objektaggregate; nichts macht Akteur und Anlage disjunkt. Die Anlage hat ein Label und erfüllt so shp:AgentShape. Vorschlag: Disjunktheit iof:Agent/iof:Facility in CSP-O erwägen. |
| K1.8 | Zug als Ladungsträger eines Abschnitts | Verstoß | keine | – | Nicht erkennbar: Transportmittel und Ladungsträger sind beide iof:MaterialArtifact und nicht disjunkt; der Wertebereich ist eine Vereinigung, die die RDFS-Inferenz nicht auswertet. Vorschlag: cspo:TransportMeans und cspo:LoadCarrier disjunkt (iof:Trailer ist kein Transportmittel, Sattelauflieger blieben gültig). |
| K1.9 | Stufe nennt eine Anlagenklasse als Tätigkeitstyp | Verstoß | SHACL | StageShape | SPARQL-Bedingung an shp:StageShape. OWL: Typverweise sind Annotationen (kein Punning), mit Absicht ohne logische Wirkung. |
| K1.10 | Stufe nennt eine Rollenklasse als Anlagentyp | Verstoß | SHACL | StageShape | Wie K1.9. |
| K1.11 | Stufe nennt eine Anlagenklasse als Rollentyp | Verstoß | SHACL | StageShape | Wie K1.9. |
| K1.12 | Abfahrtsdatensatz mit dem Geschäftsschritt einer Erzeugung | Warnung | keine | – | Nur Warnung, mit Absicht: shp:EventRecordBizStepShape hat sh:severity sh:Warning, weil CBV-Schritte nicht eindeutig einem Aktivitätstyp entsprechen. Zählt hier nicht als erkannt. |
| K1.13 | Kritikalitätseinstufung einer Relation | Verstoß | beide | CriticalityRatingShape | Wertebereich Ware ⊔ Knoten; Relation, Knoten und Ware sind disjunkt (AllDisjointClasses). SHACL: sh:or der Klassen. |
| K2.1 | Knoten des Kaffeenetzes entspricht einer Stufe des Bananenmusters | Verstoß | SHACL | LaneShape, NodeShape | shp:NodeShape: Stufe nicht im Muster des Netzes; dazu passen die Relationen nicht mehr zu ihren Übergängen. |
| K2.2 | Terminalknoten des Bananennetzes entspricht der Terminalstufe des Kaffeemusters | Verstoß | SHACL | LaneShape, NodeShape | Wie K2.1 (Kopierfehler zwischen zwei Netzen). |
| K2.3 | Netz entspricht dem Muster einer anderen Ware | Verstoß | SHACL | NodeShape | shp:NodeShape an jedem Knoten des Netzes: Stufen nicht im Muster. |
| K2.4 | Relation entspricht einem Übergang des fremden Musters | Verstoß | SHACL | LaneShape | Erkannt nur mittelbar: Die Knoten der Relation entsprechen nicht den Stufen von CT03. Ob der Übergang zum Muster des Netzes gehört, prüft keine Shape. |
| K2.5 | Ausführung der Bananencharge folgt dem Kaffeenetz | Verstoß | keine | – | Nicht erkannt: Keine Shape prüft, ob die befahrenen Relationen und realisierten Knoten einer Ausführung zu dem Netz gehören, dem sie folgt. Vorschlag: SPARQL-Bedingung an cspo:SupplyChainExecution (executesLane/executesNode der Schritte ∈ hasLane/hasNode des Netzes). |
| K2.6 | Abschnitt befährt eine Relation des fremden Netzes | Verstoß | SHACL | TransportLegShape | Erkannt über die Orte: CTB und Köln passen nicht zu den Knoten der Relation. Die Netzzugehörigkeit selbst prüft keine Shape (wie K2.5). |
| K2.7 | Röstung realisiert die Musterstufe statt des Netzknotens | Verstoß | beide | NodeShape | Ebene übersprungen: Wertebereich cspo:Node gegen cspo:StageSpecification (AllDisjointClasses). SHACL: Die Stufe wird zum Knoten ohne Anlage oder Gebiet. |
| K2.8 | Planstrom über einen Musterübergang statt über eine Relation | Verstoß | beide | FlowShape, LaneShape | Ebene übersprungen: Wertebereich cspo:Lane gegen cspo:StageTransition. SHACL: Der Übergang wird zur Relation ohne Knoten und Verkehrsträger. |
| K2.9 | Musterübergang als standortintern markiert, das Netz hat dafür eine Relation | Verstoß | SHACL | LaneShape | SPARQL-Bedingung an shp:LaneShape (L_Roastery_DC realisiert CT11). |
| K2.10 | Ist-Strom der Schiene aggregiert den Straßennachlauf | Verstoß | SHACL | ActualFlowShape | Aggregierte Aktivität befährt eine andere Relation als der Strom. |
| K3.1 | Schienenabschnitt als Straßenabschnitt erfasst | Verstoß | SHACL | TransportLegShape | Zug und Relation verkehren auf der Schiene. OWL: ein Wert, also nichts Widersprüchliches. |
| K3.2 | Seeabschnitt mit einem Lkw als Transportmittel | Verstoß | SHACL | TransportLegShape | shp:TransportLegShape: Transportmittel verkehrt nicht auf dem Verkehrsträger des Abschnitts. |
| K3.3 | Relation mit unzulässigem Verkehrsträger, auf dem ein Straßenabschnitt fährt | Verstoß | SHACL | LaneShape, TransportLegShape | CT03 erlaubt nur Straße; Leg2 fährt auf der Straße. |
| K3.4 | Abschnitt mit zwei Verkehrsträgern | Verstoß | beide | TransportLegShape | cspo:hasTransportMode ist funktional, Seeverkehr und Straße sind verschieden (AllDifferent). SHACL: sh:maxCount 1. |
| K3.5 | Seeschiff in den Stammdaten auf der Straße | Verstoß | SHACL | TransportLegShape | Beide Seeabschnitte des Schiffs werden gemeldet. |
| K3.6 | Relation mit einem Verkehrsträger, den der Übergang nicht erlaubt (ohne Abschnitt) | Verstoß | SHACL | LaneShape | BT03 erlaubt Straße und Schiene; kein Abschnitt befährt die Relation. |
| K3.7 | Straßenfahrzeug ohne Verkehrsträgerangabe auf dem Schienenabschnitt | Verstoß | keine | – | Nicht erkannt: Die Shape vergleicht nur mit cspo:operatesInMode; die Klasse cspo:RoadVehicle legt keinen Verkehrsträger fest. Vorschlag: eine Shape, die auch die Klasse des Transportmittels auswertet; ein hasValue-Axiom an cspo:RoadVehicle allein hilft SHACL nicht (keine OWL-Schlüsse). |
| K4.1 | Nachlauf beginnt an einem anderen Terminal als dem des Umschlags | Verstoß | SHACL | TransportLegShape, TransshipmentShape | Umschlag TS1 an CTHamburg, Leg2 ab CTA. |
| K4.2 | Umschlag zwischen Haupt- und Nachlauf fehlt | Verstoß | SHACL | TransportChainShape | shp:TransportChainShape: Leg2 folgt auf Leg1 ohne Umschlag in der Kette. |
| K4.3 | Seeabschnitt endet an CTA, der Umschlag ist an CTB | Verstoß | SHACL | TransportLegShape, TransshipmentShape | Umgeleitetes Schiff, Umschlag nicht nachgeführt. |
| K4.4 | Transportkette endet woanders als ihr letzter Abschnitt | Verstoß | keine | – | Nicht erkannt: Keine Shape vergleicht Abgangs- und Bestimmungsort einer Kette mit ihrem ersten und letzten Abschnitt. Vorschlag: SPARQL-Bedingung an shp:TransportChainShape. |
| K4.5 | Schienenabschnitt beginnt am Terminal statt am Zolllager | Verstoß | SHACL | TransportLegShape | Erkannt nur über die Relation (Quellknoten repräsentiert das Zolllager). Ohne cspo:executesLane fiele der Bruch nicht auf: Abfolge über Kettengrenzen (TC1 → Stripping → … → TC2) prüft keine Shape. |
| K4.6 | Umschlag der Bananen an einem anderen Terminal als Ende und Beginn der Abschnitte | Verstoß | SHACL | TransshipmentShape | Abschnitte ohne Relation: Erkannt nur über den Umschlag. |
| K4.7 | Ereignisdatensatz der Ankunft an einem anderen Terminal | Verstoß | SHACL | EventRecordShape | Erfassungsort passt nicht zum Bestimmungsort des dokumentierten Abschnitts. |
| K4.8 | Abfahrtsdatensatz des Nachlaufs an CTA, der Abschnitt beginnt an CTB | Verstoß | SHACL | EventRecordShape | Erfassungsort passt nicht zum Abgangsort des dokumentierten Abschnitts. |
| K5.1 | Abschnitt endet vor seinem Beginn | Verstoß | SHACL | ActivityTimeShape | sh:lessThan. OWL kennt keine Ordnung zwischen Datenwerten zweier Properties. |
| K5.2 | Röstung beginnt, bevor der Rohkaffee angekommen ist | Verstoß | keine | – | Nicht erkannt: Keine Shape prüft die Zeiten entlang cspo:nextStep (Leg3 endet 12.09. 16:00). Vorschlag: SPARQL-Bedingung „Nachfolger beginnt nicht vor dem Ende des Vorgängers“. |
| K5.3 | Ankunftsdatensatz vor dem Abfahrtsdatensatz desselben Abschnitts | Verstoß | keine | – | Nicht erkannt: Ereigniszeiten werden weder untereinander noch mit Beginn und Ende des Abschnitts verglichen. Für I7 (Frühindikation) ist das relevant. |
| K5.4 | Planstrom gilt bis vor seinem Beginn | Verstoß | SHACL | FlowShape | sh:lessThan an cspo:validFrom. |
| K5.5 | Störereignis endet vor seinem Beginn | Verstoß | SHACL | DisruptiveEventShape | sh:lessThan an cspo:eventStart. |
| K5.6 | Wirkungsangabe gilt bis vor ihrem Beginn | Verstoß | SHACL | DisruptionImpactShape | sh:lessThan an cspo:validFrom. |
| K5.7 | Netz gilt bis vor seinem Beginn | Verstoß | keine | – | Nicht erkannt: Für Netze (cspo:SupplyNetwork) gibt es keine Shape, also auch kein sh:lessThan für den Gültigkeitszeitraum. Vorschlag: Shape für Netze oder allgemein für cspo:validFrom. |
| K6.1 | Kette mit einem Schienenabschnitt als multimodal typisiert | Verstoß | SHACL | MultimodalChainShape | Ein Verkehrsträger. OWL: Multimodalität ist nicht als Klassenaxiom ausdrückbar (Anmerkung an der Klasse). |
| K6.2 | Vorlauf mit einem Straßenabschnitt als intermodal typisiert | Verstoß | SHACL | IntermodalChainShape, MultimodalChainShape | Ein Verkehrsträger, kein Ladungsträger. |
| K6.3 | Intermodale Kette: Nachlauf in einer Wechselbrücke statt im Container | Verstoß | SHACL | IntermodalChainShape | Die Ware wechselt die Ladeeinheit; kein Ladungsträger in allen Abschnitten. |
| K6.4 | Intermodale Kette: Nachlauf ohne Ladungsträger | Verstoß | SHACL | IntermodalChainShape | Wie K6.3; der Reefer fehlt im Nachlauf. |
| K6.5 | Seeabschnitt als intermodale Transportkette typisiert | Verstoß | beide | TransportChainShape | cspo:TransportChain und cspo:TransportLeg sind disjunkt. SHACL: Die „Kette“ hat keinen Abschnitt. |
| K7.1 | Röstung gibt die Rohkaffeecharge wieder aus | Verstoß | SHACL | TransformationShape | sh:disjoint Input/Output. OWL: Kein Axiom verbietet, dass ein Gut Input und Output desselben Prozesses ist. |
| K7.2 | Sortierung und Verpackung geben die Eingangscharge aus | Verstoß | SHACL | TransformationShape | Wie K7.1, Banane. |
| K7.3 | Verpackung gibt neben der neuen Charge auch die Eingangscharge aus | Verstoß | SHACL | TransformationShape | Wie K7.1, teilweise. |
| K7.4 | Neue Charge per owl:sameAs mit der Eingangscharge gleichgesetzt | Verstoß | OWL | – | OWL erkennt es über die Mengen: cspo:hasQuantity, cspo:hasUnit und cspo:numericValue sind funktional, Stück und Tonne verschieden. SHACL wertet owl:sameAs nicht aus (keine OWL-Inferenz). |
| K7.5 | Röstung ohne neue Charge | Verstoß | SHACL | TransformationShape | sh:minCount 1. OWL: offene Welt (∃hasMaterialOutput ist erfüllbar). |
| K8.1 | Reifung erzeugt eine neue Charge | Verstoß | SHACL | ConditioningShape | sh:maxCount 0. OWL: Keine Einschränkung des Outputs von Konditionierungen. |
| K8.2 | Reifung gibt die spätere sortierte Charge aus | Verstoß | SHACL | ConditioningShape | Wie K8.1, mit vorhandener Charge. |
| K8.3 | Reifung wie eine Transformation modelliert (Input/Output statt cspo:affects) | Verstoß | SHACL | ConditioningShape | sh:minCount für cspo:affects, sh:maxCount 0. |
| K8.4 | Reifung zusätzlich als Verarbeitung typisiert | Verstoß | beide | TransformationShape | Transformation und Konditionierung sind disjunkt. SHACL: Der Verarbeitung fehlen Input und Output. |
| K8.5 | Reifungsklasse der Domänenerweiterung unter Verarbeitung eingeordnet | Verstoß | beide | TransformationShape | ex:Ripening wird unerfüllbar; mit ex:Ripen1 ist die Ontologie inkonsistent. SHACL wie K8.4. |
| K9.1 | Restkapazität in Tonnen, Nennkapazität des Knotens in TEU | Verstoß | SHACL | CapacityReductionShape | SPARQL-Bedingung Einheit/Periode. |
| K9.2 | Restkapazität je Tag, Nennkapazität der Relation je Monat | Verstoß | SHACL | CapacityReductionShape | SPARQL-Bedingung Einheit/Periode. |
| K9.3 | Restkapazität über der Nennkapazität | Verstoß | SHACL | CapacityReductionShape | SPARQL-Bedingung; CTB hat 8000 TEU je Tag. |
| K9.4 | Ausfall mit Restkapazität größer null | Verstoß | SHACL | OutageShape | sh:maxInclusive 0 am Pfad (remainingCapacity numericValue). |
| K9.5 | Wirkung beginnt vor dem Störereignis | Verstoß | SHACL | DisruptionImpactShape | SPARQL-Bedingung an shp:DisruptionImpactShape. |
| K9.6 | Negative Restkapazität | Verstoß | SHACL | CapacityReductionShape | sh:minInclusive 0. |
| K9.7 | Wirkung auf die Anlage statt auf den Knoten | Verstoß | beide | DisruptionImpactShape | Wertebereich Knoten ⊔ Relation (Informationsentitäten) gegen Anlage (materiell). SHACL: sh:or der Klassen (die RDFS-Inferenz wertet die Vereinigung nicht aus). |
| K9.8 | Eine Wirkungsangabe für zwei Störereignisse | Verstoß | beide | DisruptionImpactShape | cspo:impactOf ist funktional: Beide Ereignisse wären dasselbe, haben aber verschiedene Beginne (cspo:eventStart funktional). SHACL: sh:maxCount 1. |
| K9.9 | Kritikalitätseinstufung eines Umschlagknotens statt einer Senke | Warnung | keine | – | Nur Warnung, mit Absicht: shp:CriticalityRatingSinkShape hat sh:severity sh:Warning. Bis 24.11.2026 stand der Schweregrad an der SPARQL-Bedingung, die SHACL nicht so liest; der Fall zählte als Verstoß. |
| K10.1 | Relation ohne Verkehrsträger | Verstoß | SHACL | LaneShape, TransportLegShape | sh:minCount 1. |
| K10.2 | Planstrom ohne Bezugsperiode der Rate | Verstoß | SHACL | FlowShape | sh:minCount am Pfad (flowRate perPeriod). |
| K10.3 | Menge einer Charge ohne Einheit | Verstoß | SHACL | QuantityValueShape | sh:minCount 1. |
| K10.4 | Abschnitt ohne Abgangsort | Verstoß | SHACL | TransportLegShape | sh:minCount 1. |
| K10.5 | Ereignisdatensatz ohne Ereigniszeit | Verstoß | SHACL | EventRecordShape | sh:minCount 1. |
| K10.6 | Charge ohne Ware | Verstoß | SHACL | LotShape | sh:minCount 1. |
| K10.7 | Knoten ohne Anlage und ohne Gebiet | Verstoß | SHACL | NodeShape, TransportLegShape | sh:xone. |
| K10.8 | Ausführung ohne verfolgte Charge | Verstoß | SHACL | ExecutionShape | sh:minCount 1. |
| K10.9 | Wirkungsangabe ohne Störereignis | Verstoß | SHACL | DisruptionImpactShape | sh:minCount 1 (dazu eine Warnung am Ereignis ohne Wirkung). |
| K10.10 | Kritikalitätseinstufung ohne Stufe | Verstoß | SHACL | CriticalityRatingShape | sh:minCount 1. |
| K10.11 | Umschlag ohne Anlage | Verstoß | SHACL | TransshipmentShape | sh:minCount 1. |
| K10.12 | Bedarfsstrom ohne Status | Verstoß | SHACL | FlowShape | sh:minCount 1. |
| K10.13 | Stufe ohne Tätigkeitstyp | Verstoß | SHACL | StageShape | sh:minCount 1. |
| K10.14 | Ereignisdatensatz ohne dokumentierte Aktivität | Verstoß | SHACL | EventRecordShape | SPARQL-Bedingung: keine dokumentierte Aktivität und nicht als offen gekennzeichnet (cspo:leftUnattached). |
| K10.15 | Störereignis ohne Beginn | zulässig | keine | – | Nicht erkannt, weil kein Pflichtwert: shp:DisruptiveEventShape verlangt cspo:eventStart nicht (nur höchstens einen). Ohne Beginn prüft auch „Wirkung vor dem Ereignis“ nichts, und die Exposition (R2) braucht Zeiten. Vorschlag: sh:minCount 1, mindestens als Warnung. |
