#!/usr/bin/env python3
"""Importa els 40 contes de Hara en català (paquet «contes-ca-lespiral-pagines-v2.zip», 23/12/2026) i les 40 imatges OG.

- data/ca/contes/conte-NN.json: una pàgina per conte (cos de <main> amb classes «s-…»; capçalera i peu els posa la web).
- src/img/og-conte-N-slug.jpg: imatges per compartir (1200×630).
- src/site.css: només les regles que les sessions encara no tenen, dins «.sess.cnt» (no canvia cap pàgina existent).
- data/sessions/ca/sessio-NN.json: afegeix a cada sessió en català l'enllaç al seu conte (frase del paquet de sessions).

Ús: python3 -I tools/importa_contes_ca.py <carpeta contes-ca-lespiral> <carpeta sessions-lespiral>
És idempotent (es pot repetir).
"""
import html as H
import json
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CONTES, SESSIONS = Path(sys.argv[1]), Path(sys.argv[2])
KEEP = {"wrap", "sr-only"}           # classes que ja són globals a la web
SKIP_ROOT = {"topbar", "topbar__link", "brand", "brand__logo", "brand__name", "brand__sub", "footer", "skip"}
KEYFRAMES = {"breathe": "sess-breathe", "lane": "sess-lane", "blink": "sess-blink"}


def sclass(m):
    toks = []
    for t in m.group(1).split():
        toks.append(t if (t in KEEP or t.startswith("is-")) else "s-" + t)
    return 'class="' + " ".join(toks) + '"'


# ------------------------------------------------------------------ pàgines
out_dir = ROOT / "data" / "ca" / "contes"
out_dir.mkdir(parents=True, exist_ok=True)
sess_files = {int(re.match(r"sessio-(\d+)-", p.name).group(1)): p for p in (SESSIONS / "paginas").glob("sessio-*.html")}
conte_files = sorted((CONTES / "paginas").glob("conte-*.html"))
assert len(conte_files) == 40, len(conte_files)
existing_sess = {}
for d in (ROOT / "docs" / "ca" / "atencio-plena-40-dies").iterdir():
    existing_sess[int(re.match(r"sessio-(\d+)-", d.name).group(1))] = d.name
assert len(existing_sess) == 40

conte_slug = {}
for f in conte_files:
    m = re.match(r"conte-(\d+)-(.+)\.html$", f.name)
    conte_slug[int(m.group(1))] = f"conte-{int(m.group(1))}-{m.group(2)}"

for f in conte_files:
    t = f.read_text(encoding="utf-8")
    m = re.match(r"conte-(\d+)-(.+)\.html$", f.name)
    n = int(m.group(1))
    slug = conte_slug[n]
    head = t[: t.find("<body")]
    g = lambda pat: H.unescape(re.search(pat, head, re.S).group(1))
    title = g(r"<title>(.*?)</title>")
    desc = g(r'<meta name="description" content="(.*?)">')
    og_title = g(r'<meta property="og:title" content="(.*?)">')
    og_desc = g(r'<meta property="og:description" content="(.*?)">')
    og_alt = g(r'<meta property="og:image:alt" content="(.*?)">')
    assert re.search(r'<meta name="robots" content="noindex,follow">', head)
    assert f'href="https://lespiral.cat/ca/contes-de-hara/{slug}/"' in head, f.name
    main = re.search(r"<main id=\"contenido\">(.*?)</main>", t, re.S).group(1)
    script = t[t.rfind("<script>"):]
    media_title = re.search(r"title:(\"[^\"]*\")", script).group(1)
    wa_msg = re.search(r"var msg = (\"(?:[^\"\\]|\\.)*\");", script).group(1)
    media_title, wa_msg = json.loads(media_title), json.loads(wa_msg)
    player_title = re.search(r'data-title="([^"]*)"', main).group(1)
    body = re.sub(r'class="([^"]+)"', sclass, main).strip()
    # la imatge de la capçalera és la primera de la pàgina: no es carrega en diferit
    body = body.replace('fetchpriority="high"', 'fetchpriority="high" loading="eager"', 1)
    # la sessió d'aquest conte: la que ja és publicada (el nom pot diferir del del paquet)
    old = f"/ca/atencio-plena-40-dies/{[x for x in [existing_sess[n]] ][0]}/"
    hrefs = re.findall(r'href="(/ca/atencio-plena-40-dies/[^"]+/)"', body)
    assert len(hrefs) == 1, (f.name, hrefs)
    body = body.replace(hrefs[0], old)
    assert body.count("<h1") == 1
    assert "/cuentos-de-hara/" not in body and "hreflang" not in body
    data = {
        "n": n, "slug": slug, "lang": "ca", "path": f"ca/contes-de-hara/{slug}",
        "title": title, "description": desc, "og_title": og_title, "og_description": og_desc,
        "og_image": f"/assets/img/og-{slug}.jpg", "og_image_alt": og_alt, "og_image_width": 1200, "og_image_height": 630,
        "player_title": player_title, "media_title": media_title, "wa_msg": wa_msg + " ",
        "sessio_paquet": hrefs[0], "sessio": old,
        "html": body,
    }
    (out_dir / f"conte-{n:02d}.json").write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    src_og = CONTES / "assets" / "img" / f"og-{slug}.jpg"
    assert src_og.exists(), src_og
    shutil.copyfile(src_og, ROOT / "src" / "img" / src_og.name)

