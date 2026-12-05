# Copyright (c) 2026 Ashutosh Sinha. Proprietary. All rights reserved.
"""Browser tests (Playwright) of the ticking examples: ticks arrive, values change, rows are updated in place (not redrawn), flashes and tones show,
an alert appears, a hidden (frozen) tab stops the server's work and resuming restarts it, and nothing grows (heap and DOM nodes).
GENUI_SOAK_SECONDS=600 turns the memory check into a ten-minute soak."""
import os
import re
import time

import pytest

playwright = pytest.importorskip("playwright.sync_api", reason="playwright is not installed")

from test_browser import deep                                           # noqa: E402  (the painted text of the view, shadow roots included)
from test_browser_raw import _ask, _page                                # noqa: E402

QUESTIONS = {
    "blotter": "Show me a live trade blotter with new trades streaming in",
    "prices": "Show live FX and rates prices ticking up and down",
    "pnl": "Show live P&L by desk with the firm total updating",
    "limits": "Alert me when limits cross their thresholds, live",
    "book": "Show the live order book depth for the 10 year Treasury",
}

WALK = """(sel) => { const out = []; const walk = (root) => { for (const n of root.querySelectorAll('*')) { if (n.matches && n.matches(sel)) out.push(n);
  if (n.shadowRoot) walk(n.shadowRoot); } }; walk(document.getElementById('view')); return out.length; }"""


def count(page, selector):
    return page.evaluate(WALK, selector)


def watch_for(page, seconds, probe, every=0.25):
    """Calls ``probe()`` until it is truthy (returns its value) or the time is up (returns the last value)."""
    end, last = time.time() + seconds, None
    while time.time() < end:
        last = probe()
        if last:
            return last
        time.sleep(every)
    return last


def live_info(url, page):
    return page.evaluate("() => fetch('/api/live').then(r => r.json())")


def distinct(page, pattern, seconds):
    seen = set()
    end = time.time() + seconds
    while time.time() < end:
        seen |= set(re.findall(pattern, deep(page)))
        time.sleep(0.3)
    return seen


@pytest.fixture()
def board(served):
    with playwright.sync_playwright() as p:
        browser, page, errors = _page(p, served)
        yield page, errors
        browser.close()


def test_blotter_new_trades_arrive_on_top_and_statuses_flash(board):
    page, errors = board
    _ask(page, QUESTIONS["blotter"])
    first = set(re.findall(r"T-\d{6}", watch_for(page, 20, lambda: deep(page) if "T-1" in deep(page) else "") or ""))
    assert first, "no trades painted"
    flashed = []
    later = set()
    end = time.time() + 20
    while time.time() < end and not (len(later - first) >= 3 and flashed):
        text = deep(page)
        later |= set(re.findall(r"T-\d{6}", text))
        if count(page, ".dg-flash-up, .dg-flash-down, [class*=dg-flash]"):
            flashed.append(1)
        time.sleep(0.2)
    assert len(later - first) >= 3, f"fewer than three new trades arrived: {sorted(later - first)}"
    assert flashed, "no cell flashed when a status changed"
    ids = re.findall(r"T-\d{6}", deep(page))                      # newest first: the numbers fall down the list
    assert ids and ids[0] == max(ids), f"the newest trade is not on top: {ids[:6]}"
    assert not errors, errors


def test_prices_tick_in_place_with_tones_and_the_selected_symbol_line(board):
    page, errors = board
    _ask(page, QUESTIONS["prices"])
    watch_for(page, 20, lambda: "EURUSD" in deep(page))
    page.evaluate("""() => { const walk = (root) => { for (const n of root.querySelectorAll('*')) { if (n.children.length === 0 && n.textContent.trim() === 'EURUSD') { n.__keep = 1; return true; }
        if (n.shadowRoot && walk(n.shadowRoot)) return true; } return false; }; walk(document.getElementById('view')); }""")
    snaps = {deep(page)}
    end = time.time() + 12
    while time.time() < end and len(snaps) < 8:
        snaps.add(deep(page))
        time.sleep(0.3)
    assert len(snaps) >= 5, f"the painted prices changed only {len(snaps)} times in 12 s"
    kept = page.evaluate("""() => { const walk = (root) => { for (const n of root.querySelectorAll('*')) { if (n.__keep) return true; if (n.shadowRoot && walk(n.shadowRoot)) return true; } return false; };
        return walk(document.getElementById('view')); }""")
    assert kept, "the EURUSD row was redrawn (a new element), not updated in place"
    assert watch_for(page, 10, lambda: count(page, "[class*=dg-flash]")), "no price flashed"
    assert count(page, "[class*=dv-t-pos], [class*=dv-t-neg]") > 0, "the change is not toned up or down"
    assert count(page, "svg path, canvas") > 0, "no line for the selected symbol"
    assert not errors, errors


