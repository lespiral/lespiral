// L'Espiral · menú del mòbil, capçalera amb ombra, aparició suau dels blocs i vídeos que es carreguen en clicar
(function () {
  window.espiralMoviment = true;

  var bar = document.querySelector('.topbar');
  var btn = document.querySelector('.menu-btn');
  if (bar) {
    var onScroll = function () { bar.classList.toggle('is-scrolled', window.scrollY > 8); };
    onScroll();
    window.addEventListener('scroll', onScroll, { passive: true });
  }
  if (bar && btn) {
    btn.addEventListener('click', function () {
      var open = bar.classList.toggle('is-open');
      btn.setAttribute('aria-expanded', open ? 'true' : 'false');
      btn.setAttribute('aria-label', open ? btn.getAttribute('data-label-close') : btn.getAttribute('data-label-open'));
    });
    document.addEventListener('keydown', function (e) {
      if (e.key === 'Escape' && bar.classList.contains('is-open')) { btn.click(); btn.focus(); }
    });
  }

  // Menú del mòbil: els submenús van plegats i es despleguen amb la fletxa de cada apartat
  Array.prototype.forEach.call(document.querySelectorAll('.menu__toggle'), function (t) {
    t.addEventListener('click', function () {
      var li = t.closest('.menu__item');
      var open = li.classList.toggle('is-open');
      t.setAttribute('aria-expanded', open ? 'true' : 'false');
    });
  });
  // En tancar el menú principal, els submenús tornen a quedar plegats
  if (bar && btn) {
    btn.addEventListener('click', function () {
      if (bar.classList.contains('is-open')) return;
      Array.prototype.forEach.call(document.querySelectorAll('.menu__item.is-open'), function (li) {
        li.classList.remove('is-open');
        var t = li.querySelector('.menu__toggle'); if (t) t.setAttribute('aria-expanded', 'false');
      });
    });
  }

  // Els blocs apareixen suaument quan arriben a la pantalla (amb «reduir moviment», ja hi són)
  var els = document.querySelectorAll('.reveal');
  var reduce = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  if (reduce || !('IntersectionObserver' in window)) {
    Array.prototype.forEach.call(els, function (el) { el.classList.add('is-in'); });
  } else {
    // Se activan un poco antes de entrar en pantalla (160 px) y, si ya quedaron por encima (salto a un ancla, scroll rápido), se muestran al instante: sin huecos en blanco.
    var io = new IntersectionObserver(function (entries) {
      entries.forEach(function (e) {
        if (e.isIntersecting || e.boundingClientRect.top < 0) { e.target.classList.add('is-in'); io.unobserve(e.target); }
      });
    }, { threshold: 0, rootMargin: '0px 0px 160px 0px' });
    Array.prototype.forEach.call(els, function (el) { io.observe(el); });
  }

  // Vídeos de YouTube: la imatge es canvia pel vídeo en clicar (la pàgina no carrega YouTube fins aleshores)
  Array.prototype.forEach.call(document.querySelectorAll('[data-yt]'), function (a) {
    a.addEventListener('click', function (e) {
      e.preventDefault();
      var f = document.createElement('iframe');
      f.src = 'https://www.youtube-nocookie.com/embed/' + a.getAttribute('data-yt') + '?autoplay=1&rel=0';
      f.title = a.getAttribute('aria-label') || 'Vídeo';
      f.allow = 'autoplay; encrypted-media; picture-in-picture';
      f.allowFullscreen = true;
      a.replaceWith(f);
    });
  });

  // Mapa de Google: la pàgina de contacte no es connecta a Google fins que la persona accepta l'aviso («Aceptar»).
  // L'elecció es desa al navegador (localStorage, «lespiral-consent-mapa») i a les visites següents el mapa surt sol.
  // Si rebutja, no es carrega res. Es pot canviar a /personalizar-cookies/ (enllaç «Preferencias de cookies» del peu).
  (function () {
    var KEY = 'lespiral-consent-mapa', st = null;
    try { st = localStorage.getItem(KEY); } catch (e) {}
    var banner = document.getElementById('consent');
    var frames = document.querySelectorAll('iframe[data-src]');
    var status = document.querySelector('[data-consent-status]');
    function save(v) { try { localStorage.setItem(KEY, v); } catch (e) {} }
    function show() {
      if (!status) return;
      var s = document.querySelector('script[data-yes]');
      status.textContent = st === 'yes' ? s.getAttribute('data-yes') : s.getAttribute('data-no');
    }
    function load() {
      Array.prototype.forEach.call(frames, function (f) {
        if (!f.getAttribute('src')) {
          f.setAttribute('loading', 'lazy');
          f.setAttribute('src', f.getAttribute('data-src'));
          f.hidden = false;
        }
      });
    }
    document.addEventListener('click', function (e) {
      var b = e.target.closest ? e.target.closest('[data-consent]') : null;
      if (!b) return;
      var a = b.getAttribute('data-consent');
      if (a === 'accept') { save('yes'); st = 'yes'; load(); if (banner) banner.hidden = true; show(); }
      else if (a === 'reject') {
        var was = st === 'yes';
        save('no'); st = 'no'; if (banner) banner.hidden = true;
        if (was) location.reload(); else show();
      }
    });
    show();
    if (st === 'yes') load();
    else if (st === null && frames.length && banner) {
      // L'avís no surt en arribar: només quan el bloc dels mapes entra a la pantalla, o quan la persona toca un mapa.
      var shown = false;
      var ask = function () { if (!shown && st === null) { shown = true; banner.hidden = false; } };
      var maps = document.querySelectorAll('.maps');
      if ('IntersectionObserver' in window && maps.length) {
        var io = new IntersectionObserver(function (es) {
          es.forEach(function (en) { if (en.isIntersecting) { ask(); io.disconnect(); } });
        }, { threshold: 0.1 });
        Array.prototype.forEach.call(maps, function (m) { io.observe(m); });
      } else ask();
      document.addEventListener('click', function (e) {
        if (e.target.closest && e.target.closest('.map--ask')) ask();
      });
    }
  })();
})();

