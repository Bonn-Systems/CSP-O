# E1: Beantwortbarkeit der repräsentativen CQs im Vergleich (Protokoll)

Stand 24.11.2026.

**Frage:** Wie weit kommen SCRO, FEDeRATED und EPCIS/CBV bei den 15 Vergleichszellen? Für die fünf
repräsentativen CQs sind dazu gleiche Domänenfakten, erlaubte Inferenz und geforderte Ausgabefelder
festgelegt, und „teilweise beantwortbar“ erklärt eine konkrete Teilausgabe. Eine Konfiguration aus SCRO
und EPCIS mit ausdrücklich dokumentierten Korrespondenzen zeigt, wie weit ein kundiger Nutzer mit
vorhandenen Ressourcen kommt. Für CQ4 ist eine genaue Teilantwort denkbar: Von einer bekannten
Startcharge aus ist die Genealogie vorwärts ableitbar; offen bleibt der Übergang von der zeitlich
gültigen Wirkung über die Ausführung im Netz zu genau dieser Startcharge.

Bei zwei CQs ist der Maßstab mehrdeutig. Sie stehen deshalb doppelt:
- **CQ4** ab dem Störereignis (wie bisher) und ab einer gegebenen exponierten Charge samt Beginn ihrer
  Exposition (`CQ04-charge`). Im zweiten Fall sind Charge und Zeitpunkt Parameter der Frage; so zeigt
  die Tabelle, welchen Schritt nur CSP-O vor der Genealogie liefert.
- **CQ13** je Status von I7: unbestätigt (`CQ13-unbestaetigt`) und verspätet angekommen
  (`CQ13-verspaetet`). „Ohne Ankunftsmeldung bis t“ ist nur für den ersten Status eine Obermenge;
  einen gemeldet verspäteten Abschnitt findet eine solche Abfrage nicht (Abwandlung „spät angekommen“).

Die Eingaben sind je Aufgabe einheitlich:
- **CQ4 ab Ereignis:** Einzige fachliche Eingabe ist das Störereignis. Wirkung, Abschnitt, Startcharge
  und Expositionsbeginn muss die Abfrage aus dem Graphen herleiten; jeder davon als Parameter macht die
  Antwort teilweise (p).
- **CQ4 ab Charge:** Alle vier Systeme mit Volltreffer bekommen dieselbe Eingabe, Charge 4711 und
  Expositionsbeginn 12.09. 00:00, und haben denselben Gegenfall, das Röstmuster vom 08.09. CSP-O läuft
  dafür mit einer eigenen Abfrage ohne R2 ([cspo/CQ04-charge.rq](cspo/CQ04-charge.rq)), nicht mehr mit
  `cq/kern/CQ04.rq`, das den Zeitpunkt selbst ableitete. Beide Einträge sind Teilaufgaben der einen
  CQ4; die Zahl der CQs bleibt 20.
- **CQ17:** Pflichtfeld der Aufgabe ist der mögliche Erzeugungsstandort. Evidenzstatus und Grundlage
  liefert CSP-O zusätzlich über R5; sie sind nicht bewertet und in Tabelle e1 eigens markiert.
- **Grund jeder Teilantwort:** f fehlende Pflichtfelder, p Parameter von außen, r zusätzliche Zeilen (rows)
  in einer Abwandlung (Abschnitt 5). Je Aufgabe ist genannt, welches Faktum oder welche Regel den
  gelieferten Vergleichsmodellen fehlt (Abschnitt 5a). Das ist eine Aussage über die Abdeckung dieser
  Modelle, keine Grenze von SPARQL oder EPCIS.

Dieses Dokument legt das Verfahren fest. Das Ergebnis mit Begründung je Zelle steht in
[docs/e1-vergleich.md](../../docs/e1-vergleich.md), die Zeilen jedes Laufs in `build/e1/tabelle.md`.

## Aufruf und Dateien

```
.venv/bin/python -I tools/run_e1.py --laden    # beim ersten Mal: Vokabulare nach build/e1/vokabulare/
.venv/bin/python -I tools/run_e1.py            # etwa 2 s; --zeigen gibt alle Ergebniszeilen aus
```

Ausgabe: `build/e1/results.tsv` (eine Zeile je Konfiguration, CQ und Variante: Bewertung,
Engine-Vergleich, gelieferte und fehlende Felder, Zeilen, Sollzeilen) und `build/e1/tabelle.md`
(Übersicht, je Zelle die Zeilen, Stand von CSP-O). Exit-Code 1 bei jedem Fehler.

| Pfad | Inhalt |
|---|---|
| `eval/e1/scro/` | IOF SCRO: `data.ttl`, `variante-spaet.ttl`, `CQ04.rq`, `CQ04-charge.rq`, `CQ13-unbestaetigt.rq`, `CQ17.rq`, `ohne-abfrage.tsv` (CQ06, CQ07, CQ13-verspaetet) |
| `eval/e1/federated/` | FEDeRATED 0.3.0: `data.ttl`, `variante-spaet.ttl`, `CQ13-unbestaetigt.rq`, `ohne-abfrage.tsv` (CQ04, CQ04-charge, CQ06, CQ07, CQ13-verspaetet, CQ17) |
| `eval/e1/epcis/` | EPCIS 2.0/CBV 2.0: `data.ttl`, `variante-spaet.ttl`, `CQ04.rq`, `CQ04-charge.rq`, `CQ13-unbestaetigt.rq`, `CQ17.rq`, `ohne-abfrage.tsv` (CQ06, CQ07, CQ13-verspaetet) |
| `eval/e1/scro-epcis/` | SCRO + EPCIS: `data.ttl`, `variante-spaet.ttl`, `CQ04.rq`, `CQ04-charge.rq`, `CQ13-unbestaetigt.rq`, `CQ17.rq`, `ohne-abfrage.tsv` (CQ06, CQ07, CQ13-verspaetet) |
| `eval/e1/ids.tsv` | GS1-Kennungen (GLN, LGTIN) der EPCIS-Übersetzungen → CSP-O-Namen |
| `tools/run_e1.py` | führt CSP-O und die vier Konfigurationen in Oxigraph und rdflib aus, prüft, bewertet |

