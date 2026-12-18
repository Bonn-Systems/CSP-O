# Skalierung von I8 und Erklärungsabfrage (Ergänzung zu E4)

Stand 23.11.2026.

**Frage:** Bei 8,7 Mio. Tripeln brauchen R1–R2 235 s, I1–I7 danach 1,6 s; SHACL stößt an die
Speichergrenze. Wie lange brauchen I8 samt Hilfsgraph und die Erklärung einer nachgelagerten Charge,
und wie wirken außer der Zahl der Chargen Netztopologie, Zahl der aktiven Wirkungen und Tiefe der
Genealogie? Diese Notiz ergänzt [skalierung-e4.md](skalierung-e4.md) um diese Messungen.

**Vorgehen:**
- [`tools/measure_e4_extra.py`](../tools/measure_e4_extra.py) misst in Oxigraph wie E4 (iv): Graph
  laden, R1 und R2 ausführen und ihre Tripel in den Speicher schreiben, dann
  - I8 wie `i8()` in `tests/test_indicators.py`: den Hilfsgraphen mit
    [`I8-helper-graph.rq`](../indicators/I8-helper-graph.rq) bauen (CONSTRUCT) und einfügen, dann
    [`I8-critical-sinks-without-unaffected-path.rq`](../indicators/I8-critical-sinks-without-unaffected-path.rq);
  - [`explain-exposure.rq`](../indicators/explain-exposure.rq) für eine exponierte und eine nicht
    exponierte Charge.
- Vier Reihen: Zahl der Chargen, Zahl der Wirkungen, Tiefe der Genealogie, Topologie (Aufbau unten).
- Jeder Schritt läuft in einem eigenen Prozess mit Zeitlimit (30 min; Reihen Tiefe und Topologie
  15 min) und 16 GB Speichergrenze für den Prozessbaum, wie in E4.

```
python3 -I tools/measure_e4_extra.py      # alle vier Reihen mit den Standardwerten, Ausgabe in build/e4x/
```

## Ergebnis

Gemessen am 23.11.2026 von 15:16 bis 15:33 Uhr, also 16,5 min für alle vier Reihen, mit der
endgültigen Erklärungsabfrage (Mängel 1–3 behoben, siehe unten). Seed 1, je ein Lauf. Ein erster Lauf
von 14:48 bis 15:05 Uhr mit der vorigen Erklärungsabfrage liegt in `build/e4x-alt/`; R2, Hilfsgraph und
I8 lagen dort innerhalb der üblichen Streuung gleich.
**Kein Schritt erreichte Zeit- oder Speichergrenze.**

- **I8 samt Hilfsgraph auf den Chargengraphen:** unter 0,1 s bei jeder Größe und jeder
  Störungsdichte. Bei 10^5 Chargen braucht der Hilfsgraph 5 ms, I8 unter 1 ms. Der Hilfsgraph hat 45–53
  Tripel; er hängt am Netz (13 Relationen), nicht an den Chargen.
- **I8 auf großen Netzen (synthetisch):**
  - Der Bau des Hilfsgraphen wächst etwa quadratisch mit den Relationen eines Netzes: 42,9 s bei
    10 417 Relationen.
  - Er wächst außerdem linear mit allen Wirkungen im Graphen, auch mit denen, die zu ?at nicht
    gelten: 53,7 s bei 10^5 solcher Wirkungen.
  - Die Abfrage I8 selbst wächst mit Ursprüngen und Senken: 23,5 s bei je 100.
  - I8 und die Größe des Hilfsgraphen stimmten in jeder Messung mit einer Breitensuche in Python
    überein.
- **Erklärung einer nachgelagerten Charge** (Packung; eine Zeile `exposure`, zwei Zeilen `derivation`):
  - Sie wächst mit den Chargen (je Zehnerstufe das 9- bis 16-Fache): 0,003 s bei 10^2, 0,33 s bei
    10^4, 5,2 s bei 10^5 Chargen.
  - Eine nicht exponierte Charge kostet ab 10^3 Chargen 19–36 % davon: 1,0 s bei 10^5 für keine
    Zeile. Die vorige Fassung brauchte 8,7 s bzw. 6,3 s (Mangel 3).
- **Tiefe der Genealogie:**
  - Die Erklärung liefert in jeder Tiefe genau d Zeilen `derivation`. Bis d = 32 bleibt sie unter
    10 ms, danach wird sie je Verdopplung sechs- bis achtmal so lang: 18,7 s bei d = 512.
  - Mit Verzweigung zählt die Größe des Baums: bei d = 16 (131 071 Chargen) 19 s und 1,0 GB für 17
    Zeilen.