/* Targeta «Grupo especial» de la portada: puntet actiu del carrusel de passos (només mòbil; els textos són a l'HTML). */
(function () {
  var ol = document.querySelector('.promo__steps');
  if (!ol) return;
  var dots = ol.parentNode.querySelectorAll('.promo__dots span');
  var items = ol.children, tick = false;
  function upd() {
    tick = false;
    var max = ol.scrollWidth - ol.clientWidth;
    if (max <= 2) { ol.removeAttribute('tabindex'); return; }   // escriptori: els tres passos caben; sense parada de teclat
    if (!ol.hasAttribute('tabindex')) ol.setAttribute('tabindex', '0');
    var on = 0;
    if (ol.scrollLeft >= max - 2) on = items.length - 1;
    else {
      var best = 1e9;
      for (var k = 0; k < items.length; k++) {
        var d = Math.abs(items[k].offsetLeft - ol.scrollLeft);
        if (d < best) { best = d; on = k; }
      }
    }
    for (var j = 0; j < dots.length; j++) dots[j].className = j === on ? 'is-on' : '';
  }
  function req() { if (!tick) { tick = true; (window.requestAnimationFrame || setTimeout)(upd); } }
  ol.addEventListener('scroll', req, { passive: true });
  window.addEventListener('resize', req);
  upd();
})();

(function () {
  // Cursos de la portada: si la descripció és llarga es plega i apareix «Leer más» (el text continua sencer al codi)
  if (!(window.matchMedia && window.matchMedia('(min-width:641px)').matches)) return;
  Array.prototype.forEach.call(document.querySelectorAll('.band--clamp .card__body p.b-p'), function (p) {
    if (p.scrollHeight <= p.clientHeight + 2) return;
    var b = document.createElement('button');
    b.type = 'button'; b.className = 'clamp-btn'; b.setAttribute('aria-expanded', 'false'); b.textContent = 'Leer más';
    b.addEventListener('click', function () {
      var open = p.classList.toggle('is-open');
      b.setAttribute('aria-expanded', open ? 'true' : 'false');
      b.textContent = open ? 'Leer menos' : 'Leer más';
    });
    p.parentNode.insertBefore(b, p.nextSibling);
  });
})();

