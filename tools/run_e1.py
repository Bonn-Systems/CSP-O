"""E1: Beantwortbarkeit der repräsentativen CQs (CQ4, CQ6, CQ7, CQ13, CQ17) in CSP-O und vier
Vergleichskonfigurationen auf demselben Fall: IOF SCRO, FEDeRATED 0.3.0, EPCIS 2.0/CBV 2.0 und
SCRO + EPCIS mit dokumentierten Korrespondenzen. Protokoll: eval/e1/README.md.
CQ4 steht zweimal (ab dem Störereignis; ab gegebener Charge und Expositionsbeginn), CQ13 je Status
(unbestätigt; verspätet angekommen), siehe CQS unten.

- CSP-O: die Abfragen aus cq/kern/ (CQ6 über I8, indicators/I8-*.rq) auf csp-o-examples.ttl und
  csp-o-resilience-examples.ttl nach den Regeln R1, R2, R5, wie tests/test_cq_kern.py und
  tests/test_indicators.py. Sollzeilen: EXPECTED unten (aus diesen Tests).
- Vergleich: je Konfiguration eval/e1/<konfiguration>/data.ttl (übersetzte Beispielfakten) und das
  Vokabular (aus build/e1/vokabulare/, Prüfsummen unten), je CQ eine Abfrage CQxx.rq oder eine
  Begründung in ohne-abfrage.tsv. Erlaubte Inferenz: rdfs:subClassOf/subPropertyOf des Vokabulars als
  Property-Pfade in der Abfrage; keine Regeln außerhalb der Abfrage.
- Jede Abfrage läuft in Oxigraph und rdflib; verschiedene Ergebnisse sind ein Fehler.
- Bewertung je Konfiguration und CQ (eval/e1/README.md, „Bewertung“): ● alle Pflichtfelder, Sollzeilen
  in jeder Variante, keine Parameter außerhalb der Frage; ◐ ein Teil der Pflichtfelder oder Parameter
  von außen, die gelieferten Felder stimmen mit den Sollzeilen überein (Obermenge nur mit Begründung
  in der Abfrage, E1-Obermenge); – keine Abfrage (Begründung in ohne-abfrage.tsv).
- Prüfungen der Übersetzungen: jeder Term aus einem Vergleichsvokabular in data.ttl und in den
  Abfragen ist dort deklariert; jede Zeitangabe in data.ttl steht so in den Beispielen; jeder lokale
  Name entspricht einem Einzelding der Beispiele; jede LGTIN in eval/e1/ids.tsv trägt die Chargennummer
  ihrer Charge.

Ausgabe: build/e1/results.tsv (eine Zeile je Konfiguration, CQ und Variante) und build/e1/tabelle.md.

Aufruf: python3 -I tools/run_e1.py [--laden] [--zeigen]
  --laden   fehlende Vokabulardateien herunterladen (Quellen und Prüfsummen in VOKABULARE)
  --zeigen  alle Ergebniszeilen ausgeben
Exit-Code 1 bei einem Fehler.
"""
import csv
import hashlib
import re
import subprocess
import sys
import urllib.request
import zipfile
from datetime import datetime, timezone
from pathlib import Path

from rdflib import Graph, Literal, Namespace, URIRef
from rdflib.namespace import RDF, XSD

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
from apply_rules import OxigraphCopy, from_ox  # noqa: E402
sys.path.insert(0, str(ROOT / "tests"))
from test_cq_kern import late_arrival  # noqa: E402  (Abwandlung „spaet“ für CQ13)

E1 = ROOT / "eval" / "e1"
BUILD = ROOT / "build" / "e1"
VOK = BUILD / "vokabulare"
EX = Namespace("https://w3id.org/csp-o/example#")
CSPO = Namespace("https://w3id.org/csp-o#")

# Vokabulare: Quelle, lokale Datei unter build/e1/vokabulare/, verwendete Dateien mit SHA-256
VOKABULARE = {
    "iof": {
        "stand": "IOF Core + Supply Chain, Release 202603 (Git-Tag Release_202603), mit BFO 2020 aus dem Release",
        "url": "https://codeload.github.com/iofoundry/ontology/zip/refs/tags/Release_202603",
        "datei": "iof/iof-Release_202603.zip",
        "mitglieder": {
            "ontology-Release_202603/core/Core.rdf":
                "bdd9271a6ed190e6c0ac8a01d2728ccd517ad33913c436b3882679dfcf94cfde",
            "ontology-Release_202603/supplychain/SupplyChain.rdf":
                "aa898340e1f3e72b151286fa58fec56c67a2977d2204f8882f43d6389c3fad10",
            "ontology-Release_202603/cache/bfo/2020/bfo.rdf":
                "88ff27e1762d223a214744335a9b3f44242f354594ce92391d67227e9f9e3323",
        },
    },
    "epcis": {
        "stand": "EPCIS 2.0 Ontologie (GS1, epcis-ontology.ttl)",
        "url": "https://ref.gs1.org/standards/epcis/2.0.0/epcis-ontology.ttl",
        "datei": "epcis/epcis-ontology.ttl",
        "sha256": "19172571d4c61c8afec682a1ec7946c85ce6bcb9e862bd1228020a3c0673b33f",
    },
    "cbv": {
        "stand": "CBV 2.0 Ontologie (GS1, cbv-ontology.ttl)",
        "url": "https://ref.gs1.org/standards/epcis/2.0.0/cbv-ontology.ttl",
        "datei": "cbv/cbv-ontology.ttl",
        "sha256": "2ed64d1170d4615c0eb7d36c3a1ae4c9e29e015ac19fc8688726143ed1f2db12",
    },
    "federated": {
        "stand": "FEDeRATED Semantic Model 0.3.0, Commit 756e1b5 („version 0.3.0 hotfix“, 02.10.2026)",
        "url": "https://codeload.github.com/federatedplatforms/FEDeRATED-Semantic-Model/zip/"
               "756e1b5f69613ae5d28447febba7ea17c988d4c9",
        "datei": "federated/FEDeRATED-Semantic-Model-756e1b5.zip",
        "mitglieder": {
            f"FEDeRATED-Semantic-Model-756e1b5f69613ae5d28447febba7ea17c988d4c9/{name}": digest
            for name, digest in (
                ("DigitalTwin.ttl", "a51d576ef35f24628bf8bcf610418a9b95985d2035785c2ede2450b40505205c"),
                ("Event.ttl", "e9720c042aa310985e7be6b87c2ee35003b6f22e636db7f685ccccf151d6c75c"),
                ("Location.ttl", "4ec52712ca968f59f85d443217c627c90374a111e1438e868d034c1dedfed81a"),
                ("LocationRoles.ttl", "de0e2116e7e9bc2909c6c6bae4c7c947ec17f9d0f264c8d19dd18894e0c1c15d"),
                ("LegalPerson.ttl", "d4ad8173b4d6cbff1c11a24e5ac6a8c6ba3229ed4f71d951652c65b158e5b1e2"),
                ("ActorRoles.ttl", "6acf50a1ccab55905eb2f7ba6c5fb796a817370decad070fa08c7af1de3e1fd4"),
            )
        },
    },
}

