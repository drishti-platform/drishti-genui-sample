# Copyright (c) 2026 Ashutosh Sinha. Proprietary. All rights reserved.
"""The mock agent ("planner"): answers a question the way a model with the five MCP tools would, with NO model: deterministic intent
matching (keywords and patterns), parameters pulled from the words (desk, legal entity, region, date, counterparty ...) and a fixed,
realistic sequence of tool calls, every one made through the mock MCP server's JSON-RPC handler and recorded in the trace:

  describe_data -> search_fragments (per need) -> get_fragment -> assemble the Sutra -> check_sutra -> (repair, check again) -> publish_ui

Swap this module for a real model that calls the same tools at POST /mcp (see README) and nothing else changes: the board, the data host and
the UI are the same. The agent never sees a row: publish_ui is given table SOURCES (the Data Protocol host); the page reads the rows."""
from __future__ import annotations

import difflib
import json
import re
import threading
import time
from typing import Any, Optional

import yaml

from .config import CONFIG
from .level import LATEST
from . import activity, compiler, mcp, mcpclient, mockdata as md, recipes, stream, streams, ticks
from .recipes import BY_ID, EXAMPLES, Params
from .sutra import Draft

ACTIONS: list[dict] = []
SESSIONS: dict[str, dict] = {}
_LOCK = threading.Lock()
STOP = {"a", "an", "the", "me", "show", "give", "of", "for", "to", "and", "i", "can", "with", "by", "is", "are", "what", "how", "my", "our"}

# What a slip looks like in a first draft, so the trace shows a check failing and the agent repairing it (a model's typical mistakes).
SLIPS = {"var-dashboard": ("var99: var99", "var99: var_99"), "limit-breaches": ("table: breaches", "table: breach"),
         "var-explain": ("component: component", "component: componet")}


def ladder() -> list[dict]:
    return [{"id": e.id, "level": e.level, "title": e.title, "question": e.question, "shows": e.shows, "bonus": e.bonus, "refine": e.refine,
             "version": LATEST} for e in EXAMPLES]


def record_action(name: str, body: dict) -> dict:
    ACTIONS.append({"at": time.strftime("%H:%M:%S"), "action": name, "detail": body})
    return {"ok": True, "message": f"{name} recorded (mock: nothing outside this demo was changed)", "action": name}


# ---- the tool client: JSON-RPC to the mock MCP server, in process, traced ---------------------------------------------------------------
STEP_DELAY = float(CONFIG.get("activity", {}).get("mock_step_delay_ms", 0)) / 1000.0          # seconds the mock agent pauses before each tool call (config activity.mock_step_delay_ms), so the sidebar can be watched


