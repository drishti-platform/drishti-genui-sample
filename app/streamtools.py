# Copyright (c) 2026 Ashutosh Sinha. Proprietary. All rights reserved.
"""Mock SAJHA streaming tools for the builtin MCP mode, so the live-feed demo runs offline: ``fx_quotes_stream`` (open), ``sajha_stream_read`` and
``sajha_stream_close``, plus ``sajha_stream_describe`` (the shape of the feed), with the results SAJHA 8.22 gives (``stream_id``, ``cursor``,
``rows`` / ``events``, ``gap``, ``stop_reason``). The data is the existing ticker's: a private seeded generator of live_prices, stepped by the
clock whenever a tool is called, so it needs no thread. The in-memory log and cursors are drishti_rachana.live.fake_stream (the same stand-in
the Rachana tests use); nothing here reaches a network."""
from __future__ import annotations

import threading
import time
from typing import Any, Optional

from . import ticks as tk

FEED = "fx_quotes_stream"
PLUMBING = ("sajha_stream_read", "sajha_stream_close", "sajha_stream_describe")
NAMES = (FEED, *PLUMBING)
SCHEMA = {n: ("number" if t == tk.N else "string") for n, t in tk.PRICE_COLUMNS}
DEFINITIONS = {
    FEED: {"description": "Opens a live feed of FX and rates prices, one row per symbol (a mock of a SAJHA streaming tool). Returns stream_id, cursor and the first state view.",
           "inputSchema": {"type": "object", "properties": {"mode": {"type": "string", "enum": ["state", "events"]}, "start": {}}}},
    "sajha_stream_read": {"description": "The next bounded result of an open stream from its cursor.",
                          "inputSchema": {"type": "object", "properties": {"stream_id": {"type": "string"}, "cursor": {"type": "string"}, "mode": {"type": "string"}, "wait_ms": {"type": "integer"}}, "required": ["stream_id", "cursor"]}},
    "sajha_stream_close": {"description": "Ends an open stream.", "inputSchema": {"type": "object", "properties": {"stream_id": {"type": "string"}}, "required": ["stream_id"]}},
    "sajha_stream_describe": {"description": "Describes one streaming tool: key field, event schema, modes.",
                              "inputSchema": {"type": "object", "properties": {"tool": {"type": "string"}}, "required": ["tool"]}},
}
_mock: Optional["Mock"] = None
_lock = threading.Lock()


class Mock:
    def __init__(self, seed: int, rate: float) -> None:
        from drishti_rachana.live.fake_stream import FakeSajhaStreams
        self.gen = tk.TickGenerator(seed + 57, rate)
        self.rate = max(0.1, float(rate))
        self.t0 = time.monotonic()
        self.lock = threading.Lock()
        self.fake = FakeSajhaStreams(wait_cap=1.0, tick=self.advance)
        self.fake.feed(FEED, "$.symbol")
        for s in self.gen.prices:
            self._publish(s)

    def _publish(self, symbol: str) -> None:
        p = self.gen.prices[symbol]
        self.fake.publish(FEED, {k: p[k] for k, _ in tk.PRICE_COLUMNS})

    def advance(self) -> None:
        """Step the generator for the time that passed (at most 20 steps a call) and log each changed price."""
        with self.lock:
            n = min(int((time.monotonic() - self.t0) * self.rate), 20)
            if n <= 0:
                return
            self.t0 += n / self.rate
            for _ in range(n):
                for row in (self.gen.step().get("live_prices") or {}).get("update", []):
                    self._publish(row["symbol"])

    def describe(self) -> dict:
        return {"available": True, "tool": FEED, "description": "Live FX and rates prices, one row per symbol (offline mock of a SAJHA streaming tool).",
                "key_field": "$.symbol", "key_arguments": [], "modes": ["state", "digest", "events"], "event_schema": dict(SCHEMA),
                "limits": {"max_events": 200, "max_state_rows": 200}}

    def call(self, name: str, args: dict) -> dict:
        if name == "sajha_stream_describe":
            if args.get("tool") != FEED:
                raise ValueError(f"{args.get('tool')} is not a streaming tool you can use")
            return self.describe()
        return self.fake.call_tool(name, args)


def mock() -> Mock:
    global _mock
    with _lock:
        if _mock is None:
            from .config import CONFIG
            t = tk.settings(CONFIG)
            _mock = Mock(int(CONFIG["seed"]) + int(t["seed_offset"]), float(t["ticks_per_second"]))
        return _mock


def reset() -> None:
    global _mock
    with _lock:
        _mock = None


def call(name: str, args: dict) -> dict:
    """One call of a mock streaming tool; an error is raised as ValueError (the MCP handler turns it into an error result)."""
    from drishti_rachana.live.mcp_stream import ToolError
    try:
        return mock().call(name, args)
    except ToolError as e:
        raise ValueError(str(e)) from None


def hidden() -> set[str]:
    """Tool names the model is never offered: the streaming tools and their plumbing (rows never pass through a model)."""
    from .config import CONFIG
    return set(PLUMBING) | set(((CONFIG.get("mcp") or {}).get("streams") or {}).get("allowed_tools") or []) | {FEED}
