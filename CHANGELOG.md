# Changelog

## Unreleased

- **Live feeds from SAJHA streaming tools** (`mcp.streams`, off by default). A table source `{stream, arguments?}` becomes a live table of the app's Data Protocol host
  that the app follows (one upstream subscription per table, shared by readers) through `drishti_rachana.live.mcp_stream`; the page reads it as any live table.
  Builtin mode serves three offline mock streaming tools of SAJHA's shape; remote mode follows a SAJHA 8.22.0 or later (tool pack 0.4.0). `describe_data` lists feeds
  first, then live tables, then snapshots; the mock planner and the live agent follow that order. `GET /api/streams` and a feed chip on the board and main page
  say live, waiting, stale or off. Codes `RGK-190` to `RGK-193`. Vendored Rachana: branch `stream/r1` of drishti-rachana (the adapter, the kit 0.4.0), to be
  re-vendored from the Rachana release that carries it.
- **Progress from tools.** The remote client asks for `notifications/progress` on a tool call and shows each step in the activity sidebar and the trace.
- The remote client no longer holds one lock across a whole call (only the initialise), so a long wait of a feed never blocks the agent's other calls.

## 1.1.1

- **Links to Drishti work.** The sample sends a Drishti personal API token (`Authorization: Bearer`, the environment variable named by
  `drishti.token_env`, default `GENUI_APP_DRISHTI_TOKEN`) on every Drishti call; before, Drishti's `/links` answered `401 DRS-5010` and the sample silently
  used its own pages. The token is never logged, traced or shown.
- **Real data when connected.** With `drishti.data_protocol` set, trades, counterparties, books and desks are read from Drishti through the Data
  Protocol (`drishti.tables` maps the columns), so a link opens a record Drishti has. The mock data and the mock planner are unchanged without Drishti.
- **Never silent.** A refused token or an unreachable Drishti shows the banner "Drishti not reachable: using sample data" (page and activity sidebar,
  `GET /api/drishti/status`); the sample's detail page says "sample data" on a mock record.
- **`links.kinds`**: a per-kind link target (for example trades to a trading system) that wins over Drishti's map and the sample's page; validated at start.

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