def test_pnl_total_and_desks_update(board):
    page, errors = board
    _ask(page, QUESTIONS["pnl"])
    snaps = {deep(page)}
    end = time.time() + 12
    while time.time() < end and len(snaps) < 6:
        snaps.add(deep(page))
        time.sleep(0.3)
    text = deep(page)
    assert len(snaps) >= 4 and "Firm P&L" in text and "Rates" in text and "Trades booked" in text, text[:400]
    assert not errors, errors


def test_limit_alerts_appear_and_the_banner_follows(board):
    page, errors = board
    _ask(page, QUESTIONS["limits"])
    watch_for(page, 20, lambda: "Share used" in deep(page))
    start = set(re.findall(r"A-\d{5}", deep(page))) | set(re.findall(r"\b(?:rose|fell)\b", deep(page)))
    states, seen_alert = set(), False
    end = time.time() + 40
    while time.time() < end and not (seen_alert and len(states) >= 2):
        t = deep(page)
        states |= set(re.findall(r"\b(Breach|Warning|OK)\b", t))
        seen_alert = seen_alert or ("limit in breach" in t or "near the limit" in t or "within their thresholds" in t) and ("Limit" in t)
        time.sleep(0.3)
    assert seen_alert and {"OK"} & states and states & {"Warning", "Breach"}, (states, deep(page)[:500])
    rows = watch_for(page, 40, lambda: count(page, "[class*=dv-t-warn], [class*=dv-t-bad]"))
    assert rows, "no status chip in a warning or breach tone"
    assert not errors, errors


def test_order_book_ticks(board):
    page, errors = board
    _ask(page, QUESTIONS["book"])
    watch_for(page, 20, lambda: "Best bid" in deep(page))
    snaps = {deep(page)}
    end = time.time() + 12
    while time.time() < end and len(snaps) < 5:
        snaps.add(deep(page))
        time.sleep(0.3)
    assert len(snaps) >= 3 and "Spread" in deep(page)
    assert not errors, errors


def test_a_hidden_tab_stops_the_servers_ticking_and_showing_it_restarts_it(served, client):
    HIDE = """(hidden) => { Object.defineProperty(document, 'hidden', { configurable: true, get: () => hidden });
        Object.defineProperty(document, 'visibilityState', { configurable: true, get: () => (hidden ? 'hidden' : 'visible') });
        document.dispatchEvent(new Event('visibilitychange')); }"""
    with playwright.sync_playwright() as p:
        browser, page, errors = _page(p, served)
        _ask(page, QUESTIONS["prices"])
        watch_for(page, 20, lambda: "EURUSD" in deep(page))
        read = lambda: client.get("/api/live").json()                           # the server's counter, read outside the page   # noqa: E731
        a = read()
        time.sleep(2)
        b = read()
        assert b["ticks"] > a["ticks"] + 3 and b["readers"] >= 1, (a, b)
        page.evaluate(HIDE, True)                                              # the tab is put away
        c = watch_for(page, 10, lambda: (lambda x: x if x["readers"] == 0 else None)(read()))
        assert c is not None, f"the server still has readers for a hidden tab: {read()}"
        time.sleep(3)
        d = read()
        assert d["ticks"] - c["ticks"] <= 1, f"the server kept ticking for a hidden tab: {c} {d}"
        page.evaluate(HIDE, False)                                             # shown again
        e = watch_for(page, 20, lambda: (lambda x: x if x["ticks"] > d["ticks"] + 5 and x["readers"] >= 1 else None)(read()))
        assert e, f"ticking did not resume: {read()}"
        assert len({deep(page) for _ in range(6) if not time.sleep(0.4)}) >= 3, "the painted prices do not move after the tab is shown"
        assert not errors, errors
        browser.close()


def _heap(cdp):
    cdp.send("HeapProfiler.collectGarbage")
    return {m["name"]: m["value"] for m in cdp.send("Performance.getMetrics")["metrics"]}


@pytest.mark.parametrize("which", ["blotter", "limits"])
def test_nothing_grows_while_ticking(served, which):
    soak = int(os.environ.get("GENUI_SOAK_SECONDS", "40"))
    with playwright.sync_playwright() as p:
        browser, page, errors = _page(p, served)
        cdp = page.context.new_cdp_session(page)
        cdp.send("Performance.enable")
        _ask(page, QUESTIONS[which])
        time.sleep(20)                                                        # the windows fill
        h0, t0 = _heap(cdp), page.evaluate("() => document.getElementsByTagName('*').length")
        time.sleep(soak)
        h1, t1 = _heap(cdp), page.evaluate("() => document.getElementsByTagName('*').length")
        grown = h1["JSHeapUsedSize"] - h0["JSHeapUsedSize"]
        assert grown < 4_000_000 + soak * 20_000, f"the page heap grew {grown} bytes in {soak} s"
        assert h1["Nodes"] <= h0["Nodes"] * 1.15 + 200 and t1 <= t0 * 1.15 + 50, (h0["Nodes"], h1["Nodes"], t0, t1)
        browser.close()
    assert not errors, errors
