// Copyright (c) 2026 Ashutosh Sinha. Proprietary. All rights reserved.
//
// The page: a question box with suggestions, the example ladder, the painted answer (<rachana-view> over a board), the Sutra and the agent
// trace. Plain JavaScript, no build step, no inline script, no eval, nothing from outside this server. Every string from the server is put
// in the page with textContent. The page computes no figure: the backend answers every table (and every filter change).
import { mountBoard } from '/static/board.js';
import { startCompileAgent } from '/static/compile-agent.js';
import { createActivity } from '/static/activity.js';
import { createStage } from '/static/stream.js';
import { anatomy, datasets, renderSets, controlValues, installPanelMenu, download } from '/static/raw.js';

const $ = (id) => document.getElementById(id);
const el = (tag, cls, text) => { const e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; };
const store = { get: (k) => { try { return localStorage.getItem(k); } catch (e) { return null; } }, set: (k, v) => { try { localStorage.setItem(k, v); } catch (e) { /* private mode */ } } };
const session = (() => { let s = store.get('genui-session'); if (!s) { s = Math.random().toString(36).slice(2) + Date.now().toString(36); store.set('genui-session', s); } return s; })();

const stage = createStage($('stage'), (words) => { $('problem').textContent = words; $('problem').hidden = false; });
const activity = createActivity($('activity'), { screen: (ops) => stage.apply(ops) });
let awaiting = false;    // an answer is being drawn by the stream: the settled screen waits, hidden but laid out, until `done`
let mounted = null;      // {id, close}
let examples = [];
let last = null;

function toast(text, tone) {
  const t = el('div', 'gtoast', text); if (tone) t.dataset.tone = tone;
  $('toasts').appendChild(t); setTimeout(() => t.remove(), 4500);
}

// ---- settings (the theme is Drishti Elements': Drishti.theme) -----------------------------------------------------------------------------------------------------------

async function loadConfig() {
  const c = await (await fetch('/api/config')).json();
  document.title = c.product;
  $('asof').textContent = `as of ${c.as_of}`;
  showCompiler(c.compiler);
}

function showCompiler(c) {
  $('compiler-chip').textContent = `compiler: ${c.effective}${c.requested !== c.effective ? ` (asked ${c.requested})` : ''}`;
  $('compiler-chip').dataset.mode = c.effective;
  for (const r of document.querySelectorAll('input[name=cs]')) r.checked = r.value === c.requested;
  const bits = [`In use: ${c.effective}.`, c.v8_available ? 'mini-racer is installed.' : 'mini-racer is not installed.', `${c.browser_pages} page(s) can compile.`];
  if (c.note) bits.push(c.note);
  $('cs-status').textContent = bits.join(' ');
}

async function refreshActions() {
  const a = (await (await fetch('/api/actions')).json()).actions;
  const ul = $('actions'); ul.replaceChildren();
  if (!a.length) { ul.appendChild(el('li', 'muted', 'none yet')); return; }
  for (const x of a.slice(-8).reverse()) ul.appendChild(el('li', null, `${x.at} ${x.action} ${JSON.stringify(x.detail.effect || {})}`));
}

$('compiler-chip').addEventListener('click', () => { refreshActions(); $('settings').showModal(); });
for (const r of document.querySelectorAll('input[name=cs]')) {
  r.addEventListener('change', async () => {
    const res = await fetch('/api/compiler', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ server: r.value }) });
    const c = await res.json();
    if (c.error) toast(c.error, 'bad'); else { showCompiler(c); toast(`check_sutra now compiles with: ${c.effective}`, 'ok'); }
  });
}

// ---- the ladder -----------------------------------------------------------------------------------------------------------------------
function renderLadder() {
  const ol = $('ladder'); ol.replaceChildren();
  examples.forEach((x, i) => {
    const li = el('li', 'card'); li.dataset.level = String(x.level);
    const b = el('button', 'card-btn'); b.type = 'button'; b.dataset.example = x.id;
    const head = el('div', 'card-head');
    head.append(el('span', 'num', String(i + 1)), el('span', 'badge', x.bonus ? `Level ${x.level} · bonus` : `Level ${x.level}`), el('span', 'badge badge-v', `Rachana ${x.version}`));
    b.append(head, el('div', 'card-q', x.question), el('div', 'card-s muted', `${x.title}: ${x.shows}`));
    b.addEventListener('click', () => ask(x.question, x.id));
    li.appendChild(b); ol.appendChild(li);
  });
  const sg = $('suggest'); sg.replaceChildren();
  for (const x of examples.filter((e) => !e.bonus).slice(0, 4)) sg.appendChild(chip(x.question, () => ask(x.question, x.id)));
}

function chip(text, fn) { const b = el('button', 'chip chip-btn', text); b.type = 'button'; b.addEventListener('click', fn); return b; }