CSP-O selbst läuft mit den Dateien des Repos: `cq/kern/CQ04.rq`, `CQ07.rq`, `CQ13.rq`, `CQ17.rq`,
CQ6 über `indicators/I8-helper-graph.rq` und `I8-critical-sinks-without-unaffected-path.rq`. Für CQ4 ab
Charge setzt `run_e1.py` die Startcharge 4711 als `VALUES` in `CQ04.rq`; den Beginn der Exposition
leitet CSP-O selbst ab (R2). Für CQ13 trennt es die Zeilen von `CQ13.rq` nach dem Status. Die
Abwandlung „spät angekommen“ ist `late_arrival` aus `tests/test_cq_kern.py`.

## 1 Fall und Varianten

- **Fakten:** nur das laufende Beispiel, `csp-o-examples.ttl` und `csp-o-resilience-examples.ttl`.
  Gelaufen auf Commit `26a227a` mit der Arbeitskopie vom 23.11.2026 (darin unter anderem das
  Röstmuster aus 4711 vom 08.09. und `cspo:inputsComplete` an Röstung und Verpackung); `tabelle.md`
  nennt den Stand jedes Laufs.
- **Varianten:** zwei CQs bekommen eine zweite Auswertung wie in den CSP-O-Tests. Sonst könnte eine
  leere oder zufällig passende Antwort als richtig gelten.
  - CQ6 ohne die Straßenrelation `L_Bonded_Roastery_Road` (`tests/test_indicators.py`). Im Grundfall
    ist die Sollantwort leer; das „gäbe“ auch eine Konfiguration, die gar nichts darstellen kann.
  - CQ13 mit t = 19.09.2026 12:00 +02:00. Sollantwort: keine Zeile, denn die Fälligkeit des
    Lkw-Abschnitts (15:10) ist noch nicht erreicht. Das trennt „überfällig“ von „noch ohne Ankunft“.
  - CQ13 „spät angekommen“ (seit 24.11.): Derselbe Abschnitt kommt um 16:10 an, die Meldung ist um
    16:15 erfasst; t bleibt 18:00. Sollantwort: unbestätigt keine Zeile, verspätet angekommen
    LegB88_2 mit Ankunft 16:10. Jede Konfiguration hat dafür `variante-spaet.ttl`; `run_e1.py` prüft
    deren Zeiten und Namen gegen die Beispiele samt derselben Abwandlung.

## 2 Pflichtfelder und Sollzeilen

Die Pflichtfelder folgen dem Wortlaut der Frage in Tabelle 1 des Papers. Sollzeilen: die von
`tests/test_cq_kern.py` (EXPECTED) und `tests/test_indicators.py` (I8), in `tools/run_e1.py` als
`EXPECTED` übernommen; der Lauf prüft, dass CSP-O sie liefert. Fakten, Ableitungen und Negativfälle
aller 20 CQs für CSP-O beschreibt [cq/kern/README.md](../../cq/kern/README.md); die Negativfälle
unten sind dieselben, bei CQ17 steht dort der Negativfall der Mischung (nicht Teil von E1).

| CQ | Frage (Tabelle 1) | Pflichtfelder | Sollzeilen | Darf nicht erscheinen | Parameter der Frage |
|---|---|---|---|---|---|
| CQ4 ab Ereignis | Starting from a disruptive event, which lots are potentially exposed, directly or via forward genealogy? | event, source, lot | (ClosureRailHHRuhr, LotGC4711, LotRC0815), (ClosureRailHHRuhr, LotGC4711, LotRCPack) | LotSample4711 (aus 4711 am 08.09., vor der Exposition); LotRC0814 (Vergleichscharge 4710, Bahnfahrt endete vor der Sperrung) | nur das Ereignis (CSP-O ohne Parameter für jedes Ereignis des Graphen) |
| CQ4 ab Charge | dieselbe Frage, gegeben die exponierte Charge und der Beginn ihrer Exposition | lot | (LotGC4711, LotRC0815), (LotGC4711, LotRCPack) | LotSample4711 (aus 4711 am 08.09., vor der Exposition) | Startcharge 4711, Expositionsbeginn 12.09.2026 00:00 +02:00, für alle Systeme einschließlich CSP-O |
| CQ6 | Which highly critical sinks, reachable from the origins of the network, are reachable at time t only through elements affected at t? | net, sink | Grundfall: keine; ohne Straße: (NetworkCoffeeNRW, N_RetailNRW) | im Grundfall jede Zeile | t = 13.09.2026 12:00 +02:00 (Ausfallvariante aus) |
| CQ7 | Which stage transitions of the pattern are realised by exactly one lane of the network? | net, t, from, to, lanes | Kaffee CT01, CT02, CT03, CT11, CT16; Banane BT04, BT05; je mit Stufenbezeichnungen und 1 Relation | CT05 (Bahn und Straße), BT02, BT03 (je zwei); CT09, CT10, CT23 (ohne externen Transport) | keine |
| CQ13 unbestätigt | Which legs are overdue at evaluation time t relative to the regular transit time of their lane? | leg, lane, dep, due, arr, status | (LegB88_2, LB_CTB_Koeln, 2026-09-19T05:10+02:00, 2026-09-19T15:10+02:00, –, überfällig); bei t = 12:00 und in der Abwandlung keine | Leg1 (Ankunft vor der Fälligkeit) | t = 19.09.2026 18:00 +02:00, Toleranz 0,25 |
| CQ13 verspätet | dieselbe Frage, Status „verspätet angekommen“ | leg, lane, dep, due, arr, status | Grundfall und t = 12:00: keine; Abwandlung: (LegB88_2, LB_CTB_Koeln, 05:10, 15:10, 16:10, verspätet angekommen) | Leg1 (Ankunft vor der Fälligkeit) | t = 19.09.2026 18:00 +02:00, Toleranz 0,25 |
| CQ17 | From which production sites may a packaged lot originate (possible origins via backward genealogy)? | lot, site | (LotRCPack, FarmBV) | LotBan77A (verpackt, aber keine Erzeugung bekannt) | optional die Charge (`cq/kern/CQ17.rq`: „für eine Charge: VALUES ?lot { … } ergänzen“) |

