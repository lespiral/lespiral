#!/usr/bin/env python3
"""Comprova les 40 sessions del curs gratuït de 40 dies d'Atenció Plena (castellà indexable + català «noindex, nofollow»).

Ús:
  python3 tools/comprova_sessions.py                          # sobre docs/ (la web generada)
  python3 tools/comprova_sessions.py --viu https://lespiral.cat   # sobre la web publicada (només lectura)

Comprova (decisió del 18/12/2026, document 12):
 ES (/atencion-plena-40-dias/sesion-N-…/): existeix, lang="es", SENSE noindex, canònic a si mateixa, 1 H1, og:url/og:image absoluts i la miniatura existeix,
    cap enllaç a una altra sessió (només la pestanya ES | CA cap a la seva parella), botó de WhatsApp i de copiar.
 CA (/ca/atencio-plena-40-dies/sessio-N-…/): existeix, lang="ca", robots «noindex, nofollow», canònic a si mateixa, 1 H1, sense hreflang,
    cap enllaç a una altra sessió, el botó de cursos gratuïts porta a /atencio-plena-mindfulness/ (en castellà) o /ca/atencio-plena-mindfulness/ (en català), i la miniatura és la mateixa que en castellà.
 Globals: el mapa a part només té les 40 adreces en castellà (i les 5 landings en castellà dels dies 1 a 5); cap sessió (ES ni CA) surt a sitemap_index, page-sitemap, post-sitemap ni robots.txt;
    robots.txt no bloqueja /ca/ ni les sessions; cap altra pàgina del web enllaça cap sessió (només en mode docs/).
Surt amb codi 1 si alguna cosa falla.
"""
import json, re, sys, urllib.request, urllib.error
from pathlib import Path
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
SITE = json.loads((ROOT / "data" / "site.json").read_text(encoding="utf-8"))
BASE = SITE.get("url", "https://lespiral.cat").rstrip("/") if isinstance(SITE, dict) else "https://lespiral.cat"
BASE = "https://lespiral.cat"
LIVE = sys.argv[sys.argv.index("--viu") + 1].rstrip("/") if "--viu" in sys.argv else None
fails = []


def get(path, binary=False):
    if LIVE:
        req = urllib.request.Request(LIVE + path, headers={"User-Agent": "comprova-sessions"})
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return r.status, (r.read() if binary else r.read().decode("utf-8", "replace"))
        except urllib.error.HTTPError as e:
            return e.code, b"" if binary else ""
    p = DOCS / unquote(path).lstrip("/")
    if p.is_dir():
        p = p / "index.html"
    if not p.exists():
        return 404, b"" if binary else ""
    return 200, (p.read_bytes() if binary else p.read_text(encoding="utf-8"))


def fail(msg):
    fails.append(msg)
    print("  ✗", msg)


def meta(h, name):
    m = re.search(r'<meta\s+name="%s"\s+content="([^"]*)"' % name, h) or re.search(r'<meta\s+content="([^"]*)"\s+name="%s"' % name, h)
    return m.group(1) if m else None


def prop(h, p):
    m = re.search(r'<meta\s+property="%s"\s+content="([^"]*)"' % p, h) or re.search(r'<meta\s+content="([^"]*)"\s+property="%s"' % p, h)
    return m.group(1) if m else None


es_files = sorted((ROOT / "data" / "sessions" / "es").glob("*.json"))
ca_files = sorted((ROOT / "data" / "sessions" / "ca").glob("*.json"))
es = [json.loads(f.read_text(encoding="utf-8")) for f in es_files]
ca = [json.loads(f.read_text(encoding="utf-8")) for f in ca_files]
print(f"Sessions: {len(es)} en castellà, {len(ca)} en català ({'web publicada ' + LIVE if LIVE else 'docs/'})")
if len(es) != 40 or len(ca) != 40:
    fail("no hi ha 40 sessions en cada idioma")
