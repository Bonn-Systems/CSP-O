"""Ergänzung zu E4: I8 samt Hilfsgraph und die Erklärungsabfrage auf synthetischen Graphen.

Gemessen werden Laufzeiten für I8 (kritische Senken ohne unbetroffenen Weg, mit dem Hilfsgraphen)
und für die Erklärung der Exposition einer nachgelagerten Charge. Außer der Zahl der Chargen variieren
die Topologie des Netzes, die Zahl der aktiven Wirkungen und die Tiefe der Genealogie. Das Skript
misst dazu vier Reihen, jede in Oxigraph mit einem Speicher im
Arbeitsspeicher und wie tools/measure_scaling.py --chargen: Graph laden (bulk_load), R1 und R2
ausführen und ihre Tripel in den Speicher schreiben, dann die Abfragen.

Reihen (--reihen, in dieser Folge):
  chargen    Graphen aus tools/generate_lots.py mit N Chargen (--chargen, Seed --seed).
  wirkungen  Graphen aus tools/generate_lots.py bei festem N (--wirkungen-chargen); die Dichte der
             Störungen kommt aus --ausfuehrungen-je-stoerung (je Wert ein Graph).
  tiefe      kleiner Graph: ein Abschnitt auf einer betroffenen Relation befördert Charge L0, danach
             d Transformationen L0 → L1 → … → Ld, alle nach Beginn der Exposition (--tiefen). Mit
             Verzweigung b (--verzweigung) gehen von jeder Charge b Transformationen aus, der Baum hat
             b^d Blätter (--tiefen-verzweigt). Erklärt wird die tiefste Charge (das erste Blatt).
  topologie  Schichtnetz: Ursprünge → k Schichten der Breite w → Senken, alle Senken hoch kritisch.
             Jeder Knoten hat g Relationen zu zufälligen Knoten der nächsten Schicht; ein Knoten
             ohne Zulauf bekommt einen von einem zufälligen Knoten davor. Teilreihen über die Zahl der
             Relationen (--kanten, w wird passend gewählt), der zu ?at betroffenen Relationen und
             Knoten (--betroffen), der zu ?at nicht gültigen Wirkungen (--inaktiv) und der Ursprünge und
             Senken (--senken). Gegenprobe: I8 und die Größe des Hilfsgraphen gegen eine Breitensuche
             in Python auf derselben Datei; in den Teilreihen aus --ausfallvariante (Standard:
             betroffen) auch mit ?outageOnly true.

Je Graph laufen die Schritte in eigenen Prozessen, jeder mit Zeitlimit (--limit, für tiefe und
topologie --limit-klein) und Speichergrenze (--speicher-limit, GB) wie measure_scaling.limited (ganzer
Prozessbaum, unter macOS phys_footprint, je Sekunde geprüft):
  erzeugen    nur chargen und wirkungen: tools/generate_lots.py;
  regeln      Laden, R1, R2 (ihre Tripel kommen in den Speicher und in eine N-Triples-Datei); bei
              chargen und wirkungen auch die Wahl von ?at und der beiden Zielchargen (siehe unten);
  i8          Laden von Graph und abgeleiteten Tripeln, Hilfsgraph bauen (I8-helper-graph.rq,
              CONSTRUCT) und einfügen, dann I8 (I8-critical-sinks-without-unaffected-path.rq);
  erklaerung  Laden wie bei i8, dann explain-exposure.rq je Zielcharge.
Lesende Abfragen (Hilfsgraph-CONSTRUCT, I8, Erklärung) laufen bis zu --wiederholungen Mal, solange ein
Lauf kürzer als --wiederholen-bis Sekunden ist; die Tabellen nennen den Median, das JSON alle Läufe.
Speicher: größter RSS des Prozesses (ru_maxrss, wie die Spalte „Speicher (RSS)“ in E4) und die
größte je Sekunde gemessene phys_footprint des Prozessbaums.

Wahl in chargen und wirkungen (fest, aus den Daten):
  ?at          Mitte der Gültigkeit der Wirkung mit dem mittleren Beginn (Median von cspo:validFrom;
               bei gerader Zahl die frühere der beiden mittleren), auf die Minute abgerundet;
  exponiert    die erste Packungscharge (…-RCP, nach IRI), die R2 als exponiert ableitet und deren
               Rohkaffeecharge (…-GC) demselben Ereignis ausgesetzt ist (Weg über Röstung und
               Verpackung); sonst die erste exponierte Packungscharge;
  unexponiert  die erste Packungscharge ohne cspo:exposedTo; gibt es keine, die erste andere Charge
               ohne cspo:exposedTo.
In tiefe und topologie gilt ?at = 13.09.2026, 12:00 MESZ (der Wert in I8-helper-graph.rq).

Ein Schritt, der in einer (Teil-)Reihe an Zeit- oder Speichergrenze stößt, startet für deren übrige
Werte nicht mehr; die Listen laufen in der angegebenen Folge (aufsteigend gedacht). Die Abfragen werden
zu Beginn nach <aus>/abfragen kopiert (mit SHA-1); alle Schritte lesen diese Kopie. Ergebnisse:
<aus>/e4x-<reihe>.jsonl und .tsv, <aus>/e4x-lauf.json (Rechner, Versionen, Aufruf, Laufzeit),
Protokolle der Schritte in <aus>/protokolle. Graphen über 50 MB werden nach der Messung gelöscht
(--graphen-behalten); sie lassen sich aus N und Seed Byte für Byte neu erzeugen.

Aufruf: python3 tools/measure_e4_extra.py [--reihen chargen,wirkungen,tiefe,topologie] [--aus build/e4x]
            [--chargen 100,1000,10000,100000] [--seed 1]
            [--wirkungen-chargen 10000] [--ausfuehrungen-je-stoerung 1000,100,10,1]
            [--tiefen 1,2,4,8,16,32,64,128,256,512] [--verzweigung 2] [--tiefen-verzweigt 1,2,4,8,12,16]
            [--kanten 100,300,1000,3000,10000] [--basis-kanten 1000] [--betroffen 0,1,10,100,1000]
            [--inaktiv 0,100,1000,10000,100000] [--senken 1,10,30,100] [--schichten 10] [--grad 3]
            [--ursprung-senken 10] [--basis-betroffen 10] [--ausfallvariante betroffen]
            [--limit 1800] [--limit-klein 900] [--speicher-limit 16]
            [--wiederholungen 3] [--wiederholen-bis 10] [--graphen-behalten]
"""
import argparse
import hashlib
import json
import math
import os
import platform
import random
import re
import resource
import shutil
import statistics
import subprocess
import sys
import time
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
from measure_scaling import last_json, limited  # noqa: E402  (Zeit- und Speichergrenze wie in E4)

