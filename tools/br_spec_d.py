# Copyright (c) 2026 Ashutosh Sinha. Proprietary. All rights reserved.
"""banking-risk fragments, part D: ticking (live) data. Every table parameter says `live: ok`: the page follows the host's changes by key and
repaints only the rows that changed. The tables are the live tables of app/ticks.py. Language level 1.4."""
from __future__ import annotations

from br_spec_a import SPAN, col, frag, table  # noqa: F401
from br_spec_c import x

TRADE_ROW = {"trade_id": "T-100356", "time": "09:31:12", "desk": "Rates", "product": "IRS", "counterparty": "ACME Bank", "side": "Buy", "notional": 25000000,
             "price": 98.4, "ccy": "USD", "status": "New", "filled": 0.25}
TRADE_COLS = {"trade_id": col("text", "The trade id, the row's key"), "time": col("text", "When the trade arrived, the order newest first"), "desk": col("text", "The desk"),
              "product": col("text", "The product"), "counterparty": col("text", "The counterparty"), "side": col("text", "Buy or Sell"), "notional": col("number", "The notional"),
              "price": col("number", "The price"), "ccy": col("text", "The currency"), "status": col("text", "New, Booked or Confirmed"), "filled": col("number", "The share filled, 1.0 is done")}

frag(name="live-trade-blotter", category="trading",
     summary="A live trade blotter: new trades arrive on top and flash, and each trade's status changes in place.",
     description="A live window of trades kept by trade id: a new trade is added at the top, a changed status updates its cell, the oldest trades leave, and only the rows that changed are repainted. Give a live table of trades; the columns are fixed.",
     tags=["live", "trades", "blotter", "streaming", "ticking"],
     use_when=["The reader watches trades arrive and change status as they happen. Example question: Show me a live trade blotter with new trades streaming in."],
     avoid_when=["A fixed list of trades with search: use banking-risk/trade-table.", "Desks rather than trades: use banking-risk/live-desk-monitor."],
     data=("rows", "One row per trade: id, time, desk, product, counterparty, side, notional, price, currency and status; new rows arrive, existing rows change.", TRADE_ROW),
     aggregates=None, see_also=["banking-risk/trade-table", "finance/live-blotter"],
     keywords=["live", "blotter", "trades", "streaming", "new trades", "ticking", "real time", "booked", "confirmed"],
     params={"rows": table("One row per trade, live", TRADE_COLS, live=True), "title": {"type": "text", "default": "Trades, newest first", "doc": "The panel's title"},
             "window": {"type": "integer", "default": 60, "min": 1, "max": 500, "doc": "The trades followed at a time"}, "span": SPAN},
     panels=[{"id": "blotter", "kind": "live", "title": "arg.title", "rows": "arg.rows", "sort": "time desc", "top": True, "window": "arg.window", "bars": ["filled"], "span": "arg.span",
              "columns": [{"label": "Time", "bind": "@.time"}, {"label": "Trade", "bind": "@.trade_id"}, {"label": "Desk", "bind": "@.desk"}, {"label": "Product", "bind": "@.product"},
                          {"label": "Counterparty", "bind": "@.counterparty"}, {"label": "Side", "bind": "@.side"}, {"label": "Notional", "bind": "@.notional", "fmt": "amount0"},
                          {"label": "Price", "bind": "@.price", "fmt": "price2"}, {"label": "Ccy", "bind": "@.ccy"}, {"label": "Filled", "bind": "@.filled", "fmt": "pct0"}, {"label": "Status", "bind": "@.status", "tone": "status"}]}],
     example_live={"t": ("live_trades", ["trade_id"])}, example_min={"rows": "$.t"}, example_full={"rows": "$.t", "title": "Desk trades", "window": 40, "span": 12})

