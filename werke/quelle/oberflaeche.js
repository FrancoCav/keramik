/* ==================================================================================================================
   Seiten, Navigation und Grossansicht der Werke. DATEN (alles aus daten/) und BILDER (Masse der Bilder) setzt bauen.py davor.
   Eine neue Seite braucht einen Eintrag in SEITEN, neue Inhalte nur Daten.
   ================================================================================================================== */
const $ = id => document.getElementById(id);
const { werke, monate, tone, modelle, referenzen, glasuren, texte } = DATEN;
const WERK = Object.fromEntries(werke.map(w => [w.nr, w])), MONAT = Object.fromEntries(monate.map(m => [m.id, m]));
const esc = t => String(t).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
const tag = d => d ? `${d.slice(8)}.${d.slice(5, 7)}.${d.slice(0, 4)}` : 'ohne Datum';
const zahl = z => String(z).replace('.', ',');
const vonMonat = id => werke.filter(w => w.monat === id);
const anzahl = n => `${n}\u00a0${n === 1 ? 'Werk' : 'Werke'}`;
/** Text aus den Daten: **fett**, «Werk 4» wird zum Verweis, Zahl und Einheit bleiben zusammen */
const text = t => esc(t).replace(/(\d) (°C|%|g\b|mm\b|ml\b)/g, '$1\u00a0$2').replace(/\*\*(.+?)\*\*/g, '<b>$1</b>')
  .replace(/Werk (\d+)/g, (m, n) => WERK[n] ? `<a href="#werk-${n}">Werk\u00a0${n}</a>` : m);

// ------------------------------------------------ Querschnitt ------------------------------------------------
/** Umriss des Schnitts in mm, Nullpunkt in der Mitte der Standfläche. Die Daten enthalten nur die rechte Hälfte. */
const rechts = p => `${p[0]} ${-p[1]}`, links = p => `${-p[0]} ${-p[1]}`, zug = (l, f) => l.map(f).join('L');
function umriss(m) {
  const r = m.unten.concat(m.aussen), i = m.innen, a = r[r.length - 1], b = i[i.length - 1], kappe = z => `A${((a[0] - b[0]) / 2).toFixed(2)} 1 0 0 0 ${z}`;
  return `M${zug(r, rechts)}${kappe(rechts(b))}L${zug([...i].reverse(), rechts)}L${zug(i, links)}${kappe(links(a))}L${zug([...r].reverse(), links)}Z`;
}
const koerper = m => `<path class="ton" d="${umriss(m)}"/>${m.deckel ? `<path class="ton deckel" d="M${zug(m.deckel, rechts)}L${zug([...m.deckel].reverse(), links)}Z"/>` : ''}`;
const breite = m => Math.max(m.bauch || 0, m.rand), hoehe = m => m.hoehe_deckel || m.hoehe;
const farbe = w => `--ton:${tone[w.ton].hex}`;
/** Kleiner Schnitt ohne Masse, mm: Bildpunkte je Millimeter */
function schnittKlein(w, mm) {
  const m = modelle[w.nr]; if (!m) return ''; const b = breite(m) + 1.5, h = hoehe(m) + 1;
  return `<svg class="schnitt" style="${farbe(w)}" width="${Math.round(b * mm)}" height="${Math.round(h * mm)}" viewBox="${-b / 2} ${-h} ${b} ${h}" aria-hidden="true">${koerper(m)}</svg>`;
}
/** Schnitt mit Massen. Immer 208 mm breit, so bleibt der Massstab beim Blättern gleich. */
function schnittGross(w) {
  const m = modelle[w.nr]; if (!m) return ''; const h = hoehe(m), r = m.rand / 2, f = m.fuss / 2, x = breite(m) / 2 + 7, wand = `M${zug([...m.innen].reverse(), links)}L${zug(m.innen, rechts)}`;
  const quer = (a, y, t, ty) => `<path class="mass" d="M${-a} ${y - 2}v4M${-a} ${y}H${a}M${a} ${y - 2}v4"/><text x="0" y="${ty}">${t}</text>`;
  const hoch = (px, z, t, s) => `<path class="mass" d="M${px - 2} 0h4M${px} 0V${-z}M${px - 2} ${-z}h4"/><text x="${px + s * 4}" y="${-z / 2 + 2.4}" style="text-anchor:${s > 0 ? 'start' : 'end'}">${t}</text>`;
  return `<svg class="schnitt" style="${farbe(w)}" viewBox="-90 ${-h - 16} 208 ${h + 31}" role="img" aria-label="Querschnitt, Höhe ${m.hoehe} mm, Durchmesser am Rand ${m.rand} mm, am Fuss ${m.fuss} mm">
    <path class="tisch" d="M-90 0H118"/><path class="saum" stroke-width="${2 * m.wand_u}" d="${wand}"/>${koerper(m)}<clipPath id="koerper"><path d="${umriss(m)}"/></clipPath><path class="saum innen" clip-path="url(#koerper)" stroke-width="${2 * m.wand_u}" d="${wand}"/>
    ${quer(r, -h - 5, `Ø ${m.rand}`, -h - 8.5)}${quer(f, 5, `Ø ${m.fuss}`, 14)}${hoch(x, m.hoehe, `${m.hoehe} mm`, 1)}${m.hoehe_deckel ? hoch(-x, m.hoehe_deckel, m.hoehe_deckel, -1) : ''}${m.bauch ? `<text x="0" y="${(-m.hoehe * .5).toFixed(1)}">Bauch Ø ${m.bauch}</text>` : ''}</svg>`;
}