IND = ROOT / "indicators"
OUT = ROOT / "build" / "e4x"
GENERATOR = ROOT / "tools" / "generate_lots.py"
CSPO = "https://w3id.org/csp-o#"
RDF_TYPE = "http://www.w3.org/1999/02/22-rdf-syntax-ns#type"
XSD = "http://www.w3.org/2001/XMLSchema#"
SYN = "https://w3id.org/csp-o/example/e4x#"   # Einzeldinge der Reihen tiefe und topologie
QUERIES = {"R1": "R1-alternative-lanes.rq", "R2": "R2-exposure.rq", "I8H": "I8-helper-graph.rq",
           "I8": "I8-critical-sinks-without-unaffected-path.rq", "ERKL": "explain-exposure.rq"}
I8_VALUES = re.compile(r'VALUES \(\?at \?outageOnly\) \{ \("[^"]*"\^\^xsd:dateTime (?:true|false)\) \}')
TARGET_VALUES = re.compile(r"VALUES \?target \{[^}]*\}")
AT_FIXED = "2026-09-13T10:00:00Z"   # = 13.09.2026, 12:00 MESZ, der Wert in I8-helper-graph.rq
SERIES = ("chargen", "wirkungen", "tiefe", "topologie")
BIG_FILE = 50 * 2**20


def local(iri):
    return None if iri is None else str(iri).rsplit("#", 1)[-1].rsplit("/", 1)[-1]


def parse_dt(value):
    return datetime.fromisoformat(str(value).replace("Z", "+00:00"))


def fmt_dt(t):
    return t.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def peak_rss_mb():
    mem = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return round(mem / 2**20 if sys.platform == "darwin" else mem / 2**10)


def ints(text):
    return [int(float(x)) for x in text.split(",") if x.strip()]


# ---------------------------------------------------------------------------------------------------
#  Schritte in eigenen Prozessen
# ---------------------------------------------------------------------------------------------------

def read_queries(qdir):
    return {k: (Path(qdir) / v).read_text(encoding="utf-8") for k, v in QUERIES.items()}


def load_store(graph, derived=None):
    """Graph (und abgeleitete Tripel) in einen Oxigraph-Speicher im Arbeitsspeicher; (Speicher, s)."""
    import pyoxigraph as ox
    start = time.perf_counter()
    store = ox.Store()
    store.bulk_load(path=str(graph), format=ox.RdfFormat.N_TRIPLES)
    if derived and Path(derived).stat().st_size:
        store.bulk_load(path=str(derived), format=ox.RdfFormat.N_TRIPLES)
    return store, time.perf_counter() - start


def repeated(run, reps, until):
    """run() bis zu reps Mal, solange ein Lauf kürzer als until s ist; (Sekunden je Lauf, letztes Ergebnis)."""
    times, result = [], None
    for _ in range(max(1, reps)):
        start = time.perf_counter()
        result = run()
        times.append(time.perf_counter() - start)
        if times[-1] >= until:
            break
    return [round(t, 4) for t in times], result


SEL_IMPACTS = """PREFIX cspo: <https://w3id.org/csp-o#>
SELECT ?imp ?el ?vf ?vu ?type WHERE {
  ?imp cspo:impactOn ?el ; cspo:validFrom ?vf .
  OPTIONAL { ?imp cspo:validUntil ?vu }
  OPTIONAL { ?imp a ?type }
}"""
SEL_EXPOSED_PACKS = """PREFIX cspo: <https://w3id.org/csp-o#>
SELECT ?lot ?e WHERE { ?lot a cspo:MaterialLot ; cspo:exposedTo ?e . FILTER (STRENDS(STR(?lot), "-RCP")) }"""
SEL_UNEXPOSED_LOT = """PREFIX cspo: <https://w3id.org/csp-o#>
SELECT ?lot WHERE {
  ?lot a cspo:MaterialLot .
  FILTER NOT EXISTS { ?lot cspo:exposedTo ?e }
  BIND (IF(STRENDS(STR(?lot), "-RCP"), 0, 1) AS ?rank)
} ORDER BY ?rank ?lot LIMIT 1"""


