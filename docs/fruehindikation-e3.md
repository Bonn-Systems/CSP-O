# Frühindikation auf erzeugten EPCIS-Strömen (E3)

Stand 24.11.2026, mit zehn Seeds.

**Frage:** E3 im Paper (Abschnitt 5): „A generator produces event streams conforming to the EPCIS
profile for the network and varies three factors independently: physical delay of a leg, delayed
capture of its records, and permanently missing records. […] We report the share of records
attached to the correct leg, the share left unattached as ambiguous, precision and recall of late
and unconfirmed warnings against the generated truth, and the lead time of a warning over the first
confirming record.“

Dazu ein Hinweis aus dem Review: „unbestätigt“ (I7: `überfällig`) und „verspätet“ gegen verschiedene
Bezugszustände prüfen. Ein pünktlicher Abschnitt, dessen Ankunftsmeldung spät erfasst wird, ist zu
Recht `überfällig`, denn die Warnung betrifft den Informationsstand. Darum misst diese Notiz
`überfällig` zweimal:
- gegen den Informationsstand; das soll exakt stimmen;
- gegen die physische Verspätung, also wie viele Warnungen echte Verspätungen sind.

Fehlt die Bestätigung für immer, ist kein Vorlauf beobachtbar; diese Fälle werden gezählt.

**Vorgehen:**
- [`tools/generate_epcis_e3.py`](../tools/generate_epcis_e3.py) erzeugt Stammdaten, EPCIS-Dokument,
  SGLN-Tabelle und Wahrheit (Aufbau unten).
- [`tools/epcis_profile.py`](../tools/epcis_profile.py) bildet die Ereignisse nach
  [epcis-profile.md](epcis-profile.md) auf `cspo:EventRecord` ab. Das ist eine Referenzimplementierung
  der Zuordnungsregeln 1–5; ihre Lesart steht unter „Aufbau“.
- [`tools/evaluate_e3.py`](../tools/evaluate_e3.py) lädt Stammdaten und Datensätze in Oxigraph.
  Dann läuft I7 ([`indicators/I7-overdue-legs.rq`](../indicators/I7-overdue-legs.rq), unverändert bis
  auf `?now` in der `VALUES`-Zeile) stündlich, vom Beginn des Abfahrtsfensters bis zur ersten vollen
  Stunde nach der letzten Erfassung und der letzten Fälligkeit (Endzeitpunkt). Welche Datensätze zu
  einem Zeitpunkt erfasst sind, entscheidet I7 selbst über `cspo:recordTime`. Jede Stunde wird
  ausgewertet; eine Auswahl der Stunden, in die eine Erfassung oder Fälligkeit fällt, war bei 13 ms
  je Abfrage nicht nötig.
- [`tests/test_e3.py`](../tests/test_e3.py) prüft dasselbe an einem kleinen Strom (etwa 5 s).

```
python3 -I tools/evaluate_e3.py     # sieben Konfigurationen, etwa 5 min; Ergebnisse in build/e3/
python3 -I tests/test_e3.py         # Regression, etwa 5 s
```

## Ergebnis

Gemessen am 23.11.2026, Seed 1, je ein Lauf. Zwei volle Läufe gaben dieselben Zahlen. Am 24.11.2026
erneut gelaufen, mit einer zusätzlichen Kennzahl (vor der physischen Ankunft gewarnt):
alle übrigen Zahlen gleich (siehe Messung).

**In allen sieben Konfigurationen gilt:**
- Jeder zuordenbare Datensatz bekam den richtigen Abschnitt.
- Jeder mehrdeutige Datensatz blieb ohne Zuordnung; keiner bekam einen falschen Abschnitt.
- I7 wich zu keinem Zeitpunkt vom Informationsstand ab.
- Oxigraph und rdflib gaben an den geprüften Zeitpunkten dieselben Zeilen (siehe Messung).

### Hauptkonfiguration

2 000 Abschnitte; p_delay 0,10, p_capture 0,10, p_missing 0,03, p_split 0,03.

Der Generator legte an:
- 1 949 Chargen, davon 51 geteilt; bei 23 davon nennen die Datensätze nur die LGTIN.
- 181 physisch verspätete Abschnitte.
- 46 fehlende Ankunftsmeldungen.
- 3 954 Datensätze (2 000 Abfahrten, 1 954 Ankünfte); davon 423 spät erfasst und 87 mehrdeutig.

