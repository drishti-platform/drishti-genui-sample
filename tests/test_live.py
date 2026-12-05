# Copyright (c) 2026 Ashutosh Sinha. Proprietary. All rights reserved.
"""The configurable agent, model and MCP: the live tool-call loop against a FAKE model server and a FAKE MCP server on free local ports (no
real API call, no real key): the loop, the repair after a failed check, the budgets, the four agent x MCP combinations, the providers,
the remote MCP client (JSON and event-stream answers, session id, allowed tools) and secret redaction."""
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from app import agent, compiler, llm, mcp, mcpclient, planner, redact
from app.config import CONFIG

GOOD = ("rachana: 1.3\nsutra: tiny-one\nversion: 1\ndoc: {summary: one number for the test, description: A one number test screen., category: x}\n"
        "libraries: [core@1]\ndata:\n  k: {table: firm_kpi, as: record}\npanels:\n  - use: core/key-figure@1\n    with: {value: $.k.var99, label: VaR}\n")
BAD = GOOD.replace("core/key-figure@1", "core/no-such-fragment@1")
SHAPE = {"firm_kpi": {"columns": [{"name": "var99", "type": "number"}]}}
KEY = "sk-test-SECRET-0123456789"
TOKEN = "tok-MCP-SECRET-9876543210"


class Fake:
    """A tiny HTTP server: `respond(path, headers, body) -> (status, content_type, payload, extra_headers)`; it records every request."""
    def __init__(self, respond):
        self.seen: list[dict] = []
        outer = self

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
                outer.seen.append({"path": self.path, "headers": {k.lower(): v for k, v in self.headers.items()}, "body": body})
                status, ctype, payload, extra = respond(self.path, outer.seen[-1]["headers"], body)
                data = payload if isinstance(payload, bytes) else json.dumps(payload).encode()
                self.send_response(status)
                self.send_header("Content-Type", ctype)
                self.send_header("Content-Length", str(len(data)))
                for k, v in (extra or {}).items():
                    self.send_header(k, v)
                self.end_headers()
                self.wfile.write(data)
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), H)
        self.url = f"http://127.0.0.1:{self.server.server_address[1]}"
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def close(self):
        self.server.shutdown()
        self.server.server_close()


@pytest.fixture()
def fakes():
    made = []

    def make(respond):
        f = Fake(respond)
        made.append(f)
        return f
    yield make
    for f in made:
        f.close()


@pytest.fixture(autouse=True)
def isolated(monkeypatch, served):
    """Every test starts from the defaults (mock agent, builtin MCP) with the key variables set, and leaves nothing behind."""
    mcp.setup()
    compiler.configure("browser")
    for k, v in {"agent": "mock", "model": {"provider": "mock"}, "mcp": {"mode": "builtin"}, "live": {}}.items():
        monkeypatch.setitem(CONFIG, k, v)
    monkeypatch.setenv("TEST_MODEL_KEY", KEY)
    monkeypatch.setenv("TEST_MCP_TOKEN", TOKEN)
    agent._HISTORY.clear()
    agent._CLIENTS.clear()
    planner.SESSIONS.clear()
    yield
    redact.forget_all()


def anthropic_reply(blocks, stop="tool_use", tin=100, tout=50):
    return {"id": "msg_1", "type": "message", "role": "assistant", "content": blocks, "stop_reason": stop, "usage": {"input_tokens": tin, "output_tokens": tout}}


def use(name, args, i=1):
    return {"type": "tool_use", "id": f"tu_{name}_{i}", "name": name, "input": args}


def last_result(body):
    """The JSON of the newest tool_result the model was given."""
    for m in reversed(body["messages"]):
        if m["role"] == "user" and isinstance(m["content"], list):
            return json.loads(m["content"][0]["content"])
    return {}


def source():
    return {"protocol": mcp.public_url() + mcp.DATA_BASE, "table": "firm_kpi"}


def model_that(script):
    """A fake Anthropic server whose answer is script(turn, body), turn = the number of tool results already sent."""
    def respond(path, headers, body):
        assert path == "/v1/messages"
        turn = sum(1 for m in body["messages"] if m["role"] == "user" and isinstance(m["content"], list))
        return 200, "application/json", script(turn, body), None
    return respond


