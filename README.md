<!-- Copyright (c) 2026 Ashutosh Sinha. Proprietary. All rights reserved. -->
# Drishti GenUI Sample

A standalone, full-featured sample of **generative UI**: you ask a risk or banking question, a (mock) agent assembles a **Sutra** (a Rachana
screen description) with five MCP tools (and three that write the screen panel by panel), checks it, publishes it, and the page **paints a working dashboard**: charts, tables, drop-down
filters, drills, a live monitor, written explanations. Everything is synthetic. No model, no network, no Drishti server: FastAPI, plain
JavaScript, and the vendored Rachana and Drishti Elements libraries.

The parts that need more than a paragraph (the mock MCP server and agent, live data and feeds, a real model, the compiler, the fragment library, entity links, streaming the answer) are in [docs/REFERENCE.md](docs/REFERENCE.md).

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
Windows and macOS; systemd, scheduled task, launchd; [the Windows walkthrough](docs/WINDOWS_DEPLOYMENT.md), numbered, PowerShell only, no `.exe`), [QA](docs/QA_GUIDE.md) (the test suites, what green looks like, the manual checks) and
[IDE](docs/IDE_GUIDE.md) (PyCharm, IntelliJ IDEA and VS Code, with the launchers in `run-configs/` and `drishti-genui-sample.code-workspace`); each also as a PDF beside it. The reference for everything else: [docs/REFERENCE.md](docs/REFERENCE.md).

## Sign in

Everything but `/healthz` and the static assets needs a session (the pages, `/api/*`, `/mcp`, `/rdp`, the boards and their SSE). Open the app and sign in:

| User | Password |
|---|---|
| `admin` | `admin123` |
| `viewer` | `viewer123` (reads every screen; its action buttons are disabled) |

**This is a demo credential** that ships so the sample runs at once; it says so on the sign-in page. Change it in `config.yaml` (`auth.users`) before anyone else can
reach the app. The password is kept **in clear text** in `config.yaml` (a choice made for this sample) and compared with `hmac.compare_digest`; it is never
logged or put in a page. The session is a signed (HMAC-SHA256) cookie `genui_session`: `HttpOnly`, `SameSite=Lax`, with an expiry (`auth.session_minutes`, default
480) and `Secure` when `auth.secure_cookie` is true (behind HTTPS). `auth.secret` signs it; empty means a random secret per start, so a restart signs everyone out.
Sign out from the user menu. CSRF: every `POST` must be same-origin (`Origin` or `Sec-Fetch-Site`), the sign-in form also carries a signed, time-limited token.
A browser or script that calls `/mcp` needs the cookie (sign in, then reuse it).

## Corporate sign-in (OpenID Connect)

The app has no identity-provider client of its own. For single sign-on with your organisation's identity provider, run it behind a sign-in
proxy that names the signed-in person. [examples/oidc/oauth2-proxy.cfg](examples/oidc/oauth2-proxy.cfg) is an example for oauth2-proxy, which your platform team
installs; this repository does not ship it.

```
browser --https--> sign-in proxy (OpenID Connect) --http, same machine--> the app on 127.0.0.1:8765
```

1. Register a confidential client with your identity provider, with the redirect address `https://<your host>/oauth2/callback`.
2. Copy the example file and replace the issuer, client id, redirect address, allowed domain and certificate paths.
3. Set the two secrets in the proxy's environment, never in a file of this repository: `OAUTH2_PROXY_CLIENT_SECRET` (from the
   registration) and `OAUTH2_PROXY_COOKIE_SECRET` (32 random bytes).
4. In `config.yaml` keep `host: 127.0.0.1`, so the app is reachable only through the proxy; set `public_url` to the proxy's address,
   `auth.secure_cookie: true`, and name the proxy:

   ```yaml
   auth:
     trusted_proxy:
       addresses: ["127.0.0.1"]          # the address the proxy connects from; empty (as shipped): no header is believed
       user_header: X-Forwarded-Email
       default_role: viewer
       roles: {"alice@example.com": admin}
   ```

5. Remove the demo users (`auth.users: []`), then start the app (`python run.py`) and the proxy (`oauth2-proxy --config oauth2-proxy.cfg`).