- **Zahl der Wirkungen** (10^4 Chargen):
  - R2 wächst linear mit den Wirkungen, von 0,23 s bei 4 auf 229 s bei 4 000.
  - Hilfsgraph und I8 bleiben unter 0,1 s.
  - Die Erklärung wächst mit den Ereignissen der Charge: 18,6 s und 91 Zeilen bei 28 Ereignissen.
- **Mängel in den Abfragen** (unten beschrieben):
  - in der Erklärung doppelte Zeilen, Ableitungsschritte hinter einem verworfenen ersten Schritt und
    ein Aufwand unabhängig vom Ziel: behoben, alle Zahlen hier mit der behobenen Fassung;
  - im Hilfsgraphen zwei Muster, die quadratisch mit den Relationen bzw. mit Relationen mal
    Wirkungen wachsen: offen.

### 1 Zahl der Chargen

Graphen aus `tools/generate_lots.py`, Seed 1, ein Störereignis je 100 Ausführungen, also dieselben
Parameter wie in E4. Die Tripelzahlen stimmen mit E4 überein; der Generator liest die Beispiele im
Arbeitsstand. In Klammern:
- bei R1 und R2 die abgeleiteten Tripel;
- beim Hilfsgraphen seine Tripel;
- bei I8 die Zeilen;
- bei der Erklärung die Zeilen als `exposure` + `derivation`.

| Chargen | Tripel | Laden | R1 | R2 | Hilfsgraph bauen | einfügen | I8 | Erklärung, exponiert | Erklärung, nicht exponiert | Speicher (RSS): Regeln / I8 / Erklärung |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 10^2 | 9 565 | 0,008 s | < 0,001 s (6) | 0,002 s (32) | < 0,001 s (52) | < 0,001 s | < 0,001 s (0) | 0,003 s (1 + 2) | 0,002 s (0) | 41 MB / 42 MB / 43 MB |
| 10^3 | 88 014 | 0,060 s | < 0,001 s (6) | 0,027 s (1 006) | < 0,001 s (53) | < 0,001 s | < 0,001 s (0) | 0,028 s (1 + 2) | 0,010 s (0) | 99 MB / 98 MB / 114 MB |
| 10^4 | 872 930 | 0,711 s | < 0,001 s (6) | 2,19 s (13 715) | < 0,001 s (52) | < 0,001 s | < 0,001 s (0) | 0,326 s (1 + 2) | 0,099 s (0) | 651 MB / 633 MB / 749 MB |
| 10^5 | 8 722 827 | 8,72 s | < 0,001 s (6) | 217 s (128 857) | 0,005 s (52) | < 0,001 s | < 0,001 s (1) | 5,24 s (1 + 2) | 1,01 s (0) | 5,7 GB / 5,5 GB / 6,1 GB |

Gewählt (Regeln unter Messung):

| Chargen | Wirkungen | ?at (UTC) | Wirkung am Median, Element | zu ?at gültig | exponierte Charge: Ereignis, Element, erste Zeile | nicht exponierte Charge |
|---:|---:|---|---|---:|---|---|
| 10^2 | 2 | 27.06.2026 23:42 | S00001, Knoten NB_CTA | 1 | K000002-RCP: S00000, L_Bonded_Roastery_Road, Leg3 mit K000002-GC | K000001-RCP |
| 10^3 | 4 | 09.06.2026 06:06 | S00000, Relation LB_GYE_CTB | 1 | K000001-RCP: S00003, L_Santos_CTH, Leg1 mit K000001-GC | K000138-RCP |
| 10^4 | 40 | 18.03.2026 08:01 | S00020, Knoten NB_CTA | 1 | K000009-RCP: S00027, L_Farm_Santos, Leg0 mit K000009-GC | K000000-RCP |
| 10^5 | 400 | 17.10.2023 16:58 | S00103, Knoten N_CTH | 1 | K000049-RCP: S00222, L_Santos_CTH, Leg1 mit K000049-GC | K000001-RCP |

- Die Zeilen `derivation` sind bei jeder Größe Röstung (…-GC → …-RC) und Verpackung (…-RC → …-RCP).
- I8 meldet bei 10^5 Chargen die Senke N_RetailNRW: Die Kapazitätsminderung am CTH trifft den einzigen
  Weg des Kaffeenetzes. Bei den kleineren Größen liegt die Wirkung zu ?at im Bananennetz.

### 2 Zahl der Wirkungen

N = 10^4 Chargen, Seed 1, `--ausfuehrungen-je-stoerung` 1000, 100, 10 und 1. Die Ausführungen sind in
allen vier Graphen gleich, nur die Störungen unterscheiden sich. Die Zeile 100 ist dieselbe Datei wie
10^4 in Reihe 1; R2 brauchte hier 2,26 s, dort 2,19 s.