- **Warum diese Felder:** Exposition gilt immer gegenüber einem Ereignis, daher gehört `event` zu CQ4.
  Bei CQ4 ab Charge sind Ereignis, Startcharge und Expositionsbeginn gegeben; gefragt sind nur die
  abgeleiteten Chargen.
  CQ13 fragt „relative to the regular transit time“, daher gehören Fälligkeit (`due`) und `status` dazu.
- **Nicht bewertet:** zwei Zusatzspalten von CSP-O zu CQ17, `originLot` (LotGC4711) und `basis`
  (evidenced = Herkunft nach R5 belegt). CQ17 fragt nach *möglichen* Standorten; die Kennzeichnung
  belegter Herkunft geht über die Frage hinaus. Ob eine Konfiguration „belegt“ ausdrücken kann, steht
  trotzdem in Abschnitt 6.

## 3 Fakten je CQ

Werte wie in den Beispielen; die Spalte „CQ“ sagt, wofür ein Faktum gebraucht wird.

| ID | Faktum | CQ |
|---|---|---|
| F1 | Störereignis `ClosureRailHHRuhr` (Streckensperrung), 12.09. 00:00 – 15.09. 00:00 | CQ4 |
| F2 | Wirkung `ImpactClosureRail`: Ausfall der Relation `L_Bonded_Roastery`, beobachtet, gültig 12.09. 00:00 – 15.09. 00:00, Restkapazität 0 t/Monat | CQ4, CQ6 |
| F3 | Streik `StrikeCTB` am CTB 17.09. 06:00 – 19.09. 06:00; Wirkung Kapazitätsminderung auf Knoten `NB_CTB`, gleiche Gültigkeit, 2400 TEU/Tag | CQ4 (keine Zeile), CQ6 (zu t nicht gültig) |
| F4 | `Leg3`: Bahnabschnitt auf `L_Bonded_Roastery`, Zolllager → Rösterei, 11.09. 20:00 – 12.09. 16:00, befördert Charge 4711 | CQ4 |
| F5 | `Leg3b`: gleiche Relation, 10.09. 20:00 – 11.09. 16:00, befördert Vergleichscharge 4710 | CQ4 (Gegenfall) |
| F6 | `TSB88`: Umschlag am CTB (Knoten `NB_CTB`), 17.09. 06:00 – 19.09. 05:00, Charge 088 | CQ4 (keine Zeile) |
| F7 | `Roast1`: Röstung, Eingabe 4711, Ausgabe 0815, 14.09. 06:00–22:00, Eingänge vollständig | CQ4, CQ17 |
| F8 | `Pack1`: Verpackung, Eingabe 0815, Ausgabe 0815-P, 15.09. 06:00–20:00, Eingänge vollständig | CQ4, CQ17 |
| F9 | `SampleRoast4711`: Musterröstung im Zolllager, Eingabe 4711, Ausgabe Röstmuster, 08.09. 09:00–10:30 | CQ4 (Gegenfall) |
| F10 | `Roast0`: Röstung, Eingabe 4710, Ausgabe 0814, 11.09. 18:00–23:00 | CQ4 (Gegenfall) |
| F11 | `SortPack1`: Sortierung und Verpackung, Eingabe 077, Ausgabe 077-A, 23.09. 08:00–14:00 | CQ17 (Gegenfall) |
| F12 | `Harvest`: Urproduktion am Erzeugungsstandort `FarmBV`, Ausgabe 4711, 15.05. – 10.07.2026 | CQ17 |
| F13 | Chargen 4711, 0815, 0815-P, Röstmuster, 4710, 0814, 088, 077, 077-A; Sendung `ConsignmentGC` mit 4711 | CQ4, CQ13, CQ17 |
| F14 | Kaffeenetz: 7 Knoten, 7 Relationen mit Von/Nach, darunter Bahn und Straße Zolllager → Rösterei | CQ6, CQ7 |
| F15 | Bananennetz: 6 Knoten, 6 Relationen mit Von/Nach | CQ6, CQ7 |
| F16 | Relation → Stufenübergang (`cspo:conformsToTransition`), Netz → Muster | CQ7 |
| F17 | Muster Kaffee (14 Stufen, 23 Übergänge) und Banane (7 Stufen, 6 Übergänge): Stufen mit Bezeichnung, Übergänge Von/Nach, „ohne externen Transport“ an CT09, CT10, CT23 | CQ7 |
| F18 | Einstufungen: `N_RetailNRW` hoch (Gebiet NRW); Bananen mittel | CQ6 |
| F19 | Datensätze zu `Leg1`: Abfahrt Santos 03.08. 10:05 −03:00 (erfasst 10:07), Ankunft Hamburg 24.08. 06:55 +02:00 (erfasst 07:02), mit Lesepunkt | CQ13 |
| F20 | Datensatz zu `LegB88_2`: Abfahrt CTB 19.09. 05:10 +02:00, ohne Erfassungszeit | CQ13 |
| F21 | Abschnitte der Datensätze: `Leg1` auf `L_Santos_CTH` (Sendung mit 4711, 03.08.–24.08.), `LegB88_2` auf `LB_CTB_Koeln` (Charge 088, ab 19.09. 05:00) | CQ13 |
| F22 | Regellaufzeit je Relation: `L_Santos_CTH` 504 h, `LB_CTB_Koeln` 8 h (und die übrigen) | CQ13 |

