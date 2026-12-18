# Die 20 Competency Questions (CQ1–CQ20)

Stand 23.11.2026.

Je CQ: Frage und Use Case (U1–U4 wie im Paper), die nötigen Fakten, die zugelassenen Ableitungen,
die Abfrage, die Sollantwort auf den Beispielen und ein Negativfall, also ein ähnlicher Fall in den
Daten, den die Abfrage nicht melden darf. Das alles prüft
[`../../tests/test_cq_kern.py`](../../tests/test_cq_kern.py) in Oxigraph und rdflib (`make cqkern`).
Für CQs, die auf den Beispielen leer bleiben oder deren Gegenprobe zählt, nennt der Test
Abwandlungen der Daten.

**Daten:** `csp-o-examples.ttl` und `csp-o-resilience-examples.ttl`, dazu Kern, Ausrichtung und
Resilienzmodul (für die Pfade über `rdfs:subClassOf` und für `cspo:correspondingBizStep`).

**Zugelassene Ableitungen:** keine OWL-Ableitung auf den Daten. Erlaubt sind die Regeln R1, R2 und
R5 aus [`../../indicators/`](../../indicators/), soweit unten genannt, Pfade über `rdfs:subClassOf`
gegen das geladene TBox und ein Schritt `cspo:includesLot` von der Sendung zur Charge.

**Grenze:** Die Sollantworten sind von Hand aus den Beispielen hergeleitet, nicht
unabhängig von den Abfragen.

## U1 – Exposition nach einer Störung

**CQ1** Welche Knoten und Relationen betrifft ein Ereignis, in welchem Intervall und mit welcher
Restkapazität? · `CQ01.rq`
- Fakten: Wirkung (Unterklasse von `cspo:DisruptionImpact`) mit `impactOf`, `impactOn`,
  `validFrom`, optional `validUntil` und `remainingCapacity` (Wert, Einheit, Periode).
- Ableitungen: `rdfs:subClassOf*` für die Art der Wirkung; gemeldet wird die speziellste.
- Soll: Bahnsperrung auf `L_Bonded_Roastery`, Ausfall 12.–15.09., Restkapazität 0 t/Monat; Streik
  am Knoten `NB_CTB`, Kapazitätsminderung 17.–19.09., 2 400 TEU/Tag.
- Negativfall: `L_Bonded_Roastery_Road` verbindet dieselben Knoten wie die gesperrte Bahnrelation,
  hat aber keine Wirkung.

**CQ2** Welche Abschnitte und stationären Aktivitäten realisierten ein betroffenes Element während
des Wirkungsintervalls? · `CQ02.rq`
- Fakten: Wirkungen wie CQ1; Aktivitäten mit `executesLane` oder `executesNode`, `startTime`,
  optional `endTime`.
- Ableitungen: keine; die Überlappung (halboffen, fehlende Grenze offen) rechnet die Abfrage wie R2.
- Soll: `Leg3` (Bahn, 11.09. 20 Uhr bis 12.09. 16 Uhr) auf der gesperrten Relation; `TSB88`
  (Umschlag am bestreikten Terminal).
- Negativfall: `Leg3b` fuhr auf derselben Relation, endete aber am 11.09. um 16 Uhr, vor der Sperrung.

**CQ3** Welche Chargen und Sendungen waren an diesen Aktivitäten beteiligt? · `CQ03.rq`
- Fakten: wie CQ2; Beteiligung über `transportsGoods`, `handles`, `stores`, `hasMaterialInput`,
  `involvesGoods` oder `affects`; Sendung mit `includesLot`.
- Ableitungen: R2 (`cspo:exposedTo` an Aktivitäten).
- Soll: Charge 4711 auf `Leg3`; Bananencharge 88 bei `TSB88`.
- Negativfall: Charge 4710 auf `Leg3b`, vor der Sperrung.

**CQ4** Welche Chargen sind aus einer exponierten Charge potenziell abgeleitet und damit potenziell
exponiert (Genealogie vorwärts)? · `CQ04.rq`
- Fakten: wie CQ3; Transformationen mit `hasMaterialInput`, `hasMaterialOutput` und Zeiten.
- Ableitungen: R2. Wie R2 prüft die Abfrage je Paar aus Ausgangs- und abgeleiteter Charge, dass der
  erste Ableitungsschritt aus der Ausgangscharge nicht vor Beginn der Exposition endete.
