# Copyright (c) 2026 Ashutosh Sinha. Proprietary. All rights reserved.
"""Ticking data for the mock Data Protocol host: a deterministic, seeded generator of market and trading activity, and the ticker that
drives it at a configured rate (config.yaml ``ticks``).

The generator knows nothing of time or of the host: ``step()`` is the n-th tick, computed from the seed and the previous ticks only, and
returns one keyed PATCH per live table (Data Protocol 6.1: ``add`` / ``update`` / ``remove`` by key, ``top`` = the keys that go on top). The
same seed and rate give the same ticks, so tests and demos replay exactly. Every table is bounded (rows past the window are removed by key),
so a long run does not grow.

The live tables a Sutra can name (each a ``data:`` entry with ``table`` and ``live: true``; describe_data lists them as live):

  live_trades        key trade_id   a trade blotter: new trades arrive, then move New -> Booked -> Confirmed
  live_prices        key symbol     FX and rates: last, change, direction, bid and ask
  live_price_ticks   key tick_id    a rolling history of those prices, for a line (the sparkline of a pair)
  live_pnl_desks     key desk       P&L by desk with day change and trade count
  live_pnl_total     key id         the firm's P&L, best and worst desk
  live_limits        key limit_id   limit use that drifts across the 85 percent and 100 percent thresholds
  live_limit_summary key id         how many limits are OK, Warning, Breach and the latest alert in words
  live_alerts        key alert_id   a row for every status change, newest on top
  live_depth         key level      an order book: ten bid and ten ask levels of one instrument
"""
from __future__ import annotations

import asyncio
import random
import threading
import time
from collections import deque
from typing import Any, Callable, Optional

S, N, I = "string", "number", "integer"

TRADE_COLUMNS = [("trade_id", S), ("time", S), ("desk", S), ("product", S), ("counterparty", S), ("side", S), ("notional", N), ("price", N),
                 ("ccy", S), ("status", S), ("filled", N)]
PRICE_COLUMNS = [("symbol", S), ("kind", S), ("last", N), ("change", N), ("change_pct", N), ("direction", S), ("bid", N), ("ask", N), ("updated", S)]
TICK_COLUMNS = [("tick_id", S), ("symbol", S), ("n", I), ("t", S), ("price", N)]
PNL_COLUMNS = [("desk", S), ("asset_class", S), ("pnl", N), ("day_change", N), ("trades", I), ("updated", S)]
PNL_TOTAL_COLUMNS = [("id", S), ("pnl", N), ("day_change", N), ("trades", I), ("best_desk", S), ("worst_desk", S), ("updated", S)]
LIMIT_COLUMNS = [("limit_id", S), ("desk", S), ("name", S), ("used", N), ("limit", N), ("util", N), ("status", S), ("updated", S)]
SUMMARY_COLUMNS = [("id", S), ("ok", I), ("warnings", I), ("breaches", I), ("headline", S), ("tone", S), ("updated", S)]
ALERT_COLUMNS = [("alert_id", S), ("time", S), ("limit_id", S), ("desk", S), ("name", S), ("from_status", S), ("to_status", S), ("util", N), ("severity", S)]
DEPTH_COLUMNS = [("level", S), ("price", N), ("bid_size", N), ("ask_size", N)]

TABLES: dict[str, tuple[list[tuple[str, str]], list[str], str]] = {
    "live_trades": (TRADE_COLUMNS, ["trade_id"], "Live trade blotter: new trades arrive and move through their statuses"),
    "live_prices": (PRICE_COLUMNS, ["symbol"], "Live FX and rates prices with their change and direction"),
    "live_price_ticks": (TICK_COLUMNS, ["tick_id"], "Recent price ticks per symbol (a rolling window), for a line"),
    "live_pnl_desks": (PNL_COLUMNS, ["desk"], "Live P&L by desk"),
    "live_pnl_total": (PNL_TOTAL_COLUMNS, ["id"], "Live firm P&L with the best and worst desk"),
    "live_limits": (LIMIT_COLUMNS, ["limit_id"], "Live limit use and status"),
    "live_limit_summary": (SUMMARY_COLUMNS, ["id"], "Live count of limits by status and the latest alert in words"),
    "live_alerts": (ALERT_COLUMNS, ["alert_id"], "Alerts raised when a limit changes status, newest first"),
    "live_depth": (DEPTH_COLUMNS, ["level"], "Live order book of one instrument: bid and ask sizes by price level"),
}

