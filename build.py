#!/usr/bin/env python3
"""Genera la web estàtica de L'Espiral (lespiral.cat) a la carpeta docs/.

Ús:  python3 build.py [--nomes adreça,adreça,...]

El mateix sistema que espiralosona.com i elarasocial.com (dades en JSON, plantilles Jinja, un sol full d'estils),
adaptat a una web que ve d'un WordPress i que ha de conservar-ne les adreces i el SEO:

- data/site.json: nom, adreça pública (publish), menú, contacte, punt del mapa (geo), dades per a Google
  (organization), ressenyes, peu, arxius (categoria i etiquetes) i adreces antigues (redirects).
- data/pages/<adreça>.json: una pàgina per fitxer (la portada és data/pages/index.json). Es publica a /<adreça>/.
- data/articles/<adreça>.json: un article (entrada del WordPress) per fitxer. Es publica a /<adreça>/.
- data/media.json: la biblioteca de mitjans (mides i text alternatiu de cada imatge).
- static/: es copia tal qual a docs/ (les imatges i PDF originals a wp-content/uploads/, els fitxers de verificació
  de Google, llms.txt).

Les adreces internes de les dades s'escriuen com a la web: "/contacto-3/". En generar, s'hi posa l'arrel de
la web (/lespiral/ a l'adreça de proves de GitHub, / amb el domini).

Amb --nomes, només es generen aquestes pàgines (per revisar-les abans de fer la resta).
"""
import copy as _copy, email.utils, html, json, math, re, shutil, sys, time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote, urlparse
from jinja2 import Environment, FileSystemLoader, select_autoescape
from markupsafe import Markup, escape

ROOT = Path(__file__).resolve().parent
DATA, SRC, OUT, STATIC = ROOT / "data", ROOT / "src", ROOT / "docs", ROOT / "static"
UPLOADS = STATIC / "wp-content" / "uploads"
ICONS = json.loads((SRC / "icons.json").read_text(encoding="utf-8"))

errors, warnings = [], []
site = json.loads((DATA / "site.json").read_text(encoding="utf-8"))
media = json.loads((DATA / "media.json").read_text(encoding="utf-8")) if (DATA / "media.json").exists() else {}
SITE_URL = site["site_url"].rstrip("/") + "/"           # l'adreça definitiva (canònic, mapes del web, dades per a Google)
PUBLISH = site["publish"]["url"].rstrip("/") + "/"       # on es publica ara
BASE = urlparse(PUBLISH).path or "/"                       # /lespiral/ a GitHub Pages, / amb el domini
NOINDEX = not site["publish"].get("index", False)

ONLY = None
if "--nomes" in sys.argv:
    ONLY = {p.strip("/") for p in sys.argv[sys.argv.index("--nomes") + 1].split(",")}

MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre"]
MESOS = ["gener", "febrer", "març", "abril", "maig", "juny", "juliol", "agost", "setembre", "octubre", "novembre", "desembre"]


def fecha(iso, lang="es"):
    y, m, d = (int(x) for x in iso[:10].split("-"))
    if lang == "ca":
        mes = MESOS[m - 1]
        return f"{d} {'d’' if mes[0] in 'ao' else 'de '}{mes} de {y}"
    return f"{d} de {MESES[m - 1]} de {y}"


# ---------------------------------------------------------------- adreces i imatges

def u(href):
    """Adreça de les dades → adreça a la web publicada. "/x/" → BASE + "x/"; la resta (http, mailto, tel, #) igual."""
    if href is None:
        return None
    if href.startswith("/") and not href.startswith("//"):
        return BASE + href[1:]
    return href


def canonical(path):
    return SITE_URL + (quote(path, safe="/").lower().replace("%2f", "/") + "/" if path else "")


def img_info(path):
    """Imatge de la biblioteca ("2023/05/x.jpg") → src, srcset, width, height (com WordPress)."""
    m = media.get(path)
    src = u("/wp-content/uploads/" + path)
    info = {"src": src, "srcset": "", "width": None, "height": None, "exists": (UPLOADS / path).exists()}
    if not info["exists"]:
        warnings.append(f"falta la imatge wp-content/uploads/{path}")
    if m:
        info["width"], info["height"] = m.get("w"), m.get("h")
        cands = [(s[0], s[1]) for s in m.get("sizes", []) if (UPLOADS / s[0]).exists()
                 and m.get("w") and m.get("h") and s[2] and abs(s[1] / s[2] - m["w"] / m["h"]) < 0.02]
        if cands and m.get("w"):
            cands.append((path, m["w"]))
            info["srcset"] = ", ".join(f"{u('/wp-content/uploads/' + f)} {w}w" for f, w in sorted(set(cands), key=lambda x: x[1]))
    return info


def media_by_url(src):
    mm = re.search(r"/wp-content/uploads/([^\"'?#]+)", src)
    if not mm:
        return None, None
    path = mm.group(1)
    if path in media:
        return path, media[path]
    # mida reduïda: foto-1024x683.jpg
    base = re.sub(r"-\d+x\d+(\.\w+)$", r"\1", path)
    return (base, media[base]) if base in media else (path, None)


IMG_TAG = re.compile(r"<img\b[^>]*>", re.I)

# Vídeos de YouTube que el WordPress mostrava a partir d'una adreça sola (bloc «embed» o paràgraf amb només l'adreça).
# A la web nova: un requadre que obre el vídeo a YouTube (el canal no deixa inserir-los en altres webs; l'Aleix
# ho revisarà quan els passi a un altre canal). La pàgina no carrega res de YouTube.
YT_EMBED = re.compile(
    r'<figure class="wp-block-embed[^"]*youtube[^"]*">\s*<div class="wp-block-embed__wrapper">\s*(https?://\S+?)\s*</div>\s*</figure>'
    r'|<p>\s*(https?://(?:www\.)?(?:youtu\.be/|youtube\.com/watch\?v=)[^\s<]+)\s*</p>')


def yt_box(m):
    url = m.group(1) or m.group(2)
    vid = re.search(r"(?:youtu\.be/|[?&]v=)([A-Za-z0-9_-]{11})", url)
    if not vid:
        return m.group(0)
    v = vid.group(1)
    return (f'<figure class="video"><a class="video__box" href="https://www.youtube.com/watch?v={v}" rel="noopener">'
            f'{icon("play")}<span>Ver el vídeo en YouTube</span></a></figure>')


def fix_html(h):
    """HTML de les dades → HTML de la web: adreces amb l'arrel, i les imatges amb mides i càrrega diferida."""
    if not h:
        return Markup("")
    h = YT_EMBED.sub(yt_box, h)
    h = re.sub(r'(href|src|poster)="(/[^"/][^"]*|/)"', lambda m: f'{m.group(1)}="{u(m.group(2))}"', h)
    h = re.sub(r'srcset="([^"]*)"', lambda m: 'srcset="' + re.sub(r"(^|,\s*)(/)(?!/)", lambda x: x.group(1) + BASE, m.group(1)) + '"', h)

    def one(m):
        tag = m.group(0)
        srcm = re.search(r'\ssrc="([^"]+)"', tag)
        if not srcm:
            return tag
        path, info = media_by_url(srcm.group(1))
        add = []
        if " loading=" not in tag:
            add.append('loading="lazy"')
        if " decoding=" not in tag:
            add.append('decoding="async"')
        if info and " width=" not in tag and " height=" not in tag:
            full = path == re.search(r"/wp-content/uploads/([^\"'?#]+)", srcm.group(1)).group(1)
            if full and info.get("w"):
                add.append(f'width="{info["w"]}" height="{info["h"]}"')
            else:
                d = re.search(r"-(\d+)x(\d+)\.\w+$", srcm.group(1))
                if d:
                    add.append(f'width="{d.group(1)}" height="{d.group(2)}"')
        if " alt=" not in tag:
            add.append('alt=""')
        if not add:
            return tag
        return re.sub(r"\s*/?>$", " " + " ".join(add) + ">", tag)
    h = IMG_TAG.sub(one, h)
    return Markup(h)


def icon(name, cls=None):
    if name not in ICONS:
        errors.append(f"la icona {name!r} no és a src/icons.json")
        return ""
    vb = ICONS.get(name + "__vb", "0 0 256 256")
    c = "i" + (" " + cls if cls else "")
    return Markup(f'<svg class="{c}" viewBox="{vb}" fill="currentColor" aria-hidden="true" focusable="false">{ICONS[name]}</svg>')