PRICE_ROW = {"symbol": "EURUSD", "kind": "FX", "last": 1.0852, "change": 0.0002, "change_pct": 0.02, "direction": "Up", "bid": 1.08518, "ask": 1.08522, "updated": "09:31:12"}
frag(name="live-price-table", category="market-data",
     summary="Ticking FX and rates prices: last, change coloured up or down, bid, ask and the time of the last tick.",
     description="One row per symbol, kept by symbol, repainting in place as prices tick: the changed cell flashes and the change is coloured green when up and red when down. Give a live table of prices.",
     tags=["live", "prices", "fx", "rates", "quotes", "ticking"],
     use_when=["The reader watches FX rates and yields tick. Example question: Show live FX and rates prices ticking up and down."],
     avoid_when=["One quote with its ranges: use finance/quote-card.", "A history: use banking-risk/tick-sparkline."],
     data=("rows", "One row per symbol: symbol, market, last, change, change percent, direction, bid, ask and the update time.", PRICE_ROW),
     aggregates=None, see_also=["banking-risk/tick-sparkline", "finance/quote-card"],
     keywords=["live", "prices", "fx", "rates", "yields", "quotes", "ticking", "up", "down", "real time"],
     params={"rows": table("One row per symbol, live", {"symbol": col("text", "The symbol, the row's key"), "kind": col("text", "FX or Rates"), "last": col("number", "The last price"),
                                                        "change": col("number", "The change since the open"), "change_pct": col("number", "The change in percent"),
                                                        "direction": col("text", "Up, Down or Flat"), "bid": col("number", "The bid"), "ask": col("number", "The ask"),
                                                        "updated": col("text", "The time of the last tick")}, live=True),
             "title": {"type": "text", "default": "Prices, live", "doc": "The panel's title"}, "span": SPAN},
     panels=[{"id": "prices", "kind": "live", "title": "arg.title", "rows": "arg.rows", "sort": "symbol asc", "span": "arg.span",
              "columns": [{"label": "Symbol", "bind": "@.symbol"}, {"label": "Market", "bind": "@.kind"}, {"label": "Last", "bind": "@.last", "fmt": "price4"},
                          {"label": "Change", "bind": "@.change", "fmt": "signed2", "tone": "sign"}, {"label": "Change %", "bind": "@.change_pct", "fmt": "signed2", "tone": "sign"},
                          {"label": "Bid", "bind": "@.bid", "fmt": "price4"}, {"label": "Ask", "bind": "@.ask", "fmt": "price4"}, {"label": "Updated", "bind": "@.updated"}]}],
     example_live={"p": ("live_prices", ["symbol"])}, example_min={"rows": "$.p"}, example_full={"rows": "$.p", "title": "FX", "span": 7})

frag(name="tick-sparkline", category="market-data",
     summary="A small line of the last ticks of one symbol, extending as new ticks arrive.",
     description="A line over the recent ticks (time and price) of the symbol the reader follows: new points are added on the right as they arrive and the oldest leave. Give a live table of ticks already narrowed to one symbol.",
     tags=["live", "sparkline", "ticks", "line", "prices"],
     use_when=["The reader follows the last prices of a symbol as a line. Example question: line of the recent ticks of the selected symbol as a sparkline."],
     avoid_when=["A long history of closes: use core/series-line.", "Many symbols at once: use banking-risk/live-price-table."],
     data=("rows", "One row per tick of one symbol: the time and the price, oldest first by time.", {"t": "09:31:12", "price": 1.0852}),
     aggregates=None, see_also=["banking-risk/live-price-table", "core/series-line"],
     keywords=["sparkline", "ticks", "recent prices", "line", "live", "selected symbol", "follow"],
     params={"rows": table("One row per tick", {"t": col("text", "The time of the tick"), "price": col("number", "The price")}, live=True),
             "title": {"type": "text", "default": "Recent ticks", "doc": "The panel's title"}, "fmt": {"type": "format", "default": "price4", "doc": "How a price is written"}, "span": SPAN},
     panels=[{"id": "line", "kind": "line", "title": "arg.title", "rows": "arg.rows", "x": "t", "y": "price", "fmt": "%{fmt}", "span": "arg.span"}],
     example_live={"k": ("live_price_ticks", ["tick_id"])}, example_min={"rows": "$.k"}, example_full={"rows": "$.k", "title": "EURUSD", "span": 5})