def choose(store):
    """?at und Zielchargen eines Graphen aus generate_lots.py (Regeln siehe Kopf)."""
    import pyoxigraph as ox
    imps = {}
    for s in store.query(SEL_IMPACTS):
        i = imps.setdefault(s["imp"].value, {"iri": s["imp"].value, "el": set(), "types": set(),
                                             "vf": parse_dt(s["vf"].value),
                                             "vu": parse_dt(s["vu"].value) if s["vu"] is not None else None})
        i["el"].add(s["el"].value)
        if s["type"] is not None:
            i["types"].add(s["type"].value)
    out = {"wirkungen": len(imps)}
    if imps:
        order = sorted(imps.values(), key=lambda i: (i["vf"], i["iri"]))
        m = order[(len(order) - 1) // 2]
        end = m["vu"] if m["vu"] is not None else m["vf"] + timedelta(hours=2)
        at = m["vf"] + (end - m["vf"]) / 2
        at = at.replace(second=0, microsecond=0)
        active = [i for i in order if i["vf"] <= at and (i["vu"] is None or at < i["vu"]) and i["types"]]
        out.update({"at": fmt_dt(at), "at_wirkung": local(m["iri"]), "at_element": sorted(local(e) for e in m["el"]),
                    "aktiv_at": len(active),
                    "aktiv_at_elemente": dict(Counter(local(e) for i in active for e in i["el"]).most_common()),
                    "aktiv_at_arten": dict(Counter(local(t) for i in active for t in i["types"]).most_common())})
    exposed = defaultdict(set)
    for s in store.query(SEL_EXPOSED_PACKS):
        exposed[s["lot"].value].add(s["e"].value)
    out["packungen_exponiert"] = len(exposed)
    target = event = None
    via = CSPO + "exposedTo"
    for lot in sorted(exposed):
        gc = ox.NamedNode(lot[:-len("-RCP")] + "-GC")
        hit = [e for e in sorted(exposed[lot])
               if ox.Quad(gc, ox.NamedNode(via), ox.NamedNode(e), ox.DefaultGraph()) in store]
        if hit:
            target, event = lot, hit[0]
            out["ziel_regel"] = "Packung, deren Rohkaffeecharge demselben Ereignis ausgesetzt ist"
            break
    if target is None and exposed:
        target = sorted(exposed)[0]
        event = sorted(exposed[target])[0]
        out["ziel_regel"] = "erste exponierte Packung (keine mit exponierter Rohkaffeecharge)"
    out["ziel_exponiert"] = target
    out["ziel_ereignisse"] = sorted(local(e) for e in exposed.get(target, ())) if target else []
    out["ziel_ereignis_gewaehlt"] = local(event)
    row = next(iter(store.query(SEL_UNEXPOSED_LOT)), None)
    out["ziel_unexponiert"] = row["lot"].value if row is not None else None
    return out


def child_rules(graph, derived, qdir, select):
    """Schritt regeln: Laden, R1, R2 (Tripel in den Speicher und nach derived), optional Auswahl."""
    import pyoxigraph as ox
    q = read_queries(qdir)
    store, t_load = load_store(graph)
    out = {"laden_s": round(t_load, 3), "tripel": len(store), "zeiten_s": {}, "anzahl": {}}
    every = set()
    for name in ("R1", "R2"):
        start = time.perf_counter()
        res = {(x.subject, x.predicate, x.object) for x in store.query(q[name])}
        store.extend(ox.Quad(s, p, o, ox.DefaultGraph()) for s, p, o in res)
        out["zeiten_s"][name] = round(time.perf_counter() - start, 4)
        out["anzahl"][name] = len(res)
        every |= res
    ox.serialize((ox.Triple(s, p, o) for s, p, o in every), output=str(derived), format=ox.RdfFormat.N_TRIPLES)
    out["tripel_mit_regeln"] = len(store)
    if select:
        start = time.perf_counter()
        out["auswahl"] = choose(store)
        out["auswahl_s"] = round(time.perf_counter() - start, 3)
    out["speicher_mb"] = peak_rss_mb()
    return out


def child_i8(graph, derived, qdir, at, outage, reps, until):
    """Schritt i8: Hilfsgraph bauen und einfügen, dann I8 (wie i8() in tests/test_indicators.py)."""
    import pyoxigraph as ox
    q = read_queries(qdir)
    helper_q, n = I8_VALUES.subn(f'VALUES (?at ?outageOnly) {{ ("{at}"^^xsd:dateTime {outage}) }}', q["I8H"], count=1)
    if n != 1:
        raise SystemExit("I8-helper-graph.rq: Zeile VALUES (?at ?outageOnly) nicht gefunden")
    store, t_load = load_store(graph, derived)
    out = {"laden_s": round(t_load, 3), "tripel_im_speicher": len(store), "at": at, "nur_ausfall": outage == "true"}
    t_construct, raw = repeated(lambda: list(store.query(helper_q)), reps, until)
    start = time.perf_counter()
    helper = {(t.subject, t.predicate, t.object) for t in raw}
    store.extend(ox.Quad(s, p, o, ox.DefaultGraph()) for s, p, o in helper)
    t_insert = time.perf_counter() - start
    preds = Counter(local(p.value) for _, p, _ in helper)
    t_i8, rows = repeated(lambda: [(s["net"].value, s["sink"].value) for s in store.query(q["I8"])], reps, until)
    out.update({"hilfsgraph_konstrukt_s": t_construct, "hilfsgraph_einfuegen_s": round(t_insert, 4),
                "hilfsgraph_zeilen": len(raw), "hilfsgraph_tripel": len(helper), "hilfsgraph_praedikate": dict(preds),
                "i8_s": t_i8, "i8_zeilen": len(rows), "i8_ergebnis": sorted(rows)[:1000],
                "speicher_mb": peak_rss_mb()})
    return out


def summarize_explanation(names, rows):
    idx = {n: i for i, n in enumerate(names)}

    def v(row, name):
        t = row[idx[name]] if name in idx else None
        return None if t is None else t.value
    steps = Counter(v(r, "step") for r in rows)
    derivations = [(local(v(r, "activity")), local(v(r, "input")), local(v(r, "output")))
                   for r in rows if v(r, "step") == "2 derivation"]
    exposures = sorted({(local(v(r, "event")), local(v(r, "element")), local(v(r, "activity")), local(v(r, "input")))
                        for r in rows if v(r, "step") == "1 exposure"})
    return {"zeilen": len(rows), "verschieden": len({tuple(None if t is None else str(t) for t in r) for r in rows}),
            "exposure": steps.get("1 exposure", 0), "derivation": steps.get("2 derivation", 0),
            "ableitungen_verschieden": len(set(derivations)), "ableitungen": sorted(set(derivations))[:60],
            "expositionen": exposures[:30], "ereignisse": sorted({local(v(r, "event")) for r in rows})[:30],
            "spalten": names}


def child_explain(graph, derived, qdir, reps, until, targets):
    """Schritt erklaerung: explain-exposure.rq je Zielcharge."""
    q = read_queries(qdir)
    store, t_load = load_store(graph, derived)
    out = {"laden_s": round(t_load, 3), "tripel_im_speicher": len(store), "ziele": []}
    for target in targets:
        text, n = TARGET_VALUES.subn(f"VALUES ?target {{ <{target}> }}", q["ERKL"], count=1)
        if n != 1:
            raise SystemExit("explain-exposure.rq: Zeile VALUES ?target nicht gefunden")

        def run():
            res = store.query(text)
            names = [v.value for v in res.variables]
            return names, [tuple(s[n] for n in names) for s in res]
        times, (names, rows) = repeated(run, reps, until)
        out["ziele"].append({"ziel": target, "s": times} | summarize_explanation(names, rows))
    out["speicher_mb"] = peak_rss_mb()
    return out


# ---------------------------------------------------------------------------------------------------
#  Synthetische Graphen: Genealogie (tiefe) und Schichtnetz (topologie)
# ---------------------------------------------------------------------------------------------------

class NT:
    """Schreibt N-Triples gepuffert."""

    def __init__(self, path):
        self.fh = open(path, "w", encoding="utf-8")
        self.buf, self.n = [], 0

    def t(self, s, p, o):
        self.buf.append(f"{s} {p} {o} .\n")
        self.n += 1
        if len(self.buf) >= 100000:
            self.fh.write("".join(self.buf))
            self.buf = []

    def close(self):
        self.fh.write("".join(self.buf))
        self.fh.close()
        return self.n


def S(x):
    return f"<{SYN}{x}>"


def C(x):
    return f"<{CSPO}{x}>"


A = f"<{RDF_TYPE}>"


def lit_dt(t):
    return f'"{fmt_dt(t)}"^^<{XSD}dateTime>'


def depth_graph(path, d, b):
    """Genealogie der Tiefe d mit Verzweigung b; gibt Zählung, Zielcharge und erwartete Ableitungen zurück.
    Ein Abschnitt (11.09. 12:00 bis 12.09. 12:00 UTC) auf einer Relation, die vom 12.09. 00:00 UTC an drei
    Tage ausfällt, befördert L0-0. Die Transformationen der Ebene i beginnen i Stunden nach Ende des
    Abschnitts und dauern 30 min; von jeder Charge der Ebene i−1 gehen b aus (je eine Ein- und Ausgabe)."""
    w = NT(path)
    t0 = datetime(2026, 9, 12, tzinfo=timezone.utc)
    w.t(S("Net"), A, C("SupplyNetwork"))
    w.t(S("Net"), C("hasLane"), S("Lane"))
    w.t(S("Lane"), A, C("Lane"))
    w.t(S("Lane"), C("fromNode"), S("NA"))
    w.t(S("Lane"), C("toNode"), S("NB"))
    w.t(S("NA"), A, C("Node"))
    w.t(S("NB"), A, C("Node"))
    w.t(S("Event"), A, C("InfrastructureClosure"))
    w.t(S("Impact"), A, C("Outage"))
    w.t(S("Impact"), C("impactOf"), S("Event"))
    w.t(S("Impact"), C("impactOn"), S("Lane"))
    w.t(S("Impact"), C("impactBasis"), C("ObservedImpact"))
    w.t(S("Impact"), C("validFrom"), lit_dt(t0))
    w.t(S("Impact"), C("validUntil"), lit_dt(t0 + timedelta(days=3)))
    w.t(S("Leg"), A, C("TransportLeg"))
    w.t(S("Leg"), C("executesLane"), S("Lane"))
    w.t(S("Leg"), C("startTime"), lit_dt(t0 - timedelta(hours=12)))
    w.t(S("Leg"), C("endTime"), lit_dt(t0 + timedelta(hours=12)))
    w.t(S("Leg"), C("transportsGoods"), S("L0-0"))
    w.t(S("L0-0"), A, C("MaterialLot"))
    level, lots, steps = [0], 1, 0
    for i in range(1, d + 1):
        nxt = []
        start = t0 + timedelta(hours=12 + i)
        for k in level:
            for j in range(b):
                c = k * b + j
                tr, out = S(f"T{i}-{c}"), S(f"L{i}-{c}")
                w.t(tr, A, C("TransformationActivity"))
                w.t(tr, C("hasMaterialInput"), S(f"L{i - 1}-{k}"))
                w.t(tr, C("hasMaterialOutput"), out)
                w.t(tr, C("startTime"), lit_dt(start))
                w.t(tr, C("endTime"), lit_dt(start + timedelta(minutes=30)))
                w.t(out, A, C("MaterialLot"))
                nxt.append(c)
                steps += 1
        lots += len(nxt)
        level = nxt
    triples = w.close()
    expected = sorted((f"T{i}-0", f"L{i - 1}-0", f"L{i}-0") for i in range(1, d + 1))
    return {"tripel": triples, "chargen": lots, "transformationen": steps, "ziel": f"{SYN}L{d}-0",
            "erwartet_exponiert": 2 + steps, "erwartet_ableitungen": expected}


def layered(o, s, k, w, g, seed):
    """Schichten und Relationen des Schichtnetzes (fest für gleiche Parameter)."""
    rng = random.Random(f"topologie-{seed}-{o}-{s}-{k}-{w}-{g}")
    layers = [[f"O{j}" for j in range(o)]] + [[f"M{i}-{j}" for j in range(w)] for i in range(1, k + 1)] + \
             [[f"S{j}" for j in range(s)]]
    lanes = []
    for i in range(len(layers) - 1):
        src, dst = layers[i], layers[i + 1]
        reached = set()
        for a in src:
            for b in rng.sample(dst, min(g, len(dst))):
                lanes.append((a, b))
                reached.add(b)
        for b in dst:
            if b not in reached:
                lanes.append((rng.choice(src), b))
    return layers, lanes


def width_for(lanes, o, s, k, g, seed):
    """Breite w, mit der das Schichtnetz am nächsten an `lanes` Relationen liegt."""
    est = max(1, round((lanes / g - o) / k))
    best = None
    for w in sorted({max(1, est - 1), est, est + 1}):
        n = len(layered(o, s, k, w, g, seed)[1])
        score = abs(math.log(n / lanes))
        if best is None or score < best[0]:
            best = (score, w)
    return best[1]


def topology_graph(path, o, s, k, w, g, active, inactive, seed, at):
    """Schichtnetz mit Wirkungen: `active` verschiedene Elemente (Relationen oder Knoten) sind zu at
    betroffen (je mit Wahrscheinlichkeit ½ Ausfall oder Kapazitätsminderung), `inactive` Wirkungen liegen
    ganz vor oder nach at. Gibt die Zählung zurück."""
    layers, lanes = layered(o, s, k, w, g, seed)
    rng = random.Random(f"wirkungen-{seed}-{o}-{s}-{k}-{w}-{g}-{active}-{inactive}")
    nodes = [n for layer in layers for n in layer]
    elements = [f"R{i}" for i in range(len(lanes))] + nodes
    at = parse_dt(at)
    imps = []
    for idx in rng.sample(range(len(elements)), min(active, len(elements))):
        kind = "Outage" if rng.random() < 0.5 else "CapacityReduction"
        imps.append((elements[idx], kind, at - timedelta(minutes=rng.randint(60, 72 * 60)),
                     at + timedelta(minutes=rng.randint(60, 72 * 60))))
    for _ in range(inactive):
        el = elements[rng.randrange(len(elements))]
        kind = "Outage" if rng.random() < 0.5 else "CapacityReduction"
        dur = timedelta(minutes=rng.randint(60, 72 * 60))
        if rng.random() < 0.5:
            vu = at - timedelta(minutes=rng.randint(0, 240 * 60))
            imps.append((el, kind, vu - dur, vu))
        else:
            vf = at + timedelta(minutes=rng.randint(1, 240 * 60))
            imps.append((el, kind, vf, vf + dur))
    wr = NT(path)
    net = S("TopoNet")
    wr.t(net, A, C("SupplyNetwork"))
    for j, layer in enumerate(layers):
        cls = "SourceNode" if j == 0 else "SinkNode" if j == len(layers) - 1 else "Node"
        for n in layer:
            wr.t(S(n), A, C(cls))
    for n in layers[-1]:
        wr.t(S(f"Rating-{n}"), A, C("CriticalityRating"))
        wr.t(S(f"Rating-{n}"), C("ratesEntity"), S(n))
        wr.t(S(f"Rating-{n}"), C("hasCriticalityLevel"), C("CriticalityHigh"))
    for i, (a, b) in enumerate(lanes):
        wr.t(net, C("hasLane"), S(f"R{i}"))
        wr.t(S(f"R{i}"), A, C("Lane"))
        wr.t(S(f"R{i}"), C("fromNode"), S(a))
        wr.t(S(f"R{i}"), C("toNode"), S(b))
    for i, (el, kind, vf, vu) in enumerate(imps):
        wr.t(S(f"E{i}"), A, C("DisruptiveEvent"))
        wr.t(S(f"W{i}"), A, C(kind))
        wr.t(S(f"W{i}"), C("impactOf"), S(f"E{i}"))
        wr.t(S(f"W{i}"), C("impactOn"), S(el))
        wr.t(S(f"W{i}"), C("impactBasis"), C("ObservedImpact"))
        wr.t(S(f"W{i}"), C("validFrom"), lit_dt(vf))
        wr.t(S(f"W{i}"), C("validUntil"), lit_dt(vu))
    return {"tripel": wr.close(), "knoten": len(nodes), "kanten": len(lanes), "ursprung": o, "senken": s,
            "schichten": k, "breite": w, "grad": g, "wirkungen_aktiv": min(active, len(elements)),
            "wirkungen_inaktiv": inactive}


def bfs_expected(path, at, outage_only):
    """Gegenprobe zu I8, unabhängig von SPARQL: liest die N-Triples-Datei und rechnet je Netz mit
    Breitensuche, was I8 melden muss, und wie viele Tripel der Hilfsgraph hat. Gleiche Lesart wie
    I8-helper-graph.rq: betroffen ist ein Element, auf dem eine Wirkung mit Typ zu at gilt
    (validFrom ≤ at < validUntil; mit outage_only nur cspo:Outage); eine Relation ist frei, wenn weder sie
    noch ihre beiden Knoten betroffen sind; Ursprung = Knoten ohne Zulauf im Netz."""
    import pyoxigraph as ox
    at = parse_dt(at)
    net_lanes, frm, to = defaultdict(set), {}, {}
    on, vf, vu, types = defaultdict(set), {}, {}, defaultdict(set)
    rates, level = {}, {}
    for t in ox.parse(path=str(path), format=ox.RdfFormat.N_TRIPLES):
        s, p, o = t.subject.value, t.predicate.value, t.object.value
        if p == CSPO + "hasLane":
            net_lanes[s].add(o)
        elif p == CSPO + "fromNode":
            frm[s] = o
        elif p == CSPO + "toNode":
            to[s] = o
        elif p == CSPO + "impactOn":
            on[s].add(o)
        elif p == CSPO + "validFrom":
            vf[s] = parse_dt(o)
        elif p == CSPO + "validUntil":
            vu[s] = parse_dt(o)
        elif p == RDF_TYPE:
            types[s].add(o)
        elif p == CSPO + "ratesEntity":
            rates[s] = o
        elif p == CSPO + "hasCriticalityLevel":
            level[s] = o
    affected = set()
    for imp, els in on.items():
        if imp in vf and vf[imp] <= at and (imp not in vu or at < vu[imp]) and types[imp] and \
                (not outage_only or CSPO + "Outage" in types[imp]):
            affected |= els
    critical = {e for r, e in rates.items() if level.get(r) == CSPO + "CriticalityHigh"}
    found, helper = set(), 0

    def reach(starts, succ):
        seen, todo = set(), list(starts)
        while todo:
            u = todo.pop()
            for v in succ.get(u, ()):
                if v not in seen:
                    seen.add(v)
                    todo.append(v)
        return seen
    for net, lanes in net_lanes.items():
        succ, free = defaultdict(set), defaultdict(set)
        nodes, heads = set(), set()
        for l in lanes:
            a, b = frm[l], to[l]
            nodes |= {a, b}
            heads.add(b)
            succ[a].add(b)
            if not ({l, a, b} & affected):
                free[a].add(b)
        origins = {frm[l] for l in lanes} - heads
        free_origins = origins - affected
        r_all, r_free = reach(origins, succ), reach(free_origins, free)
        found |= {(net, x) for x in critical if x in nodes and x in r_all and x not in r_free}
        helper += 2 * len(nodes) + sum(map(len, succ.values())) + sum(map(len, free.values())) + \
            len(origins) + len(free_origins)
    return {"i8": sorted(found), "hilfsgraph_tripel": helper, "betroffen": len(affected)}


# ---------------------------------------------------------------------------------------------------
#  Ablauf
# ---------------------------------------------------------------------------------------------------

def med(times):
    return round(statistics.median(times), 6) if times else None


def fmt(x, digits=3):
    if x is None:
        return "–"
    if isinstance(x, str):
        return x
    return f"{x:.{digits}f}"


class Runner:
    def __init__(self, a, out):
        self.a, self.out = a, out
        self.mem_mb = a.speicher_limit * 1024
        self.exceeded = {}   # (Reihe, Schritt) → (Wert, Grund)
        (out / "protokolle").mkdir(parents=True, exist_ok=True)

    def step(self, series, name, label, cmd, limit):
        """Ein Schritt in eigenem Prozess; Ergebnis mit status, Wandzeit, Speicherspitze und JSON des Schritts."""
        key = (series, name)
        if key in self.exceeded:
            value, why = self.exceeded[key]
            return {"status": f"übersprungen ({why} bei {value})"}, ""
        log = self.out / "protokolle" / f"{series}-{name}-{label}.log"
        secs, rc, text, peak = limited(cmd, limit, self.mem_mb, log)
        r = {"wand_s": round(secs, 1), "speicher_spitze_mb": peak}
        if rc not in ("Zeitlimit", "Speicherlimit", 0) and re.search(r"MemoryError", text):
            rc = "Speicherlimit"
        if rc in ("Zeitlimit", "Speicherlimit"):
            self.exceeded[key] = (label, rc)
            r["status"] = rc
        elif rc != 0:
            r["status"] = f"Fehler (Rückgabe {rc}, siehe protokolle/{log.name})"
        else:
            r["status"] = "ok"
            r |= last_json(text) or {}
        return r, text

    def child(self, *args):
        return [sys.executable, "-I", str(Path(__file__).resolve()), *map(str, args)]


class Table:
    """JSONL und TSV einer Reihe, Zeile für Zeile geschrieben."""

    def __init__(self, out, series, columns):
        self.jsonl, self.tsv = out / f"e4x-{series}.jsonl", out / f"e4x-{series}.tsv"
        self.columns = columns
        self.jsonl.write_text("", encoding="utf-8")
        self.tsv.write_text("\t".join(columns) + "\n", encoding="utf-8")

    def add(self, record, row):
        with self.jsonl.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(record, ensure_ascii=False) + "\n")
        with self.tsv.open("a", encoding="utf-8") as fh:
            fh.write("\t".join("" if row.get(c) is None else str(row.get(c)) for c in self.columns) + "\n")


