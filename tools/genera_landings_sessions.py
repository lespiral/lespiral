#!/usr/bin/env python3
"""Genera les landings «Mindfulness en català» de les sessions 2 a 5 (data/pausa/ca-sessio-N.json).

Plantilla: data/pausa/ca.json (la landing de la sessió 1, tal com està). Només canvia el que diu el document
«15 Pla 4 landings Mindfulness en català sessions 2-5» (Drive, 24-12-2026). Els textos surten de data/sessions/ca/sessio-0N.json.
Ús: python3 tools/genera_landings_sessions.py [--meditacio 2=durada ...]   (sense arguments, regenera les 4 pàgines)

Meditació: mentre no hi ha l'MP3 (static/assets/audio/meditacio-N-....mp3), el reproductor surt desactivat amb
«L'àudio estarà disponible aviat». Quan l'MP3 hi és, el script posa l'àudio i la durada (llegida del fitxer amb ffprobe).
"""
import json, re, subprocess, sys
from pathlib import Path
from urllib.parse import quote

ROOT = Path(__file__).resolve().parent.parent
BASE = json.loads((ROOT / "data/pausa/ca.json").read_text(encoding="utf-8"))
IMG = ROOT / "static/assets/img"
AUD = ROOT / "static/assets/audio"

# Enquadrament de la Hara a l'escriptori (object-position horitzontal; al mòbil és el de la taula anterior)
POS_D = {2: "0%", 3: "60%", 4: "0%", 5: "63%"}

# n: (adreça, títol del reproductor, MP3 de meditació, MP3 del conte, imatge del conte, object-position mòbil, og: fitxer, títol)
S = {
    2: ("relaxacio-conscient", "Relaxació conscient", "meditacio-2-relaxacio-conscient.mp3", "cuento-2-relajacion-consciente.mp3",
        "capcalera-cuento-2-relajacion-consciente.jpg", "20%", "og-landing-sessio-2-relaxacio-conscient.jpg", "Aprèn a deixar anar la tensió",
        "la metàfora dels dos gots d'aigua"),
    3: ("tornar-als-sentits", "Tornar als sentits", "meditacio-3-tornar-als-sentits.mp3", "cuento-3-volver-a-los-sentidos.mp3",
        "capcalera-cuento-3-volver-a-los-sentidos.jpg", "80%", "og-landing-sessio-3-tornar-als-sentits.jpg", "Aprèn a tornar als sentits",
        "la metàfora del pont cap a l'aquí i l'ara"),
    4: ("actitud-amable", "Una actitud amable", "meditacio-4-una-actitud-amable.mp3", "cuento-4-una-actitud-amable.mp3",
        "capcalera-cuento-4-una-actitud-amable.jpg", "12%", "og-landing-sessio-4-actitud-amable.jpg", "Aprèn a tractar-te amb amabilitat",
        "la metàfora del nen que aprèn a caminar"),
    5: ("atencio-a-la-respiracio", "La consciència de la respiració", "meditacio-5-atencio-a-la-respiracio.mp3", "cuento-5-atencion-a-la-respiracion.mp3",
        "capcalera-cuento-5-atencion-a-la-respiracion.jpg", "85%", "og-landing-sessio-5-atencio-a-la-respiracio.jpg", "Aprèn a ancorar-te en la respiració",
        "la metàfora del vaixell i l'àncora"),
}


def un(h, pat, rep, flags=re.S, count=1):
    """Substitueix exactament «count» vegades (si no, para: no s'ha de generar res a mitges)."""
    out, n = re.subn(pat, lambda m: rep, h, flags=flags)
    assert n == count, f"{pat[:60]!r}: {n} coincidències (calen {count})"
    return out


def seccio(h, label):
    m = re.search(r'<section class="[^"]*" aria-labelledby="%s"[^>]*>.*?</section>' % label, h, re.S)
    assert m, label
    return m.group(0)


def durada(f):
    s = float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(f)]).decode().strip())
    s = round(s)
    return f"{s // 60}:{s % 60:02d}"


