# Copyright (c) 2026 Ashutosh Sinha. Proprietary. All rights reserved.
"""Entity links. The data host (this app's mock bank) says which columns hold ids of which kind (`ref`, in every table schema and in
describe_data); the link map (`GET /rdp/data/links`) says where a record of a kind opens. Nothing here writes an address of Drishti or of
any other application, and a model never writes a kind or an address.

* :data:`REFS` / :func:`refs_for`: the kinds, declared once, on the data side only.
* :func:`register_links`: the kit's link registry (`register_link`), the sample's own detail page for every kind.
* :func:`record`: the detail page's content, read from the mock data.
* :func:`drishti_map`: when `drishti.data_protocol` is set, Drishti's own link map (fetched, cached, revalidated with its ETag), restricted to
  the kinds this host declares. The page resolves a link with it first and with the sample's map otherwise: a map belongs to its host and
  two maps are never merged into one document (PROTOCOL 4.1), so the merge is per kind, here and in the resolver."""
from __future__ import annotations

import json
import logging
import threading
import time
from urllib.parse import urlsplit
from typing import Any, Optional

from drishti_rachana_genui import links as kit_links

from . import data, dpclient
from . import mockdata as md
from .config import CONFIG

log = logging.getLogger("genui.entities")

#: kind -> the words for people (the link map's `title`)
KINDS = {"trade": "Trade", "counterparty": "Counterparty", "desk": "Desk", "book": "Book", "legal-entity": "Legal entity", "limit": "Limit",
         "gene": "Gene", "variant": "Variant"}
#: column name -> ref, for every table that has the column. Declared here, on the data side; fragments and Sutras never name a kind.
REFS: dict[str, dict] = {
    "trade_id": {"kind": "trade"}, "counterparty": {"kind": "counterparty"}, "desk": {"kind": "desk"}, "book": {"kind": "book"},
    "entity": {"kind": "legal-entity"}, "gene": {"kind": "gene"}, "variant_id": {"kind": "variant"},
}
#: per table: column -> ref (wins over REFS); `id` names the sibling column that holds the id when the column is the label
TABLE_REFS: dict[str, dict] = {
    "limit_tree": {"id": {"kind": "limit"}, "name": {"kind": "limit", "id": "id"}},
    "breaches": {"name": {"kind": "limit"}},          # the name is the limit's id (Desk, or Desk/Book): a ref's `id` sibling must be read by the fragment, so the id is the value itself
    "gx_coverage": {"region": {"kind": "gene"}},
}


def refs_for(table: str, columns: list[str]) -> dict[str, dict]:
    """The ref of each column of ``table`` that holds ids of a kind (``id`` kept only when the sibling column exists)."""
    own = TABLE_REFS.get(table, {})
    out: dict[str, dict] = {}
    for c in columns:
        r = own.get(c) or REFS.get(c)
        if r and (not r.get("id") or r["id"] in columns):
            out[c] = dict(r)
    return out


def link_overrides(origin: str) -> dict[str, str]:
    """links.kinds of the config, ready for the page: {kind: template of {kind} and {id}}, {base} filled with this app's own ``origin``. An entry
    wins over Drishti's map for its kind (the page asks these first, then Drishti's map, then this app's own page)."""
    out = {}
    for kind, tpl in ((CONFIG.get("links") or {}).get("kinds") or {}).items():
        if kind in KINDS:
            out[kind] = tpl.replace("{base}", origin.rstrip("/"))
    return out


def register_links() -> None:
    """The kit's link registry: every kind opens at this app's own detail page, by the pattern of the setting `links.entity`."""
    unknown = sorted(set((CONFIG.get("links") or {}).get("kinds") or {}) - set(KINDS))
    if unknown:
        raise ValueError(f"links.kinds: unknown kind {', '.join(unknown)}; the kinds are {', '.join(sorted(KINDS))}")
    pattern = str((CONFIG.get("links") or {}).get("entity") or "")
    for kind, title in KINDS.items():
        kit_links.register_link(kind, pattern, title)


# ---- the detail page ---------------------------------------------------------------------------------------------------
def _latest_rows(**eq: str) -> list[dict]:
    d = md.dates()[-1]
    return [r for r in md.var_facts() if r["date"] == d and all(r.get(k) == v for k, v in eq.items())]


def record(kind: str, ident: str) -> Optional[dict]:
    """The detail page's record (see :func:`_record`), with ``source``: "sample" for a mock record, "drishti" for a row read from Drishti."""
    rec = _record(kind, ident)
    if rec is not None:
        rec["source"] = "drishti" if data.from_drishti() and kind in ("trade", "counterparty") else "sample"
    return rec


