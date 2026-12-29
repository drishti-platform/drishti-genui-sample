# Copyright (c) 2026 Ashutosh Sinha. Proprietary. All rights reserved.
"""One browser test (Playwright): open the app, ask three questions, check the panels paint, the dropdown re-answers from the backend,
the page itself compiled for check_sutra (compiler.server = browser), and there are no console errors and no CSP violations."""
import re
import time

import pytest

from app.level import LATEST

playwright = pytest.importorskip("playwright.sync_api", reason="playwright is not installed")

DEEP_TEXT = """(() => { const out = []; const walk = (root) => { for (const n of root.childNodes) {
  if (n.nodeType === 3) { const t = n.textContent.trim(); if (t) out.push(t); }
  else if (n.nodeType === 1) { if (n.tagName === 'STYLE' || n.tagName === 'SCRIPT') continue; if (n.shadowRoot) walk(n.shadowRoot); walk(n); } } };
  const v = document.getElementById('view'); walk(v); return out.join(' | '); })()"""


def deep(page):
    return page.evaluate(DEEP_TEXT)


def wait_for_text(page, pattern, timeout=25):
    end = time.time() + timeout
    text = ""
    while time.time() < end:
        text = deep(page)
        if re.search(pattern, text):
            return text
        time.sleep(0.4)
    raise AssertionError(f"no text matching {pattern!r} in the painted answer: {text[:600]}")


def ask(page, question):
    page.fill("#q", question)
    page.click("#ask-btn")
    page.wait_for_selector("#busy", state="hidden", timeout=60000)
    page.wait_for_selector("#result:not([hidden])")


def test_ask_three_questions_and_the_panels_paint(served):
    from conftest import HAVE_NODE  # noqa: F401
    errors, csp = [], []
    with playwright.sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1400, "height": 1000})
        page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.add_init_script("document.addEventListener('securitypolicyviolation', e => console.error('CSP ' + e.violatedDirective + ' ' + e.blockedURI + ' ' + e.sourceFile + ':' + e.lineNumber + ' ' + (e.sample || '')));")
        page.goto(served)
        assert "/login" in page.url                                              # the app opens on the sign-in page
        page.fill("#lu", "admin")
        page.fill("#lp", "admin123")
        page.click("[data-sign-in]")
        page.wait_for_selector("#ladder .card", timeout=15000)
        assert page.locator("#ladder .card").count() >= 10
        assert "compiler: browser" in page.inner_text("#compiler-chip")          # the mode the server runs in is shown
        page.wait_for_function("document.getElementById('compiler-chip').textContent.length > 0")

        ask(page, "What's the firm's 1-day 99% VaR today?")                     # level 1: one number
        text = wait_for_text(page, r"\d{2},\d{3},\d{3}")
        assert "VaR 99%" in text
        assert page.inner_text("#r-level").startswith("Level 1")

        ask(page, "Give me a VaR dashboard I can filter by entity, desk, book, asset class and date")   # level 5: dropdown filters
        text = wait_for_text(page, r"VaR against limit by desk")
        assert "Legal entity" in text and "Business date" in text and "Limit utilisation by book" in text
        page.locator("[role=combobox][aria-label='Desk']").click()
        page.locator("[role=option]", has_text="Rates").first.click()
        filtered = wait_for_text(page, r"Rates", timeout=25)
        end = time.time() + 20
        while time.time() < end and "FX" in deep(page).split("VaR against limit by desk")[-1][:300]:
            time.sleep(0.4)                                                    # the backend answers the filter: the other desks are gone
        assert "FX" not in deep(page).split("VaR against limit by desk")[-1][:300]

        ask(page, "Why did the Rates desk VaR jump yesterday?")                  # level 10: a full page (1.4 kinds)
        text = wait_for_text(page, r"Biggest contributors to VaR")
        assert "Scenario P&L" in text and "Risk-factor sensitivities" in text and "Trades booked and events" in text

        page.click("#tab-sutra")
        assert page.inner_text("#sutra-src").startswith("rachana: " + LATEST)                 # the newest level of the vendored Rachana (app/level.py)
        page.click("#tab-trace")
        trace = page.inner_text("#trace")
        assert "describe_data" in trace and "search_fragments" in trace and "check_sutra" in trace and "publish_ui" in trace
        assert "the page compiled on the vendored Rachana bundle" in trace         # compiler.server = browser: the verdict came from this page
        browser.close()
    assert not errors, errors


