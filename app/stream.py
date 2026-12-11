# Copyright (c) 2026 Ashutosh Sinha. Proprietary. All rights reserved.
"""The screen stream (Drishti Elements 3.8.1 painter, Rachana 1.6.0 framed streaming): the ops the page's painter draws while the agent writes a screen.

The agent writes the screen with three MCP tools (``begin_ui``, ``add_panel``, ``end_ui``); Rachana's StreamAssembler answers each call with a step whose
``problems`` go back to the agent and whose ``ops`` (``paint``, ``skeleton``, ``panel-add`` / ``panel-replace`` with the datasets they read, ``error`` with
its ``place``, ``done``) are relayed here, as they happen, to the question's activity stream as events of kind ``screen``. The page draws them. This app
makes no op of its own except the words of a failure (``error``): there is no replay from a finished view. ``config.yaml`` ``stream`` holds the switch and
the limits (never above the painter's: a test compares them with the vendored library); ``stream.enabled: false`` paints the answer at once."""
from __future__ import annotations

import contextlib
import threading
from typing import Any, Iterator, Optional

from .config import CONFIG

_LOCAL = threading.local()
_ASK_OF: dict[str, str] = {}          # board id -> the question whose activity stream hears its ops
_MAX_BOARDS = 200
_installed = False


def settings() -> dict:
    return {"enabled": True, "max_panels": 60, "max_message": 500, **(CONFIG.get("stream") or {})}


def error_op(message: str, place: Optional[str] = None, cfg: Optional[dict] = None) -> dict:
    cfg = cfg or settings()
    text = " ".join(str(message or "the agent could not finish").split())
    if len(text) > cfg["max_message"]:
        text = text[: cfg["max_message"] - 1] + "…"
    op: dict = {"op": "error", "message": text}
    if place:
        op["place"] = str(place)
    return op


def fail(ask_id: Optional[str], message: str) -> None:
    from . import activity
    if ask_id and settings()["enabled"]:
        activity.HUB.emit(ask_id, {"kind": "screen", "ops": [error_op(message)]})


@contextlib.contextmanager
def asking(ask_id: Optional[str]) -> Iterator[None]:
    """The question a tool call runs for (this thread): the ops of a stream it begins go to that question's activity stream."""
    before = getattr(_LOCAL, "ask", None)
    _LOCAL.ask = ask_id
    try:
        yield
    finally:
        _LOCAL.ask = before


def relay(board: str, ops: list, step: Any = None) -> None:
    """The kit's sink: the ops of one step of a stream, to the activity stream of the question that began it. Never raises."""
    from . import activity
    if not settings()["enabled"] or not ops:
        return
    ask = getattr(_LOCAL, "ask", None) or _ASK_OF.get(board)          # a call's own question first (a board streamed again follows the new one); a timer's tick has none
    if not ask:
        return
    _ASK_OF.pop(board, None)
    _ASK_OF[board] = ask
    while len(_ASK_OF) > _MAX_BOARDS:
        _ASK_OF.pop(next(iter(_ASK_OF)))
    activity.HUB.emit(ask, {"kind": "screen", "ops": ops})


def install() -> None:
    """Hear the kit's streams (once)."""
    global _installed
    if _installed:
        return
    from drishti_rachana_genui import framed
    framed.add_sink(relay)
    _installed = True
