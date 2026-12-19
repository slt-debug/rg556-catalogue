'use strict';
// Catalogue des jeux de la RG556. Données : data.js (window.CATALOGUE), produit par build.py.
const D = window.CATALOGUE;
const $ = s => document.querySelector(s);
const el = (tag, attrs = {}, ...kids) => {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (k === 'class') e.className = v; else if (k.startsWith('on')) e.addEventListener(k.slice(2), v);
    else if (v !== null && v !== undefined && v !== false) e.setAttribute(k, v);
  }
  for (const k of kids.flat()) if (k !== null && k !== undefined) e.append(k);
  return e;
};
const fr = new Intl.Collator('fr', { sensitivity: 'base', numeric: true });
const plain = s => s.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase();

// Nom affiché : sans numéro de rangement (« 131 Home Alone ») ni tirets bas (PICO-8).
for (const j of D.jeux) {
  j.t = j.n.replace(/^([A-Z]?\d{2,3})[ .]+(?=\S)/, '').replace(/_/g, ' ').trim() || j.n;
  j.k2 = plain(j.t + ' ' + j.n);
}
D.jeux.sort((a, b) => fr.compare(a.t, b.t));
const sysName = s => D.systemes[s] || s;
const sysCount = {};
for (const j of D.jeux) sysCount[j.s] = (sysCount[j.s] || 0) + 1;
const sysList = Object.keys(sysCount).sort((a, b) => sysCount[b] - sysCount[a]);

const st = { sys: '', gen: '', q: '' };
try { Object.assign(st, JSON.parse(sessionStorage.getItem('cat-filtres') || '{}')); } catch (e) { /* stockage indisponible */ }

const palette = ['#3c3489', '#0c447c', '#712b13', '#173404', '#633806', '#501313', '#04342c', '#444441', '#72243e'];
const color = s => palette[[...s].reduce((a, c) => a + c.charCodeAt(0), 0) % palette.length];

function cover(j, big) {
  if (j.c) {
    const img = el('img', { src: `covers/${j.id}.jpg`, alt: '', loading: big ? 'eager' : 'lazy', decoding: 'async' });
    return el('div', { class: 'cover' }, img, j.v ? el('span', { class: 'w', title: 'Genre à vérifier' }, '⚠') : null);
  }
  return el('div', { class: 'cover ph', style: `background:${color(j.t)}` }, j.t, j.v ? el('span', { class: 'w' }, '⚠') : null);
}

function filtered() {
  const q = plain(st.q.trim());
  return D.jeux.filter(j => (!st.sys || j.s === st.sys) && (!st.gen || j.g === st.gen) && (!q || j.k2.includes(q)));
}

function counts(key, other) {
  const q = plain(st.q.trim()), c = {};
  for (const j of D.jeux) {
    if (other && st[other.k] && j[other.f] !== st[other.k]) continue;
    if (q && !j.k2.includes(q)) continue;
    c[j[key]] = (c[j[key]] || 0) + 1;
  }
  return c;
}