## 4 Erlaubte Inferenz und Parameter

- **CSP-O** wie im Release: Die Regeln R1, R2 und R5 (`indicators/`) laufen vor den Abfragen, CQ6
  über den Hilfsgraphen von I8; `rdfs:subClassOf*` über Kern, Ausrichtung und Resilienzmodul.
- **Vergleichskonfigurationen** ohne Regeln:
  - Erlaubt ist RDFS-Unterklassen- und Unterproperty-Inferenz des jeweiligen Vokabulars, als
    Property-Pfad in der Abfrage, weil owlrl nicht verfügbar ist: `a/rdfs:subClassOf*` über die
    geladene TBox; bekannte Unterproperties sind ausgeschrieben (`iof:hasSpecifiedOutput` ⊑
    `iof:hasOutput`).
  - Was CSP-O als Regel hat, steht in der Abfrage selbst: Überlappung von Aktivität und Wirkung,
    Zeitprüfung des ersten Ableitungsschritts wie in R2.
- **Parameter:** nur die der Frage, also t bei CQ6 und CQ13, die Toleranz bei CQ13, optional die
  Charge bei CQ17 und bei CQ4 ab Charge die Startcharge samt Beginn ihrer Exposition. Jeder andere Parameter macht eine Antwort höchstens teilweise. Das betrifft
  Startcharge, betroffene Route und Gültigkeit der Wirkung; die Abfrage nennt ihn im Kopf als
  `E1-Zusatzparameter`.

## 5 Bewertung

`tools/run_e1.py` bewertet aus dem Kopf der Abfrage und den Zeilen; nichts wird von Hand eingetragen.

- **Kopf der Abfrage:**
  - `E1-Felder`: welche Pflichtfelder die Abfrage liefert (als Variablen gleichen Namens).
  - `E1-Eingaben`: Variablen, die nur einen Parameter wiedergeben; sie zählen nicht als geliefert.
  - `E1-Zusatzparameter`: Parameter außerhalb der Frage (siehe Abschnitt 4).
  - `E1-Obermenge`: Begründung, falls die Abfrage in einer Variante mehr Zeilen liefern darf.
  - `E1-Fehlt`, `E1-Kurz`, `E1-Zeigen`, `E1-Frageparameter`: Text für die Tabelle.
- **●** alle Pflichtfelder geliefert, keine Zusatzparameter, und in jeder Variante sind die Zeilen,
  auf die Pflichtfelder projiziert, genau die Sollzeilen.
- **◐** mindestens ein Pflichtfeld fehlt oder es gibt Zusatzparameter. Dann müssen die gelieferten
  Felder im Grundfall genau die projizierten Sollzeilen ergeben, mit mindestens einer Zeile. Mehr
  Zeilen in einer Variante (nicht im Grundfall; seit 24.11. auch so geprüft) sind nur erlaubt, wenn
  `E1-Obermenge` sie mit dem fehlenden Faktum begründet.
  So bei CQ13: Ohne Fälligkeit meldet jede Teilantwort bei t = 12:00 den Abschnitt, den CSP-O noch
  nicht meldet.
- **–** keine Formulierung möglich; `ohne-abfrage.tsv` begründet das und nennt die geprüften Terme.
- **Fehler:** Zeilen, die zu keiner Note passen, und Engines, die verschiedene Zeilen liefern.
- **Grund einer Teilantwort** (in Tabelle und Ausgabe, z. B. `◐fp`): f mindestens ein
  Pflichtfeld fehlt; p ein Parameter außerhalb der Frage; r mehr Zeilen (rows) als Soll in einer Abwandlung.
  Fehlende Sollzeilen kommen bei ◐ nicht vor: Eine Abfrage, der eine projizierte Sollzeile fehlt, lässt
  den Lauf fehlschlagen.

### 5a Was den Vergleichsmodellen je Aufgabe fehlt

| Aufgabe | fehlendes Faktum oder fehlende Regel |
|---|---|
| CQ4 ab Ereignis | eine zeitlich gültige Wirkung auf Route bzw. Relation und die Überlappungsregel R2: der Übergang Ereignis → Wirkung → Abschnitt → Startcharge mit Expositionsbeginn |
| CQ4 ab Charge | nichts: Genealogie vorwärts mit Zeitprüfung des ersten Schritts genügt |
| CQ6 | Relationen mit Von und Nach in einem Netz, zeitlich gültige Wirkungen, Einstufung kritischer Senken (und I8) |
| CQ7 | Muster mit Stufenübergängen und die Entsprechung Relation → Übergang |
| CQ13 unbestätigt | Regellaufzeit der Relation, also die Fälligkeit (SCRO und FEDeRATED zudem die Erfassungszeit) |
| CQ13 verspätet | Regellaufzeit der Relation, also die Fälligkeit |
| CQ17 | nichts für die möglichen Standorte; für den Evidenzstatus Vollständigkeits- und Zuordnungsangaben und R5 |

### 5b Ein Grenzfall

