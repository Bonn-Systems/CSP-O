"""Belegfall des Papers zum Nachrechnen: Warum ist Packcharge 0815-P der Bahnsperrung ausgesetzt?

Lädt nur die Beispiele (csp-o-examples.ttl, csp-o-resilience-examples.ttl), leitet die Regeln R1, R2
und R5 ab (indicators/) und gibt die Erklärung der Exposition aus (indicators/explain-exposure.rq):
je Schritt die Wirkung mit Basis und Gültigkeit, die Aktivität und die Ein- und Ausgaben, dazu, ob
die Überlappung dokumentiert ist und auf welcher Grundlage die Herkunft belegt ist. Danach die beiden
Gegenfälle, für die keine Zeile kommen darf: die Vergleichscharge 0814 (ihre Bahnfahrt endete vor der
Sperrung) und das Röstmuster aus 4711 vom 08.09. (es entstand vor der Exposition).
Alles läuft in Oxigraph und in rdflib; beide müssen dasselbe ergeben, und das Ergebnis muss der
Sollantwort entsprechen. Braucht nur Python mit requirements.txt, kein Java.

Aufruf: python3 tools/run_evidence_case.py   (Exit-Code 1, wenn etwas von der Sollantwort abweicht)
"""
import sys
from pathlib import Path

from rdflib import Graph

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
from apply_rules import OxigraphCopy, from_ox  # noqa: E402

IND = ROOT / "indicators"
EXAMPLES = ("csp-o-examples.ttl", "csp-o-resilience-examples.ttl")
RULES = ("R1-alternative-lanes.rq", "R2-exposure.rq", "R5-confirmed-derivation.rq")
TARGET = "VALUES ?target { ex:LotRCPack }"
# Sollantwort: (Schritt, Aktivität, Eingabe, Ausgabe, Überlappung, Grundlage der Herkunft)
EXPECTED = {
    ("1 exposure", "Leg3", "LotGC4711", None, "documented", None),
    ("2 derivation", "Roast1", "LotGC4711", "LotRC0815", None, "SingleCompleteInput"),
    ("2 derivation", "Pack1", "LotRC0815", "LotRCPack", None, "SingleCompleteInput"),
}
CONTEXT = ("ClosureRailHHRuhr", "ImpactClosureRail", "ObservedImpact", "2026-09-12T00:00:00+02:00",
           "2026-09-15T00:00:00+02:00", "L_Bonded_Roastery")
NO_ROWS = ("LotRC0814", "LotSample4711")


def local(t):
    return None if t is None else str(t).rsplit("#", 1)[-1]


def materialise():
    g = Graph()
    for f in EXAMPLES:
        g.parse(ROOT / f)
    store = OxigraphCopy(g)
    for rule in RULES:
        q = (IND / rule).read_text()
        ox, rd = store.construct(q), list(g.query(q))
        if set(ox) != set(rd):
            sys.exit(f"{rule}: Oxigraph und rdflib leiten Verschiedenes ab")
        store.add(ox)
        for t in rd:
            g.add(t)
    return g, store


def explain(g, store, target):
    q = (IND / "explain-exposure.rq").read_text().replace(TARGET, f"VALUES ?target {{ ex:{target} }}")
    res = store.store.query(q)
    names = [v.value for v in res.variables]
    key = (lambda r: (r[names.index("step")], r[names.index("start")] or ""))
    ox = sorted((tuple(local(from_ox(s[n])) if s[n] is not None else None for n in names) for s in res), key=key)
    rd = sorted((tuple(local(r[n]) for n in names) for r in g.query(q)), key=key)
    if ox != rd:
        sys.exit(f"Erklärung für {target}: Oxigraph und rdflib geben Verschiedenes aus")
    return names, ox


def main():
    g, store = materialise()
    names, rows = explain(g, store, "LotRCPack")
    col = {n: i for i, n in enumerate(names)}
    print("Erklärung für Packcharge 0815-P (ex:LotRCPack):")
    print(f"  Ereignis {rows[0][col['event']]}, Wirkung {rows[0][col['impact']]} ({rows[0][col['basis']]}), "
          f"gültig {rows[0][col['from']]} bis {rows[0][col['until']]}, Element {rows[0][col['element']]}")
    for r in rows:
        print(f"  {r[col['step']]:<13} {r[col['activity']]:<8} {r[col['start']]} – {r[col['end']]}  "
              f"{r[col['input']]} → {r[col['output']] or '–'}  "
              f"{'Überlappung ' + r[col['overlap']] if r[col['overlap']] else 'Herkunft: ' + r[col['derivation']]}")
    failures = []
    got = {(r[col["step"]], r[col["activity"]], r[col["input"]], r[col["output"]], r[col["overlap"]],
            r[col["derivation"]]) for r in rows}
    if got != EXPECTED:
        failures.append(f"0815-P: erwartet {sorted(EXPECTED, key=str)}, bekommen {sorted(got, key=str)}")
    if {tuple(r[col[n]] for n in ("event", "impact", "basis", "from", "until", "element")) for r in rows} != {CONTEXT}:
        failures.append("0815-P: Ereignis, Wirkung oder Gültigkeit weichen ab")
    for target in NO_ROWS:
        _, other = explain(g, store, target)
        print(f"Erklärung für {target}: {len(other)} Zeilen (erwartet: keine)")
        if other:
            failures.append(f"{target}: erwartet keine Zeile, bekommen {other}")
    for f in failures:
        print("FEHLER", f)
    print("ok: Belegfall wie im Paper (Oxigraph und rdflib gleich)" if not failures else f"{len(failures)} Fehler")
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