class Tools:
    def __init__(self, client=None, ask_id: Optional[str] = None) -> None:
        self.ask_id = ask_id                   # the question's activity stream (activity.py): each step is published as it happens
        self.client = client                    # the MCP client (mcpclient.py); None = this app's own tools, in process
        self.trace: list[dict] = []
        self.shapes: dict[str, dict] = {}
        self.said: list[str] = []
        self.parts: list[dict] = []
        self.kinds: dict[str, str] = {}         # table -> where it comes from (describe_data's source-kind): sajha-stream, live-table, snapshot
        self.streaming: tuple = (("begin_ui", "add_panel", "end_ui") if mcp.can_stream() and (client is None or getattr(client, "mode", "builtin") == "builtin") else ())     # the tools that draw the screen as it is written
        self.partners: dict[str, str] = {}      # fragment (no major) -> why it is wanted: a chosen fragment's combines-with, a page template's slot suggestion
        self._id = 0

    def add(self, entry: dict) -> dict:
        """One step of the trace (the persisted copy) and, at the same moment, the same step as an event of the live stream."""
        entry = {"n": len(self.trace) + 1, **entry}
        self.trace.append(entry)
        if entry["kind"] == "tool":
            ev = {k: entry[k] for k in ("n", "kind", "tool", "why", "ms", "summary") if k in entry}
            ev.update(phase="end", ok=activity.ok_of(entry["tool"], entry.get("response")), cached=bool(entry.get("cached")),
                      args=activity.args_line(entry["tool"], (entry.get("request") or {}).get("params", {}).get("arguments", {})),
                      request=activity.clip((entry.get("request") or {}).get("params", {}).get("arguments", {})), result=activity.clip(entry.get("response")))
        else:
            ev = {k: v for k, v in entry.items() if k != "response"}
        activity.HUB.emit(self.ask_id, ev)
        return entry

    def say(self, text: str) -> None:
        self.said.append(text)
        self.add({"kind": "say", "text": text, **({"tone": "repair"} if text.startswith("The check found") else {})})

    def call(self, name: str, args: dict, why: str = "", local: bool = False) -> dict:
        self._id += 1
        req = {"jsonrpc": "2.0", "id": self._id, "method": "tools/call", "params": {"name": name, "arguments": args}}
        if name in ("publish_ui", "end_ui"):
            activity.HUB.emit(self.ask_id, {"kind": "stage", "text": "Publishing board\u2026"})
        activity.HUB.emit(self.ask_id, {"n": len(self.trace) + 1, "kind": "tool", "phase": "start", "tool": name, "why": why, "args": activity.args_line(name, args)})
        if STEP_DELAY > 0:
            time.sleep(STEP_DELAY)
        steps: list[dict] = []

        def progress(n: Any, total: Any, message: str) -> None:        # a step of a long tool call, as it happens (a number and words; the trace keeps them)
            steps.append({"progress": n, "total": total, "message": message})
            activity.HUB.emit(self.ask_id, {"kind": "stage", "text": f"{name}: {message or 'working'}" + (f" ({n}/{total})" if n is not None and total else "")})
        t0 = time.perf_counter()
        remote = self.client is not None and not local
        if remote:
            mcpclient.set_progress_sink(progress)
        try:
            with stream.asking(self.ask_id):                  # the ops of a stream this call makes go to this question's screen
                res = self.client.rpc(req) if remote else mcp.handle_rpc(req)
        finally:
            if remote:
                mcpclient.set_progress_sink(None)
        ms = round((time.perf_counter() - t0) * 1000, 1)
        out = mcpclient.structured(res)
        events = compiler.drain_events()
        cached = any(ev["where"] == "cache" for ev in events)
        summary = summarize(name, out) + (" (cached)" if cached else "")
        self.add({"kind": "tool", "tool": name, "why": why, "request": req, "response": out, "ms": ms, "summary": summary, **({"cached": True} if cached else {}),
                  **({"progress": steps} if steps else {})})
        for ev in events:                              # the page compiled for check_sutra (compiler.server = browser): in the trace
            text = (f"check_sutra cached: this exact Sutra, on this Rachana build and these libraries, was compiled before; the stored verdict was reused in "
                    f"{ev['ms']} ms (the data is read fresh when the board paints)" if ev["where"] == "cache" else
                    f"the page compiled on the vendored Rachana bundle ({ev['fn']}, {ev['ms']} ms) and posted the verdict back")
            self.add({"kind": "compile", "where": ev["where"], "fn": ev["fn"], "ms": ev["ms"], "text": text})
        return out

    def shape(self, view: str) -> dict:
        return self.shapes[view]

    # ---- composing: a part of the screen, found in the catalogue --------------------------------------------------------------------
    def part(self, d: Draft, ask: str, entry: Optional[str], record: bool = False, over: Optional[dict] = None, span: Optional[int] = None,
             on: Optional[dict] = None) -> dict:
        """One part of the screen, from the whole catalogue. The agent searches with the words of the need and the shape of the entry's
        columns (search_fragments), takes the best-ranked fragment that is written at this Sutra's language level and whose parameters the
        columns cover, reads its interface (get_fragment) and composes the ``use:`` from the mapping the search returned, then sets what the
        layout wants (title, width, an event handler) where the fragment has a parameter for it. No fragment is named by a recipe."""
        view = d.data[entry].get("table", entry) if entry else None
        tables = {}
        if entry:
            shape = dict(self.shape(view))
            if record:
                shape["as"] = "record"
            tables = {entry: shape}
        res = self.call("search_fragments", {"query": ask, "tables": tables, "limit": 10}, why=f"find a fragment for: {ask}")
        results = res.get("results", [])
        skipped, pick, rank = [], None, 0
        results = prefer_domain(results, d.level, bool(entry), over or {}, record)
        results = prefer_partner(results, self.partners, d.level, bool(entry), over or {}, record)
        for i, r in enumerate(results, 1):
            if float(r["level"] or 0) > float(d.level):          # levels add: a Sutra uses fragments of its own level and below (Rachana 2.11.17)
                skipped.append(f"{r['id']} (written for Rachana {r['level']}; this Sutra is {d.level})")
                continue
            if entry and not covered(r, over or {}, record):
                skipped.append(f"{r['id']} (its parameters are not all covered by the columns of {view})")
                continue
            if on:                                            # the screen wires an event of the fragment: one that has no such event cannot serve
                have = {x.get("name") for x in (self.get(r["id"]).get("emits") or [])}
                if not set(on) <= have:
                    skipped.append(f"{r['id']} (it has no event {', '.join(sorted(set(on) - have))} to wire)")
                    continue
            pick, rank = r, i
            break
        if pick is None:
            raise RuntimeError(f"no fragment of the catalogue fits '{ask}' at Rachana {d.level}")
        info = self.get(pick["id"])
        use = json.loads(json.dumps(pick["use"]))
        params = info.get("params") or {}
        use.setdefault("with", {})
        laid = {**(over or {}), **({"span": span} if span else {})}
        left = []
        for k, v in laid.items():
            if k in params:
                use["with"][k] = v
            else:
                left.append(k)
        if entry and record:
            for k in record_params(pick["id"]):                 # a parameter that takes a whole record gets the entry's record
                use["with"][k] = f"$.{entry}"
        if on:
            use["on"] = on
        if any(x.get("use") == use["use"] for x in d.panels):          # a fragment used again in one Sutra needs its own name for its panel ids
            use["as"] = f"{entry or 'part'}-{len(d.panels) + 1}"
        taken = getattr(d, "_ids", set())
        mine = panel_ids(pick["id"])
        if "as" not in use and mine & taken:                       # two fragments with a panel of the same id (both have a 'note'): the second is named
            use["as"] = pick["id"].split("/")[1].split("@")[0]
        d._ids = taken | ({f"{use['as']}-{i}" for i in mine} if "as" in use else mine)    # type: ignore[attr-defined]
        d.add_use(use)
        said = f"For '{ask}' the catalogue ranks {len(results)} fragments; I take {pick['id']} (rank {rank}, score {round(pick['score'], 1)})"
        why_partner = self.partners.get(pick["id"].split("@")[0])
        if why_partner:
            said += f", a partner offered by {why_partner}"
        for c in pick.get("combines-with") or []:                     # what this fragment goes with: wanted when a second one is picked
            self.partners.setdefault(str(c.get("fragment")), f"{pick['id'].split('@')[0]} ({c.get('how', 'combines with it')})")
        if skipped:
            said += "; passed over: " + "; ".join(skipped[:3])
        if left:
            said += f". It has no parameter for {', '.join(left)}, so I leave that to its default"
        self.say(said + ".")
        self.parts.append({"ask": ask, "entry": entry, "view": view, "chosen": pick["id"], "rank": rank, "score": pick["score"],
                           "found": [r["id"] for r in results], "passed_over": skipped})
        return use

    def get(self, fid: str) -> dict:
        return self.call("get_fragment", {"id": fid, "include_source": False, "include_example": False}, why=f"read the interface of {fid}")