**SCRO bei CQ17.** IOF hat keine Klasse für Urproduktion. Die SCRO-Abfrage nimmt darum das Ende der
Genealogie rückwärts als Ursprung: eine Charge, deren erzeugender Prozess keine Eingabe hat. Auf dem
Beispiel ist das die Ernte am FarmBV, also genau die Sollzeile. Die Zelle ist ●, weil die Bewertung an
den Zeilen des Falls hängt. Wäre aber eine Röstung ohne ihre Eingangscharge erfasst, meldete SCRO die
Rösterei als Erzeugungsstandort; CSP-O fragt nach cspo:PrimaryProduction und meldete sie nicht.

Die konkrete Teilausgabe jeder ◐-Zelle steht in `build/e1/tabelle.md` und in
[docs/e1-vergleich.md](../../docs/e1-vergleich.md).

## 6 Konfigurationen und Übersetzung

### Vokabulare

| Konfiguration | Stand | Quelle |
|---|---|---|
| IOF SCRO | IOF Core + Supply Chain, Release 202603 (Tag `Release_202603`); BFO 2020 aus dem Release (`cache/bfo/2020/bfo.rdf`) | `https://codeload.github.com/iofoundry/ontology/zip/refs/tags/Release_202603` |
| EPCIS/CBV | EPCIS 2.0 und CBV 2.0 (GS1) | `https://ref.gs1.org/standards/epcis/2.0.0/epcis-ontology.ttl`, `…/cbv-ontology.ttl` |
| FEDeRATED | Semantic Model 0.3.0, Commit `756e1b5` („version 0.3.0 hotfix“, 02.10.2026); Module DigitalTwin, Event, Location, LocationRoles, LegalPerson, ActorRoles, alle `owl:versionInfo "v0.3.0"` | `https://codeload.github.com/federatedplatforms/FEDeRATED-Semantic-Model/zip/756e1b5…` |

- **Prüfsummen:** `VOKABULARE` in `tools/run_e1.py` nennt die SHA-256 jeder verwendeten Datei. Weicht
  eine ab, bricht der Lauf ab.
- **EPCIS:** Die Datei ist byteweise gleich der Kopie im CritSupPort-Datenraum (`gs1_epcis2_vocabulary_ttl.ttl`,
  Abruf 08.06.2026).
- **CBV:** `https://ref.gs1.org/cbv/` gibt auch mit `Accept: text/turtle` nur HTML zurück (mit
  eingebettetem JSON-LD). Die Turtle-Datei liegt neben der EPCIS-Datei.
- **FEDeRATED:** Die Namensraum-URIs `…/DigitalTwin` und `…/Event` leiten auf GitHub (master) um;
  `…/Location`, `…/LocationRoles` und `…/LegalPerson` geben auf ontology.tno.nl 404 zurück. Verwendet
  ist deshalb der Commit oben, der aktuelle Stand von master.
- **SSSOM:** Alle 23 FEDeRATED- und 16 EPCIS/CBV-Ziele der SSSOM-Mappings sind in diesen Dateien
  deklariert.

### Grundsätze

- **Nur Beispielfakten:** Übersetzt sind nur Fakten der Beispiele. Lokale Namen sind die der
  Beispiele, Kennungen der EPCIS-Übersetzungen stehen in `ids.tsv`.
- **Bedeutung, nicht nur Form:** Ein Term wird nach seiner Definition benutzt (Definitions- und
  Wertebereich, Erläuterungen). Ein Faktum gilt als ausgedrückt, wenn die Definition eines Terms
  seine Bedeutung abdeckt. Generische Terme (`iof:isAbout`, `fedevt:involves`, Freitextfelder) zählen
  nur, wo das Vokabular sie genau dafür vorsieht. Beispiel: `fedloc:locationRole` ist für die Rolle
  eines Orts in einem Ereignis vorgesehen.
- **Begründete Lücken:** Für jedes nicht ausdrückbare Faktum nennt die Tabelle die nächstliegenden
  geprüften Terme.

### Fakten je Konfiguration

„–“: nicht ausdrückbar; Begründung darunter und in `ohne-abfrage.tsv`.

