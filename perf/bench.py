#!/usr/bin/env python3
# Copyright (c) 2026 Ashutosh Sinha. Proprietary. All rights reserved.
"""The performance benchmark (MEASUREMENT only): runs the app on a free port, signs in, asks every example question cold and warm, measures the
filter re-bind, the SSE board update, the live repaint, the lazy loads, and times search_fragments over the whole catalogue.

    python perf/bench.py [--warm 3] [--search-runs 20] [--out perf/results] [--compiler browser] [--quick]

Writes <out>/<date>.json and <out>/<date>.md. The targets in TARGETS are reported against, never enforced. See perf/README.md."""
from __future__ import annotations

import argparse
import json
import os
import platform
import socket
import statistics
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TARGETS = {"first_panel_no_ai_ms": 300, "rebind_ms": 100, "fresh_ai_screen_streaming_ms": 3000, "repeated_question": "near instant"}


def pct(xs: list[float], p: float) -> float | None:
    if not xs:
        return None
    s = sorted(xs)
    return round(s[min(len(s) - 1, max(0, int(round(p / 100 * (len(s) - 1)))))], 2)


def stats(xs: list[float]) -> dict:
    xs = [x for x in xs if x is not None]
    return {"n": len(xs), "min": round(min(xs), 2) if xs else None, "p50": pct(xs, 50), "p95": pct(xs, 95), "max": round(max(xs), 2) if xs else None,
            "mean": round(statistics.fmean(xs), 2) if xs else None}


# ---- the server ---------------------------------------------------------------------------------------------------------------------------------
def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class Server:
    def __init__(self, compiler: str) -> None:
        self.port = free_port()
        env = {**os.environ, "GENUI_APP_PORT": str(self.port), "GENUI_APP_COMPILER_SERVER": compiler}
        self.proc = subprocess.Popen([sys.executable, str(ROOT / "run.py"), "--port", str(self.port), "--compiler", compiler], cwd=ROOT, env=env,
                                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.url = f"http://127.0.0.1:{self.port}"
        t0 = time.time()
        while time.time() - t0 < 60:
            try:
                socket.create_connection(("127.0.0.1", self.port), timeout=0.2).close()
                break
            except OSError:
                time.sleep(0.1)
        else:
            self.stop()
            raise RuntimeError("the app did not start")
        self.started_ms = round((time.time() - t0) * 1000)

    def stop(self) -> None:                                  # by the exact PID of the process we started
        if self.proc.poll() is None:
            self.proc.terminate()
            try:
                self.proc.wait(10)
            except subprocess.TimeoutExpired:
                self.proc.kill()
                self.proc.wait(5)


def sign_in(c) -> None:
    import re
    tok = re.search(r'name="token" value="([^"]+)"', c.get("/login").text).group(1)
    r = c.post("/login", data={"user": "admin", "password": "admin123", "token": tok, "next": "/"})
    assert r.status_code == 303, r.status_code


# ---- 1. server side, no page open (the kit's own rules check; no compile) ----------------------------------------------------------------------
def server_only(c, examples: list[dict], warm: int) -> tuple[dict, dict]:
    """Every example asked cold (first time since start) then `warm` more times, over HTTP with no page open. Returns the per-question records and
    the search_fragments requests seen (replayed by the search benchmark)."""
    out, searches = {}, {}
    for round_name, reps in (("cold", 1), ("warm", warm)):
        for ex in examples:
            for _ in range(reps):
                t0 = time.perf_counter()
                r = c.post("/api/ask", json={"question": ex["question"], "session": f"bench-{ex['id']}-{round_name}", "example": ex["id"]})
                wall = (time.perf_counter() - t0) * 1000
                body = r.json()
                perf = c.get("/api/perf/last").json()
                perf["http_ms"] = round(wall, 2)
                perf["server_timing"] = r.headers.get("server-timing", "")
                perf["response_bytes"] = len(r.content)
                out.setdefault(ex["id"], {}).setdefault(round_name, []).append(perf)
                if round_name == "cold":
                    searches[ex["id"]] = [s["request"]["params"]["arguments"] for s in body.get("trace", []) if s.get("tool") == "search_fragments"]
    return out, searches


def summarise_questions(rec: dict) -> list[dict]:
    rows = []
    for ex, d in rec.items():
        cold, warm = d["cold"][0], d.get("warm", [])
        tt = lambda p, k: [p[k] for p in warm]  # noqa: E731
        rows.append({"example": ex, "ok": cold.get("ok"), "cold_planner_ms": cold["planner_ms"], "warm_planner_p50_ms": pct(tt(0, "planner_ms"), 50),
                     "tool_calls": cold["tool_calls"], "check_rounds": cold["check_rounds"], "repairs": cold["repairs"],
                     "tool_totals_warm": {k: round(statistics.median([w["tool_totals"][k]["ms"] for w in warm if k in w["tool_totals"]] or [0]), 2)
                                          for k in cold["tool_totals"]}, "sutra_bytes": cold["sutra_bytes"], "response_bytes": cold["response_bytes"]})
    return rows


# ---- 3. search cost ----------------------------------------------------------------------------------------------------------------------------
def search_bench(c, searches: dict, runs: int) -> dict:
    per, allms, allwall = {}, [], []
    for ex, reqs in searches.items():
        ms, wall = [], []
        for _ in range(runs):
            for args in reqs:
                t0 = time.perf_counter()
                r = c.post("/mcp", json={"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": "search_fragments", "arguments": args}}).json()
                wall.append((time.perf_counter() - t0) * 1000)
                ms.append(r["result"]["_meta"]["ms"])
        per[ex] = {"calls_per_run": len(reqs), "tool_ms": stats(ms), "http_ms": stats(wall)}
        allms += ms
        allwall += wall
    return {"questions": len(searches), "runs": runs, "samples": len(allms), "tool_ms": stats(allms), "http_ms": stats(allwall), "per_question": per,
            "catalogue": catalogue_size()}