| Messgröße | Bezug | Ergebnis |
|---|---|---|
| Zuordnung | 3 867 zuordenbare Datensätze | 3 867 richtig zugeordnet: 100 % davon, 97,8 % aller Datensätze |
| | 87 mehrdeutige Datensätze | 87 ohne Zuordnung: 100 % davon, 2,2 % aller Datensätze |
| | alle 3 954 | 0 falsch zugeordnet |
| `verspätet angekommen` am Endzeitpunkt | 181 physisch verspätete Abschnitte | Precision 1,00, Recall 0,96 (TP 174, FP 0, FN 7: 4 Abfahrten mehrdeutig, 3 ohne Ankunftsmeldung); unter den 174 beobachtbaren Recall 1,00 |
| `überfällig` (A) gegen den Informationsstand | 1 652 Zeitpunkte, 01.09.2026 00:00 bis 08.11.2026 19:00 UTC | 0 Abweichungen bei 67 191 Zeilen `überfällig` und 195 701 Zeilen `verspätet angekommen`, also Precision und Recall 1 |
| `überfällig` (B) gegen die physische Verspätung | 312 Abschnitte mit mindestens einer Warnung | 154 physisch verspätet (49 %; 3 davon ohne Ankunftsmeldung), 116 pünktlich mit spät erfasster Ankunft (37 %), 42 pünktlich ohne Ankunftsmeldung (13 %), sonst 0 |
| | 181 physisch verspätete Abschnitte | 154 vor Erfassung der Ankunft gewarnt (Recall 0,85); nicht gewarnt 27, siehe unten |
| | 181 physisch verspätete Abschnitte | 147 vor der physischen Ankunft gewarnt (0,81): die 154 ohne die 7, deren erste Warnung erst bei oder nach der Ankunft kam; die 3 ohne Ankunftsmeldung waren vor ihrer Ankunft gewarnt |
| Vorlauf bis zur Erfassung der Ankunftsmeldung | 151 verspätete, gewarnte Abschnitte mit Ankunftsmeldung | Median 4,87 h, Q1 1,12 h, Q3 52,02 h |
| Vorlauf bis zur physischen Ankunft | dieselben 151 | Median 3,72 h, Q1 0,93 h, Q3 51,22 h; 7 erste Warnungen kamen erst bei oder nach der physischen Ankunft |
| Vorlauf bis zur physischen Ankunft, nur rechtzeitig gewarnte | die 144 der 151 mit Warnung vor der physischen Ankunft | Median 4,19 h; Straße 1,28 h |
| Vorlauf nicht beobachtbar | gewarnt, ohne Ankunftsmeldung | 3 physisch verspätete; insgesamt 45 gewarnte Abschnitte ohne Ankunftsmeldung |

Die 27 nicht gewarnten verspäteten Abschnitte:
- 13 haben eine Abfahrtsmeldung, die erst nach der Ankunftsmeldung erfasst wurde. Dann gibt es kein
  Warnfenster, auch nicht bei Auswertung in jeder Minute.
- 10 haben ein Warnfenster (nach D, vor Erfassung der Ankunft), in dem keine volle Stunde liegt.
  Das sind kurze Relationen.
- Bei 4 ist die Abfahrt mehrdeutig (geteilte Charge, nur LGTIN). I7 sieht diese Abschnitte nie.

Vorlauf bis zur Erfassung der Ankunftsmeldung, je Verkehrsträger:

| Verkehrsträger | n | Median | Q1 | Q3 |
|---|---:|---:|---:|---:|
| See | 43 | 157,4 h | 101,0 h | 250,44 h |
| Schiene | 22 | 6,41 h | 4,85 h | 10,94 h |
| Straße | 86 | 1,45 h | 0,6 h | 4,04 h |

Pünktliche Abschnitte mit spät erfasster Ankunft, je Verkehrsträger:

| Verkehrsträger | solche Abschnitte | davon `überfällig` gemeldet |
|---|---:|---:|
| See | 51 | 0 |
| Schiene | 27 | 22 |
| Straße | 99 | 94 |

- Eine solche Fehlwarnung dauerte im Median 21,05 h (Q1 11,69 h, Q3 32,81 h), bis die
  Ankunftsmeldung erfasst war.
- Gezählt sind pünktliche Abschnitte, deren Ankunftsmeldung spät erfasst wurde und deren beide
  Datensätze zuordenbar sind, zusammen 177. Die 423 spät erfassten Datensätze der Wahrheit schließen
  Abfahrten und verspätete Abschnitte ein.

