# E4 wiederholt: Median und Spannweite der Ausführungsschritte

Stand 24.11.2026.

**Frage:** Wie groß sind Median und Spannweite der wichtigsten Zeiten, wenn einzelne Läufe bis Faktor
zwei streuen? Und was kosten auf dem produktiv nutzbaren Ausführungspfad die Vorbedingungen der
Erklärung und R5 samt Aktualisierung?

**Vorgehen:** [`tools/measure_e4_repeat.py`](../tools/measure_e4_repeat.py), `make skalierung-wiederholt`.
- **Graphen:** `tools/generate_lots.py` mit 10^4 und 10^5 Chargen, Seed 1. Das sind dieselben Graphen wie
  in Tabelle e4 des Papers: 872 930 bzw. 8 722 827 Tripel.
- **Läufe:** je Größe fünf, jeder in einem eigenen Prozess mit frischem Oxigraph-Speicher im
  Arbeitsspeicher. Folge wie im Betrieb:
  1. Laden.
  2. R1 und R2, ihre Tripel in den Speicher. Das ist die Vorbedingung der Erklärung: Sie erklärt nur,
     was R2 als `cspo:exposedTo` abgeleitet hat.
  3. R5. Die erzeugten Graphen erklären keine Eingänge für vollständig. Vorher bekommt darum jede
     Transformation mit Endzeit `cspo:inputsComplete true`, ohne dass das in die Zeit eingeht; R5 prüft
     dann jedes Paar aus Ein- und Ausgabe (ungünstiger Fall).
  4. `explain-exposure.rq` für eine exponierte und eine nicht exponierte Packungscharge, gewählt wie in
     `tools/measure_e4_extra.py`.
- **Aktualisierung:** R2 und R5 werden aus dem jeweiligen Datenstand neu abgeleitet, nicht
  fortgeschrieben. Eine Aktualisierung nach einer Nachmeldung kostet also einen ganzen Lauf von R2 bzw.
  R5. Was dabei herauskommt, prüft `tests/test_datenstaende.py`.

**Rechner:** Apple M5 Pro (48 GB), Python 3.13, pyoxigraph 0.5.12, CSP-O-Commit `73df194` mit der
Arbeitskopie (Abfragen unverändert gegenüber dem Commit). Lauf am 24.11.2026, 10:08–10:30 Uhr. Daneben
liefen zeitweise LaTeX-Läufe und kleine Tests, je ein Kern, und ab etwa 10:24 Uhr eine fremde
Validierung mit acht Prozessen (andere Sitzung auf demselben Rechner). Der langsamste R2-Lauf (fünfter
Lauf bei 10^5, 256 s) fiel in diese Zeit.

## Ergebnis

Median (kleinster–größter Wert) aus fünf Läufen, Sekunden:

| Chargen | Tripel | Laden | R1 + R2 | R5 | Erklärung, exponiert | Erklärung, nicht exponiert |
|---:|---:|---:|---:|---:|---:|---:|
| 10^4 | 872 930 | 0,72 (0,70–0,78) | 2,2 (2,2–2,2) | 0,056 (0,055–0,076) | 0,32 (0,32–0,34) | 0,099 (0,097–0,103) |
| 10^5 | 8 722 827 | 9,9 (9,4–11,1) | 214 (214–256) | 0,69 (0,66–1,05) | 5,2 (5,1–6,2) | 1,0 (0,97–1,13) |

- **R2 dominiert.** R1 braucht unter 1 ms, R5 unter 1,1 s bei 60 000 bestätigten Paaren (10^5).
- **Streuung:** Vier der fünf R2-Läufe bei 10^5 lagen zwischen 214 und 217 s, einer bei 256 s.
  Bei 10^4 schwankt R2 um weniger als 2 %. Die früher beobachtete Streuung bis Faktor zwei fiel in
  Messungen, neben denen andere Läufe parallel rechneten (Notiz zur Messung vom 17.11.).
- **Vergleich mit Tabelle e4** (Apple M1 Pro, je ein Lauf): R1–R2 bei 10^5 dort 235 s, hier im Median
  214 s.
- **Speicher:** größter Prozessbaum je Lauf 3,6–4,6 GB bei 10^5.

Rohdaten: `build/e4r/e4r.json` (alle Läufe), `build/e4r/e4r.tsv`.
