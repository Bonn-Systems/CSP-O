# OOPS! auf CSP-O (E5, Release 1.0.0, 16.12.2026)

Geprüft mit dem OOPS!-Webdienst (`https://oops.linkeddata.es/rest`, alle Pitfalls), zuerst am 13.11.2026,
wiederholt auf Release 1.0.0 am 16.12.2026. Eingereicht wurde jeweils RDF/XML ohne `owl:imports` (ROBOT
`remove --select imports`, `convert`):
- Kern, Ausrichtung und Resilienzmodul zusammen (2 724 Tripel in 1.0.0);
- jedes Datenraum-Modul einzeln: Referenz, Herkunft, Statistik, Gefährdung, Bewertung.

Alle fünf Datenraum-Module zusammen brachen am 13.11. im Dienst ab (502); einzeln liefen sie in unter
einer Sekunde.

## Befunde

Gezählt sind nur CSP-O-Begriffe (`https://w3id.org/csp-o#`), die im eingereichten Modul deklariert sind.
Ohne die Importe meldet OOPS! auch Begriffe aus BFO, IOF, SOSA, PROV und anderen Modulen (P04, P08 und
P11 für Begriffe, die nur verwendet, nicht definiert werden); die zählen hier nicht.

| Pitfall | Stufe | Kern + Resilienz: 1.0.0 (13.11.) | Datenraum-Module: 1.0.0 (13.11.) | Behandlung |
|---|---|---:|---:|---|
| P29 falsche transitive Relation | kritisch | 1 (1) (`locatedIn`) | – | gewollt: Anlage im Kreis liegt auch im Land; Kern sagt es in `skos:scopeNote` |
| P30 fehlende Äquivalenzen | wichtig | 3 Paare (3) | – | Fehlalarm: `Consignment` ⊑ `iof:Shipment`; `Commodity` ist eine Kategorie, `Goods` materiell; `Loading` ist eine Tätigkeit |
| P11 Domäne oder Wertebereich fehlt | wichtig | 38 (38) | 33 (33) | 44 sind Unterproperties (OOPS! erbt nicht); von den übrigen 27 fehlt 23 nur die Domäne, weil sie an mehreren Klassen stehen (`validFrom`, `accordingTo`, `confidence` …); die Shapes schränken sie je Klasse ein |
| P08 Annotationen fehlen | gering | 0 (149) | 0 (11) | erledigt: 11 Definitionen der Datenraum-Module am 13.11., 149 des Kerns am 17.11. ergänzt |
| P13 Inverse nicht deklariert | gering | 91 (86) | 49 (48) | gewollt: Abfragen nutzen inverse Pfade (`^p`), keine doppelten Aussagen; mehr als am 13.11. durch neue Properties (z. B. `recordTime`, `confirmedDerivedFrom`) |
| P04 unverbundene Elemente | gering | 0 (0) | 0 (0) | betrifft nur Begriffe aus IOF, BFO, SOSA, PROV oder anderen Modulen |
| P22 uneinheitliche Namen | gering | 1 (1) | 0 (0) | numerische BFO-IRIs neben CamelCase |
