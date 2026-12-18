# CQ-Abdeckung im Vergleich mit IOF SCRO, FEDeRATED und EPCIS/CBV (E1)

Stand 24.11.2026.

**Frage:** Wie lassen sich die 15 Vergleichszellen in Tabelle e1 des Papers belegen? Dafür braucht es
für die fünf repräsentativen CQs gleiche Fakten, festgelegte Inferenz und Pflicht-Ausgabefelder sowie
für „teilweise“ eine konkrete Teilausgabe. Hinzu kommt eine Konfiguration SCRO + EPCIS mit
dokumentierten Korrespondenzen.

**Vorgehen** (Protokoll: [eval/e1/README.md](../eval/e1/README.md)):
- **Fakten:** Jede Konfiguration bekommt die Fakten des laufenden Beispiels, die ihr Vokabular
  ausdrücken kann (`eval/e1/<konfiguration>/data.ttl`); jedes andere Faktum ist mit den geprüften
  Termen begründet.
- **Abfragen:** Je CQ gibt es eine SPARQL-Abfrage oder die Begründung, warum keine möglich ist. Die
  Abfragen nutzen nur RDFS-Unterklassen und -Unterproperties des Vokabulars, als Property-Pfade.
- **Lauf:** Alles läuft in Oxigraph und rdflib. Bewertet wird gegen die Sollzeilen der CSP-O-Tests,
  für CQ6 und CQ13 auch in Varianten: ohne die Straßenrelation bzw. bei t = 12:00 und mit einer
  gemeldeten verspäteten Ankunft.
- **Seit 24.11.2026** stehen CQ4 und CQ13 doppelt: CQ4 ab dem Störereignis
  und ab gegebener exponierter Charge samt Expositionsbeginn; CQ13 je Status, unbestätigt und
  verspätet angekommen.
- **Gleiche Eingaben:** CSP-O bekommt bei CQ4 ab Charge dieselbe Eingabe wie die
  Vergleichskonfigurationen (Charge 4711 und Expositionsbeginn, eigene Abfrage ohne R2). Jede
  Teilantwort nennt ihren Grund (f fehlende Pflichtfelder, p Parameter von außen, r zusätzliche Zeilen (rows)
  in einer Abwandlung). Was den Vergleichsmodellen je Aufgabe fehlt und ein dokumentierter Grenzfall
  stehen in [eval/e1/README.md](../eval/e1/README.md), Abschnitte 5a und 5b.

```
.venv/bin/python -I tools/run_e1.py          # beim ersten Mal mit --laden; Ausgabe build/e1/
```

## Ergebnis

Gemessen am 24.11.2026 auf CSP-O-Commit `73df194` mit der Arbeitskopie (eigene CSP-O-Abfrage für CQ4 ab
Charge, Gründe der Teilantworten). Beide Engines lieferten in jeder Zelle dieselben Zeilen, CSP-O die
Sollzeilen. Die Noten sind dieselben wie im ersten Lauf des 24.11.; neu sind die Gründe.

| CQ | CSP-O | IOF SCRO | FEDeRATED | EPCIS/CBV | SCRO+EPCIS |
|---|:---:|:---:|:---:|:---:|:---:|
| CQ4 potenziell exponierte Chargen, ab Störereignis | ● | ◐ f p | – | ◐ f p | ◐ f p |
| CQ4 dieselbe Frage, ab gegebener Charge und Expositionsbeginn | ● | ● | – | ● | ● |
| CQ6 kritische Senken ohne unbetroffenen Weg | ● | – | – | – | – |
| CQ7 Übergänge mit genau einer Relation | ● | – | – | – | – |
| CQ13 überfällige Abschnitte zu t: unbestätigt | ● | ◐ f r | ◐ f r¹ | ◐ f r | ◐ f r |
| CQ13 überfällige Abschnitte zu t: verspätet angekommen | ● | – | – | – | – |
| CQ17 mögliche Erzeugungsstandorte | ●⁺ | ●² | – | ●³ | ● |

