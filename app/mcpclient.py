# Copyright (c) 2026 Ashutosh Sinha. Proprietary. All rights reserved.
"""The MCP tools the agent uses, one interface over two places: ``builtin`` (this app's own mock tools, in process) and ``remote`` (an external MCP
server over streamable HTTP: JSON-RPC 2.0 POSTs, answered as JSON or as a Server-Sent-Events stream; the session id is carried when the
server issues one). Header values come from environment variables (``${VAR}``) and are never traced or shown."""
from __future__ import annotations

import json
import socket
import threading
import urllib.error
import urllib.request
from typing import Any, Optional
from urllib.parse import urlsplit

from . import redact

PROTOCOL_VERSION = "2025-06-18"
_local = threading.local()


def set_progress_sink(fn) -> None:
    """For the calling thread: ``fn(progress, total, message)`` receives each ``notifications/progress`` of a streamed tools/call answer (the call carries a
    progress token only while a sink is set). A number and words about a step, never a row. None: drop them."""
    _local.sink = fn


class McpError(Exception):
    pass


def structured(res: Optional[dict]) -> dict:
    """The tool result as a dict: structuredContent, else the text content parsed as JSON, else {"text": ...}; an error result: {"error": {...}}."""
    r = (res or {}).get("result")
    if r is None:
        return {"error": (res or {}).get("error") or {"message": "no answer"}}
    out = r.get("structuredContent")
    text = "".join(c.get("text", "") for c in r.get("content") or [] if c.get("type") == "text")
    if out is None:
        try:
            out = json.loads(text)
        except ValueError:
            out = {"text": text}
    if r.get("isError") and "error" not in out:
        out = {"error": {"message": text or "tool error"}}
    return out if isinstance(out, dict) else {"result": out}


class Client:
    mode = ""

    def rpc(self, req: dict) -> Optional[dict]:
        raise NotImplementedError

    def tools(self) -> list[dict]:
        res = self.rpc({"jsonrpc": "2.0", "id": 0, "method": "tools/list"})
        if not res or "result" not in res:
            raise McpError(str((res or {}).get("error", {}).get("message", "tools/list failed")))
        return res["result"].get("tools", [])

    def ping(self) -> dict:
        names = [t["name"] for t in self.tools()]
        return {"ok": True, "tools": names, "detail": f"{len(names)} tools"}

    def describe(self) -> dict:
        return {"mode": self.mode}


class Builtin(Client):
    mode = "builtin"

    def rpc(self, req):
        from . import mcp
        return mcp.handle_rpc(req)


