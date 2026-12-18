"""Die Datenraum-CQs in cq/ geben auf den Fällen A und B ihre Sollantworten.

Fall A (Hafenregion Hamburg) und Fall B (Rheinschiene) liegen in tests/faelle/ in
CSP-O-Begriffen: Ströme, Bewertungen, Abhängigkeiten, Gefährdungslagen und Belege eines
Datenraum-Exports auf erfundenen Daten (fiktive Firmen; Saatwerte des Datenraums für Listen,
Klassifikationen und Bedarfsorte). Die Sollantworten in tests/faelle/erwartet.json sind die
Antworten der ursprünglichen Abfragen des Datenraums auf denselben Exporten; die CQs in cq/ gaben
dieselben Zeilen.

Je Fall werden die Regeln in rules/ angewandt (tools/apply_rules.py); dann läuft jede CQ
<ID>-<Datenraum-ID>.rq mit ihren Parametern in Oxigraph und rdflib. Verglichen wird als Multimenge;
Zahlen gelten bis auf 10⁻⁶ relativ als gleich, weil Summen in anderer Reihenfolge entstehen können.
Die Brücken-CQs (Dateien ohne Datenraum-ID) prüft bridge_cases() auf den Beispielen.

Aufruf: python3 tests/test_cq.py [--zeigen]   (Exit-Code 1 bei einer Abweichung)
"""
import json
import math
import re
import sys
from collections import Counter
from pathlib import Path

from rdflib import BNode, Graph, Literal, Namespace, URIRef
from rdflib.namespace import XSD
from rdflib.util import from_n3

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
from apply_rules import OxigraphCopy, apply_rules, from_ox, to_ox  # noqa: E402

CSPO = Namespace("https://w3id.org/csp-o#")
FAELLE = ROOT / "tests" / "faelle"
CSPO_MODULES = ("csp-o-core.ttl", "csp-o-reference.ttl", "csp-o-provenance.ttl", "csp-o-statistics.ttl",
                "csp-o-assessment.ttl", "csp-o-resilience.ttl", "csp-o-hazard.ttl")
NUMBERS = {XSD.integer, XSD.decimal, XSD.double, XSD.float, XSD.int, XSD.long, XSD.nonNegativeInteger}


def select(store, query, bindings):
    """Zeilen einer Abfrage in Oxigraph, als Dicts von rdflib-Termen ohne ungebundene Variablen.
    Oxigraph setzt nur ausgegebene Variablen ein (SEP-0007), deshalb stehen die Parameter als Terme
    im Abfragetext."""
    text = query
    for k, v in bindings.items():
        text = re.sub(rf"[?$]{k}(?![A-Za-z0-9_])", lambda _: str(to_ox(v)), text)
    res = store.query(text)
    names = [v.value for v in res.variables]
    return [{n: from_ox(s[n]) for n in names if s[n] is not None} for s in res]


def value(v):
    if isinstance(v, Literal) and v.datatype in NUMBERS:
        return ("Zahl", f"{float(v):.9g}")
    if isinstance(v, Literal) and v.datatype == XSD.boolean:
        return ("Wahrheitswert", str(v.toPython()))
    if isinstance(v, BNode):
        return ("leer", "")
    if isinstance(v, Literal) and " " in str(v) and all(x.startswith("http") for x in str(v).split(" ")):
        return ("Liste", " ".join(sorted(str(v).split(" "))))   # GROUP_CONCAT: Reihenfolge der Engine
    if isinstance(v, Literal):
        return ("Text", str(v))
    return ("IRI", str(v))


def key(row):
    return tuple(sorted((k, value(v)) for k, v in row.items()))


def close(a, b):
    """Zwei Zeilen sind gleich bis auf Zahlen, die sich um höchstens 10⁻⁶ relativ unterscheiden."""
    a, b = dict(a), dict(b)
    if a.keys() != b.keys():
        return False
    for k in a:
        if a[k][0] == "Zahl" and b[k][0] == "Zahl":
            if not math.isclose(float(a[k][1]), float(b[k][1]), rel_tol=1e-6, abs_tol=1e-9):
                return False
        elif a[k] != b[k]:
            return False
    return True