# Konfigurationen: Verzeichnis, Name, Vokabulare, Namensräume, deren Terme deklariert sein müssen
IOF_NS = ("https://spec.industrialontologies.org/ontology/construct/", "http://purl.obolibrary.org/obo/BFO_")
GS1_NS = ("https://ref.gs1.org/epcis/", "https://ref.gs1.org/cbv/")
FED_NS = tuple(f"https://ontology.tno.nl/logistics/federated/{m}#"
               for m in ("Event", "DigitalTwin", "Location", "LocationRoles", "LegalPerson", "ActorRoles")) + \
    ("http://schema.org/",)
KONFIGURATIONEN = (
    ("scro", "IOF SCRO", ("iof",), IOF_NS),
    ("federated", "FEDeRATED", ("federated",), FED_NS),
    ("epcis", "EPCIS/CBV", ("epcis", "cbv"), GS1_NS),
    ("scro-epcis", "SCRO+EPCIS", ("iof", "epcis", "cbv"), IOF_NS + GS1_NS),
)
SPALTEN = ("csp-o", "scro", "federated", "epcis", "scro-epcis")
NAMEN = {"csp-o": "CSP-O", **{k: n for k, n, _, _ in KONFIGURATIONEN}}

# Einträge der Tabelle. Der Name ist zugleich der Dateiname der Vergleichsabfrage (eval/e1/<konf>/<name>.rq)
# bzw. der Schlüssel in ohne-abfrage.tsv. Zwei CQs stehen doppelt:
# - CQ4 ab dem Störereignis (die Frage wie in Tabelle 1, ohne Parameter) und ab einer gegebenen
#   exponierten Charge samt Beginn ihrer Exposition (dann sind beide Parameter der Frage). So zeigt die
#   Tabelle, welchen Schritt CSP-O vor der Genealogie liefert: Ereignis → Wirkung → Abschnitt → Charge.
# - CQ13 je Status von I7: „unbestätigt“ (bis t keine Ankunftsmeldung) und „verspätet angekommen“
#   (bis t gemeldete Ankunft nach der Fälligkeit). Eine Abfrage nach Abschnitten ohne Ankunftsmeldung
#   ist nur für den ersten Status eine Obermenge; den zweiten findet sie nicht (Abwandlung „spaet“).
CQS = ("CQ04", "CQ04-charge", "CQ06", "CQ07", "CQ13-unbestaetigt", "CQ13-verspaetet", "CQ17")
FRAGEN = {
    "CQ04": "potenziell exponierte Chargen über die Genealogie vorwärts, ab dem Störereignis",
    "CQ04-charge": "dieselbe Frage ab gegebener exponierter Charge 4711 und Beginn ihrer Exposition",
    "CQ06": "hoch kritische Senken ohne unbetroffenen Weg zum Zeitpunkt t",
    "CQ07": "Stufenübergänge mit genau einer Relation",
    "CQ13-unbestaetigt": "überfällige Abschnitte zu t, Status unbestätigt (bis t keine Ankunftsmeldung)",
    "CQ13-verspaetet": "überfällige Abschnitte zu t, Status verspätet angekommen (Ankunft nach der Fälligkeit)",
    "CQ17": "mögliche Erzeugungsstandorte einer verpackten Charge",
}
# CSP-O: Abfrage je Eintrag (cq/kern/; CQ6 über I8), Einschränkung auf den Status (CQ13). CQ4 ab Charge
# hat eine eigene Abfrage mit derselben Eingabe wie die Vergleichskonfigurationen, Startcharge und
# Expositionsbeginn als Parameter (eval/e1/cspo/CQ04-charge.rq)
CSPO_ABFRAGE = {"CQ04": "CQ04", "CQ04-charge": "CQ04-charge", "CQ07": "CQ07", "CQ13-unbestaetigt": "CQ13",
                "CQ13-verspaetet": "CQ13", "CQ17": "CQ17"}
