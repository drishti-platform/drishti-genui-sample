<!-- Copyright (c) 2026 Ashutosh Sinha. Proprietary. All rights reserved. -->
# Drishti GenUI Sample

A standalone, full-featured sample of **generative UI**: you ask a risk or banking question, a (mock) agent assembles a **Sutra** (a Rachana
screen description) with five MCP tools (and three that write the screen panel by panel), checks it, publishes it, and the page **paints a working dashboard**: charts, tables, drop-down
filters, drills, a live monitor, written explanations. Everything is synthetic. No model, no network, no Drishti server: FastAPI, plain
JavaScript, and the vendored Rachana and Drishti Elements libraries.

```
question --> mock agent (planner) --JSON-RPC--> mock MCP server (/mcp)
                                                 describe_data, search_fragments, get_fragment, check_sutra, publish_ui
                                                      |  publishes a BOARD: the Sutra + where its tables are read from
board page / <rachana-view> <--SSE-- board store     |
      |  compiles + paints the Sutra (vendored Rachana bundle + Elements painter)
      +--- Data Protocol (/rdp/data) ---> backend views: every figure is computed here, per filter, by the server
```

The page computes nothing: a drop-down is a Sutra **control**; its value is sent to the backend as a filter and every table is answered
again. A click on a bar sets a control the same way (cross-filtering). Rows never pass through the agent: `publish_ui` is given table
**sources**, and the page reads the rows itself.

## Run

You need Python 3.10 or later with the packages of `requirements.txt` (fastapi, uvicorn, pyyaml, jsonschema, jinja2) in the Python you run it with; the app never
installs anything. The libraries it paints with are vendored, so there is no build step and no network use.

```bash
pip install -r requirements.txt     # into the Python of your choice (already there? skip it)
python run.py                       # http://127.0.0.1:8765/     --port 9000, --host, --compiler v8|browser|auto
```

On Windows use `py -3.13 run.py`. Open the printed address, sign in (next section) and click an example. A line `mini-racer not installed ... falling back to the browser
check` at start is normal: the page then compiles the Sutra itself (see "Where the compiler runs"). Stop with Ctrl-C.

Settings are in `config.yaml` (product name, host, port, the mock business date, the seed, `compiler.server`); `GENUI_APP_PORT`,
`GENUI_APP_HOST`, `GENUI_APP_AS_OF`, `GENUI_APP_COMPILER_SERVER` override them. The product name and every name on the page come from the config.

## Guides

[Deployment](docs/DEPLOYMENT_GUIDE.md) (install, configure users, agent, model providers, MCP, the Drishti connection and per-kind links, run, verify, upgrade; Linux,
Windows and macOS; systemd, scheduled task, launchd; [the Windows walkthrough](docs/WINDOWS_DEPLOYMENT_1.2.2.md), numbered, PowerShell only, no `.exe`), [QA](docs/QA_GUIDE.md) (the test suites, what green looks like, the manual checks) and
[IDE](docs/IDE_GUIDE.md) (PyCharm, IntelliJ IDEA and VS Code, with the launchers in `run-configs/` and `drishti-genui-sample.code-workspace`); each also as a PDF beside it.

## Sign in

Everything but `/healthz` and the static assets needs a session (the pages, `/api/*`, `/mcp`, `/rdp`, the boards and their SSE). Open the app and sign in:

| User | Password |
|---|---|
| `admin` | `admin123` |
| `viewer` | `viewer123` (reads every screen; its action buttons are disabled) |

**This is a demo credential** that ships so the sample runs at once; it says so on the sign-in page. Change it in `config.yaml` (`auth.users`) before anyone else can
reach the app. The password is kept **in clear text** in `config.yaml` (an owner decision for this sample) and compared with `hmac.compare_digest`; it is never
logged or put in a page. The session is a signed (HMAC-SHA256) cookie `genui_session`: `HttpOnly`, `SameSite=Lax`, with an expiry (`auth.session_minutes`, default
480) and `Secure` when `auth.secure_cookie` is true (behind HTTPS). `auth.secret` signs it; empty means a random secret per start, so a restart signs everyone out.
Sign out from the user menu. CSRF: every `POST` must be same-origin (`Origin` or `Sec-Fetch-Site`), the sign-in form also carries a signed, time-limited token.
A browser or script that calls `/mcp` needs the cookie (sign in, then reuse it).

## The look: Drishti's

The chrome is the Drishti console's: the top bar (brand mark, product name, the question box where the command line is, the business-date chip, menus as
mega-panels, the theme menu, the user menu), the footer, the sign-in page, fonts, colours and spacing, and the **twelve themes** of its theme menu (Terminal,
Parchment, Blue, Wall Street, Green, Crimson, Crimson dark, Green Terminal, Crimson Terminal, Blue Terminal, Simple, Simple dark), remembered per browser. The style sheets, the
theme bootstrap script, Bootstrap and the brand files are **vendored unchanged** under `vendor/drishti-console-look/` (see `vendor/VENDOR.md`); the templates
(`templates/`, Jinja) are this app's own markup. The Elements theme tokens follow the chosen theme, so the painted panels and charts switch with it. Product
name, tagline and copyright come from `config.yaml` (`ui.default_theme` picks the starting theme). No Drishti server is needed and no Drishti Python is imported.
`python vendor/refresh.py --console-look <console checkout>` refreshes the look.

## What it shows: the ladder

The start page lists the examples as numbered cards, from one number to a full page. Click one, or type the question in your own words.

