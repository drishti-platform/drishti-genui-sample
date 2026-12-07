# Copyright (c) 2026 Ashutosh Sinha. Proprietary. All rights reserved.
"""Browser tests (Playwright) of what the host adds around the painter: the raw tabs (Sutra expanded, ViewModel, Data with downloads), the per-panel
menu, real row actions, a form posted to the mock backend and answered with a FormAnswer, roles, route addresses; no console errors, no CSP violations."""
import csv
import io
import json
import re
import time

import pytest

playwright = pytest.importorskip("playwright.sync_api", reason="playwright is not installed")

BREACH_Q = "Which limits are breached? Let me drill down and act on them"


def _page(p, served, user="admin", password="admin123"):
    errors = []
    browser = p.chromium.launch()
    page = browser.new_page(viewport={"width": 1400, "height": 1000}, accept_downloads=True)
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.add_init_script("document.addEventListener('securitypolicyviolation', e => console.error('CSP ' + e.violatedDirective + ' ' + e.blockedURI + ' ' + e.sourceFile + ':' + e.lineNumber + ' ' + (e.sample || '')));")
    page.goto(served)
    page.fill("#lu", user)
    page.fill("#lp", password)
    page.click("[data-sign-in]")
    page.wait_for_selector("#ladder .card", timeout=15000)
    return browser, page, errors


def _until(page, js, timeout=15):
    """Polls a page expression (wait_for_function would eval a string, which the page's Content-Security-Policy refuses)."""
    end = time.time() + timeout
    while time.time() < end:
        if page.evaluate(js):
            return
        time.sleep(0.25)
    raise AssertionError(f"timed out waiting for: {js[:160]}")


def _pick(page, combo, option):
    """Chooses an option of a drishti-select (a combobox, not a <select>)."""
    combo.click()
    page.get_by_role("option", name=option, exact=True).first.click()


def _ask(page, q):
    page.fill("#q", q)
    page.click("#ask-btn")
    page.wait_for_selector("#busy", state="hidden", timeout=60000)
    page.wait_for_selector("#result:not([hidden])")
    page.wait_for_selector("#view section.dv-panel", timeout=30000)


def test_raw_tabs_and_data_downloads(served):
    with playwright.sync_playwright() as p:
        browser, page, errors = _page(p, served)
        _ask(page, BREACH_Q)
        page.click("#tab-sutra")
        assert "use: banking-risk/limit-breach-list@1" in page.inner_text("#sutra-src")
        page.click("#tab-expanded")
        _until(page, "document.getElementById('expanded-src').textContent.length > 50")
        exp = page.inner_text("#expanded-src")
        assert not re.search(r"(^|\s)use:", exp) and "row-actions" in exp and "kind: table" in exp
        assert "fragment use(s) written out" in page.inner_text("#expanded-meta")
        page.click("#tab-viewmodel")
        vm = json.loads(page.inner_text("#vm-src"))
        assert vm["contract"] and any(x["id"] == "breaches" for x in vm["panels"])
        page.click("#tab-data")
        page.wait_for_selector("#data-sets .raw-set", timeout=20000)
        names = page.locator("#data-sets .raw-set").evaluate_all("els => els.map(e => e.dataset.table)")
        assert {"breaches", "var_by_desk", "limit_tree", "breach_note"} <= set(names)
        assert "Legal entity = All" in page.inner_text("#data-sets .raw-ctl") and "Business date = 2026-12-03" in page.inner_text("#data-sets .raw-ctl")
        sec = page.locator("#data-sets .raw-set[data-table=breaches]")
        assert "var99" in sec.inner_text() and "number" in sec.inner_text() and "Filter:" in sec.inner_text()
        shown = sec.locator("tbody tr").count()
        with page.expect_download() as d:
            sec.locator("[data-download=csv]").click()
        rows = list(csv.reader(io.StringIO(open(d.value.path(), encoding="utf-8").read())))
        assert rows[0][:3] == ["name", "level", "var99"] and len(rows) - 1 == shown
        with page.expect_download() as d:
            sec.locator("[data-download=json]").click()
        j = json.loads(open(d.value.path(), encoding="utf-8").read())
        assert j["table"] == "breaches" and len(j["rows"]) == shown and {c["name"] for c in j["columns"]} >= {"name", "var99"}
        # the figures are the backend's: the same row, asked of the Data Protocol host directly
        import httpx
        cookies = {c["name"]: c["value"] for c in page.context.cookies()}
        r = httpx.post(f"{served}/rdp/data/tables/breaches/query", json={"filter": {"op": "&&", "args": [{"lit": True}, {"op": "==", "args": [{"col": "date"}, {"lit": "2026-12-03"}]}]}},
                       cookies=cookies, timeout=20)
        assert r.status_code == 200
        d = r.json()
        got = [dict(zip(d["columns"], v)) for v in d["values"]]
        names = rows[0]
        assert [g["name"] for g in got] == [row[0] for row in rows[1:]]
        assert [float(row[names.index("var99")]) for row in rows[1:]] == [float(g["var99"]) for g in got]
        # a filter change reaches the Data tab
        page.click("#tab-answer")
        _pick(page, page.locator("#view [role=combobox][aria-label='Legal entity']"), "NB Europe PLC")
        page.wait_for_timeout(1500)
        page.click("#tab-data")
        _until(page, "document.querySelector('#data-sets .raw-ctl')?.textContent.includes('NB Europe PLC')", 15)
        browser.close()
    assert not errors, errors


