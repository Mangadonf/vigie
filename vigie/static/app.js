'use strict';
const $ = (id) => document.getElementById(id);
const PATHS = {
  accueil: 'M3 11l9-8 9 8M5.5 9.5V21h13V9.5M10 21v-6h4v6', journal: 'M8 6h13M8 12h13M8 18h13M3.5 6v.01M3.5 12v.01M3.5 18v.01',
  essais: 'M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18zM12 7v5l3 3', securite: 'M12 2.5l8 3v6c0 5-3.5 8.5-8 10-4.5-1.5-8-5-8-10v-6z',
  manuel: 'M4 4h6a2 2 0 0 1 2 2 2 2 0 0 1 2-2h6v15h-6a2 2 0 0 0-2 2 2 2 0 0 0-2-2H4zM12 6v15',
  nuit: 'M20 14.5A8.5 8.5 0 0 1 9.5 4a8.5 8.5 0 1 0 10.5 10.5z', jour: 'M12 16.5a4.5 4.5 0 1 0 0-9 4.5 4.5 0 0 0 0 9zM12 2v2M12 20v2M2 12h2M20 12h2M5 5l1.4 1.4M17.6 17.6L19 19M5 19l1.4-1.4M17.6 6.4L19 5',
  sortir: 'M10 4H5v16h5M15 8l4 4-4 4M19 12H9', intrusion: 'M4 21h16M6 21V3h9v18M15 5l4 2v14M11.5 12v.01', fin: 'M4 12.5l5.5 5.5L20 6.5',
  armement: 'M5 11h14v10H5zM8 11V7a4 4 0 0 1 8 0v4M12 15v2', desarmement: 'M5 11h14v10H5zM8 11V7a4 4 0 0 1 7.7-1.5M12 15v2',
  sabotage: 'M6 9a3 3 0 1 0 0-6 3 3 0 0 0 0 6zM6 21a3 3 0 1 0 0-6 3 3 0 0 0 0 6zM20 4L8.1 15.9M14.5 14.5L20 20M8.1 8.1L12 12',
  batterie: 'M2 7h17v10H2zM22 11v2M6 10v4', test: 'M2 12h5l3-8 4 16 3-8h5', panique: 'M12 9v5M12 17.5v.01M12 2L22 21H2z',
  incendie: 'M12 22c4.4 0 7-2.8 7-6.5 0-5-5-7-4.5-13C10 4.5 8 8.5 8.5 12 7.3 11.5 6.7 10.5 6.5 9.3 5.5 11 5 13 5 15.5 5 19.2 7.6 22 12 22z',
  illisible: 'M6 6l12 12M18 6L6 18', medical: 'M12 4v16M4 12h16', cle: 'M8 19a5 5 0 1 0 0-10 5 5 0 0 0 0 10zM11.6 10.4L20 2M16 6l3 3',
  reseau: 'M9 3h6v5H9zM3 16h6v5H3zM15 16h6v5h-6zM12 8v4M6 16v-4h12v4', norme: 'M12 4v16M7 20h10M5 7h14M5 7l-3 7a3.2 3.2 0 0 0 6 0zM19 7l-3 7a3.2 3.2 0 0 0 6 0z', sceau: 'M5 3h14v18H5zM9 8h6M9 12h6M9 16h3'
};
Object.assign(PATHS, {
  fuite: 'M12 2.5c4 5 6.5 8 6.5 11.5a6.5 6.5 0 0 1-13 0C5.5 10.5 8 7.5 12 2.5zM9 14.5a3 3 0 0 0 3 3',
  monoxyde: 'M7 18h10a4 4 0 0 0 .5-8A6 6 0 0 0 6 9.5 4.3 4.3 0 0 0 7 18zM9 21.5h6',
  bris: 'M4 3h16v18H4zM12 3l-2 6 4 3-3 4 1 5M10 9L4 11M14 12l6-2',
  indefinie: 'M12 9v5M12 17.5v.01M12 2L22 21H2z',
  panne: 'M9 3v5M15 3v5M6 8h12v3a6 6 0 0 1-12 0zM12 17v4M3 3l18 18',
  personne: 'M12 11a4 4 0 1 0 0-8 4 4 0 0 0 0 8zM4.5 21a7.5 7.5 0 0 1 15 0',
  visage: 'M4 8V4h4M16 4h4v4M20 16v4h-4M8 20H4v-4M9 10v.01M15 10v.01M9 14.5a4 4 0 0 0 6 0',
  vehicule: 'M3 16v-4l2.5-6h13L21 12v4zM3 12h18M6.5 16v3M17.5 16v3M7 14v.01M17 14v.01',
  plaque: 'M2.5 7h19v10h-19zM6 10v4M10 10v4M10 12h3M13 10v4M17 10v4',
  animal: 'M12 12c-3 0-5.5 3-5.5 5.5S9 20 12 20s5.5 0 5.5-2.5S15 12 12 12zM5 10v1.5M9 5v2.5M15 5v2.5M19 10v1.5',
  colis: 'M3.5 7.5L12 3l8.5 4.5v9L12 21l-8.5-4.5zM3.5 7.5L12 12l8.5-4.5M12 12v9',
  mouvement: 'M13 4.5v.01M7 21l3-6 3 2v4M10 15l1.5-6L7 10.5 6 14M11.5 9l3 3H18',
  zone: 'M4 4h4M12 4h4M20 4v4M20 12v4M20 20h-4M12 20H8M4 20v-4M4 12V8M9 12h6M12 9v6',
  son: 'M4 9.5v5h3.5L12 18.5v-13L7.5 9.5zM15.5 9a4 4 0 0 1 0 6M18.5 6.5a8 8 0 0 1 0 11',
  sirene: 'M6 17v-5a6 6 0 0 1 12 0v5M4 17h16v4H4zM12 2v1.5M4 5l1 1M20 5l-1 1',
  sonnette: 'M6 17V11a6 6 0 0 1 12 0v6l1.5 1.5h-15zM10 21h4M12 3v2',
  ouverture: 'M4 21h16M6 21V3h9v18M15 5l4 2v14M11.5 12v.01',
  fermeture: 'M4 21h16M6 21V3h12v18M14.5 12v.01',
  passage: 'M3 5h18v14H3zM3 10h18M7 15h4',
  mesure: 'M10 14V5a2 2 0 0 1 4 0v9a4 4 0 1 1-4 0zM12 10v7',
  console: 'M3 5h18v6H3zM3 13h18v6H3zM7 8v.01M7 16v.01'
});
Object.assign(PATHS, { retablissement: PATHS.fin, liaison: PATHS.test, autre: PATHS.test, acces: PATHS.cle });