A person signs in once, at the identity provider. The app takes the name from the header only on a connection from a listed address; the
same header from any other address is ignored. The role comes from `trusted_proxy.roles`, else `default_role`, and `auth.roles` says what
a role may do. Signing out is the proxy's (`/oauth2/sign_out`).

Every process that can connect from a listed address can name any person. With `127.0.0.1` that is every process on the machine: use a
machine that runs only the proxy and the app. Start the app with `run.py`; if you start it with another server command, turn that
server's forwarded-header handling off (`uvicorn --no-proxy-headers`).

## The look: Drishti's

The chrome is the Drishti console's: the top bar (brand mark, product name, the question box where the command line is, the business-date chip, menus as
mega-panels, the theme menu, the user menu), the footer, the sign-in page, fonts, colours and spacing, and the **twelve themes** of its theme menu (Terminal,
Parchment, Blue, Wall Street, Green, Crimson, Crimson dark, Green Terminal, Crimson Terminal, Blue Terminal, Simple, Simple dark), remembered per browser. The style sheets, the
theme bootstrap script, Bootstrap and the brand files are **vendored unchanged** under `vendor/drishti-console-look/` (see `vendor/VENDOR.md`); the templates
(`templates/`, Jinja) are this app's own markup. The Elements theme tokens follow the chosen theme, so the painted panels and charts switch with it. Product
name, tagline and copyright come from `config.yaml` (`ui.default_theme` picks the starting theme). No Drishti server is needed and no Drishti Python is imported.
`python vendor/refresh.py --console-look <console checkout>` refreshes the look.

## What it shows: the ladder

The start page lists the examples as numbered cards, from one number to a full page. Click one, or type the question in your own words. Every Sutra is
written at the newest Rachana language level of the vendored bundle.

| # | Level | Question | What you get |
|---|---|---|---|
| 1 | One number | What's the firm's 1-day 99% VaR today? | one KPI with its change on the day (`core/key-figure`) |
| 2 | A table | Show me the trades and positions with search and sort | searchable, sortable trade table (`core/data-table`) |
| 3 | A chart | Show VaR history for the last 250 days | one line chart (`core/series-line`) |
| 4 | KPIs, chart, table | How did each desk do today? P&L and top movers | P&L metrics, a bar per desk, a movers table |
| 5 | Drop-down filters | Give me a VaR dashboard I can filter by entity, desk, book, asset class and date | five dropdowns re-answer metrics, trend, ES/VaR by desk, limit use |
| 6 | Cross-filtering | Explore counterparty exposure by rating, sector and country | click a bar to filter the others, heat map, counterparty table |
| 7 | Tabs, drill, actions | Which limits are breached? Let me drill down and act on them | a tab per desk, firm-desk-book drill, acknowledge / raise actions, alert |
| 8 | A card per desk | Give me a card per desk with a status and a commentary | `group` with `each`, `prose`, `alert` |
| 9 | Live monitor | Monitor intraday P&L and limits live | desk monitor ticking over SSE, status chips, filters |
| 9+ | Ticking data (five cards) | live blotter, FX and rates prices, P&L by desk, limit alerts, order book | see "Live data" |
| 10 | A full explain page | Why did the Rates desk VaR jump yesterday? | KPIs, written explanation, bridge, contributors, scenario histogram, risk-factor heat map, trade timeline |
| bonus | Counterparty 360 | Counterparty 360 for ACME Bank | card, PFE profile, collateral, limits, ratings, news (many fragments) |
| bonus | Backtesting | How is the VaR model performing? Show backtesting and stress | exceptions, traffic-light zone, stress table |
| bonus | Liquidity | Do we meet the liquidity coverage ratio? | LCR against its floor, HQLA, outflows, surplus |
| bonus | Credit quality | How is the credit quality of the loan book? Show stages, PD, LGD and EAD | IFRS 9 stage mix, PD/LGD/EAD with expected loss |
| bonus | Genomics: cohort | Give me an overview of cohort ONC-1: samples, variants, the genes altered most and the pathways | cohort tiles, genes by altered samples, pathways, research-use note |
| bonus | Genomics: association | Which variants are associated with response? Show the Manhattan plot and the top hits | Manhattan plot, top hits, research-use note |
| bonus | Genomics: sequencing quality | How good is the sequencing quality of this call set? Show coverage and read depth | QC tiles, coverage per gene, read depth, research-use note |

