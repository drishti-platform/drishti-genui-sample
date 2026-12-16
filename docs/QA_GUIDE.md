<!-- Copyright (c) 2026 Ashutosh Sinha. Proprietary. All rights reserved. -->
# Drishti GenUI Sample: QA guide

The test suites, how to run them, what green looks like, and the manual checks to tick on each operating system. Installing and configuring the app:
[DEPLOYMENT_GUIDE.md](DEPLOYMENT_GUIDE.md). The IDE launchers that run these suites: [IDE_GUIDE.md](IDE_GUIDE.md).

## Contents

1. [Before you start](#1-before-you-start)
2. [The suites](#2-the-suites)
3. [Run them](#3-run-them)
4. [What green looks like](#4-what-green-looks-like)
5. [The manual checks](#5-the-manual-checks)

## 1. Before you start

Tests never create a virtual environment and never install a library. The Python you run them with needs the application's five libraries
(`fastapi`, `uvicorn`, `pyyaml`, `jsonschema`, `jinja2`) and, for the tests only:

| Needed by | What | Without it |
|---|---|---|
| every test | `pytest`, `httpx` | the run does not start; the import error names the library |
| the compiler tests of the browser mode and the browser tests | **Node.js** on the `PATH` (it stands in for the page's compile) | those tests are skipped: *Node.js is not installed* |
| the browser tests (`test_browser*.py`, `test_links_browser.py`) | `playwright` with Chromium (you install it once, into your own profile: `python3 -m playwright install chromium`) | those files are skipped: *playwright is not installed* |
| the `v8` compiler tests | `mini-racer` | those tests are skipped: *mini-racer is not installed* |
| the fragment library's Rachana gate | the Rachana jars, named by `RACHANA_JARS` | that one check is skipped |

The tests start the app on a **free port** with the compiler in browser mode and no pause between the agent's steps, and the Drishti tests talk to a
**stub Drishti** on a free port: they never call a real Drishti, a model or any other host, and they need no `config.yaml` change. They leave nothing
behind.

## 2. The suites

All under `tests/`, run by one `pytest` from the repository root (`pytest.ini` names the folder and the path).

| File | What it proves |
|---|---|
| `test_examples.py` | each example's question yields a Sutra that passes `check_sutra`, compiles and publishes |
| `test_mcp.py` | the MCP JSON-RPC contract: `initialize`, `tools/list`, `tools/call`, batches, refusals |
| `test_data.py`, `test_ticks.py` | the data endpoints (filters computed on the server); the ticking generator is deterministic, bounded over ten minutes, and its patches rebuild the tables |
| `test_compiler.py` | both compiler modes (the `v8` tests skip without `mini-racer`) and the compile cache |
| `test_fragments.py`, `test_anatomy.py` | every fragment's documentation, hashes and golden output; every example's expanded Sutra compiles to the same panels |
| `test_links.py`, `test_drishti_live.py` | entity links, the link map and `links.kinds`; the bearer token on every Drishti call and never shown; entity rows from Drishti; the banner on a refusal or an unreachable Drishti |
| `test_auth.py` | sign-in good and bad, protected routes, sign-out, cookie flags, CSRF |
| `test_live.py` | the live agent against a fake model server and a fake MCP server; keys never in a trace |
| `test_activity.py` | the activity stream's events and their scrubbing |
| `test_shutdown.py` | a stop ends the open streams and the process within seconds |
| `test_guard.py` | the app is standalone: no reference to Drishti server code or addresses outside `vendor/`, nothing loaded from outside, no inline script or `eval`, the copyright header on every file, the 2500-line file cap, only the allowed libraries |
| `test_stream.py`, `test_streams.py` | the screen stream: the limits equal the vendored library's, every op passes its `streamProblems`, one skeleton per question; the live feeds of MCP streaming tools (offline mock tools, source order, progress) |
| `test_latest_level.py`, `test_theme_list.py`, `test_no_machine_paths.py` | every Sutra writer uses the latest Rachana language level and holds no level literal; one theme list (the vendored Elements'); no launcher, script, default or document names a machine folder |
| `test_perf_smoke.py` | the benchmark runs once and its numbers are produced (no threshold) |
| `test_browser.py`, `test_browser_raw.py` | Playwright: sign in, the top bar and footer, every theme, questions asked, panels painted, the raw views; no console error or CSP violation |
| `test_browser_charts.py`, `test_browser_stream.py` | every chart panel of the example prompts is laid out and holds data within seconds of publishing; the stream's skeleton, panels and done state in a browser, no layout jump, no Trusted Types violation |
| `test_browser_ticks.py` | ticks arrive, cells flash, rows update in place, a frozen tab costs nothing, heap and DOM stop growing (`GENUI_SOAK_SECONDS=600` makes it a ten-minute soak) |
| `test_browser_activity.py` | the sidebar: steps as they happen, spinner then tick or cross, repair lines, *Jump to latest* |
| `test_links_browser.py` | a trade id on a page is a link and follows the setting |

## 3. Run them

From the root of the repository, in the Python you prepared.

```bash
python3 -m pytest -q                                        # everything
python3 -m pytest -q tests/test_guard.py tests/test_auth.py # a quick first look: no browser, no Node.js
python3 -m pytest -q -k "drishti_live or links"             # the Drishti link tests
python3 -m pytest -q tests/test_browser_ticks.py            # one browser file
GENUI_SOAK_SECONDS=600 python3 -m pytest -q tests/test_browser_ticks.py     # the ten-minute soak
```

```powershell
py -3.13 -m pytest -q
$env:GENUI_SOAK_SECONDS = "600"; py -3.13 -m pytest -q tests\test_browser_ticks.py
```

`pytest` alone works too when it is the Python's own. The browser files are the slow ones and each starts a Chromium: run them **one job at a time**.
The benchmark itself (`perf/bench.py`, options in `perf/README.md`) is a measurement, not a test: `python3 perf/bench.py --quick --out <folder>` writes its
results into the folder you name.

## 4. What green looks like

- A last line of the form **`N passed, M skipped`**, with **no `failed` and no `error`**.
- Read the skips. Each prints its reason (*Node.js is not installed*, *playwright is not installed*, *mini-racer is not installed*). A skip is fine while
  you work; for a release **every file runs: install Node.js, Playwright's Chromium and `mini-racer` and rerun until the skip count is 0**.
- `test_guard.py` passes: a new file without the header, a link to an outside address in a page, an inline script or a document that names an address of a
  Drishti installation all fail it, by file name.
- After a run, `git status` is clean: no file written, nothing listening on a port.

## 5. The manual checks

Install ([DEPLOYMENT_GUIDE.md](DEPLOYMENT_GUIDE.md)), start it, then tick one column per operating system and browser tested.

| # | Check | Expected | Windows | Linux | macOS |
|---|---|---|---|---|---|
| 1 | `python run.py`; open the address | the sign-in page; it says the credential is a demo one | ☐ | ☐ | ☐ |
| 2 | sign in as `admin` / your password; a wrong password | the gallery; the wrong one is refused and you stay on the sign-in page | ☐ | ☐ | ☐ |
| 3 | **Ask a question:** type *What's the firm's 1-day 99% VaR today?* in the top box | a KPI with its change on the day paints; the tabs **Answer**, **Agent trace**, **Sutra**, **ViewModel**, **Data** are there | ☐ | ☐ | ☐ |
| 4 | the ladder: click examples 2 to 10 in turn | a table, a line chart, KPIs with bars, five drop-downs, cross-filtering, tabs with drill and actions, desk cards, the live monitor, the explain page; no red error | ☐ | ☐ | ☐ |
| 5 | a refinement: *now only EMEA*, *only the Rates desk*, *reset all filters* | the board repaints in place, new figures, same screen | ☐ | ☐ | ☐ |
| 6 | a question it does not know | a "what I can do" screen, not an error | ☐ | ☐ | ☐ |
| 7 | **Ticking tables:** example *Ticking: a trade blotter* | new trades enter at the top about every second, the fill climbs and flashes, the status changes in place; the desk filter works | ☐ | ☐ | ☐ |
| 8 | *Ticking: FX and rates prices*, *P&L by desk*, *limit alerts*, *an order book* | prices flash green and red; the banner follows the worst limit status; the ladder shows best bid, best ask and spread | ☐ | ☐ | ☐ |
| 9 | switch to another browser tab for a minute, come back | the table is current, no burst of old rows; in the activity monitor of the machine the tab used no CPU while hidden | ☐ | ☐ | ☐ |
| 10 | **Activity sidebar:** ask a question with the sidebar open | "Understanding the question...", each tool call with a spinner then a tick, its time and a one-line result, "Publishing board...", then "Done: <title>" | ☐ | ☐ | ☐ |
| 11 | a question whose first draft fails its check (the ladder's trace shows one) | a repair line "The check found 1 problem(s) ...", then the check again | ☐ | ☐ | ☐ |
| 12 | scroll the sidebar up while a question runs | the list stays put and **Jump to latest (n new)** appears; click it | ☐ | ☐ | ☐ |
| 13 | open a tool entry | its arguments, a result excerpt and its time; no key, token or password anywhere | ☐ | ☐ | ☐ |
| 14 | phone width (390 px) | the sidebar is a drawer at the bottom behind the **Agent activity** button; one column, no sideways scroll | ☐ | ☐ | ☐ |
| 15 | **The Drishti link banner, not configured:** `drishti.data_protocol` empty | no banner; a trade id opens this app's `/e/trade/<id>` page, which says "sample data" | ☐ | ☐ | ☐ |
| 16 | configured, **no token** in the environment | the banner "Drishti not reachable: using sample data" with the cause, also in the sidebar; `/api/drishti/status` answers `ok: false`; the screens still work on sample data | ☐ | ☐ | ☐ |
| 17 | configured with a **wrong** token | the banner names the refusal (`401`); the token is not in the banner, the log or the trace | ☐ | ☐ | ☐ |
| 18 | configured with a **good** `read` token | no banner; `/api/drishti/status` answers `ok: true`; trades and counterparties are Drishti's; a trade id opens Drishti's page at the address Drishti publishes | ☐ | ☐ | ☐ |
| 19 | `links.kinds: {trade: "https://trading.example.com/deal/{id}"}` | a trade id opens that address; a bad entry stops the start naming it | ☐ | ☐ | ☐ |
| 20 | the user menu: sign out; sign in as `viewer` | the viewer reads every screen, the action buttons are disabled | ☐ | ☐ | ☐ |
| 21 | the theme menu: each of the twelve themes | the chrome and the painted panels and charts switch together | ☐ | ☐ | ☐ |
| 22 | **Live agent** (`agent: live`, a model, its key in the environment) | the trace shows real model steps and a published board; with the key unset the start or the first question says which variable is missing | ☐ | ☐ | ☐ |
| 23 | **Remote MCP** (`mcp.mode: remote`) | `allowed_tools` limits what the trace shows; a refused tool names its code | ☐ | ☐ | ☐ |
| 24 | Ctrl-C (or stop the service) | the process ends within about five seconds, even with a board open | ☐ | ☐ | ☐ |
| 25 | the service restarts after a reboot | the sign-in page answers; `/healthz` is `ok` | ☐ | ☐ | ☐ |
