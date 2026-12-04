# Copyright (c) 2026 Ashutosh Sinha. Proprietary. All rights reserved.
"""Entity links: `ref` on the data host's schemas and in describe_data, the link map (shape, ETag, 304), the detail page, Drishti's own map
merged per kind (against a fake Drishti), and the kit's RGK-135 refusing a link a model wrote."""
import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from app import entities
from app.config import CONFIG

KINDS = {"trade", "counterparty", "desk", "book", "legal-entity", "limit", "gene", "variant"}


class FakeDrishti:
    """A stand-in for a Drishti Data Protocol host that publishes its link map at {base}/links (ETag, 304) and counts its requests."""

    def __init__(self, kinds=None, status=200):
        self.status, self.requests, self.not_modified = status, 0, 0
        outer = self

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):  # noqa: ANN002
                pass

            def do_GET(self):  # noqa: N802
                outer.requests += 1
                if not self.path.endswith("/rdp/fake/links") or outer.status != 200:
                    self.send_response(outer.status if outer.status != 200 else 404)
                    self.end_headers()
                    return
                doc = {"links": 1, "version": "fake1", "base": outer.origin, "signIn": {"how": "page"},
                       "kinds": kinds if kinds is not None else {"trade": {"address": "{base}/dr/{kind}/{id}", "title": "Trade"},
                                                                  "counterparty": {"address": "{base}/dr/{kind}/{id}"},
                                                                  "something-else": {"address": "{base}/dr/{kind}/{id}"}}}
                if self.headers.get("If-None-Match") == '"fake1"':
                    outer.not_modified += 1
                    self.send_response(304)
                    self.send_header("ETag", '"fake1"')
                    self.end_headers()
                    return
                body = json.dumps(doc).encode()
                self.send_response(200)
                self.send_header("ETag", '"fake1"')
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

        self.server = HTTPServer(("127.0.0.1", 0), H)
        self.origin = f"http://127.0.0.1:{self.server.server_port}"
        self.base = self.origin + "/rdp/fake"
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def close(self):
        self.server.shutdown()
        self.server.server_close()


@pytest.fixture()
def drishti_set():
    """Points drishti.data_protocol at a fake and puts the setting back; yields a function making the fake."""
    made, old = [], dict(CONFIG["drishti"])

    def make(**kw):
        f = FakeDrishti(**kw)
        made.append(f)
        CONFIG["drishti"] = {**old, "data_protocol": f.base, "cache_seconds": 0}
        entities.reset_cache()
        return f
    yield make
    CONFIG["drishti"] = old
    entities.reset_cache()
    for f in made:
        f.close()


def test_refs_are_in_the_table_schema_and_in_describe_data(client):
    cols = {c["name"]: c for c in client.get("/rdp/data/tables/positions").json()["columns"]}
    assert cols["trade_id"]["ref"] == {"kind": "trade"} and cols["counterparty"]["ref"] == {"kind": "counterparty"}
    assert cols["desk"]["ref"]["kind"] == "desk" and cols["book"]["ref"]["kind"] == "book" and cols["entity"]["ref"]["kind"] == "legal-entity"
    assert "ref" not in cols["notional"]
    lim = {c["name"]: c for c in client.get("/rdp/data/tables/limit_tree").json()["columns"]}
    assert lim["id"]["ref"] == {"kind": "limit"} and lim["name"]["ref"] == {"kind": "limit", "id": "id"}     # the label column names its id column
    gx = {c["name"]: c for c in client.get("/rdp/data/tables/gx_assoc").json()["columns"]}
    assert gx["gene"]["ref"]["kind"] == "gene" and gx["variant_id"]["ref"]["kind"] == "variant"
    from tests.test_mcp import call
    d = call(client, "describe_data", {"table": "positions"})["structuredContent"]["tables"][0]
    assert {c["name"]: c.get("ref") for c in d["columns"]}["trade_id"] == {"kind": "trade"}


def test_every_declared_kind_is_in_the_link_map(client):
    doc = client.get("/rdp/data/links").json()
    assert doc["links"] == 1 and set(doc["kinds"]) == KINDS
    kinds_used = {c["ref"]["kind"] for t in client.get("/rdp/data/tables").json()["tables"]
                  for c in client.get(f"/rdp/data/tables/{t['name']}").json()["columns"] if "ref" in c}
    assert kinds_used <= set(doc["kinds"])                       # a ref the map cannot open would be a dead link
    assert client.get("/rdp/data").json()["links"] == "/rdp/data/links"       # the base document names it