def plain(h, n=None):
    t = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", h or ""))).strip()
    if n:
        w = t.split()
        if len(w) > n:
            t = " ".join(w[:n]) + "…"
    return t


# ---------------------------------------------------------------- dades

def load_json(f):
    try:
        return json.loads(f.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        errors.append(f"{f.relative_to(ROOT)}: el JSON no és correcte ({e})")
        return None


pages = [p for p in (load_json(f) for f in sorted((DATA / "pages").rglob("*.json"))) if p]
# Còpia exacta d'una pàgina en una altra adreça (p. ex. per provar-la): el seu JSON només porta "path", "copy_of" (l'adreça de
# l'original) i les excepcions ("robots", "no_sitemap", "canonical_to"). Tota la resta (text, imatges, botons, imatge per compartir)
# es llegeix de l'original a cada build: la còpia no se'n pot separar. Per treure-la, n'hi ha prou d'esborrar el seu JSON.
_orig = {p["path"]: p for p in pages if not p.get("copy_of")}
for _i, _p in enumerate(pages):
    if _p.get("copy_of"):
        if _p["copy_of"] not in _orig:
            errors.append(f"data/pages: «{_p['path']}» és còpia de «{_p['copy_of']}», que no és cap pàgina (o ja és una còpia)")
            continue
        pages[_i] = {**_copy.deepcopy(_orig[_p["copy_of"]]), **_p}
articles =[a for a in (load_json(f) for f in sorted((DATA / "articles").glob("*.json"))) if a]
articles.sort(key=lambda a: (a["published"], a.get("ordre", 0), a.get("ordre", 0), a.get("ordre", 0), a.get("wp_id", 0)), reverse=True)
for a in articles:
    a["date_text"] = fecha(a["published"], a.get("lang", "es"))
    a["summary"] = plain(a["html"], 28)
    a["url"] = "/" + a["path"] + "/"
paths = {p["path"] for p in pages} | {a["path"] for a in articles}
by_path = {p["path"]: p for p in pages}
for p in pages:
    p["url"] = "/" + p["path"] + "/" if p["path"] else "/"

# ---------------------------------------------------------------- versió en català (data/ca/)
# Traduccions noves de pàgines i entrades en castellà, a /ca/<nom en català>/. Sempre amb «noindex, follow», fora dels
# mapes del web, dels feeds i dels arxius, sense hreflang i sense bloquejar res a robots.txt. Les pàgines que ja eren en
# català (lang "ca" a data/pages i data/articles) no hi tenen res a veure: no es toquen.
# Cada traducció porta "es": l'adreça de l'original en castellà (la parella; d'aquí surt la pestanya d'idioma).
CA_DIR = DATA / "ca"
CA_ROBOTS = "noindex, follow"
ca_articles = []
for f in sorted((CA_DIR / "articles").glob("*.json")) if (CA_DIR / "articles").exists() else []:
    a = load_json(f)
    if a:
        a["_file"] = f.relative_to(ROOT).as_posix()
        ca_articles.append(a)
ca_chrome_data = load_json(CA_DIR / "chrome.json") if (CA_DIR / "chrome.json").exists() else None
es_to_ca, ca_to_es = {}, {}
for a in ca_articles:
    for k in ("path", "es", "title", "description", "html", "published"):
        if not a.get(k):
            errors.append(f"{a['_file']}: falta «{k}»")
    if not a.get("path", "ca/").startswith("ca/") or a.get("path") in paths:
        errors.append(f"{a['_file']}: l'adreça {a.get('path')!r} ha de començar per ca/ i no pot coincidir amb cap pàgina")
    if a.get("es") not in {x["path"] for x in articles}:
        errors.append(f"{a['_file']}: l'original en castellà «{a.get('es')}» no és cap entrada de data/articles")
    if a.get("es") in es_to_ca or a.get("path") in ca_to_es:
        errors.append(f"{a['_file']}: parella repetida ({a.get('es')} → {a.get('path')})")
    es_to_ca[a.get("es")] = a.get("path")
    ca_to_es[a.get("path")] = a.get("es")
    if a.get("lang") != "ca":
        errors.append(f"{a['_file']}: lang ha de ser «ca»")


# Pàgines traduïdes (data/ca/pages/*.json): "path" ca/<nom> (la portada és "ca"), "es" l'adreça de l'original ("" = portada)
ca_pages = []
_es_pages = {x["path"]: x for x in pages if x.get("lang", "es") == "es"}
for f in sorted((CA_DIR / "pages").glob("*.json")) if (CA_DIR / "pages").exists() else []:
    p = load_json(f)
    if not p:
        continue
    p["_file"] = f.relative_to(ROOT).as_posix()
    ca_pages.append(p)
    if p.get("path") != "ca" and not str(p.get("path", "")).startswith("ca/"):
        errors.append(f"{p['_file']}: l'adreça {p.get('path')!r} ha de ser «ca» o començar per ca/")
    if p.get("path") in paths:
        errors.append(f"{p['_file']}: l'adreça {p.get('path')!r} coincideix amb una altra pàgina")
    if p.get("es") not in _es_pages:
        errors.append(f"{p['_file']}: l'original en castellà «{p.get('es')}» no és cap pàgina en castellà de data/pages")
    if p.get("es") in es_to_ca or p.get("path") in ca_to_es:
        errors.append(f"{p['_file']}: parella repetida ({p.get('es')} → {p.get('path')})")
    es_to_ca[p.get("es")] = p.get("path")
    ca_to_es[p.get("path")] = p.get("es")
    if p.get("lang") != "ca":
        errors.append(f"{p['_file']}: lang ha de ser «ca»")
    p["robots"] = None


def ca_href(href):
    """Adreça en castellà → la seva parella en català si ja existeix; si no, la mateixa (mentre no hi hagi la traducció)."""
    if not href or not href.startswith("/") or href.startswith("//"):
        return href
    m = re.match(r"^(/[^?#]*)(.*)$", href)
    key = m.group(1).strip("/")
    return ("/" + es_to_ca[key] + "/" + m.group(2)) if key in es_to_ca else href


def ca_links(h):
    return re.sub(r'(href=")(/[^"]*)(")', lambda m: m.group(1) + ca_href(m.group(2)) + m.group(3), h)


for a in ca_articles:
    a["html"] = ca_links(a.get("html", ""))
    a["date_text"] = fecha(a["published"], "ca")
    a["summary"] = plain(a["html"], 28)
    a["url"] = "/" + a["path"] + "/"
ca_articles.sort(key=lambda a: (a["published"], a.get("ordre", 0), a.get("ordre", 0), a.get("ordre", 0), a.get("wp_id", 0)), reverse=True)


def ca_deep(o):
    """Dins d'una pàgina traduïda, tots els enllaços interns porten a la parella en català si ja existeix."""
    if isinstance(o, dict):
        return {k: (ca_href(v) if k == "href" and isinstance(v, str) else ca_deep(v)) for k, v in o.items()}
    if isinstance(o, list):
        return [ca_deep(v) for v in o]
    if isinstance(o, str) and 'href="/' in o:
        return ca_links(o)
    return o


ca_pages = [{**ca_deep({k: v for k, v in p.items() if k != "_file"}), "_file": p["_file"]} for p in ca_pages]
for p in ca_pages:
    p["url"] = "/" + p["path"] + "/"


# ---------------------------------------------------------------- sessions del curs gratuït de 40 dies d'Atenció Plena
# data/sessions/es/*.json (castellà, indexables) i data/sessions/ca/*.json (català, «noindex, nofollow»). Decidit el 18/12/2026:
# cap enllaç visible des del web ni entre sessions; fora del mapa principal; mapa a part només amb les 40 adreces en castellà
# (sitemap-atencion-plena-40-dias.xml, que no surt a sitemap_index.xml ni a robots.txt); sense hreflang.
# Pestanya ES | CA (decidit per l'Aleix el 18/12/2026 a les 15:21, després de la publicació): cada sessió enllaça la mateixa sessió en l'altre idioma;
# les catalanes continuen «noindex, nofollow». La correspondència castellà ↔ català es porta a Drive («13 Taula de correspondència ES-CA de les sessions»),
# no a data/ca/correspondencia.csv.
SESS_ES_PREFIX, SESS_CA_PREFIX = "atencion-plena-40-dias/", "ca/atencio-plena-40-dies/"
SESS_ROBOTS_CA = "noindex, nofollow"
sessions_es, sessions_ca = [], []
for _lang, _lst in (("es", sessions_es), ("ca", sessions_ca)):
    _d = DATA / "sessions" / _lang
    for f in sorted(_d.glob("*.json")) if _d.exists() else []:
        s = load_json(f)
        if not s:
            continue
        s["_file"] = f.relative_to(ROOT).as_posix()
        s["lang"] = _lang
        _lst.append(s)
for s in sessions_es + sessions_ca:
    for k in ("n", "path", "title", "description", "og_title", "og_description", "og_image", "og_image_alt", "html", "wa_msg", "msgs"):
        if not s.get(k):
            errors.append(f"{s['_file']}: falta «{k}»")
    if not str(s.get("path", "")).startswith(SESS_ES_PREFIX if s["lang"] == "es" else SESS_CA_PREFIX):
        errors.append(f"{s['_file']}: l'adreça {s.get('path')!r} no segueix la convenció de les sessions")
    if s.get("path") in paths:
        errors.append(f"{s['_file']}: l'adreça {s.get('path')!r} coincideix amb una altra pàgina")
    h = s.get("html", "")
    if "atencion-plena-40-dias/" in h or "atencio-plena-40-dies/" in h:
        errors.append(f"{s['_file']}: una sessió no pot enllaçar cap altra sessió")
    if s["lang"] == "es" and re.search(r'href="/ca/', h):
        errors.append(f"{s['_file']}: les sessions en castellà no poden enllaçar cap pàgina en català")
    if s["lang"] == "ca" and s.get("html", "").count("<h1") != 1:
        errors.append(f"{s['_file']}: ha de tenir un sol H1")
_sess_paths = [s["path"] for s in sessions_es + sessions_ca]
if len(_sess_paths) != len(set(_sess_paths)):
    errors.append("sessions: adreça repetida")
if sessions_ca and {s["n"] for s in sessions_ca} != {s["n"] for s in sessions_es}:
    errors.append("sessions: el català i el castellà no tenen les mateixes sessions")
for s in sessions_ca:
    s["html"] = ca_links(s["html"])
# Botó de WhatsApp de cada sessió: l'adreça i el missatge són els de la PRÒPIA pàgina i del seu idioma (també sense JavaScript).
# L'HTML aprovat porta l'enllaç de la versió castellana a totes dues; aquí es refà per a cada pàgina (el script de sessio.html fa el mateix en viu).
def _wa_href(sess):
    return "https://wa.me/?text=" + quote(sess["wa_msg"] + SITE_URL + sess["path"] + "/", safe="!~*'()")
for s in sessions_es + sessions_ca:
    s["html"], _n = re.subn(r'(<a\b[^>]*\bid="share-wa"[^>]*\bhref=")[^"]*(")', lambda m: m.group(1) + html.escape(_wa_href(s), quote=True) + m.group(2), s["html"], count=1)
    if _n != 1:
        errors.append(f"{s['_file']}: no trobo el botó de WhatsApp (id=\"share-wa\")")
_sess_es_by_n = {s["n"]: s["path"] for s in sessions_es}
_sess_ca_by_n = {s["n"]: s["path"] for s in sessions_ca}

# ---------------------------------------------------------------- contes de Hara en català (data/ca/contes/*.json)
# 40 pàgines a /ca/contes-de-hara/conte-N-nom/. Decidit per l'Aleix el 23/12/2026: NO indexables («noindex, follow»), fora de tots els mapes del web
# i dels feeds, sense hreflang amb el castellà i sense enllaços des de la resta del web (només l'enllaç sessió ↔ conte). La versió en català que es
# posiciona és la d'espiralosona.com. L'àudio i la capçalera són els mateixos fitxers que els de les pàgines en castellà (/assets/audio/ i capcalera-cuento-…).
CONTE_PREFIX = "ca/contes-de-hara/"
contes_ca = []
for f in sorted((CA_DIR / "contes").glob("*.json")) if (CA_DIR / "contes").exists() else []:
    c = load_json(f)
    if not c:
        continue
    c["_file"] = f.relative_to(ROOT).as_posix()
    contes_ca.append(c)
for c in contes_ca:
    for k in ("n", "path", "title", "description", "og_title", "og_description", "og_image", "og_image_alt", "html", "wa_msg", "media_title"):
        if not c.get(k):
            errors.append(f"{c['_file']}: falta «{k}»")
    if not str(c.get("path", "")).startswith(CONTE_PREFIX):
        errors.append(f"{c['_file']}: l'adreça {c.get('path')!r} ha de començar per {CONTE_PREFIX}")
    if c.get("path") in paths:
        errors.append(f"{c['_file']}: l'adreça {c.get('path')!r} coincideix amb una altra pàgina")
    if c.get("html", "").count("<h1") != 1:
        errors.append(f"{c['_file']}: ha de tenir un sol H1")
    if re.search(r"hreflang|/cuentos-de-hara/|\[PENDENT|\[PER CONFIRMAR", c.get("html", "")):
        errors.append(f"{c['_file']}: no pot portar hreflang, enllaços als contes en castellà ni marques pendents")
    if len(re.findall(r'href="/ca/atencio-plena-40-dies/', c.get("html", ""))) != 1:
        errors.append(f"{c['_file']}: ha d'enllaçar exactament una sessió")
    c["path_url"] = "/" + c["path"] + "/"
_cp = [c["path"] for c in contes_ca]
if len(_cp) != len(set(_cp)) or (contes_ca and len(contes_ca) != 40):
    errors.append(f"contes: n'hi ha d'haver 40 i sense repetir (n'hi ha {len(contes_ca)})")
_sess_paths_set = {s["path"] for s in sessions_ca}
for c in contes_ca:
    # cada conte enllaça una sessió en català que existeix, i aquesta sessió enllaça el seu conte
    for h in re.findall(r'href="(/ca/atencio-plena-40-dies/[^"]+/)"', c["html"]):
        if h.strip("/") not in _sess_paths_set:
            errors.append(f"{c['_file']}: enllaça la sessió {h}, que no existeix")
        else:
            _s = next(x for x in sessions_ca if x["path"] == h.strip("/"))
            if f'href="/{c["path"]}/"' not in _s["html"]:
                errors.append(f"{c['_file']}: la sessió {h} no enllaça aquest conte")
for c in contes_ca:
    c["wa_msg"] = c["wa_msg"].strip()


# ---------------------------------------------------------------- pàgines d'aterratge «Fer una pausa» (anuncis d'Instagram, 23/12/2026)
# data/pausa/ca.json: /ca/mindfulness-en-catala/ («noindex, follow», fora del menú, del peu i de tots els mapes; no passa per ca_pages ni té pestanya).
# data/pausa/es.json: /meditacion-guiada-hacer-una-pausa/ (indexable, canònic a ella mateixa; només al mapa apart sitemap-atencion-plena-40-dias.xml).
# Sense hreflang entre les dues; cap enllaç des de la resta del web (es comprova més avall).
pausa_pages = []
# + data/pausa/ca-sessio-N.json: les landings dels dies 2 a 5 en català («noindex, follow», mateixes regles que la del dia 1)
# + data/pausa/es-sessio-N.json: les dels dies 2 a 5 en castellà (indexables, al mateix mapa apart que la del dia 1). Les 5 d'un idioma només s'enllacen entre elles.
for _l, _f in ([("es", DATA / "pausa" / "es.json"), ("ca", DATA / "pausa" / "ca.json")]
               + [("es", _x) for _x in sorted((DATA / "pausa").glob("es-sessio-*.json"))]
               + [("ca", _x) for _x in sorted((DATA / "pausa").glob("ca-sessio-*.json"))]):
    if _f.exists():
        _p = load_json(_f)
        _p["_file"] = _f.relative_to(ROOT).as_posix()
        for k in ("path", "title", "description", "og_title", "og_description", "og_image", "og_image_alt", "html", "header"):
            if not _p.get(k):
                errors.append(f"{_p['_file']}: falta «{k}»")
        if _p.get("html", "").count("<h1") != 1:
            errors.append(f"{_p['_file']}: ha de tenir un sol H1")
        if _p.get("path") in paths or _p.get("path") in _sess_paths:
            errors.append(f"{_p['_file']}: l'adreça {_p.get('path')!r} coincideix amb una altra pàgina")
        if _l == "es" and (re.search(r'href="/ca/', _p.get("html", "")) or _p.get("robots")):
            errors.append(f"{_p['_file']}: la pàgina en castellà ha de ser indexable i no enllaçar /ca/")
        if _l == "ca" and _p.get("robots") != "noindex, follow":
            errors.append(f"{_p['_file']}: la pàgina en català ha de portar «noindex, follow»")
        _p["lang"] = _l
        pausa_pages.append(_p)
pausa_es = [p for p in pausa_pages if p["lang"] == "es"]


# Comprovacions: les adreces internes de les dades porten a una pàgina que existeix
def internal_targets():
    out = set()
    for p in paths:
        out.add("/" + p + "/" if p else "/")
    return out


# ---------------------------------------------------------------- dades estructurades (com Rank Math)

def json_ld_curs(path, title, crumb, description, lang, published, modified):
    """Pàgines dels cursos d'Atenció Plena: només WebPage i BreadcrumbList (cap tipus Course ni mèdic; criteri 13, bloc 9A)."""
    url = canonical(path)
    graph = [
        {"@type": "WebPage", "@id": url + "#webpage", "url": url, "name": title, "description": description or None,
         "inLanguage": lang, "datePublished": published, "dateModified": modified or published,
         "breadcrumb": {"@id": url + "#breadcrumb"}},
        {"@type": "BreadcrumbList", "@id": url + "#breadcrumb", "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "Inicio", "item": SITE_URL},
            {"@type": "ListItem", "position": 2, "name": "Talleres y formaciones", "item": canonical("talleres-y-formaciones")},
            {"@type": "ListItem", "position": 3, "name": crumb, "item": url}]},
    ]
    return Markup(json.dumps({"@context": "https://schema.org", "@graph": [{k: v for k, v in g.items() if v} for g in graph]},
                             ensure_ascii=False).replace("</", "<\\/"))


