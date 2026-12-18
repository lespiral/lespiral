#!/usr/bin/env python3
"""Crea data/ca/articles/<slug>.json a partir d'un fitxer de text amb la traducció.
Format del fitxer:
  es: <slug de l'article en castellà>
  slug: <slug en català>
  title: ...
  seo_title: ...
  description: ...
  ---
  <html traduït>
La resta de camps (dates, imatge, categories, etiquetes) es copien de l'original en castellà.
Ús: python3 tools/ca_afegeix.py fitxer1.txt fitxer2.txt ..."""
import json, re, sys
from pathlib import Path
R = Path(__file__).resolve().parent.parent
for f in sys.argv[1:]:
    head, _, html = Path(f).read_text(encoding="utf-8").partition("\n---\n")
    m = dict(re.match(r"(\w+):\s*(.*)", l).groups() for l in head.strip().splitlines())
    for k in ("es", "slug", "title", "seo_title", "description"):
        assert m.get(k), f"{f}: falta {k}"
    assert re.fullmatch(r"[a-z0-9·-]+", m["slug"]), f"{f}: slug no vàlid"
    es = json.loads((R / "data" / "articles" / f"{m['es']}.json").read_text(encoding="utf-8"))
    out = {"path": f"ca/{m['slug']}", "es": m["es"], "title": m["title"], "published": es["published"],
           "modified": es["modified"], "seo_title": m["seo_title"], "description": m["description"], "lang": "ca",
           "og_image": es.get("og_image"), "image": es.get("image"),
           "categories": es.get("categories", []), "tags": es.get("tags", []), "html": html.strip() + "\n"}
    d = R / "data" / "ca" / "articles"
    (d / f"{m['slug']}.json").write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("ok", m["slug"])
