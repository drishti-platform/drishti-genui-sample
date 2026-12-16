# Copyright (c) 2026 Ashutosh Sinha. Proprietary. All rights reserved.
"""Ticking data: the deterministic generator (determinism, rate, bounds, delta correctness), the live tables on the Data Protocol host, the live
examples answered by the mock planner and the live sources in the MCP catalogue, and the reuse of compiled Sutras (hit, miss, fresh data)."""
import asyncio
import threading
import json
import time
import tracemalloc

import pytest

from conftest import needs_v8

from app.level import LATEST
from app import compiler, mcp, planner, ticks
from app.config import CONFIG
from app.recipes import EXAMPLES

LIVE_IDS = ["live-trade-blotter", "live-prices", "live-pnl", "live-limit-alerts", "live-order-book"]


def apply(state: dict, table: str, patch: dict) -> None:
    key = ticks.TABLES[table][1]
    kt = lambda r: tuple(str(r[k]) for k in key)           # noqa: E731
    for k in patch.get("remove", []):
        state.pop(tuple(str(x) for x in k), None)
    for r in patch.get("update", []) + patch.get("add", []):
        state[kt(r)] = {**state.get(kt(r), {}), **r}


# ---- the generator ---------------------------------------------------------------------------------------------------------------------
def test_same_seed_and_rate_replay_the_same_ticks():
    a, b, c = ticks.TickGenerator(7, 5), ticks.TickGenerator(7, 5), ticks.TickGenerator(8, 5)
    run = lambda g: [json.dumps(g.step(), sort_keys=True) for _ in range(150)]      # noqa: E731
    ra, rb, rc = run(a), run(b), run(c)
    assert ra == rb and ra != rc
    assert a.snapshot() == b.snapshot() and a.snapshot() != c.snapshot()


def test_the_clock_follows_the_tick_number_and_the_rate():
    g = ticks.TickGenerator(1, 5)
    t0, n0 = g.clock(), g.n
    for _ in range(50):                                     # 50 ticks at 5 a second = 10 seconds
        g.step()
    h, m, s = (int(x) for x in t0.split(":"))
    h2, m2, s2 = (int(x) for x in g.clock().split(":"))
    assert (h2 * 3600 + m2 * 60 + s2) - (h * 3600 + m * 60 + s) == 10 and g.n == n0 + 50


def test_patches_applied_by_key_reproduce_the_tables_and_stay_bounded():
    g = ticks.TickGenerator(11, 5, trades_window=25, alerts_window=12)
    state = {t: {tuple(str(r[k]) for k in ticks.TABLES[t][1]): dict(r) for r in rows} for t, rows in g.snapshot().items()}
    seen_breach = seen_new_top = False
    for _ in range(3000):                                   # ten minutes at five a second
        for table, patch in g.step().items():
            apply(state[table], table, patch)
            seen_new_top = seen_new_top or bool(patch.get("top"))
        seen_breach = seen_breach or any(a["to_status"] == "Breach" for a in g.alerts)
    snap = g.snapshot()
    for table, rows in snap.items():
        key = ticks.TABLES[table][1]
        assert {tuple(str(r[k]) for k in key): r for r in rows} == state[table], f"{table}: the deltas do not reproduce the table"
    assert len(snap["live_trades"]) <= 25 and len(snap["live_alerts"]) <= 12
    assert len(snap["live_price_ticks"]) <= ticks.SPARK_POINTS * len(ticks.INSTRUMENTS) and len(snap["live_depth"]) == 2 * ticks.DEPTH_LEVELS
    assert seen_breach and seen_new_top                      # limits do cross their thresholds and raise alerts; new rows are listed for the top


def test_ticker_runs_at_the_configured_rate_and_idles_when_unwatched():
    gen = ticks.TickGenerator(3, 20)
    got = []
    watched = {"on": False}
    t = ticks.Ticker(gen, lambda table, patch: got.append(table), lambda: watched["on"])

    async def go(seconds):
        task = asyncio.create_task(t.run())
        await asyncio.sleep(seconds)
        task.cancel()
    asyncio.run(go(0.6))
    assert t.count == 0 and not got and gen.n == 60          # nobody watches: nothing generated, nothing published (60 = the warm start)
    watched["on"] = True
    asyncio.run(go(1.0))
    assert 12 <= t.count <= 24, f"{t.count} ticks in one second at 20 a second"
    assert {"live_prices", "live_limits"} <= set(got)


