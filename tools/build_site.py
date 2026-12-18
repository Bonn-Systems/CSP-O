"""Baut die Webseite des Releases für GitHub Pages und die Weiterleitungen für w3id.

Je Modul, Shape-Datei und Beispiel: Turtle (unverändert) und RDF/XML (rdflib, gleiche Tripel), einmal
unter der aktuellen Fassung (<site>/<name>.ttl) und einmal unter der Version (<site>/<version>/…).
Dazu der IOF-Import, die SSSOM-Mappings, eine Startseite (index.html) und, mit --w3id, die Datei
w3id/.htaccess mit Inhaltsaushandlung: text/turtle → .ttl, application/rdf+xml → .owl, sonst die
Dokumentation (WIDOCO unter doc/<name>/, sonst die Startseite).

Die WIDOCO-Dokumentation baut der Pages-Workflow (.github/workflows/pages.yml) aus den Dateien
<site>/widoco/<name>.ttl, die dieses Skript ohne owl:imports ablegt.

Aufruf: python3 tools/build_site.py <ausgabeordner> [--w3id] [--base https://…]
"""
import html
import shutil
import sys
from pathlib import Path

from rdflib import Graph, URIRef
from rdflib.namespace import DCTERMS, OWL, RDF, RDFS

ROOT = Path(__file__).resolve().parent.parent
BASE = "https://bonn-systems.github.io/CSP-O"   # GitHub Pages von github.com/Bonn-Systems/CSP-O
MODULES = [  # (Name, Datei, Pfad unter https://w3id.org/csp-o, Art)
    ("core", "csp-o-core.ttl", "", "module"),
    ("align", "csp-o-align.ttl", "align", "module"),
    ("resilience", "csp-o-resilience.ttl", "resilience", "module"),
    ("reference", "csp-o-reference.ttl", "reference", "module"),
    ("provenance", "csp-o-provenance.ttl", "provenance", "module"),
    ("statistics", "csp-o-statistics.ttl", "statistics", "module"),
    ("hazard", "csp-o-hazard.ttl", "hazard", "module"),
    ("assessment", "csp-o-assessment.ttl", "assessment", "module"),
    ("shapes", "csp-o-shapes.ttl", "shapes", "shapes"),
    ("shapes-resilience", "csp-o-resilience-shapes.ttl", "shapes/resilience", "shapes"),
    ("shapes-reference", "csp-o-shapes-reference.ttl", "shapes/reference", "shapes"),
    ("shapes-provenance", "csp-o-shapes-provenance.ttl", "shapes/provenance", "shapes"),
    ("shapes-statistics", "csp-o-shapes-statistics.ttl", "shapes/statistics", "shapes"),
    ("shapes-hazard", "csp-o-shapes-hazard.ttl", "shapes/hazard", "shapes"),
    ("shapes-assessment", "csp-o-shapes-assessment.ttl", "shapes/assessment", "shapes"),
    ("example", "csp-o-examples.ttl", "example", "example"),
    ("example-resilience", "csp-o-resilience-examples.ttl", "example/resilience", "example"),
]
KINDS = {"module": "Modules", "shapes": "SHACL shapes", "example": "Examples"}


def version():
    g = Graph().parse(ROOT / "csp-o-core.ttl")
    return str(g.value(URIRef("https://w3id.org/csp-o"), OWL.versionInfo))


def title(g):
    for s in g.subjects(RDF.type, OWL.Ontology):
        for p in (DCTERMS.title, RDFS.label):
            en = [o for o in g.objects(s, p) if getattr(o, "language", None) == "en"]
            if en:
                return str(en[0])
    return ""


def build(out, ver):
    out.mkdir(parents=True, exist_ok=True)
    rows = []
    for name, file, path, kind in MODULES:
        g = Graph().parse(ROOT / file)
        for d in (out, out / ver):
            d.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / file, d / f"{name}.ttl")
            g.serialize(d / f"{name}.owl", format="xml")
        if kind == "module":   # Eingabe für WIDOCO: ohne owl:imports, damit nichts nachgeladen wird
            w = Graph()
            w += g
            w.remove((None, OWL.imports, None))
            (out / "widoco").mkdir(exist_ok=True)
            w.serialize(out / "widoco" / f"{name}.ttl", format="turtle")
        rows.append((name, path, kind, title(g), len(g)))
    for sub, files in (("imports", ["imports/iof-import.owl"]), ("mappings", ["csp-o-mappings.sssom.tsv"])):
        (out / sub).mkdir(exist_ok=True)
        for f in files:
            target = "csp-o-external.sssom.tsv" if f.endswith(".sssom.tsv") else Path(f).name
            shutil.copyfile(ROOT / f, out / sub / target)
    (out / "index.html").write_text(page(rows, ver), encoding="utf-8")
    (out / ".nojekyll").write_text("", encoding="utf-8")
    return rows


