"""E2, Regressionskorpus: Erkennt CSP-O die Fehler in den Testdaten des Datenraums?

Der Korpus in tests/fehlerkorpus/ stammt aus den SHACL-Testdaten des CritSupPort-Datenraums, zu den
Modulen Referenz, Herkunft, Statistik, Gefährdung und Bewertung; er liegt in CSP-O-Begriffen vor. Je Teil (datenraum, aktivitaeten):
- <teil>-fehler.ttl: alle Fälle zusammen, je Fall ein Knoten ex:bad-… (Namensraum urn:example:)
  mit genau einem eingebauten Fehler, dazu die gültigen Helfer ex:ok-…;
- <teil>-ohne-faelle.ttl: nur die Helfer;
- <teil>-einzelfaelle.nq: je Fall die Helfer mit nur diesem Fall, als Unterschied zu den Helfern
  (benannte Graphen <Fall>#plus und <Fall>#minus);
- <teil>-gueltig.ttl: gültige Daten, die nichts auslösen dürfen;
- <teil>-faelle.tsv: je Fall die erwartete SHACL-Komponente.
Nicht im Korpus sind Fälle, deren fehlerhafte Aussage oder Typ in CSP-O kein Gegenstück hat, und
Fälle zu Szenarien (nicht Teil von Release 1.0.0).

Geprüft wird je Fall:
- SHACL: alle Shapes, wie in tools/check_shapes.py (klassifizierte TBox, RDFS-Inferenz). Ein Fall
  gilt als erkannt, wenn eine Meldung den Knoten nennt oder einen, der zu ihm gehört (IRI mit dem
  Knoten als Anfang), und wenn CSP-O diese Art Meldung (Shape und Pfad, bei OWL Prüfung und
  Property) nicht auch an den gültigen Daten gibt.
- Am Ziel: Zeigt ein Fall auf ein Ding der falschen Art, meldet CSP-O oft dieses Ding, weil die
  RDFS-Inferenz ihm den Typ aus dem Wertebereich gibt. Ein so nicht erkannter Fall wird darum
  einzeln geprüft (Helfer mit nur diesem Fall); was dann mehr gemeldet wird als bei den Helfern
  allein, zählt für den Fall (Spalte wo = am Ziel).
- OWL: die Prüfungen aus tools/check_data.py, die eine Inkonsistenz anzeigen: funktionale Property
  mit mehreren Werten, Literal außerhalb des Wertebereichs, Einzelding in zwei disjunkten Klassen.
Je Fall eines von: SHACL, OWL, beide (erkannt); nur strengere Meldung (CSP-O meldet am Fall nur
Arten, die es auch an den gültigen Daten meldet); in CSP-O richtig (laut gepflegter Begründung ist
der Fehler in CSP-O keiner, etwa xsd:decimal statt xsd:double); nicht erkannt.
Gegenprobe: Die gültigen Daten und die Helfer allein dürfen nichts auslösen, außer wo CSP-O mit
Absicht strenger ist (Begründung in der Tabelle).

Ergebnis: docs/fehlerkorpus-e2.tsv. Exit-Code 1 bei einem nicht erkannten Fall oder einer Meldung
an einem gültigen Knoten ohne Begründung.

Aufruf: python3 tests/test_fehlerdaten.py [klassifizierte TBox] [--schreiben]
  --schreiben  docs/fehlerkorpus-e2.tsv neu schreiben (Begründungen bleiben erhalten)
"""
import csv
import sys
from collections import Counter
from pathlib import Path

from pyshacl import validate
from rdflib import BNode, Dataset, Graph, Namespace, URIRef
from rdflib.collection import Collection
from rdflib.namespace import RDF

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
from check_data import (datatype_findings, disjoint_findings, functional_findings, union_findings,  # noqa: E402
                        literal_object_findings)

SH = Namespace("http://www.w3.org/ns/shacl#")
EX = "urn:example:"
KORPUS = ROOT / "tests" / "fehlerkorpus"
SUITES = ("datenraum", "aktivitaeten")
SHAPES = ("csp-o-shapes.ttl", "csp-o-shapes-reference.ttl", "csp-o-shapes-provenance.ttl",
          "csp-o-shapes-statistics.ttl", "csp-o-shapes-assessment.ttl", "csp-o-resilience-shapes.ttl",
          "csp-o-shapes-hazard.ttl")
RESULT = ROOT / "docs/fehlerkorpus-e2.tsv"