| # | Level | Question | What you get | Rachana |
|---|---|---|---|---|
| 1 | One number | What's the firm's 1-day 99% VaR today? | one KPI with its change on the day (`core/key-figure`) | 1.3 |
| 2 | A table | Show me the trades and positions with search and sort | searchable, sortable trade table (`core/data-table`) | 1.3 |
| 3 | A chart | Show VaR history for the last 250 days | one line chart (`core/series-line`) | 1.3 |
| 4 | KPIs, chart, table | How did each desk do today? P&L and top movers | P&L metrics, a bar per desk, a movers table | 1.3 |
| 5 | Drop-down filters | Give me a VaR dashboard I can filter by entity, desk, book, asset class and date | five dropdowns re-answer metrics, trend, ES/VaR by desk, limit use | 1.3 |
| 6 | Cross-filtering | Explore counterparty exposure by rating, sector and country | click a bar to filter the others, heat map, counterparty table | 1.3 |
| 7 | Tabs, drill, actions | Which limits are breached? Let me drill down and act on them | a tab per desk, firm-desk-book drill, acknowledge / raise actions, alert | 1.4 |
| 8 | A card per desk | Give me a card per desk with a status and a commentary | `group` with `each`, `prose`, `alert` | 1.4 |
| 9 | Live monitor | Monitor intraday P&L and limits live | desk monitor ticking over SSE, status chips, filters | 1.3 |
| 9+ | Ticking data (five cards) | live blotter, FX and rates prices, P&L by desk, limit alerts, order book | see "Live data" | 1.4 |
| 10 | A full explain page | Why did the Rates desk VaR jump yesterday? | KPIs, written explanation, bridge, contributors, scenario histogram, risk-factor heat map, trade timeline | 1.4 |
| bonus | Counterparty 360 | Counterparty 360 for ACME Bank | card, PFE profile, collateral, limits, ratings, news (many fragments) | 1.3 |
| bonus | Backtesting | How is the VaR model performing? Show backtesting and stress | exceptions, traffic-light zone, stress table | 1.3 |
| bonus | Liquidity | Do we meet the liquidity coverage ratio? | LCR against its floor, HQLA, outflows, surplus | 1.4 |
| bonus | Credit quality | How is the credit quality of the loan book? Show stages, PD, LGD and EAD | IFRS 9 stage mix, PD/LGD/EAD with expected loss | 1.4 |
| bonus | Genomics: cohort | Give me an overview of cohort ONC-1: samples, variants, the genes altered most and the pathways | cohort tiles, genes by altered samples, pathways, research-use note | 1.4 |
| bonus | Genomics: association | Which variants are associated with response? Show the Manhattan plot and the top hits | Manhattan plot, top hits, research-use note | 1.4 |
| bonus | Genomics: sequencing quality | How good is the sequencing quality of this call set? Show coverage and read depth | QC tiles, coverage per gene, read depth, research-use note | 1.4 |

Refinements keep working on the same screen: *now only EMEA*, *only the Rates desk*, *show 2026-12-02*, *reset all filters*; the board
repaints in place (a new version over SSE). Questions the agent does not match get a "what I can do" screen.

The **Agent trace** tab shows every tool call with its JSON-RPC request and result, and what the agent said between calls. The **Sutra** tab
shows the source (copy it). **Settings** shows and switches where `check_sutra` compiles, the theme (light, dark, others from the Elements
tokens) and the host actions you triggered (Acknowledge and Raise record a line; nothing else happens).

## The mock MCP server (`app/mcp.py`)

JSON-RPC 2.0 at `POST /mcp`: `initialize`, `ping`, `tools/list`, `tools/call` (batches and notifications too). The five tools are the Rachana
GenUI kit's, with the kit's contracts (`vendor/rachana/kit/schemas/*.json`) and the kit's code behind them (catalogue, checker, boards);
only the data is mocked: `describe_data` answers the bank's tables, `publish_ui` takes `{protocol, table}` sources for `/rdp/data`.

```bash
curl -s localhost:8765/mcp -H 'content-type: application/json' -d '{"jsonrpc":"2.0","id":1,"method":"tools/list"}'
```

## The mock agent (`app/planner.py`, `app/recipes.py`)

No model. `planner.answer(question)`: (1) deterministic intent matching (weighted regular expressions + word overlap with the example
question); (2) parameters from the words (legal entity or region, desk, book, date, counterparty, rating, sector, country, status, top N);
(3) the same sequence a model would run, each call through the MCP handler and recorded:
`describe_data` -> `search_fragments` per part (with the table shapes) -> `get_fragment` -> compose the `use:` blocks into the Sutra -> `check_sutra` -> repair
from the problems' `expected` names and check again -> `publish_ui`. Some first drafts carry a deliberate slip (a wrong column or table name) so
the trace shows a failed check and the repair.

**Add an example:** (1) add a view (a computed table) in `app/views.py` with `@view(name, title, columns, dims)`; (2) write a recipe in
`app/recipes.py`: build a `Draft` (controls, data entries with `d.where()`) and `b.part(d, "the need in words", entry, ...)` for each part (the fragment is found by search, never named), add an
`Example(...)` to `EXAMPLES` with a question, patterns and the tables it needs; (3) `pytest` checks it passes `check_sutra`, compiles and publishes.

**Use a real model instead:** keep `/mcp`, the boards, `/rdp` and the page; replace `planner.answer` with a model that is given `tools/list`
and calls `tools/call` on the same endpoint (any MCP client works), then returns `{board: {id, ...}, sutra, trace}` from `/api/ask`. The tools
refuse what they should (RGK codes) and say which names were expected, so a model repairs the same way the mock does.

## Live data

The mock Data Protocol host **ticks**. `app/ticks.py` holds a seeded, deterministic generator (`step()` is the n-th tick, computed from the seed and
the rate alone, so a run replays exactly) and a ticker that calls it `ticks.ticks_per_second` times a second. Each step returns one keyed patch per
table (`add`, `update`, `remove` by key, `top` for rows that go first); the host publishes them on `/rdp/data/changes` (Data Protocol 6 and 8).

