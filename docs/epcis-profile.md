# EPCIS-Anwendungsprofil für die Ausführungsebene

Stand 18.11.2026.

**Zweck:** Das Profil legt fest, welche EPCIS-2.0-Dokumente CSP-O aufnimmt und wie sie auf die
Ausführungsebene abgebildet werden. Es ist eine Spezifikation, keine ausgelieferte Pipeline
(Paper, Abschnitt „Mappings and EPCIS Application Profile“). Grundlage sind EPCIS 2.0.1 und
CBV 2.0 (<https://ref.gs1.org/standards/epcis/2.0.1/>).

## Unterstützte Ereignisse

| EPCIS | Bedingung | Ergebnis in CSP-O |
|---|---|---|
| `ObjectEvent`, `bizStep` = `departing` | `action` = `OBSERVE` | `cspo:EventRecord` mit `cspo:recordsStartOf` eines Abschnitts (`cspo:TransportLeg`) |
| `ObjectEvent`, `bizStep` = `arriving` | `action` = `OBSERVE` | `cspo:EventRecord` mit `cspo:recordsEndOf` eines Abschnitts |
| `AggregationEvent` | `action` = `ADD` oder `DELETE`, `parentID` ist eine SSCC | Zuordnung von Chargen zu einer Ladeeinheit; bestimmt, welche Charge eine spätere Meldung zur SSCC betrifft |
| `TransformationEvent` | Ein- und Ausgaben als LGTIN | `cspo:TransformationActivity` mit `cspo:hasMaterialInput` und `cspo:hasMaterialOutput` |

Andere Ereignistypen (`AssociationEvent`, `TransactionEvent`) und andere Geschäftsschritte nimmt das
Profil nicht auf; sie bleiben im Quelldokument.

## Identifikatoren

| EPCIS-Feld | Schema | CSP-O |
|---|---|---|
| `readPoint`, `bizLocation` | SGLN | `iof:Facility` über eine Zuordnungstabelle SGLN → Anlage; `cspo:readPoint` |
| Objekte in `quantityList`, `inputQuantityList`, `outputQuantityList` | LGTIN (GTIN + Charge) | `cspo:MaterialLot` mit `cspo:lotNumber` (Charge) und `cspo:gtin` (GTIN) |
| SSCC im `epcList` eines `ObjectEvent`; `parentID` eines `AggregationEvent` | SSCC | `cspo:Consignment` mit `cspo:sscc` und `cspo:includesLot`; ein Aggregationsereignis (`ADD`, `parentID` = SSCC, `childQuantityList` = LGTIN) verbindet Ladeeinheit und Chargen |
| `eventID` | URI | `cspo:epcisEventID` |
| `eventTime` | dateTime mit Zeitzone | `cspo:eventTime` |
| `recordTime` | dateTime mit Zeitzone | `cspo:recordTime` |
| `transformationID` | URI | gemeinsamer Schlüssel der Transformationsaktivität |

## Zuordnung zu Abschnitten

1. Aus einem `departing`- oder `arriving`-Ereignis wird bestimmt, was es meldet, und zwar in dieser
   Reihenfolge: Nennt es eine SSCC, zuerst die Sendung mit dieser SSCC aus den Stammdaten
   (`cspo:sscc`); nur wenn die SSCC dort fehlt, über die Aggregationsereignisse bis zur `eventTime`
   die Chargen der Ladeeinheit. Nennt es eine LGTIN, die Charge. Die Reihenfolge ist wichtig: Löste
   man eine SSCC immer zu ihren Chargen auf, kämen bei einer auf zwei Sendungen verteilten Charge
   wieder beide Abschnitte infrage, obwohl die SSCC genau diese Mehrdeutigkeit auflöst (Befund aus E3).
2. Infrage kommen die Abschnitte, die diese Sendung bzw. diese Charge (direkt oder über ihre
   Sendung) befördern und deren Abfahrts- bzw. Ankunftsanlage (`cspo:departsFrom`, `cspo:arrivesAt`)
   die Anlage des Lesepunkts ist oder sie enthält. Die Shapes prüfen die Lage etwas weiter: Sie
   lassen auch zu, dass die Anlage des Lesepunkts die des Abschnitts enthält.
3. Bleibt genau ein Abschnitt, bekommt der Datensatz `cspo:recordsStartOf` bzw. `cspo:recordsEndOf`.
4. Bleiben mehrere, z. B. wenn eine Charge, die nur mit ihrer LGTIN gemeldet ist, auf zwei
   gleichzeitige Abfahrten verteilt wurde, verlangt das Profil eine Sendung (SSCC) oder ein Ziel
   (`destinationList`). Fehlt beides, bleibt der Datensatz **ohne Zuordnung**: Er wird mit seiner
   Ereigniszeit gespeichert, dokumentiert aber keinen Abschnitt, und bekommt
   `cspo:leftUnattached true`. Erwartete Ausgabe für diesen Fall ist ein nicht zugeordneter
   Datensatz, kein geratener Abschnitt. Die Shapes verlangen von jedem Ereignisdatensatz eine
   dokumentierte Aktivität, außer er ist so gekennzeichnet.
5. Bleibt keiner, bleibt der Datensatz ebenfalls ohne Zuordnung und wird ebenso gekennzeichnet.

## Transformationen

Ereignisse mit derselben `transformationID` bilden **eine** Transformationsaktivität; ihre Ein- und
Ausgaben werden vereinigt. Ohne `transformationID` ist jedes Ereignis eine eigene Aktivität. Wie in
EPCIS kann jede Eingabe zu jeder Ausgabe beigetragen haben: Die Abbildung erzeugt nur potenzielle
Herkunft (`cspo:directlyDerivedFrom` über die Eigenschaftskette). Belegte Herkunft
(`cspo:confirmedDerivedFrom`, Regel R5) entsteht erst aus einer dokumentierten Zuordnung von Ein- zu
Ausgaben oder einer dokumentierten vollständigen Mischung (`cspo:InputOutputAssignment`) oder aus
genau einer Eingabe, wenn die Eingänge als vollständig erklärt sind (`cspo:inputsComplete true`).
Das Profil setzt diese Angabe nicht selbst: Solange unter einer `transformationID` weitere
Ereignisse eintreffen können, ist die Transformation offen. Erst eine Quelle außerhalb von EPCIS,
etwa ein Chargenprotokoll, oder ein ausdrücklicher Abschluss der Erfassung erklärt sie für
vollständig. Trifft danach doch ein weiterer Eingang ein, entfällt die Bestätigung beim nächsten
Lauf von R5 (`tests/test_genealogy.py`).

## Zeit

`eventTime` ist der behauptete Zeitpunkt des Ereignisses, `recordTime` der Zeitpunkt, zu dem der
Datensatz im Repository erfasst wurde. Indikator I7 wertet zu einem Zeitpunkt *t* nur Datensätze aus,
deren `recordTime` (ersatzweise `eventTime`) nicht nach *t* liegt. Eine spät erfasste Ankunftsmeldung
kann daher eine Warnung „überfällig“ (unbestätigt) auslösen, obwohl die Ankunft rechtzeitig war; das
ist gewollt, die Warnung betrifft die fehlende Bestätigung.

## Prüfung

Die Shapes des Kerns prüfen die abgebildeten Datensätze (Typ, Ereigniszeit, Geschäftsschritt,
dokumentierte Aktivität oder Kennzeichnung als offen). `tools/epcis_profile.py` setzt die
Zuordnungsregeln 1–5 als Referenzimplementierung um; `tools/generate_epcis_e3.py` erzeugt dazu
Ereignisströme, `tools/evaluate_e3.py` wertet sie aus (E3 im Paper, [fruehindikation-e3.md](fruehindikation-e3.md)),
und `tests/test_e3.py` prüft die Regeln an einem kleinen Strom.