def cleanup(a, *paths):
    if a.graphen_behalten:
        return
    for p in paths:
        if p.exists() and p.stat().st_size > BIG_FILE:
            p.unlink()


def status_of(r):
    return r.get("status", "–") if isinstance(r, dict) else "–"


LOT_COLUMNS = ["N", "ausfuehrungen_je_stoerung", "tripel", "wirkungen", "at", "at_wirkung", "aktiv_at", "laden_s",
               "r1_s", "r1_tripel", "r2_s", "r2_tripel", "hilfsgraph_konstrukt_s", "hilfsgraph_einfuegen_s",
               "hilfsgraph_tripel", "i8_s", "i8_zeilen", "ziel_exponiert", "ziel_ereignisse", "erkl_exp_s",
               "erkl_exp_zeilen", "erkl_exp_exposure", "erkl_exp_derivation", "erkl_exp_verschieden",
               "ziel_unexponiert", "erkl_unexp_s", "erkl_unexp_zeilen", "speicher_regeln_mb", "speicher_i8_mb",
               "speicher_erkl_mb", "status_regeln", "status_i8", "status_erkl"]


def lot_series(run, a, series, configs, table, gdir, qdir):
    for n, per in configs:
        label = f"N{n}-a{per}"
        nt = gdir / f"lots-{n}-a{per}-s{a.seed}.nt"
        der = gdir / f"lots-{n}-a{per}-s{a.seed}-abgeleitet.nt"
        rec = {"reihe": series, "N": n, "ausfuehrungen_je_stoerung": per, "seed": a.seed}
        row = {"N": n, "ausfuehrungen_je_stoerung": per}
        r, text = run.step(series, "erzeugen", label,
                           [sys.executable, "-I", str(GENERATOR), str(n), str(nt), "--seed", str(a.seed),
                            "--ausfuehrungen-je-stoerung", str(per)], a.limit)
        r["zaehlung"] = dict(line.split(": ", 1) for line in text.splitlines() if ": " in line)
        rec["erzeugen"] = r
        if r["status"] != "ok":
            table.add(rec, row | {"status_regeln": "nicht gestartet (Erzeugung " + r["status"] + ")"})
            print(f"{series} {label}: Erzeugung {r['status']}", flush=True)
            continue
        row["tripel"] = r["zaehlung"].get("Tripel")
        rg, _ = run.step(series, "regeln", label, run.child("--regeln-eins", nt, der, qdir, "--auswahl"), a.limit)
        rec["regeln"] = rg
        row["status_regeln"] = status_of(rg)
        if rg["status"] == "ok":
            sel = rg["auswahl"]
            row.update({"laden_s": rg["laden_s"], "r1_s": rg["zeiten_s"]["R1"], "r1_tripel": rg["anzahl"]["R1"],
                        "r2_s": rg["zeiten_s"]["R2"], "r2_tripel": rg["anzahl"]["R2"], "wirkungen": sel["wirkungen"],
                        "at": sel.get("at"), "at_wirkung": sel.get("at_wirkung"), "aktiv_at": sel.get("aktiv_at"),
                        "ziel_exponiert": local(sel["ziel_exponiert"]), "ziel_ereignisse": ",".join(sel["ziel_ereignisse"]),
                        "ziel_unexponiert": local(sel["ziel_unexponiert"]), "speicher_regeln_mb": rg["speicher_mb"]})
            i8, _ = run.step(series, "i8", label, run.child("--i8-eins", nt, der, qdir, sel["at"], "false",
                                                             a.wiederholungen, a.wiederholen_bis), a.limit)
            rec["i8"] = i8
            row["status_i8"] = status_of(i8)
            if i8["status"] == "ok":
                row.update({"hilfsgraph_konstrukt_s": med(i8["hilfsgraph_konstrukt_s"]),
                            "hilfsgraph_einfuegen_s": i8["hilfsgraph_einfuegen_s"],
                            "hilfsgraph_tripel": i8["hilfsgraph_tripel"], "i8_s": med(i8["i8_s"]),
                            "i8_zeilen": i8["i8_zeilen"], "speicher_i8_mb": i8["speicher_mb"]})
            targets = [t for t in (sel["ziel_exponiert"], sel["ziel_unexponiert"]) if t]
            if targets:
                ex, _ = run.step(series, "erklaerung", label, run.child("--erklaerung-eins", nt, der, qdir,
                                                                         a.wiederholungen, a.wiederholen_bis, *targets),
                                 a.limit)
                rec["erklaerung"] = ex
                row["status_erkl"] = status_of(ex)
                if ex["status"] == "ok":
                    row["speicher_erkl_mb"] = ex["speicher_mb"]
                    for z in ex["ziele"]:
                        tag = "exp" if z["ziel"] == sel["ziel_exponiert"] else "unexp"
                        row.update({f"erkl_{tag}_s": med(z["s"]), f"erkl_{tag}_zeilen": z["zeilen"]})
                        if tag == "exp":
                            row.update({"erkl_exp_exposure": z["exposure"], "erkl_exp_derivation": z["derivation"],
                                        "erkl_exp_verschieden": z["verschieden"]})
        table.add(rec, row)
        print(f"{series} N={n} a={per}: {row.get('tripel')} Tripel, {row.get('wirkungen')} Wirkungen, "
              f"?at {row.get('at')} ({row.get('aktiv_at')} aktiv) | R2 {fmt(row.get('r2_s'), 2)} s "
              f"({row.get('r2_tripel')}) [{row['status_regeln']}] | Hilfsgraph {fmt(row.get('hilfsgraph_konstrukt_s'))}"
              f"+{fmt(row.get('hilfsgraph_einfuegen_s'))} s ({row.get('hilfsgraph_tripel')}), I8 {fmt(row.get('i8_s'))} s "
              f"({row.get('i8_zeilen')}) [{row.get('status_i8', '–')}] | Erklärung {row.get('ziel_exponiert')} "
              f"{fmt(row.get('erkl_exp_s'))} s ({row.get('erkl_exp_zeilen')} Zeilen: {row.get('erkl_exp_exposure')} + "
              f"{row.get('erkl_exp_derivation')}), {row.get('ziel_unexponiert')} {fmt(row.get('erkl_unexp_s'))} s "
              f"({row.get('erkl_unexp_zeilen')}) [{row.get('status_erkl', '–')}]", flush=True)
        cleanup(a, nt, der)


