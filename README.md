# Web de L'Espiral (lespiral.cat)

Web estàtica de L'Espiral, el centre de psicoteràpia del Prat de Llobregat. Substitueix el WordPress de Bluehost
**sense canviar cap adreça**, amb el mateix sistema que espiralosona.com i elarasocial.com (repositoris
`lespiral/espiralosona` i `lespiral/elarasocial`): dades en JSON, plantilles i un sol full d'estils.
Es publica amb GitHub Pages des de la carpeta `docs/` de la branca `main`.

Estat (13/12/2026, fase 5 feta): la web és a https://lespiral.cat/ des del 13/12/2026 (226 pàgines, 35 adreces
antigues redirigides, cap marca `[PENDENT]`). Les decisions (D1–D21) i el detall del canvi són al pla de treball del
projecte de Claude (i al document «estat-dns-i-fase-5») i a l'inventari. Ara: seguiment (fase 6). El WordPress antic
segueix a Bluehost sense tocar fins que l'Aleix decideixi què se'n fa.

## On és cada cosa

- `data/site.json`: nom, adreça pública (`publish`), menú (`nav`), botó «Pide una cita» (`cta`), contacte,
  punt del mapa (`geo`, el de la fitxa de Google, decisió 13), dades per a Google (`organization`), ressenyes
  (`reviews`, decisió 7), peu (`footer`), arxius de la categoria i les etiquetes (`archives`) i adreces antigues (`redirects`).
- `data/pages/<adreça>.json`: les 50 pàgines. `data/pages/psicoterapias/psicoterapia-adultos.json` es publica a
  `/psicoterapias/psicoterapia-adultos/`; la portada és `data/pages/index.json`.