frag(name="firm-pnl-live", category="pnl",
     summary="The firm's P&L as it updates: the total with its last change, the trades booked, the best and the worst desk.",
     description="Four figures that follow a live record of the firm: P&L (toned by its sign, with the last change beside it), trades booked, the best desk and the worst desk. Give the firm's live record.",
     tags=["live", "pnl", "firm", "total", "headline"],
     use_when=["The reader watches the firm's P&L move. Example question: Show live P&L by desk with the firm total updating."],
     avoid_when=["P&L month and year to date: use banking-risk/pnl-tiles-row."],
     data=("(scalar parameters)", "One live record of the firm: P&L, its last change, the trades booked and the best and worst desk.", {"pnl": 1250000, "day-change": 14000, "trades": 83, "best-desk": "Rates", "worst-desk": "Credit"}),
     aggregates=None, see_also=["banking-risk/live-desk-pnl-bars", "banking-risk/pnl-tiles-row"],
     keywords=["live", "pnl", "firm total", "updating", "best desk", "worst desk", "headline"],
     params={"pnl": {"type": "number", "required": True, "doc": "The firm's P&L today, gains positive"}, "day-change": {"type": "number", "optional": True, "doc": "The last change, written beside the total"},
             "trades": {"type": "integer", "optional": True, "doc": "The trades booked today"}, "best-desk": {"type": "text", "optional": True, "doc": "The desk with the highest P&L"},
             "worst-desk": {"type": "text", "optional": True, "doc": "The desk with the lowest P&L"}, "title": {"type": "text", "default": "Firm P&L", "doc": "What the total is called"}, "span": SPAN},
     panels=[{"id": "total", "kind": "metric", "label": "arg.title", "value": "arg.pnl", "fmt": "signed0", "tone": "sign", "delta": "arg.day-change", "deltaFmt": "signed0", "unit": "USD", "span": "arg.span"},
             {"id": "facts", "kind": "status", "fields": [{"label": "Trades booked", "bind": "arg.trades", "fmt": "amount0"}, {"label": "Best desk", "bind": "arg.best-desk", "tone": "ok"},
                                                          {"label": "Worst desk", "bind": "arg.worst-desk", "tone": "bad"}]}],
     example_min={"pnl": 1250000, "day-change": 14000, "trades": 83, "best-desk": "Rates", "worst-desk": "Credit"},
     example_full={"pnl": -420000, "day-change": -9000, "trades": 51, "best-desk": "FX", "worst-desk": "Rates", "title": "Firm P&L now", "span": 4})

DESK_ROW = {"desk": "Rates", "asset_class": "Rates", "pnl": 640000, "day_change": 12000, "trades": 17, "updated": "09:31:12"}
DESK_COLS = {"desk": col("text", "The desk, the row's key"), "asset_class": col("text", "The asset class"), "pnl": col("number", "P&L today, gains positive"),
             "day_change": col("number", "The last change"), "trades": col("integer", "Trades booked today"), "updated": col("text", "When the row last changed")}
