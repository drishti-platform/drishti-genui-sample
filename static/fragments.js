// Copyright (c) 2026 Ashutosh Sinha. Proprietary. All rights reserved.
//
// The Fragment library page: the catalogue of every library the mock agent searches (GET /api/fragments), a filter, and for each fragment its
// doc block, its interface and a rendered example (a <rachana-view> over the library's example Sutra, mounted when it is opened). Every
// string from the server is put in the page with textContent.
import '/vendor/rachana/js/src/rachana_view.js';
import { installHost } from '/static/host.js';

const $ = (id) => document.getElementById(id);
const el = (tag, cls, text) => { const e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; };
const libFiles = new Map();
const filesOf = (name) => {
  if (!libFiles.has(name)) libFiles.set(name, fetch(`/libraries/${encodeURIComponent(name)}.json`).then((r) => r.json()));
  return libFiles.get(name);
};

function list(title, items) {
  if (!items || !items.length) return null;
  const d = el('div', 'frag-sec'); d.appendChild(el('h4', null, title));
  const ul = el('ul'); for (const i of items) ul.appendChild(el('li', null, String(i))); d.appendChild(ul); return d;
}

function params(f) {
  const d = el('div', 'frag-sec'); d.appendChild(el('h4', null, 'Parameters, slots and events'));
  const t = el('table', 'frag-tab'); const head = el('tr'); for (const h of ['Name', 'Kind', 'Notes']) head.appendChild(el('th', null, h)); t.appendChild(head);
  for (const [n, p] of Object.entries(f.params || {})) {
    const tr = el('tr'); tr.appendChild(el('td', null, n));
    const cols = p.columns ? ` (${Object.keys(p.columns).join(', ')})` : '';
    tr.appendChild(el('td', null, String(p.type || '') + cols));
    tr.appendChild(el('td', null, `${p.required ? 'required. ' : ''}${p.doc || ''}`)); t.appendChild(tr);
    for (const [cn, c] of Object.entries(p.columns || {})) {
      const r2 = el('tr', 'frag-col'); r2.appendChild(el('td', null, `  ${n}.${cn}`)); r2.appendChild(el('td', null, String(c.type || '')));
      r2.appendChild(el('td', null, `${c.optional ? 'optional. ' : ''}${c.doc || ''}`)); t.appendChild(r2);
    }
  }
  for (const [n, s] of Object.entries(f.slots || {})) { const tr = el('tr'); tr.appendChild(el('td', null, `slot ${n}`)); tr.appendChild(el('td', null, 'panels')); tr.appendChild(el('td', null, s.doc || '')); t.appendChild(tr); }
  for (const e of f.emits || []) { const tr = el('tr'); tr.appendChild(el('td', null, `event ${e.name}`)); tr.appendChild(el('td', null, 'event')); tr.appendChild(el('td', null, e.doc || '')); t.appendChild(tr); }
  d.appendChild(t); return d;
}

function card(f) {
  const det = el('details', 'frag'); det.dataset.id = f.id; det.dataset.library = f.library; det.dataset.level = f.level;
  det.dataset.text = [f.id, f.doc.summary, f.doc.description, (f.doc.keywords || []).join(' '), (f.doc.tags || []).join(' '), (f.doc['use-when'] || []).join(' ')].join(' ').toLowerCase();
  const sum = el('summary'); sum.appendChild(el('code', 'frag-id', f.id)); sum.appendChild(el('span', 'chip', `Rachana ${f.level}`));
  sum.appendChild(el('span', 'chip', f.doc.category || '')); sum.appendChild(el('span', 'frag-sum', f.doc.summary || '')); det.appendChild(sum);
  det.addEventListener('toggle', () => { if (det.open && !det.dataset.built) { det.dataset.built = '1'; build(det, f); } });
  return det;
}

function build(det, f) {
  const body = el('div', 'frag-body');
  body.appendChild(el('p', null, f.doc.description || ''));
  for (const s of [list('Use when', f.doc['use-when']), list('Do not use when', f.doc['avoid-when'])]) if (s) body.appendChild(s);
  const data = f.doc.data;
  if (data) { const d = el('div', 'frag-sec'); d.appendChild(el('h4', null, 'Data it takes')); d.appendChild(el('p', null, data['in-words'] || ''));
    if (data['sample-row']) d.appendChild(el('pre', 'src', JSON.stringify(data['sample-row']))); body.appendChild(d); }
  const ag = list('Combines the figures itself (aggregates)', (f.doc.aggregates || []).map((a) => `${a.function} of ${a.of}: ${a['in-words'] || ''}`));
  body.appendChild(ag || (() => { const d = el('div', 'frag-sec'); d.appendChild(el('h4', null, 'Aggregates')); d.appendChild(el('p', 'muted', 'None: it combines no figures.')); return d; })());
  body.appendChild(params(f));
  const sa = list('Combines well with', f.doc['see-also']); if (sa) body.appendChild(sa);
  if (f.doc.keywords) body.appendChild(el('p', 'muted', 'Keywords: ' + f.doc.keywords.join(', ')));
  if (f.has_example) {
    const ex = el('div', 'frag-sec'); ex.appendChild(el('h4', null, 'Example'));
    const view = document.createElement('rachana-view'); view.setAttribute('runtime', '/vendor/rachana/js/bundle/rachana.runtime.js'); view.className = 'frag-view'; installHost(view, { board: 'fragment-' + f.id });
    ex.appendChild(view); body.appendChild(ex);
    fetch(`/api/fragments/${f.library}/${f.name}/example`).then((r) => r.json()).then(async (e) => {
      view.files = await filesOf(e.libraries[0]);
      view.sutra = e.sutra;
      const src = el('details', 'frag-src'); src.appendChild(el('summary', null, 'Sutra source')); src.appendChild(el('pre', 'src', e.sutra)); ex.appendChild(src);
    }).catch((err) => ex.appendChild(el('p', 'problem', String(err))));
  }
  det.appendChild(body);
}

function filter() {
  const q = $('f-q').value.trim().toLowerCase(), lib = $('f-lib').value, lv = $('f-level').value;
  let shown = 0;
  for (const d of document.querySelectorAll('details.frag')) {
    const ok = (!lib || d.dataset.library === lib) && (!lv || d.dataset.level === lv) && q.split(/\s+/).every((w) => !w || d.dataset.text.includes(w));
    d.hidden = !ok; if (ok) shown += 1;
  }
  for (const s of document.querySelectorAll('section.frag-lib')) s.hidden = ![...s.querySelectorAll('details.frag')].some((d) => !d.hidden);
  $('f-count').textContent = `${shown} fragments`;
}

const data = await (await fetch('/api/fragments')).json();
const levels = new Set();
for (const l of data.libraries) {
  const opt = el('option', null, `${l.name} (${l.fragments.length})`); opt.value = l.name; $('f-lib').appendChild(opt);
  const sec = el('section', 'frag-lib'); sec.appendChild(el('h3', null, `${l.title} ${l.version}`)); sec.appendChild(el('p', 'muted', `${l.summary} ${l.fragments.length} fragments.`));
  for (const f of l.fragments) { levels.add(f.level); sec.appendChild(card(f)); }
  $('frag-libs').appendChild(sec);
}
for (const lv of [...levels].sort()) { const o = el('option', null, `Rachana ${lv}`); o.value = lv; $('f-level').appendChild(o); }
for (const id of ['f-q', 'f-lib', 'f-level']) $(id).addEventListener('input', filter);
{ const q0 = new URLSearchParams(location.search).get('q'); if (q0) $('f-q').value = q0; }
$('f-count').dataset.total = String(data.count);
filter();