```yaml
ticks:
  enabled: true          # false: the live tables keep their opening rows and do not tick
  ticks_per_second: 5    # 0.1 to 50 (env GENUI_APP_TICKS_PER_SECOND)
  seed_offset: 31        # the generator's seed is seed + this
  trades_window: 40      # trades kept in the blotter (older ones leave by key)
  alerts_window: 30
```

(The agent's limits stay under `live:`, as before; ticking data is `ticks:`.)

**The standard mechanism, no page script.** A Sutra names a live table as a data entry `{table: live_trades, live: true, key: [trade_id]}`; the
fragments' table parameter says `live: ok`; the Rachana runtime and Drishti Elements follow the table by key, apply each patch as one grid
transaction (only the changed cells repaint and flash green or red), put `top` rows first, keep a window and read again after a gap. `describe_data`
marks the ticking tables (`live: true`, `key`, `ticks_per_second`, and a line in `in-words` saying how to use them) and the MCP `initialize`
instructions and the live agent's system prompt say the same, so a model composes them with the same five tools.

| Table | Key | What ticks |
|---|---|---|
| `live_trades` | `trade_id` | a new trade about every second, then New to Booked to Confirmed; old trades leave |
| `live_prices` | `symbol` | six FX pairs and four rates (UST 2Y and 10Y, Bund 10Y, SOFR 3M): last, change, direction, bid, ask |
| `live_price_ticks` | `tick_id` | the last 60 ticks of each symbol, for a line (the sparkline) |
| `live_pnl_desks`, `live_pnl_total` | `desk`, `id` | P&L by desk, the firm total with best and worst desk |
| `live_limits`, `live_alerts`, `live_limit_summary` | `limit_id`, `alert_id`, `id` | limit use that drifts across 85 percent (Warning) and 100 percent (Breach); every status change adds an alert on top; a sentence for the banner |
| `live_depth` | `level` | an order book of UST 10Y: ten bid and ten ask levels |

**Examples** (the gallery's ticking cards; each has its question, its Sutra at the newest Rachana level (1.6) and the doc text, and the mock planner answers them with
fragments of `banking-risk`, `tools/br_spec_d.py`):

| Example | Question | You see |
|---|---|---|
| Ticking: a trade blotter | Show me a live trade blotter with new trades streaming in | new trades on top, the fill climbing (flashing as it ticks) and the status changing in place, a desk filter |
| Ticking: FX and rates prices | Show live FX and rates prices ticking up and down | prices with the change coloured up or down, a market filter, a line of the symbol you pick |
| Ticking: P&L by desk | Show live P&L by desk with the firm total updating | the firm total with best and worst desk, ranked desk bars, a desk table |
| Ticking: limit alerts | Alert me when limits cross their thresholds, live | a banner that follows the worst status, limit use with bars and status chips, an alert list newest first |
| Ticking: an order book (bonus) | Show the live order book depth for the 10 year Treasury | a price ladder with best bid, best ask and spread |

**Cost.** Only changed rows travel and repaint (the Elements grid applies a transaction per patch and paints on animation frames). Every table is
bounded (the windows above), so the host's rows and its change log do not grow: a test runs ten minutes of ticks (3000 at 5 a second) and checks that
the heap stops growing and that the patches, applied by key, reproduce the tables. With **no reader** on any ticking table the ticker generates
nothing; a hidden or put-away page closes its stream and opens it again when shown, so a hidden tab costs the server nothing.

## Live feeds from MCP streaming tools

An MCP streaming tool is not push: it is a bounded event log on the server, read with a signed cursor through ordinary `tools/call`s
(open the tool, `sajha_stream_read`, `sajha_stream_close`). It suits ones to tens of changes a second, 0.25 s to about 1 s late: never tick-grade. This app
follows such a feed as **a live table**, with the one live path it already has: the page reads the table from `/rdp/data` (snapshot, then keyed changes);
nothing in the Sutra or the page names the tool. **The app holds the subscription** (the host, with its own credential), never the browser: one upstream
subscription per table, shared by every reader, opened when the first reader reads and closed `linger` seconds after the last
(`drishti_rachana.live.mcp_stream`, the design is in Rachana's `docs/DESIGN.md`, "Live tables from MCP streams").

```yaml
mcp:
  streams:
    enabled: true            # off by default (env GENUI_APP_STREAMS=1)
    allowed_tools: []        # the tools it may follow; builtin: the offline mock feed fx_quotes_stream when empty
    max_feeds: 16            # upstream subscriptions (the server allows 20 per identity)
    max_stream_tables: 4     # on one board
    max_waiting: 4           # long-polling reads at once; over it, timed reads every `poll` seconds
    poll: 1.0
    linger: 30
    stale_after: 30
```

**Offline (builtin MCP).** With `enabled: true` the mock MCP serves three streaming tools of a real MCP server's shape over the existing ticker's data: `fx_quotes_stream`
(open: the state view, one row per symbol), `sajha_stream_read` and `sajha_stream_close` (and `sajha_stream_describe`). They run in this process on a private
seeded generator stepped by the clock: no thread, no network.

**Remote (an MCP server with streams on, SAJHA 8.22.0 or later, and the Rachana tool pack 0.4.0).** Set `mcp.mode: remote` as before and list the feeds:
`mcp.streams.allowed_tools: [hazards_earthquakes_stream]`. The app reaches them with a client of its own (its own session, so a long wait never holds the agent's
calls) and `mcp.allowed_tools` need not list them: the streaming tools and `sajha_stream_*` are never offered to the model, which only sees `describe_data`.

**The order of sources.** `describe_data` lists a feed first (`source-kind: sajha-stream`, `live: true`, `key`, `columns`; a shape, never an event), then a
live table, then a snapshot. An agent takes the first that answers the need: a streaming tool if one is found, otherwise a Data Protocol live table
(here the ticking `live_*` tables), otherwise a snapshot with no live. The mock planner does this (the example "Ticking: FX and rates prices" reads the feed
when one has the columns of `live_prices`, and says so in its trace), and the live agent's instructions say the same.

**Publishing.** The table source is `{stream: "<tool>", arguments?: {...}}`; the app makes it a live table of its host under the table's name (the same
name for the same feed and arguments; another feed under a name already taken is refused) and publishes the board with that table read from `/rdp/data`.
Refusals: `RGK-190` off or not allowed, `RGK-191` too many feeds or stream tables, `RGK-193` the feed could not be described or read, `RGK-110` a wrong source.
`GET /api/streams[?board=<id>]` answers each feed's `state`: **live**, **waiting** (with the reason: the source is down; the rows are kept), **stale** (no
message for `stale_after` seconds) or **off** (not configured, or not allowed), with `since`, `epoch` (how often it was read again from the state view after a gap
or an expired cursor) and `readers`. The board page and the main page show it as a calm chip ("feed: waiting: the source is not reachable"). A feed with more keys
than one server answer holds (200 rows by default) is refused with words, never shown in part. A table that is off, unknown or unreachable exists and is empty or
holds its last rows; the app still starts.

