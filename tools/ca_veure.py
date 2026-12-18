#!/usr/bin/env python3
"""Mostra (per traduir) títol, títol SEO, descripció i HTML d'un o més articles en castellà.
Ús: python3 tools/ca_veure.py slug1 slug2 ..."""
import json, sys
from pathlib import Path
R = Path(__file__).resolve().parent.parent
for s in sys.argv[1:]:
    a = json.loads((R / "data" / "articles" / f"{s}.json").read_text(encoding="utf-8"))
    print(f"===== {s}\ntitle: {a['title']}\nseo_title: {a['seo_title']}\ndescription: {a['description']}\n---\n{a['html']}\n")