def json_ld_simple(path, title, crumb, description, lang, published, modified):
    """Pàgina nova «Atenció Plena (mindfulness)»: només WebPage i BreadcrumbList (criteri 13, bloc 9A): cap tipus mèdic, cap preu, cap valoració pròpia."""
    url = canonical(path)
    graph = [
        {"@type": "WebPage", "@id": url + "#webpage", "url": url, "name": title, "description": description or None,
         "inLanguage": lang, "datePublished": published, "dateModified": modified or published,
         "breadcrumb": {"@id": url + "#breadcrumb"}},
        {"@type": "BreadcrumbList", "@id": url + "#breadcrumb", "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "Inicio", "item": SITE_URL},
            {"@type": "ListItem", "position": 2, "name": crumb, "item": url}]},
    ]
    return Markup(json.dumps({"@context": "https://schema.org", "@graph": [{k: v for k, v in g.items() if v} for g in graph]},
                             ensure_ascii=False).replace("</", "<\\/"))


def json_ld(kind, path, title, description, lang, published, modified, image=None, keyword=None, headline=None):
    url = canonical(path)
    org_id, place_id, site_id = SITE_URL + "#organization", SITE_URL + "#place", SITE_URL + "#website"
    c, g, o = site["contact"], site["geo"], site["organization"]
    address = {"@type": "PostalAddress", "streetAddress": c["address"], "addressLocality": c["city"],
               "addressRegion": c["region"], "postalCode": c["postal_code"], "addressCountry": c["country"]}
    graph = [
        {"@type": "Place", "@id": place_id, "address": address,
         "geo": {"@type": "GeoCoordinates", "latitude": g["lat"], "longitude": g["lng"]},
         "hasMap": f"https://www.google.com/maps/search/?api=1&query={g['lat']},{g['lng']}"},
        {"@type": "Organization", "@id": org_id, "name": o["name"], "url": SITE_URL.rstrip("/"), "email": o["email"],
         "address": address, "telephone": o["telephone"], "location": {"@id": place_id},
         "logo": {"@type": "ImageObject", "@id": SITE_URL + "#logo", "url": SITE_URL + o["logo"], "caption": o["name"], "inLanguage": "es"},
         **({"sameAs": o["same_as"]} if o.get("same_as") else {})},
        {"@type": "WebSite", "@id": site_id, "url": SITE_URL.rstrip("/"), "name": site["name"], "publisher": {"@id": org_id}, "inLanguage": "es"},
    ]
    page = {"@type": "CollectionPage" if kind == "archive" else "WebPage", "@id": url + "#webpage", "url": url, "name": title,
            "isPartOf": {"@id": site_id}, "inLanguage": lang}
    if published:
        page["datePublished"], page["dateModified"] = published, modified or published
    if path == "":
        page["about"] = {"@id": org_id}
    if image:
        img_url = SITE_URL + "wp-content/uploads/" + image
        m = media.get(image) or {}
        graph.append({"@type": "ImageObject", "@id": img_url, "url": img_url, **({"width": m["w"], "height": m["h"]} if m.get("w") else {}), "inLanguage": lang})
        page["primaryImageOfPage"] = {"@id": img_url}
    graph.append(page)
    if kind in ("page", "article"):
        a = site["author"]
        person_id = SITE_URL + "#" + a["id"]
        graph.append({"@type": "Person", "@id": person_id, "name": a["name"], "worksFor": {"@id": org_id}})
        art = {"@type": "BlogPosting" if kind == "article" else "Article", "@id": url + "#richSnippet", "headline": headline or title,
               "description": description or None, "datePublished": published, "dateModified": modified or published,
               "author": {"@id": person_id, "name": a["name"]}, "publisher": {"@id": org_id},
               "isPartOf": {"@id": url + "#webpage"}, "mainEntityOfPage": {"@id": url + "#webpage"}, "inLanguage": lang}
        if keyword:
            art["keywords"] = keyword
        if image:
            art["image"] = {"@id": SITE_URL + "wp-content/uploads/" + image}
        graph.append({k: v for k, v in art.items() if v})
    return Markup(json.dumps({"@context": "https://schema.org", "@graph": graph}, ensure_ascii=False).replace("</", "<\\/"))


