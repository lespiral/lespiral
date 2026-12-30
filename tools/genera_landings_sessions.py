#!/usr/bin/env python3
"""Genera les 5 landings de pràctiques «Mindfulness en català / en catalán» (dies 1 a 5), en català i en castellà.

- Dia 1 (data/pausa/ca.json i es.json): només es reordena (estructura) i hi entren la navegació i la línia anterior/següent.
- Dies 2 a 5: data/pausa/ca-sessio-N.json i data/pausa/es-sessio-N.json, a partir de la landing del dia 1 de cada idioma
  (data/pausa/ca.json / es.json) i dels textos de data/sessions/{ca,es}/.
- Estructura de cada pàgina (document «16 Actualització 5 landings enllaçades…», ACTUALITZACIÓ 3, 25/12/2026):
  capçalera → «El punt de partida» → meditació (amb el bloc de compartir) → bloc «Després de la meditació» (conte i metàfora,
  tira dels 5 dies, botó cap a l'altra pràctica) → metàfora → … → conte de Hara → compartir → línia «Dia anterior / Dia següent» → «Si vols continuar».
- És idempotent: es pot passar tantes vegades com calgui. Les 5 pàgines d'un idioma només s'enllacen entre elles.
Ús: python3 tools/genera_landings_sessions.py
"""
import json, re, subprocess, sys
from pathlib import Path
from urllib.parse import quote

ROOT = Path(__file__).resolve().parent.parent
IMG = ROOT / "static/assets/img"
AUD = ROOT / "static/assets/audio"
THINKIFIC = "https://espiral-elara-social.thinkific.com/enroll/3980400"

# Enquadrament de la Hara a l'escriptori (object-position horitzontal; al mòbil és el de la taula anterior)
POS_D = {2: "0%", 3: "60%", 4: "0%", 5: "63%"}

# n: (adreça CA, títol del reproductor CA, títol del reproductor ES, MP3 de meditació, MP3 del conte, imatge del conte,
#     object-position mòbil, og CA, títol og CA, metàfora CA)
S = {
    2: ("relaxacio-conscient", "Relaxació conscient", "Relajación consciente", "meditacio-2-relaxacio-conscient.mp3", "cuento-2-relajacion-consciente.mp3",
        "capcalera-cuento-2-relajacion-consciente.jpg", "20%", "og-landing-sessio-2-relaxacio-conscient-ritme.jpg", "Aprèn a deixar anar la tensió",
        "la metàfora dels dos gots d'aigua"),
    3: ("tornar-als-sentits", "Tornar als sentits", "Volver a los sentidos", "meditacio-3-tornar-als-sentits.mp3", "cuento-3-volver-a-los-sentidos.mp3",
        "capcalera-cuento-3-volver-a-los-sentidos.jpg", "80%", "og-landing-sessio-3-tornar-als-sentits-ritme.jpg", "Aprèn a tornar als sentits",
        "la metàfora del pont cap a l'aquí i l'ara"),
    4: ("actitud-amable", "Una actitud amable", "Una actitud amable", "meditacio-4-una-actitud-amable.mp3", "cuento-4-una-actitud-amable.mp3",
        "capcalera-cuento-4-una-actitud-amable.jpg", "12%", "og-landing-sessio-4-actitud-amable-ritme.jpg", "Aprèn a tractar-te amb amabilitat",
        "la metàfora del nen que aprèn a caminar"),
    5: ("atencio-a-la-respiracio", "La consciència de la respiració", "La conciencia de la respiración", "meditacio-5-atencio-a-la-respiracio.mp3", "cuento-5-atencion-a-la-respiracion.mp3",
        "capcalera-cuento-5-atencion-a-la-respiracion.jpg", "85%", "og-landing-sessio-5-atencio-a-la-respiracio-ritme.jpg", "Aprèn a ancorar-te en la respiració",
        "la metàfora del vaixell i l'àncora"),
}

