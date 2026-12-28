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
/** modelle.json enthält je Werk den Halbschnitt als Linienzug (mm, trocken): von der Achse unten aussen herum bis zur Achse oben, Nullpunkt in der
    Mitte der Standfläche. «links» steht nur da, wo die linke Seite anders ist, «deckel» ist ein zweiter Körper. Gezeichnet wird nur die Fläche. */
const spiegel = l => l.map(([r, z]) => [-r, z]).reverse();
const koerper = m => [[m.schnitt, m.links || m.schnitt], m.deckel && [m.deckel, m.deckel]].filter(Boolean).map(([r, l]) => `<path class="ton" d="${kurve([...r, ...spiegel(l)])}"/>`).join('');
/** Geschlossene glatte Kurve durch alle Punkte. Knicke über 50° (Standfläche, Kanten) bleiben Ecken. */
function kurve(punkte) {
  const ab = (a, b) => Math.hypot(b[0] - a[0], b[1] - a[1]), p = punkte.map(([r, z]) => [r, -z]).filter((q, i, l) => ab(l.at(i - 1), q) > .005), n = p.length;
  const ort = q => `${+q[0].toFixed(3)} ${+q[1].toFixed(3)}`, neben = (q, t, d) => t ? [q[0] + t[0] * d, q[1] + t[1] * d] : q;
  const richtung = p.map((b, i) => {
    const a = p.at(i - 1), c = p[(i + 1) % n], cos = ((b[0] - a[0]) * (c[0] - b[0]) + (b[1] - a[1]) * (c[1] - b[1])) / ab(a, b) / ab(b, c), l = ab(a, c);
    return cos > .64 && [(c[0] - a[0]) / l, (c[1] - a[1]) / l];
  });
  return `M${ort(p[0])}${p.map((a, i) => { const j = (i + 1) % n, d = ab(a, p[j]) / 3; return `C${ort(neben(a, richtung[i], d))} ${ort(neben(p[j], richtung[j], -d))} ${ort(p[j])}`; }).join('')}Z`;
}
const weite = (m, seite) => Math.max(...(seite || m.schnitt).map(p => p[0])), hoehe = m => m.hoehe_deckel || m.hoehe;
const farbe = w => `--ton:${tone[w.ton].hex}`;
/** Kleiner Schnitt ohne Masse, mm: Bildpunkte je Millimeter */
function schnittKlein(w, mm) {
  const m = modelle[w.nr]; if (!m) return ''; const l = weite(m, m.links) + .5, b = l + weite(m) + .5, h = hoehe(m) + 1;
  return `<svg class="schnitt" style="${farbe(w)}" width="${Math.round(b * mm)}" height="${Math.round(h * mm)}" viewBox="${-l} ${-h} ${b} ${h}" aria-hidden="true">${koerper(m)}</svg>`;
}
/** Schnitt mit Massen. Immer 208 mm breit, so bleibt der Massstab beim Blättern gleich. */
function schnittGross(w) {
  const m = modelle[w.nr]; if (!m) return ''; const h = hoehe(m), r = m.rand / 2, f = m.fuss / 2, x = weite(m) + 7;
  const quer = (a, y, t, ty) => `<path class="mass" d="M${-a} ${y - 2}v4M${-a} ${y}H${a}M${a} ${y - 2}v4"/><text x="0" y="${ty}">${t}</text>`;
  const hoch = (px, z, t, s) => `<path class="mass" d="M${px - 2} 0h4M${px} 0V${-z}M${px - 2} ${-z}h4"/><text x="${px + s * 4}" y="${-z / 2 + 2.4}" style="text-anchor:${s > 0 ? 'start' : 'end'}">${t}</text>`;
  return `<button type="button" class="zum-schnitt" data-ansicht="schnitt" aria-label="Querschnitt gross zeigen"><svg class="schnitt" style="${farbe(w)}" viewBox="-90 ${-h - 16} 208 ${h + 31}" role="img" aria-label="Querschnitt, Höhe ${m.hoehe} mm, Durchmesser am Rand ${m.rand} mm, am Fuss ${m.fuss} mm">${koerper(m)}
    ${quer(r, -h - 5, `Ø ${m.rand}`, -h - 8.5)}${quer(f, 5, `Ø ${m.fuss}`, 14)}${hoch(x, m.hoehe, `${m.hoehe} mm`, 1)}${m.hoehe_deckel ? hoch(-x, m.hoehe_deckel, m.hoehe_deckel, -1) : ''}${m.bauch ? `<text x="0" y="${(-m.hoehe * .5).toFixed(1)}">Bauch Ø ${m.bauch}</text>` : ''}</svg></button>`;
}
/** Der Schnitt als eigene Ansicht zum Vergrössern: ein Bild mit 18 Bildpunkten je Millimeter und einem Massstab von 1 cm */
function schnittBild(w) {
  const m = modelle[w.nr]; if (!m) return []; const mm = 18, l = weite(m, m.links) + 13, b = l + weite(m) + 13, h = hoehe(m) + 8, u = 15;
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" width="${Math.round(b * mm)}" height="${Math.round((h + u) * mm)}" viewBox="${-l} ${-h} ${b} ${h + u}"><style>.ton{fill:${tone[w.ton].hex}}</style>${koerper(m)}<path d="M-5 7v1.6H5V7" fill="none" stroke="#a8978b" stroke-width=".3"/><text x="0" y="12.6" text-anchor="middle" font-family="Segoe UI,Arial,sans-serif" font-size="3.4" fill="#d6c6ba">1 cm</text></svg>`;
  return [{ ansicht: 'schnitt', b: Math.round(b * mm), h: Math.round((h + u) * mm), quelle: 'data:image/svg+xml,' + encodeURIComponent(svg) }];
}

