/* ==================================================================================================================
   Seiten, Navigation und Grossansicht. INHALT, BILDER, BILDORDNER und OFFLINE setzt bauen.py davor.
   ================================================================================================================== */
const $ = id => document.getElementById(id);
const PROBEN = INHALT.proben, PROBE = Object.fromEntries(PROBEN.map(p => [p.code, p])), BILD = BILDER.proben;
const kennung = code => code.replace(/ /g, '-');
const esc = t => String(t).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');

// ------------------------------------------------ Bilder ------------------------------------------------
/** Adresse eines Bildes: aus dieser Datei, falls es hier eingebettet ist, sonst aus dem Bilderordner */
const adressen = new Map();
function bildUrl(pfad) {
  if (!adressen.has(pfad)) {
    const q = $('bild-' + pfad); let u = BILDORDNER + pfad;
    if (q) { const t = atob(q.textContent.trim()), a = new Uint8Array(t.length); for (let i = 0; i < t.length; i++) a[i] = t.charCodeAt(i); u = URL.createObjectURL(new Blob([a], { type: 'image/jpeg' })); }
    adressen.set(pfad, u);
  }
  return adressen.get(pfad);
}

// ------------------------------------------------ Text ------------------------------------------------
const CODES = new RegExp('(^|[^\\w#-])(' + PROBEN.map(p => p.code).sort((a, b) => b.length - a.length).join('|') + ')(?!\\w)', 'g');
/** Text aus inhalt.json: Kürzel werden zu Verweisen auf die Probe, {{x}} zu Quellen, [[seite|Text]] zu Seiten */
function text(t, ohneVerweise) {
  t = esc(t).replace(/(\d) (°C|%|g\b|cm\b)/g, '$1\u00a0$2').replace(/Nr\. (\d)/g, 'Nr.\u00a0$1');
  if (!ohneVerweise) t = t.replace(CODES, (m, vor, c) => `${vor}<a href="#${kennung(c)}" data-probe="${c}">${c.replace(/ /g, '\u00a0')}</a>`);
  return t.replace(/\{\{(\w+)\}\}/g, (m, k) => { const [n, u] = INHALT.verweise[k]; return `<a href="${esc(u)}" target="_blank" rel="noopener">${esc(n)}</a>`; })
    .replace(/\[\[(\w+)\|([^\]]+)\]\]/g, (m, s, n) => `<a href="#${s}" data-seite="${s}">${n}</a>`);
}
const absaetze = l => l.map(t => `<p>${text(t)}</p>`).join('');
const punkte = l => l.map(([b, t]) => `<li><b>${text(b)}</b> ${text(t)}</li>`).join('');
const zusammensetzung = p => p.aus.join(', ');

const GEBOGEN = { deutlich: 'Deutlich gebogen', leicht: 'Leicht gebogen', hohl: 'Leicht hohl gebogen, Enden hoch' };
function gebogenHtml(p) {
  if (!p.bogen) return ''; const { grad, wert } = p.bogen;
  return `<span class="gebogen ${grad}"><svg viewBox="0 0 30 11" aria-hidden="true"><path d="${grad === 'hohl' ? 'M2 2Q15 15 28 2' : 'M2 9.5Q15 -4 28 9.5'}"/></svg>${GEBOGEN[grad]}, ca. ${wert}\u00a0%</span>`;
}

// ------------------------------------------------ Bausteine ------------------------------------------------
function bildKnopf(p, ansicht, ohneSchild) {
  const g = BILD[p.code][ansicht];
  return `<button type="button" class="bild" data-probe="${p.code}" data-ansicht="${ansicht}" aria-label="${esc(p.code + ', ' + zusammensetzung(p))}: gross zeigen"><img src="${bildUrl(g.pfad)}" width="${g.b}" height="${g.h}" alt="" loading="lazy" decoding="async">${ohneSchild ? '' : `<span class="schild">${p.code}</span>`}</button>`;
}
const probeHtml = p => `<figure class="probe" id="${kennung(p.code)}">${bildKnopf(p, 'gross')}<figcaption><p class="aus">${p.aus.map(t => text(t, true)).join('<br>')}</p>${gebogenHtml(p)}<p>${text(p.resultat)}</p></figcaption></figure>`;
const vonGruppe = g => PROBEN.filter(p => p.gruppe === g);
const reihe = (g, form) => `<div class="proben ${form}">${vonGruppe(g).map(probeHtml).join('')}</div>`;
const abschnitt = (g, form) => `<h3>${text(INHALT.gruppen[g].titel, true)}</h3>${absaetze(INHALT.gruppen[g].absaetze)}${reihe(g, form)}`;

