# Changelog

## 1.8.0 (2027-01-02)

- **Drishti Elements 5.3 and Rachana 1.13.0 vendored** (`vendor/VERSIONS.json` names the commits): the new release tree, one-file pack,
  Rachana bundles, libraries and GenUI kit. The bundled Rachana reads the levels up to 1.13; the Sutras stay at level 1.9.

## 1.7.0 (2027-01-01)

- **Drishti Elements 5.1.0 and the current Rachana vendored.** `vendor/` carries the new release tree, one-file pack, Rachana bundles, libraries and GenUI kit.
- **Sutras are written at language level 1.9**, the newest released level when this sample was cut. The bundled Rachana also reads the levels up to 1.12.

## 1.6.0 (2026-12-30)

- Vendors Rachana 1.11.0 (with Elements 5.0.0): language level 1.9; the banking-risk library is rebuilt at 1.9.
- Drishti Elements 5.0.0 vendored (`vendor/drishti-elements/5.0.0/`, replacing 4.2.1: the release tree of commit `d541b6e2`, prepared, not tagged
  yet, and the one-file pack; the tree carries `THIRD-PARTY-NOTICES.txt`). Nothing on a page changes.
- The Anthropic provider defaults to the current Sonnet model (`claude-sonnet-5-6`); the config and guides list the current model names.
- The banking-risk library's summary names the language level it is written at, taken from the vendored Rachana like every other writer.
- Documentation checked against the code: language level of the gallery Sutras, the fragment count of the vendored libraries and small wording.
- The article draft names no other BI product.

## 1.5.1 (2026-12-29)

- Drishti Elements 4.2.1 vendored (`vendor/drishti-elements/4.2.1/`, the release tree and the one-file pack): a chart category the reader may not see is drawn as the mask, a bar thinner than a pixel can be clicked, and a slow live answer is no longer cancelled by the next tick.
- Rachana 1.10.1 vendored (`vendor/rachana/`): the same language level 1.8, its runtime and Python package name Elements 4.2.1.

## 1.5.0 (2026-12-19)

- **Drishti Elements 4.2.0** (from 4.1.0). Every chart is drawn by one path. Several updates of one panel in a row draw it once, with the newest. A map names the places it cannot show.
- **Drishti Rachana 1.10.0** (from 1.9.0). The language level stays 1.8: a board written for 1.4.0 compiles to the same result. The application is Python and JavaScript and does not need Java.
- **The console look** brings Bootstrap 5.3.9 and Bootstrap Icons 1.13.2. The application's own style sheets are unchanged.

## 1.4.0 (2026-12-15)