DESKS = [("Rates", "Rates"), ("FX", "FX"), ("Credit", "Credit"), ("Equities", "Equities"), ("Commodities", "Commodities")]
PRODUCTS = {"Rates": ["IRS", "Gov bond", "Swaption"], "FX": ["FX spot", "FX forward", "FX option"], "Credit": ["CDS", "Corp bond"],
            "Equities": ["Equity swap", "Cash equity"], "Commodities": ["Oil swap", "Gas future"]}
COUNTERPARTIES = ["ACME Bank", "Birch Energy", "Rhine Landesbank", "Cedar Retail", "Delta Funds", "Maple Insurance", "Orion Capital", "Pacific Trust"]
CCY = {"Rates": "USD", "FX": "EUR", "Credit": "USD", "Equities": "USD", "Commodities": "USD"}
# symbol -> (kind, start, decimals, volatility per tick as a fraction)
INSTRUMENTS = {"EURUSD": ("FX", 1.0850, 5, 0.00012), "GBPUSD": ("FX", 1.2680, 5, 0.00014), "USDJPY": ("FX", 151.20, 3, 0.00013),
               "USDCAD": ("FX", 1.3620, 5, 0.00010), "AUDUSD": ("FX", 0.6540, 5, 0.00015), "USDCHF": ("FX", 0.8820, 5, 0.00011),
               "UST 2Y": ("Rates", 4.310, 3, 0.0009), "UST 10Y": ("Rates", 4.215, 3, 0.0008), "Bund 10Y": ("Rates", 2.340, 3, 0.0010),
               "SOFR 3M": ("Rates", 4.870, 3, 0.0004)}
LIMITS = [("L-RT-VAR", "Rates", "Rates VaR", 12_000_000, 0.62), ("L-FX-VAR", "FX", "FX VaR", 8_000_000, 0.70), ("L-CR-VAR", "Credit", "Credit VaR", 9_500_000, 0.78),
          ("L-EQ-VAR", "Equities", "Equities VaR", 7_000_000, 0.55), ("L-CM-VAR", "Commodities", "Commodities VaR", 5_000_000, 0.66),
          ("L-FIRM-PFE", "Firm", "Firm PFE", 40_000_000, 0.72)]
SPARK_POINTS = 60          # ticks kept per symbol for the line
DEPTH_LEVELS = 10
STATUS_FLOW = {"New": "Booked", "Booked": "Confirmed"}
STATUS_AFTER = {"New": 3, "Booked": 5}       # ticks a trade stays in a status before it moves on
DEPTH_SYMBOL = "UST 10Y"


def _status(util: float) -> str:
    return "Breach" if util >= 1.0 else "Warning" if util >= 0.85 else "OK"