// Tout texte passe par textContent : une trame piégée ne peut pas devenir du code.
function h(tag, props, ...kids) {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(props || {})) {
    if (k.startsWith('on')) e.addEventListener(k.slice(2), v);
    else if (k.startsWith('aria-')) { if (v != null) e.setAttribute(k, v); }
    else if (v === true) e.setAttribute(k, '');
    else if (v !== false && v != null) e.setAttribute(k, v);
  }
  e.append(...kids.flat().filter((k) => k != null && k !== false));
  return e;
}
function icon(name) {
  const s = document.createElementNS('http://www.w3.org/2000/svg', 'svg'), p = document.createElementNS('http://www.w3.org/2000/svg', 'path');
  s.setAttribute('viewBox', '0 0 24 24'); s.setAttribute('class', 'ic'); s.setAttribute('aria-hidden', 'true');
  p.setAttribute('d', PATHS[name] || PATHS.test); s.append(p); return s;
}
/* Langue */
const LANGS = { en: 'English', fr: 'Français', es: 'Español', pt: 'Português', de: 'Deutsch', it: 'Italiano', zh: '简体中文', ar: 'العربية' };
let lang = 'en', texts = {}, locale = 'en';
const has = (key) => Object.hasOwn(texts, key);
const t = (key, ...args) => (has(key) ? texts[key] : key).replace(/\{(\d)\}/g, (m, i) => args[i] ?? m);
const stored = (key) => { try { return localStorage.getItem(key); } catch (e) { return null; } };
const store = (key, value) => { try { localStorage.setItem(key, value); } catch (e) { /* stockage refusé */ } };
async function speak(next) {
  const read = async (l) => { const r = await fetch('/i18n/' + l + '.json'); if (!r.ok) throw new Error('HTTP ' + r.status); return r.json(); };
  texts = await read(next); lang = next;
  locale = next === 'ar' ? 'ar-u-nu-latn' : [...navigator.languages].find((l) => l.split('-')[0] === next) || next;
  const root = document.documentElement; root.lang = next === 'zh' ? 'zh-Hans' : next; root.dir = next === 'ar' ? 'rtl' : 'ltr';
  for (const e of document.querySelectorAll('[data-t]')) e.textContent = t(e.dataset.t);
  for (const [data, name] of [['label', 'aria-label'], ['title', 'title'], ['placeholder', 'placeholder'], ['alt', 'alt']]) {
    for (const e of document.querySelectorAll('[data-t-' + data + ']')) e.setAttribute(name, t(e.getAttribute('data-t-' + data)));
  }
  for (const e of document.querySelectorAll('.lang select')) e.value = next;
  build(); theme(root.dataset.theme); gateTexts(); route();
  if (state) { draw(); lines(); }
}
function preferred() {
  const saved = stored('lang'); if (Object.hasOwn(LANGS, saved)) return saved;
  return [...navigator.languages].map((l) => l.split('-')[0]).find((l) => Object.hasOwn(LANGS, l)) || 'en';
}
for (const e of document.querySelectorAll('.lang select')) {
  e.append(...Object.entries(LANGS).map(([k, name]) => h('option', { value: k, lang: k }, name)));
  e.addEventListener('change', async () => { try { await speak(e.value); store('lang', lang); } catch (error) { e.value = lang; toast(t('offline')); } });
}
const number = (n, unit) => new Intl.NumberFormat(locale, unit ? { style: 'unit', unit, unitDisplay: unit === 'byte' ? 'long' : 'short', maximumFractionDigits: 2 } : {}).format(n);
const clock = (at) => new Date(at * 1000).toLocaleTimeString(locale, { hour: '2-digit', minute: '2-digit' });
const isToday = (at) => new Date(at * 1000).toDateString() === new Date().toDateString();
const when = (at) => isToday(at) ? clock(at) : new Date(at * 1000).toLocaleString(locale, { day: 'numeric', month: 'long', hour: '2-digit', minute: '2-digit' });
const stamp = (at) => (isToday(at) ? '' : new Date(at * 1000).toLocaleDateString(locale, { day: 'numeric', month: 'short' }) + ' ') + new Date(at * 1000).toLocaleTimeString(locale);
const place = (r) => (r.events || []).map((e) => e.text || (e.zone && t('zone', e.zone))).filter(Boolean).join(', ');

