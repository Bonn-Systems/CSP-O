"""E4, wiederholt: die Schritte vom geladenen Graphen bis zur Erklärung, mit Median und Spannweite.

Einzelne Läufe streuten bis Faktor zwei; gefragt sind deshalb Median und Spannweite der wichtigsten
Zeiten, dazu die Vorbedingungen der Erklärung samt den Kosten von R5. Dieses Skript misst darum je Graph aus tools/generate_lots.py (N Chargen, Seed --seed) --wiederholungen Läufe,
jeden in einem eigenen Prozess mit frischem Oxigraph-Speicher im Arbeitsspeicher, in der Folge, in der
ein Betrieb sie ausführt:
  laden       bulk_load der N-Triples-Datei;
  R1, R2      die Regeln, ihre Tripel in den Speicher (Vorbedingung der Erklärung: sie erklärt nur, was
              R2 als cspo:exposedTo abgeleitet hat);
  R5          belegte Herkunft. Die erzeugten Graphen erklären keine Eingänge für vollständig; damit
              R5 etwas zu prüfen hat, bekommt vorher jede Transformation mit Endzeit
              cspo:inputsComplete true (nicht in der Zeit enthalten). Dann prüft R5 jedes Paar aus Ein-
              und Ausgabe, der ungünstige Fall;
  erklärung   explain-exposure.rq für eine exponierte und eine nicht exponierte Packungscharge, gewählt
              wie in tools/measure_e4_extra.py (choose); je Lauf einmal.
R2 und R5 werden aus dem jeweiligen Datenstand neu abgeleitet, nicht fortgeschrieben; eine
Aktualisierung nach einer Nachmeldung kostet also einen ganzen Lauf von R2 bzw. R5.

Ausgabe: <aus>/e4r.json (alle Läufe, Rechner, Versionen, SHA-1 der Abfragen), <aus>/e4r.tsv (Median,
kleinster und größter Wert je Schritt und N), Protokolle in <aus>/protokolle.

Aufruf: python3 tools/measure_e4_repeat.py [--chargen 10000,100000] [--seed 1] [--wiederholungen 5]
            [--aus build/e4r] [--limit 1800] [--speicher-limit 24]
"""
import argparse
import hashlib
import json
import platform
import statistics
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
from measure_e4_extra import (GENERATOR, TARGET_VALUES, choose, load_store, local,  # noqa: E402
                              peak_rss_mb, read_queries)
from measure_scaling import last_json, limited  # noqa: E402

IND = ROOT / "indicators"
R5 = IND / "R5-confirmed-derivation.rq"
COMPLETE = """PREFIX cspo: <https://w3id.org/csp-o#>
INSERT { ?tr cspo:inputsComplete true } WHERE {
  SELECT DISTINCT ?tr WHERE { ?tr cspo:hasMaterialInput ?i ; cspo:hasMaterialOutput ?o ; cspo:endTime ?e } }"""
STEPS = ("laden", "R1", "R2", "R5", "erkl_exp", "erkl_unexp")


def child(graph):
    """Ein Lauf: laden, R1, R2, Vollständigkeit setzen, R5, Auswahl, zwei Erklärungen."""
    import pyoxigraph as ox
    q = read_queries(IND)
    store, t_load = load_store(graph)
    out = {"tripel": len(store), "s": {"laden": round(t_load, 3)}, "anzahl": {}}
    for name in ("R1", "R2"):
        start = time.perf_counter()
        res = {(x.subject, x.predicate, x.object) for x in store.query(q[name])}
        store.extend(ox.Quad(s, p, o, ox.DefaultGraph()) for s, p, o in res)
        out["s"][name] = round(time.perf_counter() - start, 4)
        out["anzahl"][name] = len(res)
    before = len(store)
    store.update(COMPLETE)
    out["anzahl"]["vollstaendig_erklaert"] = len(store) - before
    start = time.perf_counter()
    res = {(x.subject, x.predicate, x.object) for x in store.query(R5.read_text(encoding="utf-8"))}
    store.extend(ox.Quad(s, p, o, ox.DefaultGraph()) for s, p, o in res)
    out["s"]["R5"] = round(time.perf_counter() - start, 4)
    out["anzahl"]["R5"] = len(res)
    sel = choose(store)
    out["ziele"] = {"exp": sel["ziel_exponiert"], "unexp": sel["ziel_unexponiert"]}
    for tag, target in out["ziele"].items():
        if not target:
            continue
        text, n = TARGET_VALUES.subn(f"VALUES ?target {{ <{target}> }}", q["ERKL"], count=1)
        if n != 1:
            raise SystemExit("explain-exposure.rq: Zeile VALUES ?target nicht gefunden")
        start = time.perf_counter()
        rows = list(store.query(text))
        out["s"][f"erkl_{tag}"] = round(time.perf_counter() - start, 4)
        out["anzahl"][f"erkl_{tag}_zeilen"] = len(rows)
    out["speicher_mb"] = peak_rss_mb()
    print(json.dumps(out, ensure_ascii=False), flush=True)