def test_memory_does_not_grow_over_ten_minutes_of_ticks():
    """Through the host with a subscriber: once the windows and the change logs are full, ten more minutes of ticks (3000 at five a second) add nothing."""
    from app import views
    tracemalloc.start()                                     # from the start, so every object that is later replaced was traced too
    host = views.BankHost()
    q = []
    for name in ticks.TABLES:
        host.subscribe(name, None, None, 0, lambda f, q=q: q.clear() if len(q) > 50 else q.append(0))
    for _ in range(12000):                                  # until every table's change log is full (the host keeps the last 1000 patches of each)
        host.ticker.tick()
        if all(len(host.tables[n].log) >= 1000 for n in ticks.TABLES):
            break
    assert all(len(host.tables[n].log) >= 1000 for n in ticks.TABLES)
    import gc
    gc.collect()
    base = tracemalloc.take_snapshot()
    for _ in range(3000):
        host.ticker.tick()
    gc.collect()
    grown = sum(s.size_diff for s in tracemalloc.take_snapshot().compare_to(base, "filename"))
    tracemalloc.stop()
    assert grown < 1_500_000, f"the heap grew by {grown} bytes over 3000 ticks"
    for name in ticks.TABLES:
        t = host.tables[name]
        assert len(t.log) <= 1000 and len(t.rows()) <= 700, (name, len(t.rows()))


def test_settings_defaults_and_the_rate_is_clamped(monkeypatch):
    assert ticks.settings({})["ticks_per_second"] == 5 and ticks.settings({})["enabled"] is True
    assert ticks.settings({"ticks": {"ticks_per_second": 1000}})["ticks_per_second"] == 50.0
    monkeypatch.setenv("GENUI_APP_TICKS_PER_SECOND", "2")
    assert ticks.settings({})["ticks_per_second"] == 2.0


# ---- the host and the catalogue ---------------------------------------------------------------------------------------------------------
def test_live_tables_are_served_and_change_when_ticked(client):
    from app.main import HOST
    q = lambda t: client.post(f"/rdp/data/tables/{t}/query", json={"sort": [{"col": "tick_id" if t.endswith("ticks") else ticks.TABLES[t][1][0], "dir": "asc"}]}).json()   # noqa: E731
    assert {"live_trades", "live_prices", "live_limits", "live_alerts", "live_depth"} <= {t["name"] for t in client.get("/rdp/data/tables").json()["tables"]}
    before = client.post("/rdp/data/tables/live_prices/query", json={}).json()
    sub = HOST.subscribe("live_prices", None, None, 0, lambda f: None)      # a reader: the ticker only runs for one
    try:
        for _ in range(30):
            HOST.ticker.tick()
    finally:
        sub.close()
    after = client.post("/rdp/data/tables/live_prices/query", json={}).json()
    assert before["values"] != after["values"] and len(before["values"]) == len(after["values"]) == len(ticks.INSTRUMENTS)
    assert q("live_trades")["values"]


def test_describe_data_lists_the_live_sources_with_their_key():
    out = mcp.call_tool("describe_data", {"query": "ticking", "limit": 50})
    assert set(ticks.TABLES) == {t["name"] for t in out["tables"] if t.get("live") and t["name"] in ticks.TABLES}
    t = mcp.call_tool("describe_data", {"table": "live_trades"})["tables"][0]
    assert t["live"] is True and t["key"] == ["trade_id"] and "live: true" in t["in-words"] and "TICKING" in t["in-words"]
    assert "ticking" in mcp.handle_rpc({"jsonrpc": "2.0", "id": 1, "method": "initialize"})["result"]["instructions"]


@pytest.mark.parametrize("ex_id", LIVE_IDS)
def test_the_mock_planner_answers_each_ticking_example(ex_id, client):
    ex = next(e for e in EXAMPLES if e.id == ex_id)
    out = planner.answer(ex.question, "t-" + ex_id)
    assert out["ok"] and out["example"] == ex_id and out["rachana"] == LATEST, out.get("error")
    assert "live: true" in out["sutra"]
    assert all(t.startswith("live_") for t in out["tables"])
    assert any(s.get("tool") == "search_fragments" for s in out["trace"])


# ---- reuse of compiled Sutras ----------------------------------------------------------------------------------------------------------
@pytest.fixture()
def v8():
    from conftest import _mini_racer
    if not _mini_racer():
        pytest.skip("NEED mini-racer: mini-racer not installed: owner decides the test interpreter")
    old = compiler.status()["requested"]
    compiler.configure("v8", quiet=True)
    compiler._v8.clear()
    compiler._v8.max_entries = 256
    yield compiler._v8
    compiler._v8.max_entries = 256
    compiler.configure(old, quiet=True)