class TickGenerator:
    """The deterministic source. ``step()`` returns {table: patch} for one tick; ``snapshot()`` the current rows of every table."""

    def __init__(self, seed: int, per_second: float = 5.0, trades_window: int = 40, alerts_window: int = 30, trade_rate: float = 0.45) -> None:
        self.rng = random.Random(seed)
        self.per_second = max(0.1, float(per_second))
        self.n = 0
        self.trades_window, self.alerts_window, self.trade_rate = int(trades_window), int(alerts_window), float(trade_rate)
        self.trades: dict[str, dict] = {}
        self.trade_born: dict[str, int] = {}
        self.trade_no = 100200
        self.prices = {s: {"symbol": s, "kind": k, "last": p0, "open": p0, "change": 0.0, "change_pct": 0.0, "direction": "Flat",
                           "bid": p0, "ask": p0, "updated": ""} for s, (k, p0, _, _) in INSTRUMENTS.items()}
        self.ticks: deque[dict] = deque()
        self.pnl = {d: {"desk": d, "asset_class": ac, "pnl": 0.0, "day_change": 0.0, "trades": 0, "updated": ""} for d, ac in DESKS}
        self.limits = {lid: {"limit_id": lid, "desk": d, "name": nm, "used": lim * u, "limit": lim, "util": u, "status": _status(u), "updated": ""}
                       for lid, d, nm, lim, u in LIMITS}
        self.alerts: deque[dict] = deque()
        self.alert_no = 0
        self.last_alert = "No limit has changed status yet."
        self.depth_mid = INSTRUMENTS[DEPTH_SYMBOL][1]
        self.depth: dict[str, dict] = {}
        self._depth_rows()
        for _ in range(60):                                   # a warm start: the tables are not empty when the first reader arrives
            self.step()

    # ---- time (from the tick number only, so a run replays) --------------------------------------------------------
    def clock(self, n: Optional[int] = None) -> str:
        sec = 9 * 3600 + 30 * 60 + int(((self.n if n is None else n) / self.per_second))
        return f"{sec // 3600 % 24:02d}:{sec % 3600 // 60:02d}:{sec % 60:02d}"

    # ---- one tick --------------------------------------------------------------------------------------------------
    def step(self) -> dict[str, dict]:
        self.n += 1
        out: dict[str, dict] = {}
        out["live_trades"] = self._trades()
        prices, ticks = self._prices()
        out["live_prices"], out["live_price_ticks"] = prices, ticks
        out["live_pnl_desks"], out["live_pnl_total"] = self._pnl()
        out["live_limits"], out["live_alerts"], out["live_limit_summary"] = self._limits()
        out["live_depth"] = self._depth()
        return out

    def _trades(self) -> dict:
        add, update, remove, top = [], [], [], []
        if self.rng.random() < self.trade_rate:
            desk = self.rng.choice(DESKS)[0]
            self.trade_no += 1
            tid = f"T-{self.trade_no}"
            side = self.rng.choice(["Buy", "Sell"])
            row = {"trade_id": tid, "time": self.clock(), "desk": desk, "product": self.rng.choice(PRODUCTS[desk]),
                   "counterparty": self.rng.choice(COUNTERPARTIES), "side": side, "notional": self.rng.choice([1, 2, 5, 10, 25, 50]) * 1_000_000,
                   "price": round(self.rng.uniform(90, 110), 3), "ccy": CCY[desk], "status": "New", "filled": 0.0}
            self.trades[tid] = row
            self.trade_born[tid] = self.n
            add.append(dict(row))
            top.append(tid)
            self.pnl[desk]["trades"] += 1
        for tid, row in self.trades.items():
            if tid in top:
                continue
            change: dict = {}
            after = STATUS_AFTER.get(row["status"])
            if after and self.n - self.trade_born[tid] >= after:
                self.trade_born[tid] = self.n
                row["status"] = change["status"] = STATUS_FLOW[row["status"]]
            if row["filled"] < 1.0 and (self.n + int(tid[-1])) % 2 == 0:          # the fill climbs until the trade is done: a number that ticks up
                row["filled"] = change["filled"] = round(min(1.0, row["filled"] + self.rng.choice([0.1, 0.2, 0.25])), 2)
            if change:
                update.append({"trade_id": tid, **change})
        while len(self.trades) > self.trades_window:
            old = next(iter(self.trades))
            del self.trades[old], self.trade_born[old]
            remove.append([old])
        return {k: v for k, v in (("add", add), ("update", update), ("remove", remove), ("top", top)) if v}

    def _prices(self) -> tuple[dict, dict]:
        update, add, remove = [], [], []
        stamp = self.clock()
        for s, (kind, _, dec, vol) in INSTRUMENTS.items():
            if self.rng.random() > 0.6:
                continue
            p = self.prices[s]
            last = round(p["last"] * (1 + self.rng.gauss(0, vol)), dec)
            if last == p["last"]:
                continue
            spread = 10 ** -dec * (2 if kind == "FX" else 1)
            p.update(direction="Up" if last > p["last"] else "Down", last=last, change=round(last - p["open"], dec),
                     change_pct=round((last / p["open"] - 1) * 100, 4), bid=round(last - spread, dec), ask=round(last + spread, dec), updated=stamp)
            update.append({k: p[k] for k in ("symbol", "last", "change", "change_pct", "direction", "bid", "ask", "updated")})
            tick = {"tick_id": f"{s}-{self.n:07d}", "symbol": s, "n": self.n, "t": stamp, "price": last}
            self.ticks.append(tick)
            add.append(tick)
        per: dict[str, int] = {}
        for t in self.ticks:
            per[t["symbol"]] = per.get(t["symbol"], 0) + 1
        keep: deque[dict] = deque()
        for t in self.ticks:                                  # the oldest points of a symbol leave once it has more than the window
            if per[t["symbol"]] > SPARK_POINTS:
                per[t["symbol"]] -= 1
                remove.append([t["tick_id"]])
            else:
                keep.append(t)
        self.ticks = keep
        return ({"update": update} if update else {}), {k: v for k, v in (("add", add), ("remove", remove)) if v}

    def _pnl(self) -> tuple[dict, dict]:
        update = []
        stamp = self.clock()
        for d, r in self.pnl.items():
            if self.rng.random() < 0.7:
                move = self.rng.gauss(2_000, 38_000)
                r["pnl"] = round(r["pnl"] + move)
                r["day_change"] = round(move)
                r["updated"] = stamp
                update.append({k: r[k] for k in ("desk", "pnl", "day_change", "trades", "updated")})
        rows = list(self.pnl.values())
        best, worst = max(rows, key=lambda r: r["pnl"]), min(rows, key=lambda r: r["pnl"])
        total = {"id": "firm", "pnl": sum(r["pnl"] for r in rows), "day_change": sum(r["day_change"] for r in rows), "trades": sum(r["trades"] for r in rows),
                 "best_desk": best["desk"], "worst_desk": worst["desk"], "updated": stamp}
        return ({"update": update} if update else {}), {"update": [total]}

    def _limits(self) -> tuple[dict, dict, dict]:
        update, add, remove, top = [], [], [], []
        stamp = self.clock()
        for lid, r in self.limits.items():
            u = r["util"]
            u += (0.74 - u) * 0.015 + self.rng.gauss(0, 0.011)           # a pull to 74 percent, a random walk, and now and then a shock
            if self.rng.random() < 0.012:
                u += self.rng.choice([0.14, 0.22, -0.2])
            u = round(min(max(u, 0.25), 1.25), 4)
            status = _status(u)
            if abs(u - r["util"]) < 1e-9:
                continue
            was = r["status"]
            r.update(util=u, used=round(r["limit"] * u), status=status, updated=stamp)
            update.append({k: r[k] for k in ("limit_id", "used", "util", "status", "updated")})
            if status != was:
                self.alert_no += 1
                aid = f"A-{self.alert_no:05d}"
                up = ["OK", "Warning", "Breach"].index(status) > ["OK", "Warning", "Breach"].index(was)
                alert = {"alert_id": aid, "time": stamp, "limit_id": lid, "desk": r["desk"], "name": r["name"], "from_status": was, "to_status": status,
                         "util": u, "severity": status if up else "Info"}
                self.alerts.appendleft(alert)
                add.append(dict(alert))
                top.append(aid)
                self.last_alert = (f"{r['name']} {'rose to' if up else 'fell to'} {status} at {u * 100:.0f} percent of its limit ({stamp}).")
        while len(self.alerts) > self.alerts_window:
            remove.append([self.alerts.pop()["alert_id"]])
        rows = list(self.limits.values())
        nb, nw = sum(r["status"] == "Breach" for r in rows), sum(r["status"] == "Warning" for r in rows)
        summary = {"id": "all", "ok": len(rows) - nb - nw, "warnings": nw, "breaches": nb, "updated": stamp,
                   "headline": (f"{nb} limit{'s' if nb != 1 else ''} in breach. {self.last_alert}" if nb else
                                f"{nw} limit{'s' if nw != 1 else ''} near the limit. {self.last_alert}" if nw else f"All limits are within their thresholds. {self.last_alert}"),
                   "tone": "bad" if nb else "warn" if nw else "ok"}
        return ({"update": update} if update else {}), {k: v for k, v in (("add", add), ("remove", remove), ("top", top)) if v}, {"update": [summary]}

    def _depth_rows(self) -> list[dict]:
        dec = INSTRUMENTS[DEPTH_SYMBOL][2]
        tick = 0.005
        rows = []
        for i in range(DEPTH_LEVELS):
            bid = round(self.depth_mid - tick * (i + 1), dec)
            ask = round(self.depth_mid + tick * (i + 1), dec)
            rows.append({"level": f"B{i + 1:02d}", "price": bid, "bid_size": self.depth.get(f"B{i + 1:02d}", {}).get("bid_size") or 1_000_000 * (1 + i % 4), "ask_size": None})
            rows.append({"level": f"A{i + 1:02d}", "price": ask, "bid_size": None, "ask_size": self.depth.get(f"A{i + 1:02d}", {}).get("ask_size") or 1_000_000 * (1 + i % 3)})
        self.depth = {r["level"]: r for r in rows}
        return rows

    def _depth(self) -> dict:
        before = {k: dict(v) for k, v in self.depth.items()}
        if self.rng.random() < 0.3:
            self.depth_mid = round(self.depth_mid + self.rng.choice([-0.005, 0.005]), 3)
        self._depth_rows()
        for k, r in self.depth.items():
            if self.rng.random() < 0.5:
                side = "bid_size" if k.startswith("B") else "ask_size"
                r[side] = max(100_000, round((r[side] or 1_000_000) * (1 + self.rng.gauss(0, 0.25)), -4))
        return {"update": [r for k, r in self.depth.items() if r != before.get(k)]}

    # ---- the rows ---------------------------------------------------------------------------------------------------
    def snapshot(self) -> dict[str, list[dict]]:
        rows = list(self.pnl.values())
        best, worst = max(rows, key=lambda r: r["pnl"]), min(rows, key=lambda r: r["pnl"])
        lim = list(self.limits.values())
        nb, nw = sum(r["status"] == "Breach" for r in lim), sum(r["status"] == "Warning" for r in lim)
        return {
            "live_trades": [dict(r) for r in reversed(list(self.trades.values()))],
            "live_prices": [{k: p[k] for k, _ in PRICE_COLUMNS} for p in self.prices.values()],
            "live_price_ticks": [dict(t) for t in self.ticks],
            "live_pnl_desks": [dict(r) for r in self.pnl.values()],
            "live_pnl_total": [{"id": "firm", "pnl": sum(r["pnl"] for r in rows), "day_change": sum(r["day_change"] for r in rows),
                                "trades": sum(r["trades"] for r in rows), "best_desk": best["desk"], "worst_desk": worst["desk"], "updated": self.clock()}],
            "live_limits": [dict(r) for r in lim],
            "live_limit_summary": [{"id": "all", "ok": len(lim) - nb - nw, "warnings": nw, "breaches": nb, "updated": self.clock(),
                                    "headline": (f"{nb} limit{'s' if nb != 1 else ''} in breach. {self.last_alert}" if nb else
                                                 f"{nw} limit{'s' if nw != 1 else ''} near the limit. {self.last_alert}" if nw else
                                                 f"All limits are within their thresholds. {self.last_alert}"),
                                    "tone": "bad" if nb else "warn" if nw else "ok"}],
            "live_alerts": [dict(a) for a in self.alerts],
            "live_depth": [dict(r) for r in self.depth.values()],
        }


