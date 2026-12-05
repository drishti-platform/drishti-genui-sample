# Copyright (c) 2026 Ashutosh Sinha. Proprietary. All rights reserved.
"""The agent-activity stream: the mock agent's steps are events published as they happen (start then end, in order), the same events as the persisted
trace, replayed to a late subscriber over SSE, closed by `done`."""
import json
import threading
import time

from app import activity, planner
from app.recipes import EXAMPLES


def events(ask_id):
    return list(activity.HUB.runs[ask_id].events)


def test_the_mock_agent_publishes_each_step_as_it_happens(client, monkeypatch):
    monkeypatch.setattr(planner, "STEP_DELAY", 0.05)
    seen = []
    done = threading.Event()

    def out():
        planner.answer(EXAMPLES[0].question, "act-1", EXAMPLES[0].id, "act-1")
        done.set()
    activity.HUB.start("act-1")
    t = threading.Thread(target=out)
    t.start()
    first_start = None
    while not done.is_set():                                         # poll the hub while the agent works: steps are there BEFORE the answer is
        evs = events("act-1")
        if evs and first_start is None:
            first_start = time.time()
            seen = evs
        time.sleep(0.01)
    t.join()
    assert seen and len(events("act-1")) > len(seen), "no step was visible before the answer finished"
    evs = events("act-1")
    tools = [e for e in evs if e["kind"] == "tool"]
    assert [e["phase"] for e in tools][:2] == ["start", "end"]
    for n in {e["n"] for e in tools}:
        pair = [e["phase"] for e in tools if e["n"] == n]
        assert pair == ["start", "end"], (n, pair)
    assert any(e["kind"] == "stage" and "Publishing" in e["text"] for e in evs)


def test_the_stream_replays_to_a_late_subscriber_and_ends_with_done(client):
    out = planner.answer(EXAMPLES[0].question, "act-2", EXAMPLES[0].id, "act-2")
    activity.HUB.finish("act-2", True, out["title"])
    frames = list(activity.HUB.stream("act-2"))
    evs = [json.loads(f.split("data: ", 1)[1]) for f in frames if f.startswith("event: step")]
    assert evs[-1]["kind"] == "done" and evs[-1]["ok"] and evs[-1]["title"] == out["title"]
    ends = [e for e in evs if e["kind"] == "tool" and e["phase"] == "end"]
    trace_tools = [s for s in out["trace"] if s["kind"] == "tool"]
    assert [e["n"] for e in ends] == [s["n"] for s in trace_tools] and [e["tool"] for e in ends] == [s["tool"] for s in trace_tools]
    assert all(e["ok"] for e in ends) and all("args" in e and "result" in e for e in ends)


def test_a_failed_check_is_a_repair_event(client):
    ex = next(e for e in EXAMPLES if e.id == "var-dashboard")                 # its first draft carries a deliberate slip: the check fails and the agent repairs
    planner.answer(ex.question, "act-3", ex.id, "act-3")
    evs = events("act-3")
    assert any(e["kind"] == "say" and e.get("tone") == "repair" for e in evs)
    assert any(e["kind"] == "tool" and e["tool"] == "check_sutra" and e.get("ok") is False for e in evs)


def test_the_ask_endpoint_streams_over_sse(client):
    r = client.post("/api/ask", json={"question": EXAMPLES[0].question, "session": "act-4", "example": EXAMPLES[0].id, "ask_id": "act4"})
    assert r.status_code == 200 and r.json()["ok"]
    with client.stream("GET", "/api/ask/act4/events") as s:
        body = "".join(chunk for chunk in s.iter_text())
    assert body.startswith("event: step") and '"kind": "done"' in body and "Understanding the question" in body