PAGE_SHAPED = re.compile(r"\b(dashboard|monitor|360|overview|cockpit|workspace|page|review)\b", re.I)
DOMAIN_LIBRARIES = ("market-risk", "credit-risk", "liquidity", "regulatory", "treasury")   # the Rachana domain libraries; banking-risk is this app's incubator
CLOSE = 0.88                                                                               # a domain fragment this close to the best score is preferred


def prefer_domain(results: list[dict], level: str, with_table: bool, over: dict, record: bool) -> list[dict]:
    """The domain libraries are the home of what they cover; banking-risk is where this app tries things first. Among the fragments that fit
    (written at the Sutra's level or below, every parameter covered), a domain library's fragment whose score is within CLOSE of the best fit's is
    taken before banking-risk's. A fragment of banking-risk wins when no domain fragment is that close: it covers the need alone."""
    def fits(r: dict) -> bool:
        return float(r["level"] or 0) <= float(level) and (not with_table or covered(r, over, record))
    ok = [r for r in results if fits(r)]
    if not ok:
        return results
    best = max(r["score"] for r in ok)
    near = [r for r in ok if r["id"].split("/")[0] in DOMAIN_LIBRARIES and r["score"] >= CLOSE * best]
    if not near or ok[0]["id"].split("/")[0] in DOMAIN_LIBRARIES:
        return results
    first = max(near, key=lambda r: r["score"])
    return [first] + [r for r in results if r is not first]


def prefer_partner(results: list[dict], partners: dict[str, str], level: str, with_table: bool, over: dict, record: bool) -> list[dict]:
    """When a second fragment is picked, one that an earlier pick `combines-with` (or that a page template's slot suggests) and that fits goes first if its
    score is within CLOSE of the best fit's: the catalogue's own pairing decides between near equals."""
    if not partners:
        return results
    ok = [r for r in results if float(r["level"] or 0) <= float(level) and (not with_table or covered(r, over, record))]
    if not ok or ok[0]["id"].split("@")[0] in partners:
        return results
    near = [r for r in ok if r["id"].split("@")[0] in partners and r["score"] >= CLOSE * ok[0]["score"]]
    if not near:
        return results
    first = max(near, key=lambda r: r["score"])
    return [first] + [r for r in results if r is not first]


def record_params(fid: str) -> list[str]:
    """The parameters of a fragment that take a whole record (``record{...}``), which the catalogue's fit does not count."""
    from drishti_rachana_genui import catalogue as kit_catalogue
    from drishti_rachana_genui.settings import settings
    e = kit_catalogue.load(settings().libraries).find(fid)
    return [n for n, p in (e.params if e else {}).items() if isinstance(p, dict) and str(p.get("type", "")).startswith("record")]