def page(rows, ver):
    parts = []
    for kind, heading in KINDS.items():
        items = []
        for name, path, k, t, n in rows:
            if k != kind:
                continue
            iri = "https://w3id.org/csp-o" + (f"/{path}" if path else "")
            doc = f' · <a href="doc/{name}/index-en.html">documentation</a>' if kind == "module" else ""
            items.append(f'<li id="{name}"><b>{html.escape(t or name)}</b><br><code>{iri}</code><br>'
                         f'<a href="{name}.ttl">Turtle</a> · <a href="{name}.owl">RDF/XML</a>{doc} · '
                         f'version {ver}: <a href="{ver}/{name}.ttl">Turtle</a>, <a href="{ver}/{name}.owl">RDF/XML</a>'
                         f' <small>({n} triples)</small></li>')
        parts.append(f"<h2>{heading}</h2>\n<ul>\n" + "\n".join(items) + "\n</ul>")
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><title>CSP-O {ver}</title>
<meta name="viewport" content="width=device-width, initial-scale=1">
<style>body{{font-family:system-ui,sans-serif;max-width:52rem;margin:2rem auto;padding:0 1rem;line-height:1.5}}
li{{margin-bottom:.8rem}} code{{font-size:.9em}}</style></head><body>
<h1>CSP-O {ver}</h1>
<p>CSP-O is a modular OWL 2 DL ontology for resilience-oriented supply chain knowledge graphs, aligned with
BFO 2020 and IOF Core and Supply Chain. Namespace <code>https://w3id.org/csp-o#</code>.
Ontology, shapes, mappings and data: <a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a>.</p>
{chr(10).join(parts)}
<h2>Further files</h2>
<ul><li><a href="imports/iof-import.owl">IOF import module</a> (MIT, Industrial Ontologies Foundry)</li>
<li><a href="mappings/csp-o-external.sssom.tsv">SSSOM mappings</a></li></ul>
</body></html>
"""


def htaccess(ver, base):
    """Weiterleitungen für https://w3id.org/csp-o/… mit Inhaltsaushandlung."""
    lines = [f"# w3id.org/csp-o: Weiterleitungen auf {base} (erzeugt von tools/build_site.py, CSP-O {ver})",
             "Options +FollowSymLinks", "RewriteEngine on", ""]

    def rule(pattern, target, kind, name):
        html_target = f"{base}/doc/{name}/index-en.html" if kind == "module" else f"{base}/#{name}"
        for accept, ext in (("text/turtle", "ttl"), ("application/rdf\\+xml", "owl")):
            lines.extend([f"RewriteCond %{{HTTP_ACCEPT}} {accept}", f"RewriteRule {pattern} {base}/{target}.{ext} [R=303,L]"])
        lines.extend([f"RewriteRule {pattern} {html_target} [R=303,NE,L]", ""])

    for name, file, path, kind in MODULES:
        p = path.replace(".", "\\.")
        lines.append(f"# {name}")
        rule(f"^{p}/?$" if p else "^$", name, kind, name)
        rule(f"^{p}/([0-9]+\\.[0-9]+\\.[0-9]+)$" if p else "^([0-9]+\\.[0-9]+\\.[0-9]+)$", f"$1/{name}", kind, name)
    lines += ["# IOF-Import und Mappings",
              f"RewriteRule ^imports/([0-9.]+/)?iof-import\\.owl$ {base}/imports/iof-import.owl [R=303,L]",
              f"RewriteRule ^mappings/csp-o-external\\.sssom\\.tsv$ {base}/mappings/csp-o-external.sssom.tsv [R=303,L]", ""]
    return "\n".join(lines)


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    base = sys.argv[sys.argv.index("--base") + 1] if "--base" in sys.argv else BASE
    if "--base" in sys.argv:
        args.remove(base)
    out = Path(args[0]) if args else ROOT / "build" / "site"
    ver = version()
    rows = build(out, ver)
    print(f"Seite für CSP-O {ver} in {out}: {len(rows)} Dateien je Format, Startseite index.html")
    if "--w3id" in sys.argv:
        (ROOT / "w3id").mkdir(exist_ok=True)
        (ROOT / "w3id" / ".htaccess").write_text(htaccess(ver, base), encoding="utf-8")
        print("w3id/.htaccess geschrieben")


if __name__ == "__main__":
    main()
