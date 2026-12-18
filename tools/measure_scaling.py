"""Laufzeiten der Prüfungen auf Teilgraphen eines großen Datengraphen (E4 im Paper).

Für jeden Anteil (Standard: 1, 10, 25, 50 und 100 %) nimmt das Skript alle Tripel eines Subjekts oder
keines; die Auswahl hängt am MD5 der Subjekt-IRI und ist darum fest und verschachtelt (der
10-%-Teilgraph enthält den 1-%-Teilgraphen). Je Teilgraph misst es in einem eigenen Prozess:
- die gezielten OWL-Prüfungen aus tools/check_data.py (funktionale Properties, Datentypen, Literale an
  Objekt-Properties, Disjunktheit, Vereinigungen),
- SHACL wie in tools/check_data.py (alle Shapes, Oberklassen aus der klassifizierten TBox statt
  RDFS-Inferenz),
- die Regeln in rules/ in Oxigraph,
- den größten Speicher des Prozesses.
Mit --java (eine Java-Laufzeit mit Compiler, also ein JDK) misst es außerdem mit HermiT:
- den reinen Konsistenzlauf (tools/Consistency.java) auf TBox aller Module + Teilgraph,
- die Realisierung (robot reason mit Klassen- und Property-Zuordnungen) auf den Teilgraphen bis
  --realisierung-bis (Standard 1 %), mit Zeitlimit.
Die Teilgraphen bleiben in build/skalierung/ (nicht im Repo: echte Daten).

Mit --chargen misst das Skript statt der Teilgraphen die synthetische Reihe aus
tools/generate_lots.py, so wie E4 im Paper sie beschreibt (Ausführungsgraphen mit 10^2 bis 10^5
Chargen über der Topologie des Beispiels). Je Größe N erzeugt es den Graphen und misst jeden Schritt
in einem eigenen Prozess mit Zeitlimit (--limit) und Speichergrenze (--speicher-limit, GB, für den
ganzen Prozessbaum, unter macOS als phys_footprint; ein OutOfMemoryError von Java zählt mit):
- Erzeugung und Zahl der Tripel;
- mit --java HermiT: reiner Konsistenzlauf (tools/Consistency.java) auf TBox aller Module + Graph,
  Wandzeit samt Laden und die Zeit von isConsistent() allein;
- SHACL mit pySHACL, alle Shapes, je Modus aus --shacl:
  rdfs       wie tools/check_shapes.py (RDFS-Inferenz, ont_graph = TBox + Graph, csp-o-align.ttl im
             Datengraphen),
  obertypen  wie tools/check_data.py (ohne Inferenz, alle Oberklassen der Typen aus der TBox und aus
             den rdfs:subClassOf des Graphen, also auch ex:Roasting usw.);
  Zeit der Validierung (ohne Parsen), größter Speicher des Prozesses, Verstöße und Warnungen;
- R1–R2 und I1–I7 (indicators/) in Oxigraph: Laden, dann jede Regel (ihre Tripel kommen in den
  Speicher) und jeder Indikator einzeln, mit Zahl der Tripel bzw. Zeilen.
Überschreitet ein Schritt bei einer Größe Zeit- oder Speichergrenze, startet er bei den größeren
nicht mehr (Ausgabe „übersprungen“). Graphen, Protokolle und e4-ergebnisse.jsonl landen in --aus
(Standard build/skalierung/chargen).

Aufruf: python3 tools/measure_scaling.py <graph.nt> <klassifizierte TBox>
            [--anteile 0.01,0.1,0.25,0.5,1] [--java <java> --robot-jar <robot.jar>]
            [--realisierung-bis 0.01] [--limit 1800] [--limit-realisierung 900]
        python3 tools/measure_scaling.py --chargen 100,1000,10000,100000 <klassifizierte TBox>
            [--seed 1] [--shacl rdfs,obertypen] [--java <java> --robot-jar <robot.jar>]
            [--aus <Verzeichnis>] [--limit 1800] [--speicher-limit 16]
"""
import argparse
import hashlib
import json
import os
import re
import resource
import signal
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "build" / "skalierung"
IND = ROOT / "indicators"
SHACL_MODES = ("rdfs", "obertypen")


