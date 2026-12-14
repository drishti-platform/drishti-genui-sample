# Copyright (c) 2026 Ashutosh Sinha. Proprietary. All rights reserved.
"""Every chart panel of the example prompts that draw charts paints within 5 s of the board being published: a chart host is laid out (it has a height), its
drawing has the size of its box, and its series hold data. A chart drawn into a box that measured 0 high (the painter's style sheet had not arrived yet)
stayed empty for ever (the line chart of "Show VaR history for the last 250 days"); the page now fits its charts when their boxes change size
(static/chart-fit.js). Only prompts whose board holds an engine chart are here: "How did each desk do today?" draws its desks as plain ranked bars (the
hbar kind is HTML), so it has no chart to wait for."""
import time

import pytest

from test_browser import ask

playwright = pytest.importorskip("playwright.sync_api", reason="playwright is not installed")

PROMPTS = [
    "Show VaR history for the last 250 days",
    "How is the VaR model performing? Show backtesting and stress",
    "Give me a VaR dashboard I can filter by entity, desk, book, asset class and date",
    "Explore counterparty exposure by rating, sector and country",
    "Why did the Rates desk VaR jump yesterday?",
]

# every chart the painter drew, in the page and in the shadow roots: the box, the engine's drawing, and what the series hold
CHARTS = """(() => { const out = []; const walk = (root) => { for (const e of root.querySelectorAll('*')) {
  if (e.hasAttribute && e.hasAttribute('_echarts_instance_')) {
    const inst = window.echarts && window.echarts.getInstanceByDom(e), o = inst && inst.getOption(), c = e.querySelector('canvas, svg'), b = e.getBoundingClientRect(), d = c ? c.getBoundingClientRect() : null;
    const n = o && o.series ? o.series.reduce((s, x) => s + ((x.data && x.data.length) || (x.links && x.links.length) || 0), 0) : 0;
    out.push({ cls: String(e.className).slice(0, 40), box: Math.round(b.height), drawn: d ? Math.round(d.height) : 0, points: n }); }
  if (e.shadowRoot) walk(e.shadowRoot); } }; walk(document); return out; })()"""


def charts(page):
    return page.evaluate(CHARTS)


def painted(rows):
    """Every chart is laid out, its drawing fills its box, and it holds data."""
    return bool(rows) and all(r["box"] > 0 and r["drawn"] > 0 and r["drawn"] >= r["box"] - 2 and r["points"] > 0 for r in rows)


@pytest.fixture(scope="module")
def signed_in(served):
    with playwright.sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1400, "height": 1000})
        page.goto(served)
        page.fill("#lu", "admin")
        page.fill("#lp", "admin123")
        page.click("[data-sign-in]")
        page.wait_for_selector("#ladder .card", timeout=15000)
        yield page
        browser.close()


@pytest.mark.parametrize("prompt", PROMPTS)
def test_every_chart_panel_paints_within_5_seconds(signed_in, prompt):
    page = signed_in
    ask(page, prompt)                                           # the board is published and shown
    end, rows = time.time() + 5, []
    while time.time() < end:
        rows = charts(page)
        if painted(rows):
            break
        time.sleep(0.1)
    assert painted(rows), f"charts not painted 5 s after the board was published: {rows}"
