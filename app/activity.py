# Copyright (c) 2026 Ashutosh Sinha. Proprietary. All rights reserved.
"""The live activity of one question: every step of the agent (the mock planner or the live model loop) is an EVENT, published here the moment
it happens and streamed to the page over Server-Sent Events at ``/api/ask/<ask id>/events``, so the sidebar shows the work while it runs.

One event model: an event is a trace entry (planner.Tools.trace, which is the persisted copy that the answer returns) plus a ``phase``:
``start`` when a tool call begins (a spinner), ``end`` when it returns (its time and a one-line result). Notes the agent says, compile events and
stages ("Understanding the question...") are events too; ``done`` closes the stream. Every event is scrubbed of secrets before it is stored."""
from __future__ import annotations

import json
import queue
import threading
import time
from collections import OrderedDict
from typing import Any, Iterator, Optional

from . import redact

MAX_RUNS = 40            # asks kept for a late subscriber (the page opens the stream just before it asks)
MAX_EVENTS = 600         # events kept per ask
EXCERPT = 1500           # characters of a request or result shown in an entry's details


def clip(value: Any, n: int = EXCERPT) -> str:
    text = value if isinstance(value, str) else json.dumps(value, default=str, ensure_ascii=False)
    return text if len(text) <= n else text[:n] + f"... [{len(text) - n} more characters]"


class Run:
    def __init__(self) -> None:
        self.events: list[dict] = []
        self.subs: list[queue.Queue] = []
        self.done = False
        self.born = time.time()


class Hub:
    def __init__(self) -> None:
        self.runs: "OrderedDict[str, Run]" = OrderedDict()
        self.lock = threading.Lock()

    def _run(self, ask_id: str) -> Run:
        with self.lock:
            r = self.runs.get(ask_id)
            if r is None:
                r = self.runs[ask_id] = Run()
                while len(self.runs) > MAX_RUNS:
                    self.runs.popitem(last=False)
            return r

    def start(self, ask_id: str) -> None:
        self._run(ask_id)

    def emit(self, ask_id: Optional[str], event: dict) -> None:
        if not ask_id:
            return
        ev = redact.scrub({"t": round(time.time(), 3), **event})
        r = self._run(ask_id)
        with self.lock:
            if len(r.events) < MAX_EVENTS:
                r.events.append(ev)
            subs = list(r.subs)
        for q in subs:
            q.put(ev)

    def finish(self, ask_id: Optional[str], ok: bool, title: str = "", error: str = "") -> None:
        if not ask_id:
            return
        self.emit(ask_id, {"kind": "done", "ok": ok, "title": title, "error": error})
        r = self._run(ask_id)
        with self.lock:
            r.done = True

    def stream(self, ask_id: str, stop=lambda: False, heartbeat: float = 5.0) -> Iterator[str]:
        """SSE text frames: the events so far, then each new one, until ``done`` (or ``stop()``)."""
        r = self._run(ask_id)
        q: queue.Queue = queue.Queue()
        with self.lock:
            past = list(r.events)
            r.subs.append(q)
        try:
            for ev in past:
                yield self._frame(ev)
                if ev["kind"] == "done":
                    return
            while not stop():
                try:
                    ev = q.get(timeout=heartbeat)
                except queue.Empty:
                    yield ": keep-alive\n\n"
                    continue
                yield self._frame(ev)
                if ev["kind"] == "done":
                    return
        finally:
            with self.lock:
                if q in r.subs:
                    r.subs.remove(q)

    @staticmethod
    def _frame(ev: dict) -> str:
        return f"event: step\ndata: {json.dumps(ev, default=str)}\n\n"


HUB = Hub()


def args_line(tool: str, args: dict) -> str:
    """A short, readable summary of a tool call's arguments for the sidebar."""
    a = args if isinstance(args, dict) else {}
    if tool == "describe_data":
        return str(a.get("table") or a.get("query") or "all tables")[:70]
    if tool == "search_fragments":
        return f"“{str(a.get('query', ''))[:60]}”"
    if tool == "get_fragment":
        return str(a.get("id", ""))[:70]
    if tool == "check_sutra":
        return f"{len(str(a.get('sutra', '')))} characters, {len(a.get('tables') or {})} table(s)"
    if tool == "publish_ui":
        return str(a.get("title", ""))[:70]
    if tool == "begin_ui":
        return str(a.get("title") or (a.get("head") or {}).get("sutra") or "")[:70]
    if tool == "add_panel":
        return str((a.get("panel") or {}).get("id") or (a.get("panel") or {}).get("use") or "")[:70]
    if tool == "end_ui":
        return "the whole screen"
    return clip(a, 70)


def ok_of(tool: str, out: Any) -> bool:
    if not isinstance(out, dict):
        return True
    if out.get("error"):
        return False
    if tool == "check_sutra":
        return bool(out.get("ok"))
    if tool == "publish_ui" or tool == "end_ui":
        return bool(out.get("published"))
    if tool in ("begin_ui", "add_panel"):
        return bool(out.get("accepted"))
    if tool == "get_fragment":
        return out.get("found", True) is not False
    return True