def samples(graph, fractions):
    """Teilgraphen als N-Triples; der Anteil 1 ist der Graph ohne owl:imports (sonst lädt HermiT die
    Module über das Netz)."""
    OUT.mkdir(parents=True, exist_ok=True)
    files = {f: OUT / f"teil-{f:g}.nt" for f in fractions}
    handles = {f: open(p, "w", encoding="utf-8") for f, p in files.items()}
    with open(graph, encoding="utf-8") as fh:
        for line in fh:
            if not line.strip() or line.startswith("#") or "<http://www.w3.org/2002/07/owl#imports>" in line:
                continue
            subject = line.split(" ", 1)[0]
            u = int(hashlib.md5(subject.encode()).hexdigest()[:8], 16) / 2**32
            for f, h in handles.items():
                if u < f:
                    h.write(line)
    for h in handles.values():
        h.close()
    return files


def measure_one(data_path, tbox_path):
    """Zeiten der Prüfungen und Regeln auf einem Graphen, als Wörterbuch."""
    sys.path.insert(0, str(ROOT / "tools"))
    import check_data as cd
    from apply_rules import apply_rules
    from pyshacl import validate
    from rdflib import Graph

    t = {}
    start = time.perf_counter()
    data = Graph().parse(data_path)
    tbox = Graph().parse(tbox_path)
    t["laden"] = time.perf_counter() - start
    triples = len(data)
    report = []
    start = time.perf_counter()
    for check in (cd.functional, cd.datatypes, cd.literal_objects, cd.disjoint, cd.unions):
        check(data, tbox, report)
    t["owl"] = time.perf_counter() - start
    shapes = Graph()
    for f in cd.SHAPES:
        shapes.parse(ROOT / f)
    start = time.perf_counter()
    g = cd.with_supertypes(data, tbox)
    _, rep, _ = validate(g, shacl_graph=shapes, ont_graph=tbox, inference="none", advanced=True,
                         allow_warnings=True)
    t["shacl"] = time.perf_counter() - start
    del g, rep
    start = time.perf_counter()
    apply_rules(data)
    t["regeln"] = time.perf_counter() - start
    mem = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    mem_mb = mem / 2**20 if sys.platform == "darwin" else mem / 2**10
    return {"tripel": triples, "zeiten_s": t, "speicher_mb": round(mem_mb)}


def timed(cmd, limit):
    start = time.perf_counter()
    try:
        p = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, timeout=limit)
        return time.perf_counter() - start, p.returncode, p.stdout + p.stderr
    except subprocess.TimeoutExpired:
        return time.perf_counter() - start, "Zeitlimit", ""


# ---------------------------------------------------------------------------------------------------
#  Synthetische Reihe (--chargen)
# ---------------------------------------------------------------------------------------------------