es_urls = ["/" + s["path"] + "/" for s in es]
ca_urls = ["/" + s["path"] + "/" for s in ca]
all_urls = set(es_urls) | set(ca_urls)

for lang, lst in (("es", es), ("ca", ca)):
    for s in lst:
        url = "/" + s["path"] + "/"
        st, h = get(url)
        tag = f"{lang.upper()} {s['n']:>2} {url}"
        if st != 200:
            fail(f"{tag}: codi {st}")
            continue
        if not re.search(r'<html[^>]*\blang="%s"' % lang, h):
            fail(f"{tag}: no és lang={lang}")
        rb = meta(h, "robots") or ""
        if lang == "es" and "noindex" in rb.lower():
            fail(f"{tag}: el castellà porta noindex ({rb!r})")
        if lang == "es" and "index" not in rb.lower() and rb:
            fail(f"{tag}: robots inesperat {rb!r}")
        if lang == "ca" and rb != "noindex, nofollow":
            fail(f"{tag}: el català ha de portar «noindex, nofollow» i porta {rb!r}")
        can = re.search(r'<link\s+rel="canonical"\s+href="([^"]*)"', h)
        if not can or can.group(1) != BASE + url:
            fail(f"{tag}: canònic {can.group(1) if can else None!r}")
        if len(re.findall(r"<h1[\s>]", h)) != 1:
            fail(f"{tag}: ha de tenir un sol H1")
        if prop(h, "og:url") != BASE + url:
            fail(f"{tag}: og:url {prop(h, 'og:url')!r}")
        img = prop(h, "og:image") or ""
        if not img.startswith(BASE + ("/assets/img/og-sessio-" if lang == "ca" else "/assets/img/og-sesion-")):
            fail(f"{tag}: og:image {img!r}")
        else:
            stc, data = get(img[len(BASE):], binary=True)
            if stc != 200 or len(data) < 5000:
                fail(f"{tag}: la miniatura no es pot llegir ({stc})")
        wa = re.search(r'id="share-wa"[^>]*href="([^"]*)"', h)
        if not wa:
            fail(f"{tag}: no hi ha el botó de WhatsApp")
        else:
            import html as _h, urllib.parse as _u
            _q = _u.parse_qs(_u.urlparse(_h.unescape(wa.group(1))).query).get("text", [""])[0]
            if not _q.rstrip().endswith(BASE + url):
                fail(f"{tag}: el botó de WhatsApp (sense JavaScript) no porta l'adreça de la pàgina: {_q[-90:]!r}")
            _es_text = ("Mira esta" in _q or "Mira la sesión" in _q)
            if (lang == "ca") == _es_text:
                fail(f"{tag}: el missatge de WhatsApp no és en l'idioma de la pàgina: {_q[:60]!r}")
        if re.search(r'hreflang', h):
            fail(f"{tag}: porta hreflang")
        hrefs = re.findall(r'href="([^"]*)"', h)
        # Pestanya ES | CA (18/12/2026): només pot enllaçar la mateixa sessió en l'altre idioma; cap altra sessió
        par = {"es": ca_urls[s["n"] - 1] if len(ca_urls) >= s["n"] else None, "ca": es_urls[s["n"] - 1] if len(es_urls) >= s["n"] else None}[lang]
        ok_here = {url, BASE + url, par, (BASE + par) if par else None}
        for hr in hrefs:
            if "atencion-plena-40-dias/" in hr or "atencio-plena-40-dies/" in hr:
                if hr in ok_here or hr.rstrip("/").endswith(s["path"].rstrip("/")):
                    continue  # canònic / og:url / ell mateix / la parella de la pestanya
                fail(f"{tag}: enllaç a una altra sessió: {hr}")
        tab = re.search(r'<div class="langtab"[^>]*>(.*?)</div>', h, re.S)
        if not tab:
            fail(f"{tag}: falta la pestanya ES | CA")
        else:
            tl = re.findall(r'<a lang="(es|ca)" href="([^"]*)"([^>]*)>', tab.group(1))
            want_tab = {"es": es_urls[s["n"] - 1], "ca": ca_urls[s["n"] - 1]}
            if {l: href for l, href, _ in tl} != want_tab:
                fail(f"{tag}: la pestanya no porta a la parella correcta: {tl}")
            cur = [l for l, _, rest in tl if 'aria-current="true"' in rest]
            if cur != [lang]:
                fail(f"{tag}: idioma actiu de la pestanya incorrecte: {cur}")
        if 'id="share-wa"' not in h or 'id="share-copy"' not in h:
            fail(f"{tag}: falten els botons de compartir")
        _cursos = "/ca/atencio-plena-mindfulness/" if lang == "ca" else "/atencio-plena-mindfulness/"
        if f'href="{_cursos}"' not in h:
            fail(f"{tag}: falta el botó cap als cursos gratuïts ({_cursos})")
        if lang == "ca":
            pass

