"""IOF-Ausrichtung A1 und A2 aus dem Paper am Build prüfen.

Das Paper nennt CSP-O IOF-aligned im Sinne von vier Kriterien. A3 (OWL-2-DL-Profil der Importhülle,
kohärent unter HermiT) prüfen make profile und make reason; A4 (Abweichungen von IOF dokumentiert)
ist Dokumentation. Dieses Skript prüft die beiden übrigen:
- A1: IOF-Terme kommen nur über das BOT-Modul imports/iof-import.owl. Kein CSP-O-Modul deklariert
  einen Term im IOF-Namensraum als Klasse oder Property neu.
- A2: Jede CSP-O-Klasse ist in der klassifizierten TBox einer BFO-Kategorie untergeordnet, also einer
  BFO-Klasse unterhalb von bfo:entity (BFO_0000001). Nur so trennt BFOs Disjunktheit die Ebenen
  (Prinzip P2: Spezifikationen sind Informationsentitäten, Ausführungen Prozesse, Güter materiell).

Aufruf: python3 tools/check_alignment.py <klassifizierte TBox>   (Exit-Code 1 bei einem Verstoß)
"""
import sys
from pathlib import Path

from rdflib import Graph, URIRef
from rdflib.namespace import OWL, RDF, RDFS

ROOT = Path(__file__).resolve().parent.parent
MODULES = ("csp-o-core.ttl", "csp-o-align.ttl", "csp-o-reference.ttl", "csp-o-provenance.ttl",
           "csp-o-statistics.ttl", "csp-o-assessment.ttl", "csp-o-resilience.ttl", "csp-o-hazard.ttl")
CSPO = "https://w3id.org/csp-o#"
IOF = "https://spec.industrialontologies.org/ontology/"
BFO = "http://purl.obolibrary.org/obo/BFO_"
BFO_ENTITY = URIRef(BFO + "0000001")
DECLARATIONS = (OWL.Class, OWL.ObjectProperty, OWL.DatatypeProperty, OWL.AnnotationProperty)
# Bekannte Abweichungen von A2, mit Grund; sie werden bei jedem Lauf genannt, brechen aber nicht ab
A2_KNOWN = {}   # cspo:ObservableProperty ist seit 24.11.2026 eine Werteliste (iof:InformationContentEntity)


def a1_redeclared_iof_terms():
    """(Modul, IOF-Term, Typ) für jede Deklaration eines IOF-Terms in einem CSP-O-Modul."""
    found = []
    for name in MODULES:
        g = Graph().parse(ROOT / name)
        for kind in DECLARATIONS:
            for s in g.subjects(RDF.type, kind):
                if isinstance(s, URIRef) and str(s).startswith(IOF):
                    found.append((name, str(s), kind.n3(g.namespace_manager)))
    return found


def a2_classes_without_bfo_category(tbox):
    """CSP-O-Klassen der klassifizierten TBox ohne BFO-Oberklasse unterhalb von bfo:entity.

    Die klassifizierte TBox enthält nur die unmittelbaren benannten Oberklassen; die mittelbaren
    ergeben sich aus der transitiven Hülle von rdfs:subClassOf."""
    g = Graph().parse(tbox)
    missing = []
    for c in set(g.subjects(RDF.type, OWL.Class)):
        if not (isinstance(c, URIRef) and str(c).startswith(CSPO)):
            continue
        supers = {s for s in g.transitive_objects(c, RDFS.subClassOf) if isinstance(s, URIRef)}
        if not any(str(s).startswith(BFO) and s != BFO_ENTITY for s in supers):
            missing.append(str(c)[len(CSPO):])
    return sorted(missing)


def main():
    if len(sys.argv) != 2:
        sys.exit("Aufruf: python3 tools/check_alignment.py <klassifizierte TBox>")
    a1 = a1_redeclared_iof_terms()
    a2 = a2_classes_without_bfo_category(sys.argv[1])
    for name, term, kind in a1:
        print(f"A1 FEHLER {name}: deklariert {term} als {kind}")
    for c in a2:
        if c in A2_KNOWN:
            print(f"A2 bekannt: cspo:{c} ist keiner BFO-Kategorie untergeordnet ({A2_KNOWN[c]})")
        else:
            print(f"A2 FEHLER cspo:{c} ist keiner BFO-Kategorie untergeordnet")
    new = [c for c in a2 if c not in A2_KNOWN]
    if a1 or new:
        sys.exit(1)
    print("ok: A1 (kein IOF-Term neu deklariert), A2 (jede CSP-O-Klasse unter einer BFO-Kategorie, "
          f"{len(a2)} bekannte Ausnahme(n))")


if __name__ == "__main__":
    main()