CSPO_EIGENE = {"CQ04-charge": E1 / "cspo" / "CQ04-charge.rq"}
CSPO_STATUS = {"CQ13-unbestaetigt": "überfällig", "CQ13-verspaetet": "verspätet angekommen"}
# Spalten der CSP-O-Abfragen und Pflichtfelder je Eintrag (eval/e1/README.md, „Pflichtfelder“)
CSPO_SPALTEN = {
    "CQ04": ("event", "source", "lot"),
    "CQ04-charge": ("source", "lot"),
    "CQ06": ("net", "sink"),
    "CQ07": ("net", "t", "from", "to", "lanes"),
    "CQ13-unbestaetigt": ("leg", "lane", "dep", "due", "arr", "status"),
    "CQ13-verspaetet": ("leg", "lane", "dep", "due", "arr", "status"),
    "CQ17": ("lot", "site", "originLot", "basis"),
}
PFLICHT = {
    "CQ04": ("event", "source", "lot"),
    "CQ04-charge": ("lot",),            # Startcharge und Expositionsbeginn sind gegeben
    "CQ06": ("net", "sink"),
    "CQ07": ("net", "t", "from", "to", "lanes"),
    "CQ13-unbestaetigt": ("leg", "lane", "dep", "due", "arr", "status"),
    "CQ13-verspaetet": ("leg", "lane", "dep", "due", "arr", "status"),
    "CQ17": ("lot", "site"),
}
# Varianten je Eintrag. CQ6: ohne die Straßenrelation (tests/test_indicators.py); CQ13: t = 19.09. 12:00,
# vor der Fälligkeit 15:10 des Lkw-Abschnitts, und die Abwandlung „spaet“: derselbe Abschnitt kommt um
# 16:10 an, gemeldet um 16:15 (tests/test_cq_kern.py, late_arrival; je Konfiguration
# eval/e1/<konf>/variante-spaet.ttl). Sie trennen eine richtige Antwort von einer, die nur auf dem
# Grundfall stimmt (leere Antwort bei CQ6, „ohne Ankunft“ statt „überfällig“ bei CQ13).
T_BASIS = '"2026-09-19T18:00:00+02:00"^^xsd:dateTime'
T_1200 = '"2026-09-19T12:00:00+02:00"^^xsd:dateTime'
VARIANTEN = {"CQ04": ("basis",), "CQ04-charge": ("basis",), "CQ06": ("basis", "ohne-strasse"), "CQ07": ("basis",),
             "CQ13-unbestaetigt": ("basis", "t-1200", "spaet"), "CQ13-verspaetet": ("basis", "t-1200", "spaet"),
             "CQ17": ("basis",)}
VARIANTE_SPAET = "variante-spaet.ttl"

# Sollzeilen der CSP-O-Abfragen (tests/test_cq_kern.py EXPECTED, I8 aus tests/test_indicators.py);
# lokale Namen bzw. Literaltexte, None = ungebunden
EXPECTED = {
    ("CQ04", "basis"): {
        ("ClosureRailHHRuhr", "LotGC4711", "LotRC0815"),
        ("ClosureRailHHRuhr", "LotGC4711", "LotRCPack"),
    },
    ("CQ04-charge", "basis"): {
        ("LotGC4711", "LotRC0815"),
        ("LotGC4711", "LotRCPack"),
    },
    ("CQ06", "basis"): set(),
    ("CQ06", "ohne-strasse"): {("NetworkCoffeeNRW", "N_RetailNRW")},
    ("CQ07", "basis"): {
        ("NetworkCoffeeNRW", "CT01", "Erzeugung (ergänzt)", "Exporthafen (ergänzt)", "1"),
        ("NetworkCoffeeNRW", "CT02", "Exporthafen (ergänzt)", "Hafenterminal", "1"),
        ("NetworkCoffeeNRW", "CT03", "Hafenterminal", "Zolllager", "1"),
        ("NetworkCoffeeNRW", "CT11", "Verpackung", "Zwischenlagerung (Fertigware)", "1"),
        ("NetworkCoffeeNRW", "CT16", "Zwischenlagerung (Fertigware)", "Lebensmitteleinzelhandel", "1"),
        ("NetworkBananaNRW", "BT04", "Reifecenter mit Sortierung und Verpackung", "Zentrallager LEH", "1"),
        ("NetworkBananaNRW", "BT05", "Zentrallager LEH", "Lebensmitteleinzelhandel", "1"),
    },
    ("CQ13-unbestaetigt", "basis"): {
        ("LegB88_2", "LB_CTB_Koeln", "2026-09-19T05:10:00+02:00", "2026-09-19T15:10:00+02:00", None, "überfällig"),
    },
    ("CQ13-unbestaetigt", "t-1200"): set(),
    ("CQ13-unbestaetigt", "spaet"): set(),
    ("CQ13-verspaetet", "basis"): set(),
    ("CQ13-verspaetet", "t-1200"): set(),
    ("CQ13-verspaetet", "spaet"): {
        ("LegB88_2", "LB_CTB_Koeln", "2026-09-19T05:10:00+02:00", "2026-09-19T15:10:00+02:00",
         "2026-09-19T16:10:00+02:00", "verspätet angekommen"),
    },
    ("CQ17", "basis"): {("LotRCPack", "FarmBV", "LotGC4711", "evidenced")},
}

CSPO_DATEIEN = ("csp-o-examples.ttl", "csp-o-resilience-examples.ttl", "csp-o-core.ttl", "csp-o-align.ttl",
                "csp-o-resilience.ttl")
BEISPIELE = CSPO_DATEIEN[:2]
REGELN = ("R1-alternative-lanes.rq", "R2-exposure.rq", "R5-confirmed-derivation.rq")
I8_PARAMETER = '("2026-09-13T12:00:00+02:00"^^xsd:dateTime false)'   # in indicators/I8-helper-graph.rq
DATUMSTYPEN = (XSD.dateTime, XSD.dateTimeStamp)
ZAHLTYPEN = (XSD.integer, XSD.decimal, XSD.double, XSD.float, XSD.int, XSD.long)
DATUM_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d+)?(Z|[+-]\d{2}:\d{2})$")


# --- Vokabulare --------------------------------------------------------------------

def sha256(data):
    return hashlib.sha256(data).hexdigest()