def load(paths):
    g = Graph()
    for p in paths:
        g.parse(p)
    return g


def compare(fall, expected, show=False):
    """[(CQ, Sollzeilen, Zeilen, Abweichungen)] für einen Fall."""
    data = apply_rules(Graph().parse(FAELLE / f"{fall}.ttl"))
    g = data + load(ROOT / m for m in CSPO_MODULES)
    store = OxigraphCopy(g).store
    results = []
    for cq, spec in sorted(expected.items()):
        bindings = {k: from_n3(v) for k, v in spec["bindings"].items()}
        query = (ROOT / "cq" / f"{cq}.rq").read_text()
        rows = select(store, query, bindings)
        a = Counter(tuple((k, tuple(kv)) for k, kv in row) for row in spec["rows"])
        b = Counter(key(r) for r in rows)
        problems = []
        c = Counter(key(r.asdict()) for r in g.query(query, initBindings=bindings))
        if c != b:
            problems.append(f"Oxigraph und rdflib geben andere Zeilen ({sum(b.values())}, {sum(c.values())})")
        only_a, only_b = list((a - b).elements()), list((b - a).elements())
        for k in list(only_a):
            match = next((x for x in only_b if close(k, x)), None)
            if match is not None:
                only_a.remove(k)
                only_b.remove(match)
        problems += [f"fehlt: {dict(k)}" for k in sorted(only_a)]
        problems += [f"nicht erwartet: {dict(k)}" for k in sorted(only_b)]
        results.append((cq, sum(a.values()), len(rows), problems))
        if show:
            print(f"\n{cq} ({fall}): {len(rows)} Zeilen")
            for r in rows[:12]:
                print("  ", {k: value(v)[1] for k, v in r.items()})
    return results


EX = Namespace("https://w3id.org/csp-o/example#")