| ID | IOF SCRO | FEDeRATED | EPCIS/CBV | SCRO + EPCIS |
|---|---|---|---|---|
| F1 | `iof:Event` mit Intervall; Art „Sperrung“ nur als Name | – (kein Ereignistyp; Beginn/Ende nicht unterscheidbar) | – (Ereignisse betreffen Objekte mit Kennung) | wie SCRO |
| F2 | – (keine Wirkung auf eine Route mit Gültigkeit) | – | – | – |
| F3 | Streik als `iof:Event` mit Intervall, `iof:occursAt` CTB; Wirkung – | – | – | wie SCRO |
| F4, F5 | `iof:TransportProcess`, `iof:occursAt` Route (`iof:ShippingRoute`), `iof:startsAt`/`endsAt`, Charge über `bfo:BFO_0000057`, Intervall | Abfahrts- und Ankunftsereignis mit Ort, Zeit, Fracht, Zug; Relation – | `departing`/`arriving`-ObjectEvent am Lesepunkt (aus Beginn/Ende der Aktivität); Relation, Verkehrsträger – | SCRO |
| F6 | `iof:MaterialLocationChangeProcess` am Ort CTB mit Intervall | nicht übersetzt (nur für F3 nötig) | nicht übersetzt (kein Geschäftsschritt für Umschlag; nur für F3 nötig) | SCRO |
| F7, F9, F10 | `iof:ManufacturingProcess` mit `iof:hasInput`/`iof:hasOutput`, Ort, Intervall; „Eingänge vollständig“ – | Ereignis mit Eingabe und Ausgabe als Fracht (ungerichtet): Richtung – | `TransformationEvent` (Ein-/Ausgabe-LGTIN, `eventTime` = Ende; Muster: `sampling`, sonst `commissioning`); „vollständig“ – | EPCIS-Ereignis, Prozess über `transformationID` (K3) |
| F8, F11 | `iof:PackagingProcess`, sonst wie F7 | wie F7 | wie F7 (`commissioning` bzw. `creating_class_instance`); Verpacken als eigener Schritt – | wie F7, Prozess `iof:PackagingProcess` (K3) |
| F12 | `iof:ProductProductionProcess` am Ort FarmBV (`iof:SupplyChainNode`), Ausgabe 4711; Urproduktion als Klasse – | Ereignis am Ort FarmBV mit Fracht 4711, Akteur in der Rolle `fedacr:Producer` | `ObjectEvent`, action ADD, `commissioning` (CBV: umfasst Ernte), `bizLocation` FarmBV | EPCIS-Ereignis; Ort ist `iof:SupplyChainNode` (K2) |
| F13 | `iof:Lot`, `iof:Shipment` | `feddtw:Goods` (keine Charge) | LGTIN in Mengenlisten | LGTIN-IRI als `iof:Lot` (K1) |
| F14, F15 | – (nur Routen mit Abschnitt, ohne Von/Nach und Netz) | – | – | – |
| F16, F17 | – | – | – | – |
| F18 | – | – | – | – |
| F19, F20 | `iof:DepartureProcess`/`iof:ArrivalProcess` als Teil des Abschnitts zur Ereigniszeit am Lesepunkt; Erfassungszeit – | Ereignis mit Zeitstempel „actual“, Ortsrolle „Place of departure/arrival“ (Freitext), Fracht, Transportmittel; Erfassungszeit – | `ObjectEvent` `departing`/`arriving` mit `eventTime`, `recordTime`, `readPoint`, Objekt | EPCIS; Zuordnung zum SCRO-Abschnitt über K4/K5 |
| F21 | `iof:TransportProcess` mit Route, Orten, Teilnehmern, Intervall | – (kein Abschnitt) | – (kein Abschnitt, keine Relation) | SCRO |
| F22 | – | – | – | – |

### IOF SCRO

- **Orte:** `iof:occursAt` verbindet einen Prozess mit einem Ort oder Raumbereich. Eine Anlage ist
  dagegen ein materielles System (`iof:Facility`). Jede Anlage der Beispiele steht deshalb als ihr
  Ort (`iof:SupplyChainNode`) unter dem Namen der Anlage.
- **Routen:** Eine Relation steht als `iof:ShippingRoute` (3D-Raumbereich). Die Definition („connects
  two or more supply chain nodes“) hat keine Property, Von und Nach fehlen also. Nur Abschnitte haben
  Anfang und Ende (`iof:startsAt`/`iof:endsAt`, Definitionsbereich Prozess). Die Straßenrelation ohne
  Abschnitt bliebe eine Route ohne jede Aussage und fehlt deshalb.
- **Zeit:** wie in IOF Core vorgesehen (Erläuterung an `bfo:BFO_0000202`): Intervall, erster und
  letzter Zeitpunkt, `iof:TemporalInstantValueExpression` mit `iof:hasDateTimeInstantValue`.
- **Datensätze (F19, F20):** übersetzt ist, was sie melden: Abfahrt bzw. Ankunft als
  `iof:DepartureProcess`/`iof:ArrivalProcess` zur gemeldeten Zeit.
  - Die Erfassungszeit hat kein Gegenstück. `iof:MeasurementInformationContentEntity` hält das Ergebnis
    einer Messung samt Messprozess fest, nicht den Zeitpunkt, zu dem ein Repositorium einen Datensatz
    speichert.
  - Nach IOF fällt die Abfahrt auf den ersten Zeitpunkt des Abschnitts. Die Beispiele haben 10 bzw.
    5 min Abstand zwischen Aktivität und Datensatz; SCRO kann Meldung und Vorgang nicht trennen.
- **Wirkung (F2):** nicht ausgedrückt. Geprüft:
  - `iof:Event` mit `iof:occursAt` die Route sagt, wo etwas geschieht, nicht dass die Route
    beeinträchtigt ist. Eine Abfrage könnte eine Sperrung nicht von einem anderen erkannten Ereignis an
    der Route trennen. SCRO nennt sogar Transportvorgänge als Beispiel für `iof:TrackingEvent` ⊑
    `iof:Event`.
  - `iof:Change`, `iof:MaterialState` (braucht einen materiellen Träger, eine Route ist ein
    Raumbereich) und `iof:ShipmentState` drücken sie ebenfalls nicht aus.
  - CSP-O selbst richtet `cspo:DisruptionImpact` an `iof:DescriptiveInformationContentEntity` und
    `cspo:impactOn` an `iof:isAbout` aus. Das ergäbe eine Beschreibung, die von der Route handelt: ohne
    Gültigkeit (IOF hat keine für eine Beschreibung) und ohne „beeinträchtigt“.
  - Ersetzte man beides durch das Intervall des Ereignisses und durch bloßes „handelt von“, hinge die
    Abfrage an Konventionen außerhalb von SCRO. Diese Kodierung ist daher nicht verwendet.
- **CQ17:** IOF hat keine Klasse für Urproduktion; `iof:ProductProductionProcess` und
  `iof:ManufacturingProcess` umfassen auch die Röstung. Die Abfrage nimmt deshalb das Ende der
  Genealogie rückwärts als Ursprung, also die Charge, deren erzeugender Prozess keine Eingabe hat.
  - Auf dem Beispiel ist das gleichbedeutend mit `cspo:PrimaryProduction`.
  - Hätte die Ernte erfasste Eingaben (etwa Düngemittelchargen), liefe die Abfrage zu deren Herkunft
    weiter.

### FEDeRATED 0.3.0

