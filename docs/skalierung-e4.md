# Skalierung auf synthetischen Chargengraphen (E4)

Stand 17.11.2026.

**Frage:** Wie skalieren die Prüfungen auf Ausführungsgraphen mit 10^2 bis 10^5 Chargen über der
Netztopologie des Beispiels: (i) Klassifikation der TBox mit HermiT, (ii) Konsistenz der ABox,
(iii) SHACL-Validierung mit pySHACL, (iv) Laufzeit von R1–R2 und I1–I7 in Oxigraph? (i) ist auf
einem früheren Stand gemessen (15 s Kern und Ausrichtung, 24 s alle Module). Diese Notiz misst
(ii)–(iv) auf der Reihe des Generators.

**Vorgehen:**
- [`tools/generate_lots.py`](../tools/generate_lots.py) erzeugt die Graphen (Aufbau unten).
- [`tools/measure_scaling.py`](../tools/measure_scaling.py) `--chargen` erzeugt je Größe den Graphen
  und misst jeden Schritt in einem eigenen Prozess, mit 30 min Zeitlimit und 16 GB Speichergrenze
  (ganzer Prozessbaum). Geht ein Schritt bei einer Größe über eine Grenze, startet er bei den größeren
  nicht mehr. `make skalierung` misst unverändert die Teilgraphen eines echten Datengraphen.

```
python3 -I tools/measure_scaling.py --chargen 100,1000,10000,100000 build/csp-o-all-tbox-inferred.owl \
  --java <java eines JDK> --robot-jar <robot.jar> --aus <Verzeichnis>
```

## Ergebnis

Gemessen am 17.11.2026, Seed 1, je ein Lauf, etwa 70 min für die ganze Reihe.

| Chargen | Tripel | (ii) HermiT, Konsistenz | (iii) SHACL, Modus `obertypen` | (iii) SHACL, Modus `rdfs` | (iv) R1–R2 | (iv) I1–I7 |
|---:|---:|---|---|---|---:|---:|
| 10^2 | 9 565 | 11,8 s (13,3 s mit Laden), konsistent | 16,5 s, 162 MB, 0 Verstöße | 84 s, 604 MB, 0 Verstöße | 0,01 s | < 0,01 s |
| 10^3 | 88 014 | 305 s (311 s), konsistent | 83 s, 560 MB, 0 Verstöße | 445 s, 2,8 GB, 0 Verstöße | 0,03 s | 0,01 s |
| 10^4 | 872 930 | Java-Heap (12 GB) voll nach 12,8 min | 13,4 min, 4,3 GB, 0 Verstöße | Speichergrenze 16 GB nach 13,5 min | 2,5 s | 0,15 s |
| 10^5 | 8 722 827 | Java-Heap voll nach 3,7 min | Speichergrenze 16 GB nach 2,7 min¹ | nicht gestartet (Grenze schon bei 10^4) | 235 s | 1,6 s |

¹ Siehe „Speichergrenze“ unter Messung.

- **Kein Schritt erreichte das Zeitlimit von 30 min.** Alle Abbrüche kamen vom Speicher.
- **(ii) HermiT:** konsistent bis 10^3 Chargen. Ab 10^4 reichen 12 GB Java-Heap nicht. Der Speicher
  geht im Tableau aus, nicht beim Laden: bei 10^4 beim Ausbau der Existenzaxiome, bei 10^5 in der
  Datentypprüfung (laut Stacktrace).
- **(iii) SHACL:** Welcher Modus bei welcher Größe:
  - `obertypen` lief bis 10^4 Chargen durch und wächst dort linear (10^3 → 10^4: das 9,7-Fache).
    Bei 10^5 reicht der Speicher nicht; rdflib hielt bei 10^4 schon 4,3 GB.
  - `rdfs` lief bis 10^3 Chargen durch. Bei 10^4 brauchte es über 16 GB.
  - Für eine Spalte im Paper passt `obertypen`, weil er als einziger Modus über drei Größen reicht.