def panel_ids(fid: str) -> set[str]:
    """The panel ids a fragment declares (read from the catalogue's own copy of its file), to name a use whose ids would collide."""
    from drishti_rachana_genui import catalogue as kit_catalogue
    from drishti_rachana_genui.settings import settings
    cat = kit_catalogue.load(settings().libraries)
    e = cat.find(fid)
    text = cat.libraries[e.library]["files"].get(e.file) if e else None
    return {str(x.get("id")) for x in (yaml.safe_load((text or "").replace("%{", "_{")) or {}).get("panels") or [] if isinstance(x, dict)}


def covered(r: dict, over: dict, record: bool = False) -> bool:
    """Whether the columns of the entry cover the fragment's required parameters, the layout's own values (``over``: a trait, a label) counting as given;
    a record entry covers a parameter that takes a whole record."""
    fit = r.get("fit") or {}
    shape = r.get("shape") or {}
    if record and record_params(r["id"]):
        return True
    if fit.get("coverage", 0) >= 1.0:
        return True
    tables_ok = all((fit.get("tables", {}).get(n) or {}).get("coverage", 0) >= 1.0 for n, t in (shape.get("tables") or {}).items() if t.get("required"))
    values_ok = all(n in fit.get("values", {}) or n in over for n, v in (shape.get("values") or {}).items() if v.get("required"))
    return bool(shape) and tables_ok and values_ok and bool(fit.get("tables") or fit.get("values"))


def summarize(name: str, out: dict) -> str:
    try:
        return _summarize(name, out)
    except (KeyError, TypeError, AttributeError):       # a remote server's answer may be shaped a little differently
        return ""


def _summarize(name: str, out: dict) -> str:
    if "error" in out:
        return "error"
    if name == "describe_data":
        return f"{len(out.get('tables', []))} tables: " + ", ".join(t["name"] for t in out.get("tables", [])[:6])
    if name == "search_fragments":
        return f"{out.get('count', 0)} fragments: " + ", ".join(r["id"] for r in out.get("results", [])[:3])
    if name == "get_fragment":
        return f"{out.get('id')}: " + ", ".join(list(out.get("params", {}))[:6]) if out.get("found") else "not found"
    if name == "check_sutra":
        return ("OK" if out.get("ok") else f"{len([p for p in out.get('problems', []) if p.get('severity') == 'error'])} errors") + f" (attempt {(out.get('attempt') or {}).get('n', '?')})"
    if name in ("publish_ui", "end_ui"):
        return f"board {out.get('board')} v{out.get('version')}" if out.get("published") else "refused: " + (out.get("error") or {}).get("code", "")
    if name == "begin_ui":
        return "the head is drawn" if out.get("accepted") else "refused: " + ((out.get("problems") or [{}])[0].get("code") or (out.get("error") or {}).get("code", ""))
    if name == "add_panel":
        return "drawn" if out.get("accepted") else "refused: " + ((out.get("problems") or [{}])[0].get("code") or "")
    return ""


# ---- understanding the question ---------------------------------------------------------------------------------------------------------------------------
def extract(q: str, example_id: Optional[str] = None) -> Params:
    t = q.lower()
    p = Params()
    for e, region in md.ENTITIES:
        if e.lower() in t:
            p.entity = e
    for word, ent, reg in (("emea", "NB Europe PLC", "EMEA"), ("europe", "NB Europe PLC", "EMEA"), ("amer", "NB Americas LLC", "AMER"),
                           ("americas", "NB Americas LLC", "AMER"), ("apac", "NB Asia Pte", "APAC"), ("asia", "NB Asia Pte", "APAC")):
        if re.search(rf"\b{word}\b", t):
            p.entity, p.region = ent, reg
    for d in md.DESKS:
        if re.search(rf"\b{d.lower()}\b", t):
            p.desk = d
    for _, (_, books, _) in md.DESKS.items():
        for bk in books:
            if bk.lower() in t:
                p.book = bk
    m = re.search(r"\b(20\d\d-\d\d-\d\d)\b", q)
    if m and m.group(1) in md.dates():
        p.date = m.group(1)
    elif "yesterday" in t and example_id not in ("var-explain",):
        p.date = md.dates()[-2]
    for c in md.COUNTERPARTIES:
        if c[0].lower() in t or (c[0].split()[0].lower() in t and len(c[0].split()[0]) > 4 and c[0].split()[0].lower() not in ("great", "lotus")):
            p.counterparty = c[0]
    m = re.search(r"\b(?:rated|rating)\s+(aaa|aa|a|bbb|bb|b)\b", t) or re.search(r"\b(aaa|bbb)\b", t)
    if m:
        p.rating = m.group(1).upper()
    for s in sorted({c[4] for c in md.COUNTERPARTIES}):
        if re.search(rf"\b{re.escape(s.lower())}\b", t) or re.search(rf"\b{re.escape(s.lower().rstrip('s'))}s?\b", t) and len(s) > 4:
            p.sector = s
    for c in sorted({c[2] for c in md.COUNTERPARTIES}):
        if c.lower() in t:
            p.country = c
    if p.counterparty and p.sector == "Banks":
        p.sector = None
    if re.search(r"\bbreach", t):
        p.status = "Breach"
    elif re.search(r"\bwarning", t):
        p.status = "Warning"
    m = re.search(r"\b(onc-1|onc-2|card-1)\b", t)
    if m:
        p.cohort = m.group(1).upper()
    m = re.search(r"\btop\s+(\d+)", t)
    if m:
        p.top = int(m.group(1))
    return p


