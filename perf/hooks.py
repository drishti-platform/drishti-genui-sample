# Copyright (c) 2026 Ashutosh Sinha. Proprietary. All rights reserved.
"""Server-side timing for the sample: spans per question and per dataset, exposed as Server-Timing headers and at GET /api/perf/last.

Passive: it records, it never changes an answer. The hook points in the app are one call each (planner.answer, BankHost._page and
``install(app)`` in main.py). Everything here is wrapped so that a failure in measuring can never fail a request.

A record of one question (``/api/perf/last``):
  planner_ms          the whole agent loop (planner.answer)
  tools               [{tool, ms, bytes_in, bytes_out}] one per MCP tool call, in order; ``tool_totals`` sums per tool
  tool_calls          how many tool calls
  check_rounds        how many check_sutra calls; ``repairs`` how many of them failed and were repaired
  compile             {where, ms, calls}: the compile time inside check_sutra (v8 inside the tool; browser from the page's round trip)
  sutra_bytes         size of the Sutra as published
  model_calls         the reserved slot: [{model, ms, input_tokens, output_tokens}], empty for the mock planner (zero model latency);
                      a real LLM planner appends with ``model_call(...)`` and its latency is then reported like every other span
  data                the dataset reads the page made AFTER the answer (per table: ms, rows, bytes), filled as the page fetches them
"""
from __future__ import annotations

import contextvars
import json
import re
import threading
import time
from collections import deque
from typing import Any, Callable, Optional

_lock = threading.Lock()
LAST: dict = {}
HISTORY: deque = deque(maxlen=200)
DATA: deque = deque(maxlen=2000)             # every dataset computation: {t, table, ms, rows, bytes, filtered}
_request_spans: contextvars.ContextVar = contextvars.ContextVar("perf_request_spans", default=None)
_model_calls: contextvars.ContextVar = contextvars.ContextVar("perf_model_calls", default=None)


def _now() -> float:
    return time.time()


def model_call(model: str, ms: float, input_tokens: int = 0, output_tokens: int = 0) -> None:
    """The slot for a real LLM planner: call this around each model request so its latency lands in the same record."""
    lst = _model_calls.get()
    if lst is not None:
        lst.append({"model": model, "ms": round(ms, 2), "input_tokens": input_tokens, "output_tokens": output_tokens})


def timed_answer(fn: Callable, question: str, *args: Any, **kw: Any) -> dict:
    """Run the planner's answer and record its spans (the one hook in planner.py)."""
    mc: list = []
    tok = _model_calls.set(mc)
    t0 = time.perf_counter()
    try:
        out = fn(question, *args, **kw)
    finally:
        _model_calls.reset(tok)
    total = (time.perf_counter() - t0) * 1000
    try:
        rec = _record(question, out, total, mc)
        with _lock:
            LAST.clear()
            LAST.update(rec)
            HISTORY.append(rec)
        spans = _request_spans.get()
        if spans is not None:
            spans.extend(_server_timing_of(rec))
    except Exception as e:  # noqa: BLE001 - measuring must never break an answer
        LAST.clear()
        LAST["error"] = f"perf record failed: {e}"
    return out