def _record(kind: str, ident: str) -> Optional[dict]:
    """{title, fields: [(label, value)], rows: {title, columns, rows}?} for a record of the data, or None."""
    from . import genomics, views
    pos = data.positions()
    if kind == "trade":
        r = next((x for x in pos if x["trade_id"] == ident), None)
        if r:
            return {"title": f"Trade {ident}", "fields": [(k.replace("_", " ").capitalize(), v) for k, v in r.items()]}
    elif kind == "counterparty":
        r = next((x for x in data.counterparties() if x["counterparty"] == ident), None)
        if r:
            held = [x for x in pos if x["counterparty"] == ident]
            return {"title": ident, "fields": [(k.replace("_", " ").capitalize(), v) for k, v in r.items()],
                    "rows": {"title": "Trades in the position book", "columns": ["trade_id", "desk", "book", "product", "notional", "mtm"], "rows": held}}
    elif kind == "desk" and ident in md.DESKS:
        ac, books, _ = md.DESKS[ident]
        held = [x for x in pos if x["desk"] == ident]
        return {"title": f"Desk {ident}", "fields": [("Asset class", ac), ("Books", ", ".join(books)), ("Positions", len(held)),
                                                     ("Notional", sum(x["notional"] for x in held)), ("As of", md.dates()[-1])],
                "rows": {"title": "Books at the latest date", "columns": ["book", "entity", "var99", "limit", "pnl"], "rows": _latest_rows(desk=ident)}}
    elif kind == "book":
        rs = _latest_rows(book=ident)
        if rs:
            held = [x for x in pos if x["book"] == ident]
            return {"title": f"Book {ident}", "fields": [("Desk", rs[0]["desk"]), ("Asset class", rs[0]["asset_class"]), ("Legal entities", ", ".join(sorted({r["entity"] for r in rs}))),
                                                         ("Positions", len(held)), ("As of", md.dates()[-1])],
                    "rows": {"title": "Trades", "columns": ["trade_id", "entity", "product", "notional", "mtm"], "rows": held[:30]}}
    elif kind == "legal-entity" and ident in md.REGION_OF:
        rs = _latest_rows(entity=ident)
        return {"title": ident, "fields": [("Region", md.REGION_OF[ident]), ("Books", len(rs)), ("Positions", len([x for x in pos if x["entity"] == ident])), ("As of", md.dates()[-1])],
                "rows": {"title": "Books at the latest date", "columns": ["desk", "book", "var99", "limit", "pnl"], "rows": rs}}
    elif kind == "limit":
        r = next((x for x in views.VIEWS["limit_tree"].fn(views.Ctx(None)) if x["id"] == ident), None)
        if r:
            return {"title": f"Limit {r['name']} ({r['level']})", "fields": [(k.replace("_", " ").capitalize(), v) for k, v in r.items()]}
    elif kind == "gene":
        for cohort in genomics.COHORTS:
            g = next((x for x in genomics._genes(cohort) if x["gene"] == ident), None)
            if g:
                return {"title": f"Gene {ident}", "fields": [(k.replace("_", " ").capitalize(), v) for k, v in g.items()], "note": "Synthetic research data."}
    elif kind == "variant":
        for cohort in genomics.COHORTS:
            v = next((x for x in genomics._assoc(cohort) if x["variant_id"] == ident), None)
            if v:
                return {"title": f"Variant {ident}", "fields": [(k.replace("_", " ").capitalize(), x) for k, x in v.items()], "note": "Synthetic research data."}
    return None


# ---- Drishti's own link map, when configured -------------------------------------------------------------------------------
_LOCK = threading.Lock()
_HELD: dict[str, Any] = {"url": None, "doc": None, "etag": None, "at": 0.0, "warned": None}


def _fetch(url: str, etag: Optional[str], timeout: float) -> tuple[int, Optional[dict], Optional[str]]:
    """GET {base}/links with the bearer token (see dpclient.py): (status, document, ETag)."""
    return dpclient.call("GET", "/links", etag=etag)


def drishti_map() -> Optional[dict]:
    """Drishti's link map document, restricted to the kinds this host declares a `ref` for; None when no Drishti is configured, or when its
    /links is not available (logged once per cause): the caller then uses the sample's own pages."""
    base = str((CONFIG.get("drishti") or {}).get("data_protocol") or "").rstrip("/")
    if not base:
        return None
    if urlsplit(base).scheme not in ("http", "https"):
        _warn(base, "drishti.data_protocol is not an http(s) address")
        return None
    url = base + "/links"
    ttl = float((CONFIG.get("drishti") or {}).get("cache_seconds", 60))
    with _LOCK:
        if _HELD["url"] == url and _HELD["doc"] is not None and time.monotonic() - _HELD["at"] < ttl:
            doc = _HELD["doc"]
        else:
            etag = _HELD["etag"] if _HELD["url"] == url else None
            try:
                status, got, tag = _fetch(url, etag, float((CONFIG.get("drishti") or {}).get("timeout_seconds", 3)))
            except Exception as e:  # noqa: BLE001 - an unreachable Drishti is a fall-back, never an error page
                _warn(url, f"not reachable ({e.__class__.__name__}); using the sample's own pages")
                dpclient.note_failure(f"not reachable ({e.__class__.__name__})")
                _HELD.update(url=url, doc=None, etag=None)
                return None
            if status == 304 and _HELD["doc"] is not None and _HELD["url"] == url:
                _HELD["at"] = time.monotonic()
            elif status == 200 and isinstance(got, dict) and got.get("links") == 1 and isinstance(got.get("kinds"), dict):
                _HELD.update(url=url, doc=got, etag=tag, at=time.monotonic(), warned=None)
                dpclient.note_ok()
            else:
                _warn(url, f"answered {status} and no usable link map; using the sample's own pages")
                dpclient.note_failure(dpclient.explain(status, got))
                _HELD.update(url=url, doc=None, etag=None)
                return None
            doc = _HELD["doc"]
    kinds = {k: v for k, v in doc["kinds"].items() if k in KINDS}
    return {**doc, "kinds": kinds} if kinds else None


def _warn(what: str, why: str) -> None:
    if _HELD["warned"] != (what, why):
        _HELD["warned"] = (what, why)
        log.warning("drishti link map %s: %s", what, why)


def reset_cache() -> None:
    dpclient.reset()
    with _LOCK:
        _HELD.update(url=None, doc=None, etag=None, at=0.0, warned=None)