DEPTH_COLUMNS = ["variante", "tiefe", "verzweigung", "chargen", "transformationen", "tripel", "laden_s", "r2_s",
                 "r2_tripel", "r2_erwartet", "ziel", "erkl_s", "erkl_zeilen", "erkl_exposure", "erkl_derivation",
                 "erwartet_derivation", "ableitungen_wie_erwartet", "speicher_regeln_mb", "speicher_erkl_mb",
                 "status_regeln", "status_erkl"]


def depth_series(run, a, table, gdir, qdir):
    configs = [(d, 1) for d in a.tiefen] + [(d, a.verzweigung) for d in a.tiefen_verzweigt]
    for d, b in configs:
        variant = "linear" if b == 1 else f"verzweigt b={b}"
        label = f"d{d}-b{b}"
        nt, der = gdir / f"tiefe-{label}.nt", gdir / f"tiefe-{label}-abgeleitet.nt"
        info = depth_graph(nt, d, b)
        rec = {"reihe": "tiefe", "tiefe": d, "verzweigung": b, "graph": info}
        row = {"variante": variant, "tiefe": d, "verzweigung": b, "chargen": info["chargen"],
               "transformationen": info["transformationen"], "tripel": info["tripel"],
               "r2_erwartet": info["erwartet_exponiert"], "ziel": local(info["ziel"]), "erwartet_derivation": d}
        series = f"tiefe-{'linear' if b == 1 else 'b' + str(b)}"
        rg, _ = run.step(series, "regeln", label, run.child("--regeln-eins", nt, der, qdir), a.limit_klein)
        rec["regeln"] = rg
        row["status_regeln"] = status_of(rg)
        if rg["status"] == "ok":
            row.update({"laden_s": rg["laden_s"], "r2_s": rg["zeiten_s"]["R2"], "r2_tripel": rg["anzahl"]["R2"],
                        "speicher_regeln_mb": rg["speicher_mb"]})
            ex, _ = run.step(series, "erklaerung", label, run.child("--erklaerung-eins", nt, der, qdir, a.wiederholungen,
                                                                     a.wiederholen_bis, info["ziel"]), a.limit_klein)
            rec["erklaerung"] = ex
            row["status_erkl"] = status_of(ex)
            if ex["status"] == "ok":
                z = ex["ziele"][0]
                # genau eine Zeile „exposure“ und d verschiedene Zeilen „derivation“, und zwar die Schritte
                # auf dem Weg L0-0 → … → Ld-0 (die Liste im JSON ist nach 60 Einträgen gekürzt)
                same = d > 60 or sorted(map(tuple, z["ableitungen"])) == [tuple(x) for x in info["erwartet_ableitungen"]]
                row.update({"erkl_s": med(z["s"]), "erkl_zeilen": z["zeilen"], "erkl_exposure": z["exposure"],
                            "erkl_derivation": z["derivation"], "speicher_erkl_mb": ex["speicher_mb"],
                            "ableitungen_wie_erwartet": z["exposure"] == 1 and z["derivation"] == d and
                            z["ableitungen_verschieden"] == d and same})
        table.add(rec, row)
        print(f"tiefe {variant} d={d}: {info['chargen']} Chargen, {info['tripel']} Tripel | R2 {fmt(row.get('r2_s'))} s "
              f"({row.get('r2_tripel')}/{info['erwartet_exponiert']}) [{row['status_regeln']}] | Erklärung "
              f"{row['ziel']} {fmt(row.get('erkl_s'))} s ({row.get('erkl_exposure')} + {row.get('erkl_derivation')} "
              f"Zeilen, erwartet 1 + {d}) [{row.get('status_erkl', '–')}]", flush=True)
        cleanup(a, nt, der)