def laden(name, quelle, herunterladen):
    """Die Dateien eines Vokabulars als Liste (Name, Bytes), Prüfsummen geprüft."""
    pfad = VOK / quelle["datei"]
    if not pfad.exists():
        if not herunterladen:
            raise SystemExit(f"Vokabular {name} fehlt ({pfad}); einmal mit --laden aufrufen "
                             f"oder {quelle['url']} dort ablegen")
        pfad.parent.mkdir(parents=True, exist_ok=True)
        anfrage = urllib.request.Request(quelle["url"], headers={"User-Agent": "csp-o-e1"})
        with urllib.request.urlopen(anfrage, timeout=120) as antwort:
            pfad.write_bytes(antwort.read())
        print(f"geladen: {quelle['url']} → {pfad.relative_to(ROOT)}")
    if "mitglieder" in quelle:
        with zipfile.ZipFile(pfad) as z:
            dateien = [(m, z.read(m)) for m in quelle["mitglieder"]]
        erwartet = quelle["mitglieder"]
    else:
        dateien = [(pfad.name, pfad.read_bytes())]
        erwartet = {pfad.name: quelle["sha256"]}
    for m, daten in dateien:
        if sha256(daten) != erwartet[m]:
            raise SystemExit(f"Vokabular {name}: Prüfsumme von {m} weicht ab (anderer Stand?)")
    return dateien


def vokabular_graph(namen, herunterladen, cache={}):
    g = Graph()
    for name in namen:
        if name not in cache:
            cache[name] = Graph()
            for datei, daten in laden(name, VOKABULARE[name], herunterladen):
                cache[name].parse(data=daten, format="xml" if datei.endswith(".rdf") else "turtle")
        for t in cache[name]:
            g.add(t)
    return g


# --- Werte vergleichen -------------------------------------------------------------

def zeige(term, ids):
    """Ein Ergebniswert als Text: lokaler Name (GS1-Kennungen über eval/e1/ids.tsv), Literaltext."""
    if term is None:
        return None
    if isinstance(term, URIRef):
        s = str(term)
        return ids.get(s) or re.split(r"[#/]", s)[-1]
    if isinstance(term, Literal):
        if term.datatype in ZAHLTYPEN:
            v = float(term)
            return str(int(v)) if v == int(v) else format(v, "g")
        if term.datatype == XSD.boolean:
            return str(term).lower()
        return str(term)
    return str(term)


def schluessel(wert):
    """Vergleichsform: Zeitangaben als Zeitpunkt in UTC (rdflib schreibt Z als +00:00)."""
    if isinstance(wert, str) and DATUM_RE.match(wert):
        return datetime.fromisoformat(wert.replace("Z", "+00:00")).astimezone(timezone.utc).isoformat()
    return wert


def zeilen_schluessel(zeilen):
    return {tuple(schluessel(w) for w in z) for z in zeilen}


def abfragen(g, store, text, ids):
    """Ergebnis in beiden Engines: (Variablen, Zeilen rdflib, Zeilen Oxigraph) als Wörterbücher."""
    ox = store.store.query(text)
    namen = [v.value for v in ox.variables]
    ox_zeilen = [{n: zeige(from_ox(s[n]), ids) if s[n] is not None else None for n in namen} for s in ox]
    rd = g.query(text)
    rd_zeilen = [{n: zeige(r[n], ids) for n in namen} for r in rd]
    return namen, rd_zeilen, ox_zeilen


def projektion(zeilen, felder):
    return {tuple(z.get(f) for f in felder) for z in zeilen}


# --- CSP-O ---------------------------------------------------------------------------

def cspo_graph(dateien, aenderung=None):
    g = Graph()
    for f in dateien:
        g.parse(ROOT / f)
    if aenderung:
        aenderung(g)
    return g


def mit_regeln(g, regeln, fehler):
    store = OxigraphCopy(g)
    for regel in regeln:
        q = (ROOT / "indicators" / regel).read_text()
        ox_t = store.construct(q)
        rd_t = list(g.query(q))
        if set(ox_t) != set(rd_t):
            fehler.append(f"CSP-O {regel}: Oxigraph und rdflib leiten anderes ab")
        store.add(ox_t)
        for t in rd_t:
            g.add(t)
    return g, store


def ohne_strasse(g):
    for t in list(g.triples((EX.L_Bonded_Roastery_Road, None, None))) + \
            list(g.triples((None, None, EX.L_Bonded_Roastery_Road))):
        g.remove(t)


def i8(g, fehler):
    """I8 wie in tests/test_indicators.py: Hilfsgraph (beide Engines), dann die Senken."""
    hilfe = (ROOT / "indicators" / "I8-helper-graph.rq").read_text()
    if I8_PARAMETER not in hilfe:
        fehler.append("CSP-O I8: Parameter in I8-helper-graph.rq nicht gefunden")
    store = OxigraphCopy(g)
    ox_h = store.construct(hilfe)
    rd_h = list(g.query(hilfe))
    if set(ox_h) != set(rd_h):
        fehler.append("CSP-O I8: Oxigraph und rdflib bauen verschiedene Hilfsgraphen")
    store.add(ox_h)
    h = Graph()
    for t in g:
        h.add(t)
    for t in rd_h:
        h.add(t)
    return h, store, (ROOT / "indicators" / "I8-critical-sinks-without-unaffected-path.rq").read_text()


def ersetze(text, alt, neu, wo, fehler):
    if text.count(alt) != 1:
        fehler.append(f"{wo}: {alt} steht nicht genau einmal in der Abfrage")
        return text
    return text.replace(alt, neu)