def catalogue_size() -> dict:
    try:
        sys.path[:0] = [str(ROOT), str(ROOT / "vendor/rachana/kit"), str(ROOT / "vendor/rachana/python")]
        from drishti_rachana_genui import catalogue
        cat = catalogue.load([str(ROOT / "vendor/rachana/libraries"), str(ROOT / "app/fragments")])
        return {"libraries": len(cat.libraries), "fragments": len(cat.entries)}
    except Exception as e:  # noqa: BLE001
        return {"error": str(e)}


# ---- 2. the browser ----------------------------------------------------------------------------------------------------------------------------
GROUPS = (("elements.js", "drishti-elements.js"), ("elements.css", "drishti-elements.css"), ("rachana runtime", "rachana.runtime.js"),
          ("rachana tools (browser compile)", "rachana.tools.js"), ("libraries json", "/libraries/"), ("fonts", ".woff"), ("rachana js src", "/vendor/rachana/js/src/"),
          ("app static", "/static/"), ("vendor css/js/icons", "/vendor/"), ("data (rdp)", "/rdp/data"), ("api", "/api/"))


def group_resources(res: list[dict]) -> dict:
    out: dict = {}
    for r in res:
        g = next((n for n, key in GROUPS if key in r["url"]), "other")
        o = out.setdefault(g, {"count": 0, "ms": 0.0, "transfer": 0, "decoded": 0})
        o["count"] += 1
        o["ms"] = round(o["ms"] + r["ms"], 1)
        o["transfer"] += r["transfer"] or 0
        o["decoded"] += r["decoded"] or 0
    return out


