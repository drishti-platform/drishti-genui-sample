// Copyright (c) 2026 Ashutosh Sinha. Proprietary. All rights reserved.
// The admin page: the active agent, model and MCP server and their health. Every string from the server is set with textContent.
const body = document.getElementById('admin-body');
function el(tag, cls, text) { const e = document.createElement(tag); if (cls) e.className = cls; if (text !== undefined) e.textContent = text; return e; }
function card(title, active, rows, health) {
  const c = el('section', 'admin-card'); c.appendChild(el('h3', '', title + (active ? '' : ' (not used by the current agent)')));
  const dl = el('dl', 'admin-dl');
  for (const [k, v] of rows) { if (v === '' || v === undefined || (Array.isArray(v) && !v.length)) continue; dl.appendChild(el('dt', '', k)); dl.appendChild(el('dd', '', Array.isArray(v) ? v.join(', ') : String(v))); }
  c.appendChild(dl);
  if (health) { const h = el('p', 'chip', (health.ok ? 'healthy: ' : 'not healthy: ') + (health.detail || '')); h.dataset.health = health.ok ? 'ok' : 'bad'; c.appendChild(h); }
  return c;
}
async function load() {
  body.replaceChildren(el('p', 'muted', 'Checking...'));
  let s;
  try { const r = await fetch('/api/admin/status'); s = await r.json(); if (!r.ok) throw new Error(s.error || r.status); } catch (e) { body.replaceChildren(el('p', 'problem', 'Could not read the status: ' + e.message)); return; }
  const live = s.agent === 'live';
  body.replaceChildren(
    card('Agent', true, [['agent', s.agent], ['meaning', live ? 'a model calls the MCP tools (live)' : 'the built-in planner, no model (mock)'], ['model calls per question', live ? s.limits.max_steps : ''], ['token budget', live ? s.limits.max_tokens : ''], ['repairs', live ? s.limits.max_repairs : '']]),
    card('Model', live, [['provider', s.model.provider], ['model', s.model.model], ['base url', s.model.base_url], ['key variable', s.model.api_key_env], ['max tokens', s.model.max_tokens], ['temperature', s.model.temperature], ['timeout (s)', s.model.timeout]], s.model.health),
    card('MCP server', true, [['mode', s.mcp.mode], ['url', s.mcp.url], ['header names', s.mcp.headers], ['allowed tools', s.mcp.allowed_tools], ['tools', (s.mcp.health || {}).tools || []], ['timeout (s)', s.mcp.timeout]], s.mcp.health));
}
document.getElementById('admin-refresh').addEventListener('click', load);
load();
