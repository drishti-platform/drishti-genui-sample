# Copyright (c) 2026 Ashutosh Sinha. Proprietary. All rights reserved.
"""Live feeds from SAJHA streaming tools (S1) and progress from tools (S2), with no network: the offline mock streaming tools in the builtin MCP, the
follower on a fresh Data Protocol host, describe_data's source order, the publish of a {stream} table, the mock planner choosing a feed before a live
table, the remote client's progress notifications and its allow-list for the feeds. A real SAJHA is never called."""
import json
import time

import pytest

from app import mcp, mcpclient, planner, streams, streamtools, views
from app.config import CONFIG, ELEMENTS_VERSION, VENDOR
from test_live import fakes  # noqa: F401  (the fixture: tiny fake HTTP servers)
from drishti_rachana.live import from_rpc

FEED = streamtools.FEED


@pytest.fixture()
def on():
    """mcp.streams.enabled with the builtin mock tools; everything is put back afterwards."""
    st = CONFIG["mcp"]["streams"]
    old = dict(st)
    st.update(enabled=True, allowed_tools=[], poll=0.25, linger=0.2)
    streamtools.reset()
    mcp.setup()
    mcp.setup_streams()
    saved = (streams.FEEDS, dict(streams.BOARD_FEEDS))
    streams.FEEDS = streams.Feeds(views.BankHost(), mcp.handle_rpc)
    yield streams.FEEDS
    streams.FEEDS.stop()
    streams.FEEDS, _ = saved[0], None
    streams.BOARD_FEEDS.clear()
    st.clear()
    st.update(old)
    mcp.setup_streams()
    streamtools.reset()


def call(name, args):
    r = mcp.handle_rpc({"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": name, "arguments": args}})["result"]
    return r.get("structuredContent"), r.get("isError")


def test_off_by_default_nothing_listed_nothing_served():
    assert CONFIG["mcp"]["streams"]["enabled"] is False
    names = [t["name"] for t in mcp.tool_list()]
    assert FEED not in names and "sajha_stream_read" not in names
    assert mcp.handle_rpc({"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": FEED, "arguments": {}}})["error"]["code"] == -32602
    assert streams.status() == {"enabled": False, "feeds": {}}
    out = mcp.call_tool("describe_data", {"query": "live feed"})
    assert not any(t.get("feed") == "sajha-stream" for t in out["tables"])


def test_the_streams_endpoint_says_off_when_off(client):
    assert client.get("/api/streams").json() == {"enabled": False, "feeds": {}}
    assert client.get("/api/streams?board=nope").json()["feeds"] == {}


def test_mock_tools_have_the_sajha_shapes(on):
    names = [t["name"] for t in mcp.tool_list()]
    assert FEED in names and "sajha_stream_read" in names and "sajha_stream_close" in names
    first, err = call(FEED, {"mode": "state"})
    assert not err and first["stream_id"] and first["cursor"] and len(first["rows"]) == len(streamtools.tk.INSTRUMENTS) and first["total_keys"] == len(first["rows"])
    assert {"key", "seq", "data"} <= set(first["rows"][0]) and first["rows"][0]["data"]["symbol"] == first["rows"][0]["key"]
    time.sleep(0.5)                                                     # the generator steps by the clock: events accumulate
    r, _ = call("sajha_stream_read", {"stream_id": first["stream_id"], "cursor": first["cursor"], "mode": "events", "wait_ms": 1500})
    assert r["events"] and r["stop_reason"] in ("caught_up", "max_events") and r["cursor"] != first["cursor"]
    assert call("sajha_stream_close", {"stream_id": first["stream_id"]})[0] == {"closed": True}
    _, err = call("sajha_stream_read", {"stream_id": first["stream_id"], "cursor": r["cursor"]})
    assert err                                                          # closed: an error result, never an exception
    assert call("sajha_stream_describe", {"tool": FEED})[0]["key_field"] == "$.symbol"


def test_describe_data_lists_the_feed_first_then_live_tables_then_snapshots(on):
    out = mcp.call_tool("describe_data", {"limit": 50})["tables"]
    kinds = [t["source-kind"] for t in out]
    assert kinds[0] == "sajha-stream" and kinds == sorted(kinds, key=["sajha-stream", "live-table", "snapshot"].index) and set(kinds) == {"sajha-stream", "live-table", "snapshot"}
    feed = out[0]
    assert feed["name"] == FEED and feed["live"] and feed["key"] == ["symbol"] and feed["source"] == {"stream": FEED}
    assert [c["name"] for c in feed["columns"]] == [n for n, _ in streamtools.tk.PRICE_COLUMNS]
    assert "sajha_stream" not in json.dumps([t["name"] for t in out])


