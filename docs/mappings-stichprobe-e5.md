# Stichprobe der SSSOM-Mappings (E5)

Stand 17.12.2026. Die Bewertung unten (23.11.2026) beruht auf Labels, Kommentaren und den Kategorien
der Zielvokabulare; eine zweite Person hat sie am 17.12.2026 fachlich bestätigt. Die Korrekturen sind
in `csp-o-mappings.sssom.tsv` übernommen.

**Frage:** Stimmen Richtung und Stärke der 112 Mappings in `csp-o-mappings.sssom.tsv`? E5 prüft das
an einer kleinen, fachlich geprüften Stichprobe.

**Ziehung:** Je Zielvokabular (CCO, FEDeRATED, GS1 CBV, EPCIS, schema.org, W3C/DCMI) und Prädikat
mindestens ein Mapping, aufgefüllt auf 24, zufällig mit Seed 20261123 (Skript unten). Richtung heißt
bei `broadMatch`/`narrowMatch`: Ist das Objekt wirklich weiter bzw. enger als der CSP-O-Begriff?
Stärke heißt: Passt `exactMatch`/`closeMatch`/`relatedMatch`, gemessen an Bedeutung **und** Kategorie
(das Paper sagt, die Prädikate kodieren kategoriale Unterschiede, etwa Aktivität vs. Ereignisbericht).

| # | Subjekt | Prädikat | Objekt | Richtung | Stärke | Vorschlag |
|---:|---|---|---|---|---|---|
| 1 | cspo:RetailSale | closeMatch | cbv:BizStep-retail_selling | – | fraglich | Aktivität vs. Geschäftsschritt (Konzept, das Ereignisse klassifiziert); `relatedMatch` wäre konsequenter |
| 2 | cspo:PrimaryProduction | relatedMatch | cbv:BizStep-commissioning | – | passt | – |
| 3 | cspo:IntermodalLoadingUnit | broadMatch | cco:ont00000020 (Container) | passt | fraglich | Ladeeinheiten umfassen Wechselbrücken und Sattelauflieger; ob CCO-Container sie einschließt, prüfen |
| 4 | cspo:Advisory | closeMatch | cco:ont00002011 (Warning Message) | – | passt | – |
| 5 | cspo:Aircraft | exactMatch | cco:ont00001043 (Aircraft) | – | passt | beide BFO-basiert, gleiche Kategorie |
| 6 | cspo:Document | narrowMatch | cco:ont00002039 (Document Content Entity) | passt | passt | – |
| 7 | cspo:occursAtFacility | relatedMatch | cco:ont00001918 (occurs at) | – | passt | – |
| 8 | cspo:EventRecord | narrowMatch | epcis:EPCISEvent | passt | passt | – |
| 9 | cspo:ConsolidationActivity | relatedMatch | epcis:AggregationEvent | – | passt | Aktivität vs. Bericht darüber |
| 10 | cspo:lei | broadMatch | fed-lp:legalPersonIdentifier | passt | passt | – |
| 11 | cspo:Terminal | closeMatch | fed-loc:Terminal | – | passt | – |
| 12 | cspo:Pallet | exactMatch | fed-dt:Pallet | – | fraglich | FEDeRATED modelliert digitale Zwillinge; Kategorie verschieden, `closeMatch` wie bei Nr. 23 |
| 13 | cspo:RoadVehicle | narrowMatch | fed-dt:Truck | passt | passt | – |
| 14 | cspo:DeconsolidationActivity | relatedMatch | fed-lr:PlaceOfStripping | – | passt | Aktivität vs. Ortsrolle |
| 15 | cspo:iataCode | broadMatch | schema:iataCode | passt | passt | – |
| 16 | cspo:AdministrativeRegion | closeMatch | schema:AdministrativeArea | – | passt | – |
| 17 | cspo:SocialPost | exactMatch | schema:SocialMediaPosting | – | fraglich | Informationsentität (BFO) vs. CreativeWork; `closeMatch` |
| 18 | cspo:PopulatedPlace | narrowMatch | schema:City | passt | passt | – |
| 19 | cspo:AssessmentMethod | broadMatch | prov:Plan | passt | passt | – |
| 20 | cspo:code | closeMatch | skos:notation | – | passt | – |
| 21 | cspo:NodeStateRecord | relatedMatch | sosa:Observation | – | passt | – |
| 22 | cspo:FlowMethod | broadMatch | prov:Plan | passt | passt | – |
| 23 | iof:FreightContainer | closeMatch | fed-dt:Container | – | passt | – |
| 24 | cspo:CustomsWarehouse | broadMatch | cco:ont00000375 (Warehouse) | passt | passt | – |

