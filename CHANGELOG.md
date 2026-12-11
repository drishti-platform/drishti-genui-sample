# Changelog

## 1.2.2 (unreleased, i10)

- **Guides for the i10a release:** `docs/WINDOWS_DEPLOYMENT_1.2.2.md` (the numbered Windows walkthrough); the deployment guide names the tag `v1.2.2` and unpacks the release archive on Windows (no git needed).

- **Every Sutra writer is at the newest Rachana language level (1.6; owner rule 2026-12-10).** `app/level.py` reads it from the vendored Rachana (`vendor/rachana/spec/rachana.lang.json`); `app/sutra.py` (`Draft`), `app/planner.py`, `app/compiler.py` (the warm-up Sutra and the default check level), `app/agent.py` (the prompt's example) and `tools/build_banking_risk.py` no longer hold a level literal. The application's own library `banking-risk` (47 fragments) is regenerated at 1.6; level 1.4 to 1.6 changes no meaning of an existing construct (1.5 and 1.6 only add names), so only the level lines, the manifest and the hashes differ. Guard: `tests/test_latest_level.py`.
- **Rachana re-vendored from the i10 development line** (branch `i10/develop`, unreleased 1.7.0, commit in `vendor/VERSIONS.json`): the rebuilt bundles (language level 1.6, the analytic profile), the libraries (every library at level 1.6) and the kit, whose import package is now `drishti_rachana_genui` (was `rachana_genui`; the Java CLI class moved to `com.ash.drishtiplatform.rachana.cli.Main`). Re-vendor from the tag `v1.7.0` once Rachana releases it.

## 1.2.1 (2026-12-08)

- **Rachana 1.6.1** (tag `v1.6.1`, `7a9dd3d`) re-vendored over 1.6.0: the live-tables resume is correct for a restricted reader after deletes, and tombstones are bounded.
- **Elements 3.8.0** (tag `v3.8.0`, `85e6231`) re-vendored over 3.7.0 into `vendor/drishti-elements/3.8.0/` (the 3.7.1 re-vendor of this same release is superseded: 3.8.0 carries its changes, so the release tree ships `tools/elements/manifest.py`, `elements/drishti_train.json` and `vendor/echarts/PATCHED.md`).
- The deployment guide (md and PDF) names v1.2.1.

## 1.2.0 (2026-12-07)

- **Live feeds from MCP streaming tools** (`mcp.streams`, off by default). A table source `{stream, arguments?}` becomes a live table of the app's Data Protocol host
  that the app follows (one upstream subscription per table, shared by readers) through `drishti_rachana.live.mcp_stream`; the page reads it as any live table.
  Builtin mode serves three offline mock streaming tools of the MCP server's shape; remote mode follows an MCP server of SAJHA 8.22.0 or later (tool pack 0.4.0). `describe_data` lists feeds
  first, then live tables, then snapshots; the mock planner and the live agent follow that order. `GET /api/streams` and a feed chip on the board and main page
  say live, waiting, stale or off. Codes `RGK-190` to `RGK-193`. Vendored Rachana: tag `v1.6.0` (the adapter, the kit 0.4.0).
- **Progress from tools.** The remote client asks for `notifications/progress` on a tool call and shows each step in the activity sidebar and the trace.
- The remote client no longer holds one lock across a whole call (only the initialise), so a long wait of a feed never blocks the agent's other calls.
- **Needs Elements 3.7.0.** Vendored from the tag `v3.7.0` (`0e64e00`) into the 3.7.0 folder of `vendor/drishti-elements/`; Rachana is vendored from the tag `v1.6.0` (`570e15c`, contract 1.6).
- **Framed streaming end to end (Rachana 1.6.0; replaces the replay of the finished view).** The agent writes the screen with the tool pack's `begin_ui`, `add_panel` and `end_ui` (the kit's `framed.py` over Rachana's `StreamAssembler`; the mock agent writes real frames, the live agent is given the tools); the server relays each step's ops (`paint`, `skeleton`, `panel-add` / `panel-replace` with datasets, `error` with `place`, `done`) to the question's screen as they happen; problems go back to the agent. **Removed:** the page's rebuild of `panel-add` ops from the settled ViewModel (`panelOps`, `streamPanels`), the server's skeleton from `check_sutra` (`announce`, `places`, `skeleton_op`) and `config.yaml` `stream.heights`/`max_height`/`max_title` (heights are Core's). Needs the Rachana 1.6.0 bundle on V8; otherwise the screen is published whole as before (README, "Streaming the answer"). Vendored from the Rachana repository, branch `streaming/frames` (kit 0.4.0 streaming files, `drishti_rachana.stream`); the rest of the vendored Rachana is `stream/r1`. Tests: `tests/stream_engine.py` stands in for the bundle's stream call.
- **Columnar grid default.** The grids and live tables take Elements 3.7.0's default row model; no fragment pins one (tested).
- **Trusted Types.** `security.trusted_types` (`report` by default, `enforce`, `off`) with Elements' one policy, `drishti-elements`.
- **Fix: the perf results named a `-dev` Elements folder** the app never served; they name the released folder. A guard test fails on any `-dev` vendor path or a version folder that is not vendored.
- `vendor/refresh.py --as-version` names the Elements folder for a build the train has not numbered yet.
- Guides: `docs/DEPLOYMENT_GUIDE.md`, `docs/QA_GUIDE.md`, `docs/IDE_GUIDE.md` (and PDFs); IDE launchers in `run-configs/` and `drishti-genui-sample.code-workspace`.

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
