# GenUI sample: performance measurements (2026-12-04)

Machine: x86_64, 24 cpus, python 3.13.15. Compiler mode: browser (v8 needs mini-racer, which is not installed here: the browser compiles). The mock planner has zero model latency; the model slot (`model_calls`) is empty.

Targets (reported, never enforced): first panel without AI < 300 ms; filter re-bind < 100 ms; fresh AI screen with streaming < 3000 ms (future, real LLM); repeated question: near instant.

## Server, per question (no page open: the kit's rules check, no compile)

| question | cold ms | warm p50 ms | tool calls | checks | repairs | search ms (warm) | get ms | check ms | publish ms | Sutra B |
|---|---|---|---|---|---|---|---|---|---|---|
| firm-var-today | 1055.38 | 337.28 | 6 | 1 | 0 | 38.4 | 20.5 | 24.1 | 24.5 | 666 |
| var-dashboard | 760.33 | 765.95 | 19 | 2 | 1 | 217.5 | 107.0 | 66.4 | 33.8 | 3873 |
| intraday-monitor | 767.6 | 784.22 | 13 | 1 | 0 | 134.9 | 69.8 | 30.4 | 28.1 | 1572 |

## Browser, per question (page open: compile runs in the page; ms from the click on the card)

| question | cold first panel | cold full | warm first panel p50 | warm full p50 | board event to first panel p50 | panels | ViewModel B | data reads | data B | browser compiles | compile ms (sum) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| firm-var-today | 2385.5 | 2385.5 | 1271.9 | 1280.1 | 297.7 | 2 | 739 | 2 | 1345 | 4 | 1048.9 |
| var-dashboard | 2530.4 | 2679.3 | 2540.5 | 2594.8 | 871.7 | 18 | 19126 | 8 | 29340 | 5 | 938.2 |
| intraday-monitor | 1619.2 | 1635.7 | None | 58565.6 | None | 10 | 5784 | 7 | 4503 | 4 | 501 |

Filter re-bind (Desk dropdown, VaR dashboard): full screen {"n": 2, "min": 64.2, "p50": 64.2, "p95": 413.1, "max": 413.1, "mean": 238.65}; first panel {"n": 1, "min": 379.8, "p50": 379.8, "p95": 379.8, "max": 379.8, "mean": 379.8}; server data compute {"n": 2, "min": 0, "p50": 0, "p95": 281.08, "max": 281.08, "mean": 140.54}.

SSE board update (refine, in place): {"board_event_ms": 1385.9, "first_panel_ms": 2024.7, "full_screen_ms": 2060}.

Live repaint (intraday monitor, chunk of the /data/changes stream to DOM repaint): {"chunks": 6, "repaints": 6, "chunk_to_repaint_ms": [5.3, 0.6, 3, 5.5, 0.5, 7.6]}.

Browser compile (in the page): {"n": 26, "min": 0.6, "p50": 2.9, "p95": 538, "max": 746.9, "mean": 184.5}; first (includes the bundle import) 128.1 ms; 26 compile requests in the session.

### Loads, cold (fresh browser) and cached (second page, same browser)

| group | cold files | cold ms (sum) | cold transfer B | cached files | cached ms (sum) | cached transfer B |
|---|---|---|---|---|---|---|
| elements.js | 1 | 20.1 | 3631520 | 1 | 5.3 | 0 |
| rachana tools (browser compile) | 1 | 7.2 | 2517634 | 1 | 12.1 | 300 |
| rachana runtime | 1 | 7.1 | 2346175 | 1 | 3.2 | 300 |
| libraries json | 2 | 61.0 | 574088 | 4 | 97.2 | 884906 |
| elements.css | 1 | 10.0 | 286966 | 1 | 2.2 | 0 |
| api | 23 | 2663.5 | 87980 | 14 | 2307.9 | 236610 |
| app static | 20 | 43.4 | 44455 | 20 | 32.5 | 0 |
| rachana js src | 4 | 23.0 | 36357 | 4 | 2.2 | 0 |
| data (rdp) | 6 | 28.1 | 4694 | 12 | 351.8 | 33350 |
| vendor css/js/icons | 1 | 0.0 | 0 | 2 | 1.7 | 0 |
| fonts | 3 | 0.0 | 0 | 3 | 2.9 | 0 |

Page load: cold sign-in to ladder 521 ms; cached ladder 197 ms; cached first answer {"first_panel_ms": 3355.3, "full_screen_ms": 3380.3}; board page opened directly (cached): first panel 1436.4 ms after navigation start, paints {"first-paint": 172, "first-contentful-paint": 172}.


## search_fragments over the full catalogue ({'libraries': 11, 'fragments': 230}), 3 questions x 2 runs, 22 samples

Tool time: {"n": 22, "min": 19.1, "p50": 34.2, "p95": 40.8, "max": 42.3, "mean": 32.6}. Over HTTP (/mcp): {"n": 22, "min": 23.0, "p50": 38.98, "p95": 45.85, "max": 47.08, "mean": 37.38}.

Findings: see FINDINGS.md next to this file (written by hand from a run; the numbers above are regenerated on every run).