def test_per_panel_menu_shows_sutra_and_data(served):
    with playwright.sync_playwright() as p:
        browser, page, errors = _page(p, served)
        _ask(page, BREACH_Q)
        page.wait_for_selector("#view .gx-pm[data-panel=breaches]", timeout=15000)
        page.locator("#view .gx-pm[data-panel=breaches]").click()
        assert page.locator(".gx-pmenu .gx-pmi").count() == 2
        page.click(".gx-pmi[data-act=show-sutra]")
        page.wait_for_selector("#raw-dialog[open] pre[data-part=expanded]")
        assert "use: banking-risk/limit-breach-list@1" in page.inner_text("#raw-dialog pre[data-part=written]")
        assert "kind: table" in page.inner_text("#raw-dialog pre[data-part=expanded]") and "Acknowledge" in page.inner_text("#raw-dialog pre[data-part=expanded]")
        page.click("#raw-dialog button[value=close]")
        page.locator("#view .gx-pm[data-panel=breaches]").click()
        page.click(".gx-pmi[data-act=show-data]")
        page.wait_for_selector("#raw-dialog[open] .raw-set", timeout=15000)
        assert page.locator("#raw-dialog .raw-set[data-table=breaches]").count() == 1 and page.locator("#raw-dialog .raw-set tbody tr").count() >= 1
        assert "Filters applied" in page.inner_text("#raw-dialog")
        page.click("#raw-dialog button[value=close]")
        page.locator("#view .gx-pm[data-panel=note-form]").click()           # a panel with no table: said so
        page.click(".gx-pmi[data-act=show-data]")
        page.wait_for_selector("#raw-dialog[open]")
        assert "reads no table" in page.inner_text("#raw-dialog")
        browser.close()
    assert not errors, errors


def test_real_row_actions_and_roles(served):
    with playwright.sync_playwright() as p:
        browser, page, errors = _page(p, served)
        _ask(page, BREACH_Q)
        rows = page.locator("#view tr:has(button:has-text('Acknowledge'))")
        rows.first.wait_for(timeout=20000)
        assert rows.count() >= 2
        assert page.locator("#view button:has-text('Raise to risk manager')").count() == 1      # only the breached limit has it (the action's `when`)
        page.locator("#view button:has-text('Acknowledge')").first.click()
        page.wait_for_selector(".gtoast:has-text('limits.acknowledge')", timeout=10000)
        assert page.locator("#view button:has-text('Acknowledge')").first.is_enabled()
        browser.close()
        browser, page, errors2 = _page(p, served, "viewer", "viewer123")                          # the viewer reads but may not act
        _ask(page, BREACH_Q)
        page.locator("#view button:has-text('Acknowledge')").first.wait_for(timeout=20000)
        assert page.locator("#view button:has-text('Acknowledge')").first.is_disabled()
        browser.close()
    assert not errors and not errors2, (errors, errors2)


def test_form_flow_is_answered_with_a_form_answer(served):
    with playwright.sync_playwright() as p:
        browser, page, errors = _page(p, served)
        _ask(page, BREACH_Q)
        form = page.locator("#view section[data-panel=note-form]")
        form.wait_for(timeout=20000)
        _pick(page, form.locator("[role=combobox]"), "Rates desk")
        form.locator("input.di-field").fill("short")
        form.locator("button:has-text('Send note')").click()
        _until(page, "document.getElementById('view').painter.shadowRoot.querySelector('[data-panel=note-form]').textContent.includes('at least 10 characters')", 10)
        form.locator("input.di-field").fill("The Rates desk is over its limit on the swap book.")
        form.locator("button:has-text('Send note')").click()
        _until(page, "document.getElementById('view').painter.shadowRoot.textContent.includes('Note recorded for the risk manager')", 10)
        acts = page.evaluate("fetch('/api/actions').then(r => r.json())")["actions"]
        assert any(a["action"] == "form:note-form" for a in acts)
        browser.close()
    assert not errors, errors