def score(q: str) -> list[tuple[int, Any]]:
    t = q.lower()
    qs = set(re.findall(r"[a-z0-9&]+", t)) - STOP
    out = []
    for e in EXAMPLES:
        s = 0
        for pat in e.patterns:
            w = 5 if pat.startswith("!") else 2
            if re.search(pat.lstrip("!"), t):
                s += w
        es = set(re.findall(r"[a-z0-9&]+", e.question.lower())) - STOP
        if es and len(qs & es) / len(es) >= 0.6:
            s += 6
        out.append((s, e))
    return sorted(out, key=lambda x: (-x[0], x[1].level))


REFINE = re.compile(r"^\s*(now|only|just|and|also|but|then|restrict|filter|limit|narrow|same|for|switch|change|reset|clear|all\b|back)", re.I)
RESET = re.compile(r"\b(reset|clear|all desks|every desk|everything|no filter|remove (the )?filters?|back to all)\b", re.I)


# ---- the answer ---------------------------------------------------------------------------------------------------------------------------------------------------
def answer(question: str, session_id: str, example_id: Optional[str] = None, ask_id: Optional[str] = None) -> dict:
    from perf import hooks as perf_hooks         # measurement only (perf/hooks.py): records the spans of this question
    return perf_hooks.timed_answer(_answer, question, session_id, example_id, ask_id)


def _answer(question: str, session_id: str, example_id: Optional[str] = None, ask_id: Optional[str] = None) -> dict:
    with _LOCK:                                  # one agent run at a time (the kit's attempt counters and boards are per process)
        sess = SESSIONS.setdefault(session_id, {"board": None, "example": None, "params": Params()})
        tools = Tools(ask_id=ask_id)
        ex = BY_ID.get(example_id) if example_id else None
        refined = False
        ranked = score(question)
        top_score, top_ex = ranked[0]
        if ex is None:
            if top_score >= 2:
                ex = top_ex
            elif sess["example"] and (REFINE.search(question) or extract(question, sess["example"]).given() or RESET.search(question)):
                ex, refined = BY_ID[sess["example"]], True
        params = extract(question, ex.id if ex else None)
        if refined:
            base = sess["params"]
            if RESET.search(question):
                base = Params()
            merged = {**base.given(), **params.given()}
            params = Params(**merged)
            tools.say(f"This refines the previous question ({ex.title}): I keep the screen and change its filters to {params.label() or 'none'}.")
        elif ex and top_score >= 2 and not example_id:
            tools.say(f"I read this as '{ex.title}' (level {ex.level} of the ladder)" + (f"; filters from your words: {params.label()}." if params.given() else "."))
        elif ex and example_id:
            tools.say(f"You picked the example '{ex.title}'.")
        if ex is None:
            return _help(tools, question, sess)
        try:
            return _build(tools, ex, params, sess, question, refined)
        except Exception as e:  # noqa: BLE001 - a recipe bug must not take the page down
            tools.say(f"I could not finish: {e}")
            return {"ok": False, "error": str(e), "trace": tools.trace, "example": ex.id}


def prewarm() -> dict:
    """Compile and check every gallery example once, as a click on it would, without publishing: the compiled results are kept (compiler.py), so the
    first real click is a cache hit. Server V8 only (the browser fallback has no page to compile on at start-up). Returns what it did."""
    t0, done, failed = time.perf_counter(), 0, []
    if compiler.effective() != "v8" or not (CONFIG["compiler"].get("cache") or {}).get("enabled", True):
        return {"done": 0, "skipped": True}
    for ex in EXAMPLES:
        try:
            with _LOCK:
                out = _build(Tools(), ex, extract(ex.question, ex.id), {"no_slip": True}, ex.question, False, dry=True)
            done += bool(out.get("ok"))
            if not out.get("ok"):
                failed.append(ex.id)
        except Exception as e:  # noqa: BLE001 - a pre-warm never stops the app
            failed.append(f"{ex.id}: {e}")
    return {"done": done, "failed": failed, "ms": round((time.perf_counter() - t0) * 1000)}


def _plain(q: str) -> str:
    return " ".join(w for w in re.findall(r"[a-z0-9&]+", q.lower()) if w not in STOP)[:80]


