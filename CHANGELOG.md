# Changelog

## 1.1.0

- **Ticking data.** A seeded, deterministic generator and a ticker (`app/ticks.py`, `ticks:` in `config.yaml`) feed nine live tables of the mock Data
  Protocol host; five new gallery examples (live blotter, FX and rates prices, P&L by desk, limit alerts, order book) use them through the standard live
  mechanism (`live: true` data entries, keyed patches), with nine new `banking-risk` fragments (`tools/br_spec_d.py`). `describe_data`, the MCP
  instructions and the live agent's prompt expose the live sources.
- **One shared, warm V8 engine** loaded and warmed at start-up, shared by every thread (a lock), instead of a cold first compile; the page preloads its
  compiler for the browser fallback.
- **Compiled Sutras are reused** (SHA-256 of Sutra, Rachana build, level, libraries; LRU; pre-warmed gallery); the trace shows `check_sutra ... (cached)`.
  Data is never cached.
- **Agent activity sidebar**: every step of the mock or live agent streams over SSE as it happens (stages, tool calls with spinner then tick or cross, time and result, repairs, the final line), collapsible details, follow-the-newest scroll with Jump to latest, a drawer on a phone; secrets scrubbed; the trace is the persisted copy of the same events.
- The kit's catalogue is loaded once per run instead of on every tool call.
- **Fast, clean stop**: on SIGTERM or Ctrl-C every open SSE stream ends at once and uvicorn exits within seconds (`timeout_graceful_shutdown`, default 5 s; `shutdown_timeout` in `config.yaml`), instead of waiting on the streams.

## 1.0.0

- The first release: mock MCP, mock agent, configurable live agent, the ladder of examples, the library, entity links, sign-in.
