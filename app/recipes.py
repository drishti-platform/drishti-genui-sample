# Copyright (c) 2026 Ashutosh Sinha. Proprietary. All rights reserved.
"""The examples: each is a LAYOUT HINT the mock agent follows to turn a question into a Sutra: the dropdown controls, the data entries
(which table, which filters), and a list of parts, each a need in words (``b.part(d, "limits with share used", entry)``) with the width it
wants. A recipe never names a fragment: the agent searches the whole catalogue (every vendored library and banking-risk) with the words
and the shape of the entry's columns (search_fragments), takes the best-ranked fragment that is written at the Sutra's language level and
whose parameters the columns cover, reads its interface (get_fragment) and composes the ``use:`` from the mapping the search returned.
All the Sutras are written at the newest Rachana level (app/level.py reads it from the vendored Rachana), because a Sutra uses fragments of its own level only (the vendored libraries and banking-risk are written at that level;
a Sutra can use any fragment of the catalogue)."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable, Optional

from . import mockdata as md
from .sutra import ALL, Draft

DATES = md.dates()
LATEST = DATES[-1]
DESK_NAMES = list(md.DESKS)
ENTITY_NAMES = [e for e, _ in md.ENTITIES]
BOOK_NAMES = [b for _, (_, bs, _) in md.DESKS.items() for b in bs]
RATINGS = ["AAA", "AA", "A", "BBB", "BB", "B"]
SECTORS = sorted({c[4] for c in md.COUNTERPARTIES})
COUNTRIES = sorted({c[2] for c in md.COUNTERPARTIES})
REGIONS = ["EMEA", "AMER", "APAC"]
INSTRUMENT_NAMES = list(__import__('app.ticks', fromlist=['INSTRUMENTS']).INSTRUMENTS)
CPTY_NAMES = [c[0] for c in md.COUNTERPARTIES]


@dataclass
class Params:
    entity: Optional[str] = None
    desk: Optional[str] = None
    book: Optional[str] = None
    asset_class: Optional[str] = None
    date: Optional[str] = None
    counterparty: Optional[str] = None
    rating: Optional[str] = None
    sector: Optional[str] = None
    country: Optional[str] = None
    region: Optional[str] = None
    status: Optional[str] = None
    top: Optional[int] = None
    cohort: Optional[str] = None

    def given(self) -> dict:
        return {k: v for k, v in self.__dict__.items() if v is not None}

    def label(self) -> str:
        bits = [self.desk and f"{self.desk} desk", self.entity, self.book, self.asset_class, self.date and f"on {self.date}",
                self.counterparty, self.rating and f"rated {self.rating}", self.sector, self.country, self.region, self.cohort and f"cohort {self.cohort}"]
        return ", ".join(str(b) for b in bits if b)


# ---- helpers every recipe uses -------------------------------------------------------------------------------------
def var_controls(d: Draft, p: Params, which: tuple = ("entity", "desk", "book", "asset_class", "date")) -> None:
    spec = {"entity": ("Legal entity", ENTITY_NAMES, "entity"), "desk": ("Desk", DESK_NAMES, "desk"), "book": ("Book", BOOK_NAMES, "book"),
            "asset_class": ("Asset class", md.ASSET_CLASSES, "asset_class")}
    for cid in which:
        if cid == "date":
            d.control("date", "Business date", DATES[-5:][::-1], p.date or LATEST, "date", with_all=False)
        else:
            label, opts, col = spec[cid]
            d.control(cid, label, opts, getattr(p, cid) or ALL, col)


def fixed(p: Params, *cols: str) -> dict:
    """Dimensions the question named, for a screen that has no dropdown for them: a literal condition on the data entry."""
    return {c: getattr(p, c) for c in cols if getattr(p, c)}


def kpi_where(d: Draft, p: Params, skip: tuple = (), cols: tuple = ("entity", "desk", "book", "asset_class")) -> Optional[str]:
    return d.where(skip=skip, fixed=None if d.controls else fixed(p, *cols))


def scope_text(p: Params) -> str:
    s = p.label()
    return f" ({s})" if s else ""


def cap(d: Draft, spans: dict) -> None:
    for panel in d.panels:
        pid = panel.get("id") or (panel.get("with") or {}).get("id")
        if pid in spans:
            (panel["with"] if "use" in panel else panel)["span"] = spans[pid]


# ---- 1. one number -----------------------------------------------------------------------------------------------------
def r_one_kpi(b) -> Draft:
    p = b.p
    d = Draft("firm-var-today", "Firm VaR today", "The firm's 99% one-day value at risk today, with its change on the day.",
              "One headline number from the market-risk system: VaR at 99% over one day, diversified across desks, "
              "against the previous business day.")
    d.entry("kpi", "firm_kpi", kpi_where(d, p), record=True)
    b.part(d, "one headline number: the firm VaR today with its change on the day", "kpi", record=True,
           over={"label": f"VaR 99%, 1 day{scope_text(p) or ', firm'}", "caption": f"Diversified across books, close of {p.date or LATEST}; the change is on the previous day"})
    return d


# ---- 2. a table ----------------------------------------------------------------------------------------------------------
def r_trades(b) -> Draft:
    p = b.p
    d = Draft("trades-and-positions", "Trades and positions", "Trades of the day with search and sort over every column.",
              "A searchable, sortable table of the trades behind the risk figures: product, counterparty, notional, market value, "
              "day P&L and each trade's contribution to VaR.")
    d.entry("trades", "positions", d.where(fixed=fixed(p, "entity", "desk", "book", "asset_class")))
    b.part(d, "table of trades and positions with search and sort", "trades", over={"title": f"Trades{scope_text(p)}"})
    return d


# ---- 3. a chart --------------------------------------------------------------------------------------------------------------
def r_history(b) -> Draft:
    p = b.p
    d = Draft("var-history", "VaR history", "VaR 99% one-day over the last 250 business days.",
              "One chart: the diversified 99% one-day VaR for each of the last 250 business days against its limit.")
    d.entry("trend", "var_trend", d.where(fixed=fixed(p, "entity", "desk", "book", "asset_class")))
    b.part(d, "VaR history over time as a line against the limit", "trend", over={"title": f"VaR 99% 1d, last 250 days{scope_text(p)}"})
    return d


# ---- 4. KPIs, a chart and a table --------------------------------------------------------------------------------------------
def r_desk_pnl(b) -> Draft:
    p = b.p
    d = Draft("desk-pnl-today", "Desk P&L today", "Today's P&L by desk: the headline figures, the desks ranked and the biggest movers.",
              "Day, month and year to date P&L for the selection, the P&L of each desk as ranked bars and the trades that moved most today.")
    w = d.where(fixed=fixed(p, "entity", "desk", "book", "asset_class"))
    d.entry("kpi", "firm_kpi", w, record=True)
    d.entry("pnl", "pnl_by_desk", w)
    d.entry("movers", "top_movers", w)
    b.part(d, "P&L today, month to date and year to date as tiles", "kpi", record=True)
    b.part(d, "P&L by desk ranked as bars", "pnl", over={"title": "P&L by desk today"}, span=5)
    b.part(d, "top P&L movers: the trades that moved most today", "movers", over={"title": "Top movers", "limit": 12}, span=7)
    return d


# ---- 5. dashboard with drop-down filters -------------------------------------------------------------------------------------
def r_var_dashboard(b) -> Draft:
    p = b.p
    d = Draft("var-dashboard", "VaR dashboard", "VaR and ES by desk, the VaR trend and limit use, filtered by entity, desk, book, asset class and date.",
              "A market-risk dashboard. The dropdowns are Sutra controls: each change is sent to the backend as a filter and every panel is "
              "answered again; the page computes no figure.")
    var_controls(d, p)
    w = d.where()
    d.entry("kpi", "firm_kpi", w, record=True)
    d.entry("desks", "var_by_desk", w)
    d.entry("trend", "var_trend", d.where(skip=("date",)))
    d.entry("limits", "limit_use", w)
    b.part(d, "headline VaR, expected shortfall, P&L today and limit use", "kpi", record=True)
    b.part(d, "VaR history over time as a line against the limit", "trend", over={"title": "VaR, ES and limit over time"}, span=7)
    b.part(d, "VaR by desk compared with the limit: used share and state of each desk", "desks", over={"title": "VaR against limit by desk", "warn-at": 0.85}, span=5)
    b.part(d, "VaR and expected shortfall by desk as bars", "desks", over={"title": "VaR and ES by desk"}, span=6)
    b.part(d, "limit utilisation by book, the breaches first", "limits", over={"title": "Limit utilisation by book", "warn-at": 0.85}, span=6)
    return d


# ---- 6. cross-filtering ------------------------------------------------------------------------------------------------------------
def r_exposure(b) -> Draft:
    p = b.p
    d = Draft("exposure-explorer", "Counterparty exposure explorer", "Exposure by rating, sector, country and region; a click on a bar filters the rest.",
              "Cross-filtering dashboard over counterparty credit exposure. A click on a bar sets the matching dropdown; every other panel "
              "is answered again for the selection. A panel never filters itself.")
    d.control("rating", "Rating", RATINGS, p.rating or ALL, "rating_group")
    d.control("sector", "Sector", SECTORS, p.sector or ALL, "sector")
    d.control("country", "Country", COUNTRIES, p.country or ALL, "country")
    d.control("region", "Region", REGIONS, p.region or ALL, "region")
    d.entry("kpi", "cpty_kpi", d.where(), record=True)
    d.entry("byrating", "cpty_by_rating", d.where(skip=("rating",)))
    d.entry("bysector", "cpty_by_sector", d.where(skip=("sector",)))
    d.entry("bycountry", "cpty_by_country", d.where(skip=("country",)))
    d.entry("byregion", "cpty_by_region", d.where(skip=("region",)))
    d.entry("heat", "cpty_heat", d.where())
    d.entry("top", "cpty_top", d.where())
    b.part(d, "counterparty exposure, PFE, collateral and concentration of the top names", "kpi", record=True)
    for entry, label, ctl in (("byrating", "rating", "rating"), ("bysector", "sector", "sector"), ("bycountry", "country", "country"), ("byregion", "region", "region")):
        b.part(d, f"exposure by {label} as ranked bars to click and filter by", entry, over={"title": f"Exposure by {label} (click to filter)"}, span=4,
               on={"group": [{"set": ctl, "field": "label"}]})
    b.part(d, "exposure by rating and sector as a heat map", "heat", over={"title": "Exposure: rating by sector"}, span=8)
    b.part(d, "counterparties with exposure, rating and status", "top", over={"title": "Counterparties"})
    return d


# ---- 7. tabs, drill, bulk and row actions (1.4) -------------------------------------------------------------------------------------
def r_breaches(b) -> Draft:
    p = b.p
    d = Draft("limit-breaches", "Limit breaches", "Limit breaches and warnings: a tab per desk, a drill from firm to desk to book and actions on the limits.",
              "Where the firm is against its VaR limits: a note on the worst limit, one tab per desk, the hierarchy to drill, and a table of "
              "limits over their warning level with actions to acknowledge or raise them to the risk manager.")
    var_controls(d, p, ("entity", "date"))
    w = d.where()
    d.entry("note", "breach_note", w, record=True)
    d.entry("desks", "var_by_desk", w)
    d.entry("tree", "limit_tree", w, key=["id"])
    d.entry("brk", "breaches", w, key=["name"])
    b.part(d, "state of the limits in words: a breach, a warning or all fine", "note", record=True, span=12)
    b.part(d, "a tab per desk with its VaR, limit, status and P&L", "desks", over={"title": "Desks"}, span=12)
    b.part(d, "drill down the limit hierarchy from firm to desk to book", "tree", over={"title": "Drill: firm, desk, book"}, span=12)
    b.part(d, "limit breaches with row actions to acknowledge or raise to the risk manager", "brk", span=12,
           over={"title": "Limits over their warning level", "actions": [
               {"id": "ack", "label": "Acknowledge", "icon": "check", "requires": "limits.act",
                "do": [{"host": "limits.acknowledge", "with": {"name": "@.name"}}]},
               {"id": "raise", "label": "Raise to risk manager", "icon": "send", "tone": "bad", "when": "@.status == 'Breach'", "requires": "limits.act",
                "confirm": "Raise ${@.name} to the risk manager?", "do": [{"host": "limits.raise", "with": {"name": "@.name"}}]}]})
    d.panel(id="note-form", kind="form", title="A note for the risk manager", submitLabel="Send note", span=12,
            form={"fields": [{"id": "limit", "label": "Limit", "type": "enum", "options": ["Rates desk", "FX desk", "Credit desk", "Equities desk"], "required": True},
                             {"id": "severity", "label": "How urgent", "type": "radio", "options": ["Today", "This week"], "required": True},
                             {"id": "note", "label": "Note", "type": "textarea", "required": True, "max-length": 400}]},
            initial={"severity": "'Today'"},
            on={"submit": [{"host": "limits.note", "with": {"limit": "event.limit", "severity": "event.severity", "note": "event.note"}}]})
    return d


# ---- 8. a card per desk (group each) + prose + alerts (1.4) ------------------------------------------------------------------------
def r_desk_cards(b) -> Draft:
    p = b.p
    d = Draft("desk-cards", "Desk cards", "One card per desk with VaR, limit use, a status alert and a short commentary.",
              "A card for every desk, repeated from the desk summary: three figures, an alert that matches the desk's status and a commentary "
              "the backend wrote from the figures.")
    var_controls(d, p, ("entity", "date"))
    w = d.where()
    d.entry("cards", "desk_cards", w)
    d.entry("note", "breach_note", w, record=True)
    b.part(d, "a short written guide in Markdown: how to read the cards", None, span=12,
           over={"text": "## How to read the cards\n\nEach card is one desk. **VaR** is the 99% one-day value at risk; **limit used** is VaR over the desk's "
                         "limit. A desk is in the *warning* band from 85% and *breached* from 100%.", "toc": False})
    b.part(d, "state of the limits in words: a breach, a warning or all fine", "note", record=True, span=12)
    b.part(d, "a card per desk with VaR, limit used, P&L, a status alert and a commentary", "cards", span=12)
    return d


# ---- 9. live ---------------------------------------------------------------------------------------------------------------------------------
def r_live(b) -> Draft:
    p = b.p
    d = Draft("intraday-monitor", "Intraday P&L and limit monitor", "Intraday P&L and VaR use by desk, live, with status chips and filters.",
              "A live board: the backend ticks every desk's P&L and limit use and streams the changes; the board repaints as they arrive.")
    d.control("status", "Status", ["Breach", "Warning", "OK"], p.status or ALL, "status")
    d.control("asset_class", "Asset class", md.ASSET_CLASSES, p.asset_class or ALL, "asset_class")
    d.entry("firm", "intraday_firm", record=True, key=["id"], live=True)
    d.entry("desks", "intraday_desks", d.where(), key=["desk"], live=True)
    d.entry("curve", "intraday_curve", key=["t"], live=True)
    b.part(d, "one limit as a gauge: VaR in use against the limit and the headroom", "firm", record=True, span=4,
           over={"label": "Firm limit used"})
    b.part(d, "intraday P&L minute by minute as a live line", "curve", over={"title": "Firm P&L, minute by minute"}, span=8)
    b.part(d, "live table of desks with P&L, VaR in use and status", "desks", over={"title": "Desks, live"}, span=12)
    return d


# ---- 9b. ticking data (live tables of app/ticks.py): five examples, simple to rich ----------------------------------------------------------------
def r_tick_blotter(b) -> Draft:
    p = b.p
    d = Draft("live-trade-blotter", "Live trade blotter", "New trades streaming in, newest first, moving from New to Booked to Confirmed.",
              "A live blotter: the backend books trades continuously and streams them by key; a new trade arrives on top and flashes, a status change updates its cell in place.")
    d.control("desk", "Desk", DESK_NAMES, p.desk or ALL, "desk")
    d.entry("trades", "live_trades", d.where(), key=["trade_id"], live=True)
    b.part(d, "live trade blotter with new trades on top and statuses that change", "trades", over={"title": "Trades, newest first"}, span=12)
    return d


def r_tick_prices(b) -> Draft:
    p = b.p
    d = Draft("live-prices", "Live FX and rates prices", "Ticking FX and rates prices with up and down colour and a line of the selected pair.",
              "Prices tick in place with their change coloured up or down; choose a symbol to follow its last prices as a line (the sparkline).")
    d.control("kind", "Market", ["FX", "Rates"], p.asset_class if p.asset_class in ("FX", "Rates") else ALL, "kind")
    d.control("pair", "Follow", list(INSTRUMENT_NAMES), "EURUSD", "symbol", with_all=False)
    d.entry("prices", b.table("live_prices"), d.where(skip=("pair",)), key=["symbol"], live=True)      # a live feed first, when one has these columns
    d.entry("ticks", "live_price_ticks", "@.symbol == (ctl.pair ?? 'EURUSD')", key=["tick_id"], live=True)
    b.part(d, "live FX and rates prices ticking up and down with change and quotes", "prices", over={"title": "Prices, live"}, span=7)
    b.part(d, "line of the recent ticks of the selected symbol as a sparkline", "ticks", over={"title": "Last prices of the selected symbol"}, span=5)
    return d


def r_tick_pnl(b) -> Draft:
    d = Draft("live-pnl", "Live P&L by desk", "P&L by desk with the firm total, updating as trades are booked.",
              "The firm total and each desk's P&L update continuously; bars rank the desks and flash as they move.")
    d.entry("total", "live_pnl_total", record=True, key=["id"], live=True)
    d.entry("desks", "live_pnl_desks", key=["desk"], live=True)
    b.part(d, "firm P&L headline figure with the best and worst desk", "total", record=True, over={"title": "Firm P&L"}, span=4)
    b.part(d, "live bars of P&L by desk ranked", "desks", over={"title": "P&L by desk"}, span=8)
    b.part(d, "live table of desks with P&L, change and trades", "desks", over={"title": "Desks, live"}, span=12)
    return d


def r_tick_limits(b) -> Draft:
    d = Draft("live-limit-alerts", "Live limit utilisation and alerts", "Limit use that crosses its thresholds, with a banner and an alert list.",
              "Limits drift against their thresholds: a banner follows the worst status, the table shows each limit's use, and every change of status raises an alert at the top of the list.")
    d.entry("sum", "live_limit_summary", record=True, key=["id"], live=True)
    d.entry("limits", "live_limits", key=["limit_id"], live=True)
    d.entry("alerts", "live_alerts", key=["alert_id"], live=True)
    b.part(d, "banner that says the state of the limits in words and follows the status", "sum", record=True, span=12)
    b.part(d, "live table of limits with used, limit, share used and status", "limits", over={"title": "Limits, live"}, span=7)
    b.part(d, "live list of alerts newest first with the status change", "alerts", over={"title": "Alerts, newest first"}, span=5)
    return d


def r_tick_depth(b) -> Draft:
    d = Draft("live-order-book", "Live order book", "Market depth of UST 10Y: bid and ask sizes by price level, ticking.",
              "An order book ladder: the best bid, best ask and spread above, ten levels each side, sizes changing as orders arrive.")
    d.entry("book", "live_depth", key=["level"], live=True)
    b.part(d, "order book price ladder with bid and ask sizes and the spread", "book", over={"title": "UST 10Y depth"}, span=6)
    return d


# ---- 10. a full page: why did the VaR jump? (1.4) ----------------------------------------------------------------------------------------------------------------
def r_explain(b) -> Draft:
    p = b.p
    d = Draft("var-explain", "Why did VaR move?", "Why desk VaR moved: the bridge, the contributors, the scenario P&L, the risk factors and the trades.",
              "A full explain page for a desk's VaR change: headline figures, a written explanation from the backend, the bridge from the previous "
              "VaR, the biggest contributors, the scenario P&L distribution, the sensitivities and the trades booked.")
    d.control("desk", "Desk", DESK_NAMES, p.desk or "Rates", "desk", with_all=False)
    d.control("entity", "Legal entity", ENTITY_NAMES, p.entity or ALL, "entity")
    d.control("date", "Business date", DATES[-5:][::-1], p.date or LATEST, "date", with_all=False)
    w = d.where()
    d.entry("kpi", "firm_kpi", w, record=True)
    d.entry("expl", "var_explain", w, record=True)
    d.entry("bridge", "var_bridge", w)
    d.entry("contrib", "var_contributors", d.where(skip=("date",)))
    d.entry("scen", "scenario_pnl", w)
    d.entry("sens", "risk_factor_sens", w)
    d.entry("events", "trade_events", d.where(skip=("date",)))
    d.entry("trend", "var_trend", d.where(skip=("date",)))
    b.part(d, "headline VaR, expected shortfall, P&L today and limit use", "kpi", record=True)
    b.part(d, "why a figure moved: the explanation in words with a headline", "expl", record=True, span=7,
           over={"detail": "The explanation below was written from the figures by the backend."})
    b.part(d, "VaR history over time as a line against the limit", "trend", over={"title": "VaR over time"}, span=5)
    b.part(d, "bridge from yesterday's VaR to today's through its effects as a waterfall", "bridge", over={"title": "From the previous VaR to today", "sum-label": "VaR today"}, span=6)
    b.part(d, "what makes up the VaR: contribution of each position", "contrib", over={"title": "Biggest contributors to VaR"}, span=6)
    b.part(d, "distribution of the scenario P&L behind the VaR", "scen", over={"title": "Scenario P&L (500 scenarios)", "bins": 24}, span=6)
    b.part(d, "risk-factor sensitivities as a heat map", "sens", over={"title": "Risk-factor sensitivities"}, span=6)
    b.part(d, "trades booked and events on a timeline", "events", over={"title": "Trades booked and events"}, span=12)
    return d


# ---- 11. counterparty 360 -------------------------------------------------------------------------------------------------------------------------------------
def r_cpty360(b) -> Draft:
    p = b.p
    name = p.counterparty or "ACME Bank"
    d = Draft("counterparty-360", "Counterparty 360", "A counterparty at a glance: exposure, PFE profile, collateral, limits, ratings and news.",
              "One counterparty seen whole: the card, the potential future exposure profile against its limit, the collateral held and posted, "
              "its limits, the rating history and the latest news.")
    d.control("counterparty", "Counterparty", CPTY_NAMES, name, "counterparty", with_all=False)
    w = d.where()
    d.entry("card", "cpty_card", w, record=True)
    d.entry("pfe", "pfe_profile", w)
    d.entry("coll", "collateral_ledger", w)
    d.entry("lim", "cpty_limits", w)
    d.entry("ratings", "rating_history", w)
    d.entry("news", "cpty_news", w)
    b.part(d, "counterparty at a glance: rating, country, sector, exposure, limit used", "card", record=True, span=5)     # the card's title is a template over the record, so it follows the drop-down
    b.part(d, "expected and potential future exposure through time against the limit", "pfe", over={"title": "Potential future exposure", "limit": "$.card.limit"}, span=7)
    b.part(d, "collateral held and posted with haircuts", "coll", over={"title": "Collateral"}, span=7)
    b.part(d, "limit utilisation of the counterparty, the breaches first", "lim", over={"title": "Limits"}, span=5)
    b.part(d, "rating history and events on a timeline", "ratings", over={"title": "Rating history"}, span=5)
    b.part(d, "latest news headlines with their source", "news", over={"title": "News"}, span=7)
    return d


# ---- 12. backtesting and stress -----------------------------------------------------------------------------------------------------------------------------------
def r_backtest(b) -> Draft:
    p = b.p
    d = Draft("backtest-and-stress", "Backtesting and stress", "Backtesting of VaR against daily P&L with its traffic-light zone, and the stress scenarios.",
              "How well the VaR model holds: daily P&L against VaR with exceptions marked, the regulatory zone, and the stress scenario results.")
    var_controls(d, p, ("entity", "desk"))
    w = d.where()
    d.entry("bt", "backtest", d.where(skip=("date",)))
    d.entry("stress", "stress_results", w)
    b.part(d, "backtest verdict: the count of exceptions and the traffic-light zone", "bt", span=4)
    b.part(d, "daily P&L against VaR with the exceptions", "bt", over={"title": "Daily P&L against VaR"}, span=8)
    b.part(d, "stress scenarios with their P&L, the worst first", "stress", over={"title": "Stress scenarios"}, span=12)
    return d


# ---- 13. liquidity -------------------------------------------------------------------------------------------------------------------------------------------------
def r_liquidity(b) -> Draft:
    p = b.p
    d = Draft("liquidity-coverage", "Liquidity coverage", "The liquidity coverage ratio against its floor, with HQLA and net outflows.",
              "Whether the bank meets its liquidity coverage requirement: the ratio, the stock of liquid assets, the 30-day net outflows and the surplus.")
    d.control("entity", "Legal entity", ENTITY_NAMES, p.entity or ALL, "entity")
    d.entry("lcr", "liquidity_lcr", d.where(), record=True)
    b.part(d, "liquidity coverage ratio: HQLA over net outflows against the regulatory floor", "lcr", record=True, span=12,
           over={"hqla": "$.lcr.hqla", "net-outflows": "$.lcr.net_outflows", "floor": "$.lcr.floor"})
    return d


# ---- 14. credit quality --------------------------------------------------------------------------------------------------------------------------------------------
def r_credit(b) -> Draft:
    p = b.p
    d = Draft("credit-quality", "Credit quality", "The loan book by IFRS 9 stage, and PD, LGD and EAD by obligor with the expected loss.",
              "Credit quality of the book: the split in stage 1, 2 and 3 and the credit risk parameters of the obligors with their expected loss.")
    d.control("rating", "Rating", RATINGS, p.rating or ALL, "rating_group")
    d.control("sector", "Sector", SECTORS, p.sector or ALL, "sector")
    d.entry("stages", "credit_stages", d.where())
    d.entry("obl", "credit_obligors", d.where())
    b.part(d, "split of the loan book by IFRS 9 stage 1, 2 and 3 as a donut", "stages", over={"title": "Loan book by stage"}, span=4)
    b.part(d, "PD, LGD and EAD by obligor with the expected loss", "obl", over={"title": "Credit parameters by obligor"}, span=8)
    return d


# ---- 15 to 17. genomics (research display only; synthetic data) ---------------------------------------------------------------------------------------------
COHORT_NAMES = ["ONC-1", "ONC-2", "CARD-1"]
RESEARCH_NOTE = {"source": "Synthetic demonstration data generated by this sample: no real person, gene result or study", "synthetic": True}


def _gx_note(b, d: Draft) -> None:
    b.part(d, "a note saying the page is for research display only and where the data comes from", None, span=12, over=RESEARCH_NOTE)


def r_gx_cohort(b) -> Draft:
    p = b.p
    d = Draft("cohort-overview", "Cohort overview", "A cohort's headline figures, the genes altered in most samples and the pathways most affected. For research display only.",
              "A research view of one cohort: samples, variants and genes, the genes ranked by altered samples and the pathways ranked by the share of their genes altered, "
              "ending with the research-use note.", category="genomics")
    d.control("cohort", "Cohort", COHORT_NAMES, p.cohort or COHORT_NAMES[0], "cohort", with_all=False)
    w = d.where()
    d.entry("cohort", "gx_cohort", w, record=True)
    d.entry("genes", "gx_genes", w)
    d.entry("paths", "gx_pathways", w)
    b.part(d, "a cohort's headline figures: samples, variants, genes, median variants per sample, high-impact share", "cohort", record=True, span=12)
    b.part(d, "genes ranked by how many samples are altered, with the share as a bar", "genes", over={"title": "Genes by altered samples"}, span=7)
    b.part(d, "pathways ranked by the share of their genes that are altered, with enrichment strength", "paths", over={"title": "Pathways by altered genes"}, span=5)
    _gx_note(b, d)
    return d


def r_gx_assoc(b) -> Draft:
    p = b.p
    d = Draft("association-study", "Association study", "Association results across the genome: a Manhattan plot and the strongest hits named. For research display only.",
              "A research view of association results for the trait Response: strength by position grouped by chromosome with the genome-wide line, and the top hits "
              "with their effect, ending with the research-use note.", category="genomics")
    d.control("cohort", "Cohort", COHORT_NAMES, p.cohort or COHORT_NAMES[0], "cohort", with_all=False)
    w = d.where()
    d.entry("assoc", "gx_assoc", w)
    b.part(d, "association results across the genome as a Manhattan plot by chromosome, with the top hits named", "assoc", over={"trait": "Response", "top": 12}, span=12)
    _gx_note(b, d)
    return d


def r_gx_qc(b) -> Draft:
    p = b.p
    d = Draft("callset-quality", "Call-set quality", "The quality of a sequenced call set: the headline metrics, the coverage per gene and the read-depth distribution. For research display only.",
              "A research view of sequencing quality: pass rate, call rate, Ti/Tv and depth against their expected ranges, the coverage of each gene and the distribution "
              "of read depth, ending with the research-use note.", category="genomics")
    d.control("cohort", "Cohort", COHORT_NAMES, p.cohort or COHORT_NAMES[0], "cohort", with_all=False)
    w = d.where()
    d.entry("metrics", "gx_qc_metrics", w)
    d.entry("cov", "gx_coverage", w)
    d.entry("depth", "gx_depth", w)
    b.part(d, "a call set's quality as a row of figures: pass rate, Ti/Tv, depth, call rate against their expected range", "metrics", over={"title": "Call-set quality", "pipeline": "synthetic pipeline v1"}, span=12)
    b.part(d, "sequencing coverage per gene: mean depth and the share of bases at 20x, weakest first", "cov", over={"title": "Coverage per gene"}, span=6)
    b.part(d, "distribution of the read depth of the calls with a minimum depth marked", "depth", over={"measure-label": "Read depth", "threshold": 30, "title": "Read depth of the calls"}, span=6)
    _gx_note(b, d)
    return d


@dataclass
class Example:
    id: str
    level: int
    title: str
    question: str
    shows: str
    patterns: list[str]
    build: Callable[[Any], Draft]
    tables: list[str]
    bonus: bool = False
    refine: list[str] = field(default_factory=list)


EXAMPLES: list[Example] = [
    Example("firm-var-today", 1, "One number", "What's the firm's 1-day 99% VaR today?", "One KPI with its change on the day.",
            [r"!\bvar\b.*\btoday\b", r"\bfirm\b.*\bvar\b", r"\bwhat.s\b.*\bvar\b", r"\bvar today\b"], r_one_kpi, ["firm_kpi"],
            refine=["Now only the Rates desk", "Only EMEA"]),
    Example("trades-and-positions", 2, "A table", "Show me the trades and positions with search and sort", "A searchable, sortable table of trades.",
            [r"!\btrades?\b", r"\bpositions?\b", r"\bblotter\b"], r_trades, ["positions"], refine=["Now only the Credit desk"]),
    Example("var-history", 3, "A chart", "Show VaR history for the last 250 days", "One line chart over a year of business days.",
            [r"\bvar\b.*\b(history|trend|over time)\b", r"\b250\b", r"\bhistory\b"], r_history, ["var_trend"], refine=["Now only FX"]),
    Example("desk-pnl-today", 4, "KPIs, chart and table", "How did each desk do today? P&L and top movers", "P&L tiles, a bar per desk and a movers table on one screen.",
            [r"!\bp&l\b", r"\bpnl\b", r"\bmovers?\b", r"\bhow did\b.*\bdesk"], r_desk_pnl, ["firm_kpi", "pnl_by_desk", "top_movers"], refine=["Now only EMEA"]),
    Example("var-dashboard", 5, "Dashboard with drop-down filters", "Give me a VaR dashboard I can filter by entity, desk, book, asset class and date",
            "Five dropdown filters re-answer every chart and table on the server.", [r"!\bdashboard\b", r"\bfilter", r"\bvar and es\b", r"\blimit utili[sz]ation\b", r"\bvar by desk\b"],
            r_var_dashboard, ["firm_kpi", "var_by_desk", "var_trend", "limit_use"], refine=["Now only EMEA", "Only the Rates desk", "Show 2026-12-02"]),
    Example("exposure-explorer", 6, "Cross-filtering", "Explore counterparty exposure by rating, sector and country",
            "Click a bar to filter the other charts, a heat map and the table.", [r"\bexposure\b", r"\bcounterpart", r"\bconcentration\b", r"\bcredit\b"],
            r_exposure, ["cpty_kpi", "cpty_by_rating", "cpty_by_sector", "cpty_by_country", "cpty_by_region", "cpty_heat", "cpty_top"],
            refine=["Now only banks", "Only AMER"]),
    Example("limit-breaches", 7, "Tabs, drill and actions", "Which limits are breached? Let me drill down and act on them",
            "A tab per desk, a firm-desk-book drill, and acknowledge or raise actions.", [r"!\bbreach", r"\blimits?\b", r"\backnowledge\b", r"\bdrill\b"],
            r_breaches, ["breach_note", "var_by_desk", "limit_tree", "breaches"], refine=["Now only EMEA"]),
    Example("desk-cards", 8, "A card per desk", "Give me a card per desk with a status and a commentary", "One group per desk with alerts and written commentary.",
            [r"!\bcards?\b", r"\bper desk\b", r"\bcommentary\b", r"\bstatus\b.*\bdesk"], r_desk_cards, ["desk_cards", "breach_note"], refine=["Now only APAC"]),
    Example("intraday-monitor", 9, "Live monitor", "Monitor intraday P&L and limits live", "Streaming desk monitor with status chips and filters.",
            [r"!\bintraday\b", r"\blive\b", r"\bmonitor", r"\breal.?time\b"], r_live, ["intraday_firm", "intraday_desks", "intraday_curve"],
            refine=["Only breaches", "Only FX"]),
    Example("live-trade-blotter", 9, "Ticking: a trade blotter", "Show me a live trade blotter with new trades streaming in",
            "New trades arrive on top and flash; statuses move New, Booked, Confirmed in place.", [r"!\bblotter\b", r"\btrades? (streaming|arriv)", r"\bnew trades\b", r"\bstreaming\b"],
            r_tick_blotter, ["live_trades"], refine=["Only Rates", "Only FX"]),
    Example("live-prices", 9, "Ticking: FX and rates prices", "Show live FX and rates prices ticking up and down",
            "Prices tick with up and down colour; a line follows the selected symbol.", [r"!\bprices?\b", r"\bfx and rates\b", r"\bticking\b", r"\bquotes?\b"],
            r_tick_prices, ["live_prices", "live_price_ticks"], refine=["Only rates", "Only FX"]),
    Example("live-pnl", 9, "Ticking: P&L by desk", "Show live P&L by desk with the firm total updating",
            "The firm total, ranked desk bars and a desk table, all updating.", [r"!\blive p&l\b", r"\bp&l by desk\b.*\blive\b", r"\bfirm total\b", r"\bupdating\b"],
            r_tick_pnl, ["live_pnl_total", "live_pnl_desks"]),
    Example("live-limit-alerts", 9, "Ticking: limit alerts", "Alert me when limits cross their thresholds, live",
            "A status banner, limit use against thresholds and an alert list that grows as limits change status.", [r"!\balert me\b", r"!\bthresholds?\b", r"\blimit utili[sz]ation\b.*\blive\b", r"\bcross"],
            r_tick_limits, ["live_limit_summary", "live_limits", "live_alerts"]),
    Example("live-order-book", 9, "Ticking: an order book", "Show the live order book depth for the 10 year Treasury",
            "A price ladder with bid and ask sizes, best bid, best ask and spread, ticking.", [r"!\border book\b", r"!\bmarket depth\b", r"\bdepth\b", r"\bladder\b"],
            r_tick_depth, ["live_depth"], bonus=True),
    Example("var-explain", 10, "A full explain page", "Why did the Rates desk VaR jump yesterday?", "Bridge, contributors, scenarios, risk factors, trades and a written explanation.",
            [r"!\bwhy\b", r"!\bjump", r"\bexplain", r"\bdrop\b", r"\bwhat drove\b", r"\bchanged?\b"], r_explain,
            ["firm_kpi", "var_explain", "var_bridge", "var_contributors", "scenario_pnl", "risk_factor_sens", "trade_events", "var_trend"],
            refine=["Now the Credit desk", "Only EMEA"]),
    Example("counterparty-360", 10, "Counterparty 360", "Counterparty 360 for ACME Bank", "Card, PFE profile, collateral, limits, ratings and news.",
            [r"!\b360\b", r"\bcounterparty\b.*\b(card|view|profile)", r"\bacme\b", r"\bpfe\b"], r_cpty360,
            ["cpty_card", "pfe_profile", "collateral_ledger", "cpty_limits", "rating_history", "cpty_news"], bonus=True, refine=["Counterparty 360 for Rhine Landesbank"]),
    Example("liquidity-coverage", 8, "Liquidity", "Do we meet the liquidity coverage ratio?", "The LCR against its floor, with HQLA, net outflows and the surplus.",
            [r"!\blcr\b", r"!\bliquidity\b", r"\bhqla\b", r"\bcoverage ratio\b"], r_liquidity, ["liquidity_lcr"], bonus=True, refine=["Now only NB Europe PLC"]),
    Example("credit-quality", 8, "Credit quality", "How is the credit quality of the loan book? Show stages, PD, LGD and EAD", "The IFRS 9 stage mix and PD, LGD, EAD with expected loss.",
            [r"!\bifrs ?9\b", r"!\bcredit quality\b", r"\bpd\b.*\blgd\b", r"\bexpected loss\b", r"\bstage ?[123]\b", r"\bloan book\b"], r_credit,
            ["credit_stages", "credit_obligors"], bonus=True, refine=["Only BBB"]),
    Example("backtest-and-stress", 7, "Backtesting and stress", "How is the VaR model performing? Show backtesting and stress", "Exceptions, the traffic-light zone and stress results.",
            [r"!\bbacktest", r"\bstress\b", r"\bexceptions?\b", r"\btraffic\b"], r_backtest, ["backtest", "stress_results"], bonus=True, refine=["Now only Rates"]),
    Example("cohort-overview", 6, "Genomics: a cohort", "Give me an overview of cohort ONC-1: samples, variants, the genes altered most and the pathways",
            "Headline figures, genes by altered samples and pathways. Research display only.", [r"!\bcohort", r"!\bgenom", r"\bpathways?\b", r"\baltered\b", r"\bmutat"],
            r_gx_cohort, ["gx_cohort", "gx_genes", "gx_pathways"], bonus=True, refine=["Show cohort ONC-2"]),
    Example("association-study", 7, "Genomics: association", "Which variants are associated with response? Show the Manhattan plot and the top hits",
            "A Manhattan plot by chromosome and the strongest hits. Research display only.", [r"!\bmanhattan\b", r"!\bassociat", r"\bgwas\b", r"\bvariants?\b"],
            r_gx_assoc, ["gx_assoc"], bonus=True, refine=["Show cohort CARD-1"]),
    Example("callset-quality", 8, "Genomics: sequencing quality", "How good is the sequencing quality of this call set? Show coverage and read depth",
            "Quality metrics, coverage per gene and read depth. Research display only.", [r"!\bsequencing\b", r"!\bcall.?set\b", r"\bcoverage\b", r"\bread depth\b", r"\bti/tv\b"],
            r_gx_qc, ["gx_qc_metrics", "gx_coverage", "gx_depth"], bonus=True, refine=["Show cohort ONC-2"]),
]
BY_ID = {e.id: e for e in EXAMPLES}
