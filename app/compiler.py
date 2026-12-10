# Copyright (c) 2026 Ashutosh Sinha. Proprietary. All rights reserved.
"""Where the Sutra compiler runs for the server-side check_sutra. The compiler is the vendored Rachana JavaScript bundle (TeaVM build).

The browser always compiles and paints with it. For the mock MCP's check_sutra the server side is ONE setting, ``compiler.server``
(config.yaml, env GENUI_APP_COMPILER_SERVER, or the settings panel at run time):

  v8       run the bundle on V8 through mini-racer, as the kit's drishti_rachana.engine does. Without mini-racer the app still starts, says
           so in one line and uses the browser check
  browser  the server runs only the kit's safety rules (RGK); the full compile check runs in the page on the same bundle and the result is
           posted back, recorded in the agent trace and in the check_token flow. With no page open the check is the RGK rules alone (RGK-150)
  auto     v8 when mini-racer is importable, else browser
"""
from __future__ import annotations

import hashlib
import json
import queue
from collections import OrderedDict
import threading
import time
import uuid
from typing import Any, Optional

from .config import CONFIG, ELEMENTS_VERSION, VENDOR
from .level import LATEST

MODES = ("v8", "browser", "auto")
BUNDLE_DIR = VENDOR / "rachana" / "js" / "bundle"
MISSING_NOTE = "mini-racer not installed: run `pip install mini-racer` to compile on the server; falling back to the browser check"
TIMEOUT = 20.0

_lock = threading.Lock()
_requested = "v8"
_v8: Any = None
_v8_error: Optional[str] = None
_local = threading.local()
WARM_SUTRA = (f"rachana: {LATEST}\nsutra: warm-up\nversion: 1\ndoc: {{summary: warm-up, description: warm-up of the compiler, category: ops}}\n"
              "title: {id: \"'Warm-up'\"}\npanels:\n  - {id: a, kind: prose, text: ready, title: Ready}\n")
_timing: dict = {"start_ms": None, "warm_ms": None}


class SharedV8:
    """ONE V8 isolate for the whole process, loaded at start-up and warmed with a first compile (the bundle's first call is the slow one),
    then shared by every thread under a lock: a compile is some tens of milliseconds, so the lock costs far less than an isolate (and its
    1-2 s start) per worker thread. The same two methods the kit's checker asks of an engine.

    It also reuses compiled Sutras. The compile of a Sutra is a pure function of its text, its file name, the language level, the Rachana
    build and the fragment libraries it reads, so the verdict (problems and plan) is kept under the SHA-256 of exactly those parts, in an LRU of
    ``compiler.cache.max_entries``. A change to any part is a different key: the old entry is never found again and ages out. Only the compile
    is kept: the data a board shows is read from the data host on every view and is never in the cache."""

    def __init__(self, rachana: Any, max_entries: int = 256, enabled: bool = True) -> None:
        self._r = rachana
        self._lock = threading.Lock()
        self._memo: "OrderedDict[str, dict]" = OrderedDict()
        self.max_entries, self.enabled = max(1, int(max_entries)), bool(enabled)
        self.hits = self.misses = 0
        self.salt = hashlib.sha256((str(rachana.version()) + json.dumps(rachana.levels(), sort_keys=True) + ELEMENTS_VERSION).encode()).hexdigest()

    def key(self, sutra: str, file: str, level: Optional[str], files: Optional[dict]) -> str:
        h = hashlib.sha256(self.salt.encode())
        for part in (sutra, file, level or ""):
            h.update(part.encode("utf-8", "replace") + b"\0")
        for k in sorted(files or {}):
            h.update(k.encode() + b"\0" + hashlib.sha256(files[k].encode("utf-8", "replace")).digest())
        return h.hexdigest()

    def check(self, sutra: str, file: str = "board.sutra.yaml", level: Optional[str] = None, files: Optional[dict] = None) -> dict:
        t0 = time.perf_counter()
        key = self.key(sutra, file, level, files) if self.enabled else ""
        with self._lock:
            hit = self._memo.get(key) if self.enabled else None
            if hit is not None:
                self._memo.move_to_end(key)
                self.hits += 1
                _events().append({"fn": "check", "ms": round((time.perf_counter() - t0) * 1000, 1), "where": "cache"})
            else:
                self.misses += 1
                hit = self._r.check(sutra, file, level, files)
                if self.enabled:
                    self._memo[key] = hit
                    while len(self._memo) > self.max_entries:
                        self._memo.popitem(last=False)
        return json.loads(json.dumps(hit))

    def stats(self) -> dict:
        return {"enabled": self.enabled, "entries": len(self._memo), "max_entries": self.max_entries, "hits": self.hits, "misses": self.misses}

    def clear(self) -> None:
        with self._lock:
            self._memo.clear()

    def doc_lint(self, *a: Any, **kw: Any) -> list:
        with self._lock:
            return self._r.doc_lint(*a, **kw)

    def stream(self, op: str, request: dict) -> dict:
        """One call of an open framed stream (Rachana 1.6.0, STREAMING.md): the bundle's StreamAssembler, on the one isolate, under its lock."""
        with self._lock:
            return self._r.stream(op, request)

    def __getattr__(self, name: str) -> Any:
        return getattr(self._r, name)