def shacl_results(data, shapes, tbox):
    """{(Fokus, Shape, Pfad)} der Verstöße (keine Warnungen), mit Daten wie in tools/check_shapes.py."""
    d = Graph()
    d += data
    d.parse(ROOT / "csp-o-align.ttl")
    ont = Graph()
    ont += tbox
    ont += data
    _, report, _ = validate(d, shacl_graph=shapes, ont_graph=ont, inference="rdfs", advanced=True,
                            allow_warnings=True)
    owner = {ps: ns for ns, ps in shapes.subject_objects(SH.property)}
    return {(report.value(r, SH.focusNode), owner.get(report.value(r, SH.sourceShape), report.value(r, SH.sourceShape)),
             report.value(r, SH.resultPath))
            for r in report.subjects(RDF.type, SH.ValidationResult) if (r, SH.resultSeverity, SH.Violation) in report}


def owl_results(data, tbox):
    """{(Einzelding, Art, Angabe)} der OWL-Befunde aus tools/check_data.py."""
    out = {(s, "funktional", p) for s, p, _ in functional_findings(data, tbox)}
    out |= {(s, "Datentyp", p) for s, p, _, _ in datatype_findings(data, tbox)}
    out |= {(s, "disjunkt", f"{a} {b}") for s, a, b in disjoint_findings(data, tbox)}
    out |= {(s, f"Vereinigung ({role})", p) for s, p, role in union_findings(data, tbox)}
    out |= {(s, "Literal an Objekt-Property", p) for s, p in literal_object_findings(data, tbox)}
    return out


def belongs(node, case):
    return node == case or str(node).startswith(str(case) + "/")


def cases_of(suite):
    rows = [r for r in csv.reader(open(KORPUS / f"{suite}-faelle.tsv", encoding="utf-8"), delimiter="\t")
            if r and not r[0].startswith("#") and r[0] != "fall"]
    return {URIRef(EX + fall): expected for fall, expected in rows}


def single(base, deltas, case):
    """Die Helfer mit nur diesem Fall."""
    g = Graph()
    g += base
    for t in deltas.graph(URIRef(f"{case}#minus")):
        g.remove(t)
    for t in deltas.graph(URIRef(f"{case}#plus")):
        g.add(t)
    return g