● alle Pflichtfelder und genau die Sollzeilen, ohne Parameter außerhalb der Frage · ◐ ein Teil der
Pflichtfelder oder Parameter von außen; die gelieferten Felder stimmen · – keine Formulierung möglich.
¹ nur mit einer Freitext-Konvention für Abfahrt und Ankunft · ² Ursprung als Ende der Genealogie,
weil IOF keine Klasse für Urproduktion hat · ³ für eine gegebene verpackte Charge (Parameter, den
`cq/kern/CQ17.rq` vorsieht) · ⁺ zusätzlich Evidenzstatus und Grundlage über R5 (nicht bewertet) ·
Gründe einer Teilantwort: f fehlende Pflichtfelder, p Parameter von außen, r zusätzliche Zeilen (rows) in
einer Abwandlung.

### Je Zelle

Chargen mit ihren letzten Ziffern; „Parameter“ heißt: von außen eingesetzt, nicht im Vokabular darstellbar.

**CQ4** (Pflichtfelder: Ereignis, exponierte Charge, abgeleitete Charge)
- **CSP-O ●:** Sperrung → 4711 → 0815 und 0815-P; das Röstmuster vom 08.09. und die Vergleichscharge
  0814 erscheinen nicht.
- **IOF SCRO ◐:** Mit Route `L_Bonded_Roastery` und Intervall 12.–15.09. als Parameter liefert SCRO
  4711 → 0815, 4711 → 0815-P (Leg3 auf der Route, Muster und 4710 ausgeschlossen). Es fehlt das
  Ereignis: Eine Wirkung auf eine Route mit Gültigkeit hat SCRO nicht.
- **FEDeRATED –:** Ein Ereignis ist mit Gütern nur über das ungerichtete `fedevt:involvesCargo`
  verbunden, eine Wirkung gibt es nicht. Auch ab einer bekannten Startcharge ist keine Genealogie
  ableitbar.
- **EPCIS/CBV ◐:** Ab Startcharge 4711 und Expositionsbeginn 12.09. 00:00 (beide Parameter) liefert
  EPCIS über Transformationsereignisse 0815 und 0815-P, ohne das Muster. Es fehlen das Ereignis und der
  Schritt Wirkung → Abschnitt → Startcharge: EPCIS hat keine Relation und keinen Verkehrsträger, und
  Bahn wie Straße haben dieselben Lesepunkte.
- **SCRO+EPCIS ◐:** wie SCRO, die Genealogie aus den EPCIS-Transformationen (gleiche Chargen-IRI, K1).
  Ereignis und Wirkung fehlen auch zusammen.

**CQ4 ab Charge** (gegeben: Charge 4711 und Beginn ihrer Exposition, 12.09. 00:00; Pflichtfeld: abgeleitete Charge)
- **CSP-O ●:** 0815 und 0815-P (`eval/e1/cspo/CQ04-charge.rq` mit derselben Eingabe wie die anderen: Charge
  4711 und Expositionsbeginn als `VALUES`, ohne R2); das Röstmuster erscheint nicht.
- **IOF SCRO ●:** 0815 und 0815-P über Herstellungsprozesse (`iof:hasInput` → `iof:hasOutput`); das Muster
  bleibt durch die Zeitprüfung des ersten Schritts außen vor.
- **FEDeRATED –:** keine gerichtete Genealogie (`fedevt:involvesCargo` ist ungerichtet).
- **EPCIS/CBV ●:** dieselbe Abfrage wie bei CQ4 ab Ereignis; Startcharge und Expositionsbeginn sind jetzt
  Parameter der Frage.