def _record(question: str, out: dict, total: float, mc: list) -> dict:
    trace = out.get("trace") or []
    tools, totals = [], {}
    compile_ms, compile_where, compile_n = 0.0, "", 0
    for s in trace:
        if s.get("kind") == "tool":
            b_in = len(json.dumps(s.get("request", {}).get("params", {}).get("arguments", {})))
            b_out = len(json.dumps(s.get("response", {})))
            tools.append({"tool": s["tool"], "ms": s["ms"], "bytes_in": b_in, "bytes_out": b_out})
            t = totals.setdefault(s["tool"], {"calls": 0, "ms": 0.0, "bytes_out": 0})
            t["calls"] += 1
            t["ms"] = round(t["ms"] + s["ms"], 2)
            t["bytes_out"] += b_out
        elif s.get("kind") == "compile":
            compile_ms += float(s.get("ms") or 0)
            compile_where = s.get("where", "browser")
            compile_n += 1
    checks = totals.get("check_sutra", {}).get("calls", 0)
    if not compile_n:                                       # v8 compiles inside the tool: the check_sutra time stands for it
        compile_where = "inside check_sutra (v8 or the kit's rules only)"
        compile_ms = totals.get("check_sutra", {}).get("ms", 0.0)
    return {"at": _now(), "question": question, "example": out.get("example"), "ok": out.get("ok"), "planner_ms": round(total, 2),
            "tool_calls": len(tools), "tools": tools, "tool_totals": totals, "check_rounds": checks, "repairs": max(0, checks - 1),
            "compile": {"where": compile_where, "ms": round(compile_ms, 2), "calls": compile_n},
            "sutra_bytes": len((out.get("sutra") or "").encode()), "model_calls": mc,
            "model_ms": round(sum(m["ms"] for m in mc), 2), "board": (out.get("board") or {}).get("id")}


def data_span(table: str, ms: float, rows: int, nbytes: int, filtered: bool) -> None:
    """One dataset computation (the one hook in BankHost._page)."""
    rec = {"t": _now(), "table": table, "ms": round(ms, 2), "rows": rows, "bytes": nbytes, "filtered": filtered}
    DATA.append(rec)


def _server_timing_of(rec: dict) -> list[str]:
    out = [f'planner;desc="agent loop, {rec["tool_calls"]} tool calls, {rec["check_rounds"]} checks";dur={rec["planner_ms"]}']
    for name, t in rec["tool_totals"].items():
        out.append(f'{name};desc="{t["calls"]} calls";dur={round(t["ms"], 2)}')
    out.append(f'compile;desc="{rec["compile"]["where"][:40]}";dur={rec["compile"]["ms"]}')
    out.append(f'model;desc="{len(rec["model_calls"])} calls (mock: none)";dur={rec["model_ms"]}')
    return out


def last_with_data() -> dict:
    with _lock:
        rec = dict(LAST)
    if rec.get("at"):
        rows = [d for d in DATA if d["t"] >= rec["at"] - 0.001]
        per: dict = {}
        for d in rows:
            p = per.setdefault(d["table"], {"reads": 0, "ms": 0.0, "rows": 0, "bytes": 0})
            p["reads"] += 1
            p["ms"] = round(p["ms"] + d["ms"], 2)
            p["rows"] += d["rows"]
            p["bytes"] += d["bytes"]
        rec["data"] = per
        rec["data_bytes"] = sum(p["bytes"] for p in per.values())
    return rec


def install(app: Any) -> None:
    """Add GET /api/perf/last, GET /api/perf/history and the Server-Timing header (the one line in main.py). The routes sit behind the
    app's sign-in gate (they are not open paths)."""
    from fastapi import Request
    from fastapi.responses import JSONResponse

    @app.get("/api/perf/last")
    async def perf_last() -> JSONResponse:
        return JSONResponse(last_with_data())

    @app.get("/api/perf/history")
    async def perf_history() -> JSONResponse:
        return JSONResponse({"answers": list(HISTORY)[-100:]})

    @app.middleware("http")
    async def server_timing(request: Request, call_next):
        spans: list[str] = []
        tok = _request_spans.set(spans)
        t0, t_wall = time.perf_counter(), _now()
        try:
            resp = await call_next(request)
        finally:
            _request_spans.reset(tok)
        m = re.match(r"/rdp/data/tables/([^/]+)/", request.url.path)
        if m:                                           # the Data Protocol host runs in an executor thread (no context): match its span by table and time
            for d in reversed(DATA):
                if d["table"] == m.group(1) and d["t"] >= t_wall - 0.001:
                    spans.append(f'data;desc="{d["table"]} {d["rows"]} rows {d["bytes"]} B";dur={d["ms"]}')
                    break
        spans.append(f"total;dur={round((time.perf_counter() - t0) * 1000, 2)}")
        resp.headers["Server-Timing"] = ", ".join(spans)
        return resp