/** Seitenprofil: Länge 100, Wölbung im gleichen Massstab. Dicke 8 ist ein Richtwert. */
function profil({ grad, wert }) {
  const unten = 23, d = 8, hohl = grad === 'hohl', rand = hohl ? unten - wert : unten, mitte = hohl ? unten + wert : unten - 2 * wert;
  return `<svg viewBox="0 0 108 25" role="img" aria-label="Profil, Wölbung ${wert} % der Länge"><path class="profil-tisch" d="M0 ${unten + .4}H108"/><path class="profil-form ${grad}" d="M4 ${rand}Q54 ${mitte} 104 ${rand}V${rand - d}Q54 ${mitte - d} 4 ${rand - d}Z"/></svg>`;
}
function uebersichtsbild() {
  const u = BILDER.uebersicht;
  return `<div class="karte"><div class="flaeche"><img src="${bildUrl(u.pfad)}" width="${u.b}" height="${u.h}" alt="Alle Proben auf dem Tisch, von schräg oben">${PROBEN.map(p => {
    const [l, o, b, h] = u.felder[p.code];
    return `<button type="button" class="punkt${o < 9 ? ' oben' : ''}" style="left:${l}%;top:${o}%;width:${b}%;height:${h}%" data-probe="${p.code}" aria-label="${esc(p.code + ', ' + zusammensetzung(p))}"><span>${p.code}</span></button>`;
  }).join('')}</div></div>`;
}

// ------------------------------------------------ Seiten ------------------------------------------------
const SEITEN = [
  { id: 'ueberblick', name: 'Überblick', html: () => `<p>${text(INHALT.ueberblick.absatz)}</p>${uebersichtsbild()}<p class="leise">${text(INHALT.ueberblick.bild)}</p>
    <h3>Das Wichtigste</h3><ul class="wichtig">${punkte(INHALT.ueberblick.wichtig)}</ul><h3>Bedienung</h3><p>${text(INHALT.ueberblick.bedienung)}</p>` },
  { id: 'ton', name: 'Ton', html: () => abschnitt('BH', 'fuenf') + abschnitt('B#', 'fuenf') + abschnitt('T', 'fuenf') + abschnitt('H70', 'h70') },
  { id: 'asche', name: 'Reine Asche', titel: INHALT.gruppen.A.titel, html: () => absaetze(INHALT.gruppen.A.absaetze) + reihe('A', 'zwei') },
  { id: 'mischung', name: 'Ton mit Rosenasche', html: () => {
    const teil = (g, k) => `<div class="${k}"><h3>${text(INHALT.gruppen[g].titel, true)}</h3>${absaetze(INHALT.gruppen[g].absaetze)}</div>${vonGruppe(g).map(probeHtml).join('')}`;
    return `<div class="paare" style="grid-template-rows:repeat(${vonGruppe('Pa').length + 1},auto)">${teil('Pa', 'pa-anfang')}${teil('Hb', 'hb-anfang')}</div>`;
  } },
  { id: 'bogen', name: 'Verbogene Plättchen', html: () => {
    const [was, ursache, vermutung] = INHALT.bogen.absaetze, l = PROBEN.filter(p => p.bogen).sort((a, b) => (a.bogen.grad === 'hohl') - (b.bogen.grad === 'hohl') || b.bogen.wert - a.bogen.wert);
    return `<p>${text(was)}</p><ul class="profile">${l.map(p => `<li>${bildKnopf(p, 'seite', true)}${profil(p.bogen)}<p><span class="schild lose">${p.code}</span> <b>${p.bogen.wert}\u00a0%</b>${p.bogen.grad === 'hohl' ? ' hohl, Enden hoch' : ''}<br>${text(zusammensetzung(p), true)}</p></li>`).join('')}</ul>
    <p class="leise">${text(INHALT.bogen.bild)}</p><p>${text(INHALT.bogen.rest)}</p><h3>Was sagt das über die Asche?</h3><p>${text(ursache)}</p><p>${text(vermutung)}</p><p>Wie sich das prüfen lässt, steht unter <a href="#vergleich" data-seite="vergleich">nächste Tests</a>.</p>`;
  } },
  { id: 'vergleich', name: 'Vergleich und nächste Tests', html: () => `<h3>Aussagen von Lo\u00a0Senhao und dieser Brand</h3><div class="tabelle"><table><thead><tr><th>Aussage aus dem Workshop</th><th>Was dieser Brand zeigt</th></tr></thead><tbody>${INHALT.lo.map(([a, b]) => `<tr><td>${text(a)}</td><td>${text(b)}</td></tr>`).join('')}</tbody></table></div>
    <h3>Vorschläge für die nächsten Tests</h3><ol class="schritte">${punkte(INHALT.naechste)}</ol>` },
  { id: 'grundlagen', name: 'Grundlagen', html: () => `<h3>Bilder</h3>${absaetze(INHALT.bilder)}<h3>Messung der Wölbung</h3><p>${text(INHALT.messung)}</p><h3>Offene Punkte</h3><ul class="schritte">${punkte(INHALT.offen)}</ul>
    <h3>Quellen</h3><ul class="quellen">${INHALT.quellen.map(([t, u]) => `<li>${u ? `<a href="${esc(u)}" target="_blank" rel="noopener">${text(t, true)}</a>` : text(t, true)}</li>`).join('')}</ul>` },
];
const SEITE_VON = Object.fromEntries(PROBEN.map(p => [p.code, INHALT.gruppen[p.gruppe].seite]));
let aktuell = 'ueberblick';