def shacl_one(mode, data_path, tbox_path):
    """SHACL auf einem Graphen in einem der SHACL_MODES, als Wörterbuch (Zeiten in s, Speicher in MB)."""
    sys.path.insert(0, str(ROOT / "tools"))
    import check_data as cd
    from collections import Counter
    from pyshacl import validate
    from rdflib import Graph, Namespace
    from rdflib.namespace import RDF, RDFS

    SH = Namespace("http://www.w3.org/ns/shacl#")
    start = time.perf_counter()
    data = Graph().parse(data_path)
    tbox = Graph().parse(tbox_path)
    shapes = Graph()
    for f in cd.SHAPES:
        shapes.parse(ROOT / f)
    triples = len(data)
    load = time.perf_counter() - start
    start = time.perf_counter()
    if mode == "rdfs":
        ont = Graph()
        ont += tbox
        ont += data
        data.parse(ROOT / "csp-o-align.ttl")
        _, rep, _ = validate(data, shacl_graph=shapes, ont_graph=ont, inference="rdfs", advanced=True,
                             allow_warnings=True)
    elif mode == "obertypen":
        hierarchy = Graph()
        hierarchy += tbox
        for t in data.triples((None, RDFS.subClassOf, None)):
            hierarchy.add(t)
        g = cd.with_supertypes(data, hierarchy)
        _, rep, _ = validate(g, shacl_graph=shapes, ont_graph=tbox, inference="none", advanced=True,
                             allow_warnings=True)
    else:
        raise ValueError(f"SHACL-Modus {mode!r}, erwartet einer von {SHACL_MODES}")
    secs = time.perf_counter() - start
    owner = {ps: ns for ns, ps in shapes.subject_objects(SH.property)}
    found = Counter()
    for r in rep.subjects(RDF.type, SH.ValidationResult):
        sev = str(rep.value(r, SH.resultSeverity)).rsplit("#", 1)[-1]
        shape = rep.value(r, SH.sourceShape)
        path = rep.value(r, SH.resultPath)
        found[(sev, str(owner.get(shape, shape)).rsplit("#", 1)[-1], str(path) if path is not None else "",
               str(rep.value(r, SH.resultMessage)))] += 1
    mem = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return {"modus": mode, "tripel": triples, "laden_s": round(load, 1), "shacl_s": round(secs, 1),
            "speicher_mb": round(mem / 2**20 if sys.platform == "darwin" else mem / 2**10),
            "verstoesse": sum(n for k, n in found.items() if k[0] == "Violation"),
            "warnungen": sum(n for k, n in found.items() if k[0] == "Warning"),
            "befunde": [list(k) + [n] for k, n in found.most_common(20)]}


def indicators_one(data_path):
    """R1–R2 und I1–I7 in Oxigraph auf einem N-Triples-Graphen: Zeiten in s und Zahl der abgeleiteten
    Tripel bzw. der Zeilen. Die Regeln laufen zuerst, ihre Tripel kommen in den Speicher (wie in
    tests/test_indicators.py)."""
    import pyoxigraph as ox

    t, n = {}, {}
    start = time.perf_counter()
    store = ox.Store()
    store.bulk_load(path=str(data_path), format=ox.RdfFormat.N_TRIPLES)
    t["laden"] = time.perf_counter() - start
    n["laden"] = len(store)
    for q in sorted(IND.glob("R*.rq")) + sorted(IND.glob("I*.rq")):
        name = q.name.split("-")[0]
        start = time.perf_counter()
        res = store.query(q.read_text(encoding="utf-8"))
        if isinstance(res, ox.QueryTriples):
            derived = {(x.subject, x.predicate, x.object) for x in res}
            store.extend(ox.Quad(s, p, o, ox.DefaultGraph()) for s, p, o in derived)
            n[name] = len(derived)
        else:
            n[name] = sum(1 for _ in res)
        t[name] = time.perf_counter() - start
    mem = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return {"zeiten_s": {k: round(v, 2) for k, v in t.items()}, "anzahl": n,
            "speicher_mb": round(mem / 2**20 if sys.platform == "darwin" else mem / 2**10)}


def footprint_mb(pid):
    """Physischer Speicher eines Prozesses in MB unter macOS (phys_footprint, wie die Aktivitätsanzeige;
    zählt komprimierte Seiten mit, die RSS nicht zählt), sonst None."""
    if sys.platform != "darwin":
        return None
    import ctypes

    class RusageInfoV0(ctypes.Structure):
        _fields_ = [("uuid", ctypes.c_uint8 * 16)] + [(f, ctypes.c_uint64) for f in (
            "user_time", "system_time", "pkg_idle_wkups", "interrupt_wkups", "pageins", "wired_size",
            "resident_size", "phys_footprint", "proc_start_abstime", "proc_exit_abstime")]
    info = RusageInfoV0()
    if ctypes.CDLL(None).proc_pid_rusage(pid, 0, ctypes.byref(info)) != 0:
        return None
    return info.phys_footprint / 2**20


