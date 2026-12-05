# Copyright (c) 2026 Ashutosh Sinha. Proprietary. All rights reserved.
"""A configured Drishti: the bearer token is sent on every call and never logged or shown, links go to Drishti's published address, the entity rows
come from Drishti's tables, a refusal (401) or an unreachable Drishti shows a banner (never silent), and mock mode is unchanged. Against a stub
Drishti on a free port; the owner's stack is never called."""
import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from app import data, dpclient, entities
from app.config import CONFIG

TOKEN = "drk_test01_s3cr3tvalue9876"
TRADES = [["DR-1", "NB Europe", "BOOK-A", "IRS", "CP-1", "USD", 1000000, "trader1", "2026-01-02", "2031-01-02"],
          ["DR-2", "NB Europe", "BOOK-B", "FX Forward", "CP-2", "EUR", 250000, "trader2", "2026-02-03", "2027-02-03"]]
TCOLS = ["TRADE_ID", "LEGAL_ENTITY", "PORTFOLIO", "PRODUCT_TYPE", "COUNTERPARTY", "CURRENCY", "NOTIONAL", "TRADER_ID", "TRADE_DATE", "MATURITY_DATE"]
TABLES = {"trade": (TCOLS, TRADES),
          "counterparty": (["COUNTERPARTY_ID", "RATING", "SECTOR", "COUNTRY"], [["CP-1", "A+", "Banks", "Germany"], ["CP-2", "BBB", "Energy", "France"]]),
          "book": (["BOOK_ID", "DESK_NAME"], [["BOOK-A", "Rates desk"], ["BOOK-B", "FX desk"]]),
          "desk": (["DESK_ID", "NAME"], [["DESK-R", "Rates desk"], ["DESK-F", "FX desk"]])}


class StubDrishti:
    def __init__(self):
        self.seen = []                 # (method, path, Authorization header)
        outer = self

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):  # noqa: ANN002
                pass

            def _send(self, code, doc):
                body = json.dumps(doc).encode()
                self.send_response(code)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def _auth(self):
                outer.seen.append((self.command, self.path, self.headers.get("Authorization")))
                if self.headers.get("Authorization") != "Bearer " + TOKEN:
                    self._send(401, {"error": {"code": "DRS-5010", "message": "missing bearer token"}})
                    return False
                return True

            def do_GET(self):  # noqa: N802
                if self._auth() and self.path.endswith("/rdp/links"):
                    self._send(200, {"links": 1, "version": "v1", "base": outer.origin,
                                     "kinds": {"trade": {"address": "{base}/v/{kind}/{id}", "title": "Trade"}}})

            def do_POST(self):  # noqa: N802
                n = int(self.headers.get("Content-Length") or 0)
                body = json.loads(self.rfile.read(n) or b"{}")
                if not self._auth():
                    return
                t = self.path.split("/tables/")[1].split("/")[0]
                cols, rows = TABLES[t]
                want = body.get("columns") or cols
                self._send(200, {"columns": want, "values": [[r[cols.index(c)] for c in want] for r in rows], "total": len(rows), "version": "1"})

        self.server = HTTPServer(("127.0.0.1", 0), H)
        self.origin = f"http://127.0.0.1:{self.server.server_port}"
        self.base = self.origin + "/api/v1/rdp"
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def close(self):
        self.server.shutdown()
        self.server.server_close()


@pytest.fixture()
def stub(monkeypatch):
    s, old = StubDrishti(), dict(CONFIG["drishti"])
    CONFIG["drishti"] = {**old, "data_protocol": s.base, "cache_seconds": 0}
    monkeypatch.setenv(old["token_env"], TOKEN)
    entities.reset_cache()
    yield s
    CONFIG["drishti"] = old
    entities.reset_cache()
    s.close()


def test_token_is_sent_on_every_call_and_links_go_to_drishti(client, stub):
    doc = client.get("/api/links").json()
    assert doc["base"] == stub.origin and doc["kinds"]["trade"]["address"] == "{base}/v/{kind}/{id}"
    assert data.positions()[0]["trade_id"] == "DR-1"
    assert stub.seen and all(a == "Bearer " + TOKEN for _, _, a in stub.seen)


def test_token_is_never_logged_or_shown(client, stub, caplog):
    with caplog.at_level("DEBUG"):
        page = client.get("/").text
        client.get("/api/links")
        client.get("/api/drishti/status")
        data.positions()
        dpclient.note_failure("boom " + TOKEN)
    assert TOKEN not in caplog.text and TOKEN not in page
    assert TOKEN not in json.dumps(dpclient.status()) and TOKEN not in client.get("/api/drishti/status").text


def test_rows_come_from_drishti_with_real_ids(client, stub):
    assert [r["trade_id"] for r in data.positions()] == ["DR-1", "DR-2"]
    assert data.positions()[0]["desk"] == "DESK-R"                         # book -> desk through Drishti's own book and desk tables
    assert [c["counterparty"] for c in data.counterparties()] == ["CP-1", "CP-2"]
    assert client.get("/e/trade/DR-1").status_code == 200 and "read from Drishti" in client.get("/e/trade/DR-1").text
    assert client.get("/api/drishti/status").json() == {"configured": True, "ok": True, "message": ""}
    assert "Drishti not reachable" not in client.get("/").text