# ---------------------------------------------------------------- plantilles

def card_like(col):
    ts = [b["t"] for b in col]
    return "img" in ts and "h" in ts


def row_kind(cols):
    if len(cols) == 1:
        return "single"
    if len(cols) >= 2 and all(card_like(c) for c in cols):
        return "cards"
    if len(cols) == 2:
        only_img = [all(b["t"] == "img" for b in c) for c in cols]
        if any(only_img) and not all(only_img):
            return "split-img-right" if only_img[1] else "split-img-left"
    return "cols"


def first_section_is_head(p):
    s = (p.get("sections") or [None])[0]
    if not s or p.get("no_head"):  # no_head: la primera franja no és una capçalera (títol dins d'una franja normal)
        return False
    blocks = [b for c in s["cols"] for b in c]
    # La capçalera: la primera franja si té foto de fons, o si és d'una sola columna i porta l'H1
    return bool(s.get("bg")) or (len(s["cols"]) == 1 and any(b["t"] == "h" and b.get("tag") == "h1" for b in blocks))


def group_buttons(blocks):
    """Botons seguits → un sol grup (van a la mateixa línia)."""
    out = []
    for b in blocks:
        if b["t"] == "btn":
            if out and out[-1]["t"] == "btns":
                out[-1]["items"].append(b)
            else:
                out.append({"t": "btns", "items": [b]})
        else:
            out.append(b)
    return out


def split_head(p):
    """Si la capçalera (primera franja amb l'H1) porta també contingut (com el llistat d'articles de /articulos/),
    a la capçalera només hi van els títols i els botons del principi; la resta passa a la franja següent."""
    secs = p.get("sections") or []
    if not secs or p.get("show_title") or not first_section_is_head(p) or len(secs[0]["cols"]) != 1:
        return
    col = secs[0]["cols"][0]
    n = 0
    while n < len(col) and col[n]["t"] in ("h", "btn"):
        n += 1
    if 0 < n < len(col):
        rest = {"cols": [col[n:]]}
        secs[0] = dict(secs[0], cols=[col[:n]])
        secs.insert(1, rest)


def ld_titol(p):
    """Títol i descripció de les dades estructurades: congelats fins a finals de gener de 2027 (ld_title / ld_description, si existeixen)."""
    t = p.get("ld_title") or p.get("seo_title") or p["title"]
    d = p["ld_description"] if "ld_description" in p else p.get("description")
    return t, d