def use_model(fakes, script, **extra):
    f = fakes(model_that(script))
    CONFIG["model"] = {"provider": "anthropic", "model": "claude-sonnet-5-5", "base_url": f.url, "api_key_env": "TEST_MODEL_KEY", **extra}
    CONFIG["agent"] = "live"
    return f


def happy(turn, body):
    if turn == 0:
        return anthropic_reply([{"type": "text", "text": "Looking at the data."}, use("describe_data", {"table": "firm_kpi"})])
    if turn == 1:
        return anthropic_reply([use("check_sutra", {"sutra": GOOD, "tables": SHAPE})])
    tok = last_result(body)["check_token"]
    return anthropic_reply([use("publish_ui", {"sutra": GOOD, "check_token": tok, "title": "Firm VaR", "tables": {"firm_kpi": source()}})])


def tools_of(out):
    return [s["tool"] for s in out["trace"] if s["kind"] == "tool"]


# ---- the loop --------------------------------------------------------------------------------------------------------------------------------
def test_live_loop_with_builtin_tools_publishes_a_board(fakes):
    f = use_model(fakes, happy)
    out = agent.ask("What is firm VaR?", "s1")
    assert out["ok"], out.get("error")
    assert tools_of(out) == ["describe_data", "check_sutra", "publish_ui"]
    assert out["board"]["url"].startswith("/b/") and out["title"] == "Firm VaR" and out["agent"] == "live" and out["tables"] == ["firm_kpi"]
    assert out["budget"]["model_calls"] == 3
    first = f.seen[0]
    assert first["headers"]["x-api-key"] == KEY and first["body"]["model"] == "claude-sonnet-5-5"
    assert {t["name"] for t in first["body"]["tools"]} == set(agent.FIVE) and "tools" in first["body"]
    assert KEY not in json.dumps(out)


def test_a_failed_check_is_repaired(fakes):
    def script(turn, body):
        if turn == 0:
            return anthropic_reply([use("check_sutra", {"sutra": BAD, "tables": SHAPE})])
        if turn == 1:
            assert last_result(body)["ok"] is False
            return anthropic_reply([use("check_sutra", {"sutra": GOOD, "tables": SHAPE}, 2)])
        return happy(2, body)
    use_model(fakes, script)
    out = agent.ask("firm var", "s2")
    assert out["ok"], out.get("error")
    checks = [s["response"] for s in out["trace"] if s.get("tool") == "check_sutra"]
    assert [c["ok"] for c in checks] == [False, True]
    assert out["sutra"] == GOOD


def test_model_that_stops_early_is_asked_to_continue(fakes):
    def script(turn, body):
        users = [m for m in body["messages"] if m["role"] == "user" and isinstance(m["content"], str)]
        if len(users) == 1:
            return anthropic_reply([{"type": "text", "text": "I think it is fine."}], "end_turn")
        return happy(turn, body) if turn else anthropic_reply([use("check_sutra", {"sutra": GOOD, "tables": SHAPE})])
    use_model(fakes, script)
    out = agent.ask("firm var", "s3")
    assert out["ok"] and any("asking it to continue" in s.get("text", "") for s in out["trace"])


def test_step_budget(fakes):
    use_model(fakes, lambda turn, body: anthropic_reply([use("describe_data", {"query": "x"}, turn)]))
    CONFIG["live"] = {"max_steps": 3}
    out = agent.ask("x", "s4")
    assert not out["ok"] and "step budget" in out["error"] and len(tools_of(out)) == 3


def test_token_budget(fakes):
    use_model(fakes, lambda turn, body: anthropic_reply([use("describe_data", {"query": "x"}, turn)], tin=900, tout=100))
    CONFIG["live"] = {"max_tokens": 2500, "max_steps": 20}
    out = agent.ask("x", "s5")
    assert not out["ok"] and "token budget" in out["error"] and len(tools_of(out)) == 3


def test_repair_budget_stops_a_model_that_never_fixes(fakes):
    use_model(fakes, lambda turn, body: anthropic_reply([use("check_sutra", {"sutra": BAD, "tables": SHAPE}, turn)]))
    CONFIG["live"] = {"max_repairs": 2, "max_steps": 20}
    out = agent.ask("x", "s6")
    assert not out["ok"] and "repairs" in out["error"] and out["sutra"] == BAD