Die geteilten Chargen in der Hauptkonfiguration:
- Bei 4 Ankünften fuhren die beiden Teile nach CTA bzw. CTB. Diese Ankünfte wurden über den
  Lesepunkt richtig zugeordnet, obwohl sie nur die LGTIN nennen.
- Ihre Abfahrten blieben ohne Zuordnung, wie Regel 4 verlangt.

### Zehn Seeds (24.11.2026)

Wie stark schwanken die kurzen Vorlaufzeiten auf der Straße zwischen
Zufallsstarts? `tools/evaluate_e3.py --seeds 1-10` rechnet die Hauptkonfiguration für die Seeds 1
bis 10 (614 s auf dem M5 Pro, neben anderer Last); Übersicht `build/e3/e3-seeds.tsv`. Seed 1 ergibt genau die
Zahlen oben.

| Kennzahl | Bezugsgruppe | Seed 1 | Median | kleinster–größter Wert |
|---|---|---:|---:|---:|
| falsch zugeordnete Datensätze | alle zuordenbaren | 0 | 0 | 0–0 |
| Abweichungen vom Informationsstand | alle Zeitpunkte | 0 | 0 | 0–0 |
| mehrdeutig, nicht zugeordnet | alle Datensätze | 2,2 % | 2,7 % | 1,8–3,5 % |
| „verspätet angekommen“: Precision | gemeldet verspätet | 1,00 | 1,00 | 1,00–1,00 |
| „verspätet angekommen“: Recall | physisch verspätet (179–210 je Seed) | 0,96 | 0,94 | 0,91–0,99 |
| verspätet unter den Warnungen „unbestätigt“ | gewarnte Abschnitte (312–380) | 49 % | 49 % | 44–53 % |
| vor Erfassung der Ankunft gewarnt | physisch verspätete | 85 % | 86 % | 83–91 % |
| vor der physischen Ankunft gewarnt | physisch verspätete | 81 % | 84 % | 81–90 % |
| Vorlauf bis zur Erfassung, Median | verspätet, gewarnt, mit Ankunftsmeldung (140–191) | 4,87 h | 5,6 h | 3,85–7,85 h |
| Vorlauf bis zur physischen Ankunft, Median | dieselben | 3,72 h | 4,1 h | 2,95–5,22 h |
| dasselbe, nur rechtzeitig gewarnte | Vorlauf > 0 (139–188) | 4,19 h | 4,3 h | 3,07–5,85 h |
| Vorlauf bis zur Erfassung, See | | 157 h | 160 h | 135–207 h |
| Vorlauf bis zur Erfassung, Schiene | | 6,41 h | 7,0 h | 6,27–8,62 h |
| Vorlauf bis zur Erfassung, Straße | Straßenabschnitte (66–90) | 1,45 h | 1,4 h | 1,19–3,08 h |
| Vorlauf bis zur physischen Ankunft, Straße, rechtzeitig | | 1,28 h | 1,2 h | 0,85–2,08 h |

- **Stabil über die Seeds:** keine Fehlzuordnung, keine Abweichung vom Informationsstand, Precision von
  „verspätet angekommen“ immer 1,00.
- **Die Straße schwankt am stärksten relativ:** Median des Vorlaufs 1,2–3,1 h; zwei Seeds liegen über 2,5 h.

**Was `recordTime` hier heißt:** Die Simulation nimmt die Sicht eines einzelnen Repositorys ein, oder einer
Auswertung, die ohne Verzögerung daran angebunden ist. `recordTime` ist dann der Zeitpunkt, zu dem die
auswertende Stelle von einem Datensatz erfährt. Bei föderiertem Import käme die Übertragungszeit hinzu.

### Variationen

Je ein Faktor verändert, alles andere wie in der Hauptkonfiguration. Die Konfigurationen teilen die
Zufallszahlen: Der Generator zieht jeden Faktor aus einer eigenen Folge, mit fester Zahl an Zügen je
Abschnitt. Geprüft an den Wahrheitsdateien:
- Wird nur p_delay verändert, ändert sich nur, welche Abschnitte verzögert sind, samt deren Ankunft.
- Bei p_capture und p_missing ändert sich ebenso nur der eigene Faktor.
- Struktur, Abfahrten und die übrigen Faktoren bleiben gleich.

Umfang:

