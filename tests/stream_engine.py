# Copyright (c) 2026 Ashutosh Sinha. Proprietary. All rights reserved.
"""TEST AID: the ``stream(op, request)`` call of the Rachana 1.6.0 bundle (framed streaming, STREAMING.md), for a vendored bundle that is older.

The meaning is Core's (the bundle on V8), which this app uses once the 1.6.0 bundle is vendored. This stand-in keeps the same call and the same
answers (steps with ops and problems) and draws every panel from a REAL compile: the Node engine compiles the head with the panels so far, and the
panel's own view is the panel of the op, so the browser tests paint real PanelViews. What it does not do: holding a panel that waits for another,
the end-of-stream resend, and the 1.6.0 limits' details. ``view`` reports ``assembled`` and ``streamed``."""
from __future__ import annotations

import json
import re
import time
from typing import Any

from node_engine import NodeEngine


class StreamNodeEngine(NodeEngine):
    def __init__(self) -> None:
        super().__init__()
        self._streams: dict[int, dict] = {}
        self._n = 0

    # ---- the framed stream ------------------------------------------------------------------------------------------
    def stream(self, op: str, r: dict[str, Any]) -> dict[str, Any]:
        if op == "open":
            self._n += 1
            self._streams[self._n] = {"limits": r.get("limits") or {}, "given": r.get("given") or {}, "files": r.get("files") or {}, "state": "new", "head": None,
                                      "panels": [], "tries": {}, "drawn": {}, "last": 0}
            return {"id": self._n}
        if op == "close":
            self._streams.pop(r["id"], None)
            return {}
        s = self._streams[r["id"]]
        if op == "view":
            return {"state": s["state"], "assembled": self._text(s), "streamed": {"panels": list(s["drawn"].values())}, "viewModel": None}
        at = int(r.get("at") or time.time() * 1000)
        step: dict[str, Any] = {"accepted": False, "state": s["state"], "ops": [], "problems": []}
        lim = s["limits"]
        if s["state"] in ("done", "failed"):
            return self._problem(step, "RCH-5041", "the stream has ended")
        if s["state"] == "open" and at - s["last"] > lim.get("quietMs", 30000):
            return self._fail(s, step, "RCH-5043", "the stream was quiet for too long")
        s["last"] = at
        if op == "begin":
            head = r["head"]
            if s["state"] != "new" or "panels" in head:
                return self._problem(step, "RCH-5041" if s["state"] != "new" else "RCH-5045", "a head is the first frame and has no panels")
            s.update(head=head, state="open")
            title = str(head.get("sutra") or "")
            step.update(accepted=True, state="open", ops=[{"op": "paint", "viewModel": {"title": {"pill": None, "id": title, "with": None}, "panels": []}}])
            if r.get("plan"):
                step["ops"].append({"op": "skeleton", "panels": [{"id": p["id"], "title": p.get("title", ""), "height": 260} for p in r["plan"]]})
            return step
        if s["state"] != "open":
            return self._problem(step, "RCH-5041", "a frame before the head")
        if op == "panel":
            p = r["panel"]
            pid = str(p.get("id") or "")
            if len(s["panels"]) >= lim.get("maxPanels", 60) and not any(x is p or x.get("id") == pid for x in s["panels"]):
                return self._fail(s, step, "RCH-5042", "too many panels")
            known = pid and any(x.get("id") == pid for x in s["panels"])
            trial = [p if (pid and x.get("id") == pid) else x for x in s["panels"]] if known else s["panels"] + [p]
            try:
                views = self._compile(s, trial)
            except RuntimeError as e:
                m = re.search(r"RCH-\d+", str(e))
                s["tries"][pid] = s["tries"].get(pid, 0) + 1
                step["problems"].append({"code": m.group(0) if m else "RCH-2002", "severity": "error", "message": str(e)[:400], "place": pid})
                return step
            s["panels"] = trial
            fresh = [v for v in views if v.get("id") not in s["drawn"] or (pid and v.get("id") == pid)]
            for v in fresh:
                step["ops"].append({"op": "panel-replace" if v["id"] in s["drawn"] else "panel-add", "panel": v})
                s["drawn"][v["id"]] = v
            step["accepted"] = True
            return step
        if op == "tick":
            step["accepted"] = True
            return step
        if op == "end":
            s["state"] = "done"
            step.update(accepted=True, state="done", ops=[{"op": "done"}], matched=True, replaced=[])
            return step
        raise ValueError(op)

    @staticmethod
    def _problem(step: dict, code: str, message: str) -> dict:
        step["problems"].append({"code": code, "severity": "error", "message": message})
        return step

    def _fail(self, s: dict, step: dict, code: str, message: str) -> dict:
        s["state"] = "failed"
        step.update(state="failed", ops=[{"op": "error", "message": message}, {"op": "done"}])
        return self._problem(step, code, message)

    @staticmethod
    def _text(s: dict) -> str:
        import yaml
        return yaml.safe_dump({**(s["head"] or {}), "panels": s["panels"]}, sort_keys=False)

    def _compile(self, s: dict, panels: list) -> list:
        head = dict(s["head"])
        text = json.dumps({**head, "panels": panels})                      # JSON is YAML: values as sent
        given = {"record": {}, "tables": s["given"].get("tables") or {}, **{k: v for k, v in s["given"].items() if k != "tables"}}
        out = self._call("view", {"sutra": text, "since": str(head.get("rachana") or "1.4"), "files": s["files"], "given": given})
        return (out.get("viewModel") or {}).get("panels") or []