def bridge_cases():
    """Die Brücken-CQs (Dateien ohne Datenraum-ID) auf den Beispielen von CSP-O und tests/cq-bruecke.ttl;
    die Erwartungen sind von Hand hergeleitet. Oxigraph und rdflib müssen dasselbe geben."""
    def rows(name, change=None):
        g = load(ROOT / f for f in ("csp-o-examples.ttl", "csp-o-resilience-examples.ttl", "tests/cq-bruecke.ttl"))
        if change:
            change(g)
        q = (ROOT / "cq" / name).read_text()
        local = lambda v: (round(float(v), 6) if isinstance(v, Literal) and v.datatype in NUMBERS
                           else str(v).split("#")[-1] if v is not None else None)
        res = OxigraphCopy(g).store.query(q)
        names = [v.value for v in res.variables]
        ox = sorted((tuple(local(from_ox(s[n])) if s[n] is not None else None for n in names) for s in res), key=str)
        rd = sorted((tuple(local(r[n]) for n in names) for r in g.query(q)), key=str)
        return ox, rd

    problems = []
    # X8: Die Streckensperrung Hamburg–Ruhr (12.–15.9.2026) trifft die Relation Zolllager–Röstwerk.
    # Über die Relation läuft der Ist-Strom September 2026 (nicht der Planstrom 2027). Als
    # Kandidat zwischen den Orten der Schienenstrom Hamburg → NRW 2026, nicht der von 2025 und
    # nicht die Straße. Der Streik am CTB (17.–19.9.2026) trifft den Knoten des CTB; das CTB
    # liegt in Hamburg, also sind die Ströme 2026 am Ort Hamburg Kandidaten: See aus Santos,
    # Schiene und Straße nach NRW. Köln → Dortmund betrifft keiner.
    expected = sorted([
        ("ClosureRailHHRuhr", "L_Bonded_Roastery", "zwischen den Orten", "S_Rail", "Hamburg", "NRW", "Rail", 8000.0, "Tonne", "Year"),
        ("ClosureRailHHRuhr", "L_Bonded_Roastery", "über die Relation", "F_Actual_GC_Rail_2026_09", "Hamburg", "Duisburg",
         "Rail", 1162.0, "Tonne", "Month"),
        ("StrikeCTB", "NB_CTB", "am Ort", "S_Rail", "Hamburg", "NRW", "Rail", 8000.0, "Tonne", "Year"),
        ("StrikeCTB", "NB_CTB", "am Ort", "S_Road", "Hamburg", "NRW", "Road", 3000.0, "Tonne", "Year"),
        ("StrikeCTB", "NB_CTB", "am Ort", "S_Sea", "Santos", "Hamburg", "Maritime", 50000.0, "Tonne", "Year")], key=str)
    ox, rd = rows("X8.rq")
    if ox != expected:
        problems.append(f"X8: bekommen {ox}")
    if ox != rd:
        problems.append("X8: Oxigraph und rdflib geben andere Zeilen")
    # Fehlt dem Röstwerk der Ort, bleibt der Strom über die Relation, nur ohne Ziel.
    ox, rd = rows("X8.rq", lambda g: g.remove((EX.RoasteryDuisburg, CSPO.locatedIn, None)))
    direct = [r for r in ox if r[2] == "über die Relation"]
    if direct != [("ClosureRailHHRuhr", "L_Bonded_Roastery", "über die Relation", "F_Actual_GC_Rail_2026_09", "Hamburg",
                   None, "Rail", 1162.0, "Tonne", "Month")] or ox != rd:
        problems.append(f"X8 ohne Ort des Röstwerks: der direkte Strom fehlt oder hat ein Ziel, bekommen {direct}")
    # L2: Beide Wirkungen der Beispiele sind beobachtet, also keine Zeile. Ist der Streik nur
    # geschätzt, nennt L2 seine Wirkung.
    ox, rd = rows("L2-P3.rq")
    if ox:
        problems.append(f"L2: beobachtete Wirkungen sind keine Schätzung, bekommen {ox}")

    def estimated(g):
        g.set((EX.ImpactStrikeCTB, CSPO.impactBasis, CSPO.EstimatedImpact))
    ox, rd = rows("L2-P3.rq", estimated)
    if ox != [("geschätzte Störungswirkung", "EstimatedImpact", "ImpactStrikeCTB")] or ox != rd:
        problems.append(f"L2: die geschätzte Wirkung des Streiks, bekommen {ox} / rdflib {rd}")
    return problems


def main():
    show = "--zeigen" in sys.argv[1:]
    expected = json.loads((FAELLE / "erwartet.json").read_text(encoding="utf-8"))["cq"]
    cqs = {f.stem for f in (ROOT / "cq").glob("*.rq") if "-" in f.stem}
    failed = 0
    for fall in ("hamburg", "rhein"):
        missing = cqs - set(expected[fall])
        if missing:
            print(f"  FEHLER: keine Sollantwort für {sorted(missing)} in Fall {fall}")
            failed += 1
        print(f"Fall {fall} (tests/faelle/{fall}.ttl)")
        for cq, n_a, n_b, problems in compare(fall, expected[fall], show):
            status = "wie erwartet" if not problems else f"{len(problems)} Abweichungen"
            print(f"  {cq:7} Soll {n_a:>4} Zeilen, bekommen {n_b:>4}: {status}")
            for p in problems[:8]:
                print("     ", p)
            failed += bool(problems)
    bridge = bridge_cases()
    print(f"  Brücken-CQs (X8, L2 mit Störungswirkungen) auf den Beispielen: {'wie erwartet' if not bridge else 'Abweichungen'}")
    for p in bridge:
        print("     ", p)
    failed += bool(bridge)
    print("ok: alle CQs wie erwartet, beide Engines gleich" if not failed else f"{failed} CQ-Läufe weichen ab")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