| Konfiguration | verspätete Abschnitte | fehlende Ankunftsmeldungen | Datensätze | davon spät erfasst | davon mehrdeutig | Zeitpunkte |
|---|---:|---:|---:|---:|---:|---:|
| p_capture 0 | 181 | 46 | 3 954 | 0 | 87 | 1 652 |
| **Haupt** | 181 | 46 | 3 954 | 423 | 87 | 1 652 |
| p_capture 0,30 | 181 | 46 | 3 954 | 1 209 | 87 | 1 667 |
| p_missing 0 | 181 | 0 | 4 000 | 423 | 88 | 1 652 |
| p_missing 0,10 | 181 | 175 | 3 825 | 406 | 85 | 1 652 |
| p_delay 0,05 | 83 | 46 | 3 954 | 423 | 87 | 1 652 |
| p_delay 0,20 | 382 | 46 | 3 954 | 423 | 87 | 1 652 |

Warnungen. `überfällig` ist je Abschnitt mit mindestens einer Warnung gezählt, Recall vor Erfassung
der Ankunftsmeldung; „vor physischer Ankunft“: Anteil der verspäteten Abschnitte, deren erste Warnung
vor ihrer physischen Ankunft lag (Zeit aus der Wahrheit, auch ohne Ankunftsmeldung). `verspätet angekommen` ist am Endzeitpunkt gemessen:

| Konfiguration | gewarnt | physisch verspätet | pünktlich, Ankunft spät erfasst | pünktlich, ohne Ankunftsmeldung | Recall vor Erfassung | vor physischer Ankunft | nicht gewarnt: Abfahrt nach Ankunft erfasst / keine volle Stunde / Abfahrt mehrdeutig | `verspätet angekommen` P / R |
|---|---:|---:|---:|---:|---:|---:|---|---|
| p_capture 0 | 205 | 163 (80 %) | 0 | 42 | 0,90 | 0,87 | 0 / 14 / 4 | 1,00 / 0,96 |
| **Haupt** | 312 | 154 (49 %) | 116 | 42 | 0,85 | 0,81 | 13 / 10 / 4 | 1,00 / 0,96 |
| p_capture 0,30 | 516 | 144 (28 %) | 330 | 42 | 0,80 | 0,73 | 27 / 6 / 4 | 1,00 / 0,96 |
| p_missing 0 | 270 | 154 (57 %) | 116 | 0 | 0,85 | 0,81 | 13 / 10 / 4 | 1,00 / 0,98 |
| p_missing 0,10 | 423 | 156 (37 %) | 111 | 156 | 0,86 | 0,81 | 11 / 10 / 4 | 1,00 / 0,90 |
| p_delay 0,05 | 238 | 69 (29 %) | 125 | 44 | 0,83 | 0,78 | 8 / 5 / 1 | 1,00 / 0,98 |
| p_delay 0,20 | 473 | 331 (70 %) | 106 | 36 | 0,87 | 0,84 | 24 / 18 / 9 | 1,00 / 0,95 |

Vorlauf der physisch verspäteten, gewarnten Abschnitte, in Stunden:

| Konfiguration | n | bis Erfassung der Ankunft: Median (Q1–Q3) | bis physischer Ankunft: Median (Q1–Q3) | gewarnt ohne Ankunftsmeldung (davon physisch verspätet) |
|---|---:|---|---|---|
| p_capture 0 | 160 | 3,89 (0,98–39,0) | 3,77 (0,93–38,88) | 45 (3) |
| **Haupt** | 151 | 4,87 (1,12–52,02) | 3,72 (0,93–51,22) | 45 (3) |
| p_capture 0,30 | 141 | 13,6 (2,82–75,12) | 4,08 (0,77–72,33) | 45 (3) |
| p_missing 0 | 154 | 4,94 (1,15–65,94) | 3,73 (0,93–65,89) | 0 (0) |
| p_missing 0,10 | 141 | 5,1 (1,15–68,53) | 4,2 (0,98–68,52) | 171 (15) |
| p_delay 0,05 | 68 | 3,75 (1,03–34,65) | 2,66 (0,75–34,55) | 45 (1) |
| p_delay 0,20 | 322 | 5,32 (1,21–66,68) | 4,24 (0,98–66,64) | 45 (9) |

## Aufbau der Ströme