def test_unknown_tool_is_told_to_the_model(fakes):
    def script(turn, body):
        if turn == 0:
            return anthropic_reply([use("drop_database", {})])
        if turn == 1:
            assert "unknown tool" in json.dumps(body["messages"][-1])
            return anthropic_reply([use("check_sutra", {"sutra": GOOD, "tables": SHAPE})])
        return happy(2, body)
    use_model(fakes, script)
    out = agent.ask("x", "s7")
    assert out["ok"], out.get("error")


# ---- providers -------------------------------------------------------------------------------------------------------------------------------
def test_openai_compatible_needs_no_key_and_speaks_chat_completions(fakes):
    seen = {}

    def respond(path, headers, body):
        seen.update(path=path, headers=headers, body=body)
        if len([m for m in body["messages"] if m["role"] == "tool"]) == 0:
            msg = {"role": "assistant", "content": None, "tool_calls": [{"id": "c1", "type": "function", "function": {"name": "describe_data", "arguments": '{"query":"var"}'}}]}
            return 200, "application/json", {"choices": [{"message": msg, "finish_reason": "tool_calls"}], "usage": {"prompt_tokens": 5, "completion_tokens": 3}}, None
        return 200, "application/json", {"choices": [{"message": {"role": "assistant", "content": "done"}, "finish_reason": "stop"}]}, None
    f = fakes(respond)
    CONFIG.update(agent="live", model={"provider": "openai_compatible", "model": "llama3.1", "base_url": f.url + "/v1"})
    out = agent.ask("var", "s8")
    assert seen["path"] == "/v1/chat/completions" and "authorization" not in seen["headers"]
    assert seen["body"]["tools"][0]["type"] == "function" and seen["body"]["max_tokens"] == 4096
    assert tools_of(out) == ["describe_data"] and not out["ok"] and "without publishing" in out["error"]


def test_openai_sends_a_bearer_key_from_the_named_variable(fakes):
    f = fakes(lambda p, h, b: (200, "application/json", {"choices": [{"message": {"content": "hi"}, "finish_reason": "stop"}]}, None))
    m = llm.build({"provider": "openai", "model": "gpt-5", "base_url": f.url, "api_key_env": "TEST_MODEL_KEY"})
    assert m.chat("s", [{"role": "user", "text": "hi"}], []).text == "hi"
    assert f.seen[0]["headers"]["authorization"] == "Bearer " + KEY and "max_completion_tokens" in f.seen[0]["body"]


def test_anthropic_defaults_to_the_latest_model():
    assert llm.settings_from({"provider": "anthropic"}).model == "claude-sonnet-5-5"


def test_bad_provider_and_missing_key_are_clear_messages(monkeypatch):
    CONFIG.update(agent="live", model={"provider": "gemini"})
    assert "not one of" in agent.ask("x", "s9")["error"]
    CONFIG["model"] = {"provider": "anthropic", "api_key_env": "NO_SUCH_VARIABLE_XYZ"}
    out = agent.ask("x", "s9")
    assert not out["ok"] and "NO_SUCH_VARIABLE_XYZ is not set" in out["error"]
    CONFIG["model"] = {"provider": "anthropic", "api_key_env": "sk-ant-api03-realkeywrittenhere"}
    assert "never the key itself" in agent.ask("x", "s9")["error"] or "is not set" in agent.ask("x", "s9")["error"]


# ---- the remote MCP client -------------------------------------------------------------------------------------------------------------------
def fake_mcp(fakes, tools=None, sse=False, handlers=None):
    names = tools or list(agent.FIVE)
    handlers = handlers or {}

    def respond(path, headers, body):
        m, id_ = body.get("method"), body.get("id")
        extra = {}
        if m == "initialize":
            res, extra = {"protocolVersion": "2025-06-18", "capabilities": {"tools": {}}, "serverInfo": {"name": "fake"}}, {"Mcp-Session-Id": "sess-1"}
        elif m == "notifications/initialized":
            return 202, "application/json", b"", None
        elif m == "tools/list":
            res = {"tools": [{"name": n, "description": n, "inputSchema": {"type": "object"}} for n in names]}
        elif m == "tools/call":
            n = body["params"]["name"]
            out = handlers[n](body["params"]["arguments"]) if n in handlers else {"ok": True}
            res = {"content": [{"type": "text", "text": json.dumps(out)}], "isError": False}
        elif m == "ping":
            res = {}
        else:
            return 200, "application/json", {"jsonrpc": "2.0", "id": id_, "error": {"code": -32601, "message": "nope"}}, None
        msg = {"jsonrpc": "2.0", "id": id_, "result": res}
        if sse:
            return 200, "text/event-stream", ("event: message\ndata: " + json.dumps(msg) + "\n\n").encode(), extra
        return 200, "application/json", msg, extra
    return fakes(respond)


