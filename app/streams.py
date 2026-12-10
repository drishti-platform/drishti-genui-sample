# Copyright (c) 2026 Ashutosh Sinha. Proprietary. All rights reserved.
"""Live feeds from MCP streaming tools, followed by THIS app (the host) with its own credential: never the browser.

A board that publishes a table as ``{stream: "<tool>", arguments?}`` gets a live table on this app's Data Protocol host: ONE upstream subscription
per table, shared by every reader, opened when the first reader reads and closed ``linger`` seconds after the last (drishti_rachana.live.mcp_stream).
The page reads the table as any other live table: snapshot, then keyed changes on ``/rdp/data/changes``. Nothing else changes: no second live path.

The tools are reached through the same MCP client the agent uses: the builtin mock (``streamtools.py``, offline) or the configured remote SAJHA.
Everything is off unless ``mcp.streams.enabled``. A feed that is off, unknown or unreachable never stops the app: the table is empty or holds its
last rows and ``/api/streams`` says why (state live, waiting, stale or off)."""
from __future__ import annotations

import json
import threading
import time
from typing import Any, Optional

from . import streamtools
from .config import CONFIG

TYPES = {"text": "string", "number": "number", "boolean": "boolean", "date": "string", "datetime": "string"}      # the kit's names -> the host's


class StreamError(ValueError):
    def __init__(self, code: str, message: str, table: str = ""):
        super().__init__(message)
        self.code, self.table = code, table


def cfg() -> dict:
    return (CONFIG.get("mcp") or {}).get("streams") or {}


def enabled() -> bool:
    return bool(cfg().get("enabled"))


def allowed_tools() -> list[str]:
    """The streaming tools this app may follow; in builtin mode an empty list means the offline mock feed."""
    a = [str(t) for t in cfg().get("allowed_tools") or []]
    if not a and (CONFIG.get("mcp") or {}).get("mode", "builtin") == "builtin":
        a = [streamtools.FEED]
    return a


def hidden_from_model() -> set[str]:
    """Tools the model never sees (streaming tools and their plumbing): the app follows feeds itself, rows never pass through a model."""
    return (set(streamtools.PLUMBING) | set(allowed_tools())) if enabled() else set()


def internal_tools() -> list[str]:
    """What the app's own client may call besides the model's allow-list: the feeds and the stream plumbing."""
    return [*streamtools.PLUMBING, *allowed_tools()] if enabled() else []


