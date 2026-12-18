#!/usr/bin/env python3
"""Treu els textos a traduir d'una pàgina en castellà (data/pages/<adreça>.json) per traduir-los en un fitxer de text.

Ús:  python3 tools/ca_pag_extrau.py <adreça de la pàgina en castellà> [sortida.txt]
     (la portada és «index»; les adreces amb barra, com psicoterapias/psicoterapia-adultos, tal qual)

Format de sortida: dues línies de capçalera (es:, slug:) i, per a cada text, una línia «=== <camí dins del JSON>» seguida del text.
Els textos que ja s'han traduït en una altra pàgina en català (mateix text exacte) es posen sols, amb «=== camí [=]», i no cal tornar-los a traduir.
Després: python3 tools/ca_pag_aplica.py fitxer.txt
"""
import json, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKIP = {"t", "tone", "src", "href", "icon", "fig", "id", "lang", "level", "path", "wp_id", "published", "modified", "canonical_wp",
        "template", "robots", "h1_inventari", "og_image", "image", "bg", "n", "variant", "es", "new_tab", "mobile", "paginated", "excerpt",
        "alt_bool", "row", "show_title", "ld_simple", "no_sitemap", "band", "clamp", "old_reviews", "cta", "map", "bio_open"}
TEXT = {"title", "seo_title", "ld_title", "description", "ld_description", "og_title", "og_image_alt", "keyword", "html", "text", "alt", "caption",
        "label", "intro", "bio", "who", "crumb", "kicker", "lead", "tag"}
HTAGS = {"h1", "h2", "h3", "h4", "h5", "h6", "p", "div", "span"}


def strings(o, path=""):
    """(camí, text) de tots els textos traduïbles, en ordre."""
    if isinstance(o, dict):
        for k, v in o.items():
            if k in SKIP:
                continue
            p = f"{path}.{k}" if path else k
            if isinstance(v, str):
                if k in TEXT and not (k == "tag" and v in HTAGS) and re.search(r"[A-Za-zÀ-ÿ]", re.sub(r"<[^>]+>", "", v)):
                    yield p, v
            else:
                yield from strings(v, p)
    elif isinstance(o, list):
        for i, v in enumerate(o):
            yield from strings(v, f"{path}.{i}")


def load(slug):
    f = ROOT / "data" / "pages" / (slug + ".json")
    return json.loads(f.read_text(encoding="utf-8"))


def memo():
    m = {}
    for f in sorted((ROOT / "data" / "ca" / "pages").glob("*.json")) if (ROOT / "data" / "ca" / "pages").exists() else []:
        ca = json.loads(f.read_text(encoding="utf-8"))
        es = load(ca["es"] or "index") if ca["es"] != "" else load("index")
        e, c = dict(strings(es)), dict(strings(ca))
        for k, v in e.items():
            if k in c and c[k] != v:
                m[v] = c[k]
    return m


if __name__ == "__main__":
    slug = sys.argv[1]
    page = load(slug)
    mm = memo()
    out = [f"es: {page['path']}", "slug: ca/", ""]
    n = known = 0
    for p, v in strings(page):
        if v in mm:
            out.append(f"=== {p} [=]\n{mm[v]}")
            known += 1
        else:
            out.append(f"=== {p}\n{v}")
            n += 1
    if "--nou" in sys.argv:  # només el que cal traduir
        out = out[:3] + [b for b in out[3:] if " [=]\n" not in b]
    text = "\n".join(out) + "\n"
    if len(sys.argv) > 2 and not sys.argv[2].startswith("--"):
        Path(sys.argv[2]).write_text(text, encoding="utf-8")
        print(f"{n} textos per traduir, {known} ja traduïts → {sys.argv[2]}")
    else:
        print(text)