def summary(values):
    return {"median": round(statistics.median(values), 4), "min": round(min(values), 4),
            "max": round(max(values), 4), "n": len(values)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--lauf", help=argparse.SUPPRESS)
    ap.add_argument("--chargen", default="10000,100000")
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--wiederholungen", type=int, default=5)
    ap.add_argument("--aus", default=str(ROOT / "build" / "e4r"))
    ap.add_argument("--limit", type=int, default=1800)
    ap.add_argument("--speicher-limit", type=float, default=24, help="GB für den Prozessbaum eines Laufs")
    a = ap.parse_args()
    if a.lauf:
        child(a.lauf)
        return
    out = Path(a.aus)
    (out / "protokolle").mkdir(parents=True, exist_ok=True)
    commit = subprocess.run(["git", "-C", str(ROOT), "rev-parse", "--short", "HEAD"],
                            capture_output=True, text=True).stdout.strip()
    meta = {"beginn": datetime.now().astimezone().isoformat(timespec="seconds"), "commit": commit,
            "rechner": platform.platform(), "python": platform.python_version(),
            "aufruf": sys.argv[1:], "abfragen_sha1": {p.name: hashlib.sha1(p.read_bytes()).hexdigest()
                                                      for p in sorted(IND.glob("*.rq"))}}
    try:
        import pyoxigraph
        meta["pyoxigraph"] = pyoxigraph.__version__
    except (ImportError, AttributeError):
        pass
    results = {}
    rows = ["N\ttripel\tschritt\tmedian_s\tmin_s\tmax_s\tlaeufe"]
    for n in (int(x) for x in a.chargen.split(",")):
        nt = out / f"lots-{n}-s{a.seed}.nt"
        if not nt.exists():
            secs, rc, text, _ = limited([sys.executable, "-I", str(GENERATOR), str(n), str(nt), "--seed", str(a.seed)],
                                        a.limit, 0, out / "protokolle" / f"erzeugen-{n}.log")
            if rc != 0:
                raise SystemExit(f"Erzeugung N={n}: {rc}")
        runs = []
        for k in range(1, a.wiederholungen + 1):
            secs, rc, text, peak = limited([sys.executable, "-I", str(Path(__file__).resolve()), "--lauf", str(nt)],
                                           a.limit, a.speicher_limit * 1024,
                                           out / "protokolle" / f"lauf-{n}-{k}.log")
            if rc != 0:
                runs.append({"status": str(rc), "wand_s": round(secs, 1)})
                print(f"N={n} Lauf {k}: {rc}", flush=True)
                break
            r = last_json(text) | {"status": "ok", "wand_s": round(secs, 1), "speicher_spitze_mb": peak}
            runs.append(r)
            print(f"N={n} Lauf {k}: " + ", ".join(f"{s} {r['s'].get(s, '–')}" for s in STEPS), flush=True)
        ok = [r for r in runs if r["status"] == "ok"]
        stats = {s: summary([r["s"][s] for r in ok if s in r["s"]]) for s in STEPS if any(s in r["s"] for r in ok)}
        if ok:
            stats["R1+R2"] = summary([r["s"]["R1"] + r["s"]["R2"] for r in ok])
        results[n] = {"laeufe": runs, "statistik": stats,
                      "ziele": {k: local(v) for k, v in ok[0]["ziele"].items()} if ok else {},
                      "anzahl": ok[0]["anzahl"] if ok else {}}
        for s, v in stats.items():
            rows.append(f"{n}\t{ok[0]['tripel'] if ok else ''}\t{s}\t{v['median']}\t{v['min']}\t{v['max']}\t{v['n']}")
        if nt.stat().st_size > 50 * 2**20:
            nt.unlink()
    meta["ende"] = datetime.now().astimezone().isoformat(timespec="seconds")
    (out / "e4r.json").write_text(json.dumps({"lauf": meta, "ergebnisse": results}, ensure_ascii=False, indent=1),
                                  encoding="utf-8")
    (out / "e4r.tsv").write_text("\n".join(rows) + "\n", encoding="utf-8")
    print("\n".join(rows))


if __name__ == "__main__":
    main()