let shown = [];
function render() {
  try { sessionStorage.setItem('cat-filtres', JSON.stringify(st)); } catch (e) { /* ignoré */ }
  shown = filtered();
  const cs = counts('s', { k: 'gen', f: 'g' }), cg = counts('g', { k: 'sys', f: 's' });
  const totS = Object.values(cs).reduce((a, b) => a + b, 0), totG = Object.values(cg).reduce((a, b) => a + b, 0);
  const opt = (on, label, n, fn) => el('button', { type: 'button', class: on ? 'on' : '', 'aria-pressed': on ? 'true' : 'false', onclick: fn },
    el('span', {}, label), n === null ? null : el('span', {}, String(n)));
  $('#f-sys').replaceChildren(opt(!st.sys, 'Toutes', totS, () => set('sys', '')),
    ...sysList.map(s => opt(st.sys === s, sysName(s), cs[s] || 0, () => set('sys', s))));
  $('#f-gen').replaceChildren(opt(!st.gen, 'Tous', totG, () => set('gen', '')),
    ...D.genres.map(g => opt(st.gen === g, g, cg[g] || 0, () => set('gen', g))));
  const chip = (on, label, fn) => el('button', { type: 'button', class: on ? 'on' : '', onclick: fn }, label);
  $('#c-sys').replaceChildren(chip(!st.sys, 'Toutes consoles', () => set('sys', '')),
    ...sysList.map(s => chip(st.sys === s, sysName(s), () => set('sys', s))));
  $('#c-gen').replaceChildren(chip(!st.gen, 'Tous genres', () => set('gen', '')),
    ...D.genres.filter(g => cg[g]).map(g => chip(st.gen === g, g, () => set('gen', g))));
  $('#padbar').replaceChildren(el('span', {}, `◀ L1 · ${st.sys ? sysName(st.sys) : 'Toutes consoles'} · R1 ▶`),
    el('span', { class: 'chip' }, st.gen || 'Tous genres'));
  $('#total').textContent = `${D.jeux.length.toLocaleString('fr')} jeux · ${sysList.length} consoles`;
  const parts = [st.sys && sysName(st.sys), st.gen].filter(Boolean).join(' · ');
  $('#count').textContent = `${shown.length.toLocaleString('fr')} jeu${shown.length > 1 ? 'x' : ''}${parts ? ' · ' + parts : ''}`;
  const grid = $('#grid');
  grid.replaceChildren(...(shown.length ? shown.map((j, i) =>
    el('button', { type: 'button', class: 'tile', 'data-i': i, onclick: () => openFiche(j) },
      cover(j), el('span', { class: 't' }, j.t), el('span', { class: 'm' }, `${sysName(j.s)} · ${j.g}`)))
    : [el('p', { class: 'empty' }, 'Aucun jeu ne correspond. Essayez un autre filtre ou une autre recherche.')]));
  for (const row of [$('#c-sys'), $('#c-gen')]) { // pastille active visible sur iPhone
    const on = row.querySelector('.on');
    if (on) row.scrollLeft = on.offsetLeft - row.offsetLeft - 12;
  }
  focusIdx = Math.min(focusIdx, Math.max(shown.length - 1, 0));
  if (padMode) paintFocus();
}
function set(k, v) { st[k] = v; focusIdx = 0; render(); window.scrollTo(0, 0); }

const dlg = $('#fiche');
function openFiche(j) {
  const ext = j.f.endsWith('/') ? 'dossier' : (j.f.match(/\.([^.]+)$/) || [, ''])[1].toLowerCase();
  dlg.replaceChildren(el('div', { class: 'fiche' },
    cover(j, true),
    el('div', {},
      el('h3', { id: 'f-titre' }, j.t),
      el('p', { class: 'sub' }, sysName(j.s)),
      el('dl', {},
        el('dt', {}, 'Genre'), el('dd', {}, j.g, j.v ? el('span', { class: 'warn' }, ' · à vérifier') : null),
        el('dt', {}, 'Fichier'), el('dd', {}, j.f + (ext ? ` (${ext})` : '')),
        el('dt', {}, 'Dossier'), el('dd', {}, el('code', {}, j.s + '/'))),
      j.k ? el('img', { class: 'shot', src: `shots/${j.id}.jpg`, alt: `Capture d'écran de ${j.t}` }) : null)),
    el('button', { type: 'button', class: 'close', 'aria-label': 'Fermer', onclick: () => dlg.close() }, '✕'));
  dlg.showModal();
}
dlg.addEventListener('click', e => { if (e.target === dlg) dlg.close(); });

const q = $('#q');
q.value = st.q;
let qt;
q.addEventListener('input', () => { clearTimeout(qt); qt = setTimeout(() => set('q', q.value), 120); });