/* Le serveur envoie des codes ; un code sans traduction s'affiche tel quel. */
const label = (r) => r.kind !== 'acces' ? t('k.' + r.kind) : has('a.' + r.label) ? t('a.' + r.label, ...(r.args || []).map((a) => t('m.' + a))) : r.label;
const reason = (r) => has('w.' + r.reason) ? t('w.' + r.reason, ...(r.args || [])) : r.reason;
const gap = (rule, detail) => Array.isArray(detail) ? t('g.' + rule, ...detail) : detail;
const source = (peer) => peer === 'Simulateur' ? t('sim_source') : peer;

let state = null, rows = [], open = null, filter = '', query = '', picked = 23, stream = null, setup = '', gateText = null, skew = 0, toastTimer, reloadTimer, online = true;

async function api(path, body, auto) {
  const options = { headers: auto ? { 'X-Auto': '1' } : {} };
  if (body) Object.assign(options, { method: 'POST', body: JSON.stringify(body), headers: { 'Content-Type': 'application/json' } });
  let response;
  try { response = await fetch(path, options); } catch (e) { throw new Error(t('offline')); }
  const data = await response.json().catch(() => ({}));
  if (response.status === 401 && !['/api/login', '/api/setup', '/api/setup/finish'].includes(path)) { gate(false, 'e.session'); }
  if (!response.ok) throw new Error(has('e.' + data.error) ? t('e.' + data.error, ...(data.args || [])) : t('e.unknown', response.status));
  return data;
}
function toast(text) {
  $('annonce').textContent = text; $('annonce').hidden = false;
  clearTimeout(toastTimer); toastTimer = setTimeout(() => { $('annonce').hidden = true; }, 5000);
}
const act = (fn) => async (event) => { try { await fn(event); } catch (e) { toast(e.message); } };

/* Connexion */
function gate(first, message) {
  if (stream) { stream.close(); stream = null; }
  state = null; rows = []; $('lignes').replaceChildren();
  $('app').hidden = true; $('porte').hidden = false; delete document.documentElement.dataset.alarm;
  document.documentElement.dataset.view = 'accueil';
  setup = ''; $('connexion').dataset.step = first ? 'setup' : 'login';
  gateText = message || (first ? 'welcome_text' : 'login_text'); gateTexts();
  $('champ-setup').hidden = !first; $('champ-qr').hidden = true; $('champ-passe').hidden = $('champ-code').hidden = first;
  $('passe').value = $('code').value = ''; $('porte-erreur').textContent = '';
  (first ? $('setup') : $('passe')).focus();
}
function gateTexts() {
  const step = $('connexion').dataset.step, shown = $('passe').type === 'text'; if (!step) return;
  $('porte-titre').textContent = step === 'login' ? 'Vigie' : t('welcome'); $('porte-texte').textContent = t(gateText);
  $('porte-envoi').textContent = t({ setup: 'continue', finish: 'create', login: 'login' }[step]); $('voir').textContent = t(shown ? 'hide' : 'show');
  $('porte-erreur').textContent = '';
}
$('connexion').addEventListener('submit', async (event) => {
  event.preventDefault();
  const step = $('connexion').dataset.step, error = $('porte-erreur'); error.textContent = '';
  $('porte-envoi').disabled = true;
  try {
    if (step === 'setup') {
      setup = $('setup').value.trim();
      const r = await api('/api/setup', { setup });
      $('qr').src = r.qr; $('secret').textContent = r.secret;
      $('connexion').dataset.step = 'finish'; $('champ-setup').hidden = true;
      $('champ-qr').hidden = $('champ-passe').hidden = $('champ-code').hidden = $('passe-aide').hidden = false;
      $('passe').autocomplete = 'new-password';
      gateText = 'scan_text'; gateTexts(); $('passe').focus();
    } else {
      await api(step === 'finish' ? '/api/setup/finish' : '/api/login', { setup, password: $('passe').value, code: $('code').value });
      $('passe').value = $('code').value = ''; $('secret').textContent = ''; $('qr').removeAttribute('src'); $('passe-aide').hidden = true;
      await enter();
    }
  } catch (e) {
    error.textContent = e.message; $('code').value = '';
    (step === 'setup' ? $('setup') : $('passe')).focus();
  } finally { $('porte-envoi').disabled = false; }
});
$('voir').addEventListener('click', () => {
  const show = $('passe').type === 'password'; $('passe').type = show ? 'text' : 'password';
  $('voir').textContent = t(show ? 'hide' : 'show'); $('voir').setAttribute('aria-pressed', show);
});