def assign_bands(p):
    """Color de cada franja: capçalera, foto de fons, fosca, o blanc i blau clar alternats."""
    split_head(p)
    if (site.get("maps") or {}).get("reviews_on"):
        # Ressenyes noves activades: l'apartat antic «Opiniones de Google» es retira (data/site.json → maps.reviews_on)
        p["sections"] = [s for s in (p.get("sections") or []) if not s.get("old_reviews")]
    alt = 0
    for i, s in enumerate(p.get("sections") or []):
        if i == 0 and first_section_is_head(p) and not p.get("show_title"):
            s["_band"] = "head"
        elif s.get("bg"):
            s["_band"] = "photo"
        elif s.get("tone") == "dark":
            s["_band"] = "dark"
        elif s.get("band") in ("white", "soft", "stone", "dark", "strip"):
            # Color de franja triat a mà (només disseny; data/pages/index.json): ritme com el d'espiralosona.com
            s["_band"] = s["band"]
        else:
            s["_band"] = "soft" if alt % 2 else "white"
            alt += 1


def simple_autop(t):
    return "".join(f"<p>{x.strip()}</p>" for x in re.split(r"\n\s*\n", t or "") if x.strip())


curs40 = load_json(DATA / "curs-40-hara.json")
curs40.update(og_image_width=curs40["image"]["width"], og_image_height=curs40["image"]["height"], og_image_alt=curs40["image"]["alt"])
paths.add(curs40["path"])

env = Environment(loader=FileSystemLoader(SRC / "templates"), autoescape=select_autoescape(["html", "xml"]), trim_blocks=True, lstrip_blocks=True)
env.filters.update(cah=ca_href, u=u, fix=fix_html, plain=plain, fecha=fecha, row_kind=row_kind, group_buttons=group_buttons, wpautop=simple_autop)
env.globals.update(cursos_ap=load_json(DATA / "cursos-atencio-plena.json"), anunci_ap=load_json(DATA / "anunci-atencio-plena.json"), icon=icon, img_info=img_info, site=site, noindex=NOINDEX, base=BASE, version=str(int(time.time())),
                   articles=articles, by_path=by_path, Markup=Markup)

def _resolve(items):
    out = []
    for n in items:
        m = dict(n)
        m["href"] = ca_href(n["es"])
        if n.get("children"):
            m["children"] = _resolve(n["children"])
        out.append(m)
    return out


ES_UI = {"call": "Llamar", "directions": "Cómo llegar (Google Maps)", "open_maps": "Abrir en Google Maps",
         "map_note": "Para ver aquí el mapa hay que aceptar el aviso de Google.", "cookie_prefs": "Preferencias de cookies",
         "map_title": "Mapa:", "map_google": "Mapa de Google", "rv_aria": "Opiniones de Google de", "rv_src": site["reviews"]["label"],
         "rv_more": "Más opiniones en Google Maps", "rv_of": "de", "new_tab": "(se abre en una pestaña nueva)", "pager_aria": "Paginación",
         "prev": "« Anterior", "next": "Siguiente »", "last_aria": "Últimos artículos (se desliza hacia los lados)",
         "bio_more": "Ver formación completa", "bio_less": "Ocultar formación", "steps_aria": "Los tres pasos",
         "reviews_button": site["reviews"]["button"], "reviews_label": site["reviews"]["label"]}
CA_UI = {"call": "Truca", "directions": "Com arribar-hi (Google Maps)", "open_maps": "Obre a Google Maps",
         "map_note": "Per veure aquí el mapa cal acceptar l'avís de Google.", "cookie_prefs": "Preferències de galetes",
         "map_title": "Mapa:", "map_google": "Mapa de Google", "rv_aria": "Opinions de Google de", "rv_src": "Opinió de Google",
         "rv_more": "Més opinions a Google Maps", "rv_of": "de", "new_tab": "(s'obre en una pestanya nova)", "pager_aria": "Paginació",
         "prev": "« Anterior", "next": "Següent »", "last_aria": "Últims articles (es desllisa cap als costats)",
         "bio_more": "Veure la formació completa", "bio_less": "Amagar la formació", "steps_aria": "Els tres passos",
         "reviews_button": "Llegeix les nostres opinions a Google", "reviews_label": "Opinió de Google"}
ES_CHROME = {"ui": ES_UI, "is_ca": False, "tagline": site["tagline"], "skip": "Ir al contenido", "brand_aria_tail": ", inicio",
             "brand_kind": "Centro de Psicoterapia",
             "menu_open": "Abrir el menú", "menu_close": "Cerrar el menú", "submenu_aria": "Submenú de", "nav_aria": "Menú principal", "lang_aria": "Idioma",
             "mbar_aria": "Contacto rápido", "mbar_call": "Llamar", "wa_float_aria": "Escríbenos por WhatsApp",
             "cta": site["cta"], "nav": site["nav"], "consent": site["consent"],
             "footer": {**site["footer"], "h_web": "La web", "h_contact": "Contacto", "h_projects": "Otros proyectos", "h_legal": "Legal"},
             "talk": {"text": "¿Quieres hablar de lo que te pasa? Cuéntanos y te orientamos.", "cita": "Pedir una cita", "wa": "Escribir por WhatsApp"}}
CA_CHROME = None
if ca_chrome_data:
    cf = ca_chrome_data["footer"]
    CA_CHROME = {**ca_chrome_data, "ui": CA_UI, "home": ca_href("/"), "is_ca": True, "cta": {"text": ca_chrome_data["cta"]["text"], "href": ca_href(ca_chrome_data["cta"]["es"])},
                 "nav": _resolve(ca_chrome_data["nav"]),
                 "footer": {**site["footer"], **{k: v for k, v in cf.items() if k not in ("links", "legal", "kit_digital_alt")},
                            "links": _resolve(cf["links"]), "legal": _resolve(cf["legal"]),
                            "kit_digital": [{**k, "alt": alt} for k, alt in zip(site["footer"]["kit_digital"], cf["kit_digital_alt"])]}}
env.globals.update(ES_CHROME=ES_CHROME, CA_CHROME=CA_CHROME, ca_recent=[])

REVIEWS_MARK = "<div data-ressenyes></div>"


def with_reviews(h):
    """Al lloc on hi havia el requadre de Trustindex, l'espai de ressenyes (decisió 7)."""
    if REVIEWS_MARK not in str(h):
        return h
    r = env.get_template("parts.html").module.reviews()
    return Markup(str(h).replace(REVIEWS_MARK, str(r)))


env.filters["with_reviews"] = with_reviews
for p in pages:
    assign_bands(p)
for p in ca_pages:
    assign_bands(p)
# Llistat d'articles en català (per a /ca/articles/): les traduccions i l'article que ja era en català
ca_list = sorted(ca_articles + [a for a in articles if a.get("lang") == "ca"], key=lambda a: (a["published"], a.get("ordre", 0), a.get("ordre", 0), a.get("ordre", 0), a.get("wp_id", 0)), reverse=True)
env.globals.update(ca_list=ca_list)

PAGES_DONE = []


# La pestanya ES | CA a les pàgines en castellà que no són articles no es posa fins que l'Aleix ho aprovi (encara hi surt només a la banda catalana)
ES_PAGE_TAB = True
ES_ARTICLE_PATHS = {a["path"] for a in articles}


def render(template, path, **ctx):
    """path: "" (portada), "contacto-3", "category/articulos/page/2"... o un fitxer ("404.html")."""
    is_file = path.endswith(".html") or path.endswith(".xml") or path.endswith(".txt")
    ctx.setdefault("chrome", ES_CHROME)
    # Pestanya d'idioma: només a les pàgines que tenen parella (la traducció existeix), sempre amb les dues adreces
    if path in es_to_ca and (path in ES_ARTICLE_PATHS or ES_PAGE_TAB):
        ctx.setdefault("alt_lang", {"current": "es", "es": "/" + path + "/" if path else "/", "ca": "/" + es_to_ca[path] + "/"})
    elif path in ca_to_es:
        es_p = ca_to_es[path]
        ctx.setdefault("alt_lang", {"current": "ca", "es": "/" + es_p + "/" if es_p else "/", "ca": "/" + path + "/"})
        if path not in {a["path"] for a in ca_articles}:
            ctx.setdefault("es_path", es_p)
    canon_to = ctx.pop("canonical_to", None)     # còpia d'una pàgina: el canònic apunta a l'original
    out = env.get_template(template).render(path=path, canonical=None if is_file else canonical(canon_to or path), **ctx)
    dest = OUT / path if is_file else OUT / path / "index.html"
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(out, encoding="utf-8")
    PAGES_DONE.append(path)
    return out