- Soll: aus 4711 die Röstcharge 0815 und die Packcharge 0815-P.
- Negativfälle: das Röstmuster aus 4711 vom 08.09., entstanden vor der Exposition; die Röstcharge
  0814 aus 4710, deren Bahnfahrt vor der Sperrung endete.
- Abwandlungen: Mischung zweier Betriebe mit einer belegten Zuordnung; beide Ausgaben und ihre
  Packungen sind potenziell exponiert. Fährt das Röstmuster am 13.09. selbst auf der gesperrten
  Bahnrelation, ist es exponiert, erscheint aber nicht als aus 4711 abgeleitet (Negativfall).

**CQ5** Welche Empfänger erhalten exponierte Chargen? · `CQ05.rq`
- Fakten: wie CQ4; Transportketten mit `consignee`, `transportsGoods`, `hasLeg`, Abschnittsende.
- Ableitungen: R2.
- Soll: `RoasterRheinRuhr` (Kette TC2, Charge 4711), `RetailerWest` (TC3, Packcharge 0815-P),
  `FruitImportRhein` (TCB88, Bananencharge 88).
- Negativfälle: `ImporterHanse`, Empfänger der Kette TC1 mit 4711, deren Abschnitte im August
  endeten; `ExportadoraSantos` (Vorlauf im Juli).

**CQ6** Welche hoch kritisch eingestuften Senken sind, von den Ursprüngen des Netzes aus, zum
Zeitpunkt t nur über betroffene Elemente erreichbar? · `CQ06.rq` (eine Stufe tief, wie I6);
vollständig Indikator I8 (`I8-helper-graph.rq`, `I8-critical-sinks-without-unaffected-path.rq`,
getestet in `tests/test_indicators.py`)
- Fakten: Kritikalitätsbewertung (`ratesEntity`, `hasCriticalityLevel`); Netz (`hasLane`,
  `fromNode`, `toNode`); Wirkungen mit Gültigkeit; Zeitpunkt t = 13.09., 12 Uhr.
- Ableitungen: keine; I8 baut einen Hilfsgraphen der zum Zeitpunkt unbetroffenen Relationen.
- Soll: keine Senke. Abwandlung: eine zweite Sperrung auf der einzigen Relation in die Senke NRW
  meldet sie (`CQ06.rq`); I8 meldet sie, sobald die Straßenrelation fehlt.
- Negativfall: Die Senke NRW ist hoch kritisch und die Bahnrelation weiter oben gesperrt, aber die
  Straßenrelation umgeht die Sperrung.

## U2 – Strukturelle Verwundbarkeit

**CQ7** Welche Stufenübergänge des Musters realisiert genau eine Relation des Netzwerks? ·
`CQ07.rq` (= I1)
- Fakten: Muster (`conformsToPattern`, `hasTransition`, Stufen mit Label,
  `requiresExternalTransport`); Relationen mit `conformsToTransition`.
- Ableitungen: keine.
- Soll: im Kaffeenetz CT01, CT02, CT03, CT11, CT16; im Bananennetz BT04, BT05.
- Negativfall: CT05 (Zolllager → Rösterei) mit zwei Relationen, Bahn und Straße.

**CQ8** Welche Senken haben nur eine zulaufende Relation? · `CQ08.rq` (= I2)
- Fakten: Netz (`hasNode`, `hasLane`, `toNode`); Senke als `cspo:SinkNode` oder über eine Stufe vom
  Typ `cspo:SinkStage`.
- Ableitungen: keine.
- Soll: die Senke NRW im Kaffeenetz.
- Negativfall: das Zentrallager `N_DC` hat auch nur einen Zulauf, ist aber keine Senke.

**CQ9** Welche Netzwerke und damit Waren hängen an einem einzigen Ursprung? · `CQ09.rq` (= I3)
- Fakten: Netz mit `ofCommodity`, Knoten und Relationen; Ursprung über eine Quellstufe, als
  `cspo:SourceNode` oder ohne Zulauf im Netz.