def known_reasons():
    if not RESULT.exists():
        return {}
    rows = csv.DictReader((l for l in open(RESULT, encoding="utf-8") if not l.startswith("#")), delimiter="\t")
    return {r["fall"]: r["begründung"] for r in rows if r.get("begründung")
            and not r["begründung"].startswith("CSP-O meldet hier nur")}


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    tbox = Graph().parse(args[0] if args else ROOT / "build/csp-o-all-tbox-inferred.owl")
    shapes = Graph()
    for f in SHAPES:
        shapes.parse(ROOT / f)
    reasons = known_reasons()
    results, alarms = [], []

    def short(x):
        """IRI kurz; Pfade aus Blank Nodes in SPARQL-Schreibweise, damit die Tabelle je Lauf gleich bleibt."""
        if isinstance(x, BNode):
            if (x, RDF.first, None) in shapes:
                return "/".join(short(i) for i in Collection(shapes, x))
            for p, fmt in ((SH.inversePath, "^{}"), (SH.zeroOrMorePath, "{}*"), (SH.oneOrMorePath, "{}+"),
                           (SH.zeroOrOnePath, "{}?")):
                if (o := shapes.value(x, p)) is not None:
                    return fmt.format(short(o))
            if (o := shapes.value(x, SH.alternativePath)) is not None:
                return "(" + "|".join(short(i) for i in Collection(shapes, o)) + ")"
            return "[Pfad]"
        return x.n3(shapes.namespace_manager) if hasattr(x, "n3") else str(x)

    for suite in SUITES:
        data = Graph().parse(KORPUS / f"{suite}-fehler.ttl")
        base = Graph().parse(KORPUS / f"{suite}-ohne-faelle.ttl")
        valid = Graph().parse(KORPUS / f"{suite}-gueltig.ttl")
        deltas = Dataset()
        deltas.parse(KORPUS / f"{suite}-einzelfaelle.nq", format="nquads")
        cases = cases_of(suite)
        sh_all, owl_all = shacl_results(data, shapes, tbox), owl_results(data, tbox)
        sh_base, owl_base = shacl_results(base, shapes, tbox), owl_results(base, tbox)
        valid_found = shacl_results(valid, shapes, tbox) | owl_results(valid, tbox)
        # Arten von Meldungen, die auch die gültigen Daten bekommen: kein Beleg für einen Fall.
        noise = {(what, detail) for _, what, detail in valid_found}
        specific = lambda r: (r[1], r[2]) not in noise
        for case, expected in sorted(cases.items()):
            by_shacl = any(belongs(r[0], case) and specific(r) for r in sh_all)
            by_owl = any(belongs(r[0], case) and specific(r) for r in owl_all)
            stricter = sorted({f"{short(r[1])} {short(r[2])}" for r in sh_all | owl_all
                               if belongs(r[0], case) and not specific(r)})
            reported = sorted({f"{short(r[1])} {short(r[2])}" for r in sh_all | owl_all
                               if belongs(r[0], case) and specific(r)})
            where = "am Fall" if by_shacl or by_owl else ""
            if not (by_shacl or by_owl):
                g = single(base, deltas, case)
                by_shacl = any(specific(r) for r in shacl_results(g, shapes, tbox) - sh_base)
                by_owl = any(specific(r) for r in owl_results(g, tbox) - owl_base)
                where = "am Ziel" if by_shacl or by_owl else ""
            name = case[len(EX):]
            note = reasons.get(name, "")
            if note.startswith("In CSP-O richtig"):
                status = "in CSP-O richtig"
            elif by_shacl or by_owl:
                status = "beide" if by_shacl and by_owl else "SHACL" if by_shacl else "OWL"
            elif stricter:
                status = "nur strengere Meldung"
                note = note or "CSP-O meldet hier nur, was es auch an gültigen Daten meldet: " + "; ".join(stricter)
            else:
                status = "nicht erkannt"
            results.append({"teil": suite, "fall": name, "erwartet": expected, "ergebnis": status, "wo": where,
                            "gemeldet": "; ".join(reported) if where == "am Fall" else "", "begründung": note})
        # Meldungen an gültigen Knoten: die Helfer allein und die gültigen Daten
        for kind, found in (("Helfer", sh_base | owl_base), ("gültig", valid_found)):
            for node, what, detail in sorted(found, key=str):
                name = f"{short(node)} {short(what)} {short(detail)}"
                alarms.append({"teil": f"{suite}-{kind}", "fall": name, "erwartet": "", "ergebnis": "Meldung an gültigem Knoten",
                               "wo": "", "gemeldet": "", "begründung": reasons.get(name, "")})

    table = Counter((r["erwartet"].split(",")[0], r["ergebnis"]) for r in results)
    statuses = ("SHACL", "OWL", "beide", "nur strengere Meldung", "in CSP-O richtig", "nicht erkannt")
    print(f"{'erwartete Komponente':22}" + "".join(f"{s:>14}" for s in statuses) + f"{'Summe':>8}")
    for comp in sorted({c for c, _ in table}, key=lambda c: (-sum(table[(c, s)] for s in statuses), c)):
        print(f"{comp:22}" + "".join(f"{table[(comp, s)]:>14}" for s in statuses)
              + f"{sum(table[(comp, s)] for s in statuses):>8}")
    total = Counter(r["ergebnis"] for r in results)
    print(f"{'Summe':22}" + "".join(f"{total[s]:>14}" for s in statuses) + f"{len(results):>8}")
    detected = sum(total[s] for s in ("SHACL", "OWL", "beide"))
    print(f"erkannt: {detected} von {len(results)} Fällen; davon am Ziel: {sum(r['wo'] == 'am Ziel' for r in results)}")
    print(f"Meldungen an gültigen Knoten: {len(alarms)}, davon ohne Begründung "
          f"{sum(not a['begründung'] for a in alarms)}")
    for a in alarms:
        if not a["begründung"]:
            print(f"  {a['teil']}: {a['fall']}")
    unexplained = [r for r in results if r["ergebnis"] == "nicht erkannt" and not r["begründung"]]
    for r in unexplained:
        print(f"  nicht erkannt ohne Begründung: {r['fall']} ({r['erwartet']})")

    if "--schreiben" in sys.argv:
        with open(RESULT, "w", encoding="utf-8", newline="") as fh:
            fh.write("# Regressionskorpus E2 (tests/test_fehlerdaten.py --schreiben). "
                     "Begründung bei 'nicht erkannt', 'in CSP-O richtig' und Meldungen an gültigen Knoten, von Hand gepflegt.\n")
            w = csv.DictWriter(fh, fieldnames=list(results[0]), delimiter="\t", lineterminator="\n")
            w.writeheader()
            w.writerows(results + alarms)
        print(f"geschrieben: {RESULT.relative_to(ROOT)}")
    sys.exit(1 if unexplained or any(not a["begründung"] for a in alarms) else 0)


if __name__ == "__main__":
    main()