// ---- asking --------------------------------------------------------------------------------------------------------------------------------
async function ask(question, example) {
  $('q').value = question;
  $('busy').hidden = false; $('ask-btn').disabled = true;
  const askId = Math.random().toString(36).slice(2, 12) + Date.now().toString(36);        // names this question's activity stream
  stage.destroy(); awaiting = true; $('view').classList.add('settling'); $('problem').hidden = true;
  $('start').hidden = true; $('result').hidden = false; showTab('answer'); $('r-title').textContent = 'Working\u2026'; $('r-summary').textContent = '';
  activity.begin(askId);
  try {
    const res = await fetch('/api/ask', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ question, session, example: example || null, ask_id: askId }) });
    const out = await res.json();
    last = out;
    renderResult(out);
  } catch (e) {
    toast(`Could not ask: ${e}`, 'bad');
    stage.apply([{ op: 'error', message: `Could not ask: ${e}` }, { op: 'done' }], 'Answer'); awaiting = false; $('view').classList.remove('settling');
  } finally { $('busy').hidden = true; $('ask-btn').disabled = false; }
}

const TABS = ['answer', 'sutra', 'expanded', 'viewmodel', 'data', 'trace'];
function showTab(name) {
  for (const t of TABS) { $('pane-' + t).hidden = t !== name; $('tab-' + t).setAttribute('aria-selected', String(t === name)); }
  if (name === 'expanded') renderExpanded().catch((e) => toast(`Could not show the expanded Sutra: ${e}`, 'bad'));
  else if (name === 'viewmodel') renderViewModel();
  else if (name === 'data') renderData().catch((e) => toast(`Could not read the data: ${e}`, 'bad'));
}
for (const t of TABS) $('tab-' + t).addEventListener('click', () => showTab(t));

// the raw views: what the screen is written as, what it is compiled to and what it reads
const current = () => (last && last.board ? { id: last.board.id, version: mounted && mounted.version ? mounted.version() : last.board.version } : null);
async function renderExpanded() {
  const b = current(); if (!b) return;
  const a = await anatomy(b.id, last.board.version);
  $('expanded-src').textContent = a.expanded;
  $('expanded-meta').textContent = a.error ? `Could not expand: ${a.error}` : `${a.used.length} fragment use(s) written out: ${[...new Set(a.used)].join(', ') || 'none'}`;
}
function renderViewModel() {
  const vm = $('view').painter && $('view').painter.viewModel;
  $('vm-src').textContent = vm ? JSON.stringify(vm, null, 1) : 'The screen has not been drawn yet.';
  $('vm-meta').textContent = vm ? `contract ${vm.contract || ''} · ${(vm.panels || []).length} panels` : '';
}
async function renderData() {
  const b = current(); if (!b) return;
  const box = $('data-sets'); box.replaceChildren(el('p', 'muted', 'Reading the tables...'));
  const [a, sets] = await Promise.all([anatomy(b.id, last.board.version), datasets($('view'))]);
  renderSets(box, sets, controlValues(a, $('view')));
}
$('copy-expanded').addEventListener('click', async () => { try { await navigator.clipboard.writeText($('expanded-src').textContent); toast('Expanded Sutra copied', 'ok'); } catch (e) { toast('Copy is not allowed here; select the text instead', 'warn'); } });
$('copy-vm').addEventListener('click', async () => { try { await navigator.clipboard.writeText($('vm-src').textContent); toast('ViewModel copied', 'ok'); } catch (e) { toast('Copy is not allowed here; select the text instead', 'warn'); } });
$('dl-vm').addEventListener('click', () => download('viewmodel.json', 'application/json', $('vm-src').textContent));