class Remote(Client):
    mode = "remote"

    def __init__(self, cfg: dict) -> None:
        self.url = str(cfg.get("url") or "")
        if urlsplit(self.url).scheme not in ("http", "https") or not urlsplit(self.url).netloc:
            raise McpError("mcp.url: give the address of the MCP server (an http or https address) when mcp.mode is remote")
        self.timeout = float(cfg.get("timeout") or 30)
        self.allowed = [str(t) for t in cfg.get("allowed_tools") or []]
        from . import streams
        self.internal = set(streams.internal_tools())      # the feeds and the stream plumbing: this app's own follower may call them, the model never sees them
        self.header_templates = dict(cfg.get("headers") or {})
        self.session: str = ""
        self.ready = False
        self._lock = threading.Lock()
        self.headers_resolved: dict[str, str] = {}
        self.origin = "{0.scheme}://{0.netloc}".format(urlsplit(self.url))

    def describe(self) -> dict:
        return {"mode": "remote", "url": self.url, "headers": sorted(self.header_templates), "allowed_tools": self.allowed, "timeout": self.timeout}

    def _headers(self) -> dict:
        h = {name: redact.expand_header(name, tpl) for name, tpl in self.header_templates.items()}
        h.update({"Content-Type": "application/json", "Accept": "application/json, text/event-stream", "MCP-Protocol-Version": PROTOCOL_VERSION})
        if self.session:
            h["Mcp-Session-Id"] = self.session
        return h

    def _post(self, msg: dict, sink=None) -> tuple[Optional[dict], dict]:
        req = urllib.request.Request(self.url, data=json.dumps(msg).encode("utf-8"), method="POST", headers=self._headers())
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as r:      # noqa: S310 - the operator's configured server
                ctype = r.headers.get("Content-Type", "")
                info = {"session": r.headers.get("Mcp-Session-Id", ""), "status": r.status}
                if "id" not in msg:
                    return None, info
                if "text/event-stream" in ctype:
                    return self._read_sse(r, msg["id"], sink), info
                raw = r.read()
        except urllib.error.HTTPError as e:
            detail = e.read().decode("utf-8", "replace")[:300] if e.fp else ""
            raise McpError(redact.scrub(f"the MCP server answered HTTP {e.code}: {detail}".strip())) from None
        except (urllib.error.URLError, socket.timeout, TimeoutError, OSError) as e:
            raise McpError(redact.scrub(f"the MCP server at {self.url} could not be reached: {getattr(e, 'reason', e)}")) from None
        if not raw.strip():
            return None, info
        try:
            body = json.loads(raw)
        except ValueError:
            raise McpError("the MCP server did not answer JSON") from None
        if isinstance(body, list):
            body = next((b for b in body if isinstance(b, dict) and b.get("id") == msg["id"]), None)
        return body, info

    @staticmethod
    def _read_sse(r, want_id, sink=None) -> Optional[dict]:
        data: list[str] = []
        for line in r:
            line = line.decode("utf-8", "replace").rstrip("\r\n")
            if line == "":
                if data:
                    try:
                        m = json.loads("\n".join(data))
                    except ValueError:
                        m = None
                    data = []
                    if isinstance(m, dict) and m.get("id") == want_id and ("result" in m or "error" in m):
                        return m
                    if sink and isinstance(m, dict) and m.get("method") == "notifications/progress":
                        p = m.get("params") or {}
                        try:
                            sink(p.get("progress"), p.get("total"), str(p.get("message") or ""))
                        except Exception:  # noqa: BLE001 - a sink never breaks the call
                            pass
            elif line.startswith("data:"):
                data.append(line[5:].lstrip())
        if data:
            try:
                m = json.loads("\n".join(data))
                return m if isinstance(m, dict) else None
            except ValueError:
                return None
        return None

    def _init(self) -> None:
        res, info = self._post({"jsonrpc": "2.0", "id": "init", "method": "initialize", "params": {
            "protocolVersion": PROTOCOL_VERSION, "capabilities": {}, "clientInfo": {"name": "genui-sample", "version": "1.0"}}})
        if not res or "result" not in res:
            raise McpError("the MCP server refused initialize: " + redact.scrub(str((res or {}).get("error", ""))))
        self.session = info.get("session") or ""
        self._post({"jsonrpc": "2.0", "method": "notifications/initialized"})
        self.ready = True

    def rpc(self, req):
        try:
            with self._lock:                                  # one initialise at a time; a long wait of one call never holds the others
                if not self.ready:
                    self._init()
            name = (req.get("params") or {}).get("name")
            if req.get("method") == "tools/call" and self.allowed and name not in self.allowed and name not in self.internal:
                return {"jsonrpc": "2.0", "id": req.get("id"), "error": {"code": -32602, "message": f"tool not allowed by mcp.allowed_tools: {name}"}}
            sink = getattr(_local, "sink", None)
            if sink and req.get("method") == "tools/call":
                req = {**req, "params": {**req["params"], "_meta": {**(req["params"].get("_meta") or {}), "progressToken": f"genui-{req.get('id')}"}}}
            res, _ = self._post(req, sink if (sink and req.get("method") == "tools/call") else None)
            if res is None and "id" in req:
                raise McpError("no answer")
            if res is not None and "error" in res and "id" in req and self.session and res["error"].get("code") in (-32001, 404):
                self.ready = False
            return res
        except McpError as e:
            return {"jsonrpc": "2.0", "id": req.get("id"), "error": {"code": -32000, "message": str(e)}}

    def tools(self) -> list[dict]:
        ts = super().tools()
        return [t for t in ts if not self.allowed or t["name"] in self.allowed]


def build(cfg: dict) -> Client:
    mode = str((cfg or {}).get("mode") or "builtin")
    if mode == "builtin":
        return Builtin()
    if mode == "remote":
        return Remote(cfg)
    raise McpError(f"mcp.mode: '{mode}' is not builtin or remote")