| Ausführungen je Störung | Wirkungen | zu ?at gültig | R2 | Hilfsgraph bauen | I8 | Erklärung, exponiert | Erklärung, nicht exponiert | Speicher (RSS): Regeln / Erklärung |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 000 | 4 | 1 | 0,230 s (2 034) | < 0,001 s (53) | < 0,001 s (0) | 0,307 s (1 + 2) | 0,097 s (0) | 658 MB / 753 MB |
| 100 | 40 | 1 | 2,26 s (13 715) | < 0,001 s (52) | < 0,001 s (0) | 0,328 s (1 + 2) | 0,100 s (0) | 667 MB / 742 MB |
| 10 | 400 | 1 | 23,4 s (136 948) | 0,005 s (52) | < 0,001 s (1) | 0,824 s (3 + 4) | 0,106 s (0)¹ | 829 MB / 785 MB |
| 1 | 4 000 | 44 | 229 s (1 224 356) | 0,084 s (45) | < 0,001 s (1) | 18,6 s (36 + 55) | –² | 2,3 GB / 1,3 GB |

¹ Jede Packung ist exponiert; gemessen ist darum die Bananencharge B000771-Ban. ² Jede Charge ist
exponiert.

- **?at** (UTC) je Zeile: 07.02.2026 10:00, 18.03.2026 08:01, 28.03.2026 19:53, 04.04.2026 01:27.
- **Exponierte Charge** je Zeile:
  - K001174-RCP, 1 Ereignis;
  - K000009-RCP, 1 Ereignis;
  - K000000-RCP, 2 Ereignisse;
  - K000000-RCP, 28 Ereignisse.
- **Einfügen des Hilfsgraphen:** jeweils unter 1 ms.
- **44 gültige Wirkungen** (bei einer Störung je Ausführung) liegen auf 14 der 19 Netzelemente, an
  denen Aktivitäten laufen; nur dort setzt der Generator Wirkungen.

### 3 Tiefe der Genealogie

Kleiner Graph je Zeile (Aufbau unten). Erklärt wird die tiefste Charge Ld-0. Erwartet sind eine Zeile
`exposure` und genau d verschiedene Zeilen `derivation`, nämlich die Schritte auf dem Weg L0-0 → … → Ld-0.

| Variante | d | Chargen | Tripel | R2 | Erklärung | Zeilen | wie erwartet | Speicher (RSS) |
|---|---:|---:|---:|---:|---:|---:|---|---:|
| linear | 1 | 2 | 26 | < 0,001 s (3) | < 0,001 s | 1 + 1 | ja | 34 MB |
| linear | 2 | 3 | 32 | < 0,001 s (4) | < 0,001 s | 1 + 2 | ja | 34 MB |
| linear | 4 | 5 | 44 | < 0,001 s (6) | < 0,001 s | 1 + 4 | ja | 34 MB |
| linear | 8 | 9 | 68 | < 0,001 s (10) | 0,001 s | 1 + 8 | ja | 34 MB |
| linear | 16 | 17 | 116 | < 0,001 s (18) | 0,002 s | 1 + 16 | ja | 34 MB |
| linear | 32 | 33 | 212 | < 0,001 s (34) | 0,008 s | 1 + 32 | ja | 35 MB |
| linear | 64 | 65 | 404 | < 0,001 s (66) | 0,045 s | 1 + 64 | ja | 35 MB |
| linear | 128 | 129 | 788 | 0,001 s (130) | 0,317 s | 1 + 128 | ja | 39 MB |
| linear | 256 | 257 | 1 556 | 0,002 s (258) | 2,40 s | 1 + 256 | ja | 43 MB |
| linear | 512 | 513 | 3 092 | 0,004 s (514) | 18,7 s | 1 + 512 | ja | 52 MB |
| b = 2 | 1 | 3 | 32 | < 0,001 s (4) | 0,001 s | 1 + 1 | ja | 34 MB |
| b = 2 | 2 | 7 | 56 | < 0,001 s (8) | < 0,001 s | 1 + 2 | ja | 34 MB |
| b = 2 | 4 | 31 | 200 | < 0,001 s (32) | 0,002 s | 1 + 4 | ja | 35 MB |
| b = 2 | 8 | 511 | 3 080 | 0,004 s (512) | 0,023 s | 1 + 8 | ja | 44 MB |
| b = 2 | 12 | 8 191 | 49 160 | 0,063 s (8 192) | 0,703 s | 1 + 12 | ja | 127 MB |
| b = 2 | 16 | 131 071 | 786 440 | 1,20 s (131 072) | 19,1 s | 1 + 16 | ja | 1,0 GB |

- **R2** leitet in jeder Zeile genau die erwarteten Expositionen ab: den Abschnitt, L0-0 und alle Chargen
  dahinter.
- **Speicher:** Bei b = 2, d = 16 braucht die Erklärung 1,0 GB, R2 0,8 GB.

### 4 Topologie

