# Competency Questions

CSP-O 1.0.0.

Zwei Sätze von Abfragen, beide in Oxigraph und rdflib geprüft:

- **Die 20 CQs des Papers** (Ausführungs-, Netz- und Musterebene): [`kern/CQ01.rq`](kern/) bis
  `kern/CQ20.rq`. Je CQ Fakten, zugelassene Ableitungen, Sollantwort und Negativfall in
  [`kern/README.md`](kern/README.md). Test: [`../tests/test_cq_kern.py`](../tests/test_cq_kern.py)
  auf den Beispielen samt Regeln R1, R2 und R5, mit von Hand hergeleiteten Zeilen, Abwandlungen der
  Daten und einem Negativfall je CQ. CQ7, CQ8, CQ9 und CQ13 sind die Indikatoren I1, I2, I3 und I7.
- **Die Datenraum-CQs** (Stromebene und Bewertung): aggregierte Güterströme, Abhängigkeiten,
  Kritikalität, Exposition und Herkunft von Aussagen, wie sie ein Datenraum aus amtlicher
  Statistik und Modellschätzungen füllt. Dateien `<ID>-<Datenraum-ID>.rq`; legt eine ID mehrere
  Fragen des Datenraums zusammen, hat sie mehrere Dateien (V3 mit `V3-D3.rq` und `V3-D4.rq`).
  Test: [`../tests/test_cq.py`](../tests/test_cq.py) auf den Fällen A (Hamburg, Hafensperrung) und
  B (Rhein, Niedrigwasser) in [`../tests/faelle/`](../tests/faelle/): Die Regeln in
  [`../rules/`](../rules/) leiten ab, dann gibt jede Abfrage mit ihren Parametern die Zeilen in
  [`../tests/faelle/erwartet.json`](../tests/faelle/erwartet.json), als Multimenge, Zahlen bis auf
  10⁻⁶ relativ. Die Fälle beruhen auf erfundenen Daten.
- **Brücken-CQs** (★) verbinden Ausführungs- und Stromebene: X8 und der Teil von L2 zu
  Störungswirkungen. Sie prüft `tests/test_cq.py` auf den Beispielen samt
  [`../tests/cq-bruecke.ttl`](../tests/cq-bruecke.ttl), mit von Hand hergeleiteten Zeilen.

**Grundlage eines Stroms:** Ob ein Strom amtlich oder modelliert ist, nehmen die Abfragen aus der
Art der Methode: `cspo:StatisticalSurvey` für amtlich, `cspo:EstimationModel` für Modell.
`cspo:flowBasis` sagt dasselbe; die Shape `shp:StatisticalFlowShape` verlangt, dass beide passen.

## Datenraum- und Brücken-CQs

| ID | Competency question | Datei | Bezug zu den CQs des Papers |
|---|---|---|---|
| X1 | Which goods, nodes and flows are exposed to hazard situation ⟨H⟩, and how strongly? | `X1-R2` | CQ1 (`kern/CQ01`) |
| X2 | Which hazard events affect country ⟨X⟩ in year ⟨T⟩, and how high is its event risk? | `X2-R1` | – |
| X8 ★ | Which aggregated flows between regions run through an affected terminal or lane, and which downstream regions receive them? | `X8` | CQ1 |
| V2 | Over which modes does the supply of ⟨G⟩ reach ⟨R⟩, and what share does the dominant mode carry? | `V2-N5` | CQ8 (`kern/CQ08` = I2) |
| V3 | How import-dependent is ⟨G⟩, from which countries with which share; which dependencies rest on (almost) a single source? | `V3-D3`, `V3-D4` | CQ9 (`kern/CQ09` = I3) |
| V5 | How high is the import-weighted origin risk of ⟨G⟩, and which country contributes most? | `V5-R3` | – |
| F1 | Which flows begin or end in ⟨R⟩ in ⟨T⟩, with which quantity per mode and goods category? | `F1-N1` | – |
| F2 | From which origin countries do goods reach node ⟨n⟩, with which share per country? | `F2-N3` | – |
| F3 | Which downstream regions depend on distribution from ⟨R⟩, for which goods categories? | `F3-N4` | – |
| F4 | On what does the supply of ⟨S⟩ depend (goods, origins, inputs), and of which type and strength is each dependency? | `F4-D1` | – |
| F5 | Which inputs does ⟨G⟩ require (direct input coefficient), and which downstream goods are affected if ⟨G⟩ fails? | `F5-D2` | – |
| F6 | Through which classification bridge is ⟨G⟩ linked to codes of other classifications, and with which confidence? | `F6-D6` | – |
| C1 | How critical is ⟨G⟩ for ⟨R⟩ in ⟨T⟩, broken down by the four dimensions? | `C1-K1` | – |
| C2 | By which method and on which data basis was a criticality assessment made, and is it reproducible or set by a person? | `C2-K2` | – |
| C3 | Which goods are critical according to a normative list (BfArM, EMA, WHO), and where does that differ from the data-based assessment? | `C3-K3` | – |
| C4 | Which critical substances does ⟨S⟩ demand without the option to defer? | `C4-D5` | – |
| O2 | Where does a disruption hit twice: non-deferrable demand together with supply through a single mode or from a risky origin? | `O2-R5` | – |
| L1 | Which values were set, corrected, annotated or suppressed by hand, by whom, when and why? | `L1-P2` | – |
| L2 ★ | Which statements rest on heuristics, model estimates or estimated or assumed disruption impacts, and on which inputs? | `L2-P3` | – |

Die Indikatoren in [`../indicators/`](../indicators/) beantworten einen Teil mancher Fragen, sind aber
keine CQ-Abfragen.

**Grenzen:** X2 nur für Ereignisse direkt im Land (Knoten und Regionen fragt X1); L2 nennt die
Grundlagen einer Aussage, aber noch nicht die Bewertungen, die davon abhängen. X8 verbindet die
Ebenen direkt über die Relation oder den Knoten eines Stroms und, als Kandidat, über den Ort eines
betroffenen Terminals oder die Orte an den Enden einer betroffenen Relation.
