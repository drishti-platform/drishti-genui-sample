# Copyright (c) 2026 Ashutosh Sinha. Proprietary. All rights reserved.
"""Smoke test of the performance benchmark: it runs once, quickly, and the numbers are produced. No threshold: a slow run never fails here."""
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def test_server_timing_and_perf_last(client):
    r = client.post("/api/ask", json={"question": "What's the firm's 1-day 99% VaR today?", "session": "perf-smoke", "example": "firm-var-today"})
    assert r.status_code == 200
    assert "planner;" in r.headers["server-timing"] and "total;" in r.headers["server-timing"]
    last = client.get("/api/perf/last").json()
    assert last["planner_ms"] > 0 and last["tool_calls"] >= 4 and last["check_rounds"] >= 1 and last["sutra_bytes"] > 0
    assert last["model_calls"] == [] and last["model_ms"] == 0          # the reserved slot: the mock has no model latency
    assert {"describe_data", "search_fragments", "get_fragment", "check_sutra", "publish_ui"} <= set(last["tool_totals"])


def test_perf_last_needs_sign_in(anon):
    assert anon.get("/api/perf/last").status_code == 401


def test_bench_quick_produces_numbers(tmp_path):
    pytest.importorskip("playwright.sync_api", reason="playwright is not installed")
    p = subprocess.run([sys.executable, str(ROOT / "perf" / "bench.py"), "--quick", "--out", str(tmp_path)], capture_output=True, text=True, timeout=600)
    assert p.returncode == 0, p.stderr[-2000:]
    files = list(tmp_path.glob("*.json"))
    assert len(files) == 1 and list(tmp_path.glob("*.md"))
    res = json.loads(files[0].read_text())
    assert res["server_questions"] and all(r["cold_planner_ms"] > 0 for r in res["server_questions"])
    assert res["search"]["samples"] > 0 and res["search"]["tool_ms"]["p50"] is not None
    b = res["browser_summary"]
    assert b["questions"] and all(r["cold_first_panel_ms"] is not None for r in b["questions"])
    assert b["rebind"]["n"] >= 1 and res["browser"]["load"]["browser_compile_ms"]["n"] >= 1