// ------------------------------------------------ Bemerkungen ------------------------------------------------
/** Eigene Texte zu Werken, Referenzen und Glasuren. Sie stehen in bemerkungen.json neben dieser Seite.
    Beim Schreiben liegt der Text sofort im Browser. Mit einem Schlüssel für das Repository geht er von selbst auch dorthin (ein Commit je Änderung).
    Der Schlüssel bleibt im Browser, in dem er eingegeben wurde, und geht nur an api.github.com. */
const Notizen = (() => {
  const REPO = texte.repository, PFAD = 'werke/bemerkungen.json', API = `https://api.github.com/repos/${REPO}/contents/${PFAD}`;
  const NEU = `https://github.com/settings/personal-access-tokens/new?name=${encodeURIComponent('Bemerkungen Keramik')}&description=${encodeURIComponent('Speichert Bemerkungen auf der Seite Meine Werke')}&target_name=${REPO.split('/')[0]}&expires_in=366&contents=write`;
  const lager = { hole: k => { try { return localStorage.getItem('werke-' + k); } catch (e) { return null; } }, setze: (k, v) => { try { v === null ? localStorage.removeItem('werke-' + k) : localStorage.setItem('werke-' + k, v); return true; } catch (e) { return false; } } };
  let stand = {}, sha, wartet = {}, schluessel = lager.hole('schluessel'), schreibt = !!lager.hole('schreiben'), meldung = '', fehler = '', einrichten = false, uhr = 0, kette = Promise.resolve();
  try { wartet = JSON.parse(lager.hole('wartet')) || {}; } catch (e) { /* unlesbar: leer anfangen */ }
  const hat = o => Object.keys(o).length > 0, lies = k => ((wartet[k] || stand[k] || {}).text || '');
  const name = k => { const [, art, id] = k.match(/^(\w+)-(.+)$/), d = ARTEN[art].liste.find(q => ARTEN[art].id(q) === id); return art === 'werk' ? `Werk ${id}` : d ? ARTEN[art].kopf(d)[1] : k; };

  // ---- GitHub
  const aus64 = t => new TextDecoder().decode(Uint8Array.from(atob(t.replace(/\s/g, '')), z => z.charCodeAt(0))), in64 = t => btoa(Array.from(new TextEncoder().encode(t), z => String.fromCharCode(z)).join(''));
  async function anfrage(art, inhalt) {
    const r = await fetch(API + (inhalt ? '' : '?ref=main'), { method: art, cache: 'no-store', headers: { Authorization: `Bearer ${schluessel}`, Accept: 'application/vnd.github+json' }, body: inhalt && JSON.stringify(inhalt) });
    const d = await r.json().catch(() => ({})); if (!r.ok) throw Object.assign(new Error(d.message || r.status), { status: r.status }); return d;
  }
  async function hole() {
    try { const d = await anfrage('GET'); sha = d.sha; stand = JSON.parse(aus64(d.content) || '{}'); } catch (e) { if (e.status !== 404 || !/not found/i.test(e.message)) throw e; sha = undefined; stand = {}; }
  }
  /** Alles Wartende in einem Commit. Hat inzwischen jemand anders gespeichert, wird neu geholt und zusammengeführt. */
  async function sende() {
    if (!schluessel || !hat(wartet)) return; const mit = { ...wartet }, ks = Object.keys(mit); melde('Speichert …', ks);
    for (let versuch = 0; ; versuch++) {
      const neu = { ...stand }; for (const [k, v] of Object.entries(mit)) if (v.text.trim()) neu[k] = v; else delete neu[k];
      const namen = Object.keys(mit).map(name), inhalt = JSON.stringify(neu, null, 1) + '\n';
      try { const d = await anfrage('PUT', { message: `Bemerkung zu ${namen.slice(0, 3).join(', ')}${namen.length > 3 ? ' und weiteren' : ''}`, content: in64(inhalt), sha, branch: 'main' }); sha = d.content.sha; stand = neu; break; }
      catch (e) { if (versuch < 3 && (e.status === 409 || e.status === 422)) await hole(); else throw e; }
    }
    for (const k of ks) if (wartet[k] === mit[k]) delete wartet[k];
    merke(); fehler = ''; melde(hat(wartet) ? 'Speichert …' : `Gespeichert um ${new Date().toLocaleTimeString('de-CH', { hour: '2-digit', minute: '2-digit' })}`, ks); zeichne();
  }
  const scheitert = e => { fehler = e.status === 401 ? 'schluessel' : e.status === 403 || e.status === 404 ? 'recht' : 'netz'; if (fehler !== 'netz') einrichten = true; melde({ schluessel: 'GitHub nimmt den Schlüssel nicht an, vielleicht ist er abgelaufen. Der Text ist in diesem Browser gesichert.', recht: 'Der Schlüssel darf in diesem Repository nicht schreiben. Der Text ist in diesem Browser gesichert.', netz: 'Keine Verbindung zu GitHub. Der Text ist in diesem Browser gesichert und wird später übertragen.' }[fehler]); zeichne(true); };
  const sofort = () => { clearTimeout(uhr); kette = kette.then(sende).catch(scheitert); return kette; };

  // ---- Browser
  const merke = () => lager.setze('wartet', hat(wartet) ? JSON.stringify(wartet) : null);
  function aendere(k, wert) {
    wartet[k] = { text: wert, am: new Date().toISOString().slice(0, 16) }; const da = merke(); clearTimeout(uhr); uhr = setTimeout(sofort, 4000);
    melde(schluessel ? 'Speichert …' : da ? 'In diesem Browser gespeichert.' : 'Dieser Browser erlaubt kein Speichern.'); kurz();
  }

  // ---- Anzeige
  const anleitung = () => `<div class="notiz-hilfe"><p>Dauerhaft und auf jedem Gerät stehen die Bemerkungen in deinem Repository ${esc(REPO)}. Dafür braucht es einmal einen Schlüssel:</p><ol><li><a href="${NEU}" target="_blank" rel="noopener">Schlüssel bei GitHub erstellen</a>. Unter «Repository access» «Only select repositories» und ${esc(REPO.split('/')[1])} wählen, dann «Generate token».</li><li><label for="notiz-schluessel">Schlüssel hier einfügen</label><span class="notiz-zeile"><input id="notiz-schluessel" type="password" autocomplete="off" spellcheck="false" placeholder="github_pat_…"><button type="button" data-notiz="verbinden">Verbinden</button></span></li></ol><p>Der Schlüssel bleibt in diesem Browser und gilt nur für dieses Repository. Die Bemerkungen sind öffentlich lesbar wie die ganze Seite.</p></div>`;
  const stehtDa = k => schluessel ? (meldung || (hat(wartet) ? 'Noch nicht übertragen' : lies(k) ? 'Gespeichert' : '')) : (lies(k) ? 'In diesem Browser gespeichert.' : '');
  function innen(k) {
    const t = lies(k); if (!schreibt && !schluessel) return `<h3>Bemerkung</h3>${t ? `<p class="notiz-text">${esc(t)}</p>` : ''}<button type="button" class="notiz-knopf" data-notiz="schreiben">${t ? 'Bearbeiten' : 'Bemerkung schreiben'}</button>`;
    return `<h3><label for="notiz-feld">Bemerkung</label></h3><textarea id="notiz-feld" rows="3" maxlength="4000">${esc(t)}</textarea><p class="notiz-stand"><span role="status" id="notiz-stand">${esc(stehtDa(k))}</span>${!schluessel && !einrichten ? ' <button type="button" class="notiz-knopf" data-notiz="einrichten">Dauerhaft speichern</button>' : ''}</p>${einrichten ? anleitung() : ''}`;
  }
  const feld = k => `<section class="notiz" id="notiz" data-k="${esc(k)}">${innen(k)}</section>`;
  /** Rückmeldung unter dem Feld. ks: nur zeigen, wenn eines dieser Dinge offen ist */
  const melde = (t, ks) => { const n = $('notiz'), s = $('notiz-stand'); if (ks && !(n && ks.includes(n.dataset.k))) return; meldung = t; if (s) s.textContent = t; };
  /** Nach dem Laden oder Speichern: Feld neu zeichnen, ausser es wird gerade darin geschrieben */
  function zeichne(immer) {
    const n = $('notiz'), f = $('notiz-feld'); kurz(); if (!n) return; if (f && document.activeElement === f) { if (immer && einrichten && !n.querySelector('.notiz-hilfe')) n.insertAdjacentHTML('beforeend', anleitung()); return; }
    n.innerHTML = innen(n.dataset.k); hoch();
  }
  const hoch = () => { const f = $('notiz-feld'); if (f) { f.style.height = 'auto'; f.style.height = Math.max(76, f.scrollHeight + 2) + 'px'; } };
  /** Anfang der Bemerkung unter den Karten */
  const kurz = () => { for (const p of document.querySelectorAll('[data-kurz]')) { const t = lies(p.dataset.kurz); p.textContent = t; p.hidden = !t; } const v = $('verbunden'); if (v) v.hidden = !schluessel; };
  /** Vor dem Wechsel zu einem anderen Ding oder beim Schliessen: Wartendes sofort übertragen */
  const wechsel = () => { if (hat(wartet)) sofort(); meldung = fehler ? meldung : ''; };

  async function starte() {
    document.addEventListener('input', e => { if (e.target.id === 'notiz-feld') { aendere($('notiz').dataset.k, e.target.value); hoch(); } });
    document.addEventListener('change', e => { if (e.target.id === 'notiz-feld') sofort(); });
    document.addEventListener('keydown', e => { if (e.target.id === 'notiz-schluessel' && e.key === 'Enter') { e.preventDefault(); verbinde(); } });
    document.addEventListener('click', e => {
      const q = e.target.closest('[data-notiz]'); if (!q) return; const was = q.dataset.notiz;
      if (was === 'schreiben') { schreibt = true; lager.setze('schreiben', '1'); zeichne(); const f = $('notiz-feld'); if (f) f.focus(); }
      else if (was === 'einrichten') { einrichten = true; zeichne(); const h = document.querySelector('.notiz-hilfe'); if (h) h.scrollIntoView({ block: 'nearest' }); }
      else if (was === 'verbinden') verbinde();
      else if (was === 'trennen') { schluessel = null; lager.setze('schluessel', null); einrichten = false; meldung = ''; zeichne(); }
    });
    addEventListener('online', () => hat(wartet) && sofort()); addEventListener('pagehide', wechsel); document.addEventListener('visibilitychange', () => { if (document.visibilityState === 'hidden') wechsel(); });
    try { if (schluessel) await hole(); else { const r = await fetch('bemerkungen.json', { cache: 'no-cache' }); if (r.ok) stand = await r.json(); } } catch (e) { if (schluessel) scheitert(e); }
    zeichne(); if (schluessel && hat(wartet) && !fehler) sofort();
  }
  async function verbinde() {
    const f = $('notiz-schluessel'), wert = f && f.value.trim(); if (!wert) return; schluessel = wert; melde('Verbindet …');
    try { await hole(); } catch (e) { schluessel = null; if (e.status === 401) melde('GitHub kennt diesen Schlüssel nicht. Bitte ganz kopieren und nochmals einfügen.'); else if (e.status) melde('Der Schlüssel hat keinen Zugriff auf das Repository. Bitte beim Erstellen das Repository auswählen.'); else melde('Keine Verbindung zu GitHub.'); return; }
    lager.setze('schluessel', wert); schreibt = true; lager.setze('schreiben', '1'); einrichten = false; fehler = ''; meldung = 'Verbunden, ab jetzt wird jede Änderung gespeichert.'; zeichne(); if (hat(wartet)) sofort();
  }
  return { starte, feld, wechsel, hoch, kurz };
})();