// ------------------------------------------------ Bausteine ------------------------------------------------
const bildVon = (w, a) => BILDER.werke[w.nr].bilder.find(b => b.ansicht === a);
const knopf = (art, id, b, name, schild, klasse) => `<button type="button" class="bild${klasse || ''}" data-art="${art}" data-id="${id}" aria-label="${esc(name)}: gross zeigen"><img src="bilder/${b.pfad}" width="${b.b}" height="${b.h}" alt="" loading="lazy" decoding="async">${schild ? `<span class="schild">${schild}</span>` : ''}</button>`;
const tonName = w => `${w.ton_vermutet ? 'vermutlich ' : ''}${tone[w.ton].name}`;
function werkKarte(w) {
  const m = modelle[w.nr], werte = [w.gewicht ? `${w.gewicht}\u00a0g` : 'nicht gewogen', m && `ca.\u00a0${m.ml}\u00a0ml`].filter(Boolean).join(', ');
  return `<figure class="werk">${knopf('werk', w.nr, BILDER.werke[w.nr].klein, `${w.nr}, ${w.name}`, w.nr)}<figcaption><div class="angaben"><p class="name">${esc(w.name)}</p><p>${tag(w.datum)}</p><p>${werte}</p><p>${esc(tonName(w))}</p></div>${schnittKlein(w, .78)}</figcaption></figure>`;
}
const stueck = (art, id, b, kopf, zeilen) => `<figure class="stueck" style="--a:${(b.b / b.h).toFixed(3)}">${knopf(art, id, b, kopf)}<figcaption><p class="name">${esc(kopf)}</p>${zeilen.filter(Boolean).map(z => `<p>${text(z)}</p>`).join('')}</figcaption></figure>`;

