// Copyright (c) 2026 Ashutosh Sinha. Proprietary. All rights reserved.
//
// The hooks this page offers the Drishti Elements painter, as the host of a <rachana-view> (contract 1.5):
//   links.route(ref)   a route link of a Sutra (RouteRef {route, args, target}) -> an address of THIS app, or null (the painter then raises its
//                      cancelable `route` event and the page says the route is unknown). The Sutra never writes an address.
//   host.allowed(name) the `requires:` of an action: a simple role check from the signed-in user's permissions (/api/config).
//   host.post(req)     a form's submit or cancel -> the one FormAnswer {outcome, problems?, effects?, notice?}: the compiler's own checks and effects
//                      (the runtime's `fire`), then the mock backend's business rules (POST /api/forms/<board>/<panel>).
//   host.file(f, o)    refuses politely: this sample takes no files.
//   overlay(id, ctx)   the panels of an overlay a Sutra opens (the painter asks each time one opens): the ones the ViewModel holds.
//   view.linkResolver  entity links ({kind, id} of a `ref` column): the maps the hosts publish decide, never this file. Drishti's own map (when the
//                      server has one: GET /api/links) is asked first, the sample's own map (GET <data base>/links, for boards of inline rows too)
//                      second (a per-kind entry of links.kinds in config.yaml, GET /api/links/kinds, is asked before both); a kind in neither is plain text. <rachana-view> holds the resolver for its data host's map; no address is written here.
// The vendored <rachana-view> hands the painter only bind, check, confirm, allowed, notify and run; the rest is added to the painter's own options
// object when the view is ready (the painter reads every hook when it uses it). Text from the server is only ever set with textContent.

import { LinkMap, fillTemplate } from '/vendor/rachana/js/src/links.js';

let session = null;
export function whoami() {
  if (!session) session = fetch('/api/config').then((r) => r.json()).then((c) => ({ user: c.user, role: c.role || '', permissions: c.permissions || [] })).catch(() => ({ user: '', role: '', permissions: [] }));
  return session;
}

/** Whether a permission list holds `name`: `*` is every permission, a trailing `.*` a family (`limits.*`). */
export function can(permissions, name) {
  const n = String(name || '');
  return (permissions || []).some((p) => p === '*' || p === n || (p.endsWith('.*') && n.startsWith(p.slice(0, -1))));
}

const MAPS = { drishti: new LinkMap(), own: new LinkMap(), kinds: {}, at: 0, pending: null };

/** Loads (or revalidates, with If-None-Match) the two link maps; resolves when both are held. Never rejects: a missing map is an empty one. */
export function linksReady() {
  if (MAPS.pending) return MAPS.pending;
  if (MAPS.at && Date.now() - MAPS.at < 30000) return Promise.resolve();
  MAPS.pending = Promise.all([MAPS.drishti.load('/api/links'), MAPS.own.load('/rdp/data/links'),
    fetch('/api/links/kinds').then((r) => (r.ok ? r.json() : {})).then((k) => { MAPS.kinds = k && typeof k === 'object' ? k : {}; })])
    .catch(() => null).then(() => { MAPS.at = Date.now(); MAPS.pending = null; });
  return MAPS.pending;
}

/** The address of an entity link: Drishti's page when its map has the kind, else this app's own page, else null (the painter draws text). */
export function entityAddress(link) { return overrideAddress(link) || MAPS.drishti.href(link) || MAPS.own.href(link); }

/** links.kinds of the config (GET /api/links/kinds): the per-kind target that wins over both maps; {id} and {kind} are encoded as one path segment. */
function overrideAddress(link) {
  const t = link && typeof link.kind === 'string' && Object.prototype.hasOwnProperty.call(MAPS.kinds, link.kind) ? MAPS.kinds[link.kind] : null;
  if (!t || link.id === undefined || link.id === null || link.id === '') return null;
  const a = fillTemplate(t, { base: location.origin, id: link.id, kind: link.kind });
  return a && /^https?:\/\//.test(a) ? a : null;
}

