# Prüfungen und Evaluation von CSP-O 1.0.0.
#
#   make check                      alle Prüfungen auf den Daten im Repo, etwa 3 min
#   make beleg                      nur der Belegfall des Papers, ohne Java, wenige Sekunden
#   make vergleich                  E1: die repräsentativen CQs in IOF SCRO, FEDeRATED und EPCIS/CBV
#   make fehlerklassen [JDK=<java>] E2: 84 Fehlerfälle in zehn Klassen, OWL (HermiT) und SHACL
#   make fehlerdaten                E2: Regressionskorpus der Datenraum-Module (tests/fehlerkorpus/),
#                                   Ergebnis in docs/fehlerkorpus-e2.tsv
#   make lotfaelle                  Fälle zur IOF-Charge und zu beobachteten Netzen mit HermiT, etwa 3 min
#   make fruehindikation            E3: erzeugte EPCIS-Ströme, I7 stündlich, etwa 5 min
#   make skalierung-chargen [CHARGEN=100,1000] [JDK=<java>]
#                                   E4: Laufzeiten auf erzeugten Chargengraphen, etwa 70 min
#   make skalierung-ergaenzung      E4: I8 und Erklärungsabfrage über Chargen, Wirkungen, Tiefe, Topologie
#   make skalierung-wiederholt      E4: Laden, Regeln und Erklärung je fünfmal, Median und Spannweite
#   make daten DATA=<graph.nt>      OWL-Axiome und Shapes auf einem großen Datengraphen
#   make skalierung DATA=<graph.nt> [JDK=<java eines JDK>]
#                                   Laufzeiten auf Teilgraphen von 1 bis 100 %; mit JDK auch HermiT
#
# Voraussetzungen: Java 11+ mit ROBOT (robot.jar) und Python 3 mit requirements.txt (make venv).
# Andere Pfade, zum Beispiel: make ROBOT=<robot-Befehl> PYTHON=<python> check

ROBOT_JAR ?= robot.jar
ROBOT     ?= java -Xmx3g -jar $(ROBOT_JAR)
PYTHON    ?= $(if $(wildcard .venv/bin/python),.venv/bin/python,python3)
CATALOG   := catalog-v001.xml
# Das oberste Modul: Bewertung zieht Gefährdung, Resilienz, Statistik, Herkunft, Referenz, Ausrichtung
# und Kern nach.
TOPS      := csp-o-assessment.ttl
MODULES   := csp-o-core.ttl csp-o-align.ttl csp-o-reference.ttl csp-o-provenance.ttl \
             csp-o-statistics.ttl csp-o-assessment.ttl csp-o-resilience.ttl csp-o-hazard.ttl
TBOX      := build/csp-o-all-tbox-inferred.owl

.PHONY: site datenstaende skalierung-wiederholt lotfaelle fruehindikation vergleich skalierung-ergaenzung check profile reason alignment shapes mutations rules indicators genealogy beleg e3 cq cqkern fehlerdaten fehlerklassen daten skalierung skalierung-chargen venv clean
# Bricht ein Schritt ab, wird seine halb geschriebene Ausgabe gelöscht
.DELETE_ON_ERROR:

check: profile reason alignment shapes mutations rules indicators genealogy datenstaende beleg e3 cq cqkern
	@echo "make check: alle Prüfungen bestanden"

