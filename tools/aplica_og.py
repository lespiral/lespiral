"""Imatges de compartir (WhatsApp i xarxes), 1200x630.

data/og.json diu, per a cada adreça, quina imatge i quin text alternatiu. Només toca les etiquetes
og:image*, twitter:card i twitter:image de docs/. El build.py l'executa al final; també va sol:
    python3 tools/aplica_og.py
Una pàgina que no surt a data/og.json es queda com la genera el build.py.
"""
import html, json, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TAG = re.compile(r'<meta (?:property="og:image(?::\w+)?"|name="twitter:image") content="[^"]*">')
CARD = re.compile(r'<meta name="twitter:card" content="[^"]*">')


def aplica(out, site_url):
    dades = json.loads((ROOT / "data" / "og.json").read_text(encoding="utf-8"))
    fets, falten = 0, []
    for path, o in dades.items():
        f = out / path.strip("/") / "index.html"
        if not f.exists():
            falten.append(path)
            continue
        if not (out / o["image"].lstrip("/")).exists():
            sys.exit(f"Falta la imatge de compartir {o['image']} ({path})")
        s = f.read_text(encoding="utf-8")
        if not CARD.search(s):
            falten.append(path)
            continue
        url = html.escape(site_url.rstrip("/") + o["image"])
        alt = html.escape(o["alt"])
        tags = (f'<meta property="og:image" content="{url}">'
                '<meta property="og:image:type" content="image/jpeg">'
                '<meta property="og:image:width" content="1200">'
                '<meta property="og:image:height" content="630">'
                f'<meta property="og:image:alt" content="{alt}">'
                '<meta name="twitter:card" content="summary_large_image">'
                f'<meta name="twitter:image" content="{url}">')
        head, sep, body = s.partition("</head>")
        head = CARD.sub(lambda m: tags, TAG.sub("", head), count=1)
        f.write_text(head + sep + body, encoding="utf-8")
        fets += 1
    return fets, falten


if __name__ == "__main__":
    site = json.loads((ROOT / "data" / "site.json").read_text(encoding="utf-8"))
    n, falten = aplica(ROOT / "docs", site["site_url"])
    print(f"Imatges de compartir posades a {n} pàgines; sense aplicar: {falten}")