/** Foto nach dem Rohbrand mit anklickbaren Werken */
function rohbrandBild(m) {
  const u = BILDER.uebersicht[m.id];
  return `<div class="karte"><div class="flaeche"><img src="bilder/${u.pfad}" width="${u.b}" height="${u.h}" alt="Alle Werke vom ${m.name} ${m.jahr} nach dem Rohbrand">${Object.entries(u.felder).map(([nr, [l, o, b, h]]) => {
    const n = `${nr} ${WERK[nr].name}`;
    return `<button type="button" class="punkt${o < 9 ? ' oben' : ''}" style="left:${l}%;top:${o}%;width:${b}%;height:${h}%" data-art="werk" data-id="${nr}" aria-label="${esc(n)}"><span>${esc(n)}</span></button>`;
  }).join('')}</div></div>`;
}
const reihe = m => `<div class="reihe">${vonMonat(m.id).filter(w => modelle[w.nr]).map(w => `<a href="#werk-${w.nr}" aria-label="${w.nr}, ${esc(w.name)}" title="${esc(w.name)}">${schnittKlein(w, .75)}<span>${w.nr}</span></a>`).join('')}</div>`;
const tonListe = () => `<ul class="tonliste">${Object.values(tone).map(t => `<li style="--ton:${t.hex}"><i></i>${esc(t.name)}</li>`).join('')}</ul>`;
function tonTabelle() {
  const zeile = ([id, t]) => { const b = BILDER.tone[id]; return `<tr><td data-was=""><span class="tonfeld" style="--ton:${t.hex}"></span>${esc(t.name)}<br><span class="leise">${esc(t.firma)}</span></td><td data-was="Auf dem Zettel">${t.zettel ? `«${esc(t.zettel)}»` : 'noch kein Zettel'}</td><td data-was="Gebrannt"><div class="gebrannt">${b ? `<img class="muster" src="bilder/${b.pfad}" width="${b.b}" height="${b.h}" alt="Gebranntes Muster ${esc(t.name)}" loading="lazy">` : ''}<span>${text(t.farbe)}</span></div></td><td data-was="Schamotte">${text(t.schamotte).replace(', ', '<br>')}</td><td data-was="Brennbereich">${text(t.brand).replace(', ', '<br>')}</td><td data-was="Schwindung beim Trocknen">${text(t.trocken)}</td><td data-was="Schwindung im Brand" class="fest">${text(t.brennen).replace(/\), /g, ')<br>')}</td><td data-was="Quelle">${t.quelle[1] ? `<a href="${esc(t.quelle[1])}" target="_blank" rel="noopener">${esc(t.quelle[0])}</a>` : esc(t.quelle[0])}</td></tr>`; };
  return `<div class="tabelle"><table class="tone"><thead><tr><th>Ton</th><th>Auf dem Zettel</th><th>Gebrannt</th><th>Schamotte</th><th>Brennbereich</th><th>Schwindung beim Trocknen</th><th>Schwindung im Brand</th><th>Quelle</th></tr></thead><tbody>${Object.entries(tone).map(zeile).join('')}</tbody></table></div>`;
}

// ------------------------------------------------ Seiten ------------------------------------------------
const offen = new Set(monate.slice(-2).map(m => m.id));            // die zwei neusten Monate sind aufgeklappt
function inhaltsverzeichnis() {
  const jahre = [...new Set(monate.map(m => m.jahr))];
  return `<nav class="inhalt" aria-label="Monate">${jahre.map(j => `<b>${j}</b><ul>${monate.filter(m => m.jahr === j).map(m => `<li><a href="#${m.id}">${m.name}</a> <span>${anzahl(vonMonat(m.id).length)}</span></li>`).join('')}</ul>`).join('')}<button type="button" class="alle" data-alle>${monate.every(m => offen.has(m.id)) ? 'Alle zuklappen' : 'Alle aufklappen'}</button></nav>`;
}
const SEITEN = [
  { id: 'uebersicht', name: 'Übersicht', html: () => monate.map(m => BILDER.uebersicht[m.id]
      ? `<h3>${m.name} ${m.jahr} <span class="dazu">nach dem Rohbrand, Foto vom ${tag(m.rohbrand)}</span></h3>${rohbrandBild(m)}<p class="leise">Ein Werk anklicken für Fotos, Gewicht, Querschnitt und Ton.</p>`
      : `<h3>${m.name} ${m.jahr}</h3><p>${anzahl(vonMonat(m.id).length)}, das Foto nach dem Rohbrand folgt. <a href="#${m.id}">Zu den Rohwerken</a></p>`).join('')
    + `<h3>Querschnitte im gleichen Massstab</h3>${monate.map(m => reihe(m) + (m.vergleich ? `<p class="leise">${text(m.vergleich)}</p>` : '')).join('')}${tonListe()}` },
  { id: 'rohwerke', name: 'Rohwerke', html: () => inhaltsverzeichnis() + monate.map(m =>
      `<details class="monat" id="monat-${m.id}" data-monat="${m.id}"${offen.has(m.id) ? ' open' : ''}><summary><h3>${m.name} ${m.jahr}</h3><span>${anzahl(vonMonat(m.id).length)}</span></summary><div class="monat-text">${m.text ? `<p class="leise">${text(m.text)}</p>` : ''}<div class="werke">${vonMonat(m.id).map(werkKarte).join('')}</div></div></details>`).join('')
    + `<h3 id="ton">Verwendete Tone</h3>${tonTabelle()}<h3 id="messung">So sind Masse und Querschnitte entstanden</h3><ul class="schritte">${texte.messung.map(t => `<li>${text(t)}</li>`).join('')}</ul>` },
  // Erscheint, sobald glasuren.json Einträge hat: { id, name, aus: [Zutaten], brand, text, werke: [Nummern] }, Bild unter «glasuren» in ausschnitte.json
  { id: 'glasuren', name: 'Glasuren', wenn: () => glasuren.length, html: () => `<div class="galerie">${glasuren.map(g => stueck('glasur', g.id, BILDER.glasuren[g.id], g.name, [(g.aus || []).join(', '), g.brand, g.text])).join('')}</div>` },
  // Erscheint, sobald ein Werk in werke.json «glasiert» hat: { datum, glasur: id, text }, Bild mit der Ansicht «glasiert» in ausschnitte.json
  { id: 'glasiert', name: 'Glasierte Werke', wenn: () => werke.some(w => w.glasiert), html: () => `<div class="galerie">${werke.filter(w => w.glasiert).sort((a, b) => a.glasiert.datum.localeCompare(b.glasiert.datum)).map(w => stueck('werk', `${w.nr}/glasiert`, bildVon(w, 'glasiert'), `${w.nr} ${w.name}`, [tag(w.glasiert.datum), glasurName(w), w.glasiert.text])).join('')}</div>` },
  { id: 'referenzen', name: 'Referenzen', html: () => referenzen.map(g => `<h3>${esc(g.titel)}</h3><p>${text(g.text)}</p><div class="galerie">${g.stuecke.map(s => stueck('referenz', s.id, BILDER.referenzen[s.id], s.titel, [s.ort, s.alter])).join('')}</div>`).join('') },
].filter(s => !s.wenn || s.wenn());
const glasurName = w => { const g = glasuren.find(q => q.id === (w.glasiert || {}).glasur); return g ? g.name : ''; };
let aktuell = '';