/* Navigation */
const VIEWS = ['accueil', 'journal', 'essais', 'norme', 'securite', 'manuel'];
function route(focus) {
  const view = VIEWS.includes(location.hash.slice(1)) ? location.hash.slice(1) : 'accueil';
  document.documentElement.dataset.view = view; document.title = t('v.' + view) + ' · Vigie';
  for (const k of VIEWS) $('v-' + k).hidden = k !== view;
  for (const a of $('nav').children) a.hash === '#' + view ? a.setAttribute('aria-current', 'page') : a.removeAttribute('aria-current');
  if (view === 'norme' && state) act(() => norm())();
  if (view === 'manuel' && state) act(manual)();
  if (focus) { scrollTo(0, 0); $('contenu').focus({ preventScroll: true }); }
}
addEventListener('hashchange', () => { if (location.hash !== '#contenu') route(true); });
document.querySelector('.skip').addEventListener('click', (e) => { e.preventDefault(); ($('app').hidden ? $('porte') : $('contenu')).focus(); });

/* Thème */
function theme(value) {
  document.documentElement.dataset.theme = value;
  $('nuit').replaceChildren(icon(value === 'dark' ? 'jour' : 'nuit'));
  $('nuit').setAttribute('aria-label', t(value === 'dark' ? 'day' : 'night')); $('nuit').title = $('nuit').getAttribute('aria-label');
}
const system = matchMedia('(prefers-color-scheme: dark)');
const saved = () => stored('theme');
theme(saved() || (system.matches ? 'dark' : 'light'));
system.addEventListener('change', () => { if (!saved()) theme(system.matches ? 'dark' : 'light'); });
$('nuit').addEventListener('click', () => {
  const next = document.documentElement.dataset.theme === 'dark' ? 'light' : 'dark'; theme(next); store('theme', next);
});
$('sortir').append(icon('sortir'));
$('sortir').addEventListener('click', act(async () => { await api('/api/logout', {}); gate(false, 'logged_out'); }));