- `data/articles/<adreça>.json`: les 143 entrades (articles), amb el seu HTML.
- `data/media.json`: la biblioteca de mitjans del WordPress (mides i text alternatiu de cada imatge).
- `data/legal/`: l'Avís legal i la Política de privacitat tal com els va reproduir la importació (els feia el plugin
  Adapta RGPD i no eren a l'exportació; comprovats paraula per paraula amb la web d'ara). El text que es publica és
  el de `data/pages/aviso-legal.json` i `data/pages/politica-de-privacidad.json`: un canvi s'hi ha de fer allà (i,
  per tenir-ho igual, també aquí). Des del 9/11/2026 la Política de privacitat té el paràgraf de galetes adaptat a la
  web nova (OK de l'Aleix). Aquestes pàgines i les de galetes porten `noindex, follow`, com abans.
- `static/`: es copia tal qual. `static/wp-content/uploads/` són les imatges i els PDF **originals** a la mateixa
  ruta que al WordPress (decisió 19; no s'han de recomprimir: 121 porten coordenades GPS); `google8d37b0a77b34efe5.html`
  i `googlebb28148fcce2edc7.html` (verificació de Search Console, decisió 12) i `llms.txt`.
- `src/templates/`: les plantilles. `parts.html` pinta les seccions que venen d'Elementor.
- `src/site.css` i `src/site.js`: l'aspecte (el d'Osona: Playfair Display + Inter i els blaus del logo, decisió 14).
- `tools/importa-wordpress.py`: la importació del WordPress (es va fer una vegada; vegeu més avall).
- `docs/`: la web generada. No s'edita a mà.

## Com es fa un canvi

1. Canvia el text al fitxer de `data/`.
2. Genera la web: `python3 build.py`. Diu quantes marques `[PENDENT]` o `[PER CONFIRMAR]` queden (no es pot publicar si en queda cap) i quins enllaços interns no porten enlloc.
3. Prova-la: `python3 tools/proves.py` (mòbil i ordinador: errors, scroll lateral, imatges i enllaços) i
   `python3 tools/comprova.py inventari.xlsx` (cada adreça de l'inventari, títols, descripcions, H1 i H2).
4. Desa i puja els canvis. GitHub Pages la publica sola.

No s'han d'inventar dades: el que falta es deixa marcat amb `[PENDENT]`.

## Una pàgina

Les pàgines fetes amb Elementor es guarden com a seccions → columnes → blocs, amb el text i les etiquetes d'ara:

```json
{"path": "psicoterapias/psicoterapia-adultos", "seo_title": "…", "description": "…", "lang": "es",
 "published": "2023-05-24", "modified": "2026-10-21", "keyword": "…",
 "sections": [{"bg": "2023/06/foto.jpg", "cols": [[{"t": "h", "tag": "h1", "html": "PSICOTERAPIA ADULTOS"}, {"t": "btn", "text": "Pide una cita", "href": "/contacto-3/"}]]}]}
```

Blocs: `h` (encapçalament; `tag` és h1–h6 o p), `text` (HTML), `img` (`src` és el camí dins de wp-content/uploads,
`alt`), `btn`, `list`, `panel` (requadre: `white`, `light` o `dark`), `row` (columnes dins d'una columna),
`ressenyes`, `articles`, `contacte` (telèfon, WhatsApp i correu) i `mapa`.

Formulari de contacte: des del 21/12/2026 substitueix la decisió 5 («sense formulari»). Surt sota el bloc
`contacte` a `/contacto-3/` i `/ca/contacte/` (plantilla a `src/templates/parts.html`, adreça del servei a
`data/site.json` › `form`). Amb `"actiu": false` el formulari no surt i queden el telèfon i el correu
(amagat el 21/12/2026: el servei ha esgotat la quota diària). Envia a l'script de Google Apps Script «Formularis de les webs», que no és en
aquest repositori. Si canvien els camps o el text de les caselles, cal revisar també la política de privacitat.
Una franja amb `bg` té la foto de fons; la primera, si té foto o l'H1, és la capçalera.
El títol i la descripció per a Google (`seo_title`, `description`) són els que mostrava el WordPress (inventari).

## SEO que es manté

- Mateixes adreces, amb la barra final. Canònic a `https://lespiral.cat/…`.
- Títol, descripció, H1, H2, textos i text alternatiu de les imatges, com ara.
- Dades estructurades com les de Rank Math (Organization, Place, WebSite, WebPage, Person, Article/BlogPosting),
  amb l'adreça i el punt de la fitxa de Google, i les etiquetes geo (decisió 13).
- Mapes del web amb els mateixos noms: `sitemap_index.xml`, `post-sitemap.xml`, `page-sitemap.xml`.
- `robots.txt`: en proves no hi entra ningú. Amb el domini hi entren els cercadors i les IA (decisió 21), i es
  bloquegen les mateixes eines de SEO, robots agressius i cercadors estrangers que bloquejava el WordPress.
- Feeds: `/feed/` i `/category/articulos/feed/` (decisió 20).
- Arxius i paginacions: `/category/articulos/` (10 per pàgina), `/tag/gestaltmindfulness/` i `/articulos/page/N/` (9 per pàgina) (decisió 9).
- Adreces antigues (22 del 2023 i 7 variants mal escrites): porten a la bona a l'instant (meta refresh i canònic;
  GitHub Pages no fa redireccions 301) (decisions 10 i 11). Les adreces que no existeixen porten a `404.html`.
- Sense Tag Manager, sense GTranslate ni Trustindex (decisions 1, 7 i 8). Les lletres (Inter i Playfair Display) són
  a `src/fonts/` i es serveixen des de la mateixa web (sense Google Fonts). El mapa de Google de `/contacto-3/` només es
  carrega si la persona accepta el bàner petit de baix (`Aceptar` / `Rechazar`, iguals): l'elecció es desa al navegador
  (`localStorage`, clau `lespiral-consent-mapa`), a les visites següents el mapa surt sol i es pot canviar a
  `/personalizar-cookies/` (enllaç «Preferencias de cookies» del peu de totes les pàgines). Abans d'acceptar, la pàgina no fa
  cap connexió a Google (`src/site.js`, `parts.html › map_box`, `base.html › #consent`). Textos: `data/site.json › consent`. Els 3 vídeos de YouTube dels articles són un enllaç que els obre a YouTube (el canal
  no deixa inserir-los; l'Aleix ho revisarà quan els passi a un altre canal).

## Publicació

- GitHub Pages, branca `main`, carpeta `/docs`.
- L'adreça i si surt als cercadors són a `data/site.json`, a `publish`. Ara: `https://lespiral.cat/` i
  `"index": true`. El fitxer `CNAME` de l'arrel (`lespiral.cat`) és imprescindible: `build.py` buida `docs/` i només
  hi torna a posar `docs/CNAME` si el troba a l'arrel; sense ell, GitHub Pages perdria el domini.
- Domini (des del 13/12/2026): GitHub › Settings › Pages amb el domini personalitzat `lespiral.cat` i «Enforce HTTPS».
  El domini és verificat al compte `lespiral` (TXT `_github-pages-challenge-lespiral`; no s'ha d'esborrar).
- DNS: a SWPanel (SWHosting), no a Bluehost. A l'arrel, els 4 registres A de GitHub Pages (185.199.108.153,
  185.199.109.153, 185.199.110.153, 185.199.111.153) i el CNAME `www` → `lespiral.github.io`. El correu (Google
  Workspace: MX, SPF, DKIM, DMARC) i els TXT de verificació no es toquen.
- Per tornar enrere (si mai calgués): a SWPanel, un sol A de l'arrel a 162.241.217.234 (el WordPress de Bluehost) i
  el CNAME `www` → `lespiral.cat`.
- Canvis de contingut: branca i vista prèvia; es publiquen a `main` quan l'Aleix diu «publica».

## Importació del WordPress (una vegada)

`python3 tools/importa-wordpress.py exportacio.xml inventari.xlsx` llegeix l'exportació del WordPress (còpia de
seguretat del 8/11/2026) i el full «Inventari d'adreces de lespiral.cat» (descarregat en Excel) i escriu `data/`.
Cap dels dos fitxers es desa al repositori. Si es torna a fer, es perden els canvis fets a mà a `data/`.