const hell = () => { const t = document.documentElement.dataset.theme; return t ? t === 'light' : !matchMedia('(prefers-color-scheme: dark)').matches; };
function zeigeRahmen() {
  $('nav').innerHTML = SEITEN.map(s => `<button type="button" data-seite="${s.id}"${s.id === aktuell ? ' aria-current="page"' : ''}>${s.name}</button>`).join('');
  $('schalter').innerHTML = `<div class="wahl" role="group" aria-label="Darstellung"><button type="button" data-thema="light" aria-pressed="${hell()}">Hell</button><button type="button" data-thema="dark" aria-pressed="${!hell()}">Dunkel</button></div>`;
  const b = document.querySelector('nav [aria-current]'), n = $('nav'); if (b && n.scrollWidth > n.clientWidth) n.scrollLeft = b.offsetLeft - n.offsetLeft - (n.clientWidth - b.offsetWidth) / 2;
}
function zeige() { const s = SEITEN.find(q => q.id === aktuell); $('inhalt').innerHTML = `<h2>${s.titel ? text(s.titel, true) : s.name}</h2>` + s.html(); }
function adresse(h) { try { history.replaceState(null, '', h && h !== 'ueberblick' ? '#' + h : location.pathname + location.search); } catch (x) { /* lokale Datei */ } }
function geheZu(id) { aktuell = id; zeigeRahmen(); zeige(); adresse(id); scrollTo({ top: 0 }); }