// ------------------------------------------------ Bausteine ------------------------------------------------
const bildVon = (w, a) => BILDER.werke[w.nr].bilder.find(b => b.ansicht === a);
const knopf = (art, id, b, name, schild, klasse) => `<button type="button" class="bild${klasse || ''}" data-art="${art}" data-id="${id}" aria-label="${esc(name)}: gross zeigen"><img src="bilder/${b.pfad}" width="${b.b}" height="${b.h}" alt="" loading="lazy" decoding="async">${schild ? `<span class="schild">${schild}</span>` : ''}</button>`;
const tonName = w => `${w.ton_vermutet ? 'vermutlich ' : ''}${tone[w.ton].name}`;
function werkKarte(w) {
  const m = modelle[w.nr], werte = [w.gewicht ? `${w.gewicht}\u00a0g` : 'nicht gewogen', m && `ca.\u00a0${m.ml}\u00a0ml`].filter(Boolean).join(', ');
  return `<figure class="werk">${knopf('werk', w.nr, BILDER.werke[w.nr].klein, `${w.nr}, ${w.name}`, w.nr)}<figcaption><div class="angaben"><p class="name">${esc(w.name)}</p><p>${tag(w.datum)}</p><p>${werte}</p><p>${esc(tonName(w))}</p></div>${schnittKlein(w, .78)}</figcaption>${kurzNotiz(`werk-${w.nr}`)}</figure>`;
}
const kurzNotiz = k => `<p class="notiz-kurz" data-kurz="${esc(k)}" hidden></p>`;
const stueck = (art, id, b, kopf, zeilen) => `<figure class="stueck" style="--a:${(b.b / b.h).toFixed(3)}">${knopf(art, id, b, kopf)}<figcaption><p class="name">${esc(kopf)}</p>${zeilen.filter(Boolean).map(z => `<p>${text(z)}</p>`).join('')}</figcaption>${art === 'werk' ? '' : kurzNotiz(`${art}-${id}`)}</figure>`;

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
function zeige(id) { aktuell = id; const s = SEITEN.find(q => q.id === id); $('inhalt').innerHTML = `<h2>${s.name}</h2>` + s.html(); zeigeRahmen(); Notizen.kurz(); }