TOPO_COLUMNS = ["teilreihe", "ursprung", "senken", "schichten", "breite", "grad", "knoten", "kanten",
                "wirkungen_aktiv", "wirkungen_inaktiv", "tripel", "laden_s", "hilfsgraph_konstrukt_s",
                "hilfsgraph_einfuegen_s", "hilfsgraph_tripel", "hilfsgraph_erwartet", "i8_s", "i8_zeilen", "bfs_zeilen",
                "gleich", "ausfall_hilfsgraph_konstrukt_s", "ausfall_i8_s", "ausfall_i8_zeilen", "ausfall_bfs_zeilen",
                "ausfall_gleich", "speicher_i8_mb", "status_i8", "status_ausfall"]


def topology_series(run, a, table, gdir, qdir):
    o0, k, g = a.ursprung_senken, a.schichten, a.grad
    w0 = width_for(a.basis_kanten, o0, o0, k, g, a.seed)
    subs = [("kanten", [(o0, o0, width_for(n, o0, o0, k, g, a.seed), a.basis_betroffen, 0) for n in a.kanten]),
            ("betroffen", [(o0, o0, w0, x, 0) for x in a.betroffen]),
            ("inaktiv", [(o0, o0, w0, a.basis_betroffen, x) for x in a.inaktiv]),
            ("senken", [(x, x, w0, a.basis_betroffen, 0) for x in a.senken])]
    for sub, configs in subs:
        for o, s, w, act, inact in configs:
            label = f"{sub}-o{o}-s{s}-k{k}-w{w}-g{g}-a{act}-i{inact}"
            nt, der = gdir / f"topo-{label}.nt", gdir / f"topo-{label}-abgeleitet.nt"
            info = topology_graph(nt, o, s, k, w, g, act, inact, a.seed, AT_FIXED)
            rec = {"reihe": "topologie", "teilreihe": sub, "graph": info, "at": AT_FIXED}
            row = {"teilreihe": sub} | {c: info.get(c) for c in ("ursprung", "senken", "schichten", "breite", "grad",
                                                                  "knoten", "kanten", "wirkungen_aktiv",
                                                                  "wirkungen_inaktiv", "tripel")}
            series = f"topologie-{sub}"
            rg, _ = run.step(series, "regeln", label, run.child("--regeln-eins", nt, der, qdir), a.limit_klein)
            rec["regeln"] = rg
            for outage in ("false",) + (("true",) if sub in a.ausfallvariante else ()):
                tag = "" if outage == "false" else "ausfall_"
                if tag and row.get("status_i8") != "ok":
                    row["status_ausfall"] = f"nicht gestartet (i8: {row.get('status_i8')})"
                    continue
                expect = bfs_expected(nt, AT_FIXED, outage == "true")
                rec[f"{tag}bfs"] = expect
                derived = der if rg["status"] == "ok" else ""
                i8, _ = run.step(series, f"i8{'-ausfall' if outage == 'true' else ''}", label,
                                 run.child("--i8-eins", nt, derived, qdir, AT_FIXED, outage, a.wiederholungen,
                                           a.wiederholen_bis), a.limit_klein)
                rec[f"{tag}i8"] = i8
                row["status_i8" if not tag else "status_ausfall"] = status_of(i8)
                row[f"{tag}bfs_zeilen"] = len(expect["i8"])
                if i8["status"] == "ok":
                    same = [list(x) for x in expect["i8"]] == [list(x) for x in i8["i8_ergebnis"]] and \
                        expect["hilfsgraph_tripel"] == i8["hilfsgraph_tripel"]
                    row.update({f"{tag}hilfsgraph_konstrukt_s": med(i8["hilfsgraph_konstrukt_s"]),
                                f"{tag}i8_s": med(i8["i8_s"]), f"{tag}i8_zeilen": i8["i8_zeilen"], f"{tag}gleich": same})
                    if not tag:
                        row.update({"laden_s": i8["laden_s"], "hilfsgraph_einfuegen_s": i8["hilfsgraph_einfuegen_s"],
                                    "hilfsgraph_tripel": i8["hilfsgraph_tripel"],
                                    "hilfsgraph_erwartet": expect["hilfsgraph_tripel"],
                                    "speicher_i8_mb": i8["speicher_mb"]})
            table.add(rec, row)
            print(f"topologie {sub}: o={o} s={s} k={k} w={w} g={g}, {info['kanten']} Relationen, {info['knoten']} Knoten, "
                  f"{act} aktiv/{inact} inaktiv | Hilfsgraph {fmt(row.get('hilfsgraph_konstrukt_s'))}+"
                  f"{fmt(row.get('hilfsgraph_einfuegen_s'))} s ({row.get('hilfsgraph_tripel')}/"
                  f"{row.get('hilfsgraph_erwartet')}), I8 {fmt(row.get('i8_s'))} s ({row.get('i8_zeilen')}, BFS "
                  f"{row.get('bfs_zeilen')}, gleich {row.get('gleich')}) [{row.get('status_i8')}] | Ausfallvariante "
                  f"I8 {fmt(row.get('ausfall_i8_s'))} s ({row.get('ausfall_i8_zeilen')}, BFS {row.get('ausfall_bfs_zeilen')}, "
                  f"gleich {row.get('ausfall_gleich')}) [{row.get('status_ausfall', '–')}]", flush=True)
            cleanup(a, nt, der)