function renderResult(out) {
  $('start').hidden = true; $('result').hidden = false;
  renderTrace(out.trace || []);
  if (!out.ok) {
    $('r-title').textContent = 'The agent could not finish'; $('r-summary').textContent = out.error || ''; $('r-level').textContent = ''; $('r-state').textContent = '';
    $('r-open').hidden = true; $('refine').replaceChildren(); $('sutra-src').textContent = out.sutra || '';
    // the words of the failure are drawn in the stream's place once: the activity stream may bring them after this answer, and a done stream takes no more
    stage.apply(stage.errored() ? [{ op: 'done' }] : [{ op: 'error', message: out.error || 'The agent could not finish' }, { op: 'done' }], 'Answer');
    awaiting = false; $('view').classList.remove('settling'); showTab('trace'); return;
  }
  $('r-title').textContent = out.title; $('r-summary').textContent = out.summary;
  $('r-level').textContent = out.agent === 'live' ? `Live agent · Rachana ${out.rachana}` : out.level ? `Level ${out.level} · Rachana ${out.rachana}` : 'help';
  $('r-open').hidden = false; $('r-open').href = out.board.url;
  $('sutra-src').textContent = out.sutra;
  $('sutra-meta').textContent = `Rachana ${out.rachana} · ${out.fragments.length} fragments · tables: ${out.tables.join(', ')}`;
  const rf = $('refine'); rf.replaceChildren();
  if (out.refine && out.refine.length) { rf.appendChild(el('span', 'muted', 'Refine: ')); for (const r of out.refine) rf.appendChild(chip(r, () => ask(r))); rf.appendChild(chip('Reset filters', () => ask('Reset all filters'))); }
  $('problem').hidden = true;
  const view = $('view');
  if (!view.dataset.rawMenu) { view.dataset.rawMenu = '1'; installPanelMenu({ view, board: () => current() || { id: out.board.id, version: out.board.version } }); }
  if (mounted && mounted.id === out.board.id) { settle(); if (!$('pane-expanded').hidden || !$('pane-data').hidden || !$('pane-viewmodel').hidden) setTimeout(() => showTab(TABS.find((t) => !$('pane-' + t).hidden)), 1200); return; }           // the same board: its new version repaints in place over SSE
  if (mounted) mounted.close();
  view.controls = {};
  mounted = { id: out.board.id, ...mountBoard(view, out.board.id, {
    state: (s) => { $('r-state').textContent = s; $('r-state').dataset.state = s; },
    feed: (f) => { const c = $('r-feed'); c.hidden = !f; c.textContent = f ? f.text : ''; c.dataset.state = f ? f.state : ''; },
    board: () => { view.controls = {}; $('problem').hidden = true; },
    ready: () => settle(),
    error: (m) => { $('problem').textContent = m; $('problem').hidden = false; settle(); },
    notify: (e) => toast(String(e.text || e.message || e), e.tone),
    action: (d) => { toast(d.message, 'ok'); refreshActions(); },
  }) };
}

// ---- the screen stream: the server relays Rachana's frames (paint, skeleton, panel-add, ..., done) as the agent writes the screen; then the settled screen takes the place --------------------------
function settle() {
  awaiting = false;
  $('view').classList.remove('settling');
  if (stage.state() === 'idle') return;                                       // nothing was streamed (the stream is off, or the compiler cannot stream): the screen is already there
  if (stage.state() === 'streaming') stage.apply([{ op: 'done' }]);           // the agent stopped before end_ui: the places nobody filled go

  requestAnimationFrame(() => requestAnimationFrame(() => { if (!awaiting) stage.destroy(); }));
}

function renderTrace(steps) {
  const ol = $('trace'); ol.replaceChildren();
  const tools = steps.filter((s) => s.kind === 'tool').length;
  $('trace-count').textContent = String(tools);
  for (const s of steps) {
    const li = el('li', `step step-${s.kind}`);
    if (s.kind === 'say') { li.appendChild(el('p', 'say', s.text)); }
    else if (s.kind === 'compile') { li.appendChild(el('p', 'compile', s.text)); }
    else {
      const d = el('details', 'tool'); const sm = el('summary');
      sm.append(el('span', 'tn', s.tool), el('span', 'ts', ' ' + s.summary), el('span', 'tm muted', `  ${s.ms} ms`));
      d.appendChild(sm);
      if (s.why) d.appendChild(el('p', 'why muted', s.why));
      d.append(el('h4', null, 'JSON-RPC request'), pre(s.request), el('h4', null, 'Result (structuredContent)'), pre(s.response));
      li.appendChild(d);
    }
    ol.appendChild(li);
  }
}

function pre(obj) { const p = el('pre', 'json'); p.textContent = JSON.stringify(obj, null, 1); return p; }

$('ask-form').addEventListener('submit', (e) => { e.preventDefault(); const q = $('q').value.trim(); if (q) ask(q); });
$('back').addEventListener('click', () => { $('result').hidden = true; $('start').hidden = false; });

// ---- the top bar's menus: each item names its action (data-action) ---------------------------------------------------------------
document.addEventListener('click', (e) => {
  const a = e.target.closest('[data-action]');
  if (!a) return;
  e.preventDefault();
  const act = a.dataset.action;
  if (act === 'examples') { $('result').hidden = true; $('start').hidden = false; }
  else if (act === 'settings') { refreshActions(); $('settings').showModal(); }
  else if (act.startsWith('tab-') && !$('result').hidden) showTab(act.slice(4));
  else if (act.startsWith('tab-')) toast('Ask a question first: there is no answer to show yet.', 'warn');
});
$('copy').addEventListener('click', async () => {
  try { await navigator.clipboard.writeText($('sutra-src').textContent); toast('Sutra copied', 'ok'); } catch (e) { toast('Copy is not allowed here; select the text instead', 'warn'); }
});

startCompileAgent(() => fetch('/api/compiler').then((r) => r.json()).then(showCompiler));
loadConfig();
fetch('/api/examples').then((r) => r.json()).then((d) => {
  examples = d.examples; renderLadder();
  const qs = new URLSearchParams(location.search), ex = examples.find((x) => x.id === qs.get('example'));     // route links: /?example=<id> and /?q=<question>
  if (ex) ask(ex.question, ex.id); else if (qs.get('q')) ask(qs.get('q').slice(0, 500));
});