def _build(tools: Tools, ex, params: Params, sess: dict, question: str, refined: bool, dry: bool = False) -> dict:
    p = params
    # 1. what data is there?
    tools.say("First I look at what data I may read: names, columns and types, never rows.")
    found = tools.call("describe_data", {"query": _plain(ex.title + " " + ex.question)[:60], "limit": 20}, why="which tables could answer this?")
    for t in found.get("tables", []):
        tools.shapes[t["name"]] = {"columns": [{"name": c["name"], "type": c["type"]} for c in t["columns"]]}
        tools.kinds[t["name"]] = t.get("source-kind", "")
    for name in ex.tables:
        if name not in tools.shapes:
            r = tools.call("describe_data", {"table": name}, why=f"I need the columns of {name}")
            for t in r.get("tables", []):
                tools.shapes[t["name"]] = {"columns": [{"name": c["name"], "type": c["type"]} for c in t["columns"]]}
    # 1a. the order of sources: a live feed (an MCP streaming tool) first, then a Data Protocol live table, then a snapshot
    swap: dict[str, str] = {}
    if streams.enabled() and any(n in ticks.TABLES for n in ex.tables):
        got = tools.call("describe_data", {"query": "live feed", "limit": 10}, why="is a live feed (a streaming tool) available? Feeds are preferred to live tables, live tables to snapshots")
        for t in got.get("tables", []):
            if t.get("source-kind") != "sajha-stream":
                continue
            tools.shapes[t["name"]] = {"columns": [{"name": c["name"], "type": c["type"]} for c in t["columns"]]}
            tools.kinds[t["name"]] = "sajha-stream"
            have = {c["name"] for c in t["columns"]}
            for name in ex.tables:
                want = {c["name"] for c in tools.shapes.get(name, {}).get("columns", [])}
                if name in ticks.TABLES and want and want <= have and name not in swap:
                    swap[name] = t["name"]
                    tools.say(f"A live feed, {t['name']}, has the columns of {name}; a feed comes before a live table, so I use the feed for it.")
    # 1b. a page-shaped request: ask for a page template (a recipe) first; its slots' suggestions are the fragments to look at first
    if PAGE_SHAPED.search(question + " " + ex.title):
        rec = tools.call("search_fragments", {"query": question, "kind": "recipe", "limit": 3}, why="the request is page-shaped: is there a page template?")
        got = rec.get("results") or []
        if got:
            top = got[0]
            tools.say(f"This asks for a whole page, so I look for a page template first: {top['id']} fits ({len(top.get('slots') or {})} slots). Its slots suggest fragments; "
                      "I look at those first and fill each part from the data I may read.")
            for slot, info in (top.get("slots") or {}).items():
                for sug in info.get("suggest") or []:
                    tools.partners.setdefault(sug, f"the {slot} slot of {top['id'].split('@')[0]}")
        else:
            tools.say("This asks for a whole page; the catalogue has no page template for it, so I compose it part by part.")
    # 2. find fragments, read them, assemble
    tools.say("Now I search the fragment catalogue for each part of the screen, with the shape of the table it would show.")
    b = type("Build", (), {})()
    b.p, b.part, b.say = p, tools.part, tools.say
    b.table = lambda name: swap.get(name, name)             # the table to read for a need: the feed when one answers it
    draft: Draft = ex.build(b)
    text = draft.text()
    tools.say(f"I assemble a Sutra (Rachana {draft.level}): {len(draft.panels)} panels, {len(draft.controls)} dropdown controls, {len(draft.data)} data entries.")
    slip = SLIPS.get(ex.id)
    if slip and slip[0] in text and not sess.get("no_slip"):
        text = text.replace(slip[0], slip[1], 1)
    # 3. check, repair, check
    views = sorted(draft.data[k]["table"] for k in draft.data if "table" in draft.data[k])
    offered = {v: tools.shape(v) for v in dict.fromkeys(views)}
    verdict = None
    for attempt in range(1, 4):
        verdict = tools.call("check_sutra", {"sutra": text, "tables": offered}, why="the mandatory check before publishing")
        errs = [x for x in verdict.get("problems", []) if x.get("severity", "error") == "error"]
        if verdict.get("ok"):
            warn = [x for x in verdict.get("problems", []) if x.get("severity") == "warning"]
            tools.say("The check passes" + (f" with {len(warn)} warnings." if warn else "."))
            break
        tools.say(f"The check found {len(errs)} problem(s): {verdict.get('summary', '')[:200]} I change only the lines named.")
        new = repair(text, errs)
        if new == text:
            break
        text = new
    if not verdict or not verdict.get("ok"):
        return {"ok": False, "error": "the Sutra did not pass the check", "trace": tools.trace, "sutra": text, "example": ex.id}
    if dry:                                                  # the pre-warm: compiled and checked (so the result is kept), nothing published
        return {"ok": True, "dry": True, "example": ex.id}
    # 4. publish with table SOURCES: the page reads rows from the backend
    base = mcp.public_url() + mcp.DATA_BASE
    sources = {n: ({"stream": n} if tools.kinds.get(n) == "sajha-stream" else {"protocol": base, "table": n}) for n in verdict["plan"]["tables"]}
    pub = publish_screen(tools, sess, text, verdict["check_token"], draft.title, sources, "publish it as a live board: the page will read the tables from the data host")
    if not pub.get("published"):
        return {"ok": False, "error": pub.get("error", {}).get("message", "publish refused"), "trace": tools.trace, "sutra": text, "example": ex.id}
    sess.update(board=pub["board"], example=ex.id, params=p)
    tools.say(f"Published: board {pub['board']} version {pub['version']}. The rows never passed through me; the page fetches them from the data host.")
    return {"ok": True, "example": ex.id, "level": ex.level, "title": draft.title, "summary": draft.doc["summary"], "board": {"id": pub["board"], "version": pub["version"],
            "url": f"/b/{pub['board']}", "refined": refined}, "sutra": text, "params": p.given(), "trace": tools.trace, "refine": ex.refine,
            "tables": list(sources), "fragments": pub.get("fragments", []), "rachana": draft.level, "composition": tools.parts}