// ---------- Mode console : manette (API Gamepad) ou flèches du clavier ----------
let padMode = false, focusIdx = 0;
const menu = $('#genmenu');
let menuIdx = 0;
function enterPad() {
  if (padMode) return;
  padMode = true; document.body.classList.add('pad'); render();
}
function cols() {
  const t = $('#grid').querySelectorAll('.tile');
  if (t.length < 2) return 1;
  const top = t[0].offsetTop; let n = 0;
  for (const x of t) { if (x.offsetTop !== top) break; n++; }
  return n || 1;
}
function paintFocus() {
  const tiles = $('#grid').querySelectorAll('.tile');
  tiles.forEach(t => t.classList.remove('focus'));
  const t = tiles[focusIdx];
  if (t) { t.classList.add('focus'); t.scrollIntoView({ block: 'nearest', behavior: 'smooth' }); }
}
function cycleSys(d) {
  const all = ['', ...sysList];
  set('sys', all[(all.indexOf(st.sys) + d + all.length) % all.length]);
}
function openMenu() {
  const all = ['', ...D.genres];
  menuIdx = Math.max(0, all.indexOf(st.gen));
  menu.replaceChildren(...all.map((g, i) => el('button', { type: 'button', class: i === menuIdx ? 'focus' : '', onclick: () => { set('gen', g); closeMenu(); } }, g || 'Tous genres')));
  menu.hidden = false;
}
function closeMenu() { menu.hidden = true; }
function action(a) {
  if (document.activeElement === q && !['back', 'ok'].includes(a)) return false;
  if (!menu.hidden) {
    const b = menu.querySelectorAll('button');
    if (a === 'up' || a === 'down') { menuIdx = (menuIdx + (a === 'up' ? -1 : 1) + b.length) % b.length; b.forEach((x, i) => x.classList.toggle('focus', i === menuIdx)); b[menuIdx].scrollIntoView({ block: 'nearest' }); }
    else if (a === 'ok') b[menuIdx].click();
    else if (a === 'back' || a === 'select') closeMenu();
    return true;
  }
  if (dlg.open) { if (a === 'back' || a === 'ok') dlg.close(); return true; }
  if (document.activeElement === q) { if (a === 'back' || a === 'ok') { q.blur(); paintFocus(); } return true; }
  const n = shown.length, c = cols();
  const move = d => { focusIdx = Math.max(0, Math.min(n - 1, focusIdx + d)); paintFocus(); };
  switch (a) {
    case 'left': move(-1); break;
    case 'right': move(1); break;
    case 'up': move(-c); break;
    case 'down': move(c); break;
    case 'ok': if (shown[focusIdx]) openFiche(shown[focusIdx]); break;
    case 'l1': cycleSys(-1); break;
    case 'r1': cycleSys(1); break;
    case 'select': openMenu(); break;
    case 'search': q.focus(); break;
    case 'back': if (st.q || st.gen || st.sys) { q.value = ''; Object.assign(st, { q: '', gen: '', sys: '' }); focusIdx = 0; render(); } break;
    default: return false;
  }
  return true;
}
// Clavier : les flèches activent la navigation (utile aussi au PC). La croix de la console arrive souvent ainsi.
const KEYS = { ArrowLeft: 'left', ArrowRight: 'right', ArrowUp: 'up', ArrowDown: 'down', Enter: 'ok', Escape: 'back',
  Backspace: 'back', PageUp: 'l1', PageDown: 'r1', GoBack: 'back', g: 'select', '/': 'search' };
document.addEventListener('keydown', e => {
  const a = KEYS[e.key];
  if (!a) return;
  if (document.activeElement === q && !['Escape', 'Enter', 'ArrowDown'].includes(e.key)) return;
  if (!padMode && !a.match(/left|right|up|down/)) return;
  if (dlg.open && e.key === 'Escape') return; // fermeture native
  enterPad();
  if (document.activeElement === q && e.key === 'ArrowDown') { q.blur(); paintFocus(); e.preventDefault(); return; }
  if (action(a)) e.preventDefault();
});
document.addEventListener('pointerdown', e => {
  if (padMode && e.pointerType !== 'mouse' && !e.target.closest('.tile, dialog, .genmenu, input')) { /* reste en mode console */ }
});
// Manette : boutons standard (0 = A, 1 = B, 3 = Y, 4 = L1, 5 = R1, 8 = Select, 12-15 = croix).
const BTN = { 0: 'ok', 1: 'back', 3: 'search', 4: 'l1', 5: 'r1', 8: 'select', 12: 'up', 13: 'down', 14: 'left', 15: 'right' };
let prev = {}, repeatAt = {};
function poll(t) {
  const pads = navigator.getGamepads ? [...navigator.getGamepads()].filter(Boolean) : [];
  for (const p of pads) {
    const ax = p.axes || [];
    const virt = { up: ax[1] < -0.6, down: ax[1] > 0.6, left: ax[0] < -0.6, right: ax[0] > 0.6 };
    const now = {};
    p.buttons.forEach((b, i) => { if (BTN[i] && b.pressed) now[BTN[i]] = true; });
    for (const [k, v] of Object.entries(virt)) if (v) now[k] = true;
    for (const a of Object.keys(now)) {
      const dir = ['up', 'down', 'left', 'right'].includes(a);
      if (!prev[a]) { enterPad(); action(a); repeatAt[a] = t + 380; }
      else if (dir && t >= repeatAt[a]) { action(a); repeatAt[a] = t + 90; }
    }
    prev = now;
  }
  requestAnimationFrame(poll);
}
window.addEventListener('gamepadconnected', () => enterPad());
requestAnimationFrame(poll);
if (new URLSearchParams(location.search).has('console')) enterPad();

render();