- Ableitungen: keine.
- Soll: beide Netze (Kaffee, Bananen) mit je einem Ursprung.
- Negativfall (Abwandlung): Mit einem zweiten Erzeuger ohne Zulauf fällt das Kaffeenetz heraus.

**CQ10** Welche Ausweichrelationen gibt es für eine betroffene Relation, und sind sie im selben
Intervall selbst betroffen? · `CQ10.rq`
- Fakten: Wirkungen mit Gültigkeit; Relationen mit `conformsToTransition` und `hasTransportMode`.
- Ableitungen: R1 (`cspo:alternativeLaneTo`).
- Soll: für die gesperrte Bahnrelation die Straßenrelation, selbst nicht betroffen.
- Negativfall (Abwandlung): Eine Baustelle auf der Straßenrelation, die genau mit dem Ende der
  Sperrung beginnt, zählt nicht als Überschneidung (halboffene Intervalle). Eine, die am 14.09.
  beginnt, zählt.

**CQ11** Welche für einen Übergang zulässigen Verkehrsträger bietet keine Relation des Netzwerks
an? · `CQ11.rq`
- Fakten: Übergänge mit `allowedTransportMode`; Relationen mit `conformsToTransition` und
  `hasTransportMode`.
- Ableitungen: keine.
- Soll: CT05, Binnenschiff.
- Negativfall: CT04 (Hafenterminal → Zwischenlager, Straße zulässig) hat keine Relation, ist im Netz
  also nicht realisiert und gehört nicht hierher.

**CQ12** Welche Übergänge bedienen nur Relationen eines einzigen Anbieters? · `CQ12.rq`
- Fakten: Relationen mit `conformsToTransition` und `providedBy`; fehlt der Anbieter an einer
  Relation, ist der Übergang nicht beantwortbar.
- Ableitungen: keine.
- Soll: CT02, nur `ShippingLineAtlantic`.
- Negativfall: CT05 mit zwei Anbietern (`RailOperatorWest`, `HaulierNord`).

## U3 – Frühindikation

**CQ13** Welche Abschnitte sind zum Auswertungszeitpunkt t gegenüber der Regellaufzeit ihrer
Relation überfällig? · `CQ13.rq` (= I7)
- Fakten: Ereignisdatensätze mit `recordsStartOf` bzw. `recordsEndOf`, `eventTime`, optional
  `recordTime`; Relation mit `transitTimeHours`; Parameter t = 19.09., 18 Uhr, Toleranz 25 %.
- Ableitungen: keine (Rechnung mit dateTime und dayTimeDuration).
- Soll: `LegB88_2`, abgefahren am 19.09. um 5:10 Uhr, fällig um 15:10 Uhr, bis t keine
  Ankunftsmeldung: überfällig. Abwandlung (seit 24.11.): Er kommt um 16:10 Uhr an, gemeldet um 16:15 Uhr; dann ist er
  „verspätet angekommen“ mit Ankunft 16:10 Uhr und nicht mehr überfällig.
- Negativfall: `Leg1` (Seelauf), Ankunft vor der Fälligkeit gemeldet; in der Abwandlung `LegB88_2` als
  überfällig.

**CQ14** Auf welchen Relationen häufen sich verspätete Ankünfte in einem Zeitraum? · `CQ14.rq`
- Fakten: wie CQ13 ohne `recordTime`; Zeitraum September 2026, Toleranz 25 %, mindestens zwei.
- Ableitungen: keine.
- Soll: keine. Abwandlung: zwei verspätete Seeläufe Santos–Hamburg im September; die Relation wird
  mit zwei Ankünften gemeldet, beide verspätet.
- Negativfall: Die pünktliche Ankunft von `Leg1` im August liegt außerhalb des Zeitraums und zählt
  auch in der Abwandlung nicht mit.

**CQ15** Welche Ereignisdatensätze melden einen Geschäftsschritt, der nicht zur Art der
dokumentierten Aktivität passt? · `CQ15.rq`
- Fakten: Ereignisdatensätze mit `hasBizStep` und Bezug auf eine Aktivität; `correspondingBizStep`
  an den Aktivitätsklassen (`csp-o-align.ttl`).