**Progress.** A remote tool that reports progress (`check_sutra` and `publish_ui` of the tool pack 0.4.0: "table limit_use fetched: 8 rows") sends it as
`notifications/progress` on a streamed answer; the app asks for it with a progress token and shows each step in the activity sidebar and keeps it in the tool's trace
entry (`progress`). A number and words, never a row.

## Agent activity sidebar

A column on the right of the ask page (a drawer at the bottom on a phone) shows what the agent does **while it does it**, for the mock agent and the live
model loop alike. The page names each question (`ask_id`), opens `GET /api/ask/<id>/events` (Server-Sent Events) and posts the question; every step is
published the moment it happens (`app/activity.py`):

- "Understanding the question..." and "Publishing board..." stages;
- each tool call with its name and a short argument summary and a spinner, then a tick or cross, its time and a one-line result
  (`check_sutra ... (cached) 8 ms`, `describe_data ... 12 sources`);
- a failed check as a repair line ("The check found 1 problem(s) ... I change only the lines named"), then the repeated check;
- the final line, "Done: <title>" or "Stopped: <reason>".

The newest entry scrolls into view; if you scroll up, the list stays put and **Jump to latest (n new)** appears. Each tool entry opens to its arguments,
a result excerpt and its time. Secrets are scrubbed from every event before it is stored or sent. **One event model:** an event is a trace entry plus a
`phase` (`start`, `end`), and the answer's **Agent trace** tab is the persisted copy of the same entries. `activity.mock_step_delay_ms` (default 120)
makes the mock agent pause before each tool call so its steps can be watched; the page is plain DOM in the app's own style (Drishti Elements has no
activity-list component yet: **Elements roadmap request**, an `activity-list` with running, ok and failed entries, collapsible details and a follow-the-newest scroll).

## Use a real model and MCP server

Three independent choices in `config.yaml`: the **agent**, the **model** behind it and the **MCP server** that supplies the tools. The defaults
(`agent: mock`, `mcp.mode: builtin`) need no model, no key and no network, exactly as before.