def want(path):
    return ONLY is None or path in ONLY


if errors:
    print("No s'ha generat la web. Cal arreglar:", *("- " + e for e in errors), sep="\n")
    sys.exit(1)

# docs/ es torna a fer cada vegada; static/ (imatges originals) s'hi copia només si ha canviat
if OUT.exists():
    for x in OUT.iterdir():
        if x.name != "wp-content":
            shutil.rmtree(x) if x.is_dir() else x.unlink()
OUT.mkdir(exist_ok=True)
n_static = 0
for f in STATIC.rglob("*"):
    if f.is_file():
        d = OUT / f.relative_to(STATIC)
        if not d.exists() or d.stat().st_size != f.stat().st_size:
            d.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(f, d)
            n_static += 1

pending = 0
for p in pages:
    if not want(p["path"]):
        continue
    lang = p.get("lang", "es")
    if p.get("template") == "recursos":
        # Pàgina d'aterratge per a WhatsApp (recursos.html): capçalera mínima, noindex (el JSON porta «robots»), fora del mapa («no_sitemap») i sense dades estructurades
        out = render("recursos.html", p["path"], page=p, lang=lang, head=False, paged=None, page_title=p.get("seo_title") or p["title"],
                     description=p.get("description"), og_type="website", og_image=p.get("og_image"), ld=None)
        pending += out.count("[PENDENT") + out.count("[PER CONFIRMAR")
        continue
    if p.get("template") in ("curs", "anunci", "guia"):
        # Pàgines dels cursos d'Atenció Plena (curs.html) i d'anunci dels quatre cursos (anunci.html): només WebPage + BreadcrumbList, en català
        out = render(p["template"] + ".html", p["path"], page=p, lang=lang, head=False, paged=None, page_title=p.get("seo_title") or p["title"],
                     description=p.get("description"), og_type="website", og_image=p.get("og_image"), canonical_to=p.get("canonical_to"),
                     ld=json_ld_curs(p.get("canonical_to") or p["path"], ld_titol(p)[0], p.get("crumb") or p["title"], ld_titol(p)[1], lang, p.get("published"), p.get("modified")))
        pending += out.count("[PENDENT") + out.count("[PER CONFIRMAR")
        continue
    if p.get("ld_simple"):
        # Pàgina feta amb els blocs de les pàgines (page.html) però amb només WebPage + BreadcrumbList (data/pages/atencio-plena-mindfulness.json)
        out = render("page.html", p["path"], page=p, lang=lang, head=first_section_is_head(p), paged=None, page_title=p.get("seo_title") or p["title"],
                     description=p.get("description"), og_type="website", og_image=p.get("og_image"),
                     ld=json_ld_simple(p["path"], ld_titol(p)[0], p.get("crumb") or p["title"], ld_titol(p)[1], lang, p.get("published"), p.get("modified")))
        pending += out.count("[PENDENT") + out.count("[PER CONFIRMAR")
        continue
    tpl = "home.html" if p["path"] == "" else "page.html"
    head = first_section_is_head(p)
    out = render(tpl, p["path"], page=p, lang=lang, head=head, paged=None, page_title=p.get("seo_title") or p["title"],
                 description=p.get("description"), og_type="website" if p["path"] == "" else "article",
                 og_image=p.get("og_image"), ld=json_ld("page", p["path"], ld_titol(p)[0], ld_titol(p)[1], lang,
                 p.get("published"), p.get("modified"), p.get("image"), p.get("keyword"), p.get("title")))
    pending += out.count("[PENDENT") + out.count("[PER CONFIRMAR")
    # /articulos/: el llistat té paginació (/articulos/page/2/...), 9 per pàgina, com ara
    for s in p.get("sections") or []:
        for b in [b for c in s["cols"] for b in c]:
            if b["t"] == "articles" and b.get("paginated"):
                n = b["n"]
                total = math.ceil(len(articles) / n)
                for k in range(2, total + 1):
                    render("page.html", f"{p['path']}/page/{k}", page=p, lang=lang, head=head, page_title=p.get("seo_title") or p["title"],
                           description=p.get("description"), og_type="article", og_image=p.get("og_image"), paged=k,
                           ld=json_ld("page", f"{p['path']}/page/{k}", ld_titol(p)[0], ld_titol(p)[1], lang,
                                      p.get("published"), p.get("modified"), p.get("image")))

# Pàgines traduïdes (data/ca/pages/): noindex, follow; fora de mapes i feeds; sense hreflang
for p in ca_pages:
    if not want(p["path"]):
        continue
    if p.get("template") == "recursos":
        # Versió catalana de la pàgina d'aterratge (recursos.html): sempre noindex, follow i sense dades estructurades
        out = render("recursos.html", p["path"], page=p, lang="ca", head=False, paged=None, page_title=p.get("seo_title") or p["title"],
                     description=p.get("description"), og_type="website", og_image=p.get("og_image"), robots_meta=CA_ROBOTS, chrome=CA_CHROME, ld=None)
        pending += out.count("[PENDENT") + out.count("[PER CONFIRMAR")
        continue
    head = first_section_is_head(p)
    tpl = "home.html" if p["es"] == "" else "page.html"
    ld_t, ld_d = ld_titol(p)
    out = render(tpl, p["path"], page=p, lang="ca", head=head, paged=None, page_title=p.get("seo_title") or p["title"],
                 description=p.get("description"), og_type="website" if p["es"] == "" else "article", og_image=p.get("og_image"),
                 robots_meta=CA_ROBOTS, chrome=CA_CHROME,
                 ld=json_ld("page", p["path"], ld_t, ld_d, "ca", p.get("published"), p.get("modified"), p.get("image"), p.get("keyword"), p.get("title")))
    pending += out.count("[PENDENT") + out.count("[PER CONFIRMAR")
    for s in p.get("sections") or []:
        for b in [b for c in s["cols"] for b in c]:
            if b["t"] == "articles" and b.get("paginated"):
                total = math.ceil(len(ca_list) / b["n"])
                for k in range(2, total + 1):
                    render("page.html", f"{p['path']}/page/{k}", page=p, lang="ca", head=head, page_title=p.get("seo_title") or p["title"],
                           description=p.get("description"), og_type="article", og_image=p.get("og_image"), paged=k,
                           robots_meta=CA_ROBOTS, chrome=CA_CHROME,
                           ld=json_ld("page", f"{p['path']}/page/{k}", ld_t, ld_d, "ca", p.get("published"), p.get("modified"), p.get("image")))

for i, a in enumerate(articles):
    if not want(a["path"]):
        continue
    lang = a.get("lang", "es")
    # «nomes_llistats»: surt als llistats, mapa i feeds, però no als blocs de recents ni a la navegació dels altres articles
    newer = next((x for x in reversed(articles[:i]) if not x.get("nomes_llistats")), None)
    older = next((x for x in articles[i + 1:] if not x.get("nomes_llistats")), None)
    out = render("article.html", a["path"], article=a, lang=lang, page_title=a.get("seo_title") or a["title"],
                 description=a.get("description"), og_type="article", og_image=a.get("og_image"), newer=newer, older=older,
                 ld=json_ld("article", a["path"], ld_titol(a)[0], ld_titol(a)[1], lang,
                            a["published"], a.get("modified"), a.get("image"), a.get("keyword"), a["title"]))
    pending += out.count("[PENDENT") + out.count("[PER CONFIRMAR")

# Traduccions en català (data/ca/articles/): noindex, follow; no entren a cap llistat, mapa ni feed
for a in ca_articles:
    if not want(a["path"]):
        continue
    out = render("article.html", a["path"], article=a, lang="ca", page_title=a.get("seo_title") or a["title"],
                 description=a.get("description"), og_type="article", og_image=a.get("og_image"), newer=None, older=None,
                 robots_meta=CA_ROBOTS, chrome=CA_CHROME, ca_recent=[x for x in ca_articles if x["path"] != a["path"] and not x.get("nomes_llistats")],
                 ld=json_ld("article", a["path"], ld_titol(a)[0], ld_titol(a)[1], "ca", a["published"], a.get("modified"), a.get("image"), a.get("keyword"), a["title"]))
    pending += out.count("[PENDENT") + out.count("[PER CONFIRMAR")

