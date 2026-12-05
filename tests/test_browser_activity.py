# Copyright (c) 2026 Ashutosh Sinha. Proprietary. All rights reserved.
"""Browser tests (Playwright) of the agent-activity sidebar: steps appear before the board is done (a deliberately slow mock agent), the newest scrolls
into view and "Jump to latest" brings it back after the reader scrolled up, entries collapse and expand, secrets are masked, and on a phone the list
is a drawer; in more than one theme."""
import time

import pytest

playwright = pytest.importorskip("playwright.sync_api", reason="playwright is not installed")

from test_browser_raw import _page                                          # noqa: E402

LIVE_Q = "Monitor intraday P&L and limits live"
RUNNING = "() => document.querySelectorAll('#activity [data-activity-list] [data-state=running]').length"
ENTRIES = "() => document.querySelectorAll('#activity [data-activity-list] .act-entry').length"
AT_BOTTOM = "() => { const l = document.querySelector('[data-activity-list]'); return l.scrollHeight - l.scrollTop - l.clientHeight < 30; }"


def until(page, js, timeout=30):
    end = time.time() + timeout
    while time.time() < end:
        v = page.evaluate(js)
        if v:
            return v
        time.sleep(0.1)
    raise AssertionError(f"timed out: {js[:100]}")


def start(page, q=LIVE_Q):
    page.fill("#q", q)
    page.click("#ask-btn")


@pytest.fixture()
def slow(monkeypatch):
    from app import planner
    monkeypatch.setattr(planner, "STEP_DELAY", 0.35)


def test_steps_appear_before_the_answer_is_done(served, slow):
    with playwright.sync_playwright() as p:
        browser, page, errors = _page(p, served)
        start(page)
        until(page, "() => document.querySelectorAll('#activity .act-tool').length >= 2")
        assert page.is_visible("#busy"), "the answer was already done when the first steps showed"       # the steps came first
        assert page.evaluate(RUNNING) >= 1 and page.is_visible("#activity")
        first = page.locator("#activity .act-tool").first
        assert first.get_attribute("data-tool") == "describe_data"
        page.wait_for_selector("#busy", state="hidden", timeout=90000)
        until(page, "() => !!document.querySelector('#activity .act-final')")
        assert page.evaluate(RUNNING) == 0
        marks = page.evaluate("() => [...document.querySelectorAll('#activity .act-tool')].every(d => d.dataset.state === 'ok')")
        assert marks and "Done" in page.inner_text("#activity .act-final")
        assert not errors, errors
        browser.close()


def test_the_newest_scrolls_into_view_and_jump_to_latest_brings_it_back(served, slow):
    with playwright.sync_playwright() as p:
        browser, page, errors = _page(p, served)
        page.set_viewport_size({"width": 1400, "height": 520})
        start(page)
        until(page, "() => document.querySelectorAll('#activity .act-entry').length >= 12")
        assert page.evaluate(AT_BOTTOM), "the newest entry is not in view"
        page.evaluate("() => { document.querySelector('[data-activity-list]').scrollTop = 0; }")             # the reader scrolls up
        n = page.evaluate(ENTRIES)
        until(page, f"() => document.querySelectorAll('#activity .act-entry').length > {n + 1}")
        assert not page.evaluate(AT_BOTTOM) and page.is_visible("[data-activity-jump]"), "the list jumped under the reader"
        assert "new" in page.inner_text("[data-activity-jump]")
        page.click("[data-activity-jump]")
        assert page.evaluate(AT_BOTTOM) and not page.is_visible("[data-activity-jump]")
        page.wait_for_selector("#busy", state="hidden", timeout=90000)
        assert not errors, errors
        browser.close()


def test_entries_collapse_and_expand_to_their_details(served):
    with playwright.sync_playwright() as p:
        browser, page, errors = _page(p, served)
        start(page, "What's the firm's 1-day 99% VaR today?")
        page.wait_for_selector("#busy", state="hidden", timeout=90000)
        until(page, "() => !!document.querySelector('#activity .act-final')")
        d = page.locator("#activity .act-tool").first
        assert d.get_attribute("open") is None and "ms" in d.inner_text()
        d.locator("summary").click()
        assert d.get_attribute("open") is not None
        text = d.inner_text()
        assert "Arguments" in text and "Result (excerpt)" in text and "Time" in text
        d.locator("summary").click()
        assert d.get_attribute("open") is None
        checks = page.locator("#activity .act-tool[data-tool=check_sutra]").first
        assert "ok" in (checks.get_attribute("data-state") or "")
        assert not errors, errors
        browser.close()


def test_secrets_are_masked_in_the_sidebar(served, monkeypatch):
    from app import activity, redact
    redact.remember("sk-browser-secret-9999")
    monkeypatch.setattr(activity, "args_line", lambda tool, args: "key sk-browser-secret-9999")
    with playwright.sync_playwright() as p:
        browser, page, errors = _page(p, served)
        start(page, "What's the firm's 1-day 99% VaR today?")
        page.wait_for_selector("#busy", state="hidden", timeout=90000)
        until(page, "() => !!document.querySelector('#activity .act-final')")
        text = page.inner_text("#activity") + page.evaluate("() => document.querySelector('#activity').textContent")
        assert "sk-browser-secret-9999" not in text and "***" in text
        browser.close()
    redact.forget_all()


@pytest.mark.parametrize("theme", ["terminal", "light"])
def test_the_sidebar_follows_the_theme(served, theme):
    with playwright.sync_playwright() as p:
        browser, page, errors = _page(p, served)
        page.evaluate("t => { document.documentElement.dataset.theme = t; }", theme)
        start(page, "What's the firm's 1-day 99% VaR today?")
        page.wait_for_selector("#busy", state="hidden", timeout=90000)
        until(page, "() => !!document.querySelector('#activity .act-final')")
        bg, fg = page.evaluate("() => { const s = getComputedStyle(document.getElementById('activity')); return [s.backgroundColor, s.color]; }")
        assert bg not in ("rgba(0, 0, 0, 0)", "transparent") and bg != fg
        browser.close()


def test_on_a_phone_the_list_is_a_drawer(served, slow):
    with playwright.sync_playwright() as p:
        browser, page, errors = _page(p, served)
        page.set_viewport_size({"width": 390, "height": 800})
        start(page, "What's the firm's 1-day 99% VaR today?")
        until(page, "() => document.querySelectorAll('#activity .act-entry').length >= 2")
        box = page.locator("#activity").bounding_box()
        assert box["width"] <= 390 and abs((box["y"] + box["height"]) - 800) < 2 and box["height"] < 800 * 0.7, box       # a drawer at the bottom, not the whole screen
        assert page.evaluate("() => document.scrollingElement.scrollWidth <= window.innerWidth + 1"), "the page scrolls sideways"
        page.wait_for_selector("#busy", state="hidden", timeout=90000)
        page.click("[data-activity-close]")
        assert not page.is_visible("#activity") and page.is_visible("#activity-toggle")
        page.click("#activity-toggle")
        assert page.is_visible("#activity")
        assert page.evaluate("() => document.getElementById('activity-toggle').getAttribute('aria-expanded')") == "true"
        assert not errors, errors
        browser.close()