/* Accueil */
function link() {
  $('liaison').textContent = !online ? t('link_lost') : state ? t('listening', state.port) : t('connecting');
}
function draw() {
  const a = state.alarm, last = state.last, root = document.documentElement;
  a ? root.setAttribute('data-alarm', '') : root.removeAttribute('data-alarm');
  $('hero-picto').replaceChildren(icon(a ? a.kind : 'fin'));
  $('hero-quand').textContent = a ? t('hero_alarm', when(a.at)) : last ? t('hero_last', when(last.at)) : t('hero_none');
  const title = a ? [label(a), place(a)].filter(Boolean).join(', ') : t(last ? 'calm' : 'waiting');
  if ($('hero-titre').textContent !== title) $('hero-titre').textContent = title;
  $('hero-texte').textContent = t(a ? (a.peer === 'Simulateur' ? 'hero_sim' : a.transport === 'Webhook' ? 'hero_hook' : 'hero_real') : last ? 'hero_listen' : 'hero_ready');
  $('hero-actions').replaceChildren(...(a ? [h('button', { class: 'btn main', type: 'button', onclick: act(async () => { await api('/api/handled', { id: a.id }); await load(); toast(t('done_toast')); }) }, t('done_button')),
    h('button', { class: 'btn', type: 'button', onclick: act(() => show(a.id)) }, t('see_frame'))]
    : last ? [h('a', { class: 'btn', href: '#journal' }, t('open_journal'))] : [h('a', { class: 'btn main', href: '#essais' }, t('try'))]));
  const got = state.signals.filter((s) => s.count).length;
  $('t-signaux').textContent = got ? t('signals', got, state.signals.length) : t('signals_none');
  $('signaux').replaceChildren(...state.signals.map((s) => h('li', { class: (s.count ? 'on ' : '') + (['intrusion', 'sabotage', 'panique', 'incendie', 'fuite', 'monoxyde'].includes(s.kind) ? 'alarme' : '') },
    h('span', { class: 'tile' }, icon(s.kind)), h('strong', {}, label(s)), s.count ? t('got', number(s.count)) : t('never'))));
  $('protect').replaceChildren(...state.protect.map((s) => h('li', { class: (s.count ? 'on ' : '') + (s.alarm ? 'alarme' : '') },
    h('span', { class: 'tile' }, icon(s.kind)), h('strong', {}, label(s)), s.count ? t('got', number(s.count)) : t('never'))));
  const st = state.stats;
  $('chiffres').replaceChildren(...[[number(st.total), t('s_total')], [number(st.alarme), t('s_alarms')], [st.ms == null ? '–' : number(st.ms, 'millisecond'), t('s_ms')], [number(st.refus), t('s_refused')]].map(([v, l]) => h('div', {}, h('b', {}, String(v)), h('span', {}, l))));
  bars(); link(); trials(); hooks(); guards();
  if (document.documentElement.dataset.view === 'manuel') act(manual)();
}
function bars() {
  const top = Math.max(4, ...state.hours.map((x) => x.alarme + x.autre + x.refus)), focused = document.activeElement?.parentElement === $('barres') ? [...$('barres').children].indexOf(document.activeElement) : -1;
  const text = (x) => t('bar', clock(x.at), x.alarme, x.autre, x.refus);
  const pick = (i) => { picked = i; [...$('barres').children].forEach((b, n) => b.setAttribute('aria-pressed', n === i)); $('heure').textContent = text(state.hours[i]); };
  $('barres').replaceChildren(...state.hours.map((x, i) => {
    const b = h('button', { type: 'button', 'aria-label': text(x), tabindex: i === picked ? 0 : -1, onclick: () => pick(i), onmouseenter: () => pick(i), onfocus: () => pick(i),
      onkeydown: (e) => { const to = { ArrowLeft: i - 1, ArrowRight: i + 1, Home: 0, End: 23 }[e.key]; if (to >= 0 && to < 24) { e.preventDefault(); $('barres').children[to].focus(); } } });
    for (const k of ['refus', 'autre', 'alarme']) if (x[k]) { const s = h('i', { class: k }); s.style.height = x[k] / top * 180 + 'px'; b.append(s); }
    return b;
  }));
  pick(picked); if (focused >= 0) $('barres').children[focused].focus();
  $('axe').replaceChildren(...[0, 6, 12, 18, 23].map((i) => h('span', {}, clock(state.hours[i].at))));
}