def v8_available() -> bool:
    try:
        import py_mini_racer  # noqa: F401
        return True
    except ImportError:
        return False


# ---- the browser as a compiler -------------------------------------------------------------------------------------------------
class Broker:
    """Compile requests to the pages that are open (Server-Sent Events) and their answers (POST /api/compiler/result)."""

    def __init__(self) -> None:
        self.listeners: list[queue.Queue] = []
        self.pending: dict[str, dict] = {}
        self.lock = threading.Lock()

    def subscribe(self) -> queue.Queue:
        q: queue.Queue = queue.Queue()
        with self.lock:
            self.listeners.append(q)
        return q

    def unsubscribe(self, q: queue.Queue) -> None:
        with self.lock:
            if q in self.listeners:
                self.listeners.remove(q)

    def count(self) -> int:
        with self.lock:
            return len(self.listeners)

    def request(self, fn: str, request: dict, libraries: list, timeout: float = TIMEOUT) -> Optional[dict]:
        rid = uuid.uuid4().hex[:12]
        slot = {"event": threading.Event(), "result": None, "ms": None}
        with self.lock:
            targets = list(self.listeners)
            self.pending[rid] = slot
        if not targets:
            self.pending.pop(rid, None)
            return None
        t0 = time.perf_counter()
        for q in targets:
            q.put({"id": rid, "fn": fn, "request": request, "libraries": libraries})
        slot["event"].wait(timeout)
        self.pending.pop(rid, None)
        if slot["result"] is None:
            return None
        _events().append({"fn": fn, "ms": round((time.perf_counter() - t0) * 1000, 1), "where": "browser"})
        return slot["result"]

    def post(self, rid: str, result: Any) -> bool:
        slot = self.pending.get(rid)
        if slot is None:
            return False
        slot["result"] = result
        slot["event"].set()
        return True


BROKER = Broker()


def _events() -> list:
    if not hasattr(_local, "events"):
        _local.events = []
    return _local.events


def drain_events() -> list:
    ev, _local.events = _events(), []
    return ev


class BrowserEngine:
    """The two methods the kit's checker asks of an engine, answered by a page."""

    @staticmethod
    def _libs(files: Optional[dict]) -> list:
        return sorted({k.split("/")[1] for k in (files or {}) if k.startswith("rachana_libs/")})

    def check(self, sutra: str, file: str = "board.sutra.yaml", level: Optional[str] = None, files: Optional[dict] = None) -> dict:
        res = BROKER.request("check", {"sutra": sutra, "file": file, "since": level or LATEST}, self._libs(files))
        if res is None:
            return {"ok": True, "problems": [], "browser": "no answer"}
        return res

    def doc_lint(self, text: str, file: str = "sutra.yaml", kind: Optional[str] = None, severity: Optional[str] = None) -> list:
        res = BROKER.request("docLint", {"text": text, "file": file, **({"kind": kind} if kind else {}), **({"severity": severity} if severity else {})}, [])
        return (res or {}).get("problems", [])


_browser = BrowserEngine()


# ---- the setting -----------------------------------------------------------------------------------------------------------------
def configure(mode: str, quiet: bool = False) -> dict:
    global _requested, _v8, _v8_error
    if mode not in MODES:
        raise ValueError(f"compiler.server is one of {', '.join(MODES)}, not {mode!r}")
    with _lock:
        _requested = mode
        _v8_error = None
        if mode in ("v8", "auto") and _v8 is None:
            if not v8_available():
                _v8_error = MISSING_NOTE
                if mode == "v8" and not quiet:
                    print(MISSING_NOTE, flush=True)
            else:
                try:
                    from drishti_rachana.engine import Rachana
                    t0 = time.perf_counter()
                    c = CONFIG["compiler"].get("cache") or {}
                    _v8 = SharedV8(Rachana(bundle_dir=BUNDLE_DIR), c.get("max_entries", 256), c.get("enabled", True))
                    t1 = time.perf_counter()
                    _v8.check(WARM_SUTRA, "warm-up.sutra.yaml", LATEST)          # warm: the first compile pays the isolate's one-time costs
                    _timing.update(start_ms=round((t1 - t0) * 1000), warm_ms=round((time.perf_counter() - t1) * 1000))
                except Exception as e:  # noqa: BLE001 - reported in the status, the browser check stands in
                    _v8_error = f"the V8 compiler could not start ({e}); falling back to the browser check"
                    if not quiet:
                        print(_v8_error, flush=True)
    return status()


def effective() -> str:
    if _requested in ("v8", "auto") and _v8 is not None:
        return "v8"
    return "browser"


def current_engine() -> Any:
    """The engine the kit's checker uses now (None: the kit's own rules only)."""
    if effective() == "v8":
        return _v8
    return _browser if BROKER.count() else None


def label() -> str:
    e = current_engine()
    return "v8" if e is _v8 and e is not None else "browser" if e is _browser else "unavailable"


def status() -> dict:
    eff = effective()
    return {"requested": _requested, "effective": eff, "v8_available": v8_available(), "browser_pages": BROKER.count(),
            "v8_start_ms": _timing["start_ms"], "v8_warm_ms": _timing["warm_ms"],
            "cache": _v8.stats() if _v8 is not None else None,
            "note": _v8_error or ("" if eff == "v8" else "the full compile check runs in the page on the vendored bundle"), "modes": list(MODES)}
