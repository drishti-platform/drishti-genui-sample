// Copyright (c) 2026 Ashutosh Sinha. Proprietary. All rights reserved.
//
// The raw views of an answer, as Drishti's screens have them: the Sutra as written and expanded, the ViewModel the renderer draws, every dataset behind
// the screen (columns, types, the filters applied, JSON and CSV download) and a menu on each panel (Show Sutra, Show data). The datasets are read from
// the backend again through the same Data Protocol client and the same query the screen's plan made, so the figures are the ones the backend computed.
// Every string is put in the page with textContent.

const el = (tag, cls, text) => { const e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; };

const anatomies = new Map();
/** The raw views' server side: the Sutra as written and expanded, the data entries, each panel's piece (GET /b/<id>/anatomy). */
export function anatomy(boardId, version) {
  const key = `${boardId}@${version}`;
  if (!anatomies.has(key)) anatomies.set(key, fetch(`/b/${encodeURIComponent(boardId)}/anatomy`).then((r) => r.json()));
  return anatomies.get(key);
}

/** A plan filter (the Data Protocol's expression tree) as readable text. */
export function filterText(f) {
  if (!f) return 'none';
  if (f.col) return f.col;
  if ('lit' in f) return typeof f.lit === 'string' ? `'${f.lit}'` : String(f.lit);
  const a = (f.args || []).map(filterText);
  if (f.op === '&&' || f.op === '||') return a.map((x) => (x.includes(' ') ? `(${x})` : x)).join(` ${f.op} `);
  if (a.length === 2) return `${a[0]} ${f.op} ${a[1]}`;
  return `${f.op}(${a.join(', ')})`;
}

/** Every table the screen's plan reads: {entry, table, readers, filter, reads, columns: [{name, type}], rows}. All columns of the table, the plan's filter. */
export async function datasets(view) {
  const s = view.screen, c = view.client;
  if (!s || !s.plan || !c) return [];
  const out = [];
  for (const t of s.plan.tables) {
    const schema = await c.schema(t.name);
    const query = Object.assign({}, t.query || {});
    const reads = query.columns || null;
    delete query.columns;
    const { rows } = await c.read(t.name, query, schema);
    out.push({ entry: t.entry, table: t.name, title: schema.title || t.name, readers: t.readers || [], filter: filterText(query.filter), reads,
      columns: (schema.columns || []).map((x) => ({ name: x.name, type: x.type })), rows });
  }
  return out;
}