- **SCRO+EPCIS ●:** Charge als `iof:Lot`, Genealogie über die EPCIS-Transformationen (K1).
- **Was die Zeile zeigt:** Ist die exponierte Charge samt Zeitpunkt bekannt, beantworten SCRO, EPCIS und
  beide zusammen die Frage. Den Weg dorthin, vom Störereignis über die Wirkung mit Gültigkeit und den
  Abschnitt auf der betroffenen Relation zur Charge und zum Beginn ihrer Exposition, liefert nur CSP-O.
  Ohne den Zeitpunkt meldete auch die Genealogie ab 4711 das Röstmuster (Gegenprobe in
  `eval/e1/README.md`, Abschnitt 8).

**CQ6** (Netz, Senke; t = 13.09. 12:00)
- **CSP-O ●:** am 13.09. keine Senke, weil die Straße NRW erreichbar hält; ohne die Straße NRW (I8).
- **IOF SCRO –:** Routen haben kein Von/Nach und kein Netz (Anfang und Ende nur an einem ausgeführten
  Abschnitt, die Straßenrelation hat keinen); keine Wirkung, keine Einstufung.
- **FEDeRATED –:** Infrastrukturabschnitte ohne Von/Nach, keine Wirkung, keine Einstufung.
- **EPCIS/CBV –:** keine Knoten, Relationen, Wirkungen oder Einstufungen.
- **SCRO+EPCIS –:** auch zusammen nicht; die Korrespondenzen erzeugen kein Netz.

**CQ7** (Netz, Übergang, Von-/Nach-Stufe, Zahl der Relationen)
- **CSP-O ●:** sieben Übergänge: Kaffee CT01, CT02, CT03, CT11, CT16; Banane BT04, BT05.
- **IOF SCRO –:** keine Stufen und Übergänge; `iof:SupplyChainPlanSpecification` hat keine
  Stufenstruktur.
- **FEDeRATED –:** keine Stufen und Übergänge (`fedloc:Corridor` ist ein Infrastrukturkorridor).
- **EPCIS/CBV –:** Geschäftsschritte ordnen Ereignisse ein, sie sind keine Stufen eines Musters.
- **SCRO+EPCIS –:** auch zusammen nicht.

**CQ13 unbestätigt** (Abschnitt, Relation, Abfahrt, Fälligkeit, Ankunft, Status; t = 19.09. 18:00). In der
Abwandlung „spät angekommen“ liefern alle, CSP-O eingeschlossen, keine Zeile.
- **CSP-O ●:** LegB88_2 auf LB_CTB_Koeln: Abfahrt 05:10, fällig 15:10, ohne Ankunft, überfällig. Bei
  t = 12:00 nichts.
- **IOF SCRO ◐:** LegB88_2, LB_CTB_Koeln, Abfahrt 05:10, keine Ankunft bis t. Es fehlen Fälligkeit und
  Status, weil SCRO keine Regellaufzeit einer Route hat; Erfassungszeiten fehlen ebenfalls. Bei t = 12:00
  meldet SCRO denselben Abschnitt, den CSP-O noch nicht meldet.
- **FEDeRATED ◐:** Abfahrtsereignis an CTB um 05:10 mit Charge 088, ohne Ankunft bis t. Es fehlen
  Abschnitt, Relation, Fälligkeit und Erfassungszeit. Abfahrt und Ankunft sind nur über die freie
  Ortsrolle unterscheidbar (FEDeRATED 0.3.0 hat keinen Ereignistyp). Bei t = 12:00 dieselbe Zeile.
- **EPCIS/CBV ◐:** Abfahrtsmeldung `EvtB88Departing` (Charge 088, CTB, 05:10) ohne bis t erfasste
  Ankunftsmeldung; die Erfassungszeit ist berücksichtigt. Es fehlen Abschnitt, Relation und Fälligkeit.
  Bei t = 12:00 dieselbe Zeile.
- **SCRO+EPCIS ◐:** LegB88_2 auf LB_CTB_Koeln mit bis t erfasster Abfahrtsmeldung (05:10), ohne
  Ankunft. Es fehlt die Fälligkeit, weil keine der beiden Ressourcen eine Regellaufzeit hat. Bei
  t = 12:00 dieselbe Zeile.