- **(iv) Oxigraph:**
  - I1–I7 brauchen zusammen unter 2 s, auch bei 10^5 Chargen; Laden 10 s.
  - R1 bleibt bei 6 Tripeln, weil das Netz fest ist.
  - R2 wächst quadratisch (siehe Befunde).

Oxigraph im Einzelnen; in Klammern abgeleitete Tripel (R1, R2) bzw. Zeilen (I1–I7). I4 zählt Paare
aus Ereignis und Charge.

| Chargen | Laden | R1 | R2 | I1 | I2 | I3 | I4 | I5 | I6 | I7 | Speicher (RSS) |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 10^2 | 0,01 s | 0,00 s (6) | 0,01 s (32) | 0,00 s (7) | 0,00 s (1) | 0,00 s (2) | 0,00 s (22) | 0,00 s (1) | 0,00 s (1) | 0,00 s (3) | 39 MB |
| 10^3 | 0,08 s | 0,00 s (6) | 0,03 s (1 006) | 0,00 s (7) | 0,00 s (1) | 0,00 s (2) | 0,00 s (640) | 0,00 s (2) | 0,00 s (1) | 0,01 s (50) | 91 MB |
| 10^4 | 0,80 s | 0,00 s (6) | 2,5 s (13 715) | 0,00 s (7) | 0,00 s (1) | 0,00 s (2) | 0,06 s (9 441) | 0,00 s (7) | 0,00 s (1) | 0,09 s (635) | 619 MB |
| 10^5 | 10,1 s | 0,00 s (6) | 235 s (128 857) | 0,04 s (7) | 0,00 s (1) | 0,00 s (2) | 0,59 s (86 403) | 0,03 s (47) | 0,01 s (1) | 0,97 s (6 500) | 5,7 GB |

Umfang je Größe:

| Chargen | Ausführungen | Abschnitte | Ereignisdatensätze | Störereignisse | Beginn der Ausführungen |
|---:|---:|---:|---:|---:|---|
| 10^2 | 40 | 160 | 319 | 2 | 09.–11.06.2026 |
| 10^3 | 400 | 1 600 | 3 183 | 4 | 22.05.–11.06.2026 |
| 10^4 | 4 000 | 16 000 | 31 828 | 40 | 23.11.2025–11.06.2026 |
| 10^5 | 40 000 | 160 000 | 318 380 | 400 | 19.12.2020–11.06.2026 |

## Aufbau der Graphen

- **Übernommen** aus `csp-o-examples.ttl` und `csp-o-resilience-examples.ttl` wird alles außer der
  Ausführungsebene, 783 Tripel:
  - Muster Kaffee und Banane;
  - Kaffeenetz Santos–Hamburg (CTH)–NRW mit Schiene und Straße zwischen Zolllager und Rösterei;
  - Bananennetz Guayaquil–CTA/CTB–Köln–NRW;
  - geplante Ströme und Bedarfe, Akteure, Orte, Anlagen, Fahrzeuge, die beiden
    Kritikalitätseinstufungen und die Klassen der Domänenerweiterung (`ex:Roasting`, `ex:Ripening` …).
- **Weg fallen** die Aktivitäten, Güter und Ereignisdatensätze der Beispiele, der Ist-Strom
  September 2026, Störereignisse, Wirkungen und die Ontologie-Köpfe samt `owl:imports`. Erkannt wird
  das über die Klassen (`SupplyChainActivity`, `Goods`, `EventRecord`, `DisruptiveEvent`,
  `DisruptionImpact`), nicht über eine Liste von IRIs.
