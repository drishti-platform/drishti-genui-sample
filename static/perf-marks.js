// Copyright (c) 2026 Ashutosh Sinha. Proprietary. All rights reserved.
//
// Performance MEASUREMENT for the page (no optimisation, no behaviour change): marks and spans kept in window.__perf for a benchmark (perf/bench.py,
// Playwright) to collect. It watches passively: fetch and EventSource are wrapped only to note when calls and messages happen (a streamed /changes
// response is teed so the arrival of a chunk is seen; the page still gets every byte), a MutationObserver watches the painter for first panel,
// settled screen and repaint. Imported once, first, by board.js (the page and the board page both load that).
const P = (window.__perf = { t0: performance.now(), fetches: [], events: [], compiles: [], episodes: [], bursts: [], chunks: [], current: null, inflight: 0, lastActivity: 0 });
const now = () => performance.now();

// ---- fetch: every call's start, end, status, size and the server's Server-Timing -----------------------------------------------------------------------------------
const realFetch = window.fetch.bind(window);
window.fetch = async function (input, init) {
  const url = typeof input === 'string' ? input : input.url;
  const method = ((init && init.method) || (typeof input !== 'string' && input.method) || 'GET').toUpperCase();
  if (/\/api\/ask$/.test(url)) begin('ask');
  const rec = { url, method, start: now(), end: null, status: 0 };
  P.fetches.push(rec);
  const data = /\/rdp\/data\/tables\//.test(url);
  if (data) { P.inflight++; P.lastActivity = now(); }
  try {
    const res = await realFetch(input, init);
    rec.status = res.status;
    rec.header = res.headers.get('server-timing') || '';
    if (/\/data\/changes/.test(url) && res.body) {                          // a live stream: see when each chunk arrives, pass every byte on
      const [a, b] = res.body.tee();
      (async () => { const r = b.getReader(); for (;;) { const { done, value } = await r.read(); if (done) return; P.chunks.push({ t: now(), bytes: value.length }); } })().catch(() => {});
      rec.end = now();
      return new Response(a, { status: res.status, statusText: res.statusText, headers: res.headers });
    }
    res.clone().arrayBuffer().then((buf) => { rec.end = now(); rec.bytes = buf.byteLength; if (/\/api\/ask$/.test(url)) note('ask-response'); }).catch(() => { rec.end = now(); });
    return res;
  } finally {
    if (data) { P.inflight--; P.lastActivity = now(); }
  }
};

// ---- EventSource: the board's SSE and the compile requests ---------------------------------------------------------------------------------------------------------
const RealES = window.EventSource;
function PerfES(url, opts) {
  const es = new RealES(url, opts);
  if (/\/b\/[^/]+\/events/.test(String(url))) es.addEventListener('board', (e) => {
    let v = null; try { v = JSON.parse(e.data).version; } catch (x) { /* not JSON */ }
    note('board-event', { version: v, bytes: e.data.length }); if (!P.current || P.current.name !== 'ask') begin('board-event');
  });
  if (/\/api\/compiler\/requests/.test(String(url))) es.addEventListener('compile', (e) => {
    const t = now(); let fn = '', bytes = e.data.length; try { fn = JSON.parse(e.data).fn; } catch (x) { /* not JSON */ }
    P.compiles.push({ fn, arrived: t, bytes_in: bytes, done: null });
    P.compileOpen = (P.compileOpen || []); P.compileOpen.push(P.compiles[P.compiles.length - 1]);
  });
  return es;
}
PerfES.prototype = RealES.prototype;
Object.assign(PerfES, { CONNECTING: 0, OPEN: 1, CLOSED: 2 });
window.EventSource = PerfES;
// a compile verdict posted back marks the end of that compile (its start is the arrival of the request): the page's own compile cost
const fetch2 = window.fetch;
window.fetch = function (input, init) {
  const url = typeof input === 'string' ? input : input.url;
  if (/\/api\/compiler\/result$/.test(url) && P.compileOpen && P.compileOpen.length) { const c = P.compileOpen.shift(); c.done = now(); c.ms = Math.round((c.done - c.arrived) * 10) / 10; }
  return fetch2(input, init);
};

function note(name, extra) { P.events.push({ name, t: now(), ...(extra || {}) }); P.lastActivity = now(); }

// ---- the painter: first panel, settled screen, repaint ----------------------------------------------------------------------------------------------------------------
let observed = null;
function painterRoot() { const v = document.querySelector('rachana-view'); return v && v.painter && v.painter.shadowRoot; }
const panels = (root) => (root ? root.querySelectorAll('[data-panel]') : []);