from app.web import THEMES as _LIST  # noqa: E402  (the one list of themes, from the vendored Elements)
THEMES = [i for i, _ in _LIST]
from app.config import THEME_LIST as _THEME_FILE  # noqa: E402
import json as _json  # noqa: E402
SCHEME = {t["id"]: t["scheme"] for t in _json.loads(_THEME_FILE.read_text(encoding="utf-8"))["themes"]}   # light or dark, from the one list
PAINTED_BG = """(() => { const v = document.getElementById('view'); const out = []; const walk = (root) => { for (const n of root.querySelectorAll('*')) {
  const c = getComputedStyle(n).backgroundColor; if (c && c !== 'rgba(0, 0, 0, 0)' && c !== 'transparent') out.push(c); if (n.shadowRoot) walk(n.shadowRoot); } };
  if (v.shadowRoot) walk(v.shadowRoot); walk(v); return out.slice(0, 40).join(';'); })()"""


def _login(page, base):
    page.goto(base)
    page.fill("#lu", "admin")
    page.fill("#lp", "admin123")
    page.click("[data-sign-in]")
    page.wait_for_selector("#ladder .card", timeout=15000)


def _bg(page, sel):
    return page.evaluate("(s) => getComputedStyle(document.querySelector(s)).backgroundColor", sel)


def test_drishti_chrome_and_every_theme(served):
    errors = []
    with playwright.sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1500, "height": 950})
        page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.add_init_script("document.addEventListener('securitypolicyviolation', e => console.error('CSP ' + e.violatedDirective + ' ' + e.blockedURI + ' ' + e.sourceFile + ':' + e.lineNumber + ' ' + (e.sample || '')));")
        _login(page, served)
        # the chrome: top bar with brand, menus, business date chip, user menu; the footer; the theme menu
        for sel in (".tbar .tbar-brand .brand-mark", ".tbar-name", ".tbar-menus .tbar-menu-btn", ".tbar .asof #asof", ".tbar .user .uname", "footer.site-footer .sf-fine", ".tbar-tools .theme-btn"):
            assert page.locator(sel).count() >= 1, sel
        assert page.inner_text(".tbar-name").strip().lower() == "drishti genui sample"
        assert "2026-12-03" in page.inner_text("#asof")
        page.click(".tbar .user")
        assert page.locator(".user-menu [data-sign-out]").is_visible()
        page.keyboard.press("Escape")
        page.click(".tbar-tools .theme-btn")
        assert [b.get_attribute("data-theme-choice") for b in page.locator("[data-theme-choice]").all()] == THEMES
        assert [b.inner_text().strip() for b in page.locator("[data-theme-choice]").all()][:3] == ["Terminal", "Parchment", "Blue"]
        page.keyboard.press("Escape")
        # the start page in every theme: attribute, the page's own background and a card's background change with it
        seen_body, seen_card = {}, {}
        for t in THEMES:
            page.click(".tbar-tools .theme-btn")
            page.click(f"[data-theme-choice='{t}']")
            assert page.get_attribute("html", "data-theme") == t
            assert page.evaluate("localStorage.getItem('drishti.theme')") == t
            seen_body[t], seen_card[t] = _bg(page, "body"), _bg(page, ".card-btn")
            assert page.evaluate("getComputedStyle(document.documentElement).getPropertyValue('--d-surface').trim()") != ""
            assert page.evaluate("document.documentElement.getAttribute('data-bs-theme')") == SCHEME[t]
        assert seen_card["light"] != seen_card["terminal"] and seen_card["blue"] != seen_card["terminal"] and len(set(seen_card.values())) >= 6, seen_card
        # remembered per browser: a reload keeps the last choice, before first paint
        page.reload()
        page.wait_for_selector("#ladder .card")
        assert page.get_attribute("html", "data-theme") == THEMES[-1]
        # two dashboards: the painted panels (Elements) follow the theme as well
        for question in ("Give me a VaR dashboard I can filter by entity, desk, book, asset class and date", "Explore counterparty exposure by rating, sector and country"):
            page.fill("#q", question)
            page.click("#ask-btn")
            page.wait_for_selector("#busy", state="hidden", timeout=60000)
            page.wait_for_selector("#result:not([hidden])")
            wait_for_text(page, r"\d")
            painted = {}
            for t in THEMES:
                page.click(".tbar-tools .theme-btn")
                page.click(f"[data-theme-choice='{t}']")
                page.wait_for_timeout(250)
                painted[t] = page.evaluate(PAINTED_BG)
                assert painted[t], (question, t)
            assert painted["light"] != painted["terminal"] and len(set(painted.values())) >= 6, question
        # sign out from the user menu
        page.click(".tbar .user")
        page.click("[data-sign-out]")
        page.wait_for_url("**/login")
        browser.close()
    assert not errors, errors