Schichtnetz (Aufbau unten). Grundeinstellung: 10 Ursprünge, 10 Senken, k = 10 Schichten der Breite
w = 32, g = 3; das ergibt 340 Knoten und 1 010 Relationen. Zu ?at sind 10 Elemente betroffen, nicht
gültige Wirkungen gibt es keine. Jede Teilreihe ändert einen Wert.
- **Spalte „BFS gleich“:** Ergebnis von I8 und Zahl der Tripel des Hilfsgraphen gleich der
  Breitensuche.
- **Spalte „Ausfallvariante“:** I8 mit ?outageOnly true, nur in der Teilreihe betroffen.

**Relationen** (w variiert):

| w | Knoten | Relationen | Hilfsgraph bauen (Tripel) | einfügen | I8 (Zeilen) | BFS gleich | Speicher (RSS) |
|---:|---:|---:|---:|---:|---:|---|---:|
| 3 | 50 | 124 | 0,007 s (353) | 0,001 s | 0,006 s (0) | ja | 36 MB |
| 9 | 110 | 302 | 0,037 s (828) | 0,003 s | 0,013 s (1) | ja | 42 MB |
| 32 | 340 | 1 010 | 0,357 s (2 706) | 0,011 s | 0,039 s (0) | ja | 57 MB |
| 98 | 1 000 | 3 079 | 3,20 s (8 162) | 0,031 s | 0,113 s (0) | ja | 118 MB |
| 331 | 3 330 | 10 417 | 42,9 s (27 481) | 0,113 s | 0,378 s (0) | ja | 254 MB |

**Zu ?at betroffene Relationen und Knoten** (je mit Wahrscheinlichkeit ½ Ausfall oder Kapazitätsminderung):

| betroffen | Hilfsgraph bauen (Tripel) | I8 (Zeilen) | BFS gleich | Ausfallvariante: I8 (Zeilen), BFS gleich |
|---:|---:|---:|---|---|
| 0 | 0,342 s (2 720) | 0,039 s (0) | ja | 0,040 s (0), ja |
| 1 | 0,346 s (2 719) | 0,040 s (0) | ja | 0,040 s (0), ja |
| 10 | 0,351 s (2 706) | 0,039 s (0) | ja | 0,040 s (0), ja |
| 100 | 0,408 s (2 509) | 0,033 s (2) | ja | 0,037 s (1), ja |
| 1 000 | 1,32 s (1 720) | 0,003 s (10) | ja | 0,015 s (4), ja |

**Zu ?at nicht gültige Wirkungen** (10 betroffen):

| nicht gültig | Hilfsgraph bauen (Tripel) | I8 (Zeilen) | BFS gleich | Speicher (RSS) |
|---:|---:|---:|---|---:|
| 0 | 0,349 s (2 706) | 0,040 s (0) | ja | 45 MB |
| 100 | 0,410 s (2 691) | 0,041 s (0) | ja | 46 MB |
| 1 000 | 0,896 s (2 692) | 0,040 s (0) | ja | 70 MB |
| 10 000 | 5,76 s (2 683) | 0,040 s (1) | ja | 150 MB |
| 100 000 | 53,7 s (2 696) | 0,040 s (0) | ja | 706 MB |

Die Tripelzahl schwankt hier leicht: Jede Zeile hat einen eigenen Zufallszug für die zehn betroffenen
Elemente.

**Ursprünge und Senken** (je gleich viele, w = 32):

| Ursprünge / Senken | Knoten | Relationen | Hilfsgraph bauen (Tripel) | I8 (Zeilen) | BFS gleich |
|---:|---:|---:|---:|---:|---|
| 1 / 1 | 322 | 940 | 0,307 s (2 506) | < 0,001 s (0) | ja |
| 10 / 10 | 340 | 1 010 | 0,353 s (2 706) | 0,041 s (0) | ja |
| 30 / 30 | 380 | 1 063 | 0,394 s (2 918) | 0,656 s (2) | ja |
| 100 / 100 | 520 | 1 307 | 0,562 s (3 826) | 23,5 s (1) | ja |

Die Grundeinstellung steht in jeder Teilreihe einmal, ist also viermal gemessen: Hilfsgraph
0,349–0,357 s, I8 0,039–0,041 s.

## Aufbau der Graphen

- **Chargen und Wirkungen:** Graphen aus [`tools/generate_lots.py`](../tools/generate_lots.py) wie in
  E4 (Aufbau dort).
  - Das Netz ist fest: Kaffee- und Bananennetz mit zusammen 13 Relationen und 13 Knoten. Hoch kritisch
    eingestuft ist nur die Senke N_RetailNRW.
  - `--ausfuehrungen-je-stoerung` setzt die Dichte der Störereignisse, je Ereignis eine Wirkung auf
    dem Element einer zufälligen Aktivität.