def browser_bench(srv: Server, examples: list[dict], warm: int, quick: bool) -> dict:
    from playwright.sync_api import sync_playwright
    out: dict = {"questions": {}, "rebind": [], "load": {}}
    with sync_playwright() as p:
        browser = p.chromium.launch()
        ctx = browser.new_context(viewport={"width": 1400, "height": 1000})
        page = ctx.new_page()
        errors: list = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        t0 = time.perf_counter()
        page.goto(srv.url + "/")
        page.fill("#lu", "admin")
        page.fill("#lp", "admin123")
        page.click("[data-sign-in]")
        page.wait_for_selector("#ladder .card", timeout=30000)
        out["load"]["cold_signin_to_ladder_ms"] = round((time.perf_counter() - t0) * 1000)
        out["load"]["cold_navigation"] = page.evaluate("window.__perf.navigation()")
        out["load"]["cold_paints"] = page.evaluate("window.__perf.paints()")

        def ask(ex: dict, back: bool = True) -> dict:
            page.click(f"[data-example='{ex['id']}']")
            ep = page.evaluate("window.__perf.settled(300, 60000)")
            ep["server"] = page.evaluate("fetch('/api/perf/last').then(r => r.json())")
            ep["viewmodel_bytes"] = page.evaluate("(() => { const v = document.getElementById('view'); return v.painter && v.painter.viewModel ? JSON.stringify(v.painter.viewModel).length : null })()")
            if back:
                page.click("#back")
            return ep

        for i, ex in enumerate(examples):
            runs = [ask(ex) for _ in range(1 + warm)]
            out["questions"][ex["id"]] = {"cold": runs[0], "warm": runs[1:]}
            if i == 0:
                res = page.evaluate("window.__perf.resources()")
                out["load"]["cold_resources"] = group_resources(res)
                out["load"]["cold_resource_list"] = res
        out["load"]["browser_compiles"] = page.evaluate("window.__perf.compiles.length")
        done = [c for c in page.evaluate("window.__perf.compiles") if c.get("ms") is not None]
        out["load"]["browser_compile_ms"] = stats([c["ms"] for c in done])
        out["load"]["browser_compile_first_ms"] = done[0]["ms"] if done else None
        out["load"]["browser_compile_by_fn"] = {fn: stats([c["ms"] for c in done if c["fn"] == fn]) for fn in sorted({c["fn"] for c in done})}

        # filter re-bind on the VaR dashboard
        dash = next(e for e in examples if e["id"] == "var-dashboard")
        ask(dash, back=False)
        page.locator("#result").wait_for(state="visible")
        combo = page.locator("[role=combobox][aria-label='Desk']")
        combo.wait_for(timeout=30000)
        for i in range(2 if quick else 8):
            page.evaluate("window.__perf.begin('rebind')")
            combo.click()
            opts = page.locator("[role=option]")
            n = opts.count()
            opts.nth((i % max(1, n - 1)) + 1 if n > 1 else 0).click()
            ep = page.evaluate("window.__perf.settled(300, 30000)")
            out["rebind"].append(ep)
        # SSE board update: refine the same board (a new version arrives over SSE and repaints in place)
        page.fill("#q", "Now only EMEA")
        page.click("#ask-btn")
        out["sse_board_update"] = page.evaluate("window.__perf.settled(300, 30000)")
        # live repaint of the intraday monitor
        live = next(e for e in examples if e["id"] == "intraday-monitor")
        page.click("#back")
        page.click(f"[data-example='{live['id']}']")
        page.evaluate("window.__perf.settled(300, 60000)")
        out["live_repaint"] = page.evaluate("window.__perf.live(4000)" if quick else "window.__perf.live(10000)")

        # cached loads: a second page in the same context (HTTP cache warm), and the board page opened directly
        page.close()                                  # one page only: a compile request goes to every open page, which would double the work
        page2 = ctx.new_page()
        t0 = time.perf_counter()
        page2.goto(srv.url + "/")
        page2.wait_for_selector("#ladder .card", timeout=30000)
        out["load"]["cached_ladder_ms"] = round((time.perf_counter() - t0) * 1000)
        page2.click(f"[data-example='{dash['id']}']")
        out["load"]["cached_first_answer"] = page2.evaluate("window.__perf.settled(300, 60000)")
        res2 = page2.evaluate("window.__perf.resources()")
        out["load"]["cached_resources"] = group_resources(res2)
        out["load"]["cached_navigation"] = page2.evaluate("window.__perf.navigation()")
        board_url = page2.evaluate("document.getElementById('r-open').href")
        page3 = ctx.new_page()
        t0 = time.perf_counter()
        page3.goto(board_url)
        end = time.time() + 30
        while time.time() < end and page3.evaluate("window.__perf.firstPanelAt") is None:
            time.sleep(0.05)
        out["load"]["board_page_first_panel_since_navigation_ms"] = page3.evaluate("window.__perf.firstPanelAt")
        out["load"]["board_page_wall_ms"] = round((time.perf_counter() - t0) * 1000)
        out["load"]["board_page_navigation"] = page3.evaluate("window.__perf.navigation()")
        out["load"]["board_page_paints"] = page3.evaluate("window.__perf.paints()")
        out["load"]["board_page_timeline"] = [{k: r[k] for k in ("url", "start", "ms", "transfer", "decoded")} for r in page3.evaluate("window.__perf.resources()")
                                              if any(x in r["url"] for x in ("rachana", "/libraries/", "/rdp/", "drishti-elements", "/b/"))]
        out["errors"] = errors
        browser.close()
    return out