**CQ13 verspätet angekommen** (dieselben Felder; Abwandlung: LegB88_2 kommt um 16:10 an, eine Stunde nach
der Fälligkeit, gemeldet um 16:15)
- **CSP-O ●:** im Grundfall und bei t = 12:00 keine Zeile; in der Abwandlung LegB88_2, fällig 15:10,
  angekommen 16:10, verspätet angekommen. Leg1 (Ankunft vor der Fälligkeit) erscheint nie.
- **IOF SCRO, FEDeRATED, EPCIS/CBV, SCRO+EPCIS –:** Ankünfte sind darstellbar, eine Fälligkeit nicht,
  weil keine Konfiguration eine Regellaufzeit hat (F22). Eine Abfrage nach angekommenen Abschnitten
  meldete auch Leg1 und trennte es nicht vom verspäteten Abschnitt. Die Teilantworten zu „unbestätigt“
  finden LegB88_2 in der Abwandlung nicht mehr.

**CQ17** (verpackte Charge, Erzeugungsstandort)
- **CSP-O ●:** 0815-P aus FarmBV über 4711; zusätzlich als belegt gekennzeichnet (R5).
- **IOF SCRO ●:** 0815-P ← Verpackung ← 0815 ← Röstung ← 4711 ← Ernte am FarmBV. IOF hat keine Klasse
  für Urproduktion; Ursprung ist darum das Ende der Genealogie, auf dem Beispiel dasselbe. „Belegt“ ist
  nicht ausdrückbar.
- **FEDeRATED –:** Darstellbar ist nur die Ernte von 4711 am FarmBV (Akteur in der Rolle Producer). Von
  0815-P führt kein gerichteter Weg dorthin.
- **EPCIS/CBV ●:** Für die gegebene Packung 0815-P geht es über Transformationsereignisse zurück bis zur
  Inbetriebnahme von 4711 am FarmBV (`commissioning`, laut CBV auch für Ernte). Verpackte Chargen kann
  EPCIS nicht selbst erkennen, CBV hat keinen Schritt für Verpacken in Verbrauchereinheiten. „Belegt“
  ist nicht ausdrückbar.
- **SCRO+EPCIS ●:** wie EPCIS, aber ohne Parameter: Verpackte Chargen erkennt die Abfrage über die
  `transformationID`, die zugleich ein `iof:PackagingProcess` ist (K3).

## Befunde

1. **CQ6 und CQ7 beantwortet keine Vergleichskonfiguration, auch nicht SCRO + EPCIS.** Es fehlen:
   - das Netz mit Relationen samt Von und Nach, auch für eine nicht befahrene Ausweichrelation;
   - die zeitlich gültige Wirkung auf Knoten und Relationen;
   - die Einstufung kritischer Senken;
   - Muster mit Stufenübergängen.
2. **CQ4:** Die Genealogie vorwärts mit Zeitprüfung erreichen SCRO, EPCIS und beide zusammen, nicht
   FEDeRATED. Ab gegebener Charge und Expositionsbeginn beantworten sie CQ4 ganz (●); ab dem
   Störereignis nur teilweise.
   - Die Wirkung selbst (Ereignis, Element, Gültigkeit) fehlt überall.
   - SCRO kommt einen Schritt weiter als EPCIS: Ist die Route samt Intervall bekannt, findet es den
     Abschnitt und die Startcharge.
   - EPCIS braucht die Startcharge von außen.
3. **CQ13:** EPCIS liefert die Datensätze samt Erfassungszeit, SCRO Abschnitt und Relation.
   - Die Regellaufzeit und damit die Fälligkeit fehlt überall.
   - Die Teilantworten melden daher „ohne Ankunft bis t“. Das ist eine Obermenge der unbestätigten
     Abschnitte (Variante t = 12:00), aber nicht der überfälligen: Einen gemeldet verspätet
     angekommenen Abschnitt finden sie nicht (Abwandlung „spät angekommen“). Für den Status
     „verspätet angekommen“ gibt es in keiner Konfiguration eine Formulierung.