def snapshot_queries(qdir):
    """Kopiert die Abfragen nach qdir; SHA-1 und ob sie vom Commit abweichen."""
    qdir.mkdir(parents=True, exist_ok=True)
    info = {}
    for name in QUERIES.values():
        shutil.copyfile(IND / name, qdir / name)
        data = (qdir / name).read_bytes()
        try:
            dirty = subprocess.run(["git", "-C", str(ROOT), "status", "--porcelain", f"indicators/{name}"],
                                   capture_output=True, text=True, check=True).stdout.strip()
        except (OSError, subprocess.CalledProcessError):
            dirty = "?"
        info[name] = {"sha1": hashlib.sha1(data).hexdigest(), "arbeitsstand_weicht_ab": bool(dirty)}
    return info


def machine():
    def sysctl(key):
        try:
            return subprocess.run(["sysctl", "-n", key], capture_output=True, text=True).stdout.strip()
        except OSError:
            return None
    import pyoxigraph
    try:
        commit = subprocess.run(["git", "-C", str(ROOT), "rev-parse", "--short", "HEAD"], capture_output=True,
                                text=True).stdout.strip()
    except OSError:
        commit = None
    mem = sysctl("hw.memsize")
    return {"cpu": sysctl("machdep.cpu.brand_string"), "kerne": os.cpu_count(),
            "speicher_gb": round(int(mem) / 2**30) if mem and mem.isdigit() else None,
            "system": platform.platform(), "python": platform.python_version(), "pyoxigraph": pyoxigraph.__version__,
            "commit": commit, "generate_lots_sha1": hashlib.sha1(GENERATOR.read_bytes()).hexdigest()}


