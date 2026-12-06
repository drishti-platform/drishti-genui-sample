# Copyright (c) 2026 Ashutosh Sinha. Proprietary. All rights reserved.
"""The screen stream (Drishti Elements 3.7.0, G02): the ops the page's painter draws while the agent works. The server's part is the first
and the last: the places of the panels that are coming (``skeleton``, sent as soon as a Sutra is being checked and its panels are known) and
the words of a failure (``error``). They travel on the question's activity stream as events of kind ``screen``; the page adds ``panel-add``
for each panel it has bound, and ``done``. The limits are the contract's (``STREAM_LIMITS`` of drishti-views-spec); config.yaml ``stream``
holds them and a test compares them with the vendored library. Words are cut, never refused: a stream that passed a limit would be drawn
as nothing."""
from __future__ import annotations

from typing import Any, Optional

import yaml

from .config import CONFIG

_SEEN: dict[str, None] = {}          # ask ids that were given a skeleton (a repair loop checks the Sutra again: one skeleton per question)
_MAX_SEEN = 200


def settings() -> dict:
    s = {"enabled": True, "max_panels": 200, "max_height": 4000, "max_title": 200, "max_message": 500, **(CONFIG.get("stream") or {})}
    s["heights"] = {"default": 220, **(s.get("heights") or {})}
    return s


def height_of(kind: str, cfg: Optional[dict] = None) -> int:
    cfg = cfg or settings()
    return max(0, min(int(cfg["heights"].get(kind, cfg["heights"]["default"])), int(cfg["max_height"])))


def places(doc: Any, cfg: Optional[dict] = None) -> list[dict]:
    """The places of a Sutra document's own panels, in order: [{id, title, height}], at most ``max_panels`` (a tab's inner panels are drawn by their parent)."""
    cfg = cfg or settings()
    out: list[dict] = []
    for p in (doc.get("panels") if isinstance(doc, dict) else None) or []:
        if len(out) >= cfg["max_panels"]:
            break
        if isinstance(p, dict) and p.get("id") not in (None, ""):
            title = p.get("title")
            out.append({"id": str(p["id"]), "title": str(title).strip()[: cfg["max_title"]] if isinstance(title, (str, int, float)) else "",
                        "height": height_of(str(p.get("kind") or ""), cfg)})
    return out


def skeleton_op(doc: Any, cfg: Optional[dict] = None) -> Optional[dict]:
    p = places(doc, cfg)
    return {"op": "skeleton", "panels": p} if p else None


def error_op(message: str, panel: Optional[str] = None, cfg: Optional[dict] = None) -> dict:
    cfg = cfg or settings()
    text = " ".join(str(message or "the agent could not finish").split())
    if len(text) > cfg["max_message"]:
        text = text[: cfg["max_message"] - 1] + "…"
    op: dict = {"op": "error", "message": text}
    if panel:
        op["panel"] = str(panel)
    return op


def announce(ask_id: Optional[str], sutra_text: str, expand_doc) -> None:
    """Sends the skeleton of ``sutra_text`` once for this question. ``expand_doc(text)`` answers the Sutra document with its fragments written out (so a
    fragment's panels have their ids). Never raises: the stream is a courtesy; the answer does not depend on it."""
    from . import activity
    cfg = settings()
    if not ask_id or not cfg["enabled"] or ask_id in _SEEN:
        return
    try:
        op = skeleton_op(expand_doc(sutra_text), cfg)
    except Exception:  # noqa: BLE001
        return
    if op:
        _SEEN[ask_id] = None
        while len(_SEEN) > _MAX_SEEN:
            _SEEN.pop(next(iter(_SEEN)))
        activity.HUB.emit(ask_id, {"kind": "screen", "ops": [op]})


def fail(ask_id: Optional[str], message: str) -> None:
    from . import activity
    if ask_id and settings()["enabled"]:
        activity.HUB.emit(ask_id, {"kind": "screen", "ops": [error_op(message)]})


def expand_doc(text: str) -> Any:
    from rachana_genui import catalogue as kit_catalogue
    from rachana_genui.settings import settings as kit_settings
    from . import expand
    return expand.expand_text(text, kit_catalogue.load(kit_settings().libraries)).get("doc") or yaml.safe_load(text)