frag(name="live-desk-pnl-bars", category="pnl",
     summary="Live bars of P&L by desk, ranked, redrawn as the desks' P&L moves.",
     description="One bar per desk ranked from the highest P&L, gains and losses toned by sign. Give a live table of desks.",
     tags=["live", "pnl", "desks", "bars", "ranking"],
     use_when=["The reader watches which desks make and lose money, ranked, as it moves. Example question: live bars of P&L by desk ranked."],
     avoid_when=["A static end-of-day ranking: use banking-risk/pnl-by-desk-bars."],
     data=("rows", "One row per desk: desk and P&L.", DESK_ROW),
     aggregates=None, see_also=["banking-risk/live-desk-pnl-table", "banking-risk/pnl-by-desk-bars"],
     keywords=["live", "pnl", "by desk", "bars", "ranked", "updating", "winners", "losers"],
     params={"rows": table("One row per desk, live", DESK_COLS, live=True), "title": {"type": "text", "default": "P&L by desk", "doc": "The panel's title"},
             "fmt": {"type": "format", "default": "signed0", "doc": "How the P&L is written"}, "span": SPAN},
     panels=[{"id": "bars", "kind": "hbar", "title": "arg.title", "rows": "sort(arg.rows, @.pnl, true)", "label": "desk", "value": "pnl", "tone": "sign", "fmt": "%{fmt}", "span": "arg.span"}],
     example_live={"d": ("live_pnl_desks", ["desk"])}, example_min={"rows": "$.d"}, example_full={"rows": "$.d", "title": "Desk P&L", "span": 8})

frag(name="live-desk-pnl-table", category="pnl",
     summary="A live table of desks: P&L, last change and trades booked, repainting in place.",
     description="One row per desk, kept by desk name. The P&L and its last change are toned by sign and flash as they tick. Give a live table of desks.",
     tags=["live", "pnl", "desks", "table"],
     use_when=["The reader watches each desk's P&L and trades. Example question: live table of desks with P&L, change and trades."],
     avoid_when=["P&L with VaR and limits: use banking-risk/live-desk-monitor."],
     data=("rows", "One row per desk: desk, asset class, P&L, last change, trades and update time.", DESK_ROW),
     aggregates=None, see_also=["banking-risk/live-desk-pnl-bars", "banking-risk/live-desk-monitor"],
     keywords=["live", "desks", "pnl", "table", "trades booked", "updating"],
     params={"rows": table("One row per desk, live", DESK_COLS, live=True), "title": {"type": "text", "default": "Desks, live", "doc": "The panel's title"}, "span": SPAN},
     panels=[{"id": "desks", "kind": "live", "title": "arg.title", "rows": "arg.rows", "sort": "desk asc", "span": "arg.span",
              "columns": [{"label": "Desk", "bind": "@.desk"}, {"label": "Asset class", "bind": "@.asset_class"}, {"label": "P&L", "bind": "@.pnl", "fmt": "signed0", "tone": "sign"},
                          {"label": "Last change", "bind": "@.day_change", "fmt": "signed0", "tone": "sign"}, {"label": "Trades", "bind": "@.trades", "fmt": "amount0"},
                          {"label": "Updated", "bind": "@.updated"}]}],
     example_live={"d": ("live_pnl_desks", ["desk"])}, example_min={"rows": "$.d"}, example_full={"rows": "$.d", "title": "Desks", "span": 12})

frag(name="limit-state-banner", category="limits",
     summary="A banner that follows the state of all limits: red in breach, amber when near, green otherwise, with the latest alert.",
     description="One banner of three: it shows the headline sentence under a heading that names how many limits are in breach or near their limit. Give the live summary record of the limits.",
     tags=["live", "limits", "banner", "alert", "status"],
     use_when=["The reader needs the limits' state in words at the top of a screen. Example question: banner that says the state of the limits in words and follows the status."],
     avoid_when=["One fixed statement: use banking-risk/status-alert."],
     data=("(scalar parameters)", "One live record: how many limits are in breach and near the limit, and the headline sentence.", {"breaches": 1, "warnings": 2, "headline": "1 limit in breach. Credit VaR rose to Breach at 101 percent of its limit (09:31:12)."}),
     aggregates=None, see_also=["banking-risk/live-limit-table", "banking-risk/live-alert-list", "banking-risk/status-alert"],
     keywords=["banner", "limits", "state", "words", "follows", "status", "breach", "warning", "live"],
     params={"breaches": {"type": "integer", "required": True, "doc": "The limits in breach"}, "warnings": {"type": "integer", "required": True, "doc": "The limits near their limit"},
             "headline": {"type": "text", "required": True, "dynamic": True, "doc": "The sentence under the heading, with the latest alert"}, "span": SPAN},
     panels=[{"id": "breach", "kind": "alert", "is": "error", "when": "arg.breaches > 0", "heading": "${arg.breaches} in breach, ${arg.warnings} near the limit", "text": "${arg.headline}", "icon": "shield", "span": "arg.span"},
             {"id": "warn", "kind": "alert", "is": "unavailable", "when": "arg.breaches == 0 && arg.warnings > 0", "heading": "${arg.warnings} near the limit", "text": "${arg.headline}", "icon": "bell", "span": "arg.span"},
             {"id": "ok", "kind": "alert", "is": "info", "when": "arg.breaches == 0 && arg.warnings == 0", "heading": "All limits are within their thresholds", "text": "${arg.headline}", "icon": "check", "span": "arg.span"}],
     example_min={"breaches": 1, "warnings": 2, "headline": "1 limit in breach."}, example_full={"breaches": 0, "warnings": 1, "headline": "1 limit near the limit.", "span": 12}, standard_span=False)

