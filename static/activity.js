// Copyright (c) 2026 Ashutosh Sinha. Proprietary. All rights reserved.
//
// The agent-activity sidebar: every step of the agent as it happens, streamed over Server-Sent Events from /api/ask/<ask id>/events (app/activity.py).
// A tool call appears with a spinner the moment it starts and turns into a tick or a cross with its time and a one-line result when it returns;
// notes, repairs and stages are lines of their own; each tool entry opens to its arguments, result excerpt and timing. The newest entry scrolls into
// view unless the reader has scrolled up (then "Jump to latest" shows how many are new). On a narrow screen the list is a drawer.
// The server's events are the persisted trace's entries plus a phase, so this is one event model. Every string is put in with textContent; the server
// scrubbed secrets from the events before they were sent. Elements has no activity-list component yet (roadmap request: README, "Live data and activity").
const el = (tag, cls, text) => { const e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; };

const LABEL = { describe_data: 'describe_data', search_fragments: 'search_fragments', get_fragment: 'get_fragment', check_sutra: 'check_sutra', publish_ui: 'publish_ui', begin_ui: 'begin_ui', add_panel: 'add_panel', end_ui: 'end_ui' };

export function createActivity(root, hooks = {}) {
  const list = root.querySelector('[data-activity-list]'), jump = root.querySelector('[data-activity-jump]');
  const toggle = document.getElementById('activity-toggle'), close = root.querySelector('[data-activity-close]'), status = root.querySelector('[data-activity-status]');
  let source = null, running = null, tools = new Map(), unseen = 0, count = 0;

  const nearBottom = () => list.scrollHeight - list.scrollTop - list.clientHeight < 28;
  const toBottom = () => { list.scrollTop = list.scrollHeight; unseen = 0; jump.hidden = true; };
  list.addEventListener('scroll', () => { if (nearBottom()) { unseen = 0; jump.hidden = true; } });
  jump.addEventListener('click', toBottom);

  const setOpen = (open) => { root.classList.toggle('open', open); document.body.classList.toggle('activity-open', open); toggle.setAttribute('aria-expanded', String(open)); };
  toggle.addEventListener('click', () => setOpen(!root.classList.contains('open')));
  close.addEventListener('click', () => setOpen(false));

  function append(node) {
    const stick = nearBottom();
    list.appendChild(node);
    count += 1;
    if (stick) toBottom(); else { unseen += 1; jump.hidden = false; jump.textContent = `Jump to latest (${unseen} new)`; }
  }
  function settle(node, state) { if (!node) return; node.dataset.state = state; const sp = node.querySelector('.act-mark'); if (sp) sp.textContent = state === 'ok' ? '✓' : state === 'bad' ? '✗' : ''; }
  function endRunning(state) { if (running) { settle(running, state || 'ok'); running = null; } }

  function stage(text) {
    endRunning('ok');
    const li = el('li', 'act-entry act-stage'); li.dataset.state = 'running';
    li.append(el('span', 'act-mark act-spin'), el('span', 'act-text', text));
    running = li; append(li);
  }
  function note(ev) {
    endRunning('ok');
    const li = el('li', `act-entry act-note${ev.tone === 'repair' ? ' act-repair' : ''}${ev.kind === 'compile' ? ' act-compile' : ''}`);
    li.dataset.state = ev.tone === 'repair' ? 'warn' : 'ok';
    li.appendChild(el('span', 'act-text', ev.text));
    append(li);
  }
  function toolStart(ev) {
    endRunning('ok');
    const d = el('details', 'act-entry act-tool'); d.dataset.state = 'running'; d.dataset.tool = ev.tool; d.dataset.n = String(ev.n);
    const s = el('summary');
    s.append(el('span', 'act-mark act-spin'), el('span', 'act-name', LABEL[ev.tool] || ev.tool), el('span', 'act-args', ev.args || ''), el('span', 'act-ms muted'));
    d.append(s, el('p', 'act-result muted', ev.why || 'working…'));
    tools.set(ev.n, d); append(d);
  }
  function toolEnd(ev) {
    let d = tools.get(ev.n);
    if (!d) { toolStart({ ...ev, phase: 'start' }); d = tools.get(ev.n); }
    settle(d, ev.ok === false ? 'bad' : 'ok');
    d.querySelector('.act-ms').textContent = `${ev.cached ? 'cached ' : ''}${Math.round(ev.ms)} ms`;
    d.querySelector('.act-result').textContent = ev.summary || '';
    const body = el('div', 'act-body');
    if (ev.why) body.appendChild(el('p', 'muted', ev.why));
    const h = (t, text) => { body.appendChild(el('h4', null, t)); const p = el('pre', 'json'); p.textContent = text; body.appendChild(p); };
    h('Arguments', ev.request || ''); h('Result (excerpt)', ev.result || ''); h('Time', `${ev.ms} ms${ev.cached ? ' (compiled Sutra reused)' : ''}`);
    d.appendChild(body);
    const stick = nearBottom(); if (stick) toBottom();
  }
  function done(ev) {
    endRunning('ok');
    const li = el('li', 'act-entry act-final'); li.dataset.state = ev.ok ? 'ok' : 'bad';
    li.append(el('span', 'act-mark', ev.ok ? '✓' : '✗'), el('span', 'act-text', ev.ok ? `Done: ${ev.title || 'the board is ready'}` : `Stopped: ${ev.error || 'the agent could not finish'}`));
    append(li);
    status.textContent = ev.ok ? 'finished' : 'stopped'; root.dataset.running = 'false';
    if (source) { source.close(); source = null; }
  }
  function handle(ev) {
    if (ev.kind === 'stage') stage(ev.text);
    else if (ev.kind === 'tool' && ev.phase === 'start') toolStart(ev);
    else if (ev.kind === 'tool') toolEnd(ev);
    else if (ev.kind === 'say' || ev.kind === 'compile') note(ev);
    else if (ev.kind === 'screen') { if (hooks.screen) hooks.screen(ev.ops || []); }       // the screen stream's ops (static/stream.js draws them)
    else if (ev.kind === 'done') done(ev);
  }

  return {
    /** Starts following one question (its id is sent with the ask); the previous list is cleared. */
    begin(askId) {
      if (source) source.close();
      list.replaceChildren(); tools = new Map(); running = null; unseen = 0; count = 0; jump.hidden = true;
      root.hidden = false; toggle.hidden = false; root.dataset.running = 'true'; status.textContent = 'working'; setOpen(true);
      source = new EventSource(`/api/ask/${encodeURIComponent(askId)}/events`);
      source.addEventListener('step', (e) => { try { handle(JSON.parse(e.data)); } catch (err) { /* a damaged event is skipped */ } });
    },
    count: () => count,
  };
}