- **Tiefe:** Netz mit einer Relation und einer Wirkung (Ausfall vom 12.09.2026 00:00 UTC an, drei
  Tage).
  - Ein Abschnitt auf der Relation (11.09. 12:00 bis 12.09. 12:00 UTC) befördert L0-0.
  - Die Transformationen der Ebene i beginnen i Stunden nach Ende des Abschnitts und dauern 30 min,
    jede mit einer Ein- und einer Ausgabe, ohne `cspo:inputsComplete`.
  - Linear: L0-0 → L1-0 → … → Ld-0.
  - Verzweigt (b = 2): Von jeder Charge gehen zwei Transformationen aus. Der Baum hat 2^d Blätter und
    2^(d+1) − 1 Chargen.
- **Topologie:** ein Netz (`cspo:SupplyNetwork`) mit
  - o Ursprüngen, k Schichten der Breite w und s Senken;
  - jede Senke mit `cspo:hasCriticalityLevel cspo:CriticalityHigh` eingestuft;
  - g = 3 Relationen je Knoten zu zufälligen Knoten der nächsten Schicht; ein Knoten ohne Zulauf
    bekommt einen von einem zufälligen Knoten der Schicht davor;
  - w je Teilreihe so gewählt, dass die Zahl der Relationen nahe am Ziel liegt (100, 300, 1 000,
    3 000, 10 000).
- **Wirkungen in der Topologie:**
  - Die betroffenen Elemente sind verschiedene, zufällig gezogene Relationen oder Knoten, Ursprünge
    und Senken eingeschlossen. Je mit Wahrscheinlichkeit ½ sind sie `cspo:Outage` oder
    `cspo:CapacityReduction`. Sie gelten von 1–72 h vor bis 1–72 h nach ?at.
  - Nicht gültige Wirkungen liegen auf zufälligen Elementen ganz vor oder ganz nach ?at (bis 10 Tage
    entfernt, 1–72 h lang).
  - Jede Wirkung hat ein eigenes Ereignis.
- **Fest:** Gleiche Parameter und gleicher Seed geben dieselben Dateien. Die Topologie hängt nur an
  o, s, k, w, g und Seed, die Wirkungen zusätzlich an ihrer Zahl. Die Einzeldinge der Reihen Tiefe und
  Topologie liegen unter `https://w3id.org/csp-o/example/e4x#`.

## Messung

- **Rechner:** laut `sysctl` Apple M5 Pro mit 18 Kernen (6 + 12) und 48 GB, macOS 26.6.2.
  - [skalierung-e4.md](skalierung-e4.md) wurde auf einem Apple M1 Pro mit 32 GB gemessen. Deshalb ist
    R2 hier neu gemessen: 217 s bei 10^5 Chargen (erster Lauf 215 s), in E4 235 s.
  - Last beim Start: 2,4–3,5 (erster Lauf: 11,7, ein anderer Job mit acht Python-Prozessen lief mit).
- **Software:** Python 3.13.12, pyoxigraph 0.5.12. rdflib 7.6.0 nutzt nur der Generator.
- **Stand:** csp-o Commit `26a227a`.
  - `explain-exposure.rq` in der behobenen Fassung des Arbeitsstands (SHA-1 `cf1e657f…`; erster Lauf
    `22fc8fb0…`). Die übrigen Abfragen sind wie im Commit.
  - Das Skript kopiert die Abfragen zu Beginn nach `build/e4x/abfragen/`; alle Schritte lesen diese
    Kopie. SHA-1 und Abweichung vom Commit stehen in `build/e4x/e4x-lauf.json`.
  - Zusatzmessung bei 10^4 Chargen: Ohne die Spalte `?derivation` (drei `EXISTS`) ist die Erklärung
    gleich schnell (0,64 s mit und ohne).
- **Schritte je Graph:**
  - regeln: Laden, R1, R2;
  - i8: Hilfsgraph bauen und einfügen, dann I8;
  - erklaerung: die Erklärungsabfrage je Zielcharge.

  Jeder Schritt ist ein eigener Prozess. i8 und erklaerung laden den Graphen und die Tripel aus
  R1–R2 neu aus einer Datei; der Speicherstand ist derselbe wie nach R2. Die Zeiten zählen ohne
  Laden.
- **Zeiten:** R1 und R2 laufen je einmal, die Zeit umfasst das Einfügen.
  - Lesende Abfragen (CONSTRUCT des Hilfsgraphen, I8, Erklärung) laufen bis zu dreimal, solange ein
    Lauf unter 10 s bleibt. Die Tabellen nennen den Median.
  - Zwischen den drei Läufen lag die Spanne im Median bei 2 %, höchstens bei 20 %.
  - „Hilfsgraph bauen“ ist das CONSTRUCT bis zum letzten Tripel; „einfügen“ ist Entdoppeln und
    `extend`.