# Dades de cada idioma. Adreces dels 5 dies: CA = les d'ara; ES = el dia 1 és la pàgina publicada, els altres 4 són PROPOSTA (Per confirmar amb l'Aleix).
LANG = {
    "ca": {
        "base": "data/pausa/ca.json", "sessions": "data/sessions/ca/sessio-{:02d}.json", "out": "data/pausa/ca-sessio-{}.json",
        "paths": ["ca/mindfulness-en-catala", "ca/mindfulness-en-catala/relaxacio-conscient", "ca/mindfulness-en-catala/tornar-als-sentits",
                  "ca/mindfulness-en-catala/actitud-amable", "ca/mindfulness-en-catala/atencio-a-la-respiracio"],
        "noms": ["Fer una pausa", "Relaxació conscient", "Tornant als sentits", "Una actitud amable", "Atenció a la respiració"],
        "dia": "Dia", "kicker": "Després de la meditació", "h2": "Aquesta pàgina encara té un conte i una metàfora",
        "l1": "T'ajudaran a integrar millor la pràctica que acabes de fer.",
        "l2": "Si vols, segueix baixant per veure la metàfora i escoltar el conte.",
        "l3": "O, si vols, pots passar a una altra pràctica. Te n'oferim ara 5. Al curs en trobaràs moltes més.",
        "tira": "Les 5 pràctiques", "btn": "Passar ja a l'altra pràctica →", "btn5": "Continua amb els 4 cursos gratuïts",
        "prev": "Dia anterior:", "next": "Dia següent:", "navlab": "Dia anterior i dia següent", "next5": "Continua amb els 4 cursos gratuïts",
        "k0": "Mindfulness en català · Sessió 1", "kn": "Mindfulness en català · Sessió {n}",
        "sub0": "Pràctica guiada · Setmana 1 · Àudio en català · Narrat per l'Aleix", "subn": "Pràctica guiada · Setmana {n} · Àudio en català · Narrat per l'Aleix",
        "pq0": "Coneixes algú a qui li aniria bé fer una pausa?", "hara0": "Un conte de Hara · Setmana 1", "haran": "Un conte de Hara · Setmana {n}",
        "curs0": "Aquesta pausa és la primera sessió d'un curs gratuït", "cursn": "Aquesta pràctica és la sessió {n} d'un curs gratuït",
        "cuento_box": "Al conte, escoltaràs que",
        # missatge del botó de WhatsApp: el del dia 1 i el de cada dia (mateix to, només canvia el tema)
        "wa0": "T'envio això: una meditació curta i un conte per fer una pausa.",
        "wan": {2: "per deixar anar la tensió", 3: "per tornar als sentits", 4: "per tractar-te amb amabilitat", 5: "per ancorar-te en la respiració"},
        "wafmt": "T'envio això: una meditació curta i un conte {t}.",
    },
    "es": {
        "base": "data/pausa/es.json", "sessions": "data/sessions/es/sesion-{:02d}.json", "out": "data/pausa/es-sessio-{}.json",
        "paths": ["meditacion-guiada-hacer-una-pausa", "meditacion-guiada-relajacion-consciente", "meditacion-guiada-volver-a-los-sentidos",
                  "meditacion-guiada-una-actitud-amable", "meditacion-guiada-atencion-a-la-respiracion"],
        "noms": ["Hacer una pausa", "Relajación consciente", "Volviendo a los sentidos", "Una actitud amable", "Atención a la respiración"],
        "dia": "Día", "kicker": "Después de la meditación", "h2": "Esta página todavía tiene un cuento y una metáfora",
        "l1": "Te ayudarán a integrar mejor la práctica que acabas de hacer.",
        "l2": "Si quieres, sigue bajando para ver la metáfora y escuchar el cuento.",
        "l3": "O, si lo prefieres, puedes pasar a otra práctica. Ahora te ofrecemos 5. En el curso encontrarás muchas más.",
        "tira": "Las 5 prácticas", "btn": "Pasar ya a la otra práctica →", "btn5": "Continúa con los 4 cursos gratuitos",
        "prev": "Día anterior:", "next": "Día siguiente:", "navlab": "Día anterior y día siguiente", "next5": "Continúa con los 4 cursos gratuitos",
        "k0": "Mindfulness en catalán · Sesión 1", "kn": "Mindfulness en catalán · Sesión {n}",
        "sub0": "Práctica guiada · Semana 1 · Audio en catalán · Narrado por Aleix", "subn": "Práctica guiada · Semana {n} · Audio en catalán · Narrado por Aleix",
        "pq0": "¿Conoces a alguien a quien le iría bien hacer una pausa?", "hara0": "Un cuento de Hara · Semana 1", "haran": "Un cuento de Hara · Semana {n}",
        "curs0": "Esta pausa es la primera sesión de un curso gratuito", "cursn": "Esta práctica es la sesión {n} de un curso gratuito",
        "cuento_box": "En el cuento, escucharás que",
        "wa0": "Te envío esto: una meditación corta y un cuento (en catalán) para hacer una pausa.",
        "wan": {2: "para soltar la tensión", 3: "para volver a los sentidos", 4: "para tratarte con amabilidad", 5: "para anclarte en la respiración"},
        "wafmt": "Te envío esto: una meditación corta y un cuento (en catalán) {t}.",
        # títol, descripció i og del castellà (indexable): PROPOSTA (Per confirmar)
        "meta": {
            2: ("Meditación guiada de 12 minutos para soltar la tensión", "soltar la tensión", "la metáfora de los dos vasos de agua", "Aprende a soltar la tensión", "og-landing-sesion-2-relajacion-consciente-es-ritmo.jpg"),
            3: ("Meditación guiada de 11 minutos para volver a los sentidos", "volver a los sentidos y llegar al presente", "la metáfora del puente hacia el aquí y el ahora", "Aprende a volver a los sentidos", "og-landing-sesion-3-volver-a-los-sentidos-es-ritmo.jpg"),
            4: ("Meditación guiada de 14 minutos para tratarte con amabilidad", "tratarte con amabilidad", "la metáfora del niño que aprende a caminar", "Aprende a tratarte con amabilidad", "og-landing-sesion-4-una-actitud-amable-es-ritmo.jpg"),
            5: ("Meditación guiada de 10 minutos para anclarte en la respiración", "anclarte en la respiración", "la metáfora del barco y el ancla", "Aprende a anclarte en la respiración", "og-landing-sesion-5-atencion-a-la-respiracion-es-ritmo.jpg"),
        },
    },
}