# 1. OWL-2-DL-Profil aller Module samt Importen (ROBOT bricht ab, wenn etwas nicht im Profil liegt)
build/profile.txt: $(MODULES) $(CATALOG) $(wildcard imports/*)
	@mkdir -p build
	$(ROBOT) merge --catalog $(CATALOG) $(addprefix --input ,$(TOPS)) \
	  validate-profile --profile DL --output $@
profile: build/profile.txt

# 2. Klassifikation mit HermiT (bricht ab bei Inkonsistenz oder unerfüllbaren Klassen); die
#    klassifizierte TBox brauchen die Shape- und Datenprüfungen
$(TBOX): $(MODULES) $(CATALOG) $(wildcard imports/*)
	@mkdir -p build
	$(ROBOT) merge --catalog $(CATALOG) $(addprefix --input ,$(TOPS)) \
	  reason --reasoner HermiT --axiom-generators SubClass --include-indirect true --output $@
reason: $(TBOX)

# 2a. IOF-Ausrichtung (Paper, A1 und A2): kein CSP-O-Modul deklariert einen IOF-Term neu, und jede
#     CSP-O-Klasse ist in der klassifizierten TBox einer BFO-Kategorie untergeordnet
alignment: $(TBOX)
	$(PYTHON) -I tools/check_alignment.py $(TBOX)

# 3. Shapes an den Testdaten in tests/ und an den Beispielen (Kern und Resilienz)
shapes: $(TBOX)
	$(PYTHON) -I tools/check_shapes.py $(TBOX)

# 3a. Jede Bedingung der Shapes der neuen Module meldet einen Fehler, der genau sie verletzt
mutations: $(TBOX)
	$(PYTHON) -I tests/test_shape_mutations.py $(TBOX)
	$(PYTHON) -I tests/test_shape_mutations.py $(TBOX) --kern

# 4. Regeln in rules/ an kleinen Netzen und auf den Fällen A und B (tests/faelle/), Oxigraph und rdflib
rules:
	$(PYTHON) -I tests/test_rules.py

# 5. Regeln R1–R2, Indikatoren I1–I8 und die Erklärungsabfrage (indicators/) auf den Beispielen, wie im Paper beschrieben
indicators:
	$(PYTHON) -I tests/test_indicators.py

# 5a. Belegte Herkunft (Regel R5) und ihre Erklärung an kleinen Fällen, beide Engines: offene und
#     vollständige Eingänge, später gemeldeter zweiter Eingang, Mischung, Zuordnung
genealogy:
	$(PYTHON) -I tests/test_genealogy.py

# 5a'. R2 und R5 über aufeinanderfolgende Datenstände: nachgemeldetes Ende,
#      zweiter Pfad, R2 gleich der Erklärung, R5 nach Nachmeldung, zeitlich unvereinbarer Pfad, Beutelcharge
datenstaende:
	$(PYTHON) -I tests/test_datenstaende.py

# 5b. Belegfall des Papers (Packcharge 0815-P, Vergleichscharge 0814, Röstmuster) mit Sollantwort;
#     braucht nur Python, kein Java
beleg:
	$(PYTHON) -I tools/run_evidence_case.py

# 5c. E3 an einem kleinen erzeugten EPCIS-Strom: Generator, Profil (Zuordnung, offene Datensätze),
#     I7 gegen den Informationsstand, beide Engines
e3:
	$(PYTHON) -I tests/test_e3.py

# 6. Datenraum-CQs in cq/ auf den Fällen A und B (tests/faelle/), mit festen Sollantworten
cq:
	$(PYTHON) -I tests/test_cq.py

# 7. Die 20 CQs des Papers (cq/kern/) auf den Beispielen, in Oxigraph und rdflib
cqkern:
	$(PYTHON) -I tests/test_cq_kern.py

# E2 für Kern und Resilienz: 84 Fehlerfälle in zehn Klassen, OWL (HermiT) und SHACL; braucht ein JDK
# (JDK=<java>), etwa 7 min
fehlerklassen: $(TBOX)
	$(PYTHON) -I tests/test_fehlerklassen.py $(TBOX) --java $(or $(JDK),java) --robot-jar $(ROBOT_JAR)

# E3 vollständig: sieben Konfigurationen erzeugter EPCIS-Ströme, I7 stündlich (etwa 5 min,
# Ergebnisse in build/e3/, Notiz docs/fruehindikation-e3.md)
fruehindikation:
	$(PYTHON) -I tools/evaluate_e3.py

# E1-Vergleich: die repräsentativen CQs in IOF SCRO, FEDeRATED, EPCIS/CBV und SCRO + EPCIS auf
# demselben Fall (eval/e1/, docs/e1-vergleich.md); lädt beim ersten Lauf die Vokabulare nach build/e1/
vergleich:
	$(PYTHON) -I tools/run_e1.py $(if $(wildcard build/e1/vokabulare),,--laden)

# Fälle mit HermiT: IOF-Charge (4711 mit Röstung, Rohwarencharge) und beobachtete Netze
lotfaelle:
	$(PYTHON) -I tools/check_lot_cases.py "$(ROBOT)"

# E2, Regressionskorpus: Fehlerfälle aus den Testdaten des Datenraums in CSP-O-Begriffen (tests/fehlerkorpus/),
# je Fall SHACL und OWL-Prüfungen; Ergebnis und Begründungen in docs/fehlerkorpus-e2.tsv, etwa 7 min
fehlerdaten: $(TBOX)
	$(PYTHON) -I tests/test_fehlerdaten.py $(TBOX)

# Release-Webseite (Turtle, RDF/XML, Startseite) in build/site und w3id/.htaccess; WIDOCO baut der Pages-Workflow
site:
	$(PYTHON) -I tools/build_site.py build/site --w3id

daten: $(TBOX)
	@test -n "$(DATA)" || { echo "make daten DATA=<Datengraph>"; exit 1; }
	$(PYTHON) -I tools/check_data.py $(DATA) $(TBOX)

skalierung: $(TBOX)
	@test -n "$(DATA)" || { echo "make skalierung DATA=<Datengraph> [JDK=<java eines JDK>]"; exit 1; }
	$(PYTHON) -I tools/measure_scaling.py $(DATA) $(TBOX) $(if $(JDK),--java $(JDK) --robot-jar $(ROBOT_JAR))

# E4 mit erzeugten Graphen der Ausführungsebene (tools/generate_lots.py), 10^2 bis 10^5 Chargen;
# etwa 70 min, mit JDK auch HermiT
skalierung-chargen: $(TBOX)
	$(PYTHON) -I tools/measure_scaling.py --chargen $(or $(CHARGEN),100,1000,10000,100000) $(TBOX) \
	  $(if $(JDK),--java $(JDK) --robot-jar $(ROBOT_JAR))

# Ergänzung zu E4: I8 samt Hilfsgraph und Erklärungsabfrage über Chargen, Wirkungen, Tiefe der
# Genealogie und Netztopologie (docs/skalierung-e4-ergaenzung.md), etwa 20 min
skalierung-ergaenzung:
	$(PYTHON) -I tools/measure_e4_extra.py

# E4 wiederholt: Laden, R1, R2, R5 und Erklärung je fünfmal bei 10^4 und 10^5
# Chargen, Median und Spannweite (build/e4r/, docs/skalierung-e4-wiederholt.md), etwa 25 min
skalierung-wiederholt:
	$(PYTHON) -I tools/measure_e4_repeat.py

venv:
	python3 -m venv .venv
	.venv/bin/pip install -r requirements.txt

clean:
	rm -rf build