/* Alta al butlletí (formulari públic de Brevo), per al formulari de contacte i per al bloc dels articles.
   no-cors: no es pot llegir la resposta; la promesa només falla si la petició no surt. Brevo envia el correu de confirmació. */
window.espiralSubscribe = function (url, mail, signal) {
  var d = new URLSearchParams({ EMAIL: mail, OPT_IN: '1', email_address_check: '', locale: 'en' });
  return fetch(url, { method: 'POST', mode: 'no-cors', credentials: 'omit', keepalive: true, body: d, signal: signal });
};

/* Formulari de contacte (/contacto-3/ i /ca/contacte/): envia a Google Apps Script (i, si es marca la casella, el correu a Brevo). No desa res al navegador. */
(function () {
  var form = document.querySelector('.cform__form');
  if (!form || !window.fetch || !window.URLSearchParams) return;   // sense això queden el telèfon i el correu
  var box = form.parentNode, status = form.querySelector('.cform__status'), btn = form.querySelector('button[type=submit]');
  var done = box.querySelector('.cform__done'), label = btn.textContent, loaded = Date.now(), busy = false;
  box.querySelector('.cform__nojs').hidden = true;
  form.hidden = false;

  function txt(k) { return form.getAttribute('data-' + k); }
  function mark(el, msg) {
    var p = document.getElementById(el.id + '-error');
    if (!p) return;
    p.textContent = msg || '';
    p.hidden = !msg;
    var help = el.getAttribute('data-help');
    if (msg) el.setAttribute('aria-invalid', 'true'); else el.removeAttribute('aria-invalid');
    var ids = [help, msg ? p.id : null].filter(Boolean).join(' ');
    if (ids) el.setAttribute('aria-describedby', ids); else el.removeAttribute('aria-describedby');
  }
  function valid(el) {
    if (el.type === 'checkbox') return el.checked;
    var v = el.value.trim();
    if (el.type === 'tel') {   // de 9 a 15 xifres; admet espais, +, guions, punts i parèntesis
      var n = v.replace(/\D/g, '').length;
      return /^[0-9+\s().-]+$/.test(v) && n >= 9 && n <= 15;
    }
    return el.type === 'email' ? /^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/.test(v) : v !== '';
  }
  function message(el) {   // si hi ha text però no val, el missatge de «no vàlid» (telèfon)
    return (el.value.trim() && el.getAttribute('data-error-invalid')) || el.getAttribute('data-error');
  }
  function check() {
    var bad = [];
    Array.prototype.forEach.call(form.querySelectorAll('[data-error]'), function (el) {
      var ok = valid(el);
      mark(el, ok ? '' : message(el));
      if (!ok) bad.push(el);
    });
    return bad;
  }
  form.addEventListener('input', function (e) {
    if (e.target.getAttribute('aria-invalid')) mark(e.target, valid(e.target) ? '' : message(e.target));
  });

  function fail(code) {
    busy = false;
    btn.removeAttribute('aria-disabled');
    btn.textContent = label;
    status.textContent = txt('e-' + code) || txt('e-servidor');
  }
  function send() {
    var data = new URLSearchParams();
    Array.prototype.forEach.call(form.elements, function (el) {
      if (!el.name || (el.type === 'checkbox' && !el.checked)) return;
      data.append(el.name, el.value.trim());
    });
    data.append('t', String(Math.floor((Date.now() - loaded) / 1000)));
    var url = txt('endpoint');
    if (url.indexOf('https://') !== 0) return fail('servidor');
    var stop = window.AbortController ? new AbortController() : null;
    var timer = setTimeout(function () { if (stop) stop.abort(); }, 30000);
    fetch(url, { method: 'POST', body: data, credentials: 'omit', signal: stop ? stop.signal : undefined })
      .then(function (r) { return r.json(); })
      .then(function (r) {
        clearTimeout(timer);
        if (!r || r.ok !== true) return fail(r && r.error);
        var mail = form.elements.email.value.trim();
        done.textContent = txt('ok').replace(/\{corre[uo]\}/, function () { return mail; });
        var news = document.getElementById('cf-butlleti');   // casella opcional: només el correu, al formulari públic de Brevo
        if (news && news.checked) {
          window.espiralSubscribe(news.getAttribute('data-brevo'), mail).catch(function () {});
          done.textContent += ' ' + news.getAttribute('data-ok');
        }
        form.hidden = true;
        done.hidden = false;
        done.focus();
      })
      .catch(function () { clearTimeout(timer); fail('servidor'); });
  }
  form.addEventListener('submit', function (e) {
    e.preventDefault();
    if (busy) return;
    status.textContent = '';
    var bad = check();
    if (bad.length) {
      status.textContent = txt(bad.length === 1 && bad[0].type === 'checkbox' ? 'e-privacitat' : 'e-dades');
      bad[0].focus();
      return;
    }
    busy = true;
    btn.setAttribute('aria-disabled', 'true');   // no «disabled»: el focus del teclat no es perd
    btn.textContent = txt('sending');
    setTimeout(send, Math.max(0, 3000 - (Date.now() - loaded)));   // el servei ignora el que arriba abans de 3 s
  });
})();