- **Speicher:** größter RSS des Prozesses (`ru_maxrss`) wie die Spalte in E4, samt geladenem Graphen.
  Die je Sekunde gemessene `phys_footprint` des Prozessbaums lag in jedem Schritt darunter; sie steht
  im JSON.
- **?at in den Reihen Chargen und Wirkungen:** die Mitte der Gültigkeit der Wirkung mit dem mittleren
  Beginn, auf die Minute abgerundet. „Mittlerer Beginn“ heißt Median von `cspo:validFrom`, bei gerader
  Zahl die frühere der beiden mittleren Wirkungen. In den Reihen Tiefe und Topologie gilt der Wert aus
  `I8-helper-graph.rq` (13.09.2026, 12:00 MESZ).
- **Zielchargen** in den Reihen Chargen und Wirkungen:
  - exponiert: die erste Packungscharge (…-RCP, nach IRI), die R2 als exponiert ableitet und deren
    Rohkaffeecharge (…-GC) demselben Ereignis ausgesetzt ist;
  - nicht exponiert: die erste Packungscharge ohne `cspo:exposedTo`; gibt es keine, die erste andere
    Charge ohne.
- **Gegenprobe Topologie:** eine Breitensuche in Python über die N-Triples-Datei, ohne SPARQL. Sie
  liest den Graphen wie `I8-helper-graph.rq`:
  - betroffen ist ein Element, auf dem zu ?at eine Wirkung mit Typ gilt (validFrom ≤ ?at < validUntil;
    mit ?outageOnly true nur `cspo:Outage`);
  - frei ist eine Relation, wenn weder sie noch ihre beiden Knoten betroffen sind;
  - Ursprung ist ein Knoten ohne Zulauf im Netz.

  Sie gibt die erwarteten Senken und die Zahl der Tripel des Hilfsgraphen. Beides stimmte in allen 19
  Messungen (16 verschiedene Graphen) und in den 5 Läufen der Ausfallvariante.
- **Ausgaben:** `build/e4x/e4x-<reihe>.tsv` und `.jsonl`, `e4x-lauf.json` und `e4x-lauf.log`,
  Protokolle der Schritte in `build/e4x/protokolle/`. Graphen über 50 MB löscht das Skript nach der
  Messung; sie lassen sich Byte für Byte neu erzeugen.

## Befunde

1. **Was dominiert?** Auf den Chargengraphen dominiert R2. Es braucht 217 s bei 10^5 Chargen und
   229 s bei 4 000 Wirkungen und 10^4 Chargen.
   - Danach kommt die Erklärung: 5,2 s bei 10^5 Chargen, 18,6 s bei dichten Störungen.
   - I8 samt Hilfsgraph bleibt dort unter 0,1 s.
   - Auf großen Netzen dominiert bei I8 der Bau des Hilfsgraphen: 42,9 s bei 10^4 Relationen,
     53,7 s bei 10^5 Wirkungen im Graphen.
   - Die Abfrage I8 selbst dominiert nur bei vielen Ursprüngen und Senken: 23,5 s bei je 100.
2. **Hilfsgraph: Die Größe hängt an den Relationen, die Zeit auch an den Wirkungen.**
   - Größe: etwa 2,6–2,9 Tripel je Relation (353 bei 124 Relationen, 27 481 bei 10 417), unabhängig
     von den Chargen. Wirkungen nehmen nur Tripel weg (`h:freeNext`, `h:freeOrigin`): 2 720 Tripel
     ohne, 1 720 mit 1 000 betroffenen Elementen.
   - Zeit: Je Verdreifachung der Relationen wird der Bau 9- bis 13-mal so lang, wächst also etwa
     quadratisch (Mangel 4).
   - Außerdem wächst die Zeit linear mit allen Wirkungen im Graphen, auch den nicht gültigen: 0,35 s
     ohne, 5,8 s mit 10^4, 53,7 s mit 10^5 (Mangel 5). Gültige Wirkungen kosten ähnlich viel: 1,32 s
     mit 1 000 gültigen, 0,90 s mit 1 000 nicht gültigen.
   - Auf den Chargengraphen spielt das keine Rolle: 13 Relationen, höchstens 4 000 Wirkungen, 0,084 s.
3. **I8 selbst:**
   - Die Abfrage prüft je Paar aus Senke und Ursprung einen Pfad über `h:next+` und im
     `FILTER NOT EXISTS` Pfade von den freien Ursprüngen über `h:freeNext+`. Die Zahl der
     Pfadprüfungen wächst so mit Senken, Ursprüngen und freien Ursprüngen.
   - Mit je 1, 10, 30 und 100 Ursprüngen und Senken braucht sie < 0,001, 0,041, 0,66 und 23,5 s.
   - Mit den Relationen wächst sie fast linear: 0,006 s bei 124, 0,38 s bei 10 417 Relationen.