- **Elements 4.1.0 and Rachana 1.9.0 re-vendored (the release packs; language level 1.8).** The development packs named below are replaced by the released Elements tree and its one-file pack.
- **Elements 4.0.1-dev.6167e331 re-vendored (A3b follow-up: a map picks a place and shades a zoomed country's regions).** A map panel with `interact: { as: filter, by: [..] }` gives the place a click picks (the painter's `point` event); a map with `drill` shades the ISO 3166-2 items of its shade when zoomed to their country; the new lazy part `drishti-chart-map-zoom` carries the crumb, the shading and the pick (64 libraries). Nothing changes for a map without them. Rachana stays at 117e65a (the sample's library moves to language 1.8 with the Rachana re-vendor, not here).
- **Elements 4.0.1-dev.b04bdbf3 re-vendored (A4b: the looks of a chart).** A chart panel may carry labelDensity, labelPosition, labelStyle, valueAxis, categoryAxis, legend, tones and multiples (ViewModel contract 1.8); the report part draws them. `vendor/refresh.py --elements ... --as-version`; the pin test and `vendor/VENDOR.md` follow.
- **Elements 4.0.1-dev.8cb66918 re-vendored (A3b-E: a table by the keyboard, a view drawn in place).** The feed chip stays; the dev pack now carries the keyboard table and the in-place view. `vendor/refresh.py --elements ... --as-version`; the pin test and `vendor/VENDOR.md` follow.
- **Elements 4.0.1-dev.a193f7d6 re-vendored (the feed chip).** A grid, chart or live panel over a table whose feed is waiting, stale or off shows one chip (Feed waiting, Feed stale, Feed off) in its head; a live feed shows none. `vendor/refresh.py --elements ... --as-version`; the test of the pin and a test that the vendored painter carries the chip follow. The same host that follows the feed (a Drishti host) names the remote mode in `docs/REFERENCE.md`.
- **Chart paint test: the desk P&L prompt is replaced by the backtesting prompt.** "How did each desk do today?" draws its desks as plain ranked bars (Elements' hbar kind is HTML) and holds no engine chart, so `test_every_chart_panel_paints_within_5_seconds` found none and failed for that prompt; the five prompts are now ones whose board holds an engine chart. The 5 s budget is unchanged.
- **The line chart of a board is no longer empty.** A chart the painter drew before its panel's style sheet reached the painter's shadow root was measured at 0 high and stayed invisible ("Show VaR history for the last 250 days": the line chart empty beside a full KPI panel; the same for the other report-part charts of the ladder). `static/chart-fit.js` watches each chart's box and fits the drawing when it changes size; it goes when this sample vendors the Elements release that has the same fix in the library (drishti-chart-report `OptionChart`). `tests/test_browser_charts.py`: every chart panel of five example prompts paints within 5 s of the board being published.

## 1.3.0 (2026-12-12)

- **Version 1.3.0 (i10b): Elements 4.0.1 and Rachana 1.8.0 re-vendored together** (lockstep): the one release pack of Elements 4.0.1 (63 libraries, no `-dev` label; `vendor/VERSIONS.json` names the commits) and Rachana 1.8.0 (language level 1.7), with the console look of the i10b framework. A minor step because the vendored Elements moves a major version; the sample's own interface is unchanged.

- **Elements 3.9.0 and the console look re-vendored again (Simple theme shape).** Buttons and text inputs draw the one token `--d-radius-control` (a pill, 6px in Simple and Simple dark); the other ten themes are unchanged.
- **Elements 4.0.0 re-vendored** (4.0.0-dev.2662259: the nine old library names are gone, 63 libraries). The application's page loads the kernel (`drishti-kernel`) and the one-file pack; the Rachana 1.8.0 bundle (Sutra contract 1.7) is re-vendored with it.
- **Elements 3.9.0 re-vendored** (the Simple and Simple dark themes) into the vendored Elements folder, and the console look re-vendored. The theme menu now offers twelve themes: Simple (light) and Simple dark are the last two; `terminal` stays the default.
- **Drishti Elements owns theme switching.** `static/chrome.js` is gone: every page includes Elements' boot script (the theme before first paint) and core (the menu, the pick kept in this browser, the `drishti:theme` event); no page of this application writes `data-theme`. `tests/test_theme_list.py` guards it.
- **One list of themes.** `app/web.py` reads the vendored Elements' `drishti-themes.json`; the menu's themes are the list's; `tests/test_browser.py` reads the same list. `tests/test_theme_list.py` fails when a hand-written list of theme names reappears.

**Part of Drishti i10b (2026-12-12).** The versions that go together:

| Product | Version | Tag |
|---|---|---|
| Drishti (framework) | i10b | `v2.9.11.i_10b` |
| Drishti API | 0.10.0 | `v0.10.0` |
| Drishti AI | 0.9.0 | `v0.9.0` |
| Drishti Platform Engines | 0.3.0 | `v0.3.0` |
| Rachana | 1.8.0 | `v1.8.0` |
| Drishti Elements | 4.0.0 | `v4.0.0` |
| Drishti Lake | 0.9.6 | `v0.9.6` |
| Drishti Tools | 1.2.0 | `v1.2.0` |
| GenUI sample | 1.3.0 | `v1.3.0` |
| Drishti Rūpaka | 0.10.0 | `v0.10.0` |
| Drishti Banking | 1.2.0 | `v1.2.0` |
| Drishti Risk | 0.2.6 | `v0.2.6` |
| Drishti Genomics | 0.1.3 | `v0.1.3` |

## 1.2.2 (2026-12-11)

- **Guides for the i10a release:** `docs/WINDOWS_DEPLOYMENT_1.2.2.md` (the numbered Windows walkthrough); the deployment guide names the tag `v1.2.2` and unpacks the release archive on Windows (no git needed).

- **Every Sutra writer is at the newest Rachana language level (1.6; owner rule 2026-12-10).** `app/level.py` reads it from the vendored Rachana (`vendor/rachana/spec/rachana.lang.json`); `app/sutra.py` (`Draft`), `app/planner.py`, `app/compiler.py` (the warm-up Sutra and the default check level), `app/agent.py` (the prompt's example) and `tools/build_banking_risk.py` no longer hold a level literal. The application's own library `banking-risk` (47 fragments) is regenerated at 1.6; level 1.4 to 1.6 changes no meaning of an existing construct (1.5 and 1.6 only add names), so only the level lines, the manifest and the hashes differ. Guard: `tests/test_latest_level.py`.
- **Rachana 1.7.0** (tag `v1.7.0`, the release commit `c0d0dc7`, recorded in `vendor/VERSIONS.json`) re-vendored: the rebuilt bundles (language level 1.6, the analytic profile), the libraries (every library at level 1.6) and the kit, whose import package is now `drishti_rachana_genui` (was `rachana_genui`; the Java CLI class moved to `com.ash.drishtiplatform.rachana.cli.Main`). Re-vendor from the tag `v1.7.0` once Rachana releases it.
- **Elements 3.8.1** (tag `v3.8.1`, the release commit `9fabcde`: a click on an entity id opens its full page) re-vendored over 3.8.0 into the vendored Elements folder (the 3.8.0 folder removed; the vendored bytes are the `cli.py dist` build of that commit, the one-file pack built from it); `vendor/VERSIONS.json`, `vendor/VENDOR.md`, the README and the anatomy pin follow.
- **The guard `test_guard.py` exempts, by name and with its reason, the owner's published posts** (`MEDIUM_POST.*`, `LINKEDIN_POST.*`, unchanged) **and the Windows walkthrough** (it links to the framework's walkthrough).

**Part of Drishti i10a, the structure release (2026-12-11).** The extension API, Drishti AI, the platform engines and Rūpaka are products of their own, the server is carved into capability jars, and every Maven coordinate is `com.ash.drishtiplatform.<product>`. The versions that go together (the index repository's `COMPATIBILITY.md`, row `i10a`):

| Product | Version | Tag |
|---|---|---|
| Drishti (framework) | i10a | `v2.9.11.i_10a` |
| Drishti API | 0.9.0 | `v0.9.0` |
| Drishti AI | 0.9.0 | `v0.9.0` |
| Drishti Platform Engines | 0.2.0 | `v0.2.0` |
| Rachana | 1.7.0 | `v1.7.0` |
| Drishti Elements | 3.8.1 | `v3.8.1` |
| Drishti Lake | 0.9.5 | `v0.9.5` |
| Drishti Tools | 1.2.0 | `v1.2.0` |
| GenUI sample | 1.2.2 | `v1.2.2` |
| Drishti Rūpaka | 0.9.0 | `v0.9.0` |
| Drishti Banking | 1.1.0 | `v1.1.0` |
| Drishti Risk | 0.2.5 | `v0.2.5` |
| Drishti Genomics | 0.1.2 | `v0.1.2` |

Known items of i10a (all products): some Python tools tests that start a JVM are load-sensitive (they pass alone); the Rūpaka standalone host is not in i10a (Rūpaka 0.9.0 is the `rupaka` module);
twelve framework mechanisms are covered only through Banking's tests; the Analytics engine is off by default until measured; the cluster Net tests are parked for Drill B (the final i10).

Upgrade: unpack or clone the tag `v1.2.2` and follow the [deployment guide](docs/DEPLOYMENT_GUIDE.md); on Windows [WINDOWS_DEPLOYMENT_1.2.2.md](docs/WINDOWS_DEPLOYMENT.md) (the framework's own walkthrough is `WINDOWS_DEPLOYMENT_i10a.md` in its `docs` folder).

## 1.2.1 (2026-12-08)

- **Rachana 1.6.1** (tag `v1.6.1`, `7a9dd3d`) re-vendored over 1.6.0: the live-tables resume is correct for a restricted reader after deletes, and tombstones are bounded.
- **Elements 3.8.0** (tag `v3.8.0`, `85e6231`) re-vendored over 3.7.0 into the `3.8.0` folder of the vendored Elements (the 3.7.1 re-vendor of this same release is superseded: 3.8.0 carries its changes, so the release tree ships `tools/elements/manifest.py`, `elements/drishti_train.json` and `vendor/echarts/PATCHED.md`).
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