def genera(n):
    slug, titol, mp3_med, mp3_con, img_con, pos, og, og_t, metafora = S[n]
    ses = json.loads((ROOT / f"data/sessions/ca/sessio-{n:02d}.json").read_text(encoding="utf-8"))
    sh = ses["html"]
    h = BASE["html"]
    url = f"https://lespiral.cat/ca/mindfulness-en-catala/{slug}/"

    # 1. Capçalera: kicker, H1, lead i línia de respiració (els de la sessió, amb les mateixes cursives i negretes)
    h = un(h, r'Mindfulness en català · Sessió 1', f'Mindfulness en català · Sessió {n}')
    h = un(h, r'<h1>.*?</h1>', re.search(r'<h1>.*?</h1>', sh, re.S).group(0))
    h = un(h, r'<p class="s-lead">.*?</p>', re.search(r'<p class="s-lead">.*?</p>', sh, re.S).group(0))
    h = un(h, r'<p class="s-breath-words">.*?</p>', re.search(r'<p class="s-breath-words">.*?</p>', sh, re.S).group(0))

    # 2. Reproductor de meditació (títol, subtítol i àudio; mentre no hi ha MP3, desactivat)
    h = un(h, r'<h2 id="med-t">Fer una pausa</h2>', f'<h2 id="med-t">{titol}</h2>')
    h = un(h, r'<p>Pràctica guiada · Setmana 1 · Àudio en català · Narrat per l\'Aleix</p>',
           f"<p>Pràctica guiada · Setmana {n} · Àudio en català · Narrat per l'Aleix</p>")
    mp3 = AUD / mp3_med
    med_src = f"/assets/audio/{mp3_med}"
    if mp3.exists():
        h = un(h, r'src="/assets/audio/meditacio-1-fer-una-pausa\.mp3"', f'src="{med_src}"')
        h = h.replace('data-el="dur">8:59<', f'data-el="dur">{durada(mp3)}<', 1)
        assert f'data-el="dur">{durada(mp3)}<' in h
    else:
        # sense MP3: reproductor desactivat (data-pending → el JS el deixa desactivat) i sense font d'àudio
        h = un(h, r'<audio preload="metadata" controlslist="nodownload noplaybackrate" src="/assets/audio/meditacio-1-fer-una-pausa\.mp3"></audio>',
               '<audio preload="none" controlslist="nodownload noplaybackrate"></audio>')
        h = un(h, r'<div class="s-player" data-player data-end="Fi de la pràctica\.',
               '<div class="s-player is-off" data-player data-pending="L&#x27;àudio estarà disponible aviat." data-end="Fi de la pràctica.')
        h = h.replace('data-el="dur">8:59<', 'data-el="dur">--:--<', 1)
        assert 'data-el="dur">--:--<' in h
        # missatge visible dins el reproductor (també sense JS)
        i = h.index('data-pending')
        j = h.index('<p class="s-pl-msg" data-el="msg" role="status" aria-live="polite"></p>', i)
        h = h[:j] + '<p class="s-pl-msg" data-el="msg" role="status" aria-live="polite">L\'àudio estarà disponible aviat.</p>' + h[j + len('<p class="s-pl-msg" data-el="msg" role="status" aria-live="polite"></p>'):]
        # els botons, desactivats també per a lectors de pantalla i teclat
        i = h.index('data-pending')
        k = h.index('<div class="s-pl-ctrl">', i)
        e = h.index('</div>', k)
        blk = h[k:e].replace('<button type="button"', '<button type="button" disabled')
        h = h[:k] + blk + h[e:]
        sk = h.index('<input class="s-pl-seek"', i)
        h = h[:sk] + h[sk:].replace('<input class="s-pl-seek"', '<input class="s-pl-seek" disabled', 1)
        sp = h.index('<button type="button" class="s-pl-speed"', i)
        h = h[:sp] + h[sp:].replace('<button type="button" class="s-pl-speed"', '<button type="button" disabled class="s-pl-speed"', 1)

    # 3. Compartir per WhatsApp (dos blocs): pregunta = H2 de compartir de la sessió; enllaç = el de la pàgina nova
    preg = re.search(r'<h2 id="compartir">(.*?)</h2>', sh, re.S).group(1)
    h = un(h, re.escape("Coneixes algú a qui li aniria bé fer una pausa?"), preg, count=2)
    h = un(h, re.escape(quote("https://lespiral.cat/ca/mindfulness-en-catala/", safe="")),
           quote(url, safe=""), flags=0, count=2)

    # 4. «El punt de partida», metàfora i «El que es practica avui» de la sessió
    h = un(h, r'<section class="s-band" aria-labelledby="per-que">.*?</section>',
           seccio(sh, "por-que").replace("por-que", "per-que"))
    h = un(h, r'<section class="s-band s-band--dark" aria-labelledby="metafora">.*?</section>', seccio(sh, "metafora"))
    h = un(h, r'<section class="s-band s-band--soft" aria-labelledby="per-a-que">.*?</section>',
           seccio(sh, "para-que").replace("para-que", "per-a-que"))

    # 5. Conte de Hara: kicker, imatge de fons (enquadrament al mòbil), àudio, caixa de text i frase del conte
    h = un(h, r'Un conte de Hara · Setmana 1', f'Un conte de Hara · Setmana {n}')
    h = un(h, r'<section class="s-hara" aria-labelledby="hara">', f'<section class="s-hara" aria-labelledby="hara" style="--hx:{pos};--hxd:{POS_D[n]}">')
    from PIL import Image
    w, hh = Image.open(IMG / img_con).size
    h = un(h, r'<img class="s-hara__bg" src="/assets/img/capcalera-hara-botiga-1500\.jpg" alt="" width="1500" height="844"',
           f'<img class="s-hara__bg" src="/assets/img/{img_con}" alt="" width="{w}" height="{hh}"')
    h = un(h, r'src="/assets/audio/cuento-1-hacer-una-pausa\.mp3"', f'src="/assets/audio/{mp3_con}"')
    cd = durada(AUD / mp3_con)
    h = h.replace('data-el="dur">7:20<', f'data-el="dur">{cd}<', 1)
    assert f'data-el="dur">{cd}<' in h
    hs = seccio(sh, "hara")
    ps = re.findall(r'<p>(.*?)</p>', re.search(r'<div class="s-split__text">(.*?)</div>', hs, re.S).group(1), re.S)
    assert len(ps) == 4 and ps[1].startswith("Al conte, escoltaràs que"), ps[:2]
    box = "\n          " + "\n          ".join(f"<p>{p}</p>" for p in ps[1:]) + "\n        "
    m = re.search(r'<div class="s-hara__box">.*?</div>', h, re.S)
    h = h[:m.start()] + '<div class="s-hara__box">' + box + '</div>' + h[m.end():]
    fig = re.search(r'<figure class="s-diary">.*?</figure>', hs, re.S).group(0)
    h = un(h, r'<figure class="s-diary">.*?</figure>', fig)

    # 6. Secció del curs: H2
    h = un(h, r"Aquesta pausa és la primera sessió d'un curs gratuït", f"Aquesta pràctica és la sessió {n} d'un curs gratuït")

    desc = (f"Una pràctica guiada per aprendre mindfulness en català: meditació amb àudio, {metafora} i un conte de Hara.")
    d = dict(BASE)
    d.update({
        "path": f"ca/mindfulness-en-catala/{slug}",
        "published": "2026-12-24", "modified": "2026-12-24",
        "title": f"{og_t} · L'Espiral",
        "description": desc,
        "og_title": og_t,
        "og_image": f"/assets/img/{og}",
        "og_image_alt": BASE["og_image_alt"].replace("Aprèn a fer una pausa", og_t),
        "html": h,
    })
    assert d["og_image_alt"] != BASE["og_image_alt"]
    return d


if __name__ == "__main__":
    for n in S:
        d = genera(n)
        out = ROOT / f"data/pausa/ca-sessio-{n}.json"
        out.write_text(json.dumps(d, indent=1, ensure_ascii=False), encoding="utf-8")
        print("escrit", out.relative_to(ROOT), len(d["html"]))