- **Erzeugt** werden Ausführungen nach dem Vorbild der Beispielchargen, je zur Hälfte:
  - Kaffee wie Charge 4711, mit drei Chargen. Schritte: Ernte, Vorlauf, Stuffing, intermodale Kette
    Santos–CTH–Zolllager mit Sendung und Umschlag, Stripping, Zolllager, Überlassung, Schiene (70 %)
    oder Straße zur Rösterei, Röstung und Verpackung (Transformationen), Distribution, Verkauf.
  - Banane wie Charge 088, mit zwei Chargen. Schritte: intermodale Kette Guayaquil–CTA–Schiene oder
    Guayaquil–CTB–Straße nach Köln, mit Umschlag, Stripping, Reifung (Konditionierung), Sortierung
    und Verpackung (Transformation), Distribution zum Zentrallager, Verkauf.
  - N ist genau die Zahl der `cspo:MaterialLot` (N = 3 × Kaffee + 2 × Banane).
- **Ereignisdatensätze:** Abfahrt und Ankunft jedes Abschnitts (EPCIS `departing`/`arriving`).
  - 3 % der Abschnitte brauchen 130–200 % der Regellaufzeit; I7 meldet sie als verspätet.
  - Bei 1 % fehlt die Ankunftsmeldung; I7 meldet sie als überfällig.
- **Zeit:** 20 Ausführungen je Tag. Das Fenster wächst mit N; es endet 100 Tage vor dem Stichzeitpunkt
  von I7, also ist jede Ausführung bis dahin abgeschlossen. Ab etwa 10^3 Chargen ist das Fenster
  länger als eine Kette; dann ist die Belegung je Tag von N unabhängig.
- **Störungen:** ein Störereignis je 100 Ausführungen, mindestens zwei, jedes mit einer Wirkung.
  - Die Wirkung liegt auf dem Knoten oder der Relation einer zufällig gezogenen Aktivität und
    überlappt sie zeitlich. Jede Wirkung trifft also etwas.
  - Wie im Beispiel trifft das erste Ereignis eine Relation mit Ausweichrelation (für I5), das
    zweite ein Terminal.
  - Arten: Streik → Kapazitätsminderung am Knoten, Sperrung → Ausfall einer Landrelation, Sturm →
    Wirkung auf eine Seerelation. Die Restkapazität steht in Einheit und Bezugsperiode der Kapazität
    des Elements.
- **Fest:** Gleiches N und gleicher Seed geben dieselbe Datei, Byte für Byte. Die erzeugten
  Einzeldinge liegen unter `https://w3id.org/csp-o/example/e4#`.

## Messung

- **Rechner:** Apple M1 Pro, 32 GB. Auf dem Rechner liefen andere Jobs mit. Die Tabelle zeigt einen
  Lauf der ganzen Reihe. Wiederholte Läufe auf gleichen oder fast gleichen Graphen streuten bis
  Faktor 2:
  - bei 10^2 Chargen: HermiT 8,7–20 s (vier Läufe), SHACL `obertypen` 8,7–20 s, `rdfs` 59–130 s;
  - bei 10^3 Chargen: HermiT 225 und 305 s.
- **Software:** Python 3.13.5, rdflib 7.6.0, pySHACL 0.40.1, pyoxigraph 0.5.12; OpenJDK 21.0.9,
  ROBOT 1.9.11, HermiT 1.4.5.456.
- **TBox:** Arbeitsstand vom 17.11. (Commit `2b7cef1`; in `csp-o-core.ttl` lagen nicht übernommene
  `skos:definition`-Ergänzungen, nur Annotationen).
  - SHACL nutzt die klassifizierte TBox aller Module (`make reason`, hier vom 17.11., 10:01).
  - HermiT nutzt `robot merge --catalog catalog-v001.xml` über das oberste Modul (in Release 1.0.0
    `csp-o-assessment.ttl`); die
    N-Triples hängen dahinter, in einer Datei ohne `owl:imports`.
- **(ii) HermiT:** reiner Konsistenzlauf mit `tools/Consistency.java` und `-Xmx12g`. Die Tabelle nennt
  die Zeit von `isConsistent()` und in Klammern die Wandzeit samt JVM-Start, Übersetzen und Parsen.
  Die TBox allein braucht 0,3 s.