def settings(config: dict) -> dict:
    """The ``ticks`` block of config.yaml with its defaults; GENUI_APP_TICKS_PER_SECOND overrides the rate."""
    import os
    t = {"enabled": True, "ticks_per_second": 5, "seed_offset": 31, "trades_window": 40, "alerts_window": 30, **(config.get("ticks") or {})}
    env = os.environ.get("GENUI_APP_TICKS_PER_SECOND")
    if env:
        t["ticks_per_second"] = float(env)
    t["ticks_per_second"] = min(max(float(t["ticks_per_second"]), 0.1), 50.0)
    return t


class Ticker:
    """Calls ``publish(table, patch)`` for each patch of each tick, ``ticks_per_second`` times a second, on a schedule that does not drift.
    ``watched()`` says whether any reader follows a live table: with none, no tick is generated at all (an idle server does no work and a hidden
    tab, whose page closes its stream, costs nothing)."""

    def __init__(self, gen: TickGenerator, publish: Callable[[str, dict], None], watched: Callable[[], bool] = lambda: True) -> None:
        self.gen, self.publish, self.watched = gen, publish, watched
        self.lock = threading.Lock()
        self.count = 0

    def tick(self) -> int:
        """One tick: returns the number of patches published (0 when nobody watches)."""
        if not self.watched():
            return 0
        with self.lock:
            patches = self.gen.step()
        n = 0
        for table, patch in patches.items():
            if patch:
                self.publish(table, patch)
                n += 1
        self.count += 1
        return n

    async def run(self) -> None:
        period = 1.0 / self.gen.per_second
        nxt = time.monotonic()
        while True:
            nxt += period
            await asyncio.sleep(max(0.0, nxt - time.monotonic()))
            if time.monotonic() - nxt > 5 * period:           # far behind (a stalled machine): do not burst to catch up
                nxt = time.monotonic()
            await asyncio.to_thread(self.tick)
