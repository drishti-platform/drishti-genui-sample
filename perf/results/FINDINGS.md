# Findings from the first run (2026-12-04, `2026-12-04.json` / `.md`)

Measurement only: no fix was made. Machine shared with other lanes: two full runs differed by up to 30% (re-bind p50 472 vs 580 ms), so read
the figures as orders of magnitude. The mock planner has zero model latency; the browser compiles (no mini-racer here). Not measurable yet: the live
repaint (no `/data/changes` stream is opened by the live panels in this build: 0 chunks).

Against the targets: first panel without AI (300 ms) is missed by about 9x (board page opened directly: 2.6 s; same page, board event to first panel:
median 374 ms, 216 to 1310 ms); filter re-bind (100 ms) is missed (p50 580 ms); a fresh screen takes 0.8 to 3.2 s warm (p50 1.5 s) with no AI and no streaming;
a repeated question is NOT near instant (no caching: the warm figure is the repeat, 1.1 s for the one-number question).

## The top 5 costs and where they come from

1. **Compile round trips to the page inside the agent loop** (browser mode). Each question makes 4 to 5 compile requests (the `check_sutra` rounds and
   doc lint), 0.5 to 1.8 s in total (about 125 to 300 ms each, 284 requests in the run), against 0.37 s for the whole server-side loop (mean of the warm
   runs). It is why the click to board event takes 1.0 to 1.4 s warm while the server alone needs 0.3 s. Seen once in an exploratory run: when the page is open the
   first catalogue load sends about 220 doc-lint requests to the page and one cold question took 3.8 s (the bench loads the catalogue first, so it hides this).
   `static/compile-agent.js` also re-reads `/api/compiler` after each compile (43 `api` requests cold).
2. **The path from the board to the first panel on a fresh page** (2.6 s cached). Timeline of the board page: the two library JSON files (banking-risk 278 KB,
   market-risk 170 KB, uncompressed, one after the other) 0.3 to 0.43 s; then about 1.3 s between the runtime bundle being loaded and the first data request (runtime
   start, Sutra load and bind in the page); then the table reads one after the other (schema, then query per table) 0.55 s; then the lazy Elements `makers` part
   (58 KB) at 2.5 s, then the panel. Elements is one 3.6 MB file loaded eagerly: the only lazy part seen is `drishti_views-makers.js`; Shell, overlays, pages
   and icons were not requested for these screens (the icon font is a CSS file).
3. **Data computed per filter, not cached.** Views are aggregated on every read: `firm_kpi` 180 to 260 ms, `var_trend` 190 to 210 ms (22 KB), one dashboard
   load = 8 reads, about 0.4 s of server compute, run one after the other by the page. The filter re-bind is mostly this (server data compute p50 428 ms of 580 ms).
4. **Fragment search and reading.** `search_fragments` is p50 27 ms, p95 36 ms (219 fragments, 11 libraries, about 28 KB per answer), but a question makes 1 to 9
   searches and as many `get_fragment` calls (14 to 18 ms): exposure-explorer makes 30 tool calls, var-explain 28. On average the tools are 231 ms of the 373 ms planner time
   (search 102, get 71, check 30, publish 25, describe 3). The first question after a start pays the catalogue load: 1.1 to 1.3 s cold against 0.3 s warm.
5. **Bytes.** Cold download 8.5 MB (Elements 3.6 MB, runtime 2.3 MB, tools bundle for the browser compile 2.5 MB), nothing gzipped; cached loads
   revalidate each file (about 20 conditional requests, 0.4 s in total) because the static files carry no long max-age. The libraries JSON (0.9 MB) is fetched again per page. Largest
   payloads: association-study 327 KB of data and 300 KB of ViewModel, trades-and-positions 158 KB of ViewModel.

Next time, when optimising: look at 1 and 2 first (they are the user's wait), then 3 (re-bind), then 5.

## Quick run after the re-vendor of Rachana 50b88a87 (`2026-12-04-quick-after-revendor.*`, three questions, one warm run)

Measurement only again. The live monitor now follows `/rdp/data/changes` (the views carry `live`): 6 chunks, 6 repaints, 0.5 to 7.6 ms from a chunk to the DOM repaint, so the
live repaint is measurable for the first time. Because the monitor never stops repainting, the bench's "settled" figure for it (58 s) is not a cost: it waits for a quiet
page that no longer comes. Server side, the catalogue grew from 219 to 230 fragments and a question makes about the same number of tool calls (var-dashboard 19 against 18, intraday
13 against 12); search per question is 38/217/135 ms warm against 34/167/93 before, i.e. up to a third more, with the questions and vocabulary read by the ranker. Browser times of the
first panel are in the same band as before (firm-var-today 1.27 s against 1.13 s; var-dashboard 2.5 s against 2.0 s; the machine is shared, so differences under 30% are noise).