@needs_v8
def test_a_cache_hit_is_identical_to_a_cold_compile_and_is_marked_cached(v8):
    ex = next(e for e in EXAMPLES if e.id == "live-trade-blotter")
    cold = planner.answer(ex.question, "c1")
    warm = planner.answer(ex.question, "c2")
    pick = lambda out: next(s for s in reversed(out["trace"]) if s.get("tool") == "check_sutra")      # noqa: E731
    assert cold["sutra"] == warm["sutra"] and not pick(cold).get("cached") and pick(warm).get("cached")
    assert pick(warm)["summary"].endswith("(cached)") and any(s["kind"] == "compile" and s["where"] == "cache" for s in warm["trace"])
    a, b = pick(cold)["response"], pick(warm)["response"]
    assert {k: a[k] for k in ("ok", "problems", "plan", "sutra_hash")} == {k: b[k] for k in ("ok", "problems", "plan", "sutra_hash")}
    assert pick(warm)["ms"] < pick(cold)["ms"]
    assert v8.stats()["hits"] >= 1


@needs_v8
def test_a_changed_sutra_or_version_misses(v8):
    s = compiler.WARM_SUTRA
    v8.check(s, "a.sutra.yaml", LATEST)
    hits = v8.hits
    v8.check(s, "a.sutra.yaml", LATEST)
    assert v8.hits == hits + 1                                                  # the same text: a hit
    v8.check(s + "# changed\n", "a.sutra.yaml", LATEST)
    v8.check(s, "a.sutra.yaml", "1.3")                                          # another language level
    v8.check(s, "a.sutra.yaml", LATEST, {"rachana_libs/x/y.yaml": "changed library"})        # another library content
    assert v8.hits == hits + 1
    k = v8.key(s, "a.sutra.yaml", LATEST, None)
    v8.salt = "another rachana build"                                           # the build is part of the key
    assert v8.key(s, "a.sutra.yaml", LATEST, None) != k


@needs_v8
def test_the_cache_is_bounded(v8):
    v8.max_entries = 3
    for i in range(6):
        v8.check(compiler.WARM_SUTRA + f"# {i}\n", "a.sutra.yaml", LATEST)
    assert v8.stats()["entries"] == 3


@needs_v8
def test_data_updates_on_a_cache_hit(v8, client):
    """The cache holds the compile only: a second answer with a hit still reads the data host's current rows."""
    from app.main import HOST
    ex = next(e for e in EXAMPLES if e.id == "live-prices")
    planner.answer(ex.question, "d1")
    out = planner.answer(ex.question, "d2")
    assert next(s for s in out["trace"] if s.get("tool") == "check_sutra").get("cached")
    read = lambda: client.post("/rdp/data/tables/live_prices/query", json={}).json()["values"]      # noqa: E731
    before = read()
    sub = HOST.subscribe("live_prices", None, None, 0, lambda f: None)
    try:
        for _ in range(40):
            HOST.ticker.tick()
    finally:
        sub.close()
    assert read() != before


@needs_v8
def test_prewarm_compiles_the_gallery_into_the_cache(v8, client):
    out = planner.prewarm()
    assert out["done"] == len(EXAMPLES) and not out["failed"], out
    hit = planner.answer(EXAMPLES[0].question, "pw")
    assert [s for s in hit["trace"] if s.get("tool") == "check_sutra"][-1].get("cached")      # the first check of this example is the draft with a slip: it fails, the repaired one is the hit


@pytest.mark.parametrize("body", [{"table": "live_prices"},
                                  {"table": "live_price_ticks", "filter": {"op": "==", "args": [{"col": "symbol"}, {"lit": "EURUSD"}]}},
                                  {"table": "live_price_ticks", "conflate": {"everyMs": 100}}])
def test_a_closed_stream_releases_its_reader_and_the_ticker_stops(client, served, body):
    """The page's table stream closes when the tab is hidden: the server must see the reader go, so that nothing is generated for nobody."""
    import httpx
    from app.main import HOST
    ticker_on = threading.Event()
    stop = threading.Event()

    def pump():                                              # the ticker as the app runs it: ticks while a reader follows
        while not stop.is_set():
            HOST.ticker.tick()
            time.sleep(0.05)
    t = threading.Thread(target=pump, daemon=True)
    t.start()
    try:
        before = HOST.ticker.count
        with httpx.Client(base_url=served, cookies=client.cookies, timeout=10) as c:
            with c.stream("POST", "/rdp/data/changes", json=body) as r:
                got = 0
                for _ in r.iter_lines():
                    got += 1
                    if got > 8:
                        break
                assert HOST.tables[body["table"]].subs, "no reader was registered"
        end = time.time() + 10
        while time.time() < end and HOST.tables[body["table"]].subs:
            time.sleep(0.1)
        assert not HOST.tables[body["table"]].subs, "the closed stream's reader is still registered"
        mid = HOST.ticker.count
        time.sleep(1)
        assert HOST.ticker.count == mid and mid > before, "the ticker kept generating with no reader"
    finally:
        stop.set()
        t.join(timeout=3)