4. **CQ17:** beantwortbar mit SCRO, mit EPCIS für eine gegebene Charge und mit beiden zusammen. Nur
   CSP-O kann zusätzlich belegte von bloß möglicher Herkunft trennen.
5. **Die Kombination SCRO + EPCIS** verbessert CQ13 (Abschnitt und Relation zur Meldung) und CQ17 (ohne
   Parameter). Keinen der fehlenden Begriffe ersetzt sie.

**Für Tabelle e1 im Paper** (CSP-O, SCRO, FEDeRATED, EPCIS, SCRO+EPCIS):
- CQ4 ab Ereignis: ● ◐fp – ◐fp ◐fp
- CQ4 ab Charge und Zeitpunkt (dieselbe Eingabe für alle): ● ● – ● ●
- CQ6: ● – – – –
- CQ7: ● – – – –
- CQ13 unbestätigt: ● ◐fr ◐fr ◐fr ◐fr
- CQ13 verspätet angekommen: ● – – – –
- CQ17: ●⁺ ● – ● ● (⁺ Evidenzstatus und Grundlage über R5)

Konkrete Teilausgabe für den Text: Bei CQ4 liefert EPCIS 0815 und 0815-P nur ab der gegebenen
Startcharge 4711. Keine Vergleichskonfiguration stellt die zeitlich gültige Wirkung dar, die diese
Startcharge auswählt.

## Grenzen

- **Ein Fall:** Ein einziger, fiktiver Fall mit wenigen Dutzend Fakten. Varianten gibt es nur für CQ6
  und CQ13; den Status „verspätet angekommen“ gibt es nur in der Abwandlung.
- **Bewertung von der CSP-O-Seite:** Übersetzungen, Abfragen und Bewertungskriterien sind auf der
  Seite entstanden, die CSP-O entwickelt. Am stärksten hängen davon ab:
  - die Kriterien für ◐;
  - die Grenzfälle: Sperrung als `iof:Event` ohne Wirkung, Ursprung als Ende der Genealogie (SCRO);
    Charge als Parameter der Frage (EPCIS); Freitext-Ortsrollen (FEDeRATED); Korrespondenz K3.
- **CSP-förmige Fakten:** Die Fakten sind in CSP-O-Begriffen geschnitten. Ausdrückbarkeit ist an der
  Bedeutung der Terme gemessen, nicht an dem, was sich mit generischen Termen oder Freitext irgendwie
  kodieren ließe.
- **FEDeRATED in Entwicklung:** FEDeRATED 0.3.0 hat den Status „under development“; ein Ereignistyp ist
  als TODO angekündigt. Die Bewertung gilt für 0.3.0.

## Nebenbefunde zu CSP-O

- **`cq/kern/CQ06.rq`** prüft nur eine Stufe (so dokumentiert) und liefert ohne die Straße keine Zeile;
  CQ6 beantwortet erst I8, das E1 deshalb nimmt. Die Testvariante in `tests/test_cq_kern.py` würde
  den Unterschied nicht bemerken.
- **`cq/kern/CQ04.rq`** prüft die Zeit je Charge, nicht je Paar aus Quelle und Charge. Ist eine Charge
  auf anderem Weg exponiert, erscheint sie auch als Ableitung einer Quelle, aus der sie vor deren
  Exposition entstand (geprüft mit einem gedachten Zusatz, nicht in den Beispielen). Einzelheiten:
  [eval/e1/README.md](../eval/e1/README.md), Abschnitt 10. Behoben am 23.11.2026, ebenso in
  `indicators/explain-exposure.rq`; der Zusatz ist jetzt eine Abwandlung im Test.
- **Mappings:** Alle 23 FEDeRATED- und 16 EPCIS/CBV-Ziele der SSSOM-Mappings sind in FEDeRATED 0.3.0
  bzw. EPCIS/CBV 2.0 deklariert, wie das Paper sagt.