def test_a_401_shows_the_banner_and_uses_sample_data(client, stub, monkeypatch):
    monkeypatch.delenv(CONFIG["drishti"]["token_env"])
    entities.reset_cache()
    assert client.get("/api/links").json()["kinds"] == {}
    page = client.get("/").text
    assert "Drishti not reachable: using sample data" in page and "data-drishti-banner" in page and "data-drishti-status" in page
    s = client.get("/api/drishti/status").json()
    assert s["ok"] is False and "401" in s["message"] and CONFIG["drishti"]["token_env"] in s["message"]
    assert data.positions()[0]["trade_id"].startswith("T")                 # the sample's own trades
    assert "sample data" in client.get("/e/trade/" + data.positions()[0]["trade_id"]).text


def test_unreachable_drishti_shows_the_banner(client, stub):
    stub.close()
    entities.reset_cache()
    assert "Drishti not reachable: using sample data" in client.get("/").text


def test_mock_mode_is_unchanged(client):
    assert CONFIG["drishti"]["data_protocol"] == ""
    page = client.get("/").text
    assert "data-drishti-banner" not in page and "data-drishti-status" not in page
    assert client.get("/api/drishti/status").json() == {"configured": False, "ok": None, "message": ""}
    assert data.positions()[0]["trade_id"].startswith("T") and not data.from_drishti()
    r = client.get("/e/trade/" + data.positions()[0]["trade_id"]).text
    assert "sample data" in r and "Drishti not reachable" not in r


# ---- links.kinds: the per-kind target wins over Drishti's map and the sample's page --------------------------------------------------------------
from app import config as appconfig  # noqa: E402


@pytest.fixture()
def kinds_set():
    old = dict(CONFIG["links"])
    def put(k):
        CONFIG["links"] = {**old, "kinds": appconfig.check_link_kinds(k)}
    yield put
    CONFIG["links"] = old


def test_link_kinds_override_is_served_with_base_filled(client, kinds_set):
    kinds_set({"trade": "https://trading.example.com/deal/{id}", "desk": "{base}/desks/{kind}/{id}"})
    got = client.get("/api/links/kinds").json()
    assert got["trade"] == "https://trading.example.com/deal/{id}"
    assert got["desk"].startswith("http://") and got["desk"].endswith("/desks/{kind}/{id}") and "{base}" not in got["desk"]


def test_link_kinds_empty_in_mock_mode(client):
    assert client.get("/api/links/kinds").json() == {}


def test_link_kinds_win_over_drishti_map(client, stub, kinds_set):
    kinds_set({"trade": "https://trading.example.com/deal/{id}"})
    # order: this entry (asked first by the page), then Drishti's map (still served), then the sample's own page
    assert client.get("/api/links/kinds").json()["trade"] == "https://trading.example.com/deal/{id}"
    assert client.get("/api/links").json()["kinds"]["trade"]["address"] == "{base}/v/{kind}/{id}"
    assert client.get("/rdp/data/links").json()["kinds"]["trade"]["address"].startswith("{base}/e/")


@pytest.mark.parametrize("bad, words", [
    ({"trade": "ftp://x/{id}"}, "http or https"), ({"trade": "javascript:alert({id})"}, "http or https"), ({"trade": "/deal/{id}"}, "http or https"),
    ({"trade": "https://x/{ident}"}, "{ident}"), ({"trade": "https://x/{id"}, "http or https"), ({"trade": ""}, "address template"),
    ({"Trade!": "https://x/{id}"}, "kind name"), (["trade"], "map of kind"), ({"trade": 5}, "address template")])
def test_bad_link_kind_entries_are_refused_with_a_message(bad, words):
    with pytest.raises(ValueError) as e:
        appconfig.check_link_kinds(bad)
    assert words in str(e.value)


def test_unknown_kind_is_refused_at_start(kinds_set):
    kinds_set({"widget": "https://x/{id}"})
    with pytest.raises(ValueError, match="unknown kind widget"):
        entities.register_links()


# ---- branding: the Drishti framework mark -------------------------------------------------------------------------------------------------
def test_brand_files_are_served_and_used(client, anon):
    page = client.get("/").text
    for f in ("drishti_mark-on-dark.svg", "drishti_mark-on-light.svg", "drishti_favicon.svg", "drishti_favicon-16.png", "drishti_favicon-32.png", "drishti_favicon-180.png"):
        assert f"/static/brand/{f}" in page or f in anon.get("/login").text, f
        assert client.get(f"/static/brand/{f}").status_code == 200, f
    assert 'rel="apple-touch-icon" href="/static/brand/drishti_favicon-180.png"' in page
    login = anon.get("/login").text
    assert "login-mark" in login and "/static/brand/drishti_mark-on-light.svg" in login
