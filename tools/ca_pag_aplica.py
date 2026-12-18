#!/usr/bin/env python3
"""Fa la pàgina en català (data/ca/pages/<nom>.json) a partir de l'original i del fitxer de textos traduïts.

Ús:  python3 tools/ca_pag_aplica.py fitxer.txt [fitxer2.txt ...]
El fitxer (de tools/ca_pag_extrau.py) té «es: <adreça>» i «slug: ca/<nom>» (o «slug: ca» per a la portada) i, per a cada text, «=== camí» i el text traduït.
"""
import json, re, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from ca_pag_extrau import ROOT, load, strings, memo


def setp(o, path, val):
    keys = path.split(".")
    for k in keys[:-1]:
        o = o[int(k)] if isinstance(o, list) else o[k]
    last = keys[-1]
    if isinstance(o, list):
        o[int(last)] = val
    else:
        o[last] = val


for fn in sys.argv[1:]:
    raw = Path(fn).read_text(encoding="utf-8")
    head, _, rest = raw.partition("\n===")
    meta = dict(re.findall(r"^(\w+):[ \t]*(.*)$", head, re.M))
    es_slug = meta["es"]
    slug = meta["slug"].strip()
    if not (slug == "ca" or re.fullmatch(r"ca(/[a-z0-9·-]+)+", slug)):
        sys.exit(f"{fn}: «slug» ha de ser «ca» o «ca/<nom>» (sense accents; {slug!r})")
    items = {}
    for blk in re.split(r"\n(?==== )", "===" + rest):
        if not blk.strip():
            continue
        first, _, body = blk.partition("\n")
        m = re.match(r"=== (\S+)( \[=\])?$", first)
        if not m:
            sys.exit(f"{fn}: capçalera no vàlida: {first!r}")
        items[m.group(1)] = body.rstrip("\n")
    orig = load("index" if es_slug == "" else es_slug)
    page = json.loads(json.dumps(orig))
    miss = []
    mm = memo()
    for p, v in strings(orig):
        if (p not in items or not items[p].strip()) and v in mm:
            items[p] = mm[v]  # text idèntic ja traduït en una altra pàgina
        if p not in items or not items[p].strip():
            if len(v) < 40 and not re.search(r"[áéíóúñ¿¡]", v, re.I):  # nom propi o text curt igual en els dos idiomes: es queda
                print("  (es queda igual)", p, repr(v))
                continue
            miss.append(p)
        else:
            setp(page, p, items[p])
    if miss:
        sys.exit(f"{fn}: falten {len(miss)} textos: {miss[:8]}")
    extra = set(items) - {p for p, _ in strings(orig)}
    if extra:
        sys.exit(f"{fn}: camins que no existeixen: {sorted(extra)[:8]}")
    page["es"] = orig["path"]
    page["path"] = slug
    page["lang"] = "ca"
    page["canonical_wp"] = None
    page.pop("canonical_wp", None)
    out = ROOT / "data" / "ca" / "pages" / (("inici" if slug == "ca" else slug.split("/", 1)[1].replace("/", "--")) + ".json")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(page, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print("ok", slug, "←", orig["path"] or "(portada)", f"({len(items)} textos)")