def kit_catalogue_load():
    from drishti_rachana_genui import catalogue as kit_catalogue
    from drishti_rachana_genui.settings import settings as kit_settings
    return kit_catalogue.load(kit_settings().libraries)


def _named(panel: dict, head: dict, cat: Any) -> dict:
    """A frame of a fragment panel (`use:`) carries `as:` (STREAMING.md: the panel frame names the panel it draws; the real compiler refuses a `use:` frame without it,
    RCH-5045). The name is the id the fragment's panel has when it stands alone in this Sutra; a fragment of several panels keeps its own ids and is named by its fragment."""
    if "use" not in panel or panel.get("as"):
        return panel
    from . import expand
    try:
        one = yaml.safe_dump({**head, "panels": [panel]}, sort_keys=False)
        ids = [str(x.get("id")) for x in (expand.expand_text(one, cat).get("doc") or {}).get("panels") or [] if isinstance(x, dict) and x.get("id")]
    except Exception:  # noqa: BLE001 - the name below is the fallback
        ids = []
    name = ids[0] if len(ids) == 1 else str(panel["use"]).split("@")[0].rsplit("/", 1)[-1]
    return {**panel, "as": name}


def frames_of(text: str, sources: dict, title: str, board: Optional[str]) -> Optional[tuple[dict, list[dict]]]:
    """A Sutra as the frames of framed streaming: the begin_ui arguments (the head without panels, the plan of the panels that have an id) and the panels,
    each one as it stands under ``panels:``. None when the text is not a Sutra mapping with panels."""
    try:
        doc = yaml.safe_load(text)
    except yaml.YAMLError:
        return None
    if not isinstance(doc, dict) or not isinstance(doc.get("panels"), list):
        return None
    head = {k: v for k, v in doc.items() if k != "panels"}
    head["rachana"] = str(doc.get("rachana", ""))                  # as text: 1.10 is ten
    panels = [p for p in doc["panels"] if isinstance(p, dict)]
    try:                                        # the places: the panels with the fragments written out, so a `use:` frame's panels have their ids
        from drishti_rachana_genui import catalogue as kit_catalogue
        from drishti_rachana_genui.settings import settings as kit_settings
        from . import expand
        written = (expand.expand_text(text, kit_catalogue.load(kit_settings().libraries)).get("doc") or {}).get("panels") or []
    except Exception:  # noqa: BLE001 - a plan is a courtesy: without it the places appear with their panels
        written = []
    plan = [{"id": str(p["id"]), **({"title": str(p["title"])[:200]} if isinstance(p.get("title"), (str, int, float)) else {}),
             **({"kind": str(p["kind"])} if p.get("kind") else {})} for p in (written or panels) if isinstance(p, dict) and p.get("id")]
    panels = [_named(p, head, kit_catalogue_load()) for p in panels]
    args: dict[str, Any] = {"head": head, "tables": sources, "title": title, **({"plan": plan} if plan else {})}
    if board:
        args["board"] = board
    return args, panels