- **(iii) SHACL:** alle Shapes (CSP-O und neue Module), `advanced=True`. Zeit der Validierung ohne
  Parsen; Speicher ist der größte RSS des Prozesses samt Parsen. Zwei Modi:
  - `rdfs` wie [`tools/check_shapes.py`](../tools/check_shapes.py) und `build.sh`: RDFS-Inferenz,
    `ont_graph` = TBox + Graph, `csp-o-align.ttl` im Datengraphen.
  - `obertypen` wie [`tools/check_data.py`](../tools/check_data.py) für große Graphen: ohne Inferenz,
    jede Typangabe um alle Oberklassen aus der TBox ergänzt. Dazu kommen die `rdfs:subClassOf` des
    Graphen selbst, also `ex:Roasting` und `ex:Ripening`.
- **(iv) Oxigraph:** Der Graph wird in einen Speicher im Arbeitsspeicher geladen (`bulk_load`).
  Dann laufen R1 und R2; ihre Tripel kommen in den Speicher, wie in `tests/test_indicators.py`.
  Danach I1–I7, jede Abfrage einzeln bis zur letzten Zeile. In Klammern: abgeleitete Tripel bzw.
  Zeilen.
- **Erzeugen:** 1 s bei 10^2 Chargen, 10 s bei 10^5 Chargen (8,7 Mio. Tripel, 1,2 GB, 1 GB Speicher).
- **Speichergrenze:** Das Skript prüft sie jede Sekunde über den ganzen Prozessbaum, unter macOS am
  `phys_footprint`. Ein `OutOfMemoryError` von Java zählt als Grenze.
  - In der Messung am 17.11. prüfte das Skript noch den RSS. Der zählt unter macOS komprimierte
    Seiten nicht mit.
  - So lief SHACL (`obertypen`) bei 10^5 Chargen mit 10,6 GB RSS auf 26 GB `phys_footprint` und wurde
    nach gut 5 min von Hand gestoppt.
  - Mit der Prüfung am `phys_footprint` hält das Skript diesen Schritt nach 2,7 min an; diese Zahl
    steht in der Tabelle.
  - Die übrigen Abbrüche betrifft das nicht: HermiT endet am Java-Heap, SHACL `rdfs` bei 10^4 lag
    schon im RSS über 16 GB.

### Sind die Graphen gültig?

Geprüft an N = 10^2. HermiT und beide SHACL-Modi auch an 10^3, SHACL `obertypen` auch an 10^4:
- **SHACL:** kein Verstoß und keine Warnung, in beiden Modi.
- **OWL-Prüfungen** aus `tools/check_data.py` (funktionale Properties, Datentypen, Literale an
  Objekt-Properties, Disjunktheit, Vereinigungen): kein Befund.
- **HermiT:** konsistent.
- **Gegenprobe:** fünf eingebaute Fehler meldet SHACL in beiden Modi, jeden an seinem Knoten. Die Fehler
  sind: Ende vor Beginn, falscher Erfassungsort, Wirkung vor dem Ereignis, Charge ohne Ware, Abschnitt
  auf einer Relation mit anderem Verkehrsträger. Ein zweiter Beginn an einem Abschnitt macht den
  Graphen für HermiT inkonsistent.
- **Regeln und Indikatoren:** R1–R2 und I1–I7 geben in Oxigraph und rdflib dasselbe.
  - I1–I3 und I6 geben dasselbe wie auf den Beispielen, weil das Netz das der Beispiele ist.
  - I4, I5 und I7 haben bei jeder Größe Treffer.

## Befunde

1. **Gemessen sind R1 und R2.** `indicators/` enthält R1 (Ausweichrelationen) und R2 (Exposition);
   die Regeln der Datenraum-Module sind nicht Teil dieser Messung.