# ------------------------------------------------------------------ enllaç conte a cada sessió existent
done = 0
for n in range(1, 41):
    sf = ROOT / "data" / "sessions" / "ca" / f"sessio-{n:02d}.json"
    s = json.loads(sf.read_text(encoding="utf-8"))
    pack = sess_files[n].read_text(encoding="utf-8")
    a = re.search(r'<a href="/ca/contes-de-hara/%s/">[^<]*</a>' % re.escape(conte_slug[n]), pack)
    assert a, n
    anchor = a.group(0)
    if f"/ca/contes-de-hara/{conte_slug[n]}/" in s["html"]:
        continue
    i = s["html"].find('aria-labelledby="hara"')
    j = s["html"].find("</p>", s["html"].find("<p>", i))
    assert i > 0 and s["html"][j - 20:j].endswith("al seu dia a dia."), (n, s["html"][j - 40:j])
    s["html"] = s["html"][:j] + " " + anchor + "." + s["html"][j:]
    sf.write_text(json.dumps(s, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    done += 1
print("sessions amb enllaç nou:", done)

# ------------------------------------------------------------------ CSS
css_all = (ROOT / "src" / "site.css").read_text(encoding="utf-8")
MARK = "/* ===== Contes de Hara (conte.html)"


def split_top(css):
    """[(prelude, body)] de primer nivell, sense comentaris."""
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    res, i, n = [], 0, len(css)
    while i < n:
        j = css.find("{", i)
        if j < 0:
            break
        prelude = css[i:j].strip()
        depth, k = 1, j + 1
        while depth and k < n:
            depth += (css[k] == "{") - (css[k] == "}")
            k += 1
        res.append((prelude, css[j + 1:k - 1]))
        i = k
    return res


def norm(s):
    return re.sub(r"\s+", "", s).replace(";}", "}").rstrip(";")


def flat(css):
    """{(media, selector): declaracions normalitzades}"""
    d = {}
    for pre, body in split_top(css):
        if pre.startswith("@media"):
            for p2, b2 in split_top(body):
                for s in p2.split(","):
                    d[(pre, norm(s))] = norm(b2)
        elif pre.startswith("@"):
            continue
        else:
            for s in pre.split(","):
                d[("", norm(s))] = norm(body)
    return d


site_css = css_all[: css_all.find(MARK)] if MARK in css_all else css_all
have = flat(site_css)
kf_have = {m.group(1) for m in re.finditer(r"@keyframes\s+([\w-]+)", site_css)}

pack_css = re.search(r"<style>(.*?)</style>", conte_files[0].read_text(encoding="utf-8"), re.S).group(1)
pack_css = re.sub(r"/\*.*?\*/", "", pack_css, flags=re.S)


def tr_sel(sel):
    sel = sel.strip()
    if not sel.startswith("."):
        return None
    first = re.match(r"\.([\w-]+)", sel).group(1)
    if first in SKIP_ROOT:
        return None
    return re.sub(r"\.([A-Za-z_][\w-]*)", lambda m: "." + (m.group(1) if (m.group(1) in KEEP or m.group(1).startswith("is-")) else "s-" + m.group(1)), sel)


def tr_decl(b):
    for k, v in KEYFRAMES.items():
        b = re.sub(r"(animation(?:-name)?\s*:[^;}]*?)\b%s\b" % k, lambda m, v=v: m.group(1) + v, b)
    return b


new_rules, new_kf = [], []
for pre, body in split_top(pack_css):
    if pre.startswith("@font-face"):
        continue
    if pre.startswith("@keyframes"):
        name = pre.split()[1]
        if name not in KEYFRAMES and "sess-" + name not in kf_have:
            new_kf.append((name, body))
        continue
    if pre.startswith("@media"):
        inner = []
        for p2, b2 in split_top(body):
            sels = [tr_sel(s) for s in p2.split(",")]
            for s in [x for x in sels if x]:
                if have.get((pre, norm(".sess " + s))) != norm(tr_decl(b2)):
                    inner.append((s, tr_decl(b2).strip()))
        if inner:
            new_rules.append((pre, inner))
        continue
    for s in [tr_sel(x) for x in pre.split(",")]:
        if s and have.get(("", norm(".sess " + s))) != norm(tr_decl(body)):
            new_rules.append(("", [(s, tr_decl(body).strip())]))

lines = [MARK + " · només a les pàgines dels contes (classe «.sess.cnt»); afegeix el que les sessions no tenen i no canvia cap pàgina existent ===== */"]
for name, body in new_kf:
    lines.append(f"@keyframes cnt-{name}{{{body.strip()}}}")
for pre, inner in new_rules:
    rules = "\n".join(f".sess.cnt {s}{{{b}}}" for s, b in inner)
    lines.append(rules if not pre else f"{pre}{{\n{rules}\n}}")
blk = "\n".join(lines).replace("animation:", "animation:")
# els keyframes nous es fan servir amb el prefix cnt-
for name, _ in new_kf:
    blk = re.sub(r"(animation(?:-name)?\s*:[^;}]*?)\b%s\b(?!\{)" % name, lambda m: m.group(1) + "cnt-" + name, blk)
(ROOT / "src" / "site.css").write_text(site_css.rstrip("\n") + "\n\n" + blk + "\n", encoding="utf-8")
print("regles CSS noves:", sum(len(i) for _, i in new_rules), "keyframes nous:", [k for k, _ in new_kf])