function attach() {
  const root = painterRoot();
  if (!root || root === observed) return !!root;
  observed = root;
  new MutationObserver(() => {
    const t = now(); P.lastActivity = t; P.bursts.push(t);
    if (P.firstPanelAt == null && panels(root).length) P.firstPanelAt = Math.round(t * 10) / 10;       // ms since navigation start
    const e = P.current;
    if (e && e.first == null) { for (const n of panels(root)) if (!e.seen.has(n)) { e.first = t; e.firstPanels = panels(root).length; break; } }
    if (e) { e.lastMutation = t; e.panels = panels(root).length; }
  }).observe(root, { childList: true, subtree: true, characterData: true, attributes: true });
  return true;
}
setInterval(attach, 50);
// A painter that is created and paints inside one 50 ms poll is missed by the observer above (the view first reads the data host's link map, then paints at
// once): the view's own events mark such a paint, and an episode that saw no mutation takes the first of them as its first panel.
for (const type of ['rachana-view:ready', 'rachana-view:change']) document.addEventListener(type, () => { attach(); P.paintedAt = now(); P.lastActivity = P.paintedAt; }, true);

/** Start an episode (ask, board-event, rebind, load ...): t0 now; panels already there do not count as a first panel. */
export function begin(name) {
  attach();
  const root = painterRoot();
  const prev = P.current;
  if (prev && !prev.done) prev.done = 'superseded';
  P.current = { name, t0: now(), seen: new WeakSet(root ? [...panels(root)] : []), first: null, lastMutation: null, panels: 0, fetch0: P.fetches.length, event0: P.events.length, done: false };
  P.episodes.push(P.current);
  return P.current;
}
window.__perf.begin = begin;

/** Resolves with the episode's numbers once the screen was quiet (no mutation, no data read in flight) for `quiet` ms. */
window.__perf.settled = (quiet = 300, timeout = 30000) => new Promise((resolve) => {
  const e = P.current, start = now();
  const tick = () => {
    if (e.first == null && P.paintedAt != null && P.paintedAt >= e.t0) { e.first = P.paintedAt; e.lastMutation = e.lastMutation || P.paintedAt; e.panels = e.panels || panels(painterRoot()).length; }
    const last = Math.max(P.lastActivity, e.lastMutation || 0, e.t0);
    if ((now() - last > quiet && P.inflight === 0 && e.first != null) || now() - start > timeout) {
      e.done = e.done || true;
      const data = P.fetches.slice(e.fetch0).filter((f) => /\/rdp\/data\/tables\//.test(f.url) && f.end);
      const ask = P.fetches.slice(e.fetch0).find((f) => /\/api\/ask$/.test(f.url));
      const ev = (n) => { const x = P.events.slice(e.event0).find((y) => y.name === n); return x ? Math.round((x.t - e.t0) * 10) / 10 : null; };
      resolve({ name: e.name, first_panel_ms: e.first == null ? null : Math.round((e.first - e.t0) * 10) / 10,
        full_screen_ms: e.lastMutation == null ? null : Math.round((e.lastMutation - e.t0) * 10) / 10, panels: e.panels,
        ask_response_ms: ev('ask-response'), board_event_ms: ev('board-event'), ask_fetch_ms: ask && ask.end ? Math.round((ask.end - ask.start) * 10) / 10 : null,
        data_reads: data.length, data_read_ms: Math.round(data.reduce((s, f) => s + (f.end - f.start), 0) * 10) / 10,
        data_bytes: data.reduce((s, f) => s + (f.bytes || 0), 0),
        server_data_ms: Math.round(data.reduce((s, f) => s + [...(f.header || '').matchAll(/data;[^,]*?dur=([0-9.]+)/g)].reduce((a, m) => a + Number(m[1]), 0), 0) * 100) / 100, timed_out: now() - start > timeout });
    } else setTimeout(tick, 25);
  };
  tick();
});

/** Live repaint: for `ms` milliseconds, the streamed chunks that arrived and the DOM mutation that followed each. */
window.__perf.live = (ms = 7000) => new Promise((resolve) => {
  attach();
  const c0 = P.chunks.length, b0 = P.bursts.length;
  setTimeout(() => {
    const chunks = P.chunks.slice(c0), bursts = P.bursts.slice(b0), lat = [];
    for (const c of chunks) { const b = bursts.find((t) => t >= c.t - 1); if (b != null && b - c.t < 1500) lat.push(Math.round((b - c.t) * 10) / 10); }
    resolve({ chunks: chunks.length, repaints: bursts.length, chunk_to_repaint_ms: lat });
  }, ms);
});

/** Resource timing as the page saw it: name, duration, transferred and decoded bytes, whether the cache answered (transferSize 0 / small). */
window.__perf.resources = () => performance.getEntriesByType('resource').map((r) => ({ url: r.name.replace(location.origin, ''), start: Math.round(r.startTime), ms: Math.round(r.duration * 10) / 10,
  transfer: r.transferSize, encoded: r.encodedBodySize, decoded: r.decodedBodySize, type: r.initiatorType, server: (r.serverTiming || []).map((s) => `${s.name}=${s.duration}`).join(' ') }));
window.__perf.navigation = () => { const n = performance.getEntriesByType('navigation')[0]; return n ? { dcl: Math.round(n.domContentLoadedEventEnd), load: Math.round(n.loadEventEnd), ttfb: Math.round(n.responseStart) } : null; };
window.__perf.paints = () => Object.fromEntries(performance.getEntriesByType('paint').map((p) => [p.name, Math.round(p.startTime)]));
