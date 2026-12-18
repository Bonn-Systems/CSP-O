"""Fälle zur IOF-Charge und zu beobachteten Netzen mit HermiT prüfen (Paper, Diskussion der Grenzen).

Legt iof:Lot für Erntechargen zu viel fest? iof:LotRole verlangt
einen Träger, der an einem iof:ManufacturingProcess teilnimmt. Geprüft wird, was daraus folgt:
1. tests/lot-cases/lot4711-without-manufacturing.ttl mit den Beispielen: Charge 4711 ohne
   Herstellungsteilnahme. Erwartet inkonsistent, weil 4711 Material-Input der Röstung ist und die
   Röstung ein Herstellungsprozess (die Teilnahme folgt also schon aus den Daten).
2. tests/lot-cases/raw-lot.ttl allein: eine Rohwarencharge mit ausdrücklich ausgeschlossener
   Herstellungsteilnahme. Erwartet konsistent: Die Typisierung als Charge erzwingt keine Teilnahme
   der Charge selbst.
Dazu drei Netzfälle (beobachtete und vorgeschriebene Netze):
3. tests/lot-cases/observed-network-lane.ttl: ein Untersuchungsnetz mit Relation. Erwartet
   inkonsistent (cspo:hasLane hat die Domäne cspo:SupplyNetwork, disjunkt zu cspo:ObservedNetwork).
4. tests/lot-cases/execution-observed-network.ttl: eine Ausführung folgt einem Untersuchungsnetz.
   Erwartet inkonsistent (Wertebereich von cspo:conformsToNetwork ist cspo:SupplyNetwork).
5. tests/lot-cases/planned-network-lane.ttl: Gegenprobe mit geplantem Netz, Ausführung und Abschnitt auf der
   Relation, mit denselben Deklarationen. Erwartet konsistent. Einen Knoten nur eines Untersuchungsnetzes als Ziel von cspo:executesNode meldet
shp:ExecutesPlannedNodeShape (tests/statistics-invalid.ttl).
Alle laufen mit ROBOT (merge mit dem Katalog, reason mit HermiT).

Aufruf: python3 tools/check_lot_cases.py <robot-Befehl>   (Exit-Code 1, wenn ein Fall anders ausgeht)
"""
import shlex
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CASES = (
    ("4711 ohne Herstellungsteilnahme, mit Beispielen", ["tests/lot-cases/lot4711-without-manufacturing.ttl",
                                                       "csp-o-examples.ttl", "csp-o-resilience-examples.ttl"], False),
    ("Rohwarencharge mit ausgeschlossener Herstellungsteilnahme", ["tests/lot-cases/raw-lot.ttl"], True),
    ("Untersuchungsnetz mit Relation", ["tests/lot-cases/observed-network-lane.ttl"], False),
    ("Ausführung folgt einem Untersuchungsnetz", ["tests/lot-cases/execution-observed-network.ttl"], False),
    ("Gegenprobe: geplantes Netz mit Relation, Ausführung und Abschnitt", ["tests/lot-cases/planned-network-lane.ttl"], True),
)


def consistent(robot, inputs):
    cmd = shlex.split(robot) + ["merge", "--catalog", "catalog-v001.xml", "--input", "csp-o-assessment.ttl"]
    for f in inputs:
        cmd += ["--input", f]
    (ROOT / "build").mkdir(exist_ok=True)
    cmd += ["reason", "--reasoner", "HermiT", "--axiom-generators", "SubClass", "--output",
            str(ROOT / "build" / "lotfall.owl")]
    res = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
    out = res.stdout + res.stderr
    if "inconsistent" in out:
        return False
    if res.returncode != 0:
        sys.exit(f"ROBOT brach ab:\n{out[-2000:]}")
    return True


def main():
    if len(sys.argv) != 2:
        sys.exit("Aufruf: python3 tools/check_lot_cases.py <robot-Befehl>")
    failures = 0
    for name, inputs, expected in CASES:
        got = consistent(sys.argv[1], inputs)
        ok = got == expected
        failures += not ok
        print(f"{'ok' if ok else 'FEHLER'}: {name}: {'konsistent' if got else 'inkonsistent'}"
              f" (erwartet {'konsistent' if expected else 'inkonsistent'})")
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