- **Kein Ereignistyp:** FEDeRATED kennt nur Ereignisse mit Zeitstempel, Fracht, Ort, Akteur und
  Transportmittel. `Event.ttl` sagt selbst: „the kind of event may not be recoverable from the triples“
  (TODO).
- **Konvention für Abfahrt und Ankunft:** Beide stehen deshalb nur in der freien Ortsrolle
  `fedloc:locationRole` („Place of departure“, „Place of arrival“, nach `fedlcr:PlaceOfDeparture` und
  `fedlcr:PlaceOfArrival`). Das ist eine Konvention dieser Übersetzung. Ohne sie wäre auch CQ13 „–“.
- **Keine Richtung:** `fedevt:involvesCargo` ist die einzige Verbindung von Ereignis und Gut und ist
  ungerichtet. Eingabe und Ausgabe einer Transformation sind nicht zu unterscheiden, eine Beziehung
  zwischen Gütern gibt es nicht. Die Abfragen nehmen gemeinsame Beteiligung an einem Ereignis nicht als
  Genealogie. Sie verbände auch Chargen, die nur einen Transport teilten, und führte von einer Ausgabe
  zurück zu jeder Eingabe.
- **Zeitstempel:** `fedevt:involvesTimeClassification` unterscheidet geplant, erwartet, tatsächlich
  usw. Den Zeitpunkt der Erfassung eines Datensatzes kann sie nicht ausdrücken.

### EPCIS 2.0 / CBV 2.0

- **Kennungen** wie im Anwendungsprofil (`docs/epcis-profile.md`): Chargen als LGTIN (`epcis:epcClass`
  in Mengenlisten), Orte als GLN, beide als GS1 Digital Link. Die Basisnummer 0614141 ist die
  Beispielnummer aus den GS1-Standards; GTINs und GLNs sind fiktiv, die Prüfziffern stimmen. Die
  Chargennummern sind die `cspo:lotNumber` der Beispiele (`run_e1.py` prüft das).
- **Zeit einer Transformation:** `eventTime` = Ende der Transformation, denn EPCIS sagt: „The eventTime
  applies to the completion of a business step“.
- **Geschäftsschritte:**
  - Ernte als Inbetriebnahme (`commissioning`, laut CBV auch für „harvesting“).
  - Röstung und Verpackung als `commissioning` (neue Charge); das Röstmuster als `sampling`; Sortieren
    und Verpacken der Bananen als `creating_class_instance` (das CBV-Beispiel dazu: Kartoffeln werden
    sortiert, gewaschen und zu einer Charge verpackt).
  - Für das Verpacken in Verbrauchereinheiten hat CBV keinen eigenen Schritt (`packing` ist Aggregation
    für den Versand). EPCIS allein erkennt verpackte Chargen deshalb nicht. Die Abfrage zu CQ17 nimmt
    sie als Parameter der Frage.
- **Leg3 und Leg3b:** stehen als Abfahrt und Ankunft am Lesepunkt, aus Beginn und Ende der
  Aktivitäten, ohne `recordTime`. Bahn- und Straßenrelation verbinden dieselben beiden Anlagen. Aus den
  Lesepunkten ist daher nicht zu erkennen, auf welcher Relation eine Charge fuhr.
- **Belegte Herkunft:** EPCIS kann sie nicht ausdrücken. In einem `TransformationEvent` kann jede
  Eingabe zu jeder Ausgabe beigetragen haben; eine Angabe „Eingänge vollständig“ gibt es nicht.

## 7 Korrespondenzen SCRO + EPCIS

So setzt ein kundiger Nutzer beide zusammen. Jedes Faktum steht nur einmal, in der Ressource, die es
ausdrücken kann:
- SCRO: Chargen, Orte, Routen, Abschnitte, Störereignisse;
- EPCIS: Datensätze, Transformationen, Inbetriebnahme.

| K | EPCIS/CBV | IOF SCRO | Art | genutzt in |
|---|---|---|---|---|
| K1 | LGTIN als `epcis:epcClass` | dieselbe IRI ist `iof:Lot` | gleiche Kennung | CQ4, CQ13, CQ17 |
| K2 | GLN als `epcis:readPoint`, `epcis:bizLocation` | dieselbe IRI ist `iof:SupplyChainNode` | gleiche Kennung | CQ13, CQ17 |
| K3 | `epcis:transformationID` → `epcis:Transformation` | dasselbe Einzelding ist `iof:ManufacturingProcess` bzw. `iof:PackagingProcess`; Ein- und Ausgabelisten der Ereignisse stehen für `iof:hasInput`/`iof:hasOutput` | gleiches Einzelding | CQ4, CQ17 |
| K4 | `ObjectEvent`, `departing`, Lesepunkt, Objekt | Beginn des `iof:TransportProcess`, der am Lesepunkt beginnt (`iof:startsAt`) und an dem das Objekt teilnimmt; nur bei genau einem passenden Abschnitt (wie `docs/epcis-profile.md`, Regeln 2–4) | Zuordnungsregel in der Abfrage | CQ13 |
| K5 | `ObjectEvent`, `arriving` | Ende desselben Abschnitts (`iof:endsAt` = Lesepunkt) | Zuordnungsregel | CQ13 |
| K6 | `ObjectEvent`, action ADD, `commissioning`, `bizLocation` | Erzeugung der Charge an diesem Ort (Ursprung) | Zuordnungsregel | CQ17 |
| K7 | `epcis:eventTime` (`recordTime` nur in EPCIS) | Zeitpunkt von Beginn/Ende bzw. Ende der Transformation | gleiche Bedeutung | CQ4, CQ13 |