2. **R2 wächst quadratisch, weil das Netz fest bleibt.**
   - Gemessen: 0,03 s bei 10^3, 2,5 s bei 10^4 und 235 s bei 10^5 Chargen, also das 80- bis
     95-Fache je Zehnerstufe. Die abgeleiteten Tripel wachsen zuletzt nur auf das 9,4-Fache.
   - Grund: Jede Wirkung wird mit allen Aktivitäten ihres Elements verglichen, über die ganze Zeit.
     Die Zeitfilter greifen erst danach. Mit N wachsen sowohl die Wirkungen als auch die Aktivitäten
     je Element.
   - Bei fünfmal dichteren Störungen (`--ausfuehrungen-je-stoerung 20`) brauchte R2 bei 10^4
     Chargen 18,6 s (200 Wirkungen). Bei 10^5 Chargen lief R2 über 13 min; der Lauf wurde
     abgebrochen.
   - Abhilfe, falls nötig: Aktivitäten und Wirkungen vorab nach Zeitfenster bündeln (etwa je Monat)
     und nur innerhalb des Fensters vergleichen. Das ist nicht umgesetzt.
3. **HermiT hängt an der Zahl der Einzeldinge der Ausführungsebene, nicht an einzelnen Aussagen.**
   - Die TBox allein braucht 0,3 s, der übernommene Teil des Beispiels 1,9 s.
   - Bei 10^2 Chargen: Nur die `rdf:type`-Aussagen der erzeugten Einzeldinge, ohne jede Beziehung,
     brauchen so lange wie der ganze Graph (10,6 gegenüber 8,8 s).
   - Lässt man einzelne Teile weg, wird es nicht schneller: 8,7–19 s gegenüber 9,4 s mit allem; die
     Streuung ist so groß wie die Unterschiede. Weggelassen wurden je für sich: Zeitangaben,
     Ereignisdatensätze, `nextStep`, `hasStep`, Güter-, Akteurs-, Orts- und Netzbezüge, Mengen.
   - Vermutung, nicht geprüft: Jede Aktivität erbt Existenzaxiome und definierte Klassen aus IOF,
     etwa `iof:MaterialLocationChangeProcess ⊑ ∃ BFO_0000057 …`, `iof:BusinessProcess ⊑ ∃ prescribedBy
     …` und `iof:PlannedProcess ≡ …`. Für jedes Einzelding baut HermiT dann eigene Nachfolger auf.
     Dazu passt, dass der Speicher bei 10^4 Chargen beim Ausbau der Existenzaxiome ausgeht.
   - Die Zeit wächst stärker als linear: Von 10^2 auf 10^3 Chargen wird sie 15- bis 30-mal so lang,
     je nach Lauf. Zum Vergleich: Die Teilgraph-Reihe brauchte für 123 373 Tripel 23 s, hier
     brauchen 88 014 Tripel 311 s (beides mit Laden).
4. **SHACL hängt an wenigen SPARQL-Bedingungen.**
   - Im Modus `obertypen` (10^3 Chargen, je Node Shape einzeln gemessen) entfallen 56 % der Zeit auf
     drei Shapes mit Property-Pfaden, die pySHACL je Fokusknoten in rdflib auswertet:
     `EventRecordShape` 22 %, `TransportLegShape` 20 %, `EventRecordBizStepShape` 14 %. Der
     Zeitbedarf wächst linear mit den Fokusknoten.
   - Der Modus `rdfs` braucht bei 10^3 Chargen das 5-Fache an Zeit und an Speicher. Vermutlich liegt
     das an der RDFS-Hülle von TBox und Graph; einzeln gemessen ist das nicht.
5. **Nichts in Ontologie, Shapes, Beispielen oder Indikatoren hat gültige Erzeugung blockiert.**
   Gegenüber den Beispielchargen ergänzt der Generator:
   - `cspo:executesNode` an jedem stationären Schritt und `cspo:executesLane` an jedem Abschnitt.
     Charge 077 (Banane) hat beides nicht und kein Netz; R2 erreicht sie darum nie. Im Beispiel
     ist das wohl gewollt.
   - einen Abschnitt Köln–Zentrallager auf `ex:LB_Koeln_DC` samt Verkauf.

   Der Ist-Strom `ex:F_Actual_GC_Rail_2026_09` fasst `ex:Leg3` zusammen. Er fällt darum mit der
   Ausführungsebene weg.