def test_remote_client_session_headers_sse_and_allowed_tools(fakes):
    f = fake_mcp(fakes, sse=True)
    c = mcpclient.build({"mode": "remote", "url": f.url, "headers": {"Authorization": "Bearer ${TEST_MCP_TOKEN}"}, "allowed_tools": ["describe_data", "check_sutra"]})
    assert [t["name"] for t in c.tools()] == ["describe_data", "check_sutra"]
    out = mcpclient.structured(c.rpc({"jsonrpc": "2.0", "id": 5, "method": "tools/call", "params": {"name": "describe_data", "arguments": {}}}))
    assert out == {"ok": True}
    blocked = c.rpc({"jsonrpc": "2.0", "id": 6, "method": "tools/call", "params": {"name": "publish_ui", "arguments": {}}})
    assert "not allowed" in blocked["error"]["message"]
    calls = [s for s in f.seen if s["body"].get("method") == "tools/call"]
    assert calls[0]["headers"]["authorization"] == "Bearer " + TOKEN and calls[0]["headers"]["mcp-session-id"] == "sess-1"
    assert c.ping()["ok"]
    assert TOKEN not in json.dumps(c.describe()) and TOKEN not in json.dumps(agent.status())


def test_literal_header_values_are_refused():
    with pytest.raises(redact.SecretError):
        mcpclient.build({"mode": "remote", "url": "http://127.0.0.1:1", "headers": {"Authorization": "Bearer abc123"}}).tools()
    CONFIG.update(agent="live", model={"provider": "mock"}, mcp={"mode": "remote", "url": "http://127.0.0.1:1", "headers": {"X": "plain"}})
    out = agent.ask("x", "sa")
    assert not out["ok"] and "environment variable" in out["error"]


def test_unreachable_remote_is_a_clear_error():
    CONFIG.update(agent="live", model={"provider": "mock"}, mcp={"mode": "remote", "url": "http://127.0.0.1:9", "timeout": 2})
    out = agent.ask("x", "sb")
    assert not out["ok"] and "could not be reached" in out["error"]


# ---- the four combinations -------------------------------------------------------------------------------------------------------------------
def test_mock_agent_with_builtin_mcp_is_the_default():
    out = agent.ask("What is the firm VaR today?", "c1", "firm-var-today")
    assert out["ok"] and out["example"] == "firm-var-today"


def test_mock_agent_with_a_remote_mcp_is_refused_clearly(fakes):
    f = fake_mcp(fakes)
    CONFIG["mcp"] = {"mode": "remote", "url": f.url}
    out = agent.ask("What is the firm VaR today?", "c2", "firm-var-today")
    assert not out["ok"] and "needs the builtin MCP" in out["error"] and f.seen == []


def test_live_model_with_builtin_tools(fakes):
    use_model(fakes, happy)
    assert agent.ask("firm var", "c3")["ok"]


def test_live_model_with_a_remote_mcp_paints_with_the_vendored_rachana(fakes):
    seen_args = {}

    def check(a):
        return {"ok": True, "check_token": "remote-token", "problems": []}

    def publish(a):
        seen_args.update(a)
        return {"published": True, "board": "remote-board", "version": 1, "url": "https://remote.example/b/remote-board", "fragments": []}
    f = fake_mcp(fakes, sse=True, handlers={"describe_data": lambda a: {"tables": [{"name": "firm_kpi", "columns": [{"name": "var99", "type": "number"}], "source": source()}]},
                                           "check_sutra": check, "publish_ui": publish})
    CONFIG["mcp"] = {"mode": "remote", "url": f.url, "headers": {"Authorization": "Bearer ${TEST_MCP_TOKEN}"}}

    def script(turn, body):
        if turn == 0:
            return anthropic_reply([use("describe_data", {"table": "firm_kpi"})])
        if turn == 1:
            return anthropic_reply([use("check_sutra", {"sutra": GOOD, "tables": SHAPE})])
        return anthropic_reply([use("publish_ui", {"sutra": GOOD, "check_token": "remote-token", "title": "Remote", "tables": {"firm_kpi": source()}})])
    use_model(fakes, script)
    out = agent.ask("firm var", "c4")
    assert out["ok"], out.get("error")
    assert seen_args["title"] == "Remote"
    names = [s["tool"] for s in out["trace"] if s["kind"] == "tool"]
    assert names == ["describe_data", "check_sutra", "publish_ui", "check_sutra", "publish_ui"]          # the last two paint it here
    assert out["board"]["id"] != "remote-board" and out["board"]["url"].startswith("/b/")
    assert TOKEN not in json.dumps(out)