// ------------------------------------------------ Angaben in der Grossansicht ------------------------------------------------
function werkSeite(w) {
  const m = modelle[w.nr], t = tone[w.ton], zeile = (a, b, c) => b ? `<dt>${a}</dt><dd>${b}${c ? `<small>${c}</small>` : ''}</dd>` : '';
  const eigenschaften = [t.schamotte === 'keine' ? 'ohne Schamotte' : `Schamotte ${t.schamotte}`, `Brennbereich ${t.brand}`, `Schwindung ${t.trocken} beim Trocknen, ${t.brennen_kurz} im Brand`].map(text).join('<br>');
  const wand = m && (Array.isArray(m.wand) ? [`${m.wand.map(zahl).join(' / ')}\u00a0mm`, `oben / Mitte / unten, ±\u00a0${zahl(m.wand_u)}\u00a0mm`] : [`ca. ${zahl(m.wand)}\u00a0mm`, `in der Mitte, ±\u00a0${zahl(m.wand_u)}\u00a0mm`]);
  return `${schnittGross(w)}<p>${text(w.text)}</p>${Notizen.feld(`werk-${w.nr}`)}<dl class="werte">${zeile('Gewicht', w.gewicht && `${w.gewicht}\u00a0g`, 'vor dem Rohbrand')}${m ? zeile('Volumen', `ca. ${m.ml}\u00a0ml`, `${m.ml_deckel ? `randvoll, bis zum Deckel ${m.ml_deckel}\u00a0ml` : m.links ? 'bis zum Ausguss' : 'randvoll'}, ±\u00a0${m.ml_u}\u00a0ml`) + zeile('Wand', ...wand) : ''}${w.glasiert ? zeile('Glasur', esc(glasurName(w)), text(w.glasiert.text || '')) : ''}${zeile('Ton', esc(`${tonName(w)}, ${t.firma}`), `${t.zettel && !w.ton_vermutet ? `auf dem Zettel «${esc(t.zettel)}»<br>` : ''}${eigenschaften}`)}</dl>${m ? `<p class="leise">${herkunft(m)}</p>` : ''}`;
}
/** Woraus der Querschnitt stammt */
function herkunft(m) {
  if (m.aus === 'ein Foto') return 'Masse trocken. Nur ein Foto, darum ist der Querschnitt grob: Höhe und Durchmesser rund ±\u00a03\u00a0%.';
  const innen = { rillen: 'Innenwand aus der Lage der Drehrillen in den Fotos, mit dem Gewicht abgeglichen.', gewicht: 'Innenwand oben aus den Fotos, weiter unten aus dem Gewicht.', angenommen: 'Nicht gewogen, darum ist die Innenwand angenommen.' }[m.innen];
  return `Masse trocken, rund ±\u00a01,5\u00a0%. Aussenform und Rand aus den Fotos gemessen. ${innen} ${m.aus === 'foto' ? 'Unterseite aus dem Foto des Fusses.' : 'Kein Foto des Fusses von unten, darum ist die Unterseite angenommen.'}`;
}
/** Was die Grossansicht zeigen kann. Blättern läuft durch «liste». */
const ARTEN = {
  werk: { liste: werke, id: w => String(w.nr), kopf: w => [w.nr, w.name, tag(w.datum)], bilder: w => [...BILDER.werke[w.nr].bilder, ...schnittBild(w)], start: w => BILDER.werke[w.nr].start, seite: werkSeite },
  referenz: { liste: referenzen.flatMap(g => g.stuecke), id: s => s.id, kopf: s => ['', s.titel, [s.ort, s.alter].filter(Boolean).join(', ')], bilder: s => [BILDER.referenzen[s.id]], start: () => 0, text: s => [s.text, s.zeichnung && 'Umriss nach dem Bildschirm in der Ausstellung gezeichnet.'].filter(Boolean).join(' ') },
  glasur: { liste: glasuren, id: g => g.id, kopf: g => ['', g.name, g.brand || ''], bilder: g => [BILDER.glasuren[g.id]], start: () => 0, text: g => [(g.aus || []).join(', '), g.text, (g.werke || []).map(n => `Werk ${n}`).join(', ')].filter(Boolean).join('. ') },
};
const quelle = b => b.quelle || 'bilder/' + b.pfad;
const ANSICHTEN = { schnitt: 'Schnitt', schraeg: 'Schräg', seite: 'Seite', fuss: 'Fuss', waage: 'Waage', gedreht: 'Vor dem Abdrehen', gedreht_oben: 'Vor dem Abdrehen, oben', rohbrand: 'Rohbrand', glasiert: 'Glasiert' };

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
    const d = ding(), l = art.bilder(d); bild = l[bildNr]; const im = $('g-bild'); im.src = quelle(bild); im.alt = `${art.kopf(d)[1]}${ANSICHTEN[bild.ansicht] ? ', ' + ANSICHTEN[bild.ansicht] : ''}`;
    const doppelt = {}; $('g-ansichten').innerHTML = l.length > 1 ? l.map((b, i) => { doppelt[b.ansicht] = (doppelt[b.ansicht] || 0) + 1; return `<button type="button" role="tab" data-bild="${i}" aria-selected="${i === bildNr}">${ANSICHTEN[b.ansicht]}${doppelt[b.ansicht] > 1 ? ' ' + doppelt[b.ansicht] : ''}</button>`; }).join('') : '';
    const t = $('g-ansichten').querySelector('[aria-selected="true"]'); if (t) $('g-ansichten').scrollLeft = t.offsetLeft - 60; einpassen();
  }
  function zeigeDing() {
    Notizen.wechsel(); const d = ding(), [n, name, dazu] = art.kopf(d);
    $('g-nr').textContent = n; $('g-nr').hidden = n === ''; $('g-name').textContent = name; $('g-aus').textContent = dazu;
    $('gross').classList.toggle('werkansicht', !!art.seite); $('g-seite').hidden = !art.seite; $('g-seite').innerHTML = art.seite ? art.seite(d) : ''; $('g-seite').scrollTop = 0; $('g-text').innerHTML = art.text ? `<p>${text(art.text(d))}</p>${Notizen.feld(`${artName()}-${art.id(d)}`)}` : ''; $('g-text').hidden = !!art.seite; Notizen.hoch();
    zeigeBild(); for (const q of [1, -1]) { const e = art.liste[(nr + q + art.liste.length) % art.liste.length]; new Image().src = quelle(art.bilder(e)[art.start(e)]); }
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
    d.addEventListener('close', () => { document.documentElement.style.overflow = ''; Notizen.wechsel(); geschlossen(); });
    d.addEventListener('click', e => {
      const q = e.target.closest('button'); if (!q) return;
      if (q.dataset.bild) { bildNr = +q.dataset.bild; zeigeBild(); const n = $('g-ansichten').querySelector('[aria-selected="true"]'); if (n) n.focus({ preventScroll: true }); }
      else if (q.dataset.ansicht) { bildNr = art.bilder(ding()).findIndex(b => b.ansicht === q.dataset.ansicht); zeigeBild(); }
      else if (q.id === 'g-zu') d.close(); else if (q.id === 'g-vor') blaettern(-1); else if (q.id === 'g-nach') blaettern(1);
      else if (q.id === 'g-plus') zoome(s * 1.6); else if (q.id === 'g-minus') zoome(s / 1.6);
    });
    d.addEventListener('keydown', e => {
      if (e.target.closest('textarea,input')) return;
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
  $('stand').innerHTML = `Stand ${texte.stand}. Zum <a href="../">Experiment 1: Ton und Glasur bei 1250\u00a0°C</a>. <span id="verbunden" hidden>Bemerkungen speichern in ${esc(texte.repository)}. <button type="button" class="textknopf" data-notiz="trennen">Verbindung in diesem Browser trennen</button></span>`;
  Gross.starte(); ausAdresse(); Notizen.starte(); addEventListener('hashchange', ausAdresse);
  document.addEventListener('click', e => {
    const q = e.target.closest('[data-art],[data-thema],[data-alle],a[href^="#werk-"]'); if (!q) return;
    if (q.dataset.thema) { document.documentElement.dataset.theme = q.dataset.thema; zeigeRahmen(); }
    else if (q.dataset.alle !== undefined) { const zu = monate.every(m => offen.has(m.id)); for (const m of monate) zu ? offen.delete(m.id) : offen.add(m.id); zeige('rohwerke'); }
    else if (e.target.closest('dialog')) { e.preventDefault(); const nr = q.hash.slice(6); Gross.oeffne('werk', nr); ersetzeAdresse('werk-' + nr); }
    else { e.preventDefault(); const [id, ansicht] = (q.dataset.id || q.hash.slice(6)).split('/'); zurueck = true; ansichtWunsch = ansicht || ''; location.hash = `${q.dataset.art || 'werk'}-${id}`; }
  });
  document.addEventListener('toggle', e => { const m = e.target.dataset && e.target.dataset.monat; if (!m) return; e.target.open ? offen.add(m) : offen.delete(m); const k = document.querySelector('[data-alle]'); if (k) k.textContent = monate.every(q => offen.has(q.id)) ? 'Alle zuklappen' : 'Alle aufklappen'; }, true);
}