Keine der beiden Ressourcen hat:
- die Wirkung mit Gültigkeit (F2);
- Relationen mit Von/Nach und Netzzugehörigkeit (F14–F16);
- Muster (F17), Einstufungen (F18) und Regellaufzeiten (F22);
- vollständige Eingänge einer Transformation.

Die Korrespondenzen verbinden Kennungen und Ereignisse mit Prozessen. Keinen dieser Begriffe erzeugen
sie.

## 8 Prüfungen in `tools/run_e1.py`

- **Terme deklariert:** Jeder Term aus einem Vergleichsvokabular, der in `data.ttl` oder einer Abfrage
  vorkommt, ist dort deklariert. Kommentare zählen nicht; ein Tippfehler wie
  `iof:PieceOfTransportEquipment` statt `iof:PieceofTransportEquipment` würde gemeldet.
- **Gleiche Fakten:**
  - Jede Zeitangabe in einer `data.ttl` steht als derselbe Zeitpunkt in den Beispielen.
  - Jeder lokale Name entspricht einem Einzelding der Beispiele. Erlaubt sind zusätzlich `Evt…` und
    `…Departing`/`…Arriving` zu einem solchen.
  - Jede GS1-Kennung steht in `ids.tsv`, jede LGTIN dort trägt die Chargennummer ihrer Charge.
- **Engines:** Jede Abfrage läuft in Oxigraph und rdflib; verschiedene Zeilen sind ein Fehler.
- **CSP-O:** liefert die Sollzeilen in jeder Variante, auf allen eigenen Spalten.
- **Gegenprobe (einmal von Hand, 23.11.):**
  - Ein falsch geschriebener Term, eine erfundene Zeitangabe und ein erfundener Name wurden gemeldet.
  - Eine Teilantwort mit dem Röstmuster als Zeile ergab „Fehler“, eine ohne `E1-Obermenge` bei CQ13
    ebenfalls.
  - 24.11.: Ohne die Zeitprüfung des ersten Schritts liefern `CQ04-charge.rq` von SCRO, EPCIS und
    SCRO + EPCIS auch das Röstmuster (LotGC4711 → LotSample4711); das ergab je „Fehler“ (Obermenge im
    Grundfall).

## 9 Grenzen

- **Ein Fall:** Ein einziger, fiktiver Fall mit wenigen Dutzend Fakten. Varianten gibt es nur für CQ6
  und CQ13.
- **Bewertung von der CSP-O-Seite:**
  - Übersetzungen, Abfragen und Kriterien stammen von derselben Seite wie CSP-O.
  - Am stärksten hängen davon die Grenzfälle ab: Sperrung als `iof:Event` ohne Wirkung (SCRO, CQ4);
    Ursprung als Ende der Genealogie (SCRO, CQ17); Charge als Parameter der Frage (EPCIS, CQ17);
    Freitext-Ortsrollen (FEDeRATED, CQ13); K3.
- **CSP-förmige Fakten:** Die Fakten sind in CSP-O-Begriffen geschnitten (Wirkung, Relation,
  Stufenübergang). Eine Ressource mit anderem Zuschnitt wird an Fakten gemessen, die sie nicht
  vorsieht.
- **Bedeutung statt Generik:** Ausdrückbarkeit ist an der Bedeutung der Terme gemessen. Mit generischen
  Termen (`iof:ValueExpression`, `iof:isAbout`, Freitext) lässt sich mehr kodieren. Die Abfragen
  hingen dann aber an Konventionen außerhalb des Vokabulars (Abschnitt 6).
- **Pflichtfelder aus dem Wortlaut:** Die Pflichtfelder folgen dem Wortlaut der Fragen; die
  CSP-O-Spalte `basis` (CQ17) ist nicht bewertet.
- **FEDeRATED in Entwicklung:** FEDeRATED 0.3.0 hat `adms:status UnderDevelopment`; ein Ereignistyp ist
  als TODO angekündigt.

## 10 Beobachtungen zu den CSP-O-Abfragen

1. **`cq/kern/CQ06.rq` beantwortet CQ6 nicht; E1 nimmt deshalb I8.**
   - Die Abfrage prüft eine Stufe tief, wie ihr Kopf und `cq/kern/README.md` auch sagen. In der
     Variante ohne Straße liefert sie keine Zeile, I8 dagegen NRW.
   - Die Variante `second_closure` in `tests/test_cq_kern.py` sperrt den letzten Zulauf der Senke und
     merkt das deshalb nicht.
   - Das Paper nennt für CQ6 richtig I8. Der Dateiname legt trotzdem nahe, `CQ06.rq` sei die Antwort.
2. **`cq/kern/CQ04.rq` prüft die Zeit je Charge, nicht je Paar aus Quelle und Charge.**
   - Die Abfrage meldet (event, source, lot), wenn `lot` aus `source` ableitbar ist und R2 `lot` als
     exponiert ableitet.
   - Ist eine Charge auf anderem Weg exponiert, erscheint sie auch als Ableitung einer Quelle, aus der
     sie vor deren Exposition entstand. Geprüft mit einem gedachten Zusatz: Das Röstmuster fährt am
     13.09. selbst auf der gesperrten Bahnrelation. Dann meldet CQ4 auch
     (ClosureRailHHRuhr, LotGC4711, LotSample4711), obwohl das Muster am 08.09. entstand.
   - In den Beispielen kommt der Fall nicht vor.
   - **Behoben am 23.11.2026:** CQ4 prüft die Zeit jetzt je Paar wie R2 (erster Ableitungsschritt
     aus genau dieser Quelle). Dieselbe Lücke hatte `indicators/explain-exposure.rq`; auch sie ist
     behoben. Der gedachte Zusatz steht als Abwandlung `sample_on_rail` in `tests/test_cq_kern.py`
     und `tests/test_indicators.py`.