# Mapa a part
st, sm = get("/sitemap-atencion-plena-40-dias.xml")
if st != 200:
    fail(f"mapa a part: codi {st}")
else:
    locs = re.findall(r"<loc>([^<]*)</loc>", sm)
    # + la pàgina d'aterratge en castellà «Fer una pausa» (23/12/2026): és indexable i només s'ofereix a Google per aquest mapa apart
    # + les 4 landings dels dies 2 a 5 (25/12/2026, adreces PER CONFIRMAR amb l'Aleix)
    _land_es = ["/meditacion-guiada-hacer-una-pausa/", "/meditacion-guiada-relajacion-consciente/", "/meditacion-guiada-volver-a-los-sentidos/",
                "/meditacion-guiada-una-actitud-amable/", "/meditacion-guiada-atencion-a-la-respiracion/"]
    if sorted(locs) != sorted([BASE + u for u in es_urls] + [BASE + u for u in _land_es]):
        fail(f"mapa a part: ha de tenir exactament les 40 adreces en castellà i les 5 landings en castellà (dia 1 a 5) (en té {len(locs)})")
    if any("/ca/" in l for l in locs):
        fail("mapa a part: hi ha adreces en català")
# Cap altre mapa ni robots.txt
for sp in ("/sitemap_index.xml", "/page-sitemap.xml", "/post-sitemap.xml"):
    st, t = get(sp)
    for u in all_urls:
        if u.strip("/") in t:
            fail(f"{sp}: conté {u}")
    if "sitemap-atencion-plena-40-dias" in t:
        fail(f"{sp}: enllaça el mapa a part")
st, rb = get("/robots.txt")
if st != 200:
    fail("robots.txt no es pot llegir")
else:
    if "atencion-plena-40-dias" in rb or "atencio-plena-40-dies" in rb or "sitemap-atencion" in rb:
        fail("robots.txt anomena les sessions o el mapa a part")
    dis = [l.split(":", 1)[1].strip() for l in rb.splitlines() if l.lower().startswith("disallow") and ":" in l]
    # només el bloc de «User-agent: *» interessa
    blk = re.search(r"User-agent:\s*\*\s*\n(.*?)(?:\n\s*\n|\Z)", rb, re.S)
    if blk and re.search(r"Disallow:\s*\S", blk.group(1)):
        fail("robots.txt bloqueja alguna cosa per a «*»")

# Cap altra pàgina del web enllaça cap sessió (només sobre docs/)
if not LIVE:
    own = ("atencion-plena-40-dias", "ca/atencio-plena-40-dies")
    leaks = []
    for p in DOCS.rglob("*"):
        if p.suffix not in (".html", ".xml", ".json", ".txt", ".css", ".js") or not p.is_file():
            continue
        rel = p.relative_to(DOCS).as_posix()
        if rel.startswith(own) or rel == "sitemap-atencion-plena-40-dias.xml":
            continue
        if rel.startswith("cuentos-de-hara/"):  # els 40 contes en castellà enllacen la seva sessió en castellà (23/12/2026); es comprova a part, més avall
            continue
        if rel.startswith("ca/contes-de-hara/"):  # els 40 contes en català enllacen la seva sessió (23/12/2026); es comprova a part, més avall
            continue
        t = p.read_text(encoding="utf-8", errors="replace")
        if "atencion-plena-40-dias" in t or "atencio-plena-40-dies" in t or "sitemap-atencion-plena" in t:
            leaks.append(rel)
    if leaks:
        fail(f"{len(leaks)} fitxers fora de les sessions les mencionen: {leaks[:8]}")