LIMIT_ROW = {"limit_id": "L-RT-VAR", "desk": "Rates", "name": "Rates VaR", "used": 9800000, "limit": 12000000, "util": 0.82, "status": "OK", "updated": "09:31:12"}
frag(name="live-limit-table", category="limits",
     summary="Live limit utilisation: used, limit, share used with a bar and the status chip, repainting as the use moves.",
     description="One row per limit kept by limit id: used and the share of the limit with a bar, and a status chip that changes from OK to Warning to Breach as the share crosses the thresholds. Give a live table of limits.",
     tags=["live", "limits", "utilisation", "status", "table"],
     use_when=["The reader watches limit use cross its thresholds. Example question: live table of limits with used, limit, share used and status."],
     avoid_when=["A fixed end-of-day view with actions: use banking-risk/limit-breach-list."],
     data=("rows", "One row per limit: id, desk, name, used, limit, share used (1.0 is the limit), status and update time.", LIMIT_ROW),
     aggregates=None, see_also=["banking-risk/limit-state-banner", "banking-risk/live-alert-list"],
     keywords=["live", "limits", "utilisation", "thresholds", "status", "breach", "warning", "share used"],
     params={"rows": table("One row per limit, live", {"limit_id": col("text", "The limit id, the row's key"), "desk": col("text", "The desk"), "name": col("text", "The limit's name"),
                                                         "used": col("number", "The amount used"), "limit": col("number", "The limit"), "util": col("number", "The share used, 1.0 is the limit"),
                                                         "status": col("text", "OK, Warning or Breach"), "updated": col("text", "When the row last changed")}, live=True),
             "title": {"type": "text", "default": "Limits, live", "doc": "The panel's title"}, "span": SPAN},
     panels=[{"id": "limits", "kind": "live", "title": "arg.title", "rows": "arg.rows", "sort": "limit_id asc", "bars": ["util"], "span": "arg.span",
              "columns": [{"label": "Limit", "bind": "@.name"}, {"label": "Desk", "bind": "@.desk"}, {"label": "Used", "bind": "@.used", "fmt": "amount0"}, {"label": "Limit", "bind": "@.limit", "fmt": "amount0"},
                          {"label": "Share used", "bind": "@.util", "fmt": "pct0"}, {"label": "Status", "bind": "@.status", "tone": "status"}, {"label": "Updated", "bind": "@.updated"}]}],
     example_live={"l": ("live_limits", ["limit_id"])}, example_min={"rows": "$.l"}, example_full={"rows": "$.l", "title": "VaR limits", "span": 7})