# ---- the report --------------------------------------------------------------------------------------------------------------------------------
def med(runs: list[dict], key: str) -> float | None:
    return pct([r[key] for r in runs if r.get(key) is not None], 50)


def summarise_browser(b: dict) -> dict:
    rows = []
    for ex, d in b["questions"].items():
        w = d["warm"]
        rows.append({"example": ex, "cold_first_panel_ms": d["cold"]["first_panel_ms"], "cold_full_ms": d["cold"]["full_screen_ms"],
                     "warm_first_panel_p50_ms": med(w, "first_panel_ms"), "warm_full_p50_ms": med(w, "full_screen_ms"),
                     "warm_ask_response_p50_ms": med(w, "ask_response_ms"),
                     "board_event_to_first_panel_p50_ms": pct([r["first_panel_ms"] - r["board_event_ms"] for r in w if r.get("first_panel_ms") and r.get("board_event_ms")], 50),
                     "panels": d["cold"]["panels"], "viewmodel_bytes": d["cold"].get("viewmodel_bytes"),
                     "data_reads": d["cold"]["data_reads"], "data_bytes": d["cold"]["data_bytes"],
                     "server_data_ms": d["cold"].get("server_data_ms"), "browser_compile_calls": d["cold"]["server"]["compile"]["calls"],
                     "browser_compile_ms_in_trace": d["cold"]["server"]["compile"]["ms"]})
    return {"questions": rows, "rebind": stats([r["full_screen_ms"] for r in b["rebind"]]),
            "rebind_first_panel": stats([r["first_panel_ms"] for r in b["rebind"]]), "rebind_server_data_ms": stats([r["server_data_ms"] for r in b["rebind"]])}