def main():
    if sys.argv[1:2] == ["--regeln-eins"]:
        print(json.dumps(child_rules(sys.argv[2], sys.argv[3], sys.argv[4], "--auswahl" in sys.argv[5:]),
                         ensure_ascii=False))
        return
    if sys.argv[1:2] == ["--i8-eins"]:
        g, d, qd, at, outage, reps, until = sys.argv[2:9]
        print(json.dumps(child_i8(g, d or None, qd, at, outage, int(reps), float(until)), ensure_ascii=False))
        return
    if sys.argv[1:2] == ["--erklaerung-eins"]:
        g, d, qd, reps, until = sys.argv[2:7]
        print(json.dumps(child_explain(g, d or None, qd, int(reps), float(until), sys.argv[7:]), ensure_ascii=False))
        return
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--reihen", default=",".join(SERIES))
    ap.add_argument("--aus", default=str(OUT))
    ap.add_argument("--chargen", default="100,1000,10000,100000")
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--wirkungen-chargen", type=int, default=10000)
    ap.add_argument("--ausfuehrungen-je-stoerung", default="1000,100,10,1")
    ap.add_argument("--tiefen", default="1,2,4,8,16,32,64,128,256,512")
    ap.add_argument("--verzweigung", type=int, default=2)
    ap.add_argument("--tiefen-verzweigt", default="1,2,4,8,12,16")
    ap.add_argument("--kanten", default="100,300,1000,3000,10000")
    ap.add_argument("--basis-kanten", type=int, default=1000, help="Relationen der Teilreihen betroffen, inaktiv, senken")
    ap.add_argument("--betroffen", default="0,1,10,100,1000")
    ap.add_argument("--inaktiv", default="0,100,1000,10000,100000")
    ap.add_argument("--senken", default="1,10,30,100", help="Zahl der Ursprünge und der Senken (je gleich)")
    ap.add_argument("--schichten", type=int, default=10)
    ap.add_argument("--grad", type=int, default=3)
    ap.add_argument("--ursprung-senken", type=int, default=10)
    ap.add_argument("--basis-betroffen", type=int, default=10)
    ap.add_argument("--ausfallvariante", default="betroffen",
                    help="Teilreihen von topologie, in denen I8 auch mit ?outageOnly true läuft (Gegenprobe)")
    ap.add_argument("--limit", type=int, default=1800, help="s je Schritt in chargen und wirkungen")
    ap.add_argument("--limit-klein", type=int, default=900, help="s je Schritt in tiefe und topologie")
    ap.add_argument("--speicher-limit", type=float, default=16, help="GB für den Prozessbaum eines Schritts")
    ap.add_argument("--wiederholungen", type=int, default=3)
    ap.add_argument("--wiederholen-bis", type=float, default=10)
    ap.add_argument("--graphen-behalten", action="store_true")
    a = ap.parse_args()
    chosen = [s for s in a.reihen.split(",") if s]
    for s in chosen:
        if s not in SERIES:
            sys.exit(f"--reihen: {s!r} ist keine von {SERIES}")
    a.tiefen, a.tiefen_verzweigt = ints(a.tiefen), ints(a.tiefen_verzweigt)
    a.kanten, a.betroffen, a.inaktiv, a.senken = ints(a.kanten), ints(a.betroffen), ints(a.inaktiv), ints(a.senken)
    a.ausfallvariante = [x for x in a.ausfallvariante.split(",") if x]
    out = Path(a.aus).resolve()
    gdir, qdir = out / "graphen", out / "abfragen"
    gdir.mkdir(parents=True, exist_ok=True)
    meta = {"aufruf": sys.argv, "beginn": datetime.now().astimezone().isoformat(timespec="seconds"),
            "last_beginn": os.getloadavg(), "rechner": machine(), "abfragen": snapshot_queries(qdir),
            "parameter": vars(a)}
    started = time.perf_counter()
    run = Runner(a, out)
    print(f"E4-Ergänzung: Reihen {','.join(chosen)}, Seed {a.seed}, Zeitlimit {a.limit} s (klein {a.limit_klein} s), "
          f"Speichergrenze {a.speicher_limit} GB, Ausgabe in {out}", flush=True)
    durations = {}
    for s in chosen:
        t = time.perf_counter()
        if s == "chargen":
            lot_series(run, a, "chargen", [(n, 100) for n in ints(a.chargen)], Table(out, s, LOT_COLUMNS), gdir, qdir)
        elif s == "wirkungen":
            lot_series(run, a, "wirkungen", [(a.wirkungen_chargen, p) for p in ints(a.ausfuehrungen_je_stoerung)],
                       Table(out, s, LOT_COLUMNS), gdir, qdir)
        elif s == "tiefe":
            depth_series(run, a, Table(out, s, DEPTH_COLUMNS), gdir, qdir)
        else:
            topology_series(run, a, Table(out, s, TOPO_COLUMNS), gdir, qdir)
        durations[s] = round(time.perf_counter() - t, 1)
    meta |= {"ende": datetime.now().astimezone().isoformat(timespec="seconds"), "last_ende": os.getloadavg(),
             "dauer_s": round(time.perf_counter() - started, 1), "dauer_je_reihe_s": durations}
    (out / "e4x-lauf.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"Fertig nach {meta['dauer_s'] / 60:.1f} min ({', '.join(f'{k} {v / 60:.1f} min' for k, v in durations.items())}). "
          f"Tabellen: {', '.join(str(out / f'e4x-{s}.tsv') for s in chosen)}", flush=True)


if __name__ == "__main__":
    main()
