<!-- Copyright (c) 2026 Ashutosh Sinha. Proprietary. All rights reserved. -->
# Performance measurement

Measurement only. Nothing in the app was changed to be faster; optimisation waits until the sample is fully implemented.

## What is measured

Server side, per question (`Server-Timing` header of `POST /api/ask`, and `GET /api/perf/last` as JSON; both need the sign-in):

- planner (agent loop) total, and each MCP tool call (`describe_data`, `search_fragments`, `get_fragment`, `check_sutra`, `publish_ui`) with its bytes in and out;
- the number of tool calls, check rounds (`check_sutra` calls) and repairs;
- compile time: in the page (browser mode, from the trace's round trips) or inside `check_sutra` (v8);
- data computation per dataset (`BankHost._page`: ms, rows, bytes), seen in `/api/perf/last` under `data` and as `data;dur=` on every `/rdp/data/tables/...` response;
- the size of the Sutra, the ViewModel JSON and the data payload;
- `model_calls`: the reserved slot for a real LLM. The mock planner has zero model latency, so it is empty. A real planner calls
  `perf.hooks.model_call(model, ms, input_tokens, output_tokens)` around each model request and the latency is then reported in the same record
  (`model_ms`, and the `model;dur=` span).

Browser side (`static/perf-marks.js`, collected by Playwright from `window.__perf`):

- time to first panel and to the settled full screen, from the click (`/api/ask` start); and from the arrival of the board event (the part without the AI);
- re-bind time after a Desk dropdown change on the VaR dashboard;
- the board update over SSE (a refine question repaints the board in place);
- live repaint: the time from a chunk of the `/data/changes` stream to the DOM repaint (needs a build whose live panels open the stream);
- resource loads grouped (Elements, runtime, tools bundle, libraries, fonts, data, api), cold (fresh browser) and cached (a second page in the same browser);
- the page's own compile time per request and the tools bundle download size.

Search cost: every `search_fragments` request the 17 example questions make (the 10 ladder questions and the 7 bonus ones), replayed 20 times
each over `POST /mcp` against the whole catalogue (all vendored libraries and banking-risk), p50/p95/max of the tool time and of the HTTP time.

Targets (printed beside the results, never enforced): first panel without AI under 300 ms; filter re-bind under 100 ms; a fresh AI-composed
screen under 3 s with streaming (future, real LLM); a repeated question near instant.

## How to run

    $DRISHTI_HEAVY $DRISHTI_PYTHON perf/bench.py            # the full run (several minutes), writes perf/results/<date>.json and .md
    $DRISHTI_PYTHON perf/bench.py --quick --out /some/dir                   # three questions, one warm run, two search runs
    $DRISHTI_PYTHON -m pytest tests/test_perf_smoke.py                      # the smoke test: numbers are produced, no thresholds

Options: `--warm N` (warm repeats per question, default 3), `--search-runs N` (default 20), `--compiler v8|browser|auto` (default `browser`), `--no-browser`.
The bench starts the app on a free port with `run.py`, signs in as the demo admin and stops the process by its exact PID when done.
Needs `playwright` with Chromium and `httpx`; it installs nothing.

How a question is timed: "cold" is the first time since the server started (and, in the browser, the first in a fresh browser), "warm" the median of the
repeats. The server-only pass runs with no page open, so `check_sutra` is the kit's rules without a compile. The browser pass has a page open, so
every compile runs in the page, as the default `compiler.server: browser` does.

## Files

- `perf/hooks.py`: server timing (planner, tools, data spans, `Server-Timing`, `/api/perf/last`, `/api/perf/history`).
- `static/perf-marks.js`: browser marks, imported first by `static/board.js`.
- `perf/bench.py`: the benchmark. `perf/results/`: runs and `FINDINGS.md`.