def lauf_cspo(fehler):
    """CSP-O-Referenz: je CQ und Variante die Zeilen (Wörterbücher) und der Engine-Vergleich."""
    ergebnis = {}
    graphen = {"basis": mit_regeln(cspo_graph(CSPO_DATEIEN), REGELN, fehler)}
    graphen["t-1200"] = graphen["basis"]
    graphen["spaet"] = mit_regeln(cspo_graph(CSPO_DATEIEN, late_arrival), REGELN, fehler)
    for eintrag, cq in CSPO_ABFRAGE.items():
        pfad = CSPO_EIGENE.get(eintrag, ROOT / "cq" / "kern" / f"{cq}.rq")
        text = pfad.read_text()
        quelle = pfad.relative_to(ROOT).as_posix()
        for v in VARIANTEN[eintrag]:
            t = ersetze(text, T_BASIS, T_1200, f"CSP-O {eintrag}", fehler) if v == "t-1200" else text
            g, store = graphen[v]
            namen, rd, ox = abfragen(g, store, t, {})
            if eintrag in CSPO_STATUS:
                rd = [z for z in rd if z["status"] == CSPO_STATUS[eintrag]]
                ox = [z for z in ox if z["status"] == CSPO_STATUS[eintrag]]
            ergebnis[(eintrag, v)] = (quelle + (f", Status „{CSPO_STATUS[eintrag]}“" if eintrag in CSPO_STATUS else ""),
                                      namen, rd, ox)
    for v, aenderung in (("basis", None), ("ohne-strasse", ohne_strasse)):
        h, st, text = i8(cspo_graph(BEISPIELE, aenderung), fehler)
        ergebnis[("CQ06", v)] = ("indicators/I8-*.rq",) + abfragen(h, st, text, {})
    return ergebnis


def cspo_stand():
    """Commit dieses Repos und die geänderten Dateien unter denen, die E1 liest."""
    gelesen = list(CSPO_DATEIEN) + [f"indicators/{r}" for r in REGELN] + \
        ["indicators/I8-helper-graph.rq", "indicators/I8-critical-sinks-without-unaffected-path.rq",
         "tests/test_cq_kern.py"] + [f"cq/kern/{cq}.rq" for cq in sorted(set(CSPO_ABFRAGE.values()))
                                     if cq not in CSPO_EIGENE] + \
        [p.relative_to(ROOT).as_posix() for p in CSPO_EIGENE.values()]
    try:
        kopf = subprocess.run(["git", "-C", str(ROOT), "rev-parse", "--short", "HEAD"], capture_output=True,
                              text=True, check=True).stdout.strip()
        geaendert = subprocess.run(["git", "-C", str(ROOT), "status", "--porcelain", "--", *gelesen],
                                   capture_output=True, text=True, check=True).stdout.split("\n")
    except (OSError, subprocess.CalledProcessError):
        return "unbekannt (kein git)"
    dateien = sorted(z[3:] for z in geaendert if z.strip())
    return f"Commit {kopf}" + (f", Arbeitskopie mit Änderungen in {', '.join(dateien)}" if dateien else "")


# --- Vergleichskonfigurationen -------------------------------------------------------

def metadaten(text):
    meta = {}
    for zeile in text.splitlines():
        m = re.match(r"^#\s*E1-([\w-]+):\s*(.*)$", zeile)
        if m:
            meta[m.group(1)] = m.group(2).strip()
    for schluessel_ in ("Felder", "Eingaben", "Zeigen"):
        meta[schluessel_] = meta.get(schluessel_, "").split()
    return meta


def ohne_abfrage(verzeichnis):
    pfad = verzeichnis / "ohne-abfrage.tsv"
    if not pfad.exists():
        return {}
    with pfad.open(encoding="utf-8") as f:
        return {z["cq"]: z for z in csv.DictReader(f, delimiter="\t")}


def ohne_kommentare(text):
    """SPARQL-Text ohne Kommentare (ein # in <…> oder "…" bleibt)."""
    aus = []
    for zeile in text.splitlines():
        in_iri = in_str = False
        for i, c in enumerate(zeile):
            if c == "<" and not in_str:
                in_iri = True
            elif c == ">" and in_iri:
                in_iri = False
            elif c == '"' and not in_iri:
                in_str = not in_str
            elif c == "#" and not in_iri and not in_str:
                zeile = zeile[:i]
                break
        aus.append(zeile)
    return "\n".join(aus)


def iris_in_abfrage(text):
    text = ohne_kommentare(text)
    praefix_re = re.compile(r"PREFIX\s+([\w-]*):\s*<([^>]*)>", re.I)
    praefixe = dict(praefix_re.findall(text))
    text = praefix_re.sub(" ", text)
    iris = set(re.findall(r"<([^>\s]+)>", text))
    # ohne IRIs und Zeichenketten bleiben nur Präfixnamen, auch in Pfaden (…/iof:hasInput)
    text = re.sub(r'"[^"]*"', " ", re.sub(r"<[^>\s]+>", " ", text))
    for p, lokal in re.findall(r"(?<![\w:])([A-Za-z][\w-]*):([A-Za-z_](?:[\w.-]*[\w-])?)", text):
        if p in praefixe:
            iris.add(praefixe[p] + lokal)
    return iris


def pruefe_terme(name, daten, abfragetexte, vokabular, namensraeume, fehler):
    deklariert = set(s for s in vokabular.subjects() if isinstance(s, URIRef))
    benutzt = {t for tripel in daten for t in tripel if isinstance(t, URIRef)}
    benutzt |= {t.datatype for tripel in daten for t in tripel if isinstance(t, Literal) and t.datatype}
    for text in abfragetexte:
        benutzt |= {URIRef(i) for i in iris_in_abfrage(text)}
    fehlend = sorted(str(t) for t in benutzt if str(t).startswith(namensraeume) and t not in deklariert)
    for t in fehlend:
        fehler.append(f"{name}: Term {t} ist im Vokabular nicht deklariert")
    return len([t for t in benutzt if str(t).startswith(namensraeume)])


