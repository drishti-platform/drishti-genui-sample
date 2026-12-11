// Copyright (c) 2026 Ashutosh Sinha. Proprietary. All rights reserved.
//
// The screen stream (Drishti Elements 3.8.1, G02; Rachana 1.6.0 framed streaming): while the agent writes the screen, it is drawn by the painter's own
// streaming ops, one frame at a time. `skeleton` reserves the places of the panels that are coming (each with the height it will have, so nothing
// below moves), `panel-add` / `panel-replace` fill a place with a panel (with the datasets it reads), `error` says in words what failed (`place` names
// the panel), `done` ends the stream. The server relays the steps of Rachana's StreamAssembler (begin_ui, add_panel, end_ui) as they happen; the
// page invents no op and replays nothing from a finished view. `paint` is the host's own action (STREAMING.md 4): the head of the screen, drawn
// before any panel. The ops are the contract's (STREAM_OPS, STREAM_LIMITS
// and streamProblems of drishti-views-spec, in the vendored pack); this file refuses an op the contract refuses, in words, before the painter
// sees it. The painter draws every word as text. Nothing here writes HTML.
//
// Links stay intact: a streamed panel is the painter's own frame, so its links and keys are those of a painted one; the stage takes the options
// (host hooks, link resolver, live tables) of the screen it announces, so a link in a streamed panel goes where the settled screen's goes.
// Embed in place: the stage is part of the answer pane; no window opens.
const E = () => (window.Drishti && window.Drishti.elements) || {};
const spec = () => { const e = E(); return e.views_spec || e.views || {}; };

/** The contract's limits and checker from the vendored library (the page holds none of its own). */
export function contract() {
  const s = spec();
  return { ops: s.STREAM_OPS || [], limits: s.STREAM_LIMITS || {}, problems: typeof s.streamProblems === 'function' ? s.streamProblems : () => [] };
}

/** The shell the stage starts from: a screen with no panels yet (contract 1.0 fields only). */
export function shell(title) {
  return { contract: '1.0', ref: { kind: 'answer', id: 'stream' }, title: { pill: 'Answer', id: title || '' }, strip: [], keys: [], timings: {},
    provenance: { layout: 'streamed', fingerprint: null, source: 'agent', generation: 1, fetchedAt: new Date().toISOString(), live: false, businessDate: null,
      updatedAt: null, staleAfter: null, stale: false, sutra: null, masked: 0, maskedPanels: [] },
    panels: [] };
}

/**
 * One stream stage in `host` (an element of the answer pane). `report(words)` hears every refusal and error. Returns
 * {apply(ops), options(o), panels(vm), settle(), destroy(), state()}; `state()` is 'idle' | 'streaming' | 'done'.
 */
export function createStage(host, report = () => {}) {
  const { limits, problems } = contract();
  let view = null, handle = null, state = 'idle', queue = [], count = 0, errored = false;

  function ensure(title) {
    if (view) return;
    view = document.createElement('elements-view');
    view.setAttribute('label', 'Answer, drawn as it arrives');
    view.addEventListener('elements-view:painted', (e) => { handle = e.detail.handle; flush(); });
    view.addEventListener('elements-view:error', (e) => report(String((e.detail && (e.detail.message || (e.detail.problems || []).join('; '))) || 'the stream was refused')));
    view.options = { complete: true };
    view.viewModel = shell(title);
    host.replaceChildren(view);
    host.hidden = false;
  }
  function flush() {
    if (!handle) return;
    for (const frame of queue.splice(0)) handle.patch(frame);
  }
  function send(ops) {
    for (let i = 0; i < ops.length; i += limits.maxFrameOps || 500) queue.push({ patches: ops.slice(i, i + (limits.maxFrameOps || 500)) });
    flush();
  }

  return {
    /** Applies streaming ops (an array); an op the contract refuses is reported and dropped, the rest go on. */
    apply(ops, title) {
      if (state === 'done') return false;
      const good = [];
      for (const op of ops || []) {
        if (op && op.op === 'paint') {                                       // the host action: the head's title and strip, before any panel
          ensure((op.viewModel && op.viewModel.title && op.viewModel.title.id) || title);
          if (state === 'idle') state = 'streaming';
          continue;
        }
        const bad = op && op.op === 'done' ? [] : problems(op);
        if (bad.length) { report(`The stream refused an op: ${bad.join('; ')}`); continue; }
        if (op.op === 'skeleton' || op.op === 'panel-add' || op.op === 'panel-replace') {
          const n = op.op === 'skeleton' ? op.panels.length : 1;
          if (count + n > (limits.maxPanels || 200)) { report(`The stream would pass ${limits.maxPanels || 200} panels; the rest is not drawn.`); continue; }
          count += op.op === 'skeleton' ? n : 0;
        }
        good.push(op);
      }
      if (!good.length) return false;
      ensure(title);
      if (state === 'idle') state = 'streaming';
      send(good);
      if (good.some((o) => o.op === 'error')) errored = true;
      if (good.some((o) => o.op === 'done')) state = 'done';
      return true;
    },
    /** The painter's options the settled screen uses (host hooks, links, live tables): streamed panels are drawn with them. */
    options(o) { if (view) view.options = Object.assign({ complete: true }, o || {}); },
    state: () => state,
    /** Whether an error has been drawn (the stream's own, or the answer's: said once). */
    errored: () => errored,
    view: () => view,
    destroy() { if (view) view.remove(); view = handle = null; queue = []; state = 'idle'; count = 0; errored = false; host.replaceChildren(); host.hidden = true; },
  };
}
