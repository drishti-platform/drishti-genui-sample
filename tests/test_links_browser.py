# Copyright (c) 2026 Ashutosh Sinha. Proprietary. All rights reserved.
"""Entity links in a real browser: a trade id on the trades and the limit-breach answers is a link that opens the detail page; with
drishti.data_protocol pointed at a fake Drishti, the same cell points at the address the fake's own link map gives."""
import re
import time

import pytest

playwright = pytest.importorskip("playwright.sync_api", reason="playwright is not installed")

from test_browser import _login, ask, wait_for_text            # noqa: E402
from test_links import drishti_set, FakeDrishti                # noqa: E402,F401

ANCHORS = """(() => { const out = []; const walk = (root) => { for (const n of root.querySelectorAll('*')) { if (n.tagName === 'A' && n.getAttribute('href')) out.push({text: n.textContent.trim(), href: n.href, target: n.target || ''});
  if (n.shadowRoot) walk(n.shadowRoot); } };
  const v = document.getElementById('view'); if (v.shadowRoot) walk(v.shadowRoot); walk(v); return out; })()"""


def anchors(page, pattern, timeout=25):
    end = time.time() + timeout
    got = []
    while time.time() < end:
        got = [a for a in page.evaluate(ANCHORS) if re.search(pattern, a["text"])]
        if got:
            return got
        time.sleep(0.4)
    raise AssertionError(f"no link with text matching {pattern!r}")


def _session(served):
    p = playwright.sync_playwright().start()
    browser = p.chromium.launch()
    page = browser.new_page(viewport={"width": 1400, "height": 1000})
    errors = []
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
    page.on("pageerror", lambda e: errors.append(str(e)))
    _login(page, served)
    return p, browser, page, errors


def test_a_trade_id_is_a_link_to_the_detail_page(served):
    p, browser, page, errors = _session(served)
    try:
        ask(page, "Show me the trades and positions with search and sort")
        wait_for_text(page, r"T10\d{5}")
        link = anchors(page, r"^T10\d{5}$")[0]
        assert link["href"] == f"{served}/e/trade/{link['text']}"
        page.goto(link["href"])
        assert page.inner_text("#entity-title") == f"Trade {link['text']}"
        assert "Notional" in page.inner_text(".entity-fields")
        page.goto(served)
        page.wait_for_selector("#ladder .card", timeout=15000)
        ask(page, "Which limits are breached? Let me drill down and act on them")
        wait_for_text(page, r"Limit")
        limit = anchors(page, r"^Rates")                                  # a limit's name links through its id column (ref.id), not through its text
        assert any(a["href"].startswith(f"{served}/e/limit/") for a in limit), limit
    finally:
        browser.close()
        p.stop()
    assert not errors, errors


def test_with_drishti_configured_the_link_points_at_its_address(served, drishti_set):
    fake = drishti_set()
    p, browser, page, errors = _session(served)
    try:
        ask(page, "Show me the trades and positions with search and sort")
        wait_for_text(page, r"T10\d{5}")
        trade = anchors(page, r"^T10\d{5}$")[0]
        assert trade["href"] == f"{fake.origin}/dr/trade/{trade['text']}"          # Drishti's address, filled from ITS map
        cpty = anchors(page, r"^[A-Z][a-z]+ [A-Z]")                                   # a counterparty name
        assert any(a["href"].startswith(f"{fake.origin}/dr/counterparty/") for a in cpty)
        desk = [a for a in page.evaluate(ANCHORS) if a["href"].startswith(f"{served}/e/desk/")]
        assert desk, "a kind the fake Drishti has no page for stays on the sample's own page"
    finally:
        browser.close()
        p.stop()
    assert not errors, errors


def test_links_kinds_entry_wins_over_drishti_and_the_sample_page(served, drishti_set):
    from app.config import CONFIG, check_link_kinds
    fake = drishti_set()
    old = dict(CONFIG["links"])
    CONFIG["links"] = {**old, "kinds": check_link_kinds({"trade": "https://trading.example.com/deal/{id}"})}
    p, browser, page, errors = _session(served)
    try:
        ask(page, "Show me the trades and positions with search and sort")
        wait_for_text(page, r"T10\d{5}")
        trade = anchors(page, r"^T10\d{5}$")[0]
        assert trade["href"] == f"https://trading.example.com/deal/{trade['text']}"      # the entry, not Drishti's map and not the sample page
        assert any(a["href"].startswith(f"{fake.origin}/dr/counterparty/") for a in anchors(page, r"^[A-Z][a-z]+ [A-Z]"))   # other kinds: Drishti's map
    finally:
        CONFIG["links"] = old
        browser.close()
        p.stop()
