// Copyright (c) 2026 Ashutosh Sinha. Proprietary. All rights reserved.
//
// One board in a <rachana-view>: the board (a Sutra and where its tables are read from) arrives over Server-Sent Events; every new version
// repaints in place. The Sutra is data: the Rachana runtime bundle (vendored) compiles and checks it again here and the Drishti Elements
// painter draws it. Tables are read from the backend's Data Protocol host; this page computes no figure. Host effects (a button a Sutra
// declares, such as Acknowledge) are handed to the backend's mock action endpoint.
import '/static/perf-marks.js';     // measurement only: marks and spans in window.__perf
import '/vendor/rachana/js/src/rachana_view.js';

import { installHost, linksReady } from '/static/host.js';
import { fitCharts } from '/static/chart-fit.js';

const libraries = new Map();

async function filesOf(names) {
  const out = {};
  for (const n of names || []) {
    if (!libraries.has(n)) libraries.set(n, fetch(`/libraries/${encodeURIComponent(n)}.json`).then((r) => r.json()));
    Object.assign(out, await libraries.get(n));
  }
  return out;
}

// The state of the board's live feeds (MCP streaming tools this app follows), as words for a calm chip: live, waiting with the reason, stale since a time, off.
export function feedText(f) {
  const at = f.at ? ` since ${f.at}` : '';
  return f.state === 'live' ? 'feed: live' : f.state === 'waiting' ? `feed: waiting: ${f.reason || 'source not reachable'}` : f.state === 'stale' ? `feed: stale${at}` : `feed: off: ${f.reason || 'not configured'}`;
}

export function mountBoard(view, id, hooks = {}) {
  const say = (k, v) => { if (hooks[k]) hooks[k](v); };
  let feedTimer = 0;
  const pollFeeds = async () => {                          // one read of /api/streams for this board; with no feeds there is nothing to poll again
    if (document.hidden) return;
    try {
      const r = await fetch(`/api/streams?board=${encodeURIComponent(id)}`);
      const feeds = Object.values((await r.json()).feeds || {});
      if (!feeds.length) { say('feed', ''); if (feedTimer) { clearInterval(feedTimer); feedTimer = 0; } return; }
      const worst = ['off', 'waiting', 'stale', 'live'].find((s) => feeds.some((f) => f.state === s));
      say('feed', { state: worst, text: feedText(feeds.find((f) => f.state === worst)) });
      if (!feedTimer) feedTimer = setInterval(pollFeeds, 4000);
    } catch (e) { /* the chip is a courtesy: never an error */ }
  };
  view.host = {
    notify: (effect) => say('notify', effect),
    run: (effect, where) => {
      const name = effect.host || effect.action || effect.name || 'action';
      fetch(`/api/actions/${encodeURIComponent(name)}`, { method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ effect: effect.with || effect.args || {}, board: id }) })
        .then((r) => r.json()).then((d) => say('action', d)).catch((e) => say('error', String(e)));
    },
  };
  fitCharts(view);
  installHost(view, { board: id, notify: (text, tone) => say('notify', { text, tone }) });
  let version = 0;
  async function draw(board) {
    version = board.version;
    say('board', board);
    pollFeeds();
    view.files = await filesOf(board.libraries);
    await linksReady();                                    // the maps are held before the first paint, so the cells are links at once
    if (board.protocol) {
      const u = new URL(board.protocol, location.href);
      view.setAttribute('data', location.origin + u.pathname);
    }
    view.sutra = board.sutra;
  }
  view.addEventListener('rachana-view:error', (e) => say('error', String((e.detail && e.detail.error && e.detail.error.message) || (e.detail && e.detail.error) || 'error')));
  view.addEventListener('rachana-view:ready', (e) => say('ready', e.detail));
  const es = new EventSource(`/b/${encodeURIComponent(id)}/events`);
  es.addEventListener('open', () => say('state', 'live'));
  es.addEventListener('board', (e) => { draw(JSON.parse(e.data)).catch((err) => say('error', String((err && err.message) || err))); });
  es.addEventListener('error', () => say('state', es.readyState === EventSource.CLOSED ? 'closed' : 'reconnecting'));
  // A hidden tab does no work: the live tables' streams are closed (the view's dispose() and its painter removed: the server stops generating ticks
  // when nobody follows them) and are opened again, with a fresh read, when the tab is shown (refresh()).
  const visibility = () => {
    if (document.hidden) { if (view.dispose) view.dispose(); const p = view.painter; if (p) p.remove(); }      // the screen's streams, and the painter's own (the live panels)
    else if (view.refresh) view.refresh();
  };
  document.addEventListener('visibilitychange', visibility);
  return { close: () => { es.close(); if (feedTimer) clearInterval(feedTimer); document.removeEventListener('visibilitychange', visibility); }, version: () => version };
}