Refinements keep working on the same screen: *now only EMEA*, *only the Rates desk*, *show 2026-12-02*, *reset all filters*; the board
repaints in place (a new version over SSE). Questions the agent does not match get a "what I can do" screen.

**Live feeds.** With `mcp.streams` on, a table source `{stream, arguments?}` becomes a live table that follows an MCP streaming tool (three offline mock tools in the builtin mode, a SAJHA server in the remote mode); a feed that is waiting, stale or off shows one chip in the head of its panel. [docs/REFERENCE.md](docs/REFERENCE.md#live-feeds-from-mcp-streaming-tools) has the settings and the agent's order of offers.

**What the painter does.** Chart looks (labels, axes, legend, tones, small multiples), a map that zooms into a clicked country, a table read by the keyboard and a board redrawn in place when the same view is asked again come from the vendored Elements and Rachana ([vendor/VENDOR.md](vendor/VENDOR.md) names the exact pack).

The **Agent trace** tab shows every tool call with its JSON-RPC request and result, and what the agent said between calls. The **Sutra** tab
shows the source (copy it). **Settings** shows and switches where `check_sutra` compiles, the theme (light, dark, others from the Elements
tokens) and the host actions you triggered (Acknowledge and Raise record a line; nothing else happens).

## Compatibility

| Vendored | Where |
|---|---|
| Rachana (bundle, kit, libraries) | `vendor/VERSIONS.json` |
| Drishti Elements | the one pack, folder under `vendor/drishti-elements/` |
| Drishti console look | the commit named in `vendor/VERSIONS.json` |

The versions that go together are in COMPATIBILITY.md of the platform's index repository (the first repository on the organisation's GitHub page).
`vendor/VERSIONS.json` and [vendor/VENDOR.md](vendor/VENDOR.md) name each item with its source and commit; `vendor/refresh.py` re-vendors them. The sample's own version is `__version__` in `app/__init__.py`. History: [CHANGELOG.md](CHANGELOG.md).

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
run-configs/ the IDE launchers (PyCharm and IntelliJ; docs/IDE_GUIDE.md)   docs/ the deployment, QA and IDE guides (and PDFs) and REFERENCE.md
app/        main.py (routes) auth.py (sign-in) web.py (pages, themes, menus) fragments_api.py fragments/banking-risk/ (own library) mcp.py (JSON-RPC) planner.py (mock agent) agent.py (agent choice, live loop) llm.py (model providers) mcpclient.py (builtin / remote MCP) redact.py (secrets) recipes.py (examples) sutra.py (Sutra builder) views.py (computed tables, Data Protocol host)
            streams.py (live feeds from MCP streaming tools) streamtools.py (the offline mock streaming tools)
            ticks.py (the ticking generator and ticker) entities.py (ref kinds, link registry, detail records, Drishti's map) dpclient.py (the Drishti Data Protocol client) data.py mockdata.py (synthetic, seeded) genomics.py (synthetic genomics) expand.py (fragments written out) stream.py (the screen stream) activity.py level.py (the Rachana level, read from the vendored bundle) compiler.py (v8 / browser / auto) config.py
templates/  base, topbar, footer, theme menu, login, index, board, entity, admin, fragments (Jinja)
static/     activity.js (the activity sidebar) app.js app.css fragments.js board.js board-page.js chart-fit.js compile-agent.js host.js raw.js stream.js admin.js perf-marks.js
tools/      build_banking_risk.py br_spec_a.py ... br_spec_d.py (write and gate the banking-risk library)
perf/       bench.py hooks.py (the benchmark; README.md there)  medium/ the architecture diagrams of the write-ups
vendor/     drishti-console-look/  drishti-elements/<version>/  rachana/{js,python,kit,libraries,spec}  VENDOR.md  VERSIONS.json  refresh.py
tests/      pytest suite (test_live.py: the live agent against a fake model server and a fake MCP server)
```