| Setting | Values | Meaning |
|---|---|---|
| `agent` | `mock` (default), `live` | `mock`: the built-in planner (`app/planner.py`). `live`: a tool-using model loop (`app/agent.py`): the model gets the question and the MCP tools, calls them, writes a Sutra, checks it with `check_sutra`, repairs it from the problems named, and publishes it with `publish_ui`. The trace shows every real step. |
| `model.provider` | `anthropic`, `openai`, `openai_compatible`, `mock` | One provider abstraction (`app/llm.py`, after sajhamcpserver's `LLMProvider` / `LLMModel`). `openai_compatible` covers Ollama, LM Studio, OpenRouter, Groq and vLLM. |
| `model.model`, `base_url`, `max_tokens`, `temperature`, `timeout` | | Anthropic defaults to `claude-sonnet-5-5` (`claude-opus-5-5`, `claude-haiku-5-5` also work). |
| `model.api_key_env` | an environment variable NAME | The key is read from that variable. A key written in the file is refused; keys and header values are scrubbed from every trace, error and the admin page. |
| `live.max_steps`, `max_tokens`, `max_repairs` | 14, 60000, 3 | The budget of one question; the agent stops with a clear message when one is spent. |
| `mcp.mode` | `builtin` (default), `remote` | `builtin`: this app's five mock tools in process. `remote`: an external MCP server over streamable HTTP (JSON or event-stream answers, session id kept). |
| `mcp.url`, `headers`, `timeout`, `allowed_tools`, `data_origins` | | `headers` values name environment variables: `Authorization: "Bearer ${SAJHA_TOKEN}"`. `allowed_tools` limits what the model sees. `data_origins` lists the data hosts a remote's table sources point to. |

The agent and the MCP server are independent: a live model works with the builtin tools or a remote server. The **mock agent needs the builtin tools**
(it builds screens from this app's own mock tables), so `agent: mock` with `mcp.mode: remote` is refused with a message that says so.
With a remote server the Sutra it publishes is checked and published here as well, so the screen is always painted by this app's vendored Rachana
and Elements; the app still needs no Drishti. **Agent, model and MCP** (Settings menu, `/admin`, administrators) shows the active agent, model and
MCP with a health ping that spends no tokens and shows no secret.

**Anthropic**

```yaml
agent: live
model: {provider: anthropic, model: claude-sonnet-5-5, api_key_env: ANTHROPIC_API_KEY}
```
```bash
export ANTHROPIC_API_KEY=...        # set it in your shell, never in the file
python run.py
```

**A local Ollama** (no key; pull a model that supports tools first, for example `ollama pull llama3.1`)

```yaml
agent: live
model: {provider: openai_compatible, model: llama3.1, base_url: "http://localhost:11434/v1", timeout: 300}
```

**sajhamcpserver with the Rachana GenUI tool pack** (tools served at its MCP endpoint)

```yaml
agent: live
model: {provider: anthropic, model: claude-sonnet-5-5, api_key_env: ANTHROPIC_API_KEY}
mcp:
  mode: remote
  url: "http://localhost:3002/mcp"
  headers: {Authorization: "Bearer ${SAJHA_TOKEN}"}
  allowed_tools: [describe_data, search_fragments, get_fragment, check_sutra, publish_ui]
  data_origins: ["http://localhost:3002"]       # where its tables' Data Protocol hosts answer
```

`GENUI_APP_AGENT=live` switches the agent without editing the file. Small models write weaker Sutras; the check and repair loop is what makes them usable,
and `live.max_repairs` bounds it.

## Where the compiler runs

The Sutra compiler is the vendored Rachana JavaScript bundle (TeaVM build). The **browser** always compiles and paints with it. For the
mock MCP's `check_sutra`, **one setting** (`compiler.server` in `config.yaml`, `GENUI_APP_COMPILER_SERVER`, `--compiler`, or Settings):

| Mode | Behaviour |
|---|---|
| `v8` (default) | the bundle runs on V8 through `mini-racer`, as the kit's `drishti_rachana.engine` does. Without `mini-racer` the app still starts, prints `mini-racer not installed: run \`pip install mini-racer\` to compile on the server; falling back to the browser check`, and uses the browser mode |
| `browser` | the server runs only the kit's safety rules (RGK). The open page compiles the Sutra on the vendored bundle and posts the verdict to `/api/compiler/result`; the agent trace shows it and the `check_token` follows from it. With no page open the check is the RGK rules alone (RGK-150 warning) |
| `auto` | `v8` when `mini-racer` is importable, else `browser` |

The header chip shows the mode in use; Settings switches it at run time. Nothing is installed for you.

**One shared, warm V8.** The bundle is loaded once at start-up into a single isolate, warmed with a first compile and shared by every thread under a
lock (a compile is tens of milliseconds, so the lock costs less than an isolate and its 1 to 2 seconds per worker thread). The status shows
`v8_start_ms` and `v8_warm_ms`. The browser fallback (no `mini-racer`) is pushed the compile request over the SSE stream at once, and the page loads its
compiler as soon as it opens.

**Compiled Sutras are reused.** The compile verdict (problems and plan) is kept under the SHA-256 of the Sutra text, file name, language level, the
Rachana build, the Elements version and the content of the fragment libraries it reads; a change to any part is a different key. It is an LRU
(`compiler.cache.max_entries`, default 256). On a hit the compile and check are skipped and the trace says `check_sutra ... (cached)` with the time;
**data is never cached**: a board reads current rows from the data host every time. At start-up the gallery examples are compiled in the background
(`compiler.cache.prewarm`; server V8 only), so a first click is a hit. Library recipes are not pre-compiled.

## The fragment library

The agent composes every screen from **fragments**, never from a recipe that names them. The catalogue it searches is **239 fragments in eleven libraries**: the vendored
Rachana libraries `core` 1.5.0 (46), `finance` (57), `ops` (7), `ai` (5), the domain libraries `market-risk` (9), `credit-risk` (10), `liquidity` (7), `regulatory` (8),
`treasury` (8) and `genomics` (35), and this app's own **`banking-risk`** (47, `app/fragments/banking-risk/`, language level 1.6):
VaR/ES strip, limit gauge, VaR trend with its limit, VaR by desk, P&L bars and waterfall, top movers, backtest chart and traffic light, stress table, exposure by
rating/sector/country and heat map, PFE profile, collateral summary, counterparty card and table, limit breach list with row actions, limit hierarchy, desk tabs
and desk cards, risk-factor heat map and ladder, LCR, credit stage mix, PD/LGD/EAD, live desk monitor, explain note, and more. Each has a full `doc:` block (what it
shows, when to use it and not, the data contract, parameters, events, `aggregates`, what it combines with, an example question), an example Sutra and a golden ViewModel,
and passes Rachana's library gate (`tools/build_banking_risk.py` writes the library from `tools/br_spec_a.py` and `br_spec_b.py` and runs the gate when the Rachana jars
are at hand). The **Fragment library** page (menu Examples) lists every fragment by library with its doc and a rendered example. The count is recorded in
`tests/test_fragments.py`.

How a screen is composed: a recipe in `app/recipes.py` is only a **layout hint** (dropdown controls, data entries and filters, and parts written as a need in words with
a width). For each part the agent calls `search_fragments` over all libraries with the words and the shape of the entry's columns, takes the best-ranked fragment that
is written at the Sutra's language level or below (levels add) and whose parameters the columns cover (a value the layout gives counts), reads it with `get_fragment`, and writes the `use:` from the mapping the search returned.
The trace shows each search (its ranked results) and the fragment chosen. The Sutras are written at the **newest Rachana level** (1.6 now; read from the vendored Rachana) and use fragments of any level up to 1.4 (the 1.3
fragments of finance, ops, core and genomics too). **banking-risk is the incubator**: where a domain library (`market-risk`, `credit-risk`, `liquidity`, `regulatory`,
`treasury`) has a fragment that fits as well (its score within 88% of the best fit), the planner takes the domain library's; otherwise banking-risk's stands. A fragment
that lacks the event a screen wires (the exposure bars' `group`) is passed over, visibly.

The ranker's newer features are used: every banking-risk fragment carries `questions` (the ranker gives a request close to one a bonus) and `combines-with`
(`tools/br_spec_c.py`). A page-shaped question (dashboard, monitor, 360, overview, page, review) first searches `kind: recipe` for a page template; its slots'
suggestions, and the `combines-with` partners of every fragment already picked, win a near tie when a second fragment is chosen (the trace says so). Two fragments whose
panels share an id (both have a `note`) get an `as:` name. The live monitor's views carry the `live` attribute, so a board follows `/rdp/data/changes` for its live tables.

## Level 1.4 and the painter

The vendored Drishti Elements (tag `v3.9.0`) paints all of Sutra contract 1.5: `group`, `prose`, `alert`, images and page states, **row actions**, a cell's
**`sub`**, icons, route links, overlays, the new form fields and the form answer. There is **no stopgap painter** any more. Example 7 uses real row actions
(Acknowledge on every limit, Raise to risk manager on the breached ones, both `requires: limits.act`), a `sub` line under each limit and a form that posts to the mock backend.

The page is the host of the painter and gives it the hooks of contract 1.5 (`static/host.js`):

| Hook | What this app does |
|---|---|
| `options.links.route(ref)` | a route link of a Sutra becomes an address of this app (`home`, `examples`, `fragments`, `board`, `example`, `ask`); a route it has no page for is said in a toast |
| `options.host.allowed(requires)` | a role check from the signed-in user: `config.yaml` `auth.roles` maps a role to permissions (`*`, a family `limits.*`, or a name). `admin` may do everything; the demo user `viewer` / `viewer123` reads but its action buttons are disabled |
| `options.host.post(req)` | a form's submit or cancel is answered with a `FormAnswer`: the runtime's own checks and effects, then the mock backend's rules (`POST /api/forms/<board>/<panel>`: the note form needs 10 characters) and its notice |
| `options.overlay(id)` | the panels of an overlay a Sutra opens (the ones the ViewModel holds). The mock agent's own Sutras open no overlay: the kit's safety rule RGK-133 forbids a generated Sutra to open one; Sutras written by a host (library examples) may |
| `host.file` | refuses politely: this sample takes no files |

The app keeps its own Jinja chrome; it does not use the Elements `Shell`. (The vendored `<rachana-view>` hands the painter only some hooks, so `static/host.js` adds the rest to
the painter's own options object when the view is ready.)

## Entity links

A trade id, a counterparty, a desk, a book, a legal entity, a limit, a gene or a variant on any screen is a link. Nobody writes the link:

1. **Kinds come only from the data host.** `app/entities.py` declares, once, which columns hold ids of which kind (`ref: {kind}` or `ref: {kind, id: <id column>}` for a label column).
   The table schemas of `/rdp/data` carry them and `describe_data` repeats them, so the agent sees which columns are linkable. The agent never writes a kind or an address:
   the kit's `check_sutra` refuses a `link(...)`, a mapping with `kind`/`id`, or an address built from a column (RGK-135). A Sutra at level 1.4 (the planner writes 1.4) makes a link of every `ref` cell.
   A label column's `id` sibling must be read by the fragment (the data client only asks for the columns a Sutra uses), so a limit's name is its id (`Desk` or `Desk/Book`).
2. **The link map** `GET /rdp/data/links` (named in the base document) says where a kind opens: the kit's `register_link` with the pattern of `config.yaml` `links.entity`
   (default `{base}/e/{kind}/{id}`), `ETag` (the version hash), `Cache-Control: private, max-age=300`, `304` on `If-None-Match`; `{base}` is the origin the reader used.
3. **Without Drishti** every kind opens the app's own detail page `/e/<kind>/<id>`: the record from the mock data.
4. **With Drishti**: see "Connect to Drishti" below: the link map and the entity rows both come from Drishti, with a token.
5. **In the page** `<rachana-view>` holds the resolver for its data host's map; `static/host.js` only adds Drishti's map as `view.linkResolver` and also feeds the sample's own map, so a
   board of inline rows (which carries no `ref`) resolves any link value it holds. A guard test fails on a `/v/` pattern or an `http` URL in app code.

### Connect to Drishti

1. **Make a token.** In the Drishti console open **My account -> API tokens** and make a personal API token with the scope `read` (nothing else is
   needed). It is sent as `Authorization: Bearer drk_<id>_<secret>` and acts as its owner, with the owner's roles and masks; revoke it there to cut the
   sample off. Without a token the server answers `401 DRS-5010 missing bearer token`.
2. **Give it to the app as an environment variable**, never in a file: `export GENUI_APP_DRISHTI_TOKEN=drk_...` (the name is the setting
   `drishti.token_env`; the app reads the variable named there). The token is sent on every Drishti call and is never logged, traced or shown.
3. **Point the app at Drishti**: `drishti.data_protocol: http://<drishti-server>:<api port>/api/v1/rdp` in `config.yaml`, or
   `GENUI_APP_DRISHTI_DATA_PROTOCOL` (the server's API port, not the console's).
4. **What changes.** The entity rows of the app's tables (trades, counterparties, books and desks, the tables named under `drishti.tables`, each a
   `POST {base}/tables/<table>/query`) come from Drishti, so the ids are real and Drishti's link map applies: a trade opens Drishti's trade page.
   Columns Drishti does not carry (VaR, exposure, P&L) are 0 on those rows; the app never invents a number for a real record. Change
   `drishti.tables` if your Drishti's columns have other names. With no Drishti set, everything is the sample data and nothing changes.
5. **Never silent.** If Drishti is set but refuses the token, does not answer or has no usable data, the page shows a banner (and the activity
   sidebar a line) "Drishti not reachable: using sample data" with the cause (for example `Drishti refused the token (401 ...)`), `GET /api/drishti/status`
   answers `{configured, ok, message}`, and the app falls back to the sample data. The sample's own detail page says "sample data" on a mock record.
6. **Per-kind targets.** `links.kinds` in `config.yaml` sends a kind anywhere, for example trades to a trading system:
   `trade: "https://trading.example.com/deal/{id}"`. A template is an http(s) address with only `{kind}`, `{id}` (URL-encoded as one path segment) and
   `{base}` (this app's own address) in it; a bad entry or an unknown kind stops the start with a message. An entry wins over Drishti's link map,
   which wins over the sample's own page.

## Raw views of an answer

Like the Drishti screens, every answer has, beside **Answer** and **Agent trace**:

- **Sutra**: the text as the agent wrote it, with its `use:` fragments. **Sutra expanded**: the same Sutra with every use written out as the panels it makes. The compiler has no text
  form of its own expansion, so `app/expand.py` writes the fragments out from their source following the language's rules; `tests/test_anatomy.py` compiles the expanded text for
  every example and requires the same ViewModel panels as the written text.
- **ViewModel**: the compiled JSON the renderer draws, as it is now.
- **Data**: every table the screen reads, with its columns and types, the filter applied (the controls' values and the filter the plan sends), and **JSON** and **CSV** download.
  The rows are read again from the backend with the same query the screen's plan made (all columns), so the figures are what the backend computed. A live table moves between reads.
- **A menu on every panel** (the vertical dots in its header): **Show Sutra** (the use as written and the panel as expanded) and **Show data** (the tables that panel reads, same view as the Data tab).

## Genomics (research display only)

Three more questions use the `genomics` library, with synthetic data (`app/genomics.py`: invented gene symbols, plausible figures, no real person or study), each ending with the
library's research-use note: a **cohort overview**, an **association study** (Manhattan plot and top hits) and **sequencing quality** (call-set metrics, coverage, read depth).

## Streaming the answer (framed streaming: Rachana 1.6.0 with Elements 3.9.0)

**Needs Elements 3.9.0 and the Rachana 1.6.0 bundle on V8** (`compiler.server: v8`, `pip install mini-racer`). The screen is drawn **panel by
panel while the agent writes it**: the reader sees the head, the places of the panels that are coming, then each panel the moment it is whole. The agent
writes the screen with three MCP tools of the Rachana tool pack (the same ones a real MCP server offers), which Rachana's `StreamAssembler` serves:

| Step | The agent calls | The reader sees (the painter's `STREAM_OPS`) |
|---|---|---|
| 1 | `begin_ui {head, plan, tables, title}`: the head is a Sutra **without `panels:`**, the plan the panels that are coming | `paint`: the title; `skeleton`: a place per planned panel, with the height of its kind (Core's), so nothing below moves |
| 2 | `add_panel {board, panel}`, once per panel, exactly as it stands under `panels:` (or one `use:` of a fragment) | `panel-add` (or `panel-replace` for a panel sent again) with the datasets it reads, so a grid or a chart is drawn at once |
| 3 | `end_ui {board}` | `done` (places nobody filled go, the busy mark clears); the whole Sutra is compiled once, the board published, and the settled screen takes the stage's place |
| a refused frame | the call answers its **problems** (code, place, path, expected): the agent mends that panel and sends it again with the same id | nothing changes; after three refusals the panel's place says so in words and the stream goes on |

Each step's `ops` travel from the server to the question's activity stream (`/api/ask/<id>/events`) as events of kind `screen`, **as the call happens**
(`app/stream.py`, the kit's sink `framed.add_sink`); the page (`static/stream.js`) asks the library's own `streamProblems` before it sends an op to the
painter and reports a refusal in words (`#problem`). This app **makes no op of its own** except the words of a failure (`error`); nothing is replayed from a
finished view: before this change the page rebuilt `panel-add` ops from the settled ViewModel, which is gone.

The **mock agent** writes real frames offline: after `check_sutra` passes, its Sutra is cut into the head, the plan (the panels with their fragments written
out, so each has its id) and one frame per panel, and the calls show in the trace and the sidebar. The **live agent** is given the three tools in its system
prompt and writes the same way; it ends when `end_ui` publishes (or `publish_ui` does). A table of this app's own Data Protocol host travels with its panel as
the rows of the view as it opens (the kit's `framed.set_row_source`); the settled screen reads it again with the filters of its controls.

**Limits** are Rachana's, inside the painter's: 60 panels (`config.yaml` `stream.max_panels`), a head of 32 KB, a panel of 16 KB, 64 KB in all, 30 s quiet,
5 minutes in all, three sends of one panel. Error words are cut to 500 characters. `stream.enabled: false` removes the three tools and paints the answer at once.

**When streaming is not possible** (the compiler is the browser check, or the vendored bundle is older than Rachana 1.6.0) the agent is not given the three
tools and publishes the whole screen with `publish_ui` after the same check: the answer appears at once, as before this feature. A remote MCP server's stream
would not reach this page, so the three tools are not offered in `mcp.mode: remote` either. (The bundle vendored is Rachana 1.7.0 (unreleased, branch `i10/develop`), language level 1.6; the tests use `tests/stream_engine.py`, a stand-in of the bundle's stream call that draws real panels from a real
compile.)

**Links intact, embedded in place.** A streamed panel is the painter's own frame: the stage takes the host hooks and the link resolver of the settled screen,
so a link in a streamed panel goes where the settled screen's goes. The stage is part of the answer pane; no window opens. The settled `<rachana-view>` is laid
out (not shown) while the stage draws, then replaces it. **Grids and live tables** set no row model: Elements 3.9.0's default (columnar) applies.

**Trusted Types.** Elements 3.9.0 has one policy, `drishti-elements`, for every HTML sink. `config.yaml` `security.trusted_types` is `report` (default: the
header `Content-Security-Policy-Report-Only: require-trusted-types-for 'script'; trusted-types drishti-elements`, violations are `securitypolicyviolation`
events, which the browser tests turn into failures), `enforce` (the same directive added to the page's policy) or `off`.

### Maintainer notes: re-vendoring from release tags

The libraries are vendored from release **tags**, never branches (the 1.2.2 vendoring was made from the release commits of Rachana 1.7.0 and Elements 3.8.1, which the tags `v1.7.0` and `v3.8.1` name; `vendor/VERSIONS.json` names the commits): check out the tag of drishti-rachana and `v3.8.1` of drishti-elements (a worktree is fine), then
`python vendor/refresh.py --rachana <rachana checkout> --elements <elements checkout>` (no `--as-version`: the tag numbers itself). `vendor/VERSIONS.json` names
both tags and commits; update `vendor/VENDOR.md` from it, the pins in `tests/test_anatomy.py`, and run the tests, then the browser tests through `$DRISHTI_HEAVY`
(`$DRISHTI_HEAVY pytest tests/test_browser.py tests/test_browser_stream.py -n 4`).

**A host that streams** paints the whole view again when the stream's end says `matched: false` (the panels sent do not match the screen the agent ends with). This app
always does: when the answer arrives the settled `<rachana-view>` replaces the stream's stage, so the screen is the one the agent published, whatever was streamed.

**Trusted Types and `share`.** The page uses `drishti-elements`, the one policy name of Elements 3.9.0, and no `share: true` (the shared events worker is the one
Elements worker that an enforcing policy refuses; the data and graph workers fall back to the page's thread).

## Vendored libraries (`vendor/`)

Everything the page loads comes from this folder (no CDN): see [vendor/VENDOR.md](vendor/VENDOR.md) (each item, source, commit, licence).
`vendor/refresh.py --rachana <checkout> --elements <checkout> --console-look <checkout> [--as-version X.Y.Z]` re-vendors them mechanically (every library of the Rachana checkout is taken; `--as-version` names the Elements folder for a build the train has not numbered yet).

## Tests

```bash
pytest                        # from this folder
```

`tests/`: live feeds (`test_streams.py`: the mock streaming tools, the follower, source order, publish, progress; no network); ticking data (`test_ticks.py`: generator determinism, rate, ten-minute bounds, host tables, the five examples, the compile cache; `test_browser_ticks.py`: ticks arrive, flash, in-place updates, a frozen tab, heap and DOM growth; `GENUI_SOAK_SECONDS=600` for a ten-minute soak), the activity stream (`test_activity.py`, `test_browser_activity.py`); the screen stream (`test_stream.py`: limits equal the vendored library's, every op passes its `streamProblems` in Node, one skeleton per question, no HTML sinks; `test_browser_stream.py`: skeleton, panels, done, error, no layout jump, no Trusted Types violation); each example's question produces a Sutra that passes `check_sutra`, compiles and publishes; the MCP JSON-RPC contract; the data
endpoints (filters computed on the server, live ticks); both compiler modes (`v8` tests skip with a reason when `mini-racer` is missing; the
`browser` mode runs with a stand-in page); the guard (no reference to Drishti server code or URLs outside `vendor/`, no CDN, no inline script,
headers, size cap); entity links (`ref` in schemas and `describe_data`, the link map and its ETag/304, the detail pages, Drishti's map merged per kind against a fake Drishti, RGK-135, and a browser test that a trade id is a link and follows the setting; the guard forbids address patterns in app code); sign-in (good and bad, protected routes, sign-out, cookie flags, CSRF); the fragment library (doc quality of every fragment, hashes, the Rachana gate when the jars are at hand, every example compiles, each example's fragments found by search and ranked at the top); and Playwright tests that sign in, check the Drishti top bar and footer, switch every theme, ask questions, check the panels paint and render the library page, with no console errors or CSP violations. Node.js (used by the tests to stand in for the page's compile) and Playwright with a browser are
needed by those tests only; the application itself needs neither.

Security of the page: strict Content-Security-Policy (`script-src 'self'`, no inline script, no `eval`), every string from the server set with `textContent`.

## Layout

```
run.py  config.yaml  requirements.txt  pytest.ini  LICENSE  README.md  drishti-genui-sample.code-workspace
run-configs/ the IDE launchers (PyCharm and IntelliJ)   docs/ the deployment, QA and IDE guides (and PDFs)
app/        main.py (routes) auth.py (sign-in) web.py (pages, themes, menus) fragments_api.py fragments/banking-risk/ (own library) mcp.py (JSON-RPC) planner.py (mock agent) agent.py (agent choice, live loop) llm.py (model providers) mcpclient.py (builtin / remote MCP) redact.py (secrets) recipes.py (examples) sutra.py (Sutra builder) views.py (computed tables, Data Protocol host)
            streams.py (live feeds from MCP streaming tools) streamtools.py (the offline mock streaming tools)
            ticks.py (the ticking generator and ticker) entities.py (ref kinds, link registry, detail records, Drishti's map) mockdata.py (synthetic, seeded) genomics.py (synthetic genomics) expand.py (fragments written out) compiler.py (v8 / browser / auto) config.py
templates/  base, topbar, footer, theme menu, login, index, board, fragments (Jinja)
static/     activity.js (the activity sidebar) app.js app.css chrome.js fragments.js board.js board-page.js compile-agent.js host.js raw.js
tools/      build_banking_risk.py br_spec_a.py br_spec_b.py (write and gate the banking-risk library)
vendor/     drishti-console-look/  drishti-elements/<version>/  rachana/{js,python,kit,libraries,spec}  VENDOR.md  VERSIONS.json  refresh.py
tests/      pytest suite (test_live.py: the live agent against a fake model server and a fake MCP server)
```