# ---- secrets ---------------------------------------------------------------------------------------------------------------------------------
def test_a_key_echoed_by_the_service_never_reaches_the_answer(fakes):
    f = fakes(lambda p, h, b: (401, "application/json", {"error": {"message": f"bad key {h['x-api-key']}"}}, None))
    CONFIG.update(agent="live", model={"provider": "anthropic", "base_url": f.url, "api_key_env": "TEST_MODEL_KEY"})
    out = agent.ask("x", "sc")
    assert not out["ok"] and "HTTP 401" in out["error"] and KEY not in json.dumps(out) and "***" in out["error"]


def test_scrub_covers_nested_values():
    redact.remember("abcd-secret-1234")
    assert redact.scrub({"a": ["x abcd-secret-1234 y", {"b": "abcd-secret-1234"}]}) == {"a": ["x *** y", {"b": "***"}]}


# ---- admin -----------------------------------------------------------------------------------------------------------------------------------
def test_admin_status_shows_agent_model_mcp_and_health_without_secrets(client, fakes):
    st = client.get("/api/admin/status").json()
    assert st["agent"] == "mock" and st["model"]["provider"] == "mock" and st["mcp"]["mode"] == "builtin"
    assert st["mcp"]["health"]["ok"] and set(agent.FIVE) <= set(st["mcp"]["health"]["tools"])
    f = fake_mcp(fakes)
    CONFIG["mcp"] = {"mode": "remote", "url": f.url, "headers": {"Authorization": "Bearer ${TEST_MCP_TOKEN}"}}
    CONFIG["model"] = {"provider": "anthropic", "api_key_env": "TEST_MODEL_KEY"}
    st = client.get("/api/admin/status").json()
    assert st["mcp"]["mode"] == "remote" and st["mcp"]["headers"] == ["Authorization"] and st["mcp"]["health"]["ok"] and st["model"]["health"]["ok"]
    assert KEY not in json.dumps(st) and TOKEN not in json.dumps(st)
    assert client.get("/admin").status_code == 200


def test_viewer_cannot_open_admin(served):
    import httpx
    from conftest import sign_in
    with httpx.Client(base_url=served) as c:
        sign_in(c, "viewer", "viewer123")
        assert c.get("/api/admin/status").status_code == 403


# ---- the activity stream: the live agent's steps are events too, scrubbed of secrets -----------------------------------------------------------
def test_live_agent_steps_stream_as_events_and_match_the_trace(fakes):
    from app import activity
    use_model(fakes, happy)
    out = agent.ask("What is firm VaR?", "s-act", None, "live-act-1")
    evs = list(activity.HUB.runs["live-act-1"].events)
    starts = [e for e in evs if e["kind"] == "tool" and e.get("phase") == "start"]
    ends = [e for e in evs if e["kind"] == "tool" and e.get("phase") == "end"]
    assert [e["tool"] for e in starts] == [e["tool"] for e in ends] == tools_of(out)
    assert [e["n"] for e in ends] == [s["n"] for s in out["trace"] if s["kind"] == "tool"]          # the trace is the persisted copy of the same events
    first_start, first_end = evs.index(starts[0]), evs.index(ends[0])
    assert first_start < first_end and all(e["t"] > 0 for e in evs)


def test_secrets_never_reach_the_activity_stream(fakes):
    from app import activity, redact
    redact.remember("sk-test-secret-value-123")
    activity.HUB.emit("redact-1", {"kind": "say", "text": "the key is sk-test-secret-value-123", "tone": None})
    activity.HUB.emit("redact-1", {"kind": "tool", "phase": "end", "tool": "x", "n": 1, "ms": 1, "summary": "s", "request": "Bearer sk-test-secret-value-123", "result": "ok"})
    text = json.dumps(activity.HUB.runs["redact-1"].events)
    assert "sk-test-secret-value-123" not in text and redact.MASK in text
