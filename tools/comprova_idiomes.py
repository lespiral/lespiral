#!/usr/bin/env python3
"""Comprova les traduccions en català (data/ca/) i la pestanya d'idioma.

Ús:
  python3 tools/comprova_idiomes.py                    # sobre docs/ (la web generada)
  python3 tools/comprova_idiomes.py --viu https://lespiral.cat   # sobre la web publicada (només lectura)

Comprova:
 1. Cada pàgina nova en català (/ca/...): existeix, <html lang="ca">, «noindex, follow», canònic a si mateixa.
 2. Cap pàgina nova en català surt a cap mapa del web (sitemap_index, page-sitemap, post-sitemap).
 3. robots.txt no bloqueja /ca/ (cap «Disallow» per a «*» ni per a /ca).
 4. Cap pàgina porta hreflang (ni <link rel="alternate" hreflang>, ni l'atribut a un enllaç).
 5. Cada botó d'idioma (pestanya ES/CA) de cada pàgina porta a una pàgina que existeix, i les parelles es corresponen:
    l'original en castellà porta a la traducció i la traducció porta a l'original.
 6. La pàgina original en castellà de cada traducció continua indexable (sense noindex).
Surt amb codi 1 si alguna cosa falla.
"""
import json, re, sys, urllib.request, urllib.error
from pathlib import Path
from urllib.parse import urlparse, unquote

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
SITE = json.loads((ROOT / "data" / "site.json").read_text(encoding="utf-8"))
LIVE = sys.argv[sys.argv.index("--viu") + 1].rstrip("/") if "--viu" in sys.argv else None
fails, notes = [], []


def get(path):
    """(codi, text) d'una adreça de la web (path com «/ca/x/» o «/robots.txt»)."""
    if LIVE:
        req = urllib.request.Request(LIVE + path, headers={"User-Agent": "comprova-idiomes"})
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return r.status, r.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as e:
            return e.code, ""
    p = DOCS / unquote(path).lstrip("/")
    if p.is_dir():
        p = p / "index.html"
    if not p.exists():
        return 404, ""
    return 200, p.read_text(encoding="utf-8", errors="replace")


def fail(msg):
    fails.append(msg)


# Parelles: de data/ca/**/*.json (camp «es» = l'original en castellà)
pairs = {}
for f in sorted((ROOT / "data" / "ca").rglob("*.json")):
    if f.name == "chrome.json" or f.parent.name == "contes":  # els contes de Hara en català no tenen parella en castellà (noindex, sense hreflang)
        continue
    d = json.loads(f.read_text(encoding="utf-8"))
    pairs[d["path"]] = d["es"]
# Pàgines en castellà que no són articles: la pestanya ES | CA hi surt només quan l'Aleix ho aprovi (build.py, ES_PAGE_TAB)
ES_NOINDEX_ORIGINAL = {d["path"] for d in (json.loads(f.read_text(encoding="utf-8")) for f in (ROOT / "data" / "pages").rglob("*.json")) if "noindex" in (d.get("robots") or "")}  # ja eren noindex abans de la traducció (p. ex. personalitzar galetes); acordat amb l'Aleix 18/12/2026
ES_PAGES = {json.loads(f.read_text(encoding="utf-8"))["path"] for f in (ROOT / "data" / "pages").rglob("*.json")}
# Sessions del curs de 40 dies: la parella (pestanya ES | CA, 18/12/2026) es porta a data/sessions/{es,ca}/, per número de sessió
_se = {json.loads(f.read_text(encoding="utf-8"))["n"]: json.loads(f.read_text(encoding="utf-8"))["path"] for f in (ROOT / "data" / "sessions" / "es").glob("*.json")}
_sc = {json.loads(f.read_text(encoding="utf-8"))["n"]: json.loads(f.read_text(encoding="utf-8"))["path"] for f in (ROOT / "data" / "sessions" / "ca").glob("*.json")}
SESS_PAIRS = {_sc[n]: _se[n] for n in _sc if n in _se}
print(f"Traduccions a data/ca/: {len(pairs)}  ({'web publicada ' + LIVE if LIVE else 'docs/'})")

# Mapes del web
sitemap_urls = set()
code, idx = get("/sitemap_index.xml")
if code != 200:
    fail(f"sitemap_index.xml: codi {code}")
for sm in re.findall(r"<loc>([^<]+)</loc>", idx):
    c, t = get(urlparse(sm).path)
    if c != 200:
        fail(f"{sm}: codi {c}")
    sitemap_urls |= set(re.findall(r"<loc>([^<]+)</loc>", t))
code, rb = get("/robots.txt")
if code != 200:
    fail(f"robots.txt: codi {code}")