4. **Erklärung: Die Größe des Graphen zählt.**
   - Von 10^3 bis 10^4 Chargen wird die Zeit 12-mal so lang, von 10^4 bis 10^5 16-mal.
   - Eine nicht exponierte Charge kostet 19–36 % davon (ab 10^3 Chargen). Mit der vorigen Fassung
     waren es 72–83 % (Mangel 3).
   - Der Speicher steigt bei 10^5 Chargen von 5,7 GB (Laden, R1–R2) auf 6,1 GB (vorher 8,6 GB).
5. **Erklärung und Tiefe:**
   - Bis d = 32 spielt die Tiefe keine Rolle (≤ 8 ms).
   - Bei längeren Ketten wird die Zeit je Verdopplung 5- bis 8-mal so lang, wächst also etwa kubisch.
     Eine Kette der Tiefe 512 braucht 18,7 s.
   - Im Baum zählt die Zahl der Chargen, nicht die Tiefe: d = 12 mit 8 191 Chargen braucht 0,70 s,
     d = 16 mit 131 071 Chargen 19 s und 1,0 GB, für 13 bzw. 17 Zeilen. Die lineare Kette der Tiefe 16
     braucht 2 ms.
   - In den Graphen aus `generate_lots.py` ist die Genealogie zwei Schritte tief (Röstung, Verpackung).
6. **Viele Wirkungen machen die Erklärung lang:**
   - Bei einer Störung je Ausführung ist die gewählte Packung 28 Ereignissen ausgesetzt. Die Erklärung
     hat 91 Zeilen und braucht 18,6 s.
   - R2 wächst linear mit den Wirkungen: Je Zehnerstufe wird es rund zehnmal so lang.
   - Mit den Chargen wächst R2 wie in E4 quadratisch.

## Mängel in den Abfragen (1–3 behoben, 4–6 offen)

Die Messwerte unter 1–3 stammen aus dem ersten Lauf mit der vorigen Erklärungsabfrage.

1. **`explain-exposure.rq` liefert doppelte Zeilen.** Behoben am 23.11.2026 mit `SELECT DISTINCT`.
   - Die Abfrage hat kein `DISTINCT`. Die Zeilen `2 derivation` tragen nicht, aus welcher Zeile
     `1 exposure` sie stammen.
   - Erreicht ein Ereignis die Zielcharge über mehrere Paare aus Aktivität und Gut, steht jeder
     Ableitungsschritt je Paar einmal da, mit gleichen Werten in allen Spalten.
   - Gemessen (Reihe 2, 400 Wirkungen): K000000-RCP hat 9 Zeilen, davon 7 verschieden. Ereignis S00075
     trifft N_Bonded, wo Lagerung und Überlassung beide K000000-GC berühren; Röstung und Verpackung
     stehen darum je zweimal da.
   - Bei 4 000 Wirkungen sind es 101 Zeilen, davon 91 verschieden.
   - Abhilfe etwa: `SELECT DISTINCT`, oder die Aktivität der Exposition in den Zeilen `derivation`
     mitführen.
2. **`explain-exposure.rq` nennt Schritte hinter einem verworfenen ersten Schritt.** Behoben am
   23.11.2026: Jede Zeile verlangt jetzt einen Weg vom beteiligten Gut, der mit einem zählenden ersten
   Schritt beginnt (Test mit diesem Gegenbeispiel in `tests/test_indicators.py`).
   - Die Zeitprüfung in Zeile 40 gilt nur für den ersten Schritt (`?x = ?g1`). Spätere Schritte müssen
     nur auf irgendeinem Weg von `?g1` zum Ziel liegen.
   - Gegenbeispiel (kleiner Graph, Zusatzprüfung):
     - Ein exponierter Abschnitt befördert Charge G.
     - Aus G entsteht Y1 vor Beginn der Exposition (Schritt A) und Y2 danach (Schritt B).
     - Y1 und Y2 gehen in T ein (A2, B2).
   - R2 leitet G, Y2 und T als exponiert ab, Y1 nicht. Die Erklärung für T nennt trotzdem A2 (Y1 → T),
     ohne A: eine Ableitung aus einer nicht exponierten Charge.
   - Abhilfe etwa: Für Schritte mit `?x != ?g1` verlangen, dass `?x cspo:exposedTo ?event` gilt (von R2
     materialisiert).