def pruefe_fakten(name, daten, beispiele, beispiel_zeiten, ids, fehler):
    """Zeitangaben und lokale Namen der Übersetzung kommen in den Beispielen vor."""
    for t in set(daten.objects()):
        if isinstance(t, Literal) and t.datatype in DATUMSTYPEN and schluessel(str(t)) not in beispiel_zeiten:
            fehler.append(f"{name}: Zeitangabe {t} steht nicht in den Beispielen")
    beispiel_namen = {str(s).split("#")[-1] for s in beispiele.subjects() if str(s).startswith(str(EX))}
    for t in {t for tripel in daten for t in tripel if isinstance(t, URIRef)}:
        s = str(t)
        if s.startswith("https://w3id.org/csp-o/example/e1/"):
            lokal = s.split("#")[-1]
            kern = re.sub(r"^Evt(?=[A-Z])", "", re.sub(r"(Departing|Arriving)$", "", lokal))
            if lokal not in beispiel_namen and kern not in beispiel_namen:
                fehler.append(f"{name}: {lokal} entspricht keinem Einzelding der Beispiele")
        elif s.startswith("https://id.gs1.org/") and s not in ids:
            fehler.append(f"{name}: GS1-Kennung {s} fehlt in eval/e1/ids.tsv")


def pruefe_ids(ids, beispiele, fehler):
    for kennung, name in ids.items():
        if "/10/" in kennung:
            nummer = beispiele.value(EX[name], CSPO.lotNumber)
            if str(nummer) != kennung.split("/10/")[-1]:
                fehler.append(f"eval/e1/ids.tsv: {kennung} trägt nicht die Chargennummer von {name} ({nummer})")
        elif (EX[name], None, None) not in beispiele:
            fehler.append(f"eval/e1/ids.tsv: {name} gibt es in den Beispielen nicht")


def gruende(e):
    """Woran eine Teilantwort liegt (eval/e1/README.md): f = Pflichtfelder fehlen, p = Parameter von außen,
    r = zusätzliche Zeilen (rows) in einer Abwandlung. Fehlende Sollzeilen gibt es bei ◐ nicht: Eine Abfrage,
    der eine Sollzeile fehlt, lässt den Lauf fehlschlagen."""
    if e.get("note") != "◐":
        return ""
    return "".join(c for c, ja in (("f", e["fehlt"]), ("p", e["meta"].get("Zusatzparameter")),
                                   ("r", any(b == "Obermenge" for b in e["beziehungen"].values()))) if ja)


def bewerte(cq, meta, laeufe):
    """Bewertung einer Vergleichsabfrage aus Metadaten und Zeilen je Variante."""
    felder = meta["Felder"]
    fehlt = [f for f in PFLICHT[cq] if f not in felder]
    zusatz = meta.get("Zusatzparameter", "")
    beziehungen = {}
    for v, zeilen in laeufe.items():
        soll = projektion([dict(zip(CSPO_SPALTEN[cq], z)) for z in EXPECTED[(cq, v)]], felder)
        ist = projektion(zeilen, felder)
        s, i = zeilen_schluessel(soll), zeilen_schluessel(ist)
        beziehungen[v] = "gleich" if s == i else "Obermenge" if i > s else "Teilmenge" if i < s else "abweichend"
    if not felder or any(f not in PFLICHT[cq] for f in felder):
        return "FEHLER", beziehungen, fehlt, "E1-Felder fehlt oder nennt kein Pflichtfeld"
    basis_soll = EXPECTED[(cq, "basis")]
    if basis_soll and not laeufe["basis"]:
        return "FEHLER", beziehungen, fehlt, "keine Zeile im Grundfall"
    if all(b == "gleich" for b in beziehungen.values()):
        return ("●" if not fehlt and not zusatz else "◐"), beziehungen, fehlt, ""
    # Obermenge nur in einer Variante, nicht im Grundfall, und nur mit Begründung (eval/e1/README.md)
    if beziehungen.get("basis") == "gleich" and all(b in ("gleich", "Obermenge") for b in beziehungen.values()) \
            and meta.get("Obermenge") and (fehlt or zusatz):
        return "◐", beziehungen, fehlt, ""
    return "FEHLER", beziehungen, fehlt, "Zeilen passen nicht zu den Sollzeilen"


