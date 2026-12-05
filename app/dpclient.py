# Copyright (c) 2026 Ashutosh Sinha. Proprietary. All rights reserved.
"""The one client of a Drishti server's Data Protocol (``drishti.data_protocol`` in config.yaml).

* Auth: a personal API token, sent as ``Authorization: Bearer <token>`` on EVERY call. The token is read from the environment variable NAMED by
  ``drishti.token_env`` (default GENUI_APP_DRISHTI_TOKEN); it is never in a file, a log, a trace or a page (``redact`` scrubs it).
* :func:`call`: one HTTP call (GET, or POST with a JSON body) that records the outcome in :func:`status`.
* :func:`rows`: the rows of a kind (trade, counterparty, book, desk) read through ``POST {base}/tables/<table>/query`` and renamed to this
  app's columns by ``drishti.tables`` (config.yaml). ``None`` when Drishti is not set or does not answer: the caller then uses the sample data.
* :func:`status`: ``{configured, ok, message}``, what the page's banner and the activity sidebar show: a configured Drishti that does not answer is
  never silent."""
from __future__ import annotations

import json
import logging
import os
import threading
import time
import urllib.error
import urllib.request
from typing import Any, Optional
from urllib.parse import urlsplit

from . import redact
from .config import CONFIG

log = logging.getLogger("genui.drishti")

_LOCK = threading.Lock()
_STATE: dict[str, Any] = {"ok": None, "message": "", "at": 0.0}
_ROWS: dict[str, tuple[float, Optional[list[dict]]]] = {}      # kind -> (when, rows or None for a failure: not retried until the cache time passes)


def settings() -> dict:
    return CONFIG.get("drishti") or {}


def base() -> str:
    return str(settings().get("data_protocol") or "").rstrip("/")


def configured() -> bool:
    return bool(base())


def token() -> str:
    """The token from the environment variable the setting names ('' when unset). Remembered so every log, trace and page is scrubbed of it."""
    name = str(settings().get("token_env") or "")
    v = os.environ.get(name, "") if name else ""
    if v:
        redact.remember(v)
    return v


def _set(ok: bool, message: str = "") -> None:
    with _LOCK:
        if _STATE["ok"] != ok or _STATE["message"] != message:
            (log.info if ok else log.warning)("drishti %s%s", "reachable" if ok else "not usable: ", message)
        _STATE.update(ok=ok, message=message, at=time.monotonic())


def note_failure(message: str) -> None:
    _set(False, redact.scrub(message))


def note_ok() -> None:
    _set(True, "")


def headers(extra: Optional[dict] = None) -> dict:
    h = {"Accept": "application/json", **(extra or {})}
    t = token()
    if t:
        h["Authorization"] = "Bearer " + t
    return h


def explain(code: int, body: Any = None) -> str:
    """One plain sentence for a refusal (never the token)."""
    why = ""
    if isinstance(body, dict):
        e = body.get("error") if isinstance(body.get("error"), (dict, str)) else body
        why = (e.get("message") or e.get("code") or "") if isinstance(e, dict) else str(e)
    if code in (401, 403):
        hint = "" if token() else f" (the environment variable {settings().get('token_env')} is not set)"
        return f"Drishti refused the token ({code}{': ' + str(why) if why else ''}){hint}"
    return f"Drishti answered {code}{': ' + str(why) if why else ''}"


def call(method: str, path: str, body: Optional[dict] = None, etag: Optional[str] = None) -> tuple[int, Optional[dict], Optional[str]]:
    """One call to ``{base}{path}``: (status, JSON or None, ETag). Raises only on a network failure (the caller decides what it means)."""
    url = base() + path
    if urlsplit(url).scheme not in ("http", "https"):
        raise ValueError("drishti.data_protocol is not an http(s) address")
    data = json.dumps(body).encode("utf-8") if body is not None else None
    req = urllib.request.Request(url, data=data, method=method, headers=headers(
        {**({"Content-Type": "application/json"} if data else {}), **({"If-None-Match": etag} if etag else {})}))
    timeout = float(settings().get("timeout_seconds", 3))
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:     # noqa: S310 - the operator's own setting, http or https only (checked above)
            raw = r.read().decode("utf-8")
            return r.status, (json.loads(raw) if raw else None), r.headers.get("ETag")
    except urllib.error.HTTPError as e:
        try:
            parsed = json.loads(e.read().decode("utf-8") or "null")
        except Exception:  # noqa: BLE001
            parsed = None
        return e.code, parsed if isinstance(parsed, dict) else None, None


def status() -> dict:
    """What the page says about Drishti: {configured, ok, message}. ``ok`` is None until a call was made."""
    with _LOCK:
        ok, msg = _STATE["ok"], _STATE["message"]
    if not configured():
        return {"configured": False, "ok": None, "message": ""}
    return {"configured": True, "ok": ok, "message": msg}


def banner() -> str:
    """The sentence of the banner ('' when there is nothing to say)."""
    from . import entities
    if not configured():
        return ""
    if status()["ok"] is None:
        entities.drishti_map()          # the first look (cached afterwards): the page never says nothing about a configured Drishti
    s = status()
    if s["ok"] is False:
        return "Drishti not reachable: using sample data" + (f" ({s['message']})" if s["message"] else "")
    return ""


def reset() -> None:
    with _LOCK:
        _STATE.update(ok=None, message="", at=0.0)
        _ROWS.clear()


# ---- the rows of a kind ------------------------------------------------------------------------------------------------
def _cell(v: Any) -> Any:
    return v


def rows(kind: str) -> Optional[list[dict]]:
    """The rows of ``kind`` from Drishti, columns renamed by ``drishti.tables.<kind>.columns`` ({ours: theirs}); None when Drishti is not set or
    cannot give them (the cause goes to :func:`status`)."""
    if not configured():
        return None
    spec = (settings().get("tables") or {}).get(kind)
    if not spec:
        return None
    ttl = float(settings().get("cache_seconds", 60))
    with _LOCK:
        hit = _ROWS.get(kind)
        if hit and time.monotonic() - hit[0] < ttl:
            return hit[1]
    cols = dict(spec.get("columns") or {})
    body = {"columns": list(dict.fromkeys(cols.values())), "limit": int(settings().get("max_rows", 500)), "offset": 0}
    try:
        code, doc, _ = call("POST", f"/tables/{spec.get('table', kind)}/query", body)
    except Exception as e:  # noqa: BLE001 - an unreachable Drishti is shown, never an error page
        note_failure(f"not reachable ({e.__class__.__name__})")
        _remember(kind, None)
        return None
    if code != 200 or not isinstance(doc, dict) or "values" not in doc:
        note_failure(explain(code, doc) if code != 200 else "no usable answer from the table query")
        _remember(kind, None)
        return None
    names = list(doc.get("columns") or body["columns"])
    ours = {theirs: k for k, theirs in cols.items()}
    out = [{ours[n]: row[i] for i, n in enumerate(names) if n in ours} for row in doc["values"]]
    note_ok()
    _remember(kind, out)
    return out


def _remember(kind: str, out: Optional[list[dict]]) -> None:
    with _LOCK:
        _ROWS[kind] = (time.monotonic(), out)