def lee(f):
    return json.loads((ROOT / f).read_text(encoding="utf-8"))


def escriu(f, d):
    (ROOT / f).write_text(json.dumps(d, indent=1, ensure_ascii=False), encoding="utf-8")


def href(lang, n):
    return "/" + LANG[lang]["paths"][n - 1] + "/"


# ------------------------------------------------------------------ navegació entre les 5 landings
def bloc_nav(lang, n):
    T = LANG[lang]
    lis = []
    for i, nom in enumerate(T["noms"], 1):
        if i == n:
            lis.append(f'<li><span class="s-days__i is-now" aria-current="page"><span class="s-days__n">{i}</span><span class="s-days__t">{nom}</span></span></li>')
        else:
            lis.append(f'<li><a class="s-days__i" href="{href(lang, i)}" aria-label="{T["dia"]} {i} · {nom}"><span class="s-days__n">{i}</span><span class="s-days__t">{nom}</span></a></li>')
    if n < 5:
        sig = T["noms"][n]
        boto = f'<a class="s-btn s-btn--primary" href="{href(lang, n + 1)}">{T["btn"]} {T["dia"]} {n + 1} · {sig}</a>'
    else:
        boto = f'<a class="s-btn s-btn--primary" href="{THINKIFIC}" rel="noopener">{T["btn5"]}</a>'
    return f"""<section class="s-band s-nav" aria-labelledby="despres-t">
    <div class="wrap">
      <div class="s-nav__in">
        <p class="s-kicker">{T["kicker"]}</p>
        <h2 id="despres-t">{T["h2"]}</h2>
        <div class="s-nav__txt">
          <p>{T["l1"]}</p>
          <p>{T["l2"]}</p>
          <p>{T["l3"]}</p>
        </div>
        <nav aria-label="{T["tira"]}">
          <ol class="s-days">
            {"".join(lis)}
          </ol>
          <p class="s-days__now" aria-hidden="true">{T["dia"]} {n} · {T["noms"][n - 1]}</p>
        </nav>
        <p class="s-nav__act">{boto}</p>
      </div>
    </div>
  </section>"""


