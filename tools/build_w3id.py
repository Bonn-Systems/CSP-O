"""Schreibt die Weiterleitungen für https://w3id.org/csp-o in w3id/.htaccess.

Ziel sind die Dateien im GitHub-Repository: aktuelle IRIs auf den Zweig main, Versions-IRIs
(…/<version>) auf den Tag v<version>. Browser (Accept mit text/html) landen auf der Ansicht bei
GitHub, alle anderen Anfragen bekommen die Turtle-Datei, damit owl:imports über w3id auflöst.

Aufruf: python3 tools/build_w3id.py
"""
import sys
from pathlib import Path

from rdflib import Graph, URIRef
from rdflib.namespace import OWL

ROOT = Path(__file__).resolve().parent.parent
REPO = "https://github.com/Bonn-Systems/CSP-O"
RAW = "https://raw.githubusercontent.com/Bonn-Systems/CSP-O"
MODULES = [  # (Name, Datei, Pfad unter https://w3id.org/csp-o)
    ("core", "csp-o-core.ttl", ""),
    ("align", "csp-o-align.ttl", "align"),
    ("resilience", "csp-o-resilience.ttl", "resilience"),
    ("reference", "csp-o-reference.ttl", "reference"),
    ("provenance", "csp-o-provenance.ttl", "provenance"),
    ("statistics", "csp-o-statistics.ttl", "statistics"),
    ("hazard", "csp-o-hazard.ttl", "hazard"),
    ("assessment", "csp-o-assessment.ttl", "assessment"),
    ("shapes", "csp-o-shapes.ttl", "shapes"),
    ("shapes-resilience", "csp-o-resilience-shapes.ttl", "shapes/resilience"),
    ("shapes-reference", "csp-o-shapes-reference.ttl", "shapes/reference"),
    ("shapes-provenance", "csp-o-shapes-provenance.ttl", "shapes/provenance"),
    ("shapes-statistics", "csp-o-shapes-statistics.ttl", "shapes/statistics"),
    ("shapes-hazard", "csp-o-shapes-hazard.ttl", "shapes/hazard"),
    ("shapes-assessment", "csp-o-shapes-assessment.ttl", "shapes/assessment"),
    ("example", "csp-o-examples.ttl", "example"),
    ("example-resilience", "csp-o-resilience-examples.ttl", "example/resilience"),
]
VERSION = r"([0-9]+\.[0-9]+\.[0-9]+)"


def version():
    g = Graph().parse(ROOT / "csp-o-core.ttl")
    return str(g.value(URIRef("https://w3id.org/csp-o"), OWL.versionInfo))


def htaccess(ver):
    lines = [f"# w3id.org/csp-o: Weiterleitungen auf {REPO} (erzeugt von tools/build_w3id.py, CSP-O {ver})",
             "Options +FollowSymLinks", "RewriteEngine on", ""]

    def rule(pattern, ref, file, page):
        lines.extend(["RewriteCond %{HTTP_ACCEPT} text/html",
                      f"RewriteRule {pattern} {page} [R=303,NE,L]",
                      f"RewriteRule {pattern} {RAW}/{ref}/{file} [R=303,L]", ""])

    for name, file, path in MODULES:
        p = path.replace(".", "\\.")
        lines.append(f"# {name}")
        if path:
            rule(f"^{p}/?$", "main", file, f"{REPO}/blob/main/{file}")
            rule(f"^{p}/{VERSION}$", "v$1", file, f"{REPO}/blob/v$1/{file}")
        else:  # Namensraum und Kernmodul: im Browser die Startseite des Repositorys
            rule("^$", "main", file, REPO)
            rule(f"^{VERSION}$", "v$1", file, f"{REPO}/tree/v$1")
    lines += ["# IOF-Import und Mappings",
              f"RewriteRule ^imports/([0-9.]+/)?iof-import\\.owl$ {RAW}/main/imports/iof-import.owl [R=303,L]",
              f"RewriteRule ^mappings/csp-o-external\\.sssom\\.tsv$ {RAW}/main/csp-o-mappings.sssom.tsv [R=303,L]", ""]
    return "\n".join(lines)


def main():
    ver = version()
    (ROOT / "w3id").mkdir(exist_ok=True)
    (ROOT / "w3id" / ".htaccess").write_text(htaccess(ver), encoding="utf-8")
    print(f"w3id/.htaccess für CSP-O {ver} geschrieben ({len(MODULES)} Dateien)")


if __name__ == "__main__":
    main()