def markdown(res: dict) -> str:
    L = [f"# GenUI sample: performance measurements ({res['date']})", "",
         f"Machine: {res['machine']}. Compiler mode: {res['compiler']} (v8 needs mini-racer, which is not installed here: the browser compiles). "
         f"The mock planner has zero model latency; the model slot (`model_calls`) is empty.", "",
         f"Targets (reported, never enforced): first panel without AI < {TARGETS['first_panel_no_ai_ms']} ms; filter re-bind < {TARGETS['rebind_ms']} ms; "
         f"fresh AI screen with streaming < {TARGETS['fresh_ai_screen_streaming_ms']} ms (future, real LLM); repeated question: {TARGETS['repeated_question']}.", ""]
    q = res["server_questions"]
    L += ["## Server, per question (no page open: the kit's rules check, no compile)", "",
          "| question | cold ms | warm p50 ms | tool calls | checks | repairs | search ms (warm) | get ms | check ms | publish ms | Sutra B |", "|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in q:
        t = r["tool_totals_warm"]
        L.append(f"| {r['example']} | {r['cold_planner_ms']} | {r['warm_planner_p50_ms']} | {r['tool_calls']} | {r['check_rounds']} | {r['repairs']} | "
                 f"{t.get('search_fragments', 0)} | {t.get('get_fragment', 0)} | {t.get('check_sutra', 0)} | {t.get('publish_ui', 0)} | {r['sutra_bytes']} |")
    if res.get("browser"):
        bs = res["browser_summary"]
        L += ["", "## Browser, per question (page open: compile runs in the page; ms from the click on the card)", "",
              "| question | cold first panel | cold full | warm first panel p50 | warm full p50 | board event to first panel p50 | panels | ViewModel B | data reads | data B | browser compiles | compile ms (sum) |",
              "|---|---|---|---|---|---|---|---|---|---|---|---|"]
        for r in bs["questions"]:
            L.append(f"| {r['example']} | {r['cold_first_panel_ms']} | {r['cold_full_ms']} | {r['warm_first_panel_p50_ms']} | {r['warm_full_p50_ms']} | "
                     f"{r['board_event_to_first_panel_p50_ms']} | {r['panels']} | {r['viewmodel_bytes']} | {r['data_reads']} | {r['data_bytes']} | "
                     f"{r['browser_compile_calls']} | {r['browser_compile_ms_in_trace']} |")
        b = res["browser"]
        L += ["", f"Filter re-bind (Desk dropdown, VaR dashboard): full screen {json.dumps(bs['rebind'])}; first panel {json.dumps(bs['rebind_first_panel'])}; "
                  f"server data compute {json.dumps(bs['rebind_server_data_ms'])}.", "",
              f"SSE board update (refine, in place): {json.dumps({k: b['sse_board_update'][k] for k in ('board_event_ms', 'first_panel_ms', 'full_screen_ms')})}.", "",
              f"Live repaint (intraday monitor, chunk of the /data/changes stream to DOM repaint): {json.dumps(b['live_repaint'])}"
              + (" (0 chunks: this build opens no change stream for the live panels, so there is nothing to time yet)." if not b['live_repaint']['chunks'] else "."), "",
              f"Browser compile (in the page): {json.dumps(b['load']['browser_compile_ms'])}; first (includes the bundle import) {b['load']['browser_compile_first_ms']} ms; "
              f"{b['load']['browser_compiles']} compile requests in the session.", "",
              "### Loads, cold (fresh browser) and cached (second page, same browser)", "", "| group | cold files | cold ms (sum) | cold transfer B | cached files | cached ms (sum) | cached transfer B |", "|---|---|---|---|---|---|---|"]
        cold, cached = b["load"]["cold_resources"], b["load"]["cached_resources"]
        for g in sorted(set(cold) | set(cached), key=lambda x: -(cold.get(x, {}).get("transfer", 0))):
            c, d = cold.get(g, {}), cached.get(g, {})
            L.append(f"| {g} | {c.get('count', 0)} | {c.get('ms', 0)} | {c.get('transfer', 0)} | {d.get('count', 0)} | {d.get('ms', 0)} | {d.get('transfer', 0)} |")
        L += ["", f"Page load: cold sign-in to ladder {b['load']['cold_signin_to_ladder_ms']} ms; cached ladder {b['load']['cached_ladder_ms']} ms; "
                  f"cached first answer {json.dumps({k: b['load']['cached_first_answer'][k] for k in ('first_panel_ms', 'full_screen_ms')})}; "
                  f"board page opened directly (cached): first panel {b['load']['board_page_first_panel_since_navigation_ms']} ms after navigation start, paints {json.dumps(b['load']['board_page_paints'])}.", ""]
    s = res["search"]
    L += ["", f"## search_fragments over the full catalogue ({s['catalogue']}), {s['questions']} questions x {s['runs']} runs, {s['samples']} samples", "",
          f"Tool time: {json.dumps(s['tool_ms'])}. Over HTTP (/mcp): {json.dumps(s['http_ms'])}.", ""]
    L += ["Findings: see FINDINGS.md next to this file (written by hand from a run; the numbers above are regenerated on every run)."]
    return "\n".join(L) + "\n"


def main() -> int:
    ap = argparse.ArgumentParser(description="GenUI sample performance benchmark (measurement only)")
    ap.add_argument("--warm", type=int, default=3, help="warm repeats per question")
    ap.add_argument("--search-runs", type=int, default=20)
    ap.add_argument("--out", default=str(ROOT / "perf" / "results"))
    ap.add_argument("--compiler", default="browser", choices=("v8", "browser", "auto"))
    ap.add_argument("--quick", action="store_true", help="two questions, one warm run, two search runs (the smoke test)")
    ap.add_argument("--no-browser", action="store_true")
    a = ap.parse_args()
    srv = Server(a.compiler)
    try:
        import httpx
        with httpx.Client(base_url=srv.url, timeout=120) as c:
            sign_in(c)
            examples = c.get("/api/examples").json()["examples"]
            if a.quick:
                examples = [e for e in examples if e["id"] in ("firm-var-today", "var-dashboard", "intraday-monitor")]
            warm, runs = (1, 2) if a.quick else (a.warm, a.search_runs)
            rec, searches = server_only(c, examples, warm)
            res = {"date": time.strftime("%Y-%m-%d"), "time": time.strftime("%H:%M:%S"), "machine": f"{platform.processor() or platform.machine()}, {os.cpu_count()} cpus, python {platform.python_version()}",
                   "compiler": a.compiler, "targets": TARGETS, "server_start_ms": srv.started_ms, "examples": len(examples),
                   "server_questions": summarise_questions(rec), "server_raw": rec}
            res["search"] = search_bench(c, searches, runs)
        if not a.no_browser:
            res["browser"] = browser_bench(srv, examples, warm, a.quick)
            res["browser_summary"] = summarise_browser(res["browser"])
    finally:
        srv.stop()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    name = res["date"]
    (out / f"{name}.json").write_text(json.dumps(res, indent=1, default=str))
    (out / f"{name}.md").write_text(markdown(res))
    print(f"wrote {out / (name + '.json')} and {out / (name + '.md')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