# Sessions del curs de 40 dies (sessio.html): castellà indexable; català «noindex, nofollow». Cap llistat, mapa principal ni feed.
for s in sessions_es + sessions_ca:
    if not want(s["path"]):
        continue
    ca = s["lang"] == "ca"
    # Pestanya ES | CA: només si la sessió té parella (les dues adreces van sempre juntes)
    alt = {"current": s["lang"], "es": "/" + _sess_es_by_n[s["n"]] + "/", "ca": "/" + _sess_ca_by_n[s["n"]] + "/"} if s["n"] in _sess_es_by_n and s["n"] in _sess_ca_by_n else None
    out = render("sessio.html", s["path"], page=s, lang=s["lang"], page_title=s["title"], description=s["description"], og_type="article",
                 og_image=s["og_image"], ld=None, **({"alt_lang": alt} if alt else {}), **({"robots_meta": SESS_ROBOTS_CA, "chrome": CA_CHROME} if ca else {}))
    pending += out.count("[PENDENT") + out.count("[PER CONFIRMAR")

# Contes de Hara en català (conte.html): «noindex, follow»; cap llistat, mapa ni feed; sense pestanya d'idioma
for c in contes_ca:
    if not want(c["path"]):
        continue
    out = render("conte.html", c["path"], page=c, lang="ca", page_title=c["title"], description=c["description"], og_type="article",
                 og_image=c["og_image"], ld=None, robots_meta=CA_ROBOTS, chrome=CA_CHROME)
    pending += out.count("[PENDENT") + out.count("[PER CONFIRMAR")

# Pàgines d'aterratge «Fer una pausa» (pausa.html): ES indexable (mapa apart), CA «noindex, follow». Sense pestanya d'idioma ni hreflang.
for pg in pausa_pages:
    if not want(pg["path"]):
        continue
    ca = pg["lang"] == "ca"
    out = render("pausa.html", pg["path"], page=pg, lang=pg["lang"], page_title=pg["title"], description=pg["description"], og_type="article",
                 og_desc=pg.get("og_description"), og_image=pg["og_image"], ld=None, **({"robots_meta": CA_ROBOTS, "chrome": CA_CHROME} if ca else {}))
    pending += out.count("[PENDENT") + out.count("[PER CONFIRMAR")

# Presentació del curs «40 setmanes de la transformació de Hara» (curs40.html; textos a data/curs-40-hara.json). Pàgina nova
# només en català: «noindex, follow», fora de mapes i feeds, sense hreflang ni pestanya d'idioma. Només WebPage.
if want(curs40["path"]):
    url40 = canonical(curs40["path"])
    ld40 = Markup(json.dumps({"@context": "https://schema.org", "@type": "WebPage", "@id": url40 + "#webpage", "url": url40,
                              "name": curs40["seo_title"], "description": curs40["description"], "inLanguage": "ca",
                              "datePublished": curs40["published"], "dateModified": curs40["modified"]}, ensure_ascii=False).replace("</", "<\\/"))
    out = render("curs40.html", curs40["path"], page=curs40, lang="ca", page_title=curs40["seo_title"], description=curs40["description"],
                 og_type="website", og_image=curs40["image"]["src"], ld=ld40, robots_meta=CA_ROBOTS, chrome=CA_CHROME)
    pending += out.count("[PENDENT") + out.count("[PER CONFIRMAR")

# Arxius: /category/articulos/ (10 per pàgina) i /tag/<etiqueta>/, amb paginació, com ara
arch = site["archives"]
groups = [("category/" + arch["category"]["slug"], arch["category"]["name"], [a for a in articles if arch["category"]["slug"] in a.get("categories", [])], None)]
for slug, name in arch["tags"].items():
    groups.append(("tag/" + slug, name, [a for a in articles if slug in a.get("tags", [])], arch.get("tag_descriptions", {}).get(slug)))
for base_path, name, items, desc in groups:
    per = arch["category"]["per_page"]
    total = max(1, math.ceil(len(items) / per))
    for k in range(1, total + 1):
        path = base_path if k == 1 else f"{base_path}/page/{k}"
        if not want(path) and ONLY is not None:
            continue
        title = f"Arxius de {name} - L'Espiral" if k == 1 else f"Arxius de {name} - Página {k} de {total} - L'Espiral"
        render("archive.html", path, lang="es", page_title=title, description=None, og_type="article", name=name, desc=desc,
               items=items[(k - 1) * per:k * per], k=k, total=total, base_path=base_path,
               ld=json_ld("archive", path, title, None, "es", None, None))

render("404.html", "404.html", lang="es", page_title="Página no encontrada - L'Espiral", description=None, og_type="website", ld=None)

# Adreces antigues: porten a la nova a l'instant (GitHub Pages no fa redireccions 301)
REDIRECT = """<!doctype html>
<html lang="es"><head><meta charset="utf-8"><meta name="robots" content="noindex">
<title>L'Espiral</title><link rel="canonical" href="{canon}"><meta http-equiv="refresh" content="0; url={to}">
</head><body><p>Esta página ha cambiado de dirección: <a href="{to}">{canon}</a></p></body></html>
"""
n_red = 0
for old, to in site.get("redirects", {}).items():
    old = old.strip("/")
    if old in paths:
        errors.append(f"data/site.json (redirects): /{old}/ és una pàgina de la web; no pot portar a una altra")
        continue
    target = to.strip("/")
    if not to.startswith("http") and target.split("#")[0] not in paths and target.split("/page/")[0] not in {g[0] for g in groups}:
        errors.append(f"data/site.json (redirects): /{old}/ porta a {to}, que no existeix")
        continue
    if ONLY is not None and target.split("#")[0] not in ONLY:
        continue
    dest = OUT / old / "index.html"
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(REDIRECT.format(to=html.escape(u(to)), canon=html.escape(SITE_URL + to.lstrip("/"))), encoding="utf-8")
    n_red += 1

# Feeds RSS: /feed/ i /category/articulos/feed/ (els 10 últims articles, com WordPress)
def rss(path, title, link, items):
    now = email.utils.format_datetime(datetime.now(timezone.utc))
    out = env.get_template("feed.xml").render(title=title, link=link, items=items[:10], self_url=SITE_URL + path + "/", now=now,
                                              pubdate=lambda d: email.utils.format_datetime(datetime.fromisoformat(d[:10]).replace(tzinfo=timezone.utc)),
                                              absolute=lambda h: Markup(re.sub(r'(href|src)="/(?!/)', lambda m: f'{m.group(1)}="{SITE_URL}', h)))
    d = OUT / path / "index.html"
    d.parent.mkdir(parents=True, exist_ok=True)
    d.write_text(out, encoding="utf-8")


if ONLY is None:
    rss("feed", site["name"], SITE_URL.rstrip("/"), articles)
    rss("category/articulos/feed", f"{site['name']} » Artículos", SITE_URL + "category/articulos/", articles)

# Mapes del web amb els mateixos noms que ara: sitemap_index.xml, post-sitemap.xml i page-sitemap.xml
def images_of(obj):
    found = []
    if obj.get("image"):
        found.append(obj["image"])
    blob = json.dumps(obj.get("sections") or []) + (obj.get("html") or "")
    for m in re.finditer(r'(?:"src": "|/wp-content/uploads/)([0-9]{4}/[0-9]{2}/[^"\s<>?#]+?\.(?:jpe?g|png|webp|gif))', blob, re.I):
        p = m.group(1)
        if p not in found:
            found.append(p)
    return found