def test_link_map_shape_etag_and_304(client):
    r = client.get("/rdp/data/links")
    doc = r.json()
    assert r.status_code == 200 and r.headers["etag"] == '"' + doc["version"] + '"' and "max-age" in r.headers["cache-control"] and "private" in r.headers["cache-control"]
    assert doc["base"].startswith("http") and doc["signIn"] == {"how": "page"}
    for k, e in doc["kinds"].items():
        assert e["address"].startswith("{base}") and set(__import__("re").findall(r"\{(\w+)\}", e["address"])) <= {"base", "kind", "id"}, k
    again = client.get("/rdp/data/links", headers={"If-None-Match": r.headers["etag"]})
    assert again.status_code == 304 and again.content == b""
    assert client.get("/rdp/data/links", headers={"If-None-Match": '"other"'}).status_code == 200


def test_link_map_needs_a_session(anon):
    assert anon.get("/rdp/data/links").status_code == 401


def test_detail_page_for_every_kind(client):
    from app import genomics as gx, mockdata as md
    t = md.positions()[0]
    samples = {"trade": t["trade_id"], "counterparty": t["counterparty"], "desk": t["desk"], "book": t["book"], "legal-entity": t["entity"],
               "limit": "Rates/EXOTICS", "gene": gx._genes("ONC-1")[0]["gene"], "variant": gx._assoc("ONC-1")[0]["variant_id"]}
    assert set(samples) == KINDS
    for kind, ident in samples.items():
        from urllib.parse import quote
        r = client.get(f"/e/{kind}/{quote(ident, safe='')}")
        assert r.status_code == 200, (kind, ident)
        assert ident.split("/")[-1] in r.text and 'data-kind="%s"' % kind in r.text
    assert client.get("/e/trade/T-nope").status_code == 404
    assert client.get("/e/not-a-kind/x").status_code == 404
    assert "<script>" not in client.get("/e/trade/%3Cscript%3E").text


def test_detail_page_needs_a_session(anon):
    r = anon.get("/e/trade/T1000037", headers={"accept": "text/html"}, follow_redirects=False)
    assert r.status_code == 303 and r.headers["location"].startswith("/login")


def test_no_drishti_means_no_drishti_map(client):
    assert CONFIG["drishti"]["data_protocol"] == ""
    r = client.get("/api/links")
    assert r.status_code == 200 and r.json()["kinds"] == {} and r.json()["links"] == 1


def test_drishti_map_is_fetched_cached_and_restricted_to_declared_kinds(client, drishti_set):
    f = drishti_set()
    doc = client.get("/api/links").json()
    assert doc["base"] == f.origin and set(doc["kinds"]) == {"trade", "counterparty"}      # Drishti's own addresses; 'something-else' is not a kind this host declares
    assert doc["kinds"]["trade"]["address"] == "{base}/dr/{kind}/{id}"                    # taken from Drishti's map, never written here
    n = f.requests
    client.get("/api/links")
    assert f.not_modified >= 1 and f.requests > n                                          # revalidated with its ETag (cache_seconds 0 in this test)
    CONFIG["drishti"]["cache_seconds"] = 600
    n = f.requests
    client.get("/api/links")
    assert f.requests == n                                                                 # inside the cache time: no request
    assert client.get("/rdp/data/links").json()["kinds"]["trade"]["address"].startswith("{base}/e/")      # the host's own map is still its own


def test_drishti_without_links_falls_back_and_logs(client, drishti_set, caplog):
    drishti_set(status=404)
    with caplog.at_level("WARNING", logger="genui.entities"):
        assert client.get("/api/links").json()["kinds"] == {}
    assert "using the sample's own pages" in caplog.text


def test_unreachable_drishti_falls_back(client, drishti_set):
    f = drishti_set()
    f.close()
    assert client.get("/api/links").json()["kinds"] == {}


def test_non_http_setting_is_refused(client, drishti_set):
    drishti_set()
    CONFIG["drishti"]["data_protocol"] = "file:///etc/passwd"
    entities.reset_cache()
    assert client.get("/api/links").json()["kinds"] == {}


def test_rgk_135_refuses_a_link_the_model_wrote(client):
    from tests.test_mcp import call
    base = "rachana: 1.4\nsutra: t\nlibraries: [core@1]\npanels:\n  - {id: a, kind: metric, title: T, value: %s}\n"
    for bad in ("\"link('T1','trade','x')\"", "{kind: trade, id: T1}"):
        res = call(client, "check_sutra", {"sutra": base % bad})
        codes = [p.get("code") for p in (res["structuredContent"].get("problems") or [])]
        assert "RGK-135" in codes, (bad, codes)