- Ableitungen: `rdfs:subClassOf*` (die Entsprechung wird vererbt).
- Soll: keine. Abwandlung: eine Ankunftsmeldung mit dem Geschäftsschritt „storing“ wird gemeldet.
- Negativfall: die Abfahrtsmeldung von `Leg1` mit „departing“, passend zum Abschnitt.

**CQ16** Welche Chargen sind gerade auf einer betroffenen Relation unterwegs? · `CQ16.rq`
- Fakten: Wirkungen mit Gültigkeit; Abschnitte mit `executesLane`, Zeiten und `transportsGoods`;
  Zeitpunkt 12.09., 8 Uhr.
- Ableitungen: keine.
- Soll: Charge 4711 auf `Leg3`.
- Negativfall: Charge 4710 auf derselben Relation; ihr Abschnitt endete am 11.09.

## U4 – Herkunft und Verfahren

**CQ17** Aus welchen Erzeugungsstandorten kann eine verpackte Charge stammen (mögliche Herkunft über
die Genealogie rückwärts)? · `CQ17.rq`
- Fakten: Verpackung (Unterklasse von `cspo:PackagingActivity`) mit Ausgabe; Transformationen mit Ein-
  und Ausgaben; Erzeugung (`cspo:PrimaryProduction`) mit `occursAtFacility`; für belegte Herkunft
  Zuordnungen oder vollständige Eingänge.
- Ableitungen: `rdfs:subClassOf*`; R5 (`cspo:confirmedDerivedFrom`).
- Soll: Packcharge 0815-P aus `FarmBV` über 4711, belegt.
- Abwandlung: Mischung zweier Betriebe, belegt nur `LotX ← LotA`; beide Betriebe sind mögliche
  Herkunft jeder Packung, belegt nur die eine.
- Negativfall (Abwandlung): `PackLotY` aus Betrieb A ist möglich, darf aber nicht als belegt
  gemeldet werden.

**CQ18** Welche Chargen haben ein Zolllager durchlaufen, und unter welchem Verfahren? · `CQ18.rq`
- Fakten: Aktivitäten mit `occursAtFacility` und Beteiligung; Anlage vom Typ
  `cspo:CustomsWarehouse`; `underProcedure`.
- Ableitungen: `rdfs:subClassOf*`.
- Soll: Charge 4711 im Zolllager Hamburg: Entladen (`Stripping`), Zolllagerung (`BondedStorage1`,
  Verfahren Zolllager), Überführung in den freien Verkehr (`Clearance1`), Musterröstung
  (`SampleRoast4711`, ohne Verfahren).
- Negativfall: Bananencharge 77, entladen im Reifezentrum Köln, keinem Zolllager.

**CQ19** Welche Chargen wurden konditioniert (Identität bleibt) und welche transformiert? ·
`CQ19.rq`
- Fakten: Konditionierung mit `affects`; Transformation mit `hasMaterialInput` und
  `hasMaterialOutput`.
- Ableitungen: `rdfs:subClassOf*`.
- Soll: Bananencharge 77 gereift (konditioniert) und sortiert/verpackt (transformiert zu 77A);
  4710 → 0814, 4711 → 0815, 4711 → Röstmuster, 0815 → 0815-P (transformiert).
- Negativfall: Die Reifung darf nicht als Transformation erscheinen.

**CQ20** Welche Ereignisdatensätze dokumentieren die Abschnitte einer gegebenen Charge? ·
`CQ20.rq`
- Fakten: Abschnitte mit `transportsGoods` (auch Sendung mit `includesLot`); Ereignisdatensätze mit
  Bezug auf den Abschnitt, Geschäftsschritt und Ereigniszeit; Parameter Charge 4711.
- Ableitungen: keine.
- Soll: Abfahrt und Ankunft von `Leg1` (Charge 4711 in der Sendung).
- Negativfall: die Abfahrtsmeldung von `LegB88_2`, einem Abschnitt mit einer anderen Charge.
