# Copyright (c) 2026 Ashutosh Sinha. Proprietary. All rights reserved.
"""The entity rows the views and the builtin tools serve: from Drishti through its Data Protocol when ``drishti.data_protocol`` is set and
answers (so ids are real and Drishti's link map applies), the mock bank's otherwise. Figures Drishti's tables do not carry (VaR, exposure, P&L)
are 0 in Drishti rows: the sample never invents a number for a real record. The mock planner stays deterministic: with no Drishti nothing here
changes a row."""
from __future__ import annotations

from typing import Optional

from . import dpclient
from . import mockdata as md

_TRADE_ZERO = ("notional", "mtm", "pnl_day", "sensitivity", "component_var", "standalone_var")
_CP_ZERO = ("exposure", "pfe", "collateral", "net_exposure", "limit", "netting_sets", "trades")


def from_drishti() -> bool:
    """True when the entity rows come from Drishti right now."""
    return dpclient.configured() and dpclient.rows("trade") is not None


def books() -> dict[str, str]:
    """book id -> desk id (Drishti), through the book table's desk name and the desk table's names."""
    desks = {d.get("name"): d["desk"] for d in dpclient.rows("desk") or [] if d.get("desk")}
    return {b["book"]: desks.get(b.get("desk"), b.get("desk") or "") for b in dpclient.rows("book") or [] if b.get("book")}


def positions() -> list[dict]:
    got = dpclient.rows("trade") if dpclient.configured() else None
    if got is None:
        return md.positions()
    desk_of = books()
    out = []
    for r in got:
        row = {"trade_id": "", "entity": "", "desk": "", "book": "", "asset_class": "", "product": "", "counterparty": "", "currency": "",
               "trader": "", "trade_date": "", "maturity": "", "new": False, **{k: 0 for k in _TRADE_ZERO}, **r}
        row["desk"] = row["desk"] or desk_of.get(row["book"], "")
        for k in ("notional",):
            try:
                row[k] = float(row[k] or 0)
            except (TypeError, ValueError):
                row[k] = 0
        out.append(row)
    return out


def counterparties() -> list[dict]:
    got = dpclient.rows("counterparty") if dpclient.configured() else None
    if got is None:
        return md.counterparties()
    out = []
    for r in got:
        rating = str(r.get("rating") or "")
        out.append({"counterparty": "", "rating": rating, "rating_group": md.RATING_GROUP(rating), "country": "", "region": "", "sector": "",
                    **{k: 0 for k in _CP_ZERO}, **{k: v for k, v in r.items() if k != "name"}})
    return out


def note() -> Optional[str]:
    """The words the sample's own detail page shows for a mock record ('sample data'); None when the record came from Drishti."""
    return None if from_drishti() else "Sample data: a mock record of the sample bank, not a record of any other system."