- **Netz:** die Relationen aus `csp-o-examples.ttl` und `csp-o-resilience-examples.ttl`, deren beide
  Knoten eine Anlage vertreten, also elf Relationen zwischen zehn Anlagen.
  - See: Santos–CTH 504 h, Guayaquil–CTA und Guayaquil–CTB je 384 h.
  - Schiene: Zolllager–Rösterei 24 h, CTA–Köln 14 h.
  - Straße: Farm–Santos 12 h, CTB–Köln 8 h, Zolllager–Rösterei 6 h, CTH–Zolllager,
    Rösterei–Zentrallager und Köln–Zentrallager je 2 h.
  - Die Relationen zu den LEH-Filialen NRW (Zonenknoten) fallen weg.
  - Übernommen wird der Teil der Beispiele ohne Ausführungsebene, wie in E4 (783 Tripel,
    `static_part` aus `tools/generate_lots.py`).
- **Abschnitte:**
  - Die Relation ist gleichverteilt, die Abfahrt gleichverteilt im Fenster von 30 Tagen ab dem
    01.09.2026, 00:00 UTC, auf die Minute.
  - Physische Dauer: Regellaufzeit × U(0,9; 1,1), mit Wahrscheinlichkeit p_delay stattdessen
    × U(1,3; 2,0).
  - Die Fälligkeit rechnet wie I7: D = Abfahrt + Regellaufzeit × 1,25. Nach D kommen also genau die
    verzögerten Abschnitte an.
- **Güter:** je Abschnitt eine Charge in einer Sendung.
  - Die Charge hat eine LGTIN aus GTIN und Chargennummer; die Ware ist Rohkaffee, ab der Rösterei
    Röstkaffee, oder Bananen.
  - Die Sendung hat eine SSCC. GS1-Kennungen mit gültiger Prüfziffer und dem Beispiel-Firmenpräfix
    4012345.
  - Die Stammdaten (`stammdaten.nt`) enthalten Abschnitt, Sendung (`cspo:sscc`, `cspo:includesLot`) und
    Charge (`cspo:lotNumber`, `cspo:gtin`, `cspo:ofCommodity`), aber keine Zeiten: Wann ein Abschnitt
    fährt, sagen nur die Ereignisse.
- **Ereignisse** (EPCIS 2.0, JSON-LD):
  - Je Abschnitt ein `ObjectEvent` `departing` und eines `arriving`, mit `action` OBSERVE,
    `readPoint` = SGLN der Abgangs- bzw. Bestimmungsanlage und `eventTime` = physische Zeit.
  - Die Zeiten stehen in der Ortszeit der Anlage. So kommen vier Versätze vor (−05:00, −03:00,
    +02:00 und nach dem 25.10. +01:00).
  - Je Charge nennen die Ereignisse mit Wahrscheinlichkeit 0,5 nur die LGTIN (`quantityList`), sonst
    die SSCC (`epcList`).
  - Vor der Abfahrt packt ein `AggregationEvent` (ADD, `parentID` = SSCC, `childQuantityList` mit der
    LGTIN) die Charge in die SSCC.
  - SGLN → Anlage steht in `sgln.json`: `urn:epc:id:sgln:4012345.<nnnnn>.0`, die Anlagen nach IRI
    sortiert.
- **Erfassung:** je Datensatz `recordTime` = `eventTime` + U(0; 10 min), mit Wahrscheinlichkeit
  p_capture stattdessen `eventTime` + U(2 h; 48 h).
- **Fehlende Meldungen:** Mit p_missing wird die Ankunftsmeldung nie gesendet. Abfahrtsmeldungen
  fehlen nie, denn ohne sie sieht I7 den Abschnitt nicht.
- **Teilung:** Mit p_split wird eine Charge auf zwei Abschnitte verteilt, die zur selben Minute an
  derselben Anlage abfahren; das sind zwei Sendungen mit zwei SSCC.
  - Die zweite Relation hat dieselbe Abgangsanlage: dieselbe Relation oder, am Zolllager und in
    Guayaquil, auch die parallele.
  - Nennen die Datensätze nur die LGTIN, passt jede Abfahrt auf beide Abschnitte. Die Ankünfte
    ebenso, wenn beide an derselben Anlage ankommen; bei CTA/CTB entscheidet der Lesepunkt.
  - Mehrdeutig heißt in der Wahrheit (`wahrheit.json`): so konstruiert. Der Generator ruft das Profil
    nicht auf.
- **Fest:** Gleiche Parameter und gleicher Seed geben dieselben Dateien, Byte für Byte.

**Lesart des Profils** in `tools/epcis_profile.py`, wo der Text offen ist:
- Eine SSCC bezeichnet die Sendung, die sie in den Stammdaten trägt. Die Aggregationsereignisse
  zählen nur für eine SSCC ohne Sendung (Befund 5).