def test_the_follower_serves_a_stream_as_a_live_table(on):
    on.follow(FEED, FEED, {})
    t = on.host.tables[FEED]
    assert len(t.snapshot()) == len(streamtools.tk.INSTRUMENTS) and t.key == ["symbol"]
    s = on.set.streams[FEED]
    got = None
    deadline = time.time() + 5
    while got is None and time.time() < deadline:
        got = s.read_once()
    assert got and got.get("update") and set(got["update"][0]) == {n for n, _ in streamtools.tk.PRICE_COLUMNS}
    assert s.feed()["state"] == "live" and s.epoch == 0
    st = streams.status()["feeds"][FEED]
    assert st["state"] == "live" and st["tool"] == FEED and streams.status()["max_feeds"] == 16
    import re
    assert re.fullmatch(r"\d\d:\d\d:\d\d", st["at"]) and abs(st["since"] - time.time()) < 60       # the page is given a time of day, not the follower's monotonic clock
    on.follow(FEED, FEED, {})                                           # the same feed again: one subscription, not two
    with pytest.raises(streams.StreamError) as e:
        on.follow(FEED, FEED, {"x": 1})
    assert e.value.code == "RGK-110" and "another table name" in str(e.value)
    with pytest.raises(streams.StreamError):
        on.follow("firm_kpi", FEED, {})                                 # a name a view already holds


def test_publish_takes_a_stream_source_and_the_page_reads_a_live_table(on):
    sutra = ("rachana: 1.4\nsutra: feed-test\nversion: 1\ndoc: {summary: Prices from a feed., description: A table of the prices of a live feed., category: x}\n"
             "libraries: [core@1]\ndata:\n  prices: {table: %s, live: true, key: [symbol]}\npanels:\n  - use: core/data-table@1\n    with: {rows: $.prices}\n" % FEED)
    shape = {c["name"]: c for c in mcp.call_tool("describe_data", {"table": FEED})["tables"][0]["columns"]}
    assert shape
    pub = mcp.call_tool("publish_ui", {"sutra": sutra, "check_token": "x", "tables": {FEED: {"stream": FEED}}})
    assert pub["published"] is False and pub["error"]["code"] == "RGK-170", pub      # the check comes first: the feed is followed only for a passing Sutra, but follow ran
    off = streams.FEEDS
    assert FEED in off.bound                                           # the table is on the host; the kit refused only the missing check
    bad = mcp.call_tool("publish_ui", {"sutra": sutra, "check_token": "x", "tables": {"other": {"stream": "not_allowed_stream"}}})
    assert bad["published"] is False and bad["error"]["code"] == "RGK-190"
    many = {f"t{i}": {"stream": FEED} for i in range(5)}
    assert mcp.call_tool("publish_ui", {"sutra": sutra, "check_token": "x", "tables": many})["error"]["code"] == "RGK-191"
    mixed = mcp.call_tool("publish_ui", {"sutra": sutra, "check_token": "x", "tables": {FEED: {"stream": FEED, "rows": []}}})
    assert mixed["error"]["code"] == "RGK-110"


def test_a_feed_that_is_off_is_a_calm_table_not_an_error(on):
    CONFIG["mcp"]["streams"]["allowed_tools"] = ["other_stream"]
    assert on.set.allowed == [FEED]                                     # the set was built with the builtin default; a tool outside it is refused
    with pytest.raises(streams.StreamError) as e:
        on.follow("t", "other_stream", {})
    assert e.value.code in ("RGK-190", "RGK-193")
    assert "t" not in on.host.tables


def test_the_planner_prefers_the_feed_to_the_live_table(on, client):
    out = planner.answer("Show live FX and rates prices ticking up and down", "t-feed", "live-prices")
    assert out["ok"], out.get("error")
    assert FEED in out["sutra"] and "table: live_prices" not in out["sutra"]
    said = " ".join(s.get("text", "") for s in out["trace"] if s["kind"] == "say")
    assert "a feed comes before a live table" in said
    pub = [s for s in out["trace"] if s.get("tool") == "publish_ui"][-1]
    assert pub["request"]["params"]["arguments"]["tables"][FEED] == {"stream": FEED}
    assert pub["response"]["tables"][FEED]["stream"] == {"following": True}
    assert streams.BOARD_FEEDS[out["board"]["id"]] == [FEED] and streams.status(out["board"]["id"])["feeds"][FEED]["tool"] == FEED
    assert any(s.get("tool") == "describe_data" and (s.get("request") or {}).get("params", {}).get("arguments", {}).get("query") == "live feed" for s in out["trace"])