3. **Der Aufwand von `explain-exposure.rq` hängt am Graphen, nicht an der Zielcharge.** Behoben am
   23.11.2026: Die Abfrage geht jetzt vom Ziel aus rückwärts (Genealogie ab `?target`, dann Gut,
   Aktivität, Wirkung). Ergebnis siehe Reihen 1–3.
   - Auch wenn `?target cspo:exposedTo ?event` leer ist, braucht die Abfrage bei 10^5 Chargen 6,3 s.
   - Oxigraph wertet die Muster ab Zeile 25 offenbar ohne die Bindung von `?target` aus und verbindet
     erst danach. Zusatzmessung bei 10^4 Chargen: Die Abfrage wurde für eine nicht exponierte Charge
     Muster für Muster aufgebaut. Jedes Muster kostete eigene Zeit, obwohl es keine Lösung gab:
     - Vereinigung über `executesLane`/`executesNode`: 0,03 s;
     - mit Zeitfilter: 0,08 s;
     - mit den Güter-Alternativen: 0,15 s;
     - mit `includesLot?`: 0,24 s;
     - mit dem `*`-Pfad zum Ziel: 0,45 s.
   - Die Pfade mit `?` und `*` lassen den Weg der Länge null zu. Ohne gebundenes Ende passen sie darum
     auf jeden Knoten des Graphen.
   - Folgen:
     - die Zeit je Aufruf wächst linear mit dem Graphen;
     - viel Speicher (8,6 GB bei 10^5 Chargen, 10,7 GB beim Baum mit 131 071 Chargen);
     - vermutlich auch das starke Wachstum mit Tiefe und Baumgröße (Reihe 3).
   - Das liegt mindestens so sehr am Auswerter wie an der Abfrage. Zu prüfen wäre eine Fassung, die
     vom Ziel ausgeht: Genealogie rückwärts ab `?target`, dann erst Aktivitäten und Wirkungen.
4. **Die Ursprungsprüfung in `I8-helper-graph.rq` wächst quadratisch.**
   - `BIND (NOT EXISTS { ?net cspo:hasLane ?l2 . ?l2 cspo:toNode ?a } AS ?isOrigin)` (Zeile 33) läuft
     je Relation und durchsucht dabei die Relationen des Netzes.
   - Zusatzmessung bei 3 079 Relationen: 3,3 s mit, 0,05 s ohne diese Zeile; mit umgekehrter Folge
     im `NOT EXISTS` 2,1 s.
   - Abhilfe etwa: die Knoten mit Zulauf einmal je Netz bestimmen (Unterabfrage mit `DISTINCT`) und
     anbinden.
5. **Die Wirkungsprüfung in `I8-helper-graph.rq` vergleicht jede Relation mit jeder Wirkung.**
   - Das erste `OPTIONAL` (Zeilen 26–31) bindet `?hit` frei und filtert erst danach mit
     `?hit IN (?l, ?a, ?b)`. So wird jede Relation mit jeder Wirkung des Graphen verglichen, auch mit
     den nicht gültigen (Reihe 4, Teilreihe nicht gültige Wirkungen).
   - Abhilfe etwa: drei Muster mit gebundenem Element (`?imp cspo:impactOn ?l` usw.), per `UNION`
     verbunden.
6. **Hinweis: eine Wirkung ohne Typ zählt im Hilfsgraphen nicht.**
   - `a ?impType` steht im Pflichtteil beider `OPTIONAL`, auch bei `?outageOnly false`; R2 verlangt
     keinen Typ.
   - Eine Wirkung ohne `rdf:type` würde R2 also exponieren, I8 aber übersehen.
   - In allen gemessenen Graphen haben die Wirkungen einen Typ.

## Grenzen

- **Ein Lauf je Punkt.** Wiederholt wurde nur im selben Prozess (Median aus bis zu drei Läufen).
  - In E4 streuten wiederholte Läufe bis Faktor 2. Hier gab dieselbe Datei (10^4 Chargen) in zwei
    Reihen 2,19 und 2,26 s für R2 (im ersten Lauf 2,92 und 2,18 s).
  - Beim ersten Lauf lief zu Beginn ein anderer Job mit; beim zweiten lag die Last bei 2,3–2,6.
- **Netz der Chargengraphen:** Es ist fest und klein (13 Relationen, eine hoch kritische Senke); für
  I8 zählt dort nur das Netz. Große Netze gibt es nur synthetisch (Reihe 4):
  - ein Netz je Graph, keine Netze mit gemeinsamen Knoten;
  - fest k = 10 und g = 3;
  - jede Senke hoch kritisch.
- **Erklärung:** je Größe für eine exponierte und eine nicht exponierte Charge. Andere Chargen können
  mehr Ereignisse und Zeilen haben (Reihe 2).
- **Ausfallvariante:** I8 lief in den Reihen 1 und 2 nur mit `?outageOnly false`, dem Wert in der
  Abfrage. Die Ausfallvariante lief nur als Gegenprobe in der Teilreihe betroffen.
- **Zusatzmessungen:** Die Zahlen unter Mängel 2–4 und die Prüfung der neuen Spalten stammen aus
  Einzelläufen außerhalb des Skripts, während der andere Job lief. Sie zeigen die Ursache, sind aber
  keine Messreihe.
- **Nur Oxigraph:** rdflib ist nicht gemessen.