def test_host_hooks_route_allowed_and_file(served):
    with playwright.sync_playwright() as p:
        browser, page, errors = _page(p, served)
        out = page.evaluate("""async () => { const m = await import('/static/host.js');
          return { board: m.routeAddress({route: 'board', args: {id: 'abc'}}), ask: m.routeAddress({route: 'ask', args: {q: 'a b'}}), none: m.routeAddress({route: 'nowhere'}),
                   noroute: m.routeAddress({args: {page: '2'}}), all: m.can(['*'], 'x.y'), fam: m.can(['limits.*'], 'limits.act'), no: m.can(['limits.read'], 'limits.act'), empty: m.can([], 'a') }; }""")
        assert out == {"board": "/b/abc", "ask": "/?q=a%20b", "none": None, "noroute": None, "all": True, "fam": True, "no": False, "empty": False}
        _ask(page, "Show me the trades and positions with search and sort")
        host = page.evaluate("""async () => { const o = document.getElementById('view').painter.options;
          let refused = ''; try { await o.host.file({name: 'x'}, {}); } catch (e) { refused = String(e.message); }
          return { allowed: o.host.allowed('limits.act'), file: refused, route: o.links.route({route: 'home'}), overlay: typeof o.overlay, post: typeof o.host.post }; }""")
        assert host == {"allowed": True, "file": "this sample takes no files", "route": "/", "overlay": "function", "post": "function"}
        page.goto(f"{served}/?example=firm-var-today")                                              # a route link lands on the example
        page.wait_for_selector("#result:not([hidden])", timeout=30000)                              # the screen opens when the stream begins, its title says "Working…" until the answer is in
        page.wait_for_function("() => document.getElementById('r-title').innerText.includes('Firm VaR today')", timeout=60000)
        assert "Firm VaR today" in page.inner_text("#r-title")
        browser.close()
    assert not errors, errors


def test_genomics_example_paints_and_ends_with_the_research_note(served):
    with playwright.sync_playwright() as p:
        browser, page, errors = _page(p, served)
        _ask(page, "How good is the sequencing quality of this call set? Show coverage and read depth")
        end = time.time() + 25
        text = ""
        while time.time() < end and "research" not in text.lower():
            text = page.evaluate("document.getElementById('view').painter.shadowRoot.textContent")
            time.sleep(0.4)
        assert "research" in text.lower() and "Synthetic" in text and "Call rate" in text
        browser.close()
    assert not errors, errors


def test_limit_breach_rows_show_their_level_and_owner(served):
    """The cell's `sub` reads `level` and `owner`, which no column binds: they must still arrive (once blank: '· owner' with nothing after it)."""
    with playwright.sync_playwright() as p:
        browser, page, errors = _page(p, served)
        _ask(page, BREACH_Q)
        rows = page.locator("#view tr:has(button:has-text('Acknowledge'))")
        rows.first.wait_for(timeout=20000)
        subs = [re.sub(r"\s+", " ", rows.nth(i).inner_text()) for i in range(rows.count())]
        assert subs and all(re.search(r"(Firm|Desk|Book) · owner \S", s) for s in subs), subs
        browser.close()
    assert not errors, errors


def test_live_monitor_repaints_as_the_stream_delivers(served):
    """Example 9: the board follows /rdp/data/changes (the view carries `live`), so the desk table's Updated column and the curve move without a reload."""
    with playwright.sync_playwright() as p:
        browser, page, errors = _page(p, served)
        streams = []
        page.on("request", lambda r: streams.append(r.url) if "/data/changes" in r.url else None)
        _ask(page, "Monitor intraday P&L and limits live")
        from test_browser import deep                                              # the text of the painted view, shadow roots included
        seen, end = [], time.time() + 25
        while time.time() < end and len(set(seen)) < 3:                          # the first paint and two more
            t = deep(page)
            seen.append(tuple(sorted(set(re.findall(r"\b\d\d:\d\d:\d\d\b", t)))))
            time.sleep(0.5)
        assert streams, "no live stream was opened"
        assert len(set(seen)) >= 3, f"fewer than two live repaints: {sorted(set(seen))}"
        browser.close()
    assert not errors, errors