// ------------------------------------------------ Grossansicht ------------------------------------------------
const Gross = (() => {
  const NAMEN = { gross: ['Entzerrt', 'Probe'], schraeg: ['Schräg', 'Ganze Platte'], seite: ['Von der Seite', ''], oben: ['Von oben', 'Von oben'] };
  let nr = 0, ansicht = 'gross', bild = null;           // was gezeigt wird
  let s = 1, x = 0, y = 0, passt = 1, dreh = 0;         // Massstab, Verschiebung, Drehung
  const zeiger = new Map(); let anfang = null, weg = 0, tipp = 0;
  const probe = () => PROBEN[nr], plaettchen = p => ['A', 'Pa', 'Hb'].includes(p.gruppe);

  function setze(frei) {
    const r = $('g-buehne').getBoundingClientRect(), b = (dreh ? bild.h : bild.b) * s, h = (dreh ? bild.b : bild.h) * s;
    if (!frei) { const mx = Math.max(0, (b - r.width) / 2), my = Math.max(0, (h - r.height) / 2); x = Math.min(mx, Math.max(-mx, x)); y = Math.min(my, Math.max(-my, y)); }
    $('g-bild').style.transform = `translate(${x}px,${y}px) rotate(${dreh}deg) scale(${s})`;
    $('g-buehne').classList.toggle('nah', s > passt * 1.02);
  }
  function einpassen() {
    const r = $('g-buehne').getBoundingClientRect(), rand = r.width > 760 ? 72 : 0, im = $('g-bild');       // neben dem Bild Platz für die Pfeile
    const m = (b, h) => Math.min((r.width - 2 * rand) / b, (r.height - (rand ? 20 : 0)) / h, 4);
    dreh = bild.b > bild.h * 1.5 && m(bild.h, bild.b) > m(bild.b, bild.h) * 1.12 ? 90 : 0;   // hochkant liegt ein Plättchen besser senkrecht
    passt = dreh ? m(bild.h, bild.b) : m(bild.b, bild.h); s = passt; x = y = 0;
    Object.assign(im.style, { width: bild.b + 'px', height: bild.h + 'px', left: (r.width - bild.b) / 2 + 'px', top: (r.height - bild.h) / 2 + 'px' });
    setze();
  }
  const ort = e => { const r = $('g-buehne').getBoundingClientRect(); return { x: e.clientX - r.left - r.width / 2, y: e.clientY - r.top - r.height / 2 }; };
  function zoome(n, p = { x: 0, y: 0 }) { n = Math.min(Math.max(n, passt), Math.max(passt * 8, 4)); x = p.x - (p.x - x) * n / s; y = p.y - (p.y - y) * n / s; s = n; setze(); }
  const wechsle = p => (s > passt * 1.02 ? einpassen() : zoome(Math.max(passt * 2.6, 1), p));

  function zeigeProbe() {
    const p = probe(), alle = BILD[p.code]; if (!alle[ansicht]) ansicht = 'gross'; bild = alle[ansicht];
    $('g-code').textContent = p.code; $('g-aus').innerHTML = text(zusammensetzung(p), true);
    $('g-text').innerHTML = `${gebogenHtml(p)}<p>${text(p.resultat, true)}</p><p class="g-foto">Foto ${bild.foto.slice(6, 8)}.${bild.foto.slice(4, 6)}.${bild.foto.slice(0, 4)}, Nummer ${bild.foto.slice(9)}, ${bild.b} × ${bild.h} Bildpunkte${ansicht === 'gross' && plaettchen(p) ? ', entzerrt' : ', unverändert'}</p>`;
    $('g-ansichten').innerHTML = Object.keys(NAMEN).filter(a => alle[a]).map(a => `<button type="button" role="tab" data-gross="${a}" aria-selected="${a === ansicht}">${NAMEN[a][plaettchen(p) ? 0 : 1]}</button>`).join('');
    const im = $('g-bild'); im.src = bildUrl(bild.pfad); im.alt = `${p.code}, ${zusammensetzung(p)}`; einpassen(); adresse(kennung(p.code));
    if (!$('bild-' + bild.pfad)) for (const d of [1, -1]) new Image().src = bildUrl(BILD[PROBEN[(nr + d + PROBEN.length) % PROBEN.length].code].gross.pfad);
  }
  function oeffne(code, a) {
    nr = PROBEN.findIndex(p => p.code === code); if (nr < 0) return; ansicht = a || 'gross'; const d = $('gross');
    if (!d.open) { d.showModal(); document.documentElement.style.overflow = 'hidden'; } zeigeProbe(); $('g-buehne').focus({ preventScroll: true });
  }
  const schliesse = () => $('gross').close();
  function blaettern(n) { nr = (nr + n + PROBEN.length) % PROBEN.length; ansicht = 'gross'; zeigeProbe(); }
  function naechsteAnsicht(n) { const l = Object.keys(NAMEN).filter(a => BILD[probe().code][a]); ansicht = l[(l.indexOf(ansicht) + n + l.length) % l.length]; zeigeProbe(); }

  function starte() {
    const d = $('gross'), b = $('g-buehne');
    d.addEventListener('close', () => { document.documentElement.style.overflow = ''; adresse(aktuell); });
    d.addEventListener('click', e => {
      const q = e.target.closest('button'); if (!q) return;
      if (q.dataset.gross) { ansicht = q.dataset.gross; zeigeProbe(); const n = $('g-ansichten').querySelector('[aria-selected="true"]'); if (n) n.focus(); }
      else if (q.id === 'g-zu') schliesse(); else if (q.id === 'g-vor') blaettern(-1); else if (q.id === 'g-nach') blaettern(1);
      else if (q.id === 'g-plus') zoome(s * 1.6); else if (q.id === 'g-minus') zoome(s / 1.6);
    });
    d.addEventListener('keydown', e => {
      const t = { ArrowLeft: () => blaettern(-1), ArrowRight: () => blaettern(1), ArrowUp: () => naechsteAnsicht(-1), ArrowDown: () => naechsteAnsicht(1), '+': () => zoome(s * 1.6), '-': () => zoome(s / 1.6), 0: einpassen }[e.key];
      if (t && !e.ctrlKey && !e.metaKey && !e.altKey) { e.preventDefault(); t(); }
    });
    b.addEventListener('wheel', e => { e.preventDefault(); zoome(s * Math.exp(-e.deltaY * (e.ctrlKey ? .01 : .0016)), ort(e)); }, { passive: false });
    b.addEventListener('pointerdown', e => {
      if (e.target.closest('button') || e.button > 0) return;
      try { b.setPointerCapture(e.pointerId); } catch (f) { /* Zeiger schon weg */ } zeiger.set(e.pointerId, ort(e));
      const p = [...zeiger.values()]; if (p.length === 1) { anfang = { p: p[0], x, y }; weg = 0; } else if (p.length === 2) anfang = { d: Math.hypot(p[0].x - p[1].x, p[0].y - p[1].y), m: { x: (p[0].x + p[1].x) / 2, y: (p[0].y + p[1].y) / 2 }, s }, weg = 99;
    });
    b.addEventListener('pointermove', e => {
      if (!zeiger.has(e.pointerId) || !anfang) return; zeiger.set(e.pointerId, ort(e)); const p = [...zeiger.values()];
      if (p.length === 1 && anfang.p) {
        const dx = p[0].x - anfang.p.x, dy = p[0].y - anfang.p.y; weg = Math.max(weg, Math.hypot(dx, dy)); if (weg < 5) return;
        if (s > passt * 1.02) { x = anfang.x + dx; y = anfang.y + dy; b.classList.add('zieht'); setze(); } else if (e.pointerType === 'touch') { x = dx; setze(true); }
      } else if (p.length === 2 && anfang.d) {
        const m = { x: (p[0].x + p[1].x) / 2, y: (p[0].y + p[1].y) / 2 }; x += m.x - anfang.m.x; y += m.y - anfang.m.y; anfang.m = m; zoome(anfang.s * Math.hypot(p[0].x - p[1].x, p[0].y - p[1].y) / anfang.d, m);
      }
    });
    const ende = e => {
      if (!zeiger.has(e.pointerId)) return; const p = ort(e), a = anfang; zeiger.delete(e.pointerId); b.classList.remove('zieht'); if (zeiger.size) { anfang = null; return; } anfang = null;
      if (!a || !a.p || e.type === 'pointercancel') { setze(); return; }
      const dx = p.x - a.p.x, dy = p.y - a.p.y;
      if (weg < 6) {
        const r = $('g-bild').getBoundingClientRect(), drauf = e.clientX >= r.left && e.clientX <= r.right && e.clientY >= r.top && e.clientY <= r.bottom;
        if (e.pointerType === 'touch') { const t = Date.now(); if (t - tipp < 320) { tipp = 0; wechsle(p); } else tipp = t; } else if (drauf) wechsle(p); else schliesse();
      } else if (s <= passt * 1.02 && e.pointerType === 'touch') { if (Math.abs(dx) > 55 && Math.abs(dx) > 1.4 * Math.abs(dy)) blaettern(dx < 0 ? 1 : -1); else { x = y = 0; setze(); } }
    };
    b.addEventListener('pointerup', ende); b.addEventListener('pointercancel', ende);
    addEventListener('resize', () => { if (d.open) einpassen(); });
  }
  return { starte, oeffne, schliesse };
})();