star = re.search(r"User-agent:\s*\*\s*\n((?:(?!User-agent).*\n?)*)", rb)
star_rules = star.group(1) if star else ""
if re.search(r"^Disallow:\s*/\s*$", star_rules, re.M) or re.search(r"^Disallow:\s*/ca", rb, re.M):
    fail("robots.txt bloqueja /ca/ o tota la web per a «*»")

root = SITE["site_url"].rstrip("/")
for ca, es in pairs.items():
    url = f"/{ca}/"
    code, h = get(url)
    if code != 200:
        fail(f"{url}: no existeix (codi {code})")
        continue
    if not re.search(r'<html lang="ca"', h):
        fail(f'{url}: falta <html lang="ca">')
    robots = re.findall(r'<meta name="robots" content="([^"]*)"', h)
    if robots != ["noindex, follow"]:
        fail(f"{url}: meta robots és {robots}, havia de ser exactament «noindex, follow»")
    if f'<link rel="canonical" href="{root}/{ca}/">' not in h:
        fail(f"{url}: el canònic no és ell mateix")
    if f"{root}/{ca}/" in sitemap_urls or any("/ca/" in s for s in sitemap_urls):
        fail(f"{url}: surt a un mapa del web")
    # la parella en castellà
    c2, h2 = get(f"/{es}/" if es else "/")
    if c2 != 200:
        fail(f"/{es}/: l'original en castellà no existeix (codi {c2})")
    else:
        r2 = re.findall(r'<meta name="robots" content="([^"]*)"', h2)
        if any("noindex" in x for x in r2) and es not in ES_NOINDEX_ORIGINAL:
            fail(f"/{es}/: l'original en castellà ha quedat amb noindex ({r2})")
        if es in ES_PAGES:
            if 'class="langtab"' in h2:
                notes.append(f"/{es or ''}/: té la pestanya d'idioma (aprovat per l'Aleix el 18/12/2026)")
        elif f'href="/{ca}/"' not in h2 and f'href="{ca}/"' not in h2:
            fail(f"/{es}/: no porta cap botó d'idioma cap a /{ca}/")
        if f"{root}/{es}/" not in sitemap_urls and es:
            notes.append(f"/{es}/ no és al mapa del web (cal mirar-ho)")

# hreflang i botons d'idioma, a totes les pàgines
n_pages = n_tabs = 0
if LIVE:
    pages = [f"/{ca}/" for ca in pairs] + [f"/{es}/" for es in pairs.values()]
else:
    pages = []
    for f in sorted(DOCS.rglob("index.html")):
        rel = f.parent.relative_to(DOCS).as_posix()
        if rel.startswith("wp-content"):
            continue
        pages.append("/" + rel + "/" if rel != "." else "/")
for pg in pages:
    code, h = get(pg)
    if code != 200:
        fail(f"{pg}: codi {code}")
        continue
    n_pages += 1
    if re.search(r"hreflang", h, re.I):
        fail(f"{pg}: porta hreflang")
    tab = re.search(r'<div class="langtab".*?</div>', h, re.S)
    if not tab:
        continue
    n_tabs += 1
    links = re.findall(r'<a lang="(es|ca)" href="([^"]+)"', tab.group(0))
    if sorted(l for l, _ in links) != ["ca", "es"]:
        fail(f"{pg}: la pestanya d'idioma no té els dos botons ({links})")
    for lang, href in links:
        c, _ = get(urlparse(href).path)
        if c != 200:
            fail(f"{pg}: el botó {lang.upper()} porta a {href}, que no existeix (codi {c})")
    d = dict((l, h_) for l, h_ in links)
    es_path, ca_path = d.get("es", "").strip("/"), d.get("ca", "").strip("/")
    if not ((ca_path in pairs and pairs[ca_path] == es_path) or SESS_PAIRS.get(ca_path) == es_path):
        fail(f"{pg}: la parella {es_path!r} ↔ {ca_path!r} no és a data/ca/")
# i al revés: tota traducció té la pestanya a les dues pàgines
for ca, es in pairs.items():
    for pg in (f"/{ca}/", f"/{es}/" if es else "/"):
        c, h = get(pg)
        if pg == (f"/{es}/" if es else "/") and es in ES_PAGES:
            continue
        if c == 200 and 'class="langtab"' not in h:
            fail(f"{pg}: falta la pestanya d'idioma")

print(f"Pàgines mirades: {n_pages}; pàgines amb pestanya d'idioma: {n_tabs}")
for n in notes:
    print("Nota:", n)
if fails:
    print(f"\nFALLA ({len(fails)}):")
    for m in fails:
        print(" -", m)
    sys.exit(1)
print("Tot correcte.")