def lauf_konfiguration(verz, name, vokabulare, namensraeume, ids, beispiele, beispiel_zeiten, herunterladen,
                       fehler):
    vok = vokabular_graph(vokabulare, herunterladen)
    daten = Graph().parse(E1 / verz / "data.ttl")
    g = Graph()
    for t in vok:
        g.add(t)
    for t in daten:
        g.add(t)
    store = OxigraphCopy(g)
    # Abwandlung „spaet“ (CQ13): Grundfall plus variante-spaet.ttl; deren Fakten werden gegen die
    # Beispiele samt derselben Abwandlung geprüft
    spaet = Graph().parse(E1 / verz / VARIANTE_SPAET) if (E1 / verz / VARIANTE_SPAET).exists() else None
    graphen = {"basis": (g, store), "t-1200": (g, store)}
    if spaet is not None:
        g_spaet = Graph()
        for t in g:
            g_spaet.add(t)
        for t in spaet:
            g_spaet.add(t)
        graphen["spaet"] = (g_spaet, OxigraphCopy(g_spaet))
    texte = {cq: (E1 / verz / f"{cq}.rq").read_text() for cq in CQS if (E1 / verz / f"{cq}.rq").exists()}
    alle_daten = Graph()
    for t in daten:
        alle_daten.add(t)
    for t in spaet or ():
        alle_daten.add(t)
    n_terme = pruefe_terme(name, alle_daten, texte.values(), vok, namensraeume, fehler)
    pruefe_fakten(name, daten, beispiele["basis"], beispiel_zeiten["basis"], ids, fehler)
    if spaet is not None:
        pruefe_fakten(f"{name} ({VARIANTE_SPAET})", spaet, beispiele["spaet"], beispiel_zeiten["spaet"], ids, fehler)
    begruendungen = ohne_abfrage(E1 / verz)
    ergebnis = {}
    for cq in CQS:
        if cq in texte:
            if cq in begruendungen:
                fehler.append(f"{name} {cq}: Abfrage und Begründung ohne Abfrage zugleich")
            meta = metadaten(texte[cq])
            laeufe, engines = {}, {}
            for v in VARIANTEN[cq]:
                t = ersetze(texte[cq], T_BASIS, T_1200, f"{name} {cq}", fehler) if v == "t-1200" else texte[cq]
                if v == "ohne-strasse":
                    fehler.append(f"{name} {cq}: Variante ohne Straße ist für Vergleichsabfragen nicht vorgesehen")
                    continue
                if v not in graphen:
                    fehler.append(f"{name} {cq}: {VARIANTE_SPAET} fehlt für die Abwandlung „{v}“")
                    continue
                namen, rd, ox = abfragen(*graphen[v], t, ids)
                engines[v] = "gleich" if zeilen_schluessel(projektion(rd, namen)) == \
                    zeilen_schluessel(projektion(ox, namen)) else "VERSCHIEDEN"
                if engines[v] != "gleich":
                    fehler.append(f"{name} {cq} ({v}): Oxigraph und rdflib geben verschiedene Zeilen")
                laeufe[v] = ox
            note, beziehungen, fehlt, grund = bewerte(cq, meta, laeufe)
            if note == "FEHLER":
                fehler.append(f"{name} {cq}: {grund} ({beziehungen})")
            ergebnis[cq] = {"note": note, "abfrage": f"eval/e1/{verz}/{cq}.rq", "meta": meta, "laeufe": laeufe,
                            "engines": engines, "beziehungen": beziehungen, "fehlt": fehlt, "namen": namen}
        elif cq in begruendungen:
            ergebnis[cq] = {"note": "–", "abfrage": f"eval/e1/{verz}/ohne-abfrage.tsv", "begruendung": begruendungen[cq]}
        else:
            fehler.append(f"{name} {cq}: weder Abfrage noch Begründung")
    return ergebnis, n_terme, len(daten)


# --- Ausgabe ---------------------------------------------------------------------------

def zeilen_text(zeilen, felder):
    if not zeilen:
        return "keine Zeile"
    return "; ".join(" · ".join("–" if w is None else str(w) for w in z)
                     for z in sorted({tuple(r.get(f) for f in felder) for r in zeilen}, key=str))


def zelle(cq, e):
    if e["note"] == "–":
        return f"– {e['begruendung']['kurz']}"
    meta = e["meta"]
    zeigen = meta["Eingaben"] + meta["Felder"] + meta["Zeigen"]
    etiketten = [f"{f} (Eingabe)" if f in meta["Eingaben"] else f for f in zeigen]
    teile = [f"{e['note']} {meta.get('Kurz', '')}".strip()]
    if meta.get("Frageparameter"):
        teile.append(f"Parameter der Frage: {meta['Frageparameter']}")
    teile.append(f"Zeilen ({', '.join(etiketten)}): {zeilen_text(e['laeufe']['basis'], zeigen)}")
    if "t-1200" in e["laeufe"]:
        zusatz = " (CSP-O: keine Zeile, Fälligkeit 15:10 noch nicht erreicht)" \
            if e["beziehungen"].get("t-1200") == "Obermenge" else ""
        teile.append(f"bei t = 12:00: {zeilen_text(e['laeufe']['t-1200'], zeigen)}{zusatz}")
    if "spaet" in e["laeufe"]:
        teile.append(f"Abwandlung spät angekommen: {zeilen_text(e['laeufe']['spaet'], zeigen)}")
    if e["note"] == "◐" and meta.get("Fehlt"):
        teile.append(f"fehlt: {meta['Fehlt']}")
    if e["note"] == "◐":
        teile.append("teilweise wegen: " + ", ".join({"f": "fehlender Pflichtfelder", "p": "Parameter von außen",
                                                      "r": "zusätzlicher Zeilen in einer Abwandlung"}[c]
                                                     for c in gruende(e)))
    return "; ".join(teile)


def zelle_cspo(cq, laeufe):
    spalten = CSPO_SPALTEN[cq]
    teile = []
    for v in VARIANTEN[cq]:
        quelle, namen, rd, ox = laeufe[(cq, v)]
        etikett = {"basis": "", "ohne-strasse": "ohne Straße: ", "t-1200": "bei t = 12:00: ",
                   "spaet": "Abwandlung spät angekommen: "}[v]
        teile.append(etikett + zeilen_text(ox, spalten))
    return f"● Zeilen ({', '.join(spalten)}): " + "; ".join(teile)