/* Journal */
const FILTERS = ['', 'alarme', 'autre', 'refus', 'protect'];
const filters = () => $('filtres').replaceChildren(...FILTERS.map((k) => h('button', { type: 'button', 'aria-pressed': k === filter, onclick: act(async (e) => {
  filter = k; for (const b of $('filtres').children) b.setAttribute('aria-pressed', b === e.currentTarget); open = null; await journal();
}) }, t('f.' + (k || 'all')))));
// Le journal garde des codes : la recherche envoie ceux dont le nom traduit correspond.
function params() {
  const p = new URLSearchParams({ filter, q: query, lang }), low = query.toLocaleLowerCase(locale);
  if (low) p.set('kinds', Object.keys(texts).filter((k) => /^[ka]\./.test(k) && texts[k].toLocaleLowerCase(locale).includes(low)).map((k) => k.slice(2)).join(','));
  return p;
}
let journalTurn = 0;
async function journal(more, auto) {
  const p = params(), turn = ++journalTurn; if (more && rows.length) p.set('before', rows[rows.length - 1].id);
  const data = await api('/api/journal?' + p, null, auto);
  if (turn !== journalTurn) return;
  // Une mise à jour en direct garde les lignes anciennes déjà affichées.
  const oldest = data.rows.length ? data.rows[data.rows.length - 1].id : 0;
  const kept = auto && data.more ? rows.filter((r) => r.id < oldest) : [];
  rows = more ? rows.concat(data.rows) : data.rows.concat(kept);
  if (!kept.length) $('suite').hidden = !data.more;
  lines();
}
function lines() {
  const active = document.activeElement?.closest?.('.line')?.dataset.id;
  $('lignes').replaceChildren(...rows.flatMap((r) => {
    const on = open === r.id, toggle = () => { if (String(getSelection())) return; open = on ? null : r.id; lines(); };
    const line = h('tr', { class: 'line' + (on ? ' open' : ''), 'data-id': r.id, onclick: toggle },
      h('td', {}, h('time', { datetime: new Date(r.at * 1000).toISOString() }, stamp(r.at))),
      h('td', {}, h('button', { class: 'event', type: 'button', 'aria-expanded': on }, h('span', { class: 'pic ' + r.category }, icon(r.kind)), h('span', {}, h('b', {}, label(r)), place(r) && h('small', {}, place(r))))),
      h('td', {}, h('span', { class: 'state ' + (r.category === 'refus' ? 'refus' : r.verdict === 'info' ? 'info' : '') }, t('o.' + r.verdict) + (r.reason === 'doublon' ? ', ' + t('w.doublon') : ''))),
      h('td', {}, r.account || '–'), h('td', {}, source(r.peer)), h('td', { class: 'mono', dir: 'ltr' }, r.raw || '–'));
    return on ? [line, detail(r)] : [line];
  }));
  if (active) $('lignes').querySelector('.line[data-id="' + active + '"] button')?.focus({ preventScroll: true });
  $('vide').hidden = rows.length > 0;
  $('vide').textContent = t(query || filter ? 'empty_filter' : 'empty');
}
function detail(r) {
  const m = /^(.{4})(.{4})("\*?[A-Z0-9-]+")(\d{4})((?:R[0-9A-F]+)?L[0-9A-F]+)(#[0-9A-F]+)?(\[.*?)(_[\d:]{8},[\d-]{10})?$/is.exec(r.raw || ''), dl = h('dl', { class: 'parts' });
  const add = (name, text, i) => { if (text) dl.append(h('div', {}, h('dt', {}, i != null && h('span', { class: 'key p' + i }), name), h('dd', {}, text))); };
  const box = h('td', { colspan: 6 });
  if (m) {
    box.append(h('p', { class: 'mono frame', dir: 'ltr' }, m.slice(1).map((t, i) => t && h('span', { class: 'p' + i }, t))));
    add(t('d.check'), t(/^crc/.test(r.reason) ? 'crc_bad' : /^longueur/.test(r.reason) ? 'crc_none' : 'crc_ok'), 0);
    add(t('d.length'), number(parseInt(m[2], 16), 'byte'), 1);
    add(t('d.format'), m[3].replace(/["*]/g, '') + ', ' + t(m[3].includes('*') ? 'aes' : 'clear'), 2);
    add(t('d.sequence'), m[4], 3); add(t('d.receiver'), m[5], 4); add(t('c.account'), m[6], 5);
    add(t('c.event'), (r.events || []).map((e) => [e.qualifier + e.code, e.zone && t('zone', e.zone), e.text].filter(Boolean).join(', ')).join(' ; ') || t('unread'), 6);
    add(t('d.time'), r.sent ? new Date(r.sent).toLocaleString(locale) : t(m[8] ? 'unread' : 'absent'), 7);
  } else if (r.raw) box.append(h('p', { class: 'mono frame', dir: 'ltr' }, r.raw));
  if (r.encrypted) add(t('d.data'), r.data);
  if (r.transport === 'Webhook') {
    const all = (f) => [...new Set((r.events || []).map((e) => e[f]).filter(Boolean))].join(', ');
    add(t('d.rule'), all('text')); add(t('d.trigger'), all('code')); add(t('d.device'), all('zone'));
  }
  add(t('d.reason'), r.reason && reason(r)); add(t('d.reply'), r.raw && r.transport !== 'Webhook' && (r.reply || t('none'))); add(t('d.ms'), r.ms != null && number(r.ms, 'millisecond'));
  add(t('d.gaps'), (r.checks || []).filter((c) => !c[1]).map((c) => gap(c[0], c[2])).join(' ; '));
  add(t('d.repeat'), r.repeat && t('repeat', r.repeat.times, number(r.repeat.gap, 'second')));
  add(t('d.arrival'), t('arrival', r.transport === 'Essai' ? t('sim_transport') : r.transport, source(r.peer)));
  box.append(dl); return h('tr', { class: 'detail' }, box);
}
async function show(id) {
  filter = ''; query = ''; $('recherche').value = ''; open = id;
  [...$('filtres').children].forEach((b, i) => b.setAttribute('aria-pressed', i === 0));
  await journal(); location.hash = 'journal';
}
let typing;
$('recherche').addEventListener('input', (e) => { clearTimeout(typing); typing = setTimeout(act(async () => { query = $('recherche').value.trim(); open = null; await journal(); }), 250); });
$('suite').addEventListener('click', act(() => journal(true)));
$('exporter').addEventListener('click', () => { location.assign('/api/export.csv?' + params()); });
$('verifier').addEventListener('click', act(async () => { const r = await api('/api/verify'); toast(r.ok ? t('seal_ok') : t('seal_bad', r.row)); }));

/* Manuel : un texte par langue. « # » titre, « 1. » étape, « = terme | sens », « > » code, sinon paragraphe. */
const CHAPTERS = ['accueil', 'liaison', 'fin', 'reseau', 'accueil', 'journal', 'zone', 'test', 'essais', 'norme', 'console', 'personne', 'securite', 'panique', 'manuel'];
let manualLang = '';
// [[clé]] reprend le nom exact d'un bouton ou d'une page de l'interface.
const rich = (text) => text.replace('{0}', state.port).replace('{1}', state.security.accounts[0].id).split(/\[\[(.+?)\]\]/).map((part, i) => i % 2 ? h(VIEWS.includes(part.slice(2)) ? 'a' : 'b', VIEWS.includes(part.slice(2)) ? { href: '#' + part.slice(2) } : {}, t(part)) : part);
async function manual() {
  const wanted = lang; if (manualLang === wanted) return;
  const r = await fetch('/manual/' + wanted + '.txt'); if (!r.ok) throw new Error(t('offline'));
  const lines = (await r.text()).trim().split('\n'); if (wanted !== lang) return;
  const cards = [], links = []; let card, list;
  const into = (tag, props) => { if (list?.localName !== tag) { list = h(tag, props); card.append(list); } return list; };
  for (const line of lines) {
    const [, mark, text] = /^(# |1\. |= |> )?(.*)$/.exec(line);
    if (mark === '# ') {
      const title = h('h2', { tabindex: -1 }, text); card = h('section', { class: 'glass card' }, h('div', { class: 'chapter' }, h('span', { class: 'pic' }, icon(CHAPTERS[cards.length])), title)); list = null; cards.push(card);
      const target = card; links.push(h('button', { type: 'button', onclick: () => { target.scrollIntoView({ behavior: matchMedia('(prefers-reduced-motion:reduce)').matches ? 'auto' : 'smooth' }); title.focus({ preventScroll: true }); } }, text));
    } else if (mark === '1. ') into('ol').append(h('li', {}, rich(text)));
    else if (mark === '= ') { const cut = text.indexOf(' | '); into('dl', { class: 'terms' }).append(h('div', {}, h('dt', {}, rich(text.slice(0, cut))), h('dd', {}, rich(text.slice(cut + 3))))); }
    else { list = null; card.append(mark ? h('p', { class: 'mono sample', dir: 'ltr' }, text) : h('p', {}, rich(text))); }
  }
  $('sommaire').replaceChildren(...links); $('notice').replaceChildren(...cards); manualLang = wanted;
}

/* Essais */
const MODES = ['auto', 'nak', 'duh', 'silence', 'lent'];
const setMode = act(async (mode) => { try { await api('/api/mode', { mode }); } finally { await load(); } });
const modes = () => $('modes').replaceChildren(...MODES.map((k) => h('label', {}, h('input', { type: 'radio', name: 'mode', value: k, onchange: () => setMode(k) }), h('span', {}, h('b', {}, t('m.' + k)), h('small', {}, t('h.' + k))))));
const SIMS = ['intrusion', 'fin', 'armement', 'desarmement', 'sabotage', 'batterie', 'test', 'panique', 'incendie', 'fuite', 'monoxyde', 'panne', 'crc', 'horloge', 'compte'];
const sims = () => $('simuler').replaceChildren(...SIMS.map((kind) => [kind, t((has('k.' + kind) ? 'k.' : 's.') + kind)]).map(([kind, name]) => h('button', { class: 'btn', type: 'button', onclick: act(async () => { await api('/api/simulate', { kind, lang }); toast(t('sim_sent', name)); }) }, name)));
const hooks = () => $('simuler-protect').replaceChildren(...state.protect.map(({ kind }) => h('button', { class: 'btn', type: 'button', onclick: act(async () => { await api('/api/simulate', { kind, lang, protect: true }); toast(t('sim_sent', t('k.' + kind))); }) }, t('k.' + kind))));
function build() {
  $('nav').replaceChildren(...VIEWS.map((k) => h('a', { href: '#' + k }, icon(k), t('v.' + k)))); filters(); modes(); sims();
}
$('chrono').addEventListener('click', act(async () => { await api('/api/chrono', { run: !state.chrono }); await load(); }));
function tick() {
  if (!state) return;
  const s = state.chrono ? Math.max(0, Math.floor(Date.now() / 1000 + skew - state.chrono)) : 0;
  $('temps').textContent = String(Math.floor(s / 60)).padStart(2, '0') + ':' + String(s % 60).padStart(2, '0');
}
setInterval(tick, 500);
function trials() {
  $('chrono').textContent = t(state.chrono ? 'cancel' : 'chrono_start'); tick();
  for (const i of $('modes').querySelectorAll('input')) i.checked = i.value === state.mode;
  $('bandeau').hidden = state.mode === 'auto';
  if (state.mode !== 'auto') $('bandeau').replaceChildren(h('span', {}, t('banner', t('m.' + state.mode), number(Math.ceil(state.mode_left / 60), 'minute'))), h('button', { class: 'btn', type: 'button', onclick: () => setMode('auto') }, t('back_normal')));
  const max = Math.max(1, ...state.chronos.map((c) => c.seconds));
  $('delais').replaceChildren(...(state.chronos.length ? state.chronos.map((c) => h('div', { class: 'delay' }, h('span', {}, c.label || t('k.intrusion')), h('b', {}, number(c.seconds, 'second')), h('progress', { max, value: c.seconds, 'aria-label': c.label })))
    : [h('p', { class: 'sub' }, t('delays_none'))]));
}

/* Norme */
async function norm(auto) {
  const c = await api('/api/conformity', null, auto), gaps = c.rules.filter((r) => r.bad).length;
  $('t-bilan').textContent = !c.frames ? t('norm_none') : gaps ? t('norm_bad', number(gaps), number(c.frames)) : t('norm_ok', number(c.frames));
  $('regles').replaceChildren(...c.rules.map((r) => h('li', {}, h('span', {}, t('r.' + r.rule)),
    h('span', { class: 'state ' + (r.bad ? 'refus' : r.good ? '' : 'info') }, r.bad ? t('rule_bad', number(r.bad), number(r.good + r.bad)) : r.good ? t('rule_ok', number(r.good)) : t('rule_new')),
    h('small', {}, t(r.read ? 'section' : 'from_lib', r.section)),
    r.examples.map((e) => h('button', { type: 'button', onclick: act(() => show(e.id)) }, when(e.at) + ' · ' + gap(r.rule, e.detail))))));
  $('renvois').replaceChildren(...(c.repeats.length ? c.repeats.map((r) => h('li', {}, h('span', {}, t('repeat', r.times, number(r.gap, 'second'))), h('span', { class: 'state info' }, when(r.at)), h('small', {}, t('reply_was', t('m.' + (r.mode || 'auto')))))) : [h('li', {}, t('repeats_none'))]));
}

/* Sécurité */
const keys = {};  // clés affichées, oubliées au rechargement de la page
function hookRow() {
  if (keys.hook) return h('div', { class: 'secret' }, h('code', { dir: 'ltr' }, keys.hook));
  return h('button', { type: 'button', class: 'btn', onclick: act(async () => { keys.hook = (await api('/api/hook')).token; guards(); }) }, t('x.hook_show'));
}
function keyRow(id) {
  if (keys[id]) return h('div', { class: 'secret' }, h('code', { dir: 'ltr' }, keys[id]), h('p', { class: 'sub' }, t('x.key_use')));
  return h('button', { type: 'button', class: 'btn', onclick: act(async () => { keys[id] = (await api('/api/key?account=' + id)).key; guards(); }) }, t('x.key_show', id));
}
function guards() {
  const { allow, accounts, open } = state.security, clear = accounts.filter((a) => !a.strict), net = state.internet;
  $('gardes').replaceChildren(...[
    ['cle', 'x.login', t('x.login')],
    ['liaison', 'x.net', !net ? t('x.net_off') : net.address ? t('x.net_on', net.port, net.address) : t('x.net_wait', net.port)],
    ['personne', 'x.hook', t('x.hook', location.origin + '/api/protect')],
    ['reseau', 'x.addr', open ? t('x.addr_open') : allow.length ? t('x.addr', allow.join(', ')) : t('x.addr_none')],
    ['armement', 'x.enc', [...accounts.map((a) => t('x.enc_acc', a.id, a.key ? t(a.strict ? 'x.enc_must' : 'x.enc_may', a.key) : t('x.enc_no'))), clear.length ? t('x.enc_clear') : ''].join(' ')],
    ['essais', 'x.old', t('x.old')],
    ['sceau', 'x.seal', t('x.seal')]
  ].map(([i, title, text]) => h('section', { class: 'glass card' }, h('span', { class: 'pic' }, icon(i)), h('div', {}, h('h2', {}, t(title + '_t')), h('p', { class: 'sub' }, text), i === 'personne' && hookRow(), i === 'armement' && accounts.filter((a) => a.generated).map((a) => keyRow(a.id))))));
}

/* Données et direct */
async function load(auto) { state = await api('/api/state', null, auto); skew = state.now - Date.now() / 1000; draw(); }
function refresh() {
  clearTimeout(reloadTimer);
  reloadTimer = setTimeout(async () => { try { await Promise.all([load(true), journal(false, true), document.documentElement.dataset.view === 'norme' && norm(true)]); } catch (e) { /* la prochaine mise à jour réessaiera */ } }, 150);
}
async function enter() {
  await Promise.all([load(), journal()]);
  $('porte').hidden = true; $('app').hidden = false; route(true);
  if (stream) stream.close();
  stream = new EventSource('/api/stream');
  stream.onopen = () => { if (!online) refresh(); online = true; link(); };
  stream.onmessage = refresh;
  stream.onerror = () => { online = false; link(); api('/api/session').then((s) => { if (!s.connected) gate(s.setup, 'e.session'); else if (stream && stream.readyState === 2) enter().catch(() => {}); }).catch(() => {}); };
}
setInterval(() => { if (state && !document.hidden) refresh(); }, 60000);
(async function start() {
  try { await speak(preferred()); } catch (e) { texts = await fetch('/i18n/en.json').then((r) => r.json()).catch(() => ({})); build(); }
  try { const s = await api('/api/session'); if (s.connected) await enter(); else gate(s.setup); } catch (e) { gate(false, 'offline'); }
})();