def bloc_prevnext(lang, n):
    T = LANG[lang]
    a = ""
    if n > 1:
        a = f'<a class="s-prevnext__prev" href="{href(lang, n - 1)}">← {T["prev"]} {T["noms"][n - 2]}</a>'
    if n < 5:
        b = f'<a class="s-prevnext__next" href="{href(lang, n + 1)}">{T["next"]} {T["noms"][n]} →</a>'
    else:
        b = f'<a class="s-prevnext__next" href="{THINKIFIC}" rel="noopener">{T["next5"]} →</a>'
    return f'<nav class="s-prevnext" aria-label="{T["navlab"]}">\n    <div class="wrap s-prevnext__in">{a}{b}</div>\n  </nav>'


def estructura(h, lang, n):
    """Reordena i posa la navegació. Idempotent."""
    h = re.sub(r'\n?[ \t]*<section class="s-band s-nav".*?</section>', '', h, flags=re.S)
    h = re.sub(r'\n?[ \t]*<nav class="s-prevnext".*?</nav>', '', h, flags=re.S)
    pm = re.search(r'\n?[ \t]*<section class="s-band s-band--soft s-band--player".*?</section>', h, re.S)
    assert pm, "no trobo la banda del reproductor"
    player = pm.group(0).strip()
    h = h[:pm.start()] + h[pm.end():]
    pq = re.search(r'<section class="s-band" aria-labelledby="per-que">.*?</section>', h, re.S)
    assert pq, "no trobo «El punt de partida»"
    h = h[:pq.end()] + "\n  " + player + "\n  " + bloc_nav(lang, n) + h[pq.end():]
    i = h.index('<section class="s-band" id="curs"')
    h = h[:i] + bloc_prevnext(lang, n) + "\n  " + h[i:]
    return h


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