def tree_mem_mb(pid):
    """Speicher (MB) des Prozesses pid samt seiner Nachkommen: unter macOS phys_footprint, sonst RSS.
    RSS allein unterschätzt unter macOS: Ein SHACL-Lauf bei 10^5 Chargen hatte 10,6 GB RSS und 26 GB
    phys_footprint."""
    try:
        ps = subprocess.run(["ps", "-A", "-o", "pid=,ppid=,rss="], capture_output=True, text=True).stdout
    except OSError:
        return 0
    children, rss = {}, {}
    for line in ps.splitlines():
        parts = line.split()
        if len(parts) == 3:
            p, pp, r = map(int, parts)
            children.setdefault(pp, []).append(p)
            rss[p] = r / 1024
    total, todo = 0, [pid]
    while todo:
        p = todo.pop()
        fp = footprint_mb(p)
        total += fp if fp is not None else rss.get(p, 0)
        todo += children.get(p, [])
    return total


def limited(cmd, limit, mem_limit_mb, log):
    """Führt cmd in einer eigenen Prozessgruppe aus und bricht ihn bei Zeit- oder Speichergrenze ab.
    Gibt (Sekunden, Rückgabewert oder "Zeitlimit"/"Speicherlimit", Ausgabe, größter Speicher in MB nach
    tree_mem_mb, abgetastet je Sekunde) zurück; die Ausgabe steht auch in log."""
    start = time.perf_counter()
    status, peak = None, 0.0
    with open(log, "w+b") as out:
        p = subprocess.Popen(cmd, cwd=ROOT, stdout=out, stderr=subprocess.STDOUT, start_new_session=True)
        while p.poll() is None:
            mem = tree_mem_mb(p.pid)
            peak = max(peak, mem)
            if time.perf_counter() - start > limit:
                status = "Zeitlimit"
            elif mem_limit_mb and mem > mem_limit_mb:
                status = "Speicherlimit"
            if status:
                os.killpg(p.pid, signal.SIGKILL)
                p.wait()
                break
            time.sleep(1)
        secs = time.perf_counter() - start
        out.seek(0)
        text = out.read().decode("utf-8", errors="replace")
    return secs, status or p.returncode, text, round(peak)


def last_json(text):
    for line in reversed(text.strip().splitlines()):
        if line.startswith("{"):
            return json.loads(line)
    return None


def fmt_s(x):
    if isinstance(x, str):
        return x
    return f"{x:.1f} s" if x < 600 else f"{x / 60:.1f} min"