const csvCell = (v) => { const t = v == null ? '' : typeof v === 'object' ? JSON.stringify(v) : String(v); return /[",\n\r]/.test(t) ? `"${t.replace(/"/g, '""')}"` : t; };
export const toCsv = (columns, rows) => [columns.map((c) => csvCell(c.name)).join(','), ...rows.map((r) => columns.map((c) => csvCell(r[c.name])).join(','))].join('\r\n') + '\r\n';
export const toJson = (set) => JSON.stringify({ table: set.table, entry: set.entry, filter: set.filter, columns: set.columns, rows: set.rows }, null, 1);

export function download(name, mime, text) {
  const a = el('a'); a.href = URL.createObjectURL(new Blob([text], { type: mime })); a.download = name;
  document.body.appendChild(a); a.click(); a.remove(); setTimeout(() => URL.revokeObjectURL(a.href), 2000);
}

/** The filter values in force: every control of the Sutra with the value the reader set, else its starting one. */
export function controlValues(anat, view) {
  const set = view.controls || {};
  return (anat.controls || []).map((c) => ({ id: c.id, label: c.label || c.id, value: set[c.id] != null ? set[c.id] : c.default != null ? c.default : '(none)' }));
}

function table(set, limit) {
  const t = el('table', 'raw-tab'), head = el('tr');
  for (const c of set.columns) { const th = el('th', set.reads && set.reads.includes(c.name) ? 'read' : null, c.name); th.appendChild(el('span', 'raw-type', c.type)); head.appendChild(th); }
  const thead = el('thead'); thead.appendChild(head); t.appendChild(thead);
  const tb = el('tbody');
  for (const r of set.rows.slice(0, limit)) { const tr = el('tr'); for (const c of set.columns) tr.appendChild(el('td', c.type === 'number' ? 'r-num' : null, r[c.name] == null ? '' : typeof r[c.name] === 'object' ? JSON.stringify(r[c.name]) : String(r[c.name]))); tb.appendChild(tr); }
  t.appendChild(tb);
  return t;
}

/** The sets as tables with their columns, types, filter and downloads, in `into`. */
export function renderSets(into, sets, controls, limit = 200) {
  into.replaceChildren();
  if (controls && controls.length) {
    const d = el('div', 'raw-ctl'); d.appendChild(el('strong', null, 'Filters applied: '));
    d.appendChild(el('span', 'raw-ctl-list', controls.map((c) => `${c.label} = ${c.value}`).join(' · ')));
    into.appendChild(d);
  }
  if (!sets.length) into.appendChild(el('p', 'muted', 'No table data: this screen has none behind it.'));
  for (const s of sets) {
    const sec = el('section', 'raw-set'); sec.dataset.table = s.table;
    const h = el('div', 'raw-set-h');
    h.appendChild(el('h4', null, `${s.entry} · ${s.table}`));
    h.appendChild(el('span', 'muted', `${s.rows.length} rows, ${s.columns.length} columns`));
    const bj = el('button', 'btn raw-dl', 'JSON'); bj.type = 'button'; bj.dataset.download = 'json'; bj.addEventListener('click', () => download(`${s.table}.json`, 'application/json', toJson(s)));
    const bc = el('button', 'btn raw-dl', 'CSV'); bc.type = 'button'; bc.dataset.download = 'csv'; bc.addEventListener('click', () => download(`${s.table}.csv`, 'text/csv', toCsv(s.columns, s.rows)));
    h.append(bj, bc); sec.appendChild(h);
    sec.appendChild(el('p', 'muted raw-filter', `Filter: ${s.filter}` + (s.reads ? ` · the screen reads: ${s.reads.join(', ')}` : '')));
    const wrap = el('div', 'raw-wrap'); wrap.appendChild(table(s, limit)); sec.appendChild(wrap);
    if (s.rows.length > limit) sec.appendChild(el('p', 'muted', `The first ${limit} rows are shown; the downloads hold all ${s.rows.length}.`));
    into.appendChild(sec);
  }
}

// ---- the dialog and the per-panel menu --------------------------------------------------------------------------------------------------------------------------------
export function openDialog(title, build) {
  const d = document.getElementById('raw-dialog'); document.getElementById('raw-title').textContent = title;
  const body = document.getElementById('raw-body'); body.replaceChildren(); build(body);
  if (!d.open) d.showModal();
}

const STYLE = `.gx-pm{margin-left:auto;background:none;border:1px solid transparent;color:inherit;border-radius:6px;cursor:pointer;font:inherit;line-height:1;padding:.1rem .45rem}
.gx-pm:hover,.gx-pm:focus-visible{border-color:currentColor}.dv-panel-h{display:flex;align-items:center}`;

let menu = null;
function closeMenu() { if (menu) { menu.remove(); menu = null; } }
document.addEventListener('click', (e) => { if (menu && !menu.contains(e.target) && !(e.target.closest && e.target.closest('.gx-pm'))) closeMenu(); });
document.addEventListener('keydown', (e) => { if (e.key === 'Escape') closeMenu(); });

/** Puts the menu on every panel the painter draws (and on the ones it draws later). `ctx`: {view, board: () => {id, version}}. */
export function installPanelMenu(ctx) {
  const view = ctx.view;
  const attach = () => {
    const sr = view.painter && view.painter.shadowRoot;
    if (!sr) return false;
    if (!sr.querySelector('style[data-gx]')) { const st = el('style', null, STYLE); st.dataset.gx = '1'; sr.appendChild(st); }
    for (const sec of sr.querySelectorAll('section.dv-panel[data-panel]')) {
      const h = sec.querySelector(':scope > header.dv-panel-h');
      if (!h || h.querySelector('.gx-pm')) continue;
      const b = el('button', 'gx-pm', '⋮'); b.type = 'button'; b.setAttribute('aria-haspopup', 'menu'); b.dataset.panel = sec.dataset.panel;
      b.setAttribute('aria-label', `Panel menu: ${sec.dataset.panel}`);
      b.addEventListener('click', (ev) => { ev.stopPropagation(); open(b, sec); });
      h.appendChild(b);
    }
    return true;
  };
  const open = (btn, sec) => {
    closeMenu();
    menu = el('div', 'gx-pmenu'); menu.setAttribute('role', 'menu'); menu.dataset.panel = sec.dataset.panel;
    const item = (label, act) => { const i = el('button', 'gx-pmi', label); i.type = 'button'; i.setAttribute('role', 'menuitem'); i.dataset.act = label.toLowerCase().replace(/ /g, '-'); i.addEventListener('click', () => { closeMenu(); act(); }); return i; };
    menu.append(item('Show Sutra', () => showSutra(ctx, sec)), item('Show data', () => showData(ctx, sec)));
    const r = btn.getBoundingClientRect();
    menu.style.top = `${r.bottom + window.scrollY + 2}px`; menu.style.left = `${Math.max(8, r.right + window.scrollX - 150)}px`;
    document.body.appendChild(menu); menu.querySelector('button').focus();
  };
  let queued = false;
  const again = () => { if (queued) return; queued = true; requestAnimationFrame(() => { queued = false; attach(); }); };
  const watch = () => {
    const sr = view.painter && view.painter.shadowRoot;
    if (!sr) return;
    if (view._gxObserved === sr) { again(); return; }
    view._gxObserved = sr;
    new MutationObserver(again).observe(sr, { childList: true, subtree: true });
    again();
  };
  view.addEventListener('rachana-view:ready', () => setTimeout(watch, 0));
  view.addEventListener('rachana-view:change', () => again());
  if (view.painter) watch();
}

async function showSutra(ctx, sec) {
  const id = sec.dataset.panel, b = ctx.board(), a = await anatomy(b.id, b.version), p = a.panels[id];
  openDialog(`Sutra of panel '${id}'`, (body) => {
    if (!p) { body.appendChild(el('p', 'muted', 'This panel is not written in the Sutra by itself (the compiler made it).')); return; }
    body.appendChild(el('h4', null, p.used ? `As written: a use of ${p.used}` : 'As written'));
    const w = el('pre', 'src'); w.textContent = p.written; w.dataset.part = 'written'; body.appendChild(w);
    body.appendChild(el('h4', null, 'Expanded: this panel, after the fragment is written out'));
    const x = el('pre', 'src'); x.textContent = p.expanded; x.dataset.part = 'expanded'; body.appendChild(x);
  });
}

async function showData(ctx, sec) {
  const id = sec.dataset.panel, view = ctx.view, b = ctx.board();
  const chain = [id];                                              // the panel and the panels around it: a table read by a tab group is read by the group
  for (let n = sec.parentElement; n; n = n.parentElement || (n.getRootNode && n.getRootNode().host)) { if (n.dataset && n.dataset.panel) chain.push(n.dataset.panel); }
  const [a, all] = await Promise.all([anatomy(b.id, b.version), datasets(view)]);
  const mine = all.filter((s) => s.readers.some((r) => chain.includes(r)));
  openDialog(`Data of panel '${id}'`, (body) => {
    if (!mine.length) { body.appendChild(el('p', 'muted', 'This panel reads no table: its figures are written in the Sutra.')); return; }
    const box = el('div', 'raw-sets'); body.appendChild(box); renderSets(box, mine, controlValues(a, view));
  });
}