ALERT_ROW = {"alert_id": "A-00007", "time": "09:31:12", "limit_id": "L-CR-VAR", "desk": "Credit", "name": "Credit VaR", "from_status": "Warning", "to_status": "Breach", "util": 1.01, "severity": "Breach"}
frag(name="live-alert-list", category="limits",
     summary="A live list of alerts, newest first: every time a limit changes status a row appears at the top.",
     description="A live window of alerts kept by alert id: a new alert is added at the top and flashes, older ones move down and the oldest leave. Give a live table of alerts.",
     tags=["live", "alerts", "limits", "feed", "status change"],
     use_when=["The reader wants to be told when a limit changes status. Example question: live list of alerts newest first with the status change."],
     avoid_when=["The current state only: use banking-risk/limit-state-banner."],
     data=("rows", "One row per alert: id, time, limit, desk, name, previous status, new status, share used and severity.", ALERT_ROW),
     aggregates=None, see_also=["banking-risk/limit-state-banner", "banking-risk/live-limit-table"],
     keywords=["alerts", "live", "newest first", "status change", "limit crossed", "feed", "notify"],
     params={"rows": table("One row per alert, live", {"alert_id": col("text", "The alert id, the row's key"), "time": col("text", "When it was raised"), "limit_id": col("text", "The limit"),
                                                         "desk": col("text", "The desk"), "name": col("text", "The limit's name"), "from_status": col("text", "The status before"),
                                                         "to_status": col("text", "The status now"), "util": col("number", "The share used"), "severity": col("text", "Info, Warning or Breach")}, live=True),
             "title": {"type": "text", "default": "Alerts, newest first", "doc": "The panel's title"}, "span": SPAN},
     panels=[{"id": "alerts", "kind": "live", "title": "arg.title", "rows": "arg.rows", "sort": "alert_id desc", "top": True, "window": 30, "span": "arg.span",
              "columns": [{"label": "Time", "bind": "@.time"}, {"label": "Limit", "bind": "@.name"}, {"label": "From", "bind": "@.from_status"}, {"label": "To", "bind": "@.to_status", "tone": "status"},
                          {"label": "Share used", "bind": "@.util", "fmt": "pct0"}, {"label": "Severity", "bind": "@.severity", "tone": "status"}]}],
     example_live={"a": ("live_alerts", ["alert_id"])}, example_min={"rows": "$.a"}, example_full={"rows": "$.a", "title": "Limit alerts", "span": 5})

x("live-trade-blotter", ["Show me a live trade blotter with new trades streaming in.", "Watch trades arrive and change status."],
  [("banking-risk/live-desk-pnl-table", "the desks the trades belong to")])
x("live-price-table", ["Show live FX and rates prices ticking up and down.", "Which prices are moving now?"], [("banking-risk/tick-sparkline", "the last ticks of one symbol")])
x("tick-sparkline", ["Show the recent ticks of the selected symbol as a line.", "A sparkline of the last prices."], [("banking-risk/live-price-table", "all the symbols beside it")])
x("firm-pnl-live", ["Show live P&L with the firm total updating.", "What is the firm P&L right now?"], [("banking-risk/live-desk-pnl-bars", "the desks behind the total")])
x("live-desk-pnl-bars", ["Show live P&L by desk ranked as bars.", "Which desks are making and losing money right now?"], [("banking-risk/live-desk-pnl-table", "the figures under the bars")])
x("live-desk-pnl-table", ["Show a live table of desks with P&L, last change and trades.", "Watch each desk's P&L tick."], [("banking-risk/live-desk-pnl-bars", "the same P&L as bars")])
x("limit-state-banner", ["Say the state of the limits in words and follow the status.", "Alert me when a limit changes status."], [("banking-risk/live-limit-table", "the limits behind the banner"), ("banking-risk/live-alert-list", "the alerts raised")])
x("live-limit-table", ["Show limit utilisation live with the status.", "Watch limits cross their thresholds."], [("banking-risk/limit-state-banner", "a banner above the table"), ("banking-risk/live-alert-list", "the alerts it raises")])
x("live-alert-list", ["Show the alerts newest first as limits change status.", "What limits changed status just now?"], [("banking-risk/live-limit-table", "the limits behind the alerts")])