def measure_lots(a):
    """Die Reihe aus tools/generate_lots.py messen (siehe Kopf), Ergebnis je Größe als JSON-Zeile."""
    out = Path(a.aus).resolve() if a.aus else OUT / "chargen"
    out.mkdir(parents=True, exist_ok=True)
    sizes = [int(float(x)) for x in a.chargen.split(",")]
    modes = [m for m in a.shacl.split(",") if m]
    for m in modes:
        if m not in SHACL_MODES:
            sys.exit(f"--shacl: {m!r} ist keiner von {SHACL_MODES}")
    mem_mb = a.speicher_limit * 1024
    results = out / "e4-ergebnisse.jsonl"
    if a.java:
        merged = out / "tbox-alle.ttl"
        subprocess.run([a.java, "-Xmx4g", "-jar", a.robot_jar, "merge", "--catalog", "catalog-v001.xml",
                        "--input", "csp-o-assessment.ttl", "--output", str(merged)], cwd=ROOT, check=True)
    exceeded = {}   # Schritt → N, bei dem er über die Grenze ging
    print(f"Chargen-Reihe, Seed {a.seed}, Zeitlimit {a.limit} s, Speichergrenze {a.speicher_limit} GB; "
          f"Ausgabe in {out}", flush=True)

    def step(name, n, cmd, limit=a.limit):
        if name in exceeded:
            return {"status": f"übersprungen ({exceeded[name][1]} bei N={exceeded[name][0]})"}
        secs, rc, text, peak = limited(cmd, limit, mem_mb, out / f"{name}-{n}.log")
        r = {"wand_s": round(secs, 1), "speicher_spitze_mb": peak}
        if rc not in ("Zeitlimit", "Speicherlimit", 0) and re.search(r"OutOfMemoryError|MemoryError", text):
            rc = "Speicherlimit"   # Java-Heap (-Xmx12g) oder Python ohne Speicher
        if rc in ("Zeitlimit", "Speicherlimit"):
            exceeded[name] = (n, rc)
            r["status"] = rc
        elif rc != 0:
            r["status"] = f"Fehler (Rückgabe {rc}, siehe {name}-{n}.log)"
        else:
            r["status"] = "ok"
        return r | {"_text": text}

    for n in sizes:
        row = {"N": n, "seed": a.seed}
        nt = out / f"lots-{n}.nt"
        r = step("erzeugen", n, [sys.executable, "-I", str(ROOT / "tools" / "generate_lots.py"), str(n), str(nt),
                                 "--seed", str(a.seed)])
        text = r.pop("_text", "")
        row["erzeugen"] = r | {"zaehlung": dict(line.split(": ", 1) for line in text.splitlines() if ": " in line)}
        if r["status"] != "ok":
            print(f"N={n}: Erzeugung {r['status']}", flush=True)
            with results.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(row, ensure_ascii=False) + "\n")
            continue
        row["tripel"] = int(row["erzeugen"]["zaehlung"].get("Tripel", 0))

        if a.java:
            combo = out / f"abox-lots-{n}.ttl"
            if "hermit" not in exceeded:
                with open(combo, "w", encoding="utf-8") as fh:
                    fh.write(merged.read_text(encoding="utf-8") + "\n")
                    with open(nt, encoding="utf-8") as src:
                        for chunk in iter(lambda: src.read(1 << 24), ""):
                            fh.write(chunk)
            r = step("hermit", n, [a.java, "-Xmx12g", "-cp", a.robot_jar, "tools/Consistency.java", str(ROOT),
                                   str(combo)])
            text = r.pop("_text", "")
            m = re.search(r"consistent=(\w+) time=(\d+)ms axioms=(\d+)", text)
            if m:
                r.update({"konsistent": m.group(1) == "true", "reasoner_s": int(m.group(2)) / 1000,
                          "axiome": int(m.group(3))})
            elif r["status"] == "ok":
                r["status"] = "Fehler (keine Ausgabe von Consistency.java)"
            row["hermit"] = r
            combo.unlink(missing_ok=True)

        for mode in modes:
            r = step(f"shacl-{mode}", n, [sys.executable, "-I", __file__, "--shacl-eins", mode, str(nt), a.tbox])
            text = r.pop("_text", "")
            row[f"shacl_{mode}"] = r | (last_json(text) or {}) if r["status"] == "ok" else r

        r = step("oxigraph", n, [sys.executable, "-I", __file__, "--indikatoren-eins", str(nt)])
        text = r.pop("_text", "")
        row["oxigraph"] = r | (last_json(text) or {}) if r["status"] == "ok" else r

        with results.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")
        parts = [f"N={n:<7} {row['tripel']:>10} Tripel"]
        if a.java:
            h = row["hermit"]
            parts.append("HermiT " + (f"{fmt_s(h['wand_s'])} (isConsistent {fmt_s(h['reasoner_s'])}, "
                                      f"{'konsistent' if h['konsistent'] else 'INKONSISTENT'})"
                                      if "konsistent" in h else h["status"]))
        for mode in modes:
            s = row[f"shacl_{mode}"]
            parts.append(f"SHACL {mode} " + (f"{fmt_s(s['shacl_s'])}, {s['speicher_mb']} MB, "
                                             f"{s['verstoesse']} Verstöße, {s['warnungen']} Warnungen"
                                             if "shacl_s" in s else s["status"]))
        o = row["oxigraph"]
        if "zeiten_s" in o:
            z = o["zeiten_s"]
            parts.append("Oxigraph laden {:.1f} s, ".format(z["laden"]) +
                         ", ".join(f"{k} {z[k]:.2f} s ({o['anzahl'][k]})" for k in z if k != "laden"))
        else:
            parts.append(f"Oxigraph {o['status']}")
        print(" | ".join(parts), flush=True)


