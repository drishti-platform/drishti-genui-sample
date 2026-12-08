# Copyright (c) 2026 Ashutosh Sinha. Proprietary. All rights reserved.
"""The screen stream (Elements 3.7.1 painter, Rachana 1.6.0 framed streaming), server side: the limits in config.yaml are the vendored library's own;
every op that reaches the screen passes the library's `streamProblems` (run in Node on the vendored spec); the mock agent writes the screen with
begin_ui, add_panel and end_ui and each step's ops reach the question's activity stream as they happen (paint, skeleton, panel-add ..., done), before
the board is published; with no compiler that can stream the same screen is published whole; a failure is an `error` op in words, cut to the contract's
length; the page's files write no HTML and replay nothing from a finished view. The stream call is the vendored bundle's own (rachana.stream on V8)."""
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from app import activity, planner, stream
from app.config import CONFIG, ELEMENTS_VERSION, VENDOR
from app.recipes import EXAMPLES

ROOT = Path(__file__).resolve().parents[1]
SPEC = VENDOR / "drishti-elements" / ELEMENTS_VERSION / "elements" / "drishti-views-spec" / "drishti_views_spec.js"
needs_node = pytest.mark.skipif(shutil.which("node") is None, reason="Node.js is not installed: it runs the vendored library's own checker")


def node(code: str, arg):
    r = subprocess.run(["node", "-e", "const s=require(process.argv[1]); const a=JSON.parse(process.argv[2]); " + code, str(SPEC), json.dumps(arg)],
                       capture_output=True, text=True, check=True)
    return json.loads(r.stdout)


def screen_ops(ask_id):
    return [op for e in activity.HUB.runs[ask_id].events if e["kind"] == "screen" for op in e["ops"]]


@needs_node
def test_the_configured_limits_are_inside_the_vendored_librarys():
    lim = node("console.log(JSON.stringify(s.STREAM_LIMITS))", None)
    cfg = stream.settings()
    assert cfg["max_panels"] <= lim["maxPanels"] and cfg["max_message"] <= lim["maxMessage"]
    assert "heights" not in cfg                                         # the height of a place is Core's, by kind


@needs_node
def test_every_op_the_server_makes_passes_the_librarys_own_checker():
    ops = [stream.error_op("word " * 400), stream.error_op("no data", "p1")]
    assert len(ops[0]["message"]) <= 500 and ops[1]["place"] == "p1" and "panel" not in ops[1]
    assert node("console.log(JSON.stringify(a.map(s.streamProblems)))", ops) == [[], []]


def test_an_error_is_one_line_of_words_and_never_empty():
    assert stream.error_op("")["message"]
    assert "\n" not in stream.error_op("a\n\nb   c")["message"]
    assert stream.error_op("x", place="p1")["place"] == "p1"


@needs_node
def test_the_mock_agent_writes_the_screen_in_frames_and_each_step_reaches_the_screen(client, framed):
    ex = EXAMPLES[0]
    activity.HUB.start("st-1")
    out = planner.answer(ex.question, "st-1", ex.id, "st-1")
    assert out["ok"], out.get("error")
    tools = [s["tool"] for s in out["trace"] if s["kind"] == "tool"]
    assert "begin_ui" in tools and tools.count("add_panel") >= 1 and tools[-1] == "end_ui" and "publish_ui" not in tools
    ops = screen_ops("st-1")
    names = [o["op"] for o in ops]
    assert names[0] == "paint" and names[1] == "skeleton" and names[-1] == "done" and names.count("panel-add") >= 1, names
    for o in ops:
        if o["op"] != "paint":
            assert node("console.log(JSON.stringify(s.streamProblems(a)))", o) == [], o
    evs = activity.HUB.runs["st-1"].events
    idx = [i for i, e in enumerate(evs) if e["kind"] == "screen"]
    tool_ends = {e["tool"]: i for i, e in enumerate(evs) if e.get("kind") == "tool" and e.get("phase") == "end"}
    assert idx[0] < tool_ends["end_ui"] and idx[1] < tool_ends["end_ui"], "the panels reached the screen before the stream ended"
    assert out["board"]["id"] and out["fragments"]


@needs_node
def test_with_no_compiler_that_streams_the_screen_is_published_whole(client, fake_page):
    ex = EXAMPLES[0]
    activity.HUB.start("st-2")
    out = planner.answer(ex.question, "st-2", ex.id, "st-2")
    assert out["ok"]
    tools = [s["tool"] for s in out["trace"] if s["kind"] == "tool"]
    assert tools[-1] == "publish_ui" and not {"begin_ui", "add_panel", "end_ui"} & set(tools)        # published whole, after the same check
    assert [o["op"] for o in screen_ops("st-2")] == []


def test_a_stream_that_is_refused_by_the_compiler_is_said_and_published_whole(client, framed, monkeypatch):
    monkeypatch.setattr(framed, "stream", lambda op, r: (_ for _ in ()).throw(RuntimeError("rachana.stream is not a function")), raising=False)
    from app import mcp
    mcp._PROBED.clear()
    activity.HUB.start("st-4")
    out = planner.Tools(ask_id="st-4")
    out.streaming = ("begin_ui", "add_panel", "end_ui")                  # as if the probe had passed: the compiler then refuses at begin
    res = planner.publish_screen(out, {}, "rachana: 1.4\nsutra: x-y\nversion: 1\npanels: []\n", "", "T", {"examples": {"rows": []}}, "test")
    assert any("cannot be streamed" in s.get("text", "") for s in out.trace if s["kind"] == "say") and out.streaming == ()
    assert res.get("published") is False or "error" in res                   # publish_ui then refused the unchecked Sutra: the fallback was taken


def test_a_failed_question_says_so_in_the_stream(client):
    activity.HUB.start("st-3")
    stream.fail("st-3", "the Sutra did not pass the check")
    assert screen_ops("st-3") == [{"op": "error", "message": "the Sutra did not pass the check"}]


def test_streaming_off_hides_the_tools_and_paints_at_once(client, monkeypatch):
    from app import mcp
    monkeypatch.setitem(CONFIG["stream"], "enabled", False)
    assert {"begin_ui", "add_panel", "end_ui"}.isdisjoint({t["name"] for t in mcp.tool_list()})
    assert planner.Tools().streaming == ()


def test_the_pages_files_write_no_html_and_replay_nothing():
    for f in ("stream.js", "app.js"):
        text = (ROOT / "static" / f).read_text()
        assert not re.search(r"innerHTML|insertAdjacentHTML|document\.write", text), f
    assert "panelOps" not in (ROOT / "static" / "stream.js").read_text() and "streamPanels" not in (ROOT / "static" / "app.js").read_text()