// ------------------------------------------------ Start ------------------------------------------------
function ausAdresse() {
  const h = decodeURIComponent(location.hash.slice(1)), p = PROBEN.find(q => kennung(q.code) === h);
  if (p) aktuell = SEITE_VON[p.code]; else if (SEITEN.some(q => q.id === h)) aktuell = h; else if (!h) aktuell = 'ueberblick';
  zeigeRahmen(); zeige(); if (p) Gross.oeffne(p.code); else if ($('gross').open) Gross.schliesse();
}
function starte() {
  $('stand').innerHTML = `Stand ${INHALT.stand}. Wie Bilder und Messwerte entstanden sind, steht unter <a href="#grundlagen" data-seite="grundlagen">Grundlagen</a>.${OFFLINE ? ` <a href="${esc(OFFLINE)}" download>Seite als Datei herunterladen</a> (33 MB, läuft ohne Internet).` : ''}`;
  Gross.starte(); ausAdresse();
  document.addEventListener('click', e => {
    if (e.target.closest('dialog')) return; const q = e.target.closest('[data-seite],[data-thema],[data-probe]'); if (!q) return; e.preventDefault();
    if (q.dataset.probe) Gross.oeffne(q.dataset.probe, q.dataset.ansicht);
    else if (q.dataset.seite) geheZu(q.dataset.seite);
    else { document.documentElement.dataset.theme = q.dataset.thema; zeigeRahmen(); }
  });
  addEventListener('hashchange', ausAdresse);
}