- Eine LGTIN passt auf die Charge mit derselben GTIN (`cspo:gtin`) und Chargennummer.
- Ein Ziel (`destinationList`) kann mehrere Abschnitte auf einen einengen (Regel 4).
- Abschnitte sind Einzeldinge von `cspo:TransportLeg`, keine Transportketten.
- Die Stammdaten gelten als vorab bekannt.

Ein Datensatz ohne Zuordnung behält Ereigniszeit, Erfassungszeit, Lesepunkt und Geschäftsschritt.

## Messung

- **Rechner:** Apple M5 Pro, 48 GB.
- **Software:** Python 3.13.12, rdflib 7.6.0, pyoxigraph 0.5.12, für die Shape-Prüfung in Befund 6
  pySHACL 0.40.1.
- **Stand des Repos:** Commit `26a227a`. Im Arbeitsbaum lagen zur selben Zeit fremde, nicht
  übernommene Änderungen (Genealogie, R5, Musterröstung in den Resilienz-Beispielen).
  - Was E3 nutzt, ist davon nicht berührt: Relationen, Anlagen, I7, Zuordnungsregeln und
    `shp:EventRecordShape`.
  - Der übernommene Teil der Beispiele ist im Commit und im Arbeitsbaum derselbe (783 Tripel,
    verglichen).
- **Neulauf am 24.11.2026:** Commit `c795b60` mit der zusätzlichen Kennzahl in `tools/evaluate_e3.py`,
  187 s. `e3-ergebnisse.json` ist bis auf die neue Kennzahl und die Laufzeiten gleich dem Lauf vom
  23.11. (verglichen); Wahrheit, EPCIS-Dokument und Stammdaten sind byteweise gleich. Die Datensätze
  tragen seit dem 23.11. zusätzlich `cspo:leftUnattached` an den 87 mehrdeutigen.
- **Laufzeit:** 289 s für alle sieben Konfigurationen (23.11.).
  - Die Hauptkonfiguration brauchte 68 s: I7 in Oxigraph 21,6 s für 1 652 Abfragen (13 ms je
    Abfrage), rdflib 45 s für drei Abfragen.
  - Die übrigen Konfigurationen brauchten je 35–38 s, mit einer rdflib-Abfrage.
  - Erzeugen und Abbilden brauchen je unter 1 s.
- **Speicher:** In Oxigraph liegen je Konfiguration rund 54 000 Tripel; das sind Stammdaten samt
  übernommenem Teil und Datensätze.
- **rdflib:** Abfrage an drei Zeitpunkten der Hauptkonfiguration (meiste Warnungen `überfällig`,
  Endzeitpunkt, Mitte) und an je einem der übrigen; jedes Mal dieselben Zeilen wie Oxigraph.
  `tests/test_e3.py` vergleicht beide auf dem kleinen Strom an allen 83 Zeitpunkten, an denen sich
  das Ergebnis ändern kann.
- **Grenzfälle**, an denen I7 und Informationsstand übereinstimmten (Hauptkonfiguration):
  - 64 Erfassungen genau auf einem Auswertungszeitpunkt (dort zählen sie schon);
  - 30 Fälligkeiten genau auf einem Auswertungszeitpunkt (dort ist der Abschnitt noch nicht
    überfällig);
  - 140 Abschnitte, deren Abfahrt erst nach D erfasst wurde;
  - 128 Abschnitte, deren Ankunft vor der Abfahrt erfasst wurde;
  - Ereigniszeiten in vier Versätzen, Erfassungszeiten und `?now` in UTC.

  `tests/test_e3.py` prüft I7 außerdem auf die Minute: eine Minute vor der späten Erfassung einer
  pünktlichen Ankunft `überfällig`, ab der Erfassung nichts.
- **Gegenproben** (einmalig, an `tests/test_e3.py` mit veränderten Kopien, nicht im Repo): Der Test
  schlägt fehl, wenn
  - I7 die Erfassungszeit der Ankunft oder der Abfahrt nicht beachtet,
  - D um eine Minute verschoben ist,
  - das Profil bei Mehrdeutigkeit rät oder den Lesepunkt nicht prüft,
  - oder der Generator zufällige Event-IDs zieht.

## Befunde

1. **I7 tut, was das Profil beschreibt.**
   - In allen sieben Konfigurationen, zu jedem der 1 652–1 667 Zeitpunkte, gab I7 genau die Zeilen
     des Informationsstands: Abschnitt, Status, Abfahrt, D und Ankunft.
   - Das schließt die Grenzfälle oben ein.
   - Im Code von I7 und der Abbildung zeigte sich kein Fehler.