def genera(n, lang):
    T = LANG[lang]
    slug, tit_ca, tit_es, mp3_med, mp3_con, img_con, pos, og_ca, og_t_ca, metafora_ca = S[n]
    titol = tit_ca if lang == "ca" else tit_es
    base = lee(T["base"])
    ses = lee(T["sessions"].format(n))
    sh = ses["html"]
    h = base["html"]
    url = f"https://lespiral.cat/{T['paths'][n - 1]}/"
    url1 = f"https://lespiral.cat/{T['paths'][0]}/"

    # 1. Capçalera: kicker, H1, lead i línia de respiració (els de la sessió, amb les mateixes cursives i negretes)
    h = un(h, re.escape(T["k0"]), T["kn"].format(n=n))
    h = un(h, r'<h1>.*?</h1>', re.search(r'<h1>.*?</h1>', sh, re.S).group(0))
    h = un(h, r'<p class="s-lead">.*?</p>', re.search(r'<p class="s-lead">.*?</p>', sh, re.S).group(0))
    h = un(h, r'<p class="s-breath-words">.*?</p>', re.search(r'<p class="s-breath-words">.*?</p>', sh, re.S).group(0))

    # 2. Reproductor de meditació (títol, subtítol, àudio i durada llegida del fitxer)
    m = re.search(r'<h2 id="med-t">(.*?)</h2>', h, re.S)
    h = h[:m.start(1)] + titol + h[m.end(1):]
    h = un(h, re.escape(f"<p>{T['sub0']}</p>"), f"<p>{T['subn'].format(n=n)}</p>")
    mp3 = AUD / mp3_med
    assert mp3.exists(), f"falta {mp3}"
    h = un(h, r'src="/assets/audio/meditacio-1-fer-una-pausa\.mp3"', f'src="/assets/audio/{mp3_med}"')
    h = h.replace('data-el="dur">8:59<', f'data-el="dur">{durada(mp3)}<', 1)
    assert f'data-el="dur">{durada(mp3)}<' in h

    # 3. Compartir per WhatsApp (dos blocs): pregunta = H2 de compartir de la sessió; enllaç = el de la pàgina nova
    preg = re.search(r'<h2 id="compartir">(.*?)</h2>', sh, re.S).group(1)
    h = un(h, re.escape(T["pq0"]), preg, count=2)
    h = un(h, re.escape(quote(url1, safe="")), quote(url, safe=""), flags=0, count=2)
    wa_old, wa_new = quote(T["wa0"], safe=""), quote(T["wafmt"].format(t=T["wan"][n]), safe="")
    assert h.count(wa_old) == 2, ("missatge de WhatsApp del dia 1 no trobat 2 vegades", h.count(wa_old))
    h = h.replace(wa_old, wa_new)

    # 4. «El punt de partida», metàfora i «El que es practica avui» de la sessió
    h = un(h, r'<section class="s-band" aria-labelledby="per-que">.*?</section>',
           seccio(sh, "por-que").replace("por-que", "per-que"))
    h = un(h, r'<section class="s-band s-band--dark" aria-labelledby="metafora">.*?</section>', seccio(sh, "metafora"))
    h = un(h, r'<section class="s-band s-band--soft" aria-labelledby="per-a-que">.*?</section>',
           seccio(sh, "para-que").replace("para-que", "per-a-que"))

    # 5. Conte de Hara: kicker, imatge de fons (enquadrament al mòbil), àudio, caixa de text i frase del conte
    h = un(h, re.escape(T["hara0"]), T["haran"].format(n=n))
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
    assert len(ps) == 4 and ps[1].startswith(T["cuento_box"]), ps[:2]
    box = "\n          " + "\n          ".join(f"<p>{p}</p>" for p in ps[1:]) + "\n        "
    m = re.search(r'<div class="s-hara__box">.*?</div>', h, re.S)
    h = h[:m.start()] + '<div class="s-hara__box">' + box + '</div>' + h[m.end():]
    fig = re.search(r'<figure class="s-diary">.*?</figure>', hs, re.S).group(0)
    h = un(h, r'<figure class="s-diary">.*?</figure>', fig)

    # 6. Secció del curs: H2
    h = un(h, re.escape(T["curs0"]), T["cursn"].format(n=n))

    # 7. Estructura nova: meditació sota «El punt de partida», bloc de navegació i línia anterior/següent
    h = estructura(h, lang, n)

    d = dict(base)
    if lang == "ca":
        og_t = og_t_ca
        d.update({
            "title": f"{og_t} · L'Espiral",
            "description": f"Una pràctica guiada per aprendre mindfulness en català: meditació amb àudio, {metafora_ca} i un conte de Hara.",
            "og_title": og_t, "og_image": f"/assets/img/{og_ca}",
            "og_image_alt": base["og_image_alt"].replace("Aprèn a fer una pausa", og_t),
        })
        assert d["og_image_alt"] != base["og_image_alt"]
    else:
        tit, per, meta, og_t, og_f = T["meta"][n]
        mins = round(float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(mp3)]).decode().strip()) / 60)
        assert f"{mins} minutos" in tit, (tit, mins)
        d.update({
            "title": f"{tit} · L'Espiral",
            "description": f"Meditación guiada en catalán para {per}: audio de {mins} minutos, {meta} y un cuento de Hara.",
            "og_title": og_t, "og_image": f"/assets/img/{og_f}",
            "og_image_alt": base["og_image_alt"].replace("Aprende a hacer una pausa", og_t),
        })
        assert d["og_image_alt"] != base["og_image_alt"]
    d.update({"path": T["paths"][n - 1], "published": "2026-12-25", "modified": "2026-12-25", "html": h})
    return d


def dia1(lang):
    """Dia 1: la pàgina publicada, només amb l'estructura nova (idempotent)."""
    T = LANG[lang]
    d = lee(T["base"])
    h2 = estructura(d["html"], lang, 1)
    if h2 != d["html"]:
        d["html"] = h2
        d["modified"] = "2026-12-25"
    return d


if __name__ == "__main__":
    for lang in ("ca", "es"):
        T = LANG[lang]
        d = dia1(lang)
        escriu(T["base"], d)  # primer el dia 1: els altres dies en parteixen
        print("escrit", T["base"], len(d["html"]))
        for n in S:
            d = genera(n, lang)
            out = T["out"].format(n)
            escriu(out, d)
            print("escrit", out, len(d["html"]))