def main():
    herunterladen = "--laden" in sys.argv
    zeigen = "--zeigen" in sys.argv
    fehler = []
    BUILD.mkdir(parents=True, exist_ok=True)
    with (E1 / "ids.tsv").open(encoding="utf-8") as f:
        ids = {z["kennung"]: z["csp-o"] for z in csv.DictReader(f, delimiter="\t")}
    beispiele = {"basis": cspo_graph(BEISPIELE), "spaet": cspo_graph(BEISPIELE, late_arrival)}
    beispiel_zeiten = {v: {schluessel(str(o)) for o in b.objects() if isinstance(o, Literal) and o.datatype in DATUMSTYPEN}
                       for v, b in beispiele.items()}
    pruefe_ids(ids, beispiele["basis"], fehler)

    # CSP-O
    cspo = lauf_cspo(fehler)
    noten = {}
    tsv = [("konfiguration", "cq", "variante", "bewertung", "engines", "beziehung", "geliefert", "fehlt",
            "zusatzparameter", "zeilen", "soll_projektion", "quelle", "anmerkung")]
    for cq in CQS:
        ok = True
        for v in VARIANTEN[cq]:
            quelle, namen, rd, ox = cspo[(cq, v)]
            gleich = zeilen_schluessel(projektion(rd, namen)) == zeilen_schluessel(projektion(ox, namen))
            if not gleich:
                fehler.append(f"CSP-O {cq} ({v}): Oxigraph und rdflib geben verschiedene Zeilen")
            ist = zeilen_schluessel(projektion(ox, CSPO_SPALTEN[cq]))
            if ist != zeilen_schluessel(EXPECTED[(cq, v)]):
                ok = False
                fehler.append(f"CSP-O {cq} ({v}): erwartet {sorted(EXPECTED[(cq, v)], key=str)}, "
                              f"bekommen {sorted(projektion(ox, CSPO_SPALTEN[cq]), key=str)}")
            tsv.append(("CSP-O", cq, v, "●" if ok else "FEHLER", "gleich" if gleich else "VERSCHIEDEN",
                        "gleich" if ist == zeilen_schluessel(EXPECTED[(cq, v)]) else "abweichend",
                        " ".join(PFLICHT[cq]), "", "", zeilen_text(ox, CSPO_SPALTEN[cq]),
                        zeilen_text([dict(zip(CSPO_SPALTEN[cq], z)) for z in EXPECTED[(cq, v)]], CSPO_SPALTEN[cq]),
                        quelle, ""))
            if zeigen:
                print(f"CSP-O {cq} ({v}): {zeilen_text(ox, CSPO_SPALTEN[cq])}")
        noten[("csp-o", cq)] = "●" if ok else "FEHLER"

    # Vergleichskonfigurationen
    zellen = {("csp-o", cq): zelle_cspo(cq, cspo) for cq in CQS}
    umfang = {}
    for verz, name, vokabulare, namensraeume in KONFIGURATIONEN:
        ergebnis, n_terme, n_tripel = lauf_konfiguration(verz, name, vokabulare, namensraeume, ids, beispiele,
                                                         beispiel_zeiten, herunterladen, fehler)
        umfang[verz] = (n_tripel, n_terme)
        for cq in CQS:
            if cq not in ergebnis:
                continue
            e = ergebnis[cq]
            noten[(verz, cq)] = e["note"] + gruende(e)
            zellen[(verz, cq)] = zelle(cq, e)
            if e["note"] == "–":
                b = e["begruendung"]
                tsv.append((name, cq, "–", "–", "", "", "", " ".join(PFLICHT[cq]), "", "", "", e["abfrage"],
                            b["begruendung"]))
                continue
            meta = e["meta"]
            for v, zeilen in e["laeufe"].items():
                soll = [dict(zip(CSPO_SPALTEN[cq], z)) for z in EXPECTED[(cq, v)]]
                tsv.append((name, cq, v, e["note"], e["engines"][v], e["beziehungen"][v], " ".join(meta["Felder"]),
                            " ".join(e["fehlt"]), meta.get("Zusatzparameter", ""),
                            zeilen_text(zeilen, e["namen"]), zeilen_text(soll, meta["Felder"]), e["abfrage"],
                            meta.get("Obermenge", "") if e["beziehungen"][v] == "Obermenge" else ""))
                if zeigen:
                    print(f"{name} {cq} ({v}): {zeilen_text(zeilen, e['namen'])}")

    with (BUILD / "results.tsv").open("w", encoding="utf-8", newline="") as f:
        csv.writer(f, delimiter="\t", lineterminator="\n").writerows(tsv)
    kopf = "| CQ | " + " | ".join(NAMEN[k] for k in SPALTEN) + " |"
    md = ["# E1: Beantwortbarkeit der repräsentativen CQs", "",
          f"Erzeugt von `tools/run_e1.py` am {datetime.now().strftime('%d.%m.%Y %H:%M')}. "
          "Protokoll: `eval/e1/README.md`. Zeilen: lokale Namen der Beispiele.", "",
          f"CSP-O: {cspo_stand()}.", "",
          "◐ mit Grund: f fehlende Pflichtfelder, p Parameter von außen, r zusätzliche Zeilen (rows) in einer Abwandlung.", "",
          "## Übersicht", "", kopf, "|" + "---|" * (len(SPALTEN) + 1)]
    for cq in CQS:
        md.append(f"| {cq} | " + " | ".join(noten.get((k, cq), "?") for k in SPALTEN) + " |")
    md += ["", "## Je Zelle", ""]
    for cq in CQS:
        md.append(f"### {cq}: {FRAGEN[cq]}")
        md.append("")
        for k in SPALTEN:
            md.append(f"- **{NAMEN[k]}:** {zellen.get((k, cq), '?')}")
        md.append("")
    md += ["## Umfang der Übersetzungen", ""]
    for verz, name, vokabulare, _ in KONFIGURATIONEN:
        n_tripel, n_terme = umfang[verz]
        md.append(f"- {name}: {n_tripel} Tripel in `eval/e1/{verz}/data.ttl`, {n_terme} verschiedene Terme aus "
                  f"{' + '.join(VOKABULARE[v]['stand'] for v in vokabulare)}")
    (BUILD / "tabelle.md").write_text("\n".join(md) + "\n", encoding="utf-8")

    breite = max(len(NAMEN[k]) for k in SPALTEN)
    links = max(len(cq) for cq in CQS)
    print("CQ".ljust(links) + "  " + "  ".join(NAMEN[k].ljust(breite) for k in SPALTEN))
    for cq in CQS:
        print(cq.ljust(links) + "  " + "  ".join(noten.get((k, cq), "?").ljust(breite) for k in SPALTEN))
    print(f"→ build/e1/results.tsv, build/e1/tabelle.md")
    for f in fehler:
        print("FEHLER", f)
    print("ok: E1 vollständig, beide Engines gleich, CSP-O wie erwartet" if not fehler else f"{len(fehler)} Fehler")
    return 1 if fehler else 0


if __name__ == "__main__":
    sys.exit(main())
