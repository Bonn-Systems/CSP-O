# Regressionskorpus der Datenraum-Module (E2)

Stand 16.12.2026, Release 1.0.0.

**Frage:** Erkennt CSP-O die Fehler in den SHACL-Testdaten des CritSupPort-Datenraums, also in
Daten zu Referenzdaten, Herkunft, Statistik, Gefährdung und Bewertung?

**Vorgehen:** [`tests/test_fehlerdaten.py`](../tests/test_fehlerdaten.py), aufzurufen mit
`make fehlerdaten` (etwa 7 min).
- Der Korpus liegt in CSP-O-Begriffen in [`tests/fehlerkorpus/`](../tests/fehlerkorpus/), in zwei
  Teilen: `datenraum` (285 Fälle) und `aktivitaeten` (Herkunft von Aussagen, 26 Fälle). Je Fall
  ein Knoten mit genau einem eingebauten Fehler und die erwartete SHACL-Komponente.
- Geprüft wird mit allen Shapes, wie in `tools/check_shapes.py`, und mit den OWL-Prüfungen aus
  `tools/check_data.py`: funktionale Properties, Datentypen, Literale an Objekt-Properties und
  Disjunktheit, auch über Domäne und Wertebereich.
- Ein Fall gilt als erkannt, wenn CSP-O an ihm etwas meldet, das es an den gültigen Daten nicht
  auch meldet.
- Ein Fall, der nicht an sich selbst gemeldet wird, wird einzeln geprüft: die Helfer und nur
  dieser Fall. Was dann mehr gemeldet wird als bei den Helfern allein, zählt für den Fall („am
  Ziel“). Grund: Unter RDFS-Inferenz bekommt ein Ziel der falschen Art den Typ aus dem
  Wertebereich; gemeldet wird dann das Ziel, nicht der Fall.
- Je Fall in [`fehlerkorpus-e2.tsv`](fehlerkorpus-e2.tsv): Ergebnis, Ort der Meldung und, wo nötig,
  eine Begründung. Der Test schlägt fehl, wenn ein unerkannter Fall oder eine Meldung an einem
  gültigen Knoten keine Begründung hat.

**Was nicht im Korpus ist:** Die Testdaten des Datenraums haben 417 Fälle. Nicht übernommen sind
64 Fälle zu Szenarien (nicht Teil von Release 1.0.0) und 42, deren fehlerhafte Aussage oder Typ
in CSP-O kein Gegenstück hat:
- 16 Rollenzuweisungen als eigene Situation (in CSP-O die Knotenklasse);
- 11 Zeiträume als eigene Dinge (in CSP-O `cspo:validFrom`/`cspo:validUntil` an der Aussage);
- 6 zu `dul:defines` und `dul:hasRole`;
- 6 zur Richtung eines Stroms als eigene Angabe (in CSP-O `cspo:hasFlowRelation`) und zu
  Zwischenhalten (in CSP-O Relationen und Abschnitte);
- 3 zum Datentyp eines Einheitencodes (in CSP-O ist die Einheit eine IRI).

34 davon waren schon vor dem Release als „entfällt“ geführt. Von den übrigen 8 hatte die frühere
Prüfung 6 über die Übersetzung in CSP-O-Begriffe erkannt und 2 nicht; ohne Übersetzung gibt es die
fehlerhafte Aussage in CSP-O nicht mehr.

## Ergebnis

| | Fälle |
|---|---|
| erkannt | **298** (SHACL 177, OWL 21, beide 100; davon 23 am Ziel) |
| nur strengere Meldung: CSP-O meldet am Fall nur, was es auch an gültigen Daten meldet | 2 |
| in CSP-O richtig: der Fall ist in CSP-O kein Fehler | 9 |
| nicht erkannt | 2 |
| **Summe** | **311** |

**302 Fälle** sind auch in CSP-O Fehler. Davon erkennt CSP-O 298. Es ist ein Regressionstest,
keine unabhängige Bewertung: Die Shapes der Datenraum-Module wurden an genau diesen Fällen
nachgebessert. Der Teil `aktivitaeten` wird ganz erkannt (26 von 26).

**In CSP-O richtig, 9 Fälle:** 8 Werte als `xsd:decimal`, wo der Fall `xsd:double` erwartet, und
ein Störereignis in einer Anlage (`cspo:eventOccursIn` erlaubt Anlagen und Gebiete).

**Nur strengere Meldung, 2 Fälle:** zwei Indikatorwerte (`bad-iv-decimal-value`,
`bad-iv-indicator-not-indicator`). CSP-O meldet an ihnen nur die fehlende Einheit, die es auch an
gültigen Indikatorwerten meldet.

**Nicht erkannt, 2 Fälle:**
- `bad-code-scheme-not-scheme`: Klassifikation und Datenquelle sind beide Informationsentitäten
  und nicht disjunkt; unter RDFS-Inferenz fällt der falsche Typ nicht auf. Vorschlag: Disjunktheit
  der beiden erwägen.
- `bad-facility-not-located`: CSP-O meldet eine Anlage ohne Ort nur als Warnung
  (`shp:FacilityShape`, `sh:Warning`).

**Meldungen an gültigen Knoten, 18, alle begründet:**
- 12 fehlende Einheiten an Indikatorwerten: CSP-O verlangt für jede Mengenangabe eine Einheit, auch
  für dimensionslose Werte (`cspo:One`).
- 2 Untersuchungsnetze ohne Label: CSP-O verlangt ein Label.
- 4 an Helfern, die auf einen Fehlerfall zeigen, der bei der Prüfung der Helfer allein fehlt; kein
  Fehlalarm.

**Gegenüber dem Stand vor dem Release:** Bereinigt wurden 6 Fälle, deren fehlerhafte Aussage in
CSP-O kein Gegenstück hat (sie waren bereits als „entfällt“ geführt), und zwei Aussagen der
gültigen Daten mit `cspo:affects` an einem Hafen und einem Strom. `cspo:affects` verbindet in CSP-O
eine Konditionierung mit einem Gut; unter RDFS-Inferenz wurde der Hafen zum Gut und verletzte
`shp:MovableNotLocatedInShape`. Die Wirkung eines Ereignisses auf einen Ort beschreibt in CSP-O eine
`cspo:DisruptionImpact`.