**Ergebnis:** Bei allen zehn `broadMatch`/`narrowMatch` der Stichprobe stimmt die
Richtung. Bei 20 von 24 passt die Stärke; bei vier ist sie fraglich: zwei `exactMatch` über
Kategoriegrenzen (Nr. 12, 17, besser `closeMatch`), ein `closeMatch` zwischen Aktivität und
CBV-Geschäftsschritt (Nr. 1, besser `relatedMatch`) und ein `broadMatch`, dessen Zielbegriff zu prüfen
ist (Nr. 3). Übernommen in 1.0.0: Nr. 1 ist jetzt `relatedMatch`, Nr. 12 und 17 sind `closeMatch`;
Nr. 3 bleibt `broadMatch`.

**Angleichung außerhalb der Stichprobe:** Die Begründungen zu Nr. 1 und 12 gelten für ganze Gruppen.
Deshalb sind auch die sieben übrigen Aktivitäten, die mit `closeMatch` auf einen CBV-Geschäftsschritt
zeigten (Transport, Beladen, Entladen, Lagerung, Konsolidierung, Dekonsolidierung, Kontrolle), jetzt
`relatedMatch`, und `cspo:ULD` ist wie die Palette `closeMatch` zu `fed-dt:ULD`. Diese acht Mappings
gehörten nicht zur Stichprobe; die Kommentarspalte der SSSOM-Datei kennzeichnet sie.

**Ziehung nachrechnen:** Die Ziehung lief vor den Korrekturen; das Skript setzt die elf geänderten
Mappings deshalb auf ihr altes Prädikat zurück, sonst ändern sich die Gruppen.
```
python3 - <<'EOF'
import csv, random
from collections import defaultdict
rows = list(csv.DictReader((l for l in open("csp-o-mappings.sssom.tsv") if not l.startswith("#")), delimiter="\t"))
vorher = {(s, "cbv:BizStep-" + b): "skos:closeMatch" for s, b in [
    ("cspo:RetailSale", "retail_selling"), ("cspo:TransportActivity", "transporting"),
    ("cspo:Loading", "loading"), ("cspo:Unloading", "unloading"), ("cspo:StorageActivity", "storing"),
    ("cspo:ConsolidationActivity", "packing"), ("cspo:DeconsolidationActivity", "unpacking"),
    ("cspo:Inspection", "inspecting")]}
vorher.update({("cspo:Pallet", "fed-dt:Pallet"): "skos:exactMatch", ("cspo:ULD", "fed-dt:ULD"): "skos:exactMatch",
               ("cspo:SocialPost", "schema:SocialMediaPosting"): "skos:exactMatch"})
for r in rows: r["predicate_id"] = vorher.get((r["subject_id"], r["object_id"]), r["predicate_id"])
groups = defaultdict(list)
for r in rows:
    t = r["object_id"].split(":")[0]
    t = "fed" if t.startswith("fed") else ("w3c" if t in ("prov", "sosa", "skos", "dcat", "dcterms") else t)
    groups[(t, r["predicate_id"])].append(r)
rnd = random.Random(20261123)
sample = [rnd.choice(groups[k]) for k in sorted(groups)]
rest = [r for r in rows if r not in sample]; rnd.shuffle(rest)
while len(sample) < 24: sample.append(rest.pop())
for r in sample: print(r["subject_id"], r["predicate_id"], r["object_id"])
EOF
```