def test_sign_in_page_in_every_theme(served):
    with playwright.sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page()
        page.goto(served)
        assert page.locator(".nav-public .brand").count() == 1 and page.locator("footer.site-footer").count() == 1
        assert "Demo credential" in page.inner_text(".login-box")
        seen = set()
        for t in THEMES:
            page.click(".nav-public .theme-btn")
            page.click(f"[data-theme-choice='{t}']")
            seen.add(_bg(page, ".login-box"))
        assert len(seen) >= 6
        page.fill("#lu", "admin")
        page.fill("#lp", "nope")
        page.click("[data-sign-in]")
        page.wait_for_selector("[role=alert]")
        assert "Wrong user or password" in page.inner_text(".login-box")
        browser.close()


def test_fragment_library_page_renders_examples(served):
    errors = []
    with playwright.sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1400, "height": 1000})
        page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.add_init_script("document.addEventListener('securitypolicyviolation', e => console.error('CSP ' + e.violatedDirective + ' ' + e.blockedURI + ' ' + e.sourceFile + ':' + e.lineNumber + ' ' + (e.sample || '')));")
        _login(page, served)
        page.click(".tbar-menus .tbar-menu-btn >> nth=0")
        page.click("a[href='/fragments']")
        page.wait_for_selector("details.frag", timeout=15000)
        assert "239 fragments" in page.inner_text("#f-count")
        assert page.locator("section.frag-lib").count() == 11
        page.fill("#f-q", "limit breach")
        assert page.locator("details.frag:not([hidden])").count() >= 1
        page.select_option("#f-lib", "banking-risk")
        page.fill("#f-q", "")
        page.select_option("#f-lib", "banking-risk")
        item = page.locator("details.frag[data-id='banking-risk/var-es-strip@1']")
        item.locator("summary").click()
        item.locator(".frag-body").wait_for(timeout=10000)
        assert "Use when" in item.inner_text() and "Parameters, slots and events" in item.inner_text() and "Aggregates" in item.inner_text()
        view = item.locator("rachana-view")
        end = time.time() + 25
        text = ""
        while time.time() < end:
            text = page.evaluate("""(sel) => { const out = []; const walk = (r) => { for (const n of r.childNodes) { if (n.nodeType === 3) { const t = n.textContent.trim(); if (t) out.push(t); }
              else if (n.nodeType === 1) { if (n.tagName === 'STYLE' || n.tagName === 'SCRIPT') continue; if (n.shadowRoot) walk(n.shadowRoot); walk(n); } } }; walk(document.querySelector(sel)); return out.join(' | '); }""",
                                 "details.frag[data-id='banking-risk/var-es-strip@1'] rachana-view")
            if "VaR" in text and re.search(r"\d", text):
                break
            time.sleep(0.4)
        assert "VaR" in text and re.search(r"\d", text), text[:400]
        assert view.count() == 1
        browser.close()
    assert not errors, errors