const ROUTES = {
  home: () => '/',
  examples: () => '/',
  fragments: (a) => '/fragments' + (a.q ? '?q=' + encodeURIComponent(a.q) : ''),
  board: (a) => (a.id ? '/b/' + encodeURIComponent(a.id) : null),
  example: (a) => (a.id ? '/?example=' + encodeURIComponent(a.id) : null),
  ask: (a) => (a.q ? '/?q=' + encodeURIComponent(a.q) : null),
};

/** The address of a route link in this app, or null. */
export function routeAddress(ref) {
  const f = ref && ref.route ? ROUTES[String(ref.route).split('.')[0]] : null;
  return f ? f(ref.args || {}) : null;
}

/** The steps of a runtime `fire` for a form's submit or cancel: {problems, effects}, from the runtime the view's screen holds (never evaluated here). */
function fired(view, panel, trigger, values) {
  const s = view.screen;
  if (!s || !s.rt || typeof s.rt.fire !== 'function') return { problems: [], effects: [] };
  const r = JSON.parse(s.rt.fire(JSON.stringify(Object.assign({}, s.request, { steps: [{ panel, trigger, values }] }))));
  if (r && r.error) throw new Error(typeof r.error === 'string' ? r.error : r.error.message || 'the form could not be checked');
  const step = (r.steps || [])[0] || {};
  return { problems: step.problems || [], effects: step.effects || [] };
}

/**
 * Gives a <rachana-view> the host's hooks. `ctx`: {board: id, notify(text, tone), onRoute(ref)}. Call once per view; safe to call before the first paint.
 */
export function installHost(view, ctx = {}) {
  const say = (t, tone) => { if (ctx.notify) ctx.notify(t, tone); };
  let perms = [];
  view.linkResolver = entityAddress;
  linksReady();
  whoami().then((w) => { perms = w.permissions; });
  view.host = Object.assign(view.host || {}, { allowed: (name) => can(perms, name) });
  view.addEventListener('rachana-view:ready', async () => {
    perms = (await whoami()).permissions;
    const painter = view.painter, o = painter && painter.options;
    if (!o) return;
    o.host = o.host || {};
    o.links = o.links || {};
    o.links.route = (ref) => routeAddress(ref);
    o.host.allowed = (name) => can(perms, name);
    o.host.file = () => Promise.reject(new Error('this sample takes no files'));
    o.host.post = async (req) => {
      const values = req.values || {};
      let run;
      try { run = fired(view, req.panel, req.trigger, values); } catch (e) { return { outcome: 'refused', problems: [{ message: String(e.message || e), severity: 'error' }] }; }
      if (req.trigger === 'cancel') return { outcome: 'cancelled', effects: run.effects };
      if (run.problems.length) return { outcome: 'refused', problems: run.problems.map((p) => ({ field: p.field, message: p.message, severity: 'error' })) };
      const res = await fetch(`/api/forms/${encodeURIComponent(ctx.board || 'board')}/${encodeURIComponent(req.panel)}`, { method: 'POST',
        headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ values }) });
      const a = await res.json();
      if (a.outcome === 'refused') return { outcome: 'refused', problems: a.problems || [] };
      return { outcome: 'sent', effects: run.effects, notice: a.notice };
    };
    o.overlay = (id) => {
      const vm = painter.viewModel, ov = ((vm && vm.overlays) || []).find((x) => x && String(x.id) === String(id));
      view.dispatchEvent(new CustomEvent('genui:overlay', { detail: { id: String(id) }, bubbles: true }));
      return ov ? { panels: ov.panels || [], title: null } : undefined;
    };
    if (!view.dataset.routeHook) {                          // once per view: the painter raises elements-view:route for a link it could not give an address
      view.dataset.routeHook = '1';
      view.addEventListener('elements-view:route', (e) => {
        const ref = (e.detail && e.detail.route) || {};
        if (routeAddress(ref)) return;                     // an anchor was drawn: the click follows it
        say(`This sample has no page for the route '${ref.route || ''}'.`, 'warn');
      });
    }
  });
}
