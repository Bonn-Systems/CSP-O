#!/usr/bin/env bash
# CSP-O 1.0.0 – Imports erzeugen, Profil prüfen, klassifizieren, SHACL validieren.
# Voraussetzungen: Java 11+, ROBOT (robot.jar), Python 3 mit rdflib und pyshacl.
set -euo pipefail
ROBOT="java -Xmx3g -jar ${ROBOT_JAR:-robot.jar}"

# 1) Imports (nur bei Aktualisierung nötig) ------------------------------
#    BFO 2020, Release 2024-01-29, Variante "temporalized relations"
#    (versionIRI http://purl.obolibrary.org/obo/bfo/2020/bfo.owl = von IOF importiert)
if [ "${REBUILD_IMPORTS:-0}" = "1" ]; then
  curl -sSL -o bfo.zip https://codeload.github.com/BFO-ontology/BFO-2020/zip/refs/tags/release-2024-01-29
  unzip -q -o bfo.zip
  cp "BFO-2020-release-2024-01-29/src/owl/profiles/temporal extensions/temporalized relations/owl/bfo-temporalized-relations.owl" imports/bfo-2020.owl
  #  IOF Core + Supply Chain (Release 202603, Tag Release_202603), BOT-Modul für die von CSP-O
  #  genutzten Terme; fester Tag statt master, damit der Build das Modul reproduzierbar erzeugt
  curl -sSL -o iof.zip https://codeload.github.com/iofoundry/ontology/zip/refs/tags/Release_202603
  unzip -q -o iof.zip
  (cd ontology-Release_202603 && $ROBOT merge --catalog supplychain/catalog-v001.xml \
      --input supplychain/SupplyChain.rdf --output ../iof-merged.owl)
  $ROBOT --prefix "dcterms: http://purl.org/dc/terms/" \
    extract --input iof-merged.owl --method BOT --term-file imports/iof-seeds.txt \
    remove --base-iri "http://purl.obolibrary.org/obo/BFO_" --axioms internal --preserve-structure false \
    annotate --ontology-iri "https://w3id.org/csp-o/imports/iof-import.owl" \
             --version-iri "https://w3id.org/csp-o/imports/0.2.0/iof-import.owl" \
             --link-annotation dcterms:source "https://spec.industrialontologies.org/ontology/202603/supplychain/SupplyChain/" \
    --output imports/iof-import.owl
fi

# 2) OWL-2-DL-Profil -----------------------------------------------------
mkdir -p build
for f in csp-o-core.ttl csp-o-align.ttl csp-o-examples.ttl; do
  $ROBOT validate-profile --catalog catalog-v001.xml --input "$f" --profile DL --output "build/profile-${f%.ttl}.txt"
done

# 3) Klassifikation der TBox (Grundlage für SHACL-Typprüfungen) ----------
mkdir -p build
$ROBOT merge --catalog catalog-v001.xml --input csp-o-align.ttl \
  reason --reasoner HermiT --axiom-generators "SubClass" --include-indirect true \
  --output build/csp-o-tbox-inferred.owl

# 3b) ABox-Konsistenz (reiner isConsistent()-Lauf, ohne Klassifikation/Realisierung;
#     robot reason realisiert alle Individuen und ist mit IOF+ABox auf kleinen
#     Maschinen nicht praktikabel). Weitere Argumente: "types|<IRI>" bzw.
#     "prop|<IRI>|<PropertyIRI>" fragen gezielte Ableitungen ab.
java -Xmx3g -cp "${ROBOT_JAR:-robot.jar}" tools/Consistency.java "$(pwd)" csp-o-examples.ttl \
  "prop|https://w3id.org/csp-o/example#LotRCPack|https://w3id.org/csp-o#derivedFrom" \
  "types|https://w3id.org/csp-o/example#N_Farm"

# 4) SHACL ---------------------------------------------------------------
#    ont_graph = klassifizierte TBox (IOF definiert viele Klassen über
#    Äquivalenzen; rdfs:subClassOf* auf der asserted Hierarchie reicht nicht).
#    csp-o-align.ttl zusätzlich im Datengraph, weil pyshacl Annotationsaxiome
#    (cspo:correspondingBizStep) aus dem ont_graph nicht einmischt.
python3 - <<'EOF'
import rdflib
from pyshacl import validate
data = rdflib.Graph()
for f in ['csp-o-examples.ttl', 'csp-o-align.ttl']: data.parse(f)
ont = rdflib.Graph()
for f in ['build/csp-o-tbox-inferred.owl', 'csp-o-examples.ttl']: ont.parse(f)
shapes = rdflib.Graph(); shapes.parse('csp-o-shapes.ttl')
conforms, _, text = validate(data, shacl_graph=shapes, ont_graph=ont,
                             inference='rdfs', advanced=True, allow_warnings=True)
print(text)
raise SystemExit(0 if conforms else 1)
EOF