class Feeds:
    def __init__(self, host: Any, rpc: Any) -> None:
        from drishti_rachana.live import FeedSet, from_rpc
        c = cfg()
        self.host, self.client = host, from_rpc(rpc)
        self.set = FeedSet(self.client, enabled=enabled(), allowed_tools=allowed_tools(), max_feeds=int(c.get("max_feeds", 16)),
                           max_waiting=int(c.get("max_waiting", 4)), poll=float(c.get("poll", 1.0)), linger=float(c.get("linger", 30)),
                           stale_after=float(c.get("stale_after", 30)))
        self.bound: dict[str, dict] = {}
        self.lock = threading.Lock()

    def follow(self, name: str, tool: str, arguments: dict) -> None:
        """Make ``name`` a live table of the host that follows ``tool`` (idempotent for the same tool and arguments)."""
        from drishti_rachana.live import FeedError
        from drishti_rachana_genui import streams as kit
        with self.lock:
            same = json.dumps([tool, arguments], sort_keys=True)
            if name in self.bound:
                if self.bound[name]["id"] == same:
                    return
                raise StreamError("RGK-110", f"table '{name}' already follows another feed or other arguments; use another table name", name)
            if name in self.host.tables:
                raise StreamError("RGK-110", f"'{name}' is a table of this host, not a feed; use another table name", name)
            if tool not in self.set.allowed:
                raise StreamError("RGK-190", f"table '{name}': stream '{tool}' is not on mcp.streams.allowed_tools", name)
            try:
                d = self.client.call_tool("sajha_stream_describe", {"tool": tool})
            except Exception as e:  # noqa: BLE001
                raise StreamError("RGK-193", f"table '{name}': the stream '{tool}' could not be described: {str(e)[:160]}", name) from None
            shape = kit.feed_shape(d)
            if not shape["key"]:
                raise StreamError("RGK-193", f"table '{name}': the stream '{tool}' has no key field; a keyed feed is needed", name)
            cols = [(c["name"], TYPES.get(c["type"], "string")) for c in shape["columns"]]
            try:
                s = self.set.declare(name, tool, arguments, key=shape["key"], columns=[n for n, _ in cols])
            except FeedError as e:
                raise StreamError("RGK-191" if e.code == "cap" else "RGK-190", str(e), name) from None
            self.host.add_table(name, s.snapshot, shape["key"], str(d.get("description") or tool).split("\n")[0][:120],
                                {"columns": [{"name": n, "type": t} for n, t in cols], "key": shape["key"],
                                 "can": ["page", "sort", "filter", "offset", "count", "changes"]})
            self.host.set_live(name, s.changes)
            self.bound[name] = {"id": same, "tool": tool, "arguments": arguments}

    def status(self, names: Optional[list[str]] = None) -> dict:
        feeds = {}
        for n, b in self.bound.items():
            if names is not None and n not in names:
                continue
            s = self.set.streams.get(n)
            f = s.feed() if s else {"state": "off"}
            if "since" in f:                                  # the follower's clock is monotonic: the page is given a time of day
                ago = time.monotonic() - f["since"]
                f = {**f, "since": round(time.time() - ago, 3), "at": time.strftime("%H:%M:%S", time.localtime(time.time() - ago))}
            feeds[n] = {"tool": b["tool"], "arguments": b["arguments"], **f, "epoch": s.epoch if s else 0,
                        "readers": len(self.host.tables[n].subs) if n in self.host.tables else 0}
        return {"enabled": enabled(), "feeds": feeds, "max_feeds": self.set.max_feeds}

    def stop(self) -> None:
        self.set.stop()


FEEDS: Optional[Feeds] = None
BOARD_FEEDS: dict[str, list[str]] = {}          # board id -> its stream tables (the page's feed chip asks for these)


def setup(host: Any, rpc: Any) -> None:
    """Called once by the application with its Data Protocol host and the MCP function the feeds are read through."""
    global FEEDS
    if enabled() and FEEDS is None:
        FEEDS = Feeds(host, rpc)


def follow_sources(tables: dict) -> tuple[dict, list[str]]:
    """The ``tables`` of a publish_ui call with each ``{stream, arguments?}`` source turned into this host's live table (a ``{protocol, table}``
    source of the app's own Data Protocol base). Returns (tables, the stream tables' names). Raises StreamError."""
    from . import mcp
    names = [n for n, s in tables.items() if isinstance(s, dict) and "stream" in s]
    if not names:
        return tables, []
    if not enabled() or FEEDS is None:
        raise StreamError("RGK-190", "live feeds are off here (mcp.streams.enabled is false)", names[0])
    if len(names) > int(cfg().get("max_stream_tables", 4)):
        raise StreamError("RGK-191", f"more than {cfg().get('max_stream_tables', 4)} stream tables on one board")
    out = dict(tables)
    for n in names:
        s = tables[n]
        if len(s) > (2 if "arguments" in s else 1):
            raise StreamError("RGK-110", f"table '{n}': a stream source is {{stream, arguments?}} only", n)
        FEEDS.follow(n, str(s["stream"]), dict(s.get("arguments") or {}))
        out[n] = {"protocol": mcp.public_url() + mcp.DATA_BASE, "table": n}
    return out, names


def status(board: Optional[str] = None) -> dict:
    if FEEDS is None:
        return {"enabled": False, "feeds": {}}
    return FEEDS.status(BOARD_FEEDS.get(board, []) if board else None)