2. **`überfällig` ist ein Maß für fehlende Bestätigung, nicht für Verspätung.**
   - Nur 49 % der gewarnten Abschnitte der Hauptkonfiguration waren physisch verspätet. Der Anteil
     hängt an der Erfassung (80 % ohne späte Erfassung, 28 % bei p_capture 0,30) und an der Rate
     echter Verspätungen (29 % bei p_delay 0,05, 70 % bei 0,20).
   - Die Fehlwarnungen kommen aus kurzen Relationen. Die Toleranz ist relativ (25 % der
     Regellaufzeit), die Erfassungsverzögerung nicht. Nach einer pünktlichen Ankunft bleiben auf
     einer 2-h-Relation 18–42 min bis D, auf See mindestens 57,6 h.
   - Darum warnte I7 bei 94 von 99 pünktlichen Straßenabschnitten mit spät erfasster Ankunft, bei 22
     von 27 auf der Schiene und bei keinem der 51 auf See.
   - Fürs Paper heißt das: den Status als „unconfirmed“ berichten, mit diesem Anteil. Eine
     Mindesttoleranz in Stunden oder ein Zuschlag für die übliche Erfassungsverzögerung würde die
     Fehlwarnungen auf kurzen Relationen senken. Das ist nicht umgesetzt.
3. **Der Recall von `überfällig` hat drei strukturelle Grenzen.** In der Hauptkonfiguration blieben
   27 von 181 verspäteten Abschnitten ohne Warnung:
   - **Spät erfasste Abfahrten** (13): I7 braucht die Abfahrtsmeldung. Kommt sie erst nach der
     Ankunftsmeldung, gibt es kein Warnfenster. Mit p_capture 0,30 sind es 27, ohne späte Erfassung
     keiner.
   - **Stündliche Auswertung** (10): Auf 2-h-Relationen liegen zwischen D und der Erfassung der Ankunft
     oft weniger als 60 min. Bei Auswertung in jeder Minute würden sie gewarnt.
   - **Mehrdeutige Abfahrten** (4): Dazu kommen Abschnitte, deren Ankunft über den Lesepunkt
     zugeordnet ist (CTA/CTB), deren Abfahrt aber nicht. Sie haben in I7 nie einen Status, weder
     `überfällig` noch `verspätet angekommen`.

   Ohne diese drei Gründe wurde jeder verspätete Abschnitt gewarnt (sonst 0).
4. **Der Vorlauf „bis zur Bestätigung“ enthält die Erfassungsverzögerung.**
   - Gemessen bis zur Erfassung der Ankunftsmeldung (`recordTime`), wie im Paper, steigt der Median
     von 3,89 h (p_capture 0) auf 13,6 h (p_capture 0,30). Bis zur physischen Ankunft bleibt er bei
     3,77 bzw. 4,08 h.
   - Späte Erfassung verlängert also die gemessene Vorwarnzeit, ohne dass früher gewarnt würde.
   - Der Vorlauf hängt vor allem am Verkehrsträger: See im Median 157,4 h, Schiene 6,41 h, Straße
     1,45 h. Ein einzelner Median über alle mischt diese drei.
   - Fürs Paper heißt das: je Verkehrsträger und mit Bezugspunkt berichten.
   - Vor der physischen Ankunft gewarnt waren 147 der 181 verspäteten Abschnitte (81 %), vor Erfassung
     der Ankunftsmeldung 154 (85 %). Bei p_capture 0,30 sinkt der erste Anteil auf 73 %, der zweite
     auf 80 %: Späte Erfassung lässt mehr Warnungen erst nach dem Eintreffen der Ware beginnen.
   - Ohne Ankunftsmeldung bleibt eine Warnung bis zum Endzeitpunkt stehen: 45 in der
     Hauptkonfiguration, 171 bei p_missing 0,10. I7 schließt sie nie.