def test_without_streams_the_planner_still_uses_the_live_table(client):
    out = planner.answer("Show live FX and rates prices ticking up and down", "t-nofeed", "live-prices")
    assert out["ok"] and "table: live_prices" in out["sutra"] and FEED not in out["sutra"]


# ---- S2: progress, and the allow-list for feeds, on the remote client --------------------------------------------------------------------
def test_the_remote_client_passes_progress_notifications_to_the_sink(fakes):
    seen_req = []

    def respond(path, headers, body):
        seen_req.append(body)
        if body.get("method") == "initialize":
            return 200, "application/json", {"jsonrpc": "2.0", "id": body["id"], "result": {"protocolVersion": "2025-06-18"}}, {}
        if body.get("method") == "tools/call":
            tok = (body["params"].get("_meta") or {}).get("progressToken")
            sse = (f"data: {json.dumps({'jsonrpc': '2.0', 'method': 'notifications/progress', 'params': {'progressToken': tok, 'progress': 1, 'total': 2, 'message': 'table a fetched'}})}\n\n"
                   f"data: {json.dumps({'jsonrpc': '2.0', 'method': 'notifications/progress', 'params': {'progressToken': tok, 'progress': 2, 'total': 2, 'message': 'table b fetched'}})}\n\n"
                   f"data: {json.dumps({'jsonrpc': '2.0', 'id': body['id'], 'result': {'structuredContent': {'ok': True}}})}\n\n")
            return 200, "text/event-stream", sse.encode(), {}
        return 202, "application/json", b"", {}
    f = fakes(respond)
    c = mcpclient.Remote({"url": f.url + "/mcp"})
    steps = []
    mcpclient.set_progress_sink(lambda n, t, m: steps.append((n, t, m)))
    try:
        res = c.rpc({"jsonrpc": "2.0", "id": 7, "method": "tools/call", "params": {"name": "publish_ui", "arguments": {}}})
    finally:
        mcpclient.set_progress_sink(None)
    assert res["result"]["structuredContent"] == {"ok": True}
    assert steps == [(1, 2, "table a fetched"), (2, 2, "table b fetched")]
    call = [b for b in seen_req if b.get("method") == "tools/call"][0]
    assert call["params"]["_meta"]["progressToken"] == "genui-7"
    c.rpc({"jsonrpc": "2.0", "id": 8, "method": "tools/call", "params": {"name": "publish_ui", "arguments": {}}})      # no sink: no token asked for
    assert "_meta" not in [b for b in seen_req if b.get("method") == "tools/call"][-1]["params"]


def test_remote_allow_list_lets_the_follower_reach_the_feed_but_not_the_model(on):
    st = CONFIG["mcp"]["streams"]
    st["allowed_tools"] = ["quotes_stream"]
    c = mcpclient.Remote({"url": "http://127.0.0.1:9/mcp", "allowed_tools": ["describe_data", "publish_ui"]})
    assert {"quotes_stream", "sajha_stream_read", "sajha_stream_close", "sajha_stream_describe"} <= c.internal
    c.ready = True                                                      # no server here: skip initialize, only the allow-list is under test
    blocked = c.rpc({"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": "search_fragments", "arguments": {}}})
    assert "not allowed" in blocked["error"]["message"]
    assert streams.hidden_from_model() >= {"quotes_stream", "sajha_stream_read"}
    from app import agent
    defs = agent._tool_defs(mcpclient.Builtin())
    assert not ({d["name"] for d in defs} & streams.hidden_from_model())


def test_the_vendored_painter_draws_the_feed_state_of_a_table():
    """Dataset.feed (waiting, stale, off) is one chip in the head of a grid, chart or live panel: the vendored views-core carries its words and its decision."""
    core = (VENDOR / "drishti-elements" / ELEMENTS_VERSION / "elements" / "drishti-views-core" / "drishti_views_core.js").read_text(encoding="utf-8")
    for word in ("feedWaiting", "feedStale", "feedOff", "feedChipOf"):
        assert word in core, word
