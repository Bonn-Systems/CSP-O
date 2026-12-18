# CSP-O

CSP-O is a modular OWL 2 DL ontology for resilience-oriented supply chain knowledge graphs, aligned
with BFO 2020 and the Industrial Ontologies Foundry (IOF Core and Supply Chain). It links reference
patterns, supply networks, aggregated flows and lot-level executions, and adds modules for
disruptive events, hazards, dependencies, criticality and the provenance of statements. SHACL shapes,
SPARQL rules and indicators, competency questions with expected answers, SSSOM mappings and an EPCIS
application profile come with it.

Release 1.0.0. Namespace `https://w3id.org/csp-o#`; each module has a version IRI
`https://w3id.org/csp-o/<module>/1.0.0` (core: `https://w3id.org/csp-o/1.0.0`). Working notes in
`docs/` and comments in the modules are in German; labels are in German and English, definitions
in English (some also in German).

## Quick start

```bash
make venv     # Python packages from requirements.txt into .venv
make beleg    # the evidence case of the paper with its expected answer; Python only, seconds
make check    # all checks on the data in this repository, about 3 min; needs Java 11+ and ROBOT
```

ROBOT: `make check ROBOT_JAR=<path to robot.jar>` or `ROBOT=<robot command>`.

## Modules

| File | Content |
|---|---|
| `csp-o-core.ttl` | four levels: pattern, network, flow, execution; imports BFO 2020 and an IOF module (`imports/`) |
| `csp-o-align.ttl` | alignment to PROV-O, GeoSPARQL, SOSA and GS1 CBV |
| `csp-o-resilience.ttl` | disruptive events, disruption impacts on nodes and lanes, criticality ratings |
| `csp-o-reference.ttl` | places, facilities, classifications and their bridges, identifiers, data sources, observations |
| `csp-o-provenance.ttl` | derivations, human assertions, validations, rule runs |
| `csp-o-statistics.ttl` | observed networks and flows from official statistics and model estimates |
| `csp-o-hazard.ttl` | event catalogues, hazard situations, node states |
| `csp-o-assessment.ttl` | dependencies, criticality, exposure and risk |

`csp-o-assessment.ttl` is the top of the import chain and pulls in all other modules;
`catalog-v001.xml` resolves the imports locally. Examples: `csp-o-examples.ttl` (coffee and banana
supply chains on all four levels) and `csp-o-resilience-examples.ttl` (the running example of the
paper).

The reference, provenance, statistics, hazard and assessment modules (the data-space modules)
describe the data of the CritSupPort data space: official statistics, model estimates, hazard
catalogues, assessments and where each statement comes from. Statuses, classification bridges and
node roles are descriptive information entities, not situations in the sense of DOLCE's Descriptions
and Situations (conflict (h) in the header of `csp-o-core.ttl`).

## Validation, rules and queries

- **Shapes:** `csp-o-shapes.ttl` (core), `csp-o-resilience-shapes.ttl` and `csp-o-shapes-*.ttl`.
  Validation uses RDFS inference over the HermiT-classified TBox.
- **Rules:** `indicators/R1–R2` (resilience module), `indicators/R5` (confirmed derivation from a
  documented input-output assignment, documented complete mixing, or the single input of a
  transformation with complete inputs) and `rules/` (node classes of observed networks, dependency
  shortcuts, exposure to the hazard situation of a country). They are SPARQL CONSTRUCT queries;
  `tools/apply_rules.py` runs `rules/` in Oxigraph and records each run.
- **Indicators:** `indicators/I1–I8`, structural vulnerabilities, critical sinks without an
  unaffected path (I8, two steps: helper graph, then query) and overdue legs at an evaluation time.
  `indicators/explain-exposure.rq` explains an exposure step by step (impact, activity, each
  transformation, whether the overlap is documented, the basis of each derivation);
  `indicators/explain-derivation.rq` gives the basis of every input-output pair.
- **Competency questions:** `cq/kern/` holds the 20 CQs of the paper, with required facts, admitted
  inferences, expected answer and negative case per CQ in `cq/kern/README.md`. `cq/` holds further
  CQs on flows, dependencies, criticality, exposure and provenance, checked on two cases with fixed
  expected answers (`tests/faelle/`); overview in `cq/README.md`.
- **EPCIS:** `docs/epcis-profile.md`, the application profile (event types, identifiers, how records
  attach to legs, when they stay unattached).
- **Mappings:** `csp-o-mappings.sssom.tsv` (SSSOM) to CCO, EPCIS/CBV, FEDeRATED, schema.org and W3C
  vocabularies.

## Checks and evaluation

```bash
make check                      # about 3 min: OWL 2 DL profile, HermiT, IOF alignment (A1, A2),
                                # shapes with error data, shape mutations, rules, indicators,
                                # explanation of the evidence case, confirmed derivation (R5),
                                # R2/R5 over consecutive data states, EPCIS profile on a small
                                # generated stream (E3), CQs (cq/ and cq/kern/ with negative cases)
make fehlerdaten                # about 7 min: regression corpus of error cases (E2), tests/fehlerkorpus/
make fehlerklassen JDK=<java>   # 84 prepared cases in ten classes, OWL and SHACL (E2), about 7 min
make lotfaelle                  # HermiT cases on IOF lots and observed networks, about 3 min
make vergleich                  # E1: the representative CQs in IOF SCRO, FEDeRATED, EPCIS/CBV, seconds
make fruehindikation            # I7 on generated EPCIS streams, seven configurations (E3), about 5 min;
                                # tools/evaluate_e3.py --seeds 1-10 for the spread over seeds
make skalierung-chargen         # run times on generated lot graphs, 10^2–10^5 lots (E4), about 70 min
make skalierung-ergaenzung      # I8 and the explanation over lots, impacts, depth, topology (E4)
make skalierung-wiederholt      # load, R1–R2, R5, explanation, five runs at 10^4 and 10^5 lots (E4)
make daten DATA=<graph.nt>      # OWL checks and shapes on a large data graph
make skalierung DATA=<graph.nt> # run times on 1–100 % subgraphs of a data graph (E4)
```

`build.sh` rebuilds the BFO and IOF imports from pinned releases (BFO `release-2024-01-29`, IOF
`Release_202603`) with `REBUILD_IMPORTS=1`.

Not included: graphs built from licensed or confidential sources (for example EM-DAT data in the
CritSupPort data warehouse). `make daten` and `make skalierung` run on such a graph if you have one.

## Release site and persistent IRIs

`make site` writes every module, shape file and example as Turtle and RDF/XML (current and under
`1.0.0/`) to `build/site`, with an index page, and the redirects for `https://w3id.org/csp-o` to
`w3id/.htaccess` (content negotiation: Turtle, RDF/XML, otherwise the documentation). The workflow
`.github/workflows/pages.yml` builds the same site with WIDOCO documentation per module and
publishes it on GitHub Pages when a release is published.

## Licence

Ontology modules, shapes, mappings, SPARQL queries, example and test data and documentation:
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Code (`tools/`, test scripts, `Makefile`,
`build.sh`): MIT. See `LICENSE` and, for the imported BFO and IOF, `NOTICE`.

## Citation

See `CITATION.cff`.

## Acknowledgements

CSP-O was developed in the project CritSupPort, funded by the German Federal Ministry of Research,
Technology and Space (BMFTR) under grant number 13N17742 within the security research programme
"Research for Civil Security".