5. **Profil: SSCC und Regeln 1–2.**
   - Wörtlich führt Regel 1 eine SSCC über die Aggregationsereignisse auf ihre Chargen. Regel 2 lässt
     dann alle Abschnitte zu, die „eine dieser Chargen oder ihre Sendung befördern“.
   - Bei einer auf zwei Sendungen geteilten Charge sind das beide Abschnitte. Regel 4 nennt aber
     gerade die SSCC als Ausweg aus dieser Mehrdeutigkeit.
   - Die Referenzimplementierung löst eine SSCC darum zuerst über `cspo:sscc` in den Stammdaten zur
     Sendung auf und nutzt die Aggregationsereignisse nur, wenn die SSCC dort fehlt. So wird jeder
     SSCC-Datensatz der geteilten Chargen richtig zugeordnet.
   - Das Profil nennt diese Reihenfolge nicht ausdrücklich. Weitere Lücken des Profils:
     - Wo die GTIN einer LGTIN in CSP-O steht, sagt das Profil nicht. Der Generator schreibt
       `cspo:gtin` an die Charge.
     - Regel 2 lässt nur Abgangs- bzw. Bestimmungsanlagen zu, die den Lesepunkt enthalten.
       `shp:EventRecordShape` akzeptiert auch die umgekehrte Richtung (Lesepunkt am Hafen, Abschnitt
       ab dem Terminal im Hafen).
     - Ein `ObjectEvent` hat in EPCIS 2.0 kein `parentID`/`childEPCs`. Die SSCC steht in der
       `epcList`; `parentID` gibt es nur am `AggregationEvent`.
6. **Profil und Shapes widersprechen sich bei Datensätzen ohne Zuordnung.**
   - Regel 4 verlangt, einen mehrdeutigen Datensatz ohne Abschnitt zu speichern.
   - `shp:EventRecordShape` verlangt aber mindestens ein `cspo:recordsActivity`,
     `cspo:recordsStartOf` oder `cspo:recordsEndOf`.
   - Geprüft mit pySHACL am kleinen Strom des Tests: Einstellungen wie `tools/check_shapes.py`,
     Kern- und Resilienz-Shapes, die klassifizierte TBox vom 18.11. aus `build/`. Genau die 14
     Datensätze ohne Zuordnung verletzen die Shape („Ereignisdatensatz ohne dokumentierte
     Aktivität“); sonst gab es keinen Verstoß, auch nicht an Stammdaten und zugeordneten Datensätzen.
   - Eine der beiden Seiten muss nachgeben, etwa eine eigene Klasse oder eine Kennzeichnung für nicht
     zugeordnete Datensätze. Nicht geändert.
7. **rdflib ist für die stündliche Reihe zu langsam.**
   - I7 braucht auf 54 000 Tripeln in rdflib etwa 15 s je Zeitpunkt, in Oxigraph 13 ms, also rund
     das 1 000-Fache.
   - Der Kopf von I7 nennt rdflib als Engine. Das stimmt, taugt aber nur für Stichproben.

## Grenzen

- **Synthetisch:**
  - Das Netz sind die Beispielnetze, nicht die CTA/CTB-Partnerdaten. Wahrscheinlichkeiten,
    Verteilungen und Laufzeiten sind gesetzt, nicht geschätzt.
  - Echte EPCIS-Ströme waren nicht verfügbar. Das Dokument ist nicht gegen das JSON-Schema von
    EPCIS 2.0 geprüft.
- **Unabhängige Faktoren:**
  - Verzögerung, Erfassung und Fehlen sind je Abschnitt unabhängig und gleichverteilt.
  - Es gibt keine Häufung, etwa durch einen Streik, einen Stau oder den Ausfall eines Repositorys.
  - Es gibt keinen Zusammenhang zwischen Verspätung und später Erfassung.
- **Einfache Ausführung:**
  - Je Abschnitt eine Charge, keine Kette derselben Charge über mehrere Abschnitte, kein Umpacken.
  - Abfahrtsmeldungen fehlen nie. Es gibt keine doppelten oder korrigierten Ereignisse
    (`errorDeclaration`).
  - Die Stammdaten sind vorab vollständig; die Zuordnung ändert sich nicht mit der Zeit.
- **Ein Lauf:**
  - Ein Seed je Konfiguration, kein Streuungsmaß.
  - Die Variationen teilen die Zufallszahlen (gepaarter Vergleich). Unterschiede von wenigen
    Abschnitten sind trotzdem Zufall.
- **Stündlich:**
  - Die Vorläufe sind um bis zu 1 h zu kurz gegenüber einer Auswertung in jeder Minute.
  - Warnfenster unter einer Stunde fehlen teils (Befund 3).
- **Eine Hand:**
  - Generator, Wahrheit und Referenzimplementierung des Profils sind gemeinsam entstanden. Die
    Mehrdeutigkeit folgt im Generator aus der Konstruktion, im Profil aus den Regeln. Eine geteilte
    Fehllesart fiele so nicht auf.
  - Die Gegenproben zeigen nur, dass der Vergleich Fehler findet, wo es welche gibt.