def main():
    if sys.argv[1:2] == ["--eins"]:
        print(json.dumps(measure_one(sys.argv[2], sys.argv[3])))
        return
    if sys.argv[1:2] == ["--shacl-eins"]:
        print(json.dumps(shacl_one(sys.argv[2], sys.argv[3], sys.argv[4]), ensure_ascii=False))
        return
    if sys.argv[1:2] == ["--indikatoren-eins"]:
        print(json.dumps(indicators_one(sys.argv[2])))
        return
    ap = argparse.ArgumentParser()
    ap.add_argument("graph", nargs="?", help="Datengraph (entfällt mit --chargen)")
    ap.add_argument("tbox")
    ap.add_argument("--anteile", default="0.01,0.1,0.25,0.5,1")
    ap.add_argument("--java")
    ap.add_argument("--robot-jar", default=str(ROOT / "robot.jar"))
    ap.add_argument("--realisierung-bis", type=float, default=0.01)
    ap.add_argument("--limit", type=int, default=1800)
    ap.add_argument("--limit-realisierung", type=int, default=900)
    ap.add_argument("--chargen", help="synthetische Reihe: Zahlen der Chargen, etwa 100,1000,10000,100000")
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--shacl", default=",".join(SHACL_MODES))
    ap.add_argument("--aus")
    ap.add_argument("--speicher-limit", type=float, default=16, help="GB für den Prozessbaum eines Schritts")
    a = ap.parse_args()
    if a.chargen:
        a.tbox = str(Path(a.tbox).resolve())
        a.robot_jar = str(Path(a.robot_jar).resolve())
        measure_lots(a)
        return
    if a.graph is None:
        ap.error("Datengraph fehlt (oder --chargen angeben)")
    fractions = [float(x) for x in a.anteile.split(",")]
    files = samples(a.graph, fractions)

    if a.java:
        merged = OUT / "tbox-alle.ttl"
        subprocess.run([a.java, "-Xmx4g", "-jar", a.robot_jar, "merge", "--catalog", "catalog-v001.xml",
                        "--input", "csp-o-assessment.ttl", "--output", str(merged)], cwd=ROOT, check=True)
        tbox_text = merged.read_text(encoding="utf-8")

    print("Anteil  Tripel     OWL-Abfragen  SHACL      Regeln   Speicher   HermiT-Konsistenz  Realisierung")
    for f, path in files.items():
        out = subprocess.run([sys.executable, "-I", __file__, "--eins", str(path), a.tbox],
                             capture_output=True, text=True, check=True).stdout.strip().splitlines()[-1]
        r = json.loads(out)
        z = r["zeiten_s"]
        cons = real = "–"
        if a.java:
            combo = OUT / f"abox-{f:g}.ttl"
            combo.write_text(tbox_text + "\n" + path.read_text(encoding="utf-8"), encoding="utf-8")
            secs, rc, log = timed([a.java, "-Xmx12g", "-cp", a.robot_jar, "tools/Consistency.java", str(ROOT),
                                   str(combo)], a.limit)
            ok = "consistent=true" in log
            cons = f"{secs:.0f} s" + ("" if ok else f" ({rc})")
            if f <= a.realisierung_bis:
                secs, rc, _ = timed([a.java, "-Xmx12g", "-jar", a.robot_jar, "reason", "--input", str(combo),
                                     "--reasoner", "HermiT", "--axiom-generators",
                                     "ClassAssertion PropertyAssertion", "--output", str(OUT / f"real-{f:g}.owl")],
                                    a.limit_realisierung)
                real = f"{secs:.0f} s" + ("" if rc == 0 else f" ({rc})")
        print(f"{f:<7g} {r['tripel']:<10} {z['owl']:>8.1f} s  {z['shacl']:>8.1f} s  {z['regeln']:>6.1f} s  "
              f"{r['speicher_mb']:>6} MB  {cons:>17}  {real}", flush=True)


if __name__ == "__main__":
    main()