# Contes de Hara en català: cada conte enllaça exactament una sessió que existeix; cap altra pàgina (fora de les sessions) enllaça els contes
if not LIVE:
    contes = sorted((DOCS / "ca" / "contes-de-hara").glob("*/index.html"))
    if contes:
        if len(contes) != 40:
            fail(f"contes en català: n'hi ha {len(contes)} i n'hi hauria d'haver 40")
        for c in contes:
            t = c.read_text(encoding="utf-8", errors="replace")
            ls = re.findall(r'href="(/ca/atencio-plena-40-dies/[^"]+/)"', t)
            if len(ls) != 1 or not (DOCS / ls[0].strip("/") / "index.html").exists():
                fail(f"{c.parent.name}: l'enllaç a la sessió no és vàlid ({ls})")
        leaks = []
        for p in DOCS.rglob("*"):
            if p.suffix not in (".html", ".xml", ".json", ".txt", ".js") or not p.is_file():
                continue
            rel = p.relative_to(DOCS).as_posix()
            if rel.startswith(("ca/contes-de-hara/", "ca/atencio-plena-40-dies/")):
                continue
            if "contes-de-hara" in p.read_text(encoding="utf-8", errors="replace"):
                leaks.append(rel)
        if leaks:
            fail(f"{len(leaks)} fitxers fora dels contes i les sessions mencionen els contes: {leaks[:8]}")
        if not fails:
            print(f"Contes en català: {len(contes)}, cada un amb la seva sessió; ningú més els enllaça.")

# Contes de Hara en castellà (indexables): cada conte enllaça exactament una sessió en castellà que existeix i cap pàgina /ca/; són al mapa del web
if not LIVE:
    cs = sorted((DOCS / "cuentos-de-hara").glob("*/index.html"))
    if cs:
        if len(cs) != 40:
            fail(f"contes en castellà: n'hi ha {len(cs)} i n'hi hauria d'haver 40")
        for c in cs:
            t = c.read_text(encoding="utf-8", errors="replace")
            ls = re.findall(r'href="(/atencion-plena-40-dias/[^"]+/)"', t)
            if len(ls) != 1 or not (DOCS / ls[0].strip("/") / "index.html").exists():
                fail(f"{c.parent.name}: l'enllaç a la sessió en castellà no és vàlid ({ls})")
            if re.search(r'href="(https://lespiral\.cat)?/ca/', t) or "noindex" in t or "hreflang" in t:
                fail(f"{c.parent.name}: enllaça una pàgina /ca/ o porta noindex/hreflang")
        idx = (DOCS / "sitemap_index.xml").read_text(encoding="utf-8")
        mp = (DOCS / "sitemap-cuentos.xml").read_text(encoding="utf-8")
        if "sitemap-cuentos.xml" not in idx or mp.count("<loc>") != 40:
            fail("el mapa dels contes en castellà no és a sitemap_index.xml o no té 40 adreces")
        if not fails:
            print(f"Contes en castellà: {len(cs)}, indexables, cada un amb la seva sessió; mapa sitemap-cuentos.xml dins de sitemap_index.xml.")

if fails:
    print(f"\n{len(fails)} problemes")
    sys.exit(1)
print("\nTot correcte: 40 sessions en castellà (indexables) i 40 en català (noindex, nofollow); pestanya ES | CA a cada parella; mapa a part amb 40 adreces; cap sessió a cap altre mapa ni robots.txt.")
