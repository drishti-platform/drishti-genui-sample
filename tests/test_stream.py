# Copyright (c) 2026 Ashutosh Sinha. Proprietary. All rights reserved.
"""The screen stream (Elements 3.7.0, G02), server side and contract: the limits in config.yaml are the vendored library's own; every op the server
sends passes the library's `streamProblems` (run in Node on the vendored spec); the skeleton is sent once per question as soon as the Sutra is
checked, with the places of its panels; a failure is an `error` op in words, cut to the contract's length; the page's files write no HTML."""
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
def test_the_configured_limits_are_the_vendored_librarys():
    lim = node("console.log(JSON.stringify(s.STREAM_LIMITS))", None)
    cfg = stream.settings()
    assert cfg["max_panels"] == lim["maxPanels"] and cfg["max_height"] == lim["maxHeight"]
    assert cfg["max_title"] == lim["maxTitle"] and cfg["max_message"] == lim["maxMessage"]
    assert max(cfg["heights"].values()) <= lim["maxHeight"]


@needs_node
def test_every_op_the_server_makes_passes_the_librarys_own_checker():
    doc = {"panels": [{"id": f"p{i}", "kind": "table", "title": "T" * 500} for i in range(250)] + [{"id": "x"}]}
    ops = [stream.skeleton_op(doc), stream.error_op("word " * 400), stream.error_op("no data", "p1")]
    assert len(ops[0]["panels"]) == 200 and len(ops[1]["message"]) <= 500
    assert node("console.log(JSON.stringify(a.map(s.streamProblems)))", ops) == [[], [], []]


def test_places_hold_the_panels_in_order_with_the_height_of_their_kind():
    got = stream.places({"panels": [{"id": "a", "kind": "table", "title": "Limits"}, {"id": "b", "kind": "chart"}, {"id": "c"}, {"kind": "kv"}]})
    assert [p["id"] for p in got] == ["a", "b", "c"]
    assert [p["height"] for p in got] == [CONFIG["stream"]["heights"]["table"], CONFIG["stream"]["heights"]["chart"], CONFIG["stream"]["heights"]["default"]]
    assert got[0]["title"] == "Limits" and stream.skeleton_op({"panels": []}) is None and stream.skeleton_op(None) is None


def test_an_error_is_one_line_of_words_and_never_empty():
    assert stream.error_op("")["message"]
    assert "\n" not in stream.error_op("a\n\nb   c")["message"]
    assert stream.error_op("x", panel="p1")["panel"] == "p1"


def test_the_mock_agent_sends_one_skeleton_as_soon_as_the_sutra_is_checked(client):
    ex = EXAMPLES[0]
    activity.HUB.start("st-1")
    out = planner.answer(ex.question, "st-1", ex.id, "st-1")
    assert out["ok"]
    ops = screen_ops("st-1")
    assert [o["op"] for o in ops] == ["skeleton"], ops
    ids = [p["id"] for p in ops[0]["panels"]]
    assert ids and len(ids) == len(set(ids))
    evs = activity.HUB.runs["st-1"].events
    first_screen = next(i for i, e in enumerate(evs) if e["kind"] == "screen")
    publish = next(i for i, e in enumerate(evs) if e["kind"] == "stage" and "Publishing" in e["text"])
    assert first_screen < publish, "the places are reserved before the board is published"


def test_a_failed_question_says_so_in_the_stream(client):
    activity.HUB.start("st-2")
    stream.fail("st-2", "the Sutra did not pass the check")
    assert screen_ops("st-2") == [{"op": "error", "message": "the Sutra did not pass the check"}]


def test_a_stream_that_is_switched_off_sends_nothing(client, monkeypatch):
    monkeypatch.setitem(CONFIG, "stream", {**CONFIG["stream"], "enabled": False})
    activity.HUB.start("st-3")
    stream.announce("st-3", "panels: [{id: a}]", lambda t: {"panels": [{"id": "a"}]})
    stream.fail("st-3", "x")
    assert screen_ops("st-3") == []


def test_the_page_files_write_no_html_and_the_stage_is_the_vendored_painters():
    for name in ("stream.js", "app.js", "activity.js"):
        t = (ROOT / "static" / name).read_text(encoding="utf-8")
        assert not re.search(r"innerHTML|outerHTML|insertAdjacentHTML|document\.write|\beval\s*\(|new Function", t), name
    t = (ROOT / "static" / "stream.js").read_text(encoding="utf-8")
    assert "elements-view" in t and "streamProblems" in t and "handle.patch" in t


def test_the_grids_leave_the_row_model_to_the_librarys_default():
    """Elements 3.7.0's default is the columnar model; a fragment that pinned `rowModel` would opt out of it (Rachana 1.6.0 will write it from the panel key `rows:`; a fragment's own `rows:` keys are data bindings)."""
    bad = [str(p.relative_to(ROOT)) for p in (ROOT / "app" / "fragments").rglob("*.yaml") if re.search(r"^\s*(rowModel)\s*:", p.read_text(encoding="utf-8"), re.M)]
    assert not bad, bad


def test_trusted_types_header_follows_the_setting(client):
    from app import main
    r = client.get("/login")
    assert main.TT_DIRECTIVE == "require-trusted-types-for 'script'; trusted-types drishti-elements"
    mode = main.TRUSTED_TYPES
    if mode == "report":
        assert r.headers.get("content-security-policy-report-only") == main.TT_DIRECTIVE and "trusted-types" not in r.headers["content-security-policy"]
    elif mode == "enforce":
        assert main.TT_DIRECTIVE in r.headers["content-security-policy"]
    else:
        assert "content-security-policy-report-only" not in r.headers


def test_the_vendored_elements_is_named_for_its_tag_and_says_what_it_was_built_from():
    v = json.loads((VENDOR / "VERSIONS.json").read_text())["elements"]
    assert (VENDOR / "drishti-elements" / v["version"]).is_dir() and v["version"] == ELEMENTS_VERSION
    if v.get("pending_tag"):
        assert v["pending_tag"] == "v" + v["version"] and v["commit"] and v["branch"]