const hell = () => { const t = document.documentElement.dataset.theme; return t ? t === 'light' : !matchMedia('(prefers-color-scheme: dark)').matches; };
function zeigeRahmen() {
  $('nav').innerHTML = SEITEN.map(s => `<a href="#${s.id}"${s.id === aktuell ? ' aria-current="page"' : ''}>${s.name}</a>`).join('');
  $('schalter').innerHTML = `<div class="wahl" role="group" aria-label="Darstellung"><button type="button" data-thema="light" aria-pressed="${hell()}">Hell</button><button type="button" data-thema="dark" aria-pressed="${!hell()}">Dunkel</button></div>`;
}
function zeige(id) { aktuell = id; const s = SEITEN.find(q => q.id === id); $('inhalt').innerHTML = `<h2>${s.name}</h2>` + s.html(); zeigeRahmen(); }

// ------------------------------------------------ Angaben in der Grossansicht ------------------------------------------------
function werkSeite(w) {
  const m = modelle[w.nr], t = tone[w.ton], zeile = (a, b, c) => b ? `<dt>${a}</dt><dd>${b}${c ? `<small>${c}</small>` : ''}</dd>` : '';
  const eigenschaften = [t.schamotte === 'keine' ? 'ohne Schamotte' : `Schamotte ${t.schamotte}`, `Brennbereich ${t.brand}`, `Schwindung ${t.trocken} beim Trocknen, ${t.brennen_kurz} im Brand`].map(text).join('<br>');
  return `${schnittGross(w)}<p>${text(w.text)}</p><dl class="werte">${zeile('Gewicht', w.gewicht && `${w.gewicht}\u00a0g`, 'vor dem Rohbrand')}${m ? zeile('Volumen', `ca. ${m.ml}\u00a0ml`, `randvoll, ±\u00a0${m.ml_u}\u00a0ml`) + zeile('Wand', `ca. ${zahl(m.wand)}\u00a0mm`, `in der Mitte, ±\u00a0${zahl(m.wand_u)}\u00a0mm`) : ''}${w.glasiert ? zeile('Glasur', esc(glasurName(w)), text(w.glasiert.text || '')) : ''}${zeile('Ton', esc(`${tonName(w)}, ${t.firma}`), `${t.zettel && !w.ton_vermutet ? `auf dem Zettel «${esc(t.zettel)}»<br>` : ''}${eigenschaften}`)}</dl>${m ? `<p class="leise">Masse trocken, rund ±\u00a02\u00a0%. Aussenform aus den Fotos, innen ${w.gewicht ? 'aus Gewicht und Fotos geschätzt' : 'angenommen'}. Der Saum innen zeigt die Unsicherheit der Wand.</p>` : ''}`;
}
/** Was die Grossansicht zeigen kann. Blättern läuft durch «liste». */
const ARTEN = {
  werk: { liste: werke, id: w => String(w.nr), kopf: w => [w.nr, w.name, tag(w.datum)], bilder: w => BILDER.werke[w.nr].bilder, start: w => BILDER.werke[w.nr].start, seite: werkSeite },
  referenz: { liste: referenzen.flatMap(g => g.stuecke), id: s => s.id, kopf: s => ['', s.titel, [s.ort, s.alter].filter(Boolean).join(', ')], bilder: s => [BILDER.referenzen[s.id]], start: () => 0, text: s => [s.text, s.zeichnung && 'Umriss nach dem Bildschirm in der Ausstellung gezeichnet.'].filter(Boolean).join(' ') },
  glasur: { liste: glasuren, id: g => g.id, kopf: g => ['', g.name, g.brand || ''], bilder: g => [BILDER.glasuren[g.id]], start: () => 0, text: g => [(g.aus || []).join(', '), g.text, (g.werke || []).map(n => `Werk ${n}`).join(', ')].filter(Boolean).join('. ') },
};
const ANSICHTEN = { schraeg: 'Schräg', seite: 'Seite', fuss: 'Fuss', waage: 'Waage', gedreht: 'Vor dem Abdrehen', gedreht_oben: 'Vor dem Abdrehen, oben', rohbrand: 'Rohbrand', glasiert: 'Glasiert' };