def sitemap(name, entries):
    rows = []
    for loc, lastmod, imgs in entries:
        im = "".join(f"\n\t\t<image:image>\n\t\t\t<image:loc>{escape(SITE_URL + 'wp-content/uploads/' + quote(i))}</image:loc>\n\t\t</image:image>" for i in imgs)
        rows.append(f"\t<url>\n\t\t<loc>{escape(loc)}</loc>\n\t\t<lastmod>{lastmod}</lastmod>{im}\n\t</url>")
    (OUT / name).write_text('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" '
                            'xmlns:image="http://www.google.com/schemas/sitemap-image/1.1" '
                            'xsi:schemaLocation="http://www.sitemaps.org/schemas/sitemap/0.9 http://www.sitemaps.org/schemas/sitemap/0.9/sitemap.xsd '
                            'http://www.google.com/schemas/sitemap-image/1.1 http://www.google.com/schemas/sitemap-image/1.1/sitemap-image.xsd" '
                            'xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + "\n".join(rows) + "\n</urlset>\n", encoding="utf-8")


if ONLY is None:
    post_entries = [(canonical(a["path"]), a.get("modified") or a["published"], images_of(a)) for a in articles]
    page_entries = [(canonical(p["path"]), p.get("modified") or p.get("published"), images_of(p))
                    for p in sorted(pages, key=lambda p: (p["path"] != "", p.get("modified") or ""), reverse=False) if not p.get("no_sitemap")]
    sitemap("post-sitemap.xml", post_entries)
    sitemap("page-sitemap.xml", page_entries)
    last_post = max(e[1] for e in post_entries)
    last_page = max(e[1] for e in page_entries)
    (OUT / "sitemap_index.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n<sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        f"\t<sitemap>\n\t\t<loc>{SITE_URL}post-sitemap.xml</loc>\n\t\t<lastmod>{last_post}</lastmod>\n\t</sitemap>\n"
        f"\t<sitemap>\n\t\t<loc>{SITE_URL}page-sitemap.xml</loc>\n\t\t<lastmod>{last_page}</lastmod>\n\t</sitemap>\n"
        # Contes de Hara en castellà (23/12/2026, «publica» de l'Aleix): mapa a part (static/sitemap-cuentos.xml) dins de l'índex
        + (f"\t<sitemap>\n\t\t<loc>{SITE_URL}sitemap-cuentos.xml</loc>\n\t\t<lastmod>2026-12-23</lastmod>\n\t</sitemap>\n"
           if (STATIC / "sitemap-cuentos.xml").exists() else "")
        + "</sitemapindex>\n", encoding="utf-8")

if ONLY is None and sessions_es:
    # Mapa a part: només les adreces en castellà de les sessions (no és a sitemap_index.xml ni a robots.txt ni hi ha cap enllaç)
    _today = time.strftime("%Y-%m-%d")
    (OUT / "sitemap-atencion-plena-40-dias.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        + "".join(f"\t<url>\n\t\t<loc>{escape(canonical(s['path']))}</loc>\n\t\t<lastmod>{_today}</lastmod>\n\t</url>\n"
                 for s in sorted(sessions_es, key=lambda s: s["n"]))
        + "".join(f"\t<url>\n\t\t<loc>{escape(canonical(p['path']))}</loc>\n\t\t<lastmod>{p.get('modified') or _today}</lastmod>\n\t</url>\n" for p in pausa_es)
        + "</urlset>\n", encoding="utf-8")

(OUT / "assets").mkdir(exist_ok=True)
shutil.copy(SRC / "site.css", OUT / "assets" / "site.css")
shutil.copy(SRC / "site.js", OUT / "assets" / "site.js")
shutil.copytree(SRC / "img", OUT / "assets" / "img", dirs_exist_ok=True)
shutil.copytree(SRC / "fonts", OUT / "assets" / "fonts", dirs_exist_ok=True)   # lletres servides des de la mateixa web (no des de Google Fonts)
(OUT / ".nojekyll").write_text("")
# robots.txt. En proves: no hi entra ningú. Amb el domini: hi entren els cercadors i els robots de cerca de les IA
# (OAI-SearchBot, ChatGPT-User, Claude-SearchBot, PerplexityBot...: calen perquè les IA puguin citar la web).
# Els robots que entrenen les IA, segons la decisió 21 (data/site.json, "ai_training": "permet" o "bloqueja").
AI_TRAINING_BOTS = ["GPTBot", "ClaudeBot", "Google-Extended", "CCBot", "Applebot-Extended", "Meta-ExternalAgent", "Bytespider"]
BLOCKED_BOTS = ["AhrefsBot", "SemrushBot", "MJ12bot", "DotBot", "Rogerbot", "BLEXBot", "SerpstatBot",
                "PetalBot", "Bytespider", "Amazonbot", "Baiduspider", "YandexBot", "Sogou"]
if NOINDEX:
    (OUT / "robots.txt").write_text("User-agent: *\nDisallow: /\n")
else:
    decision = site.get("ai_training")
    if decision not in ("permet", "bloqueja"):
        print("ATENCIÓ: falta la decisió 21 (data/site.json, \"ai_training\": \"permet\" o \"bloqueja\"). No es publica amb el domini sense decidir-ho.")
        sys.exit(1)
    rb = "User-agent: *\nAllow: /\n"
    # Els mateixos bloquejos que el robots.txt del WordPress (llegit el 9/11/2026; l'Aleix vol mantenir-los):
    # eines de SEO, robots agressius i cercadors estrangers.
    rb += "\n# Eines de SEO, robots agressius i cercadors estrangers (com a la web anterior)\n" + "".join(
        f"User-agent: {b}\nDisallow: /\n" for b in BLOCKED_BOTS)
    if decision == "bloqueja":
        rb += "\n# Robots que entrenen models d'IA (decisió 21): no\n" + "".join(f"User-agent: {b}\n" for b in AI_TRAINING_BOTS) + "Disallow: /\n"
    rb += f"\nSitemap: {SITE_URL}sitemap_index.xml\n"
    (OUT / "robots.txt").write_text(rb)
if (ROOT / "CNAME").exists():
    shutil.copy(ROOT / "CNAME", OUT / "CNAME")

# Imatges de compartir (data/og.json): només toca les etiquetes og:image i twitter de cada pàgina
sys.path.insert(0, str(ROOT / "tools"))
from aplica_og import aplica as aplica_og
aplica_og(OUT, SITE_URL)

# Enllaços interns de les dades que no porten enlloc
known = internal_targets() | {"/" + a["path"] + "/" for a in ca_articles} | {"/" + p["path"] + "/" for p in ca_pages} | {"/" + o.strip("/") + "/" for o in site.get("redirects", {})} | {"/" + g[0] + "/" for g in groups} | {"/feed/", "/category/articulos/feed/"}
broken = set()
for f in OUT.rglob("index.html"):
    for m in re.finditer(r'href="' + re.escape(BASE) + r'([^"#?]*)', f.read_text(encoding="utf-8")):
        tgt = m.group(1)
        if tgt.startswith(("wp-content/", "assets/")) or tgt.endswith((".pdf", ".xml", ".txt", ".html", ".jpg", ".png")):
            if not (OUT / tgt).exists():
                broken.add((f.parent.relative_to(OUT).as_posix(), "/" + tgt))
            continue
        t = "/" + tgt if tgt else "/"
        if not t.endswith("/") and "." not in t.rsplit("/", 1)[-1]:
            t += "/"          # GitHub Pages porta /adreça a /adreça/ tot sol
        t = re.sub(r"/page/\d+/$", "/", t)
        if t not in known:
            broken.add((f.parent.relative_to(OUT).as_posix(), t))

if errors:
    print("Cal arreglar:", *("- " + e for e in errors), sep="\n")
    sys.exit(1)
print(f"Fet: {len(PAGES_DONE)} pàgines generades; {n_red} adreces antigues redirigides; {n_static} fitxers copiats de static/; "
      f"{pending} marques [PENDENT] o [PER CONFIRMAR]. adreça={PUBLISH} cercadors={'no' if NOINDEX else 'sí'}")
if broken:
    print(f"Enllaços interns que no porten enlloc ({len(broken)}):")
    for src, t in sorted(broken)[:60]:
        print(f"  /{src}/ → {t}")
for w in sorted(set(warnings))[:20]:
    print("Avís:", w)

# Taula de correspondència castellà ↔ català (data/ca/correspondencia.csv): cada pàgina i entrada en castellà amb la seva parella
BILINGUAL_PAGES = {"condicions-dinscripcio-pagament-i-cancel·lacio"}
if ONLY is None:
    import csv
    with open(CA_DIR / "correspondencia.csv", "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["tipus", "castellà", "català", "estat"])
        for kind, items in (("pàgina", sorted(p["path"] for p in pages if p.get("lang", "es") == "es")),
                            ("entrada", sorted(a["path"] for a in articles if a.get("lang", "es") == "es"))):
            for pth in items:
                c = es_to_ca.get(pth)
                w.writerow([kind, "/" + pth + "/" if pth else "/", "/" + c + "/" if c else "", "traduïda" if c else ("bilingüe (una sola pàgina amb les dues versions)" if pth in BILINGUAL_PAGES else "pendent")])