/* Bloc de butlletí al final dels articles. Res de Brevo fins que es prem el botó; no desa res al navegador. */
(function () {
  var form = document.querySelector('.news__form');
  if (!form || !window.fetch || !window.URLSearchParams) return;   // sense això queda l'enllaç al formulari de Brevo
  var box = form.closest('.news'), ask = box.querySelector('.news__ask'), done = box.querySelector('.news__done');
  var mail = form.querySelector('input[type=email]'), consent = form.querySelector('input[type=checkbox]');
  var trap = form.querySelector('.news__trap input'), btn = form.querySelector('button[type=submit]');
  var status = form.querySelector('.news__status'), fail = form.querySelector('.news__fail');
  var label = btn.textContent, busy = false;
  box.querySelector('.news__nojs').hidden = true;
  form.hidden = false;

  function valid(el) {
    return el.type === 'checkbox' ? el.checked : /^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/.test(el.value.trim());
  }
  function mark(el, msg) {
    var p = document.getElementById(el.id + '-error');
    p.textContent = msg || '';
    p.hidden = !msg;
    if (msg) { el.setAttribute('aria-invalid', 'true'); el.setAttribute('aria-describedby', p.id); }
    else { el.removeAttribute('aria-invalid'); el.removeAttribute('aria-describedby'); }
  }
  form.addEventListener('input', function (e) {
    if (e.target.getAttribute('aria-invalid') && valid(e.target)) mark(e.target, '');
  });
  form.addEventListener('submit', function (e) {
    e.preventDefault();
    if (busy) return;
    var bad = [mail, consent].filter(function (el) {
      var ok = valid(el);
      mark(el, ok ? '' : el.getAttribute('data-error'));
      return !ok;
    });
    fail.hidden = true;
    status.textContent = '';
    if (bad.length) { bad[0].focus(); return; }
    if (trap.value) return;   // camp trampa: no s'envia res
    busy = true;
    btn.setAttribute('aria-disabled', 'true');
    btn.textContent = form.getAttribute('data-sending');
    var address = mail.value.trim();
    var stop = window.AbortController ? new AbortController() : null;
    var timer = setTimeout(function () { if (stop) stop.abort(); }, 30000);
    window.espiralSubscribe(form.getAttribute('data-brevo'), address, stop ? stop.signal : undefined)
      .then(function () {
        clearTimeout(timer);
        done.querySelector('.news__mail').textContent = address;
        ask.hidden = true;
        done.hidden = false;
        box.setAttribute('aria-labelledby', 'nl-done');
        document.getElementById('nl-done').focus();
      })
      .catch(function () {
        clearTimeout(timer);
        busy = false;
        btn.removeAttribute('aria-disabled');
        btn.textContent = label;
        status.textContent = fail.textContent;
        status.classList.add('sr-only');
        fail.hidden = false;
      });
  });
})();
