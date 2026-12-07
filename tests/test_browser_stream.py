# Copyright (c) 2026 Ashutosh Sinha. Proprietary. All rights reserved.
"""Browser tests (Playwright) of the screen stream (Elements 3.7.0, G02; Rachana 1.6.0 framed streaming): while a deliberately slow mock agent writes the
screen with begin_ui, add_panel and end_ui, the places of the panels are reserved (a skeleton, busy mark); then each panel is drawn in its place as
its frame arrives (before the answer is done), `done` clears the busy mark and the settled screen takes the stage's place; a failed
question says why in words (role alert) in the place of the stream; links of a streamed panel are the settled screen's; there are no console errors, no CSP
violation and, with the Trusted Types report header, no Trusted Types violation (_page turns every securitypolicyviolation into an error).
Run through $DRISHTI_HEAVY."""
import time

import pytest

playwright = pytest.importorskip("playwright.sync_api", reason="playwright is not installed")

from test_browser_raw import _page                                          # noqa: E402

Q = "Show my trades with their counterparty and mark to market"


def until(page, js, timeout=60):
    end = time.time() + timeout
    while time.time() < end:
        v = page.evaluate(js)
        if v:
            return v
        time.sleep(0.05)
    raise AssertionError(f"timed out: {js[:100]}")


DEEP = """() => { window.__deep = (root, sel) => { const out = []; const walk = (n) => { if (n.nodeType === 1 && n.matches && n.matches(sel)) out.push(n);
  if (n.shadowRoot) walk(n.shadowRoot); for (const c of (n.children || n.childNodes || [])) walk(c); }; walk(root); return out; }; }"""      # the painter draws in a shadow root


def deep_page(p, served):
    browser, page, errors = _page(p, served)
    page.evaluate(DEEP)
    return browser, page, errors


@pytest.fixture()
def slow(monkeypatch):
    from app import planner
    monkeypatch.setattr(planner, "STEP_DELAY", 0.25)


def test_places_are_reserved_while_the_agent_works_then_the_panels_take_them(served, slow, framed):
    with playwright.sync_playwright() as p:
        browser, page, errors = deep_page(p, served)
        page.fill("#q", Q)
        page.click("#ask-btn")
        until(page, "() => window.__deep(document.getElementById('stage'), '.dv-skeleton').length >= 1")
        assert page.is_visible("#busy"), "the places came only when the answer was done"
        assert page.get_attribute("#stage .dv-stream", "aria-busy") == "true"
        assert page.evaluate("() => document.getElementById('view').classList.contains('settling')"), "the settled screen showed before the stream was done"
        assert page.evaluate("() => [...window.__deep(document.getElementById('stage'), '.dv-skeleton')].every((e) => e.getAttribute('aria-hidden') === 'true' && parseFloat(e.style.minHeight) > 0)")
        until(page, "() => window.__deep(document.getElementById('stage'), '[data-panel]').length >= 1")
        assert page.is_visible("#busy"), "the first panel was drawn only when the answer was done"
        page.wait_for_selector("#busy", state="hidden", timeout=90000)
        until(page, "() => !document.getElementById('view').classList.contains('settling') && document.getElementById('stage').hidden")      # done, then the settled screen
        assert page.evaluate("() => window.__deep(document.getElementById('stage'), '.dv-skeleton').length") == 0
        assert page.evaluate("() => window.__deep(document.getElementById('view'), '[data-panel]').length") >= 1
        assert not errors, errors
        browser.close()


def test_a_failed_question_says_why_in_the_place_of_the_stream(served, monkeypatch):
    from app import agent
    monkeypatch.setattr(agent, "ask", lambda *a, **k: {"ok": False, "error": "the Sutra did not pass the check", "trace": [], "sutra": ""})
    with playwright.sync_playwright() as p:
        browser, page, errors = deep_page(p, served)
        page.fill("#q", Q)
        page.click("#ask-btn")
        page.wait_for_selector("#busy", state="hidden", timeout=60000)
        until(page, "() => window.__deep(document.getElementById('stage'), '.dv-stream-error').length > 0")
        err = page.locator("#stage .dv-stream-error")        # a locator pierces the shadow root
        assert err.get_attribute("role") == "alert" and "did not pass the check" in err.text_content()
        assert page.evaluate("() => (window.__deep(document.getElementById('stage'), '.dv-stream')[0] || document.body).getAttribute('aria-busy')") is None      # done
        assert not errors, errors
        browser.close()


def test_the_grids_draw_rows_on_the_default_row_model(served, framed):
    with playwright.sync_playwright() as p:
        browser, page, errors = deep_page(p, served)
        page.fill("#q", "Monitor intraday P&L and limits live")
        page.click("#ask-btn")
        page.wait_for_selector("#busy", state="hidden", timeout=90000)
        until(page, "() => !document.getElementById('view').classList.contains('settling')")
        until(page, "() => window.__deep(document.getElementById('view'), '[role=row], tr').length > 3")
        assert not errors, errors
        browser.close()