// ------------------------------------------------ Grossansicht ------------------------------------------------
const Gross = (() => {
  let art = null, nr = 0, bildNr = 0, bild = null;      // was gezeigt wird
  let s = 1, x = 0, y = 0, passt = 1;                   // Massstab und Verschiebung
  const zeiger = new Map(); let anfang = null, weg = 0, tipp = 0;
  const ding = () => art.liste[nr], artName = () => Object.keys(ARTEN).find(a => ARTEN[a] === art);

  function setze(frei) {
    const r = $('g-buehne').getBoundingClientRect(), b = bild.b * s, h = bild.h * s;
    if (!frei) { const mx = Math.max(0, (b - r.width) / 2), my = Math.max(0, (h - r.height) / 2); x = Math.min(mx, Math.max(-mx, x)); y = Math.min(my, Math.max(-my, y)); }
    $('g-bild').style.transform = `translate(${x}px,${y}px) scale(${s})`; $('g-buehne').classList.toggle('nah', s > passt * 1.02);
  }
  function einpassen() {
    const r = $('g-buehne').getBoundingClientRect(), rand = r.width > 760 ? 16 : 0, im = $('g-bild');
    passt = Math.min((r.width - 2 * rand) / bild.b, (r.height - 2 * rand) / bild.h, 2); s = passt; x = y = 0;
    Object.assign(im.style, { width: bild.b + 'px', height: bild.h + 'px', left: (r.width - bild.b) / 2 + 'px', top: (r.height - bild.h) / 2 + 'px' }); setze();
  }
  const ort = e => { const r = $('g-buehne').getBoundingClientRect(); return { x: e.clientX - r.left - r.width / 2, y: e.clientY - r.top - r.height / 2 }; };
  function zoome(n, p = { x: 0, y: 0 }) { n = Math.min(Math.max(n, passt), Math.max(passt * 7, 3)); x = p.x - (p.x - x) * n / s; y = p.y - (p.y - y) * n / s; s = n; setze(); }
  const wechsle = p => (s > passt * 1.02 ? einpassen() : zoome(Math.max(passt * 2.4, 1), p));

  function zeigeBild() {
    const d = ding(), l = art.bilder(d); bild = l[bildNr]; const im = $('g-bild'); im.src = 'bilder/' + bild.pfad; im.alt = `${art.kopf(d)[1]}${ANSICHTEN[bild.ansicht] ? ', ' + ANSICHTEN[bild.ansicht] : ''}`;
    const doppelt = {}; $('g-ansichten').innerHTML = l.length > 1 ? l.map((b, i) => { doppelt[b.ansicht] = (doppelt[b.ansicht] || 0) + 1; return `<button type="button" role="tab" data-bild="${i}" aria-selected="${i === bildNr}">${ANSICHTEN[b.ansicht]}${doppelt[b.ansicht] > 1 ? ' ' + doppelt[b.ansicht] : ''}</button>`; }).join('') : '';
    const t = $('g-ansichten').querySelector('[aria-selected="true"]'); if (t) $('g-ansichten').scrollLeft = t.offsetLeft - 60; einpassen();
  }
  function zeigeDing() {
    const d = ding(), [n, name, dazu] = art.kopf(d);
    $('g-nr').textContent = n; $('g-nr').hidden = n === ''; $('g-name').textContent = name; $('g-aus').textContent = dazu;
    $('gross').classList.toggle('werkansicht', !!art.seite); $('g-seite').hidden = !art.seite; $('g-seite').innerHTML = art.seite ? art.seite(d) : ''; $('g-seite').scrollTop = 0; $('g-text').innerHTML = art.text ? `<p>${text(art.text(d))}</p>` : ''; $('g-text').hidden = !!art.seite;
    zeigeBild(); for (const q of [1, -1]) { const e = art.liste[(nr + q + art.liste.length) % art.liste.length]; new Image().src = 'bilder/' + art.bilder(e)[art.start(e)].pfad; }
  }
  function oeffne(a, id, ansicht) {
    art = ARTEN[a]; nr = art.liste.findIndex(d => art.id(d) === String(id)); if (nr < 0) return false; const d = $('gross'), l = art.bilder(ding()), i = l.findIndex(b => b.ansicht === ansicht);
    bildNr = i < 0 ? art.start(ding()) : i; if (!d.open) { d.showModal(); document.documentElement.style.overflow = 'hidden'; } zeigeDing(); $('g-buehne').focus({ preventScroll: true }); return true;
  }
  /** Der angeklickte Knopf wird beim Neuzeichnen ersetzt. Ohne neuen Fokus gingen weitere Tasten verloren. */
  const fokusHalten = () => { if (!$('gross').contains(document.activeElement)) $('g-buehne').focus({ preventScroll: true }); };
  function blaettern(n) { nr = (nr + n + art.liste.length) % art.liste.length; bildNr = art.start(ding()); zeigeDing(); fokusHalten(); ersetzeAdresse(`${artName()}-${art.id(ding())}`); }
  function naechstesBild(n) { const l = art.bilder(ding()); bildNr = (bildNr + n + l.length) % l.length; zeigeBild(); fokusHalten(); }

  function starte() {
    const d = $('gross'), b = $('g-buehne');
    d.addEventListener('close', () => { document.documentElement.style.overflow = ''; geschlossen(); });
    d.addEventListener('click', e => {
      const q = e.target.closest('button'); if (!q) return;
      if (q.dataset.bild) { bildNr = +q.dataset.bild; zeigeBild(); const n = $('g-ansichten').querySelector('[aria-selected="true"]'); if (n) n.focus({ preventScroll: true }); }
      else if (q.id === 'g-zu') d.close(); else if (q.id === 'g-vor') blaettern(-1); else if (q.id === 'g-nach') blaettern(1);
      else if (q.id === 'g-plus') zoome(s * 1.6); else if (q.id === 'g-minus') zoome(s / 1.6);
    });
    d.addEventListener('keydown', e => {
      const t = { ArrowLeft: () => blaettern(-1), ArrowRight: () => blaettern(1), ArrowUp: () => naechstesBild(-1), ArrowDown: () => naechstesBild(1), '+': () => zoome(s * 1.6), '-': () => zoome(s / 1.6), 0: einpassen }[e.key];
      if (!t || e.ctrlKey || e.metaKey || e.altKey || (e.key.startsWith('Arrow') && /Up|Down/.test(e.key) && e.target.closest('.g-seite'))) return; e.preventDefault(); t();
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
      if (!zeiger.has(e.pointerId)) return; const p = ort(e), a = anfang; zeiger.delete(e.pointerId); b.classList.remove('zieht'); anfang = null; if (zeiger.size) return;
      if (!a || !a.p || e.type === 'pointercancel') { setze(); return; }
      const dx = p.x - a.p.x, dy = p.y - a.p.y;
      if (weg < 6) {
        const r = $('g-bild').getBoundingClientRect(), drauf = e.clientX >= r.left && e.clientX <= r.right && e.clientY >= r.top && e.clientY <= r.bottom;
        if (e.pointerType === 'touch') { const t = Date.now(); if (t - tipp < 320) { tipp = 0; wechsle(p); } else tipp = t; } else if (drauf) wechsle(p);
      } else if (s <= passt * 1.02 && e.pointerType === 'touch') { if (Math.abs(dx) > 55 && Math.abs(dx) > 1.4 * Math.abs(dy)) blaettern(dx < 0 ? 1 : -1); else { x = y = 0; setze(); } }
    };
    b.addEventListener('pointerup', ende); b.addEventListener('pointercancel', ende);
    addEventListener('resize', () => { if (d.open) einpassen(); });
  }
  return { starte, oeffne, offen: () => $('gross').open, schliesse: () => $('gross').close() };
})();

// ------------------------------------------------ Adresse: #rohwerke, #2026-11, #ton, #werk-7, #referenz-… ------------------------------------------------
let zurueck = false;                                     // Grossansicht kam per Klick: Schliessen geht einen Schritt zurück
function ersetzeAdresse(h) { try { history.replaceState(null, '', h ? '#' + h : location.pathname + location.search); } catch (e) { /* lokale Datei */ } }
function ausAdresse() {
  const h = decodeURIComponent(location.hash.slice(1)), t = h.match(/^(werk|referenz|glasur)-(.+)$/);
  if (t && ARTEN[t[1]]) {
    if (!aktuell) zeige(t[1] === 'werk' ? 'rohwerke' : SEITEN.some(s => s.id === t[1] + 'en') ? t[1] + 'en' : 'uebersicht');
    if (Gross.oeffne(t[1], t[2], ansichtWunsch)) { ansichtWunsch = ''; return; }
  }
  if (Gross.offen()) { zurueck = false; Gross.schliesse(); }
  const m = MONAT[h], ziel = m || h === 'ton' || h === 'messung' ? 'rohwerke' : SEITEN.some(s => s.id === h) ? h : 'uebersicht';
  if (m) offen.add(m.id); const neu = ziel !== aktuell; if (neu || m) zeige(ziel);
  if (m || h === 'ton' || h === 'messung') $(m ? 'monat-' + m.id : h).scrollIntoView(); else if (neu) scrollTo(0, 0);
}
/** Nach dem Schliessen steht wieder die Adresse der Seite darunter */
function geschlossen() { if (zurueck) { zurueck = false; history.back(); } else if (/^#(werk|referenz|glasur)-/.test(location.hash)) ersetzeAdresse(aktuell === 'uebersicht' ? '' : aktuell); }
let ansichtWunsch = '';

function starte() {
  $('stand').innerHTML = `Stand ${texte.stand}. Zum <a href="../">Experiment 1: Ton und Glasur bei 1250\u00a0°C</a>.`;
  Gross.starte(); ausAdresse(); addEventListener('hashchange', ausAdresse);
  document.addEventListener('click', e => {
    const q = e.target.closest('[data-art],[data-thema],[data-alle],a[href^="#werk-"]'); if (!q) return;
    if (q.dataset.thema) { document.documentElement.dataset.theme = q.dataset.thema; zeigeRahmen(); }
    else if (q.dataset.alle !== undefined) { const zu = monate.every(m => offen.has(m.id)); for (const m of monate) zu ? offen.delete(m.id) : offen.add(m.id); zeige('rohwerke'); }
    else if (e.target.closest('dialog')) { e.preventDefault(); const nr = q.hash.slice(6); Gross.oeffne('werk', nr); ersetzeAdresse('werk-' + nr); }
    else { e.preventDefault(); const [id, ansicht] = (q.dataset.id || q.hash.slice(6)).split('/'); zurueck = true; ansichtWunsch = ansicht || ''; location.hash = `${q.dataset.art || 'werk'}-${id}`; }
  });
  document.addEventListener('toggle', e => { const m = e.target.dataset && e.target.dataset.monat; if (!m) return; e.target.open ? offen.add(m) : offen.delete(m); const k = document.querySelector('[data-alle]'); if (k) k.textContent = monate.every(q => offen.has(q.id)) ? 'Alle zuklappen' : 'Alle aufklappen'; }, true);
}