def publish_screen(tools: Tools, sess: dict, text: str, check_token: str, title: str, sources: dict, why: str) -> dict:
    """The screen as the agent's last step: written panel by panel (begin_ui, add_panel, end_ui: the reader watches it appear) when the compiler can
    stream, otherwise published whole (publish_ui) after the same check. Either answers {published, board, version, fragments} or {published: False, error}."""
    if "begin_ui" in tools.streaming:
        fr = frames_of(text, sources, title, sess.get("board"))
        if fr is not None:
            args, panels = fr
            begun = tools.call("begin_ui", args, why="write the screen panel by panel: the head first, so the reader sees it at once")
            if begun.get("error", {}).get("code") == "RGK-195" and args.get("board"):          # the earlier board has expired
                args.pop("board")
                begun = tools.call("begin_ui", args, why="begin a new board")
            if begun.get("accepted"):
                for p in panels:
                    got = tools.call("add_panel", {"board": begun["board"], "panel": p}, why=f"draw panel {p.get('id') or p.get('use')}")
                    if not got.get("accepted"):
                        tools.say(f"A panel was refused ({(got.get('problems') or [{}])[0].get('message', '')[:120]}); the screen goes on without it.")
                done = tools.call("end_ui", {"board": begun["board"]}, why="end the screen: the panels are compiled as one Sutra and the board is published")
                if done.get("published"):
                    return done
                tools.say("The streamed screen could not be settled; I publish the whole Sutra instead.")
            else:
                reason = (begun.get("error") or {}).get("message") or ((begun.get("problems") or [{}])[0].get("message", ""))
                tools.say(f"The screen cannot be streamed here ({reason[:140]}); I publish it whole.")
                tools.streaming = ()
    args2: dict[str, Any] = {"sutra": text, "check_token": check_token, "title": title, "tables": sources}
    if sess.get("board"):
        args2["board"] = sess["board"]
    pub = tools.call("publish_ui", args2, why=why)
    if not pub.get("published") and args2.get("board"):
        tools.say("The earlier board has expired; I publish a new one.")
        args2.pop("board")
        pub = tools.call("publish_ui", args2, why="publish as a new board")
    return pub


def repair(text: str, problems: list[dict]) -> str:
    """Fix what a problem names: the wrong name on its line becomes the nearest of the names the check said were expected."""
    lines = text.split("\n")
    for pr in problems:
        exp = pr.get("expected") or []
        line = pr.get("range", {}).get("start", {}).get("line", 0) - 1
        if not exp or not (0 <= line < len(lines)):
            continue
        names = re.findall(r"'([^']+)'", pr.get("message", ""))
        for bad in names:
            if bad in exp:
                continue
            near = difflib.get_close_matches(bad, exp, n=1, cutoff=0.4) or exp[:1]
            if bad in lines[line]:
                lines[line] = lines[line].replace(bad, near[0])
                break
            # the problem may point at the start of a long flow mapping: look a few lines around
            hit = next((i for i in range(max(0, line - 3), min(len(lines), line + 4)) if bad in lines[i]), None)
            if hit is not None:
                lines[hit] = lines[hit].replace(bad, near[0])
                break
    return "\n".join(lines)


def _help(tools: Tools, question: str, sess: dict) -> dict:
    """An unmatched question: a screen that says what the agent can do, with the examples as a table."""
    tools.say("I do not recognise this as a question I can answer from my data; I show what I can do instead.")
    found = tools.call("describe_data", {"query": "var exposure limits pnl", "limit": 5}, why="remind myself what data there is")
    d = Draft("what-i-can-do", "What I can answer", "Questions this assistant can answer, from the risk and banking data it can read.",
              "A help screen: the example questions, from one number to a full page, with what each shows.")
    rows = [{"level": e.level, "question": e.question, "shows": e.shows} for e in EXAMPLES if not e.bonus or True]
    d.entry("examples", "examples")
    d.data["examples"] = {"table": "examples"}
    d.panel(id="sorry", kind="alert", is_="info", heading="I could not match that question",
            text=f"'{question[:80]}' is not something I can answer yet. Try one of these, or refine the last screen with words like 'now only EMEA'.", icon="info")
    d.panel(id="can-do", kind="table", title="Questions I can answer", rows="$.examples", search=True, columns=[
        {"label": "Level", "bind": "@.level"}, {"label": "Question", "bind": "@.question"}, {"label": "What you get", "bind": "@.shows"}])
    text = d.text()
    shape = {"columns": [{"name": "level", "type": "number"}, {"name": "question", "type": "text"}, {"name": "shows", "type": "text"}]}
    v = tools.call("check_sutra", {"sutra": text, "tables": {"examples": shape}}, why="check even a help screen")
    pub = publish_screen(tools, sess, text, v.get("check_token", ""), d.title, {"examples": {"rows": rows}},
                         "publish the help screen; its 12 rows are written by me, so they go inline")
    if not pub.get("published"):
        return {"ok": False, "error": "could not publish the help screen", "trace": tools.trace}
    sess.update(board=pub["board"])
    return {"ok": True, "example": None, "level": 0, "title": d.title, "summary": d.doc["summary"],
            "board": {"id": pub["board"], "version": pub["version"], "url": f"/b/{pub['board']}", "refined": False}, "sutra": text, "params": {},
            "trace": tools.trace, "refine": [], "tables": ["examples"], "fragments": [], "rachana": d.level}
