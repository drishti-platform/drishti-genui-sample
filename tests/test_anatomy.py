# Copyright (c) 2026 Ashutosh Sinha. Proprietary. All rights reserved.
"""The raw views' server side: the Sutra expanded (checked against the compiler for every example), the anatomy endpoint, the data behind a screen,
the host's roles and form backend, and the vendored Elements/Rachana state (no stopgap painters)."""
import json
import re

import pytest
import yaml

from conftest import ROOT, needs_node

from app.level import LATEST
from app import expand, mcp, planner
from app.recipes import EXAMPLES

mcp.setup()


def _cat():
    from drishti_rachana_genui import catalogue
    from drishti_rachana_genui.settings import settings
    return catalogue.load(settings().libraries)


def _norm(o):
    if isinstance(o, dict):
        return {k: _norm(v) for k, v in o.items() if k != "inferred"}
    return [_norm(x) for x in o] if isinstance(o, list) else o


@needs_node
@pytest.mark.parametrize("ex", EXAMPLES, ids=[e.id for e in EXAMPLES])
def test_the_expanded_sutra_compiles_to_the_same_panels(ex, node_engine):
    """The expansion is this app's reading of the fragments: the compiler's ViewModel for the expanded text must equal the one for the written text."""
    out = planner.answer(ex.question, "an-" + ex.id, ex.id)
    assert out["ok"], out.get("error")
    cat = _cat()
    names = [str(x).split("@")[0] for x in (yaml.safe_load(out["sutra"]).get("libraries") or [])]
    x = expand.expand_text(out["sutra"], cat)
    assert not x.get("error") and not re.search(r"(^|\s)use:", x["text"]), x.get("error")
    a = node_engine._call("view", {"sutra": out["sutra"], "file": "a.sutra.yaml", "files": cat.library_files(names), "since": LATEST})["viewModel"]
    b = node_engine._call("view", {"sutra": x["text"], "file": "b.sutra.yaml", "since": LATEST})["viewModel"]
    assert _norm(a["panels"]) == _norm(b["panels"])


def test_anatomy_endpoint_gives_written_expanded_and_every_panel(client):
    out = planner.answer("Which limits are breached? Let me drill down and act on them", "an-api")
    a = client.get(f"/b/{out['board']['id']}/anatomy").json()
    assert a["written"] == out["sutra"] and "use: banking-risk/limit-breach-list@1" in a["written"] and not re.search(r"(^|\s)use:", a["expanded"])
    assert "row-actions" in a["expanded"] and "banking-risk/limit-breach-list@1" in a["used"]
    p = a["panels"]["breaches"]
    assert p["used"] == "banking-risk/limit-breach-list@1" and "kind: table" in p["expanded"] and "use:" in p["written"]
    assert {c["id"] for c in a["controls"]} == {"entity", "date"} and a["entries"]["brk"]["table"] == "breaches"
    assert client.get("/b/nope/anatomy").status_code == 404


def test_anatomy_needs_a_session(anon):
    assert anon.get("/b/x/anatomy").status_code == 401


def test_expander_leaves_a_sutra_with_no_use_alone_and_never_raises():
    cat = _cat()
    plain = "rachana: 1.4\nsutra: plain\nversion: 1\ntitle: {id: \"'P'\"}\npanels:\n- {id: a, kind: alert, is: info, heading: Hi, text: There}\n"
    assert yaml.safe_load(expand.expand_text(plain, cat)["text"])["panels"][0]["id"] == "a"
    bad = expand.expand_text(": : not yaml [", cat)
    assert bad["error"] and bad["text"] == ": : not yaml ["


def test_roles_and_permissions(client, served):
    import httpx
    from conftest import sign_in
    c = client.get("/api/config").json()
    assert c["role"] == "admin" and c["permissions"] == ["*"]
    with httpx.Client(base_url=served, timeout=30) as v:
        assert sign_in(v, "viewer", "viewer123").status_code == 303
        cv = v.get("/api/config").json()
        assert cv["role"] == "viewer" and "limits.act" not in cv["permissions"]


def test_form_backend_refuses_a_short_note_and_records_a_good_one(client):
    out = planner.answer("Which limits are breached? Let me drill down and act on them", "an-form")
    url = f"/api/forms/{out['board']['id']}/note-form"
    bad = client.post(url, json={"values": {"limit": "Rates desk", "severity": "Today", "note": "short"}}).json()
    assert bad["outcome"] == "refused" and bad["problems"][0]["field"] == "note"
    good = client.post(url, json={"values": {"limit": "Rates desk", "severity": "Today", "note": "The Rates desk is over its limit on the swap book."}}).json()
    assert good["outcome"] == "sent" and good["notice"]["tone"] == "ok"
    assert any(a["action"] == "form:note-form" for a in client.get("/api/actions").json()["actions"])


def test_limit_breach_screen_uses_real_row_actions_a_second_line_and_a_form():
    text = planner.answer("Which limits are breached? Let me drill down and act on them", "an-ex7")["sutra"]
    assert "limits.acknowledge" in text and "limits.raise" in text and "requires: limits.act" in text
    assert "kind: form" in text and "select: multi" not in text


def test_genomics_data_is_synthetic_and_stable():
    from app import views
    a = views.VIEWS["gx_genes"].fn(views.Ctx(None))
    assert a == views.VIEWS["gx_genes"].fn(views.Ctx(None)) and all(g["gene"].startswith("HLX") for g in a)
    assert {"chrom", "x", "neg_log10_p"} <= {c for c, _ in views.VIEWS["gx_assoc"].columns}


def test_no_stopgap_painters_remain():
    assert not (ROOT / "static" / "stopgap-kinds.js").exists()
    for p in [q for q in list((ROOT / "static").glob("*")) + list((ROOT / "templates").glob("*")) if q.is_file()]:
        t = p.read_text(encoding="utf-8")
        assert "stopgap" not in t and "gk-" not in t, p.name
    versions = json.loads((ROOT / "vendor" / "VERSIONS.json").read_text())
    assert versions["elements"]["commit"].startswith("85e6231") and versions["rachana"]["commit"].startswith("5523d62") and versions["elements"]["tag"] == "v3.8.0" and versions["rachana"]["branch"] == "i10/develop"
