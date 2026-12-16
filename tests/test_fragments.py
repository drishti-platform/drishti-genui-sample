# Copyright (c) 2026 Ashutosh Sinha. Proprietary. All rights reserved.
"""The fragment library: the catalogue (every vendored Rachana library and banking-risk), the quality of every fragment's doc block, the
library files of banking-risk (hashes, gate, examples), and the planner composing every example from fragments found by search_fragments."""
import hashlib
import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest
import yaml

from conftest import HAVE_NODE, ROOT, needs_node

from app import fragments_api, mcp, planner
from app.recipes import EXAMPLES

mcp.setup()

#: The catalogue as recorded: the libraries and how many fragments each holds. A change is deliberate: update this, the README and VENDOR.md.
RECORDED = {"ai": 5, "banking-risk": 47, "core": 46, "credit-risk": 10, "finance": 57, "genomics": 35, "liquidity": 7, "market-risk": 9, "ops": 7, "regulatory": 8, "treasury": 8}
RECORDED_TOTAL = 239
BANKING = ROOT / "app" / "fragments" / "banking-risk"


def all_fragments() -> list[dict]:
    return [f for l in fragments_api.listing()["libraries"] for f in l["fragments"]]


def test_the_catalogue_count_is_recorded():
    got = fragments_api.counts()
    assert got["by_library"] == RECORDED and got["total"] == RECORDED_TOTAL
    assert 25 <= RECORDED["banking-risk"] <= 60


def thin(f: dict) -> list[str]:
    """What a fragment's doc block lacks for the agent to find and combine it: the words of the owner's rule."""
    doc, out = f["doc"], []
    if len(str(doc.get("summary", ""))) < 20:
        out.append("summary")
    if not doc.get("description"):
        out.append("description")
    if not doc.get("use-when"):
        out.append("use-when")
    if not doc.get("avoid-when"):
        out.append("avoid-when (when NOT to use it)")
    if not (doc.get("data") or {}).get("in-words") or not (doc.get("data") or {}).get("sample-row"):
        out.append("data contract (in-words and a sample row)")
    if not doc.get("example"):
        out.append("example")
    if not doc.get("see-also"):
        out.append("see-also (what it combines with)")
    if not doc.get("keywords"):
        out.append("keywords")
    for n, p in f["params"].items():
        if not (isinstance(p, dict) and p.get("doc")):
            out.append(f"param {n} undocumented")
        for cn, c in (p.get("columns") or {}).items() if isinstance(p, dict) else []:
            if not (c or {}).get("doc"):
                out.append(f"column {n}.{cn} undocumented")
    out += [f"slot {n} undocumented" for n, s in f["slots"].items() if not s.get("doc")]
    out += [f"event {e.get('name')} undocumented" for e in f["emits"] if not e.get("doc")]
    return out


def test_no_fragment_has_a_missing_or_thin_doc_in_any_library():
    bad = {f["id"]: thin(f) for f in all_fragments() if thin(f)}
    assert not bad, bad            # a thin vendored fragment is fixed in Rachana, never edited here: report it


def test_banking_risk_docs_carry_a_question_and_aggregates_where_they_combine():
    for f in all_fragments():
        if f["library"] != "banking-risk":
            continue
        assert any("Example question:" in u for u in f["doc"]["use-when"]), f["id"]       # the owner's words, to match a user's question
        text = yaml.safe_dump(f["doc"]) + yaml.safe_dump(f.get("params"))
        sums = re.search(r"sum\(|count\(|avg\(", (BANKING / "fragments" / f"{f['name']}.v1.fragment.yaml").read_text(encoding="utf-8").split("panels:")[1])
        if sums:
            assert f["doc"].get("aggregates"), f"{f['id']} combines figures but declares no aggregates"
        assert text


def test_banking_risk_manifest_hashes_match_the_files():
    lines = (BANKING / "MANIFEST.sha384").read_text(encoding="utf-8").splitlines()
    assert len(lines) >= 2 * RECORDED["banking-risk"]
    for ln in lines:
        digest, name = ln.split(None, 1)
        assert hashlib.sha384((BANKING / name.strip()).read_bytes()).hexdigest() == digest, name
    on_disk = {str(p.relative_to(BANKING)) for p in BANKING.rglob("*") if p.is_file() and p.name not in ("MANIFEST.sha384", "SIGNATURE")}
    assert {n.split(None, 1)[1].strip() for n in lines} == on_disk


def _jars() -> Path | None:
    # the jars must be of the domain-libraries build (the doc keys `questions` and `combines-with`): the folder RACHANA_JARS names, nothing else
    given = os.environ.get("RACHANA_JARS")
    d = Path(given).expanduser() if given else None
    if d is not None and d.is_dir() and list(d.glob("rachana-cli*.jar")) and shutil.which("java"):
        return d
    return None


@pytest.mark.skipif(_jars() is None, reason="NEED RACHANA_JARS: a folder with the domain-libraries Rachana jars (rachana-cli*.jar) and Java; the library gate is Rachana's own command (they must be of the Rachana level the fragments are written for, 1.8: the 1.7.0 jars fail LG3; TODO i12: the kit builds them)")
def test_banking_risk_passes_the_rachana_library_gate(tmp_path):
    work = tmp_path / "banking-risk"
    shutil.copytree(BANKING, work)
    run = lambda *a: subprocess.run(["java", "-cp", str(_jars() / "*"), "com.ash.drishtiplatform.rachana.cli.Main", "lib", *a], text=True, capture_output=True)  # noqa: E731
    built = run("build", str(work))
    assert built.returncode == 0, built.stdout + built.stderr
    gate = run("gate", str(work))
    out = gate.stdout + gate.stderr
    assert gate.returncode == 0, out
    assert all(f"pass LG{n}" in out for n in (1, 2, 3, 4, 5, 8)), out
    assert (work / "MANIFEST.sha384").read_text() == (BANKING / "MANIFEST.sha384").read_text()      # the checked-in hashes are current


def _library_files(name: str) -> dict:
    from drishti_rachana_genui import catalogue
    from drishti_rachana_genui.settings import settings
    return catalogue.load(settings().libraries).library_files([name])


def _library_files_all() -> dict:
    from drishti_rachana_genui import catalogue
    from drishti_rachana_genui.settings import settings
    cat = catalogue.load(settings().libraries)
    return cat.library_files(list(cat.libraries))


@needs_node
@pytest.mark.parametrize("library", sorted(RECORDED))
def test_every_example_of_every_library_compiles(library, node_engine):
    own = _library_files(library)
    examples = {k: v for k, v in own.items() if k.endswith(".sutra.yaml") and "/examples/" in k}
    files = _library_files_all()                       # a domain library's page examples use fragments of the others (finance, core ...)
    assert len(examples) >= RECORDED[library]
    for path, text in examples.items():
        res = node_engine.check(text, path.rsplit("/", 1)[-1], None, files)
        errors = [p for p in res["problems"] if p.get("severity", "error") == "error"]
        assert res["ok"] and not errors, (path, errors[:2])


# ---- the planner composes from the catalogue ---------------------------------------------------------------------------------
def test_recipes_name_no_fragment():
    """A recipe is a layout hint: the agent finds every fragment by search; no recipe (nor the planner) names one."""
    for name in ("recipes.py", "planner.py"):
        text = (ROOT / "app" / name).read_text(encoding="utf-8")
        assert not re.findall(r"""["'](?:core|finance|ops|ai|banking-risk)/[a-z][a-z0-9-]+(?:@\d+)?["']""", text), name


def used_fragments(sutra: str) -> list[str]:
    return [p["use"] for p in (yaml.safe_load(sutra).get("panels") or []) if isinstance(p, dict) and "use" in p]


@pytest.mark.parametrize("ex", EXAMPLES, ids=[e.id for e in EXAMPLES])
def test_every_fragment_used_was_found_by_search_fragments_and_ranks_high(ex):
    out = planner.answer(ex.question, "f-" + ex.id)
    assert out["ok"], out.get("error")
    searched = [s for s in out["trace"] if s.get("tool") == "search_fragments"]
    found = {r["id"] for s in searched for r in s["response"].get("results", [])}
    used = used_fragments(out["sutra"])
    assert used and set(used) <= found, set(used) - found
    parts = out["composition"]
    assert len(parts) == len(used)
    for part in parts:
        assert part["chosen"] in part["found"] and part["rank"] <= 3, part           # ranked at the top of the results for its need
    reads = [s["request"]["params"]["arguments"]["id"] for s in out["trace"] if s.get("tool") == "get_fragment"]
    assert set(used) <= set(reads)                                                 # every chosen fragment was read before it was used


def test_the_trace_shows_the_search_results_and_the_choice():
    out = planner.answer("Which limits are breached? Let me drill down and act on them", "f-trace")
    says = [s["text"] for s in out["trace"] if s["kind"] == "say" and "the catalogue ranks" in s["text"]]
    assert len(says) == len(out["composition"]) and all("I take" in t for t in says)
    first = next(s for s in out["trace"] if s.get("tool") == "search_fragments")
    assert first["summary"].startswith(f"{first['response']['count']} fragments")


def test_the_whole_catalogue_is_searched_not_one_library():
    out = planner.answer("How is the VaR model performing? Show backtesting and stress", "f-all")
    libs = {r["library"] for s in out["trace"] if s.get("tool") == "search_fragments" for r in s["response"]["results"]}
    assert {"banking-risk", "finance", "market-risk"} <= libs and len(libs) >= 4       # the vendored libraries and the domain libraries compete with banking-risk
    chosen = {p["chosen"].split("/")[0] for p in out["composition"]}
    assert "finance" in chosen                                                      # a 1.3 fragment is used by this 1.4 Sutra (levels add)


def test_a_domain_library_is_preferred_when_it_covers_the_need_as_well():
    out = planner.answer("Show VaR history for the last 250 days", "f-domain")
    assert [p["chosen"] for p in out["composition"]] == ["market-risk/var-trend-chart@1"]
    kept = planner.answer("Do we meet the liquidity coverage ratio?", "f-kept")      # no domain fragment is that close: banking-risk's stays
    assert kept["composition"][0]["chosen"] == "banking-risk/lcr-gauge@1"


def test_a_fragment_without_the_event_the_screen_wires_is_passed_over():
    out = planner.answer("Explore counterparty exposure by rating, sector and country", "f-event")
    passed = [t for p in out["composition"] for t in p["passed_over"]]
    assert any("no event group to wire" in t for t in passed) or all(p["chosen"].startswith("banking-risk/") for p in out["composition"][1:5])


@pytest.mark.parametrize("ask", ["Give me an overview of cohort ONC-1: samples, variants, the genes altered most and the pathways",
                                 "Which variants are associated with response? Show the Manhattan plot and the top hits",
                                 "How good is the sequencing quality of this call set? Show coverage and read depth"])
def test_genomics_examples_use_the_genomics_library_and_end_with_the_research_note(ask):
    out = planner.answer(ask, "f-gx-" + str(abs(hash(ask))))
    assert out["ok"], out.get("error")
    used = used_fragments(out["sutra"])
    assert used[-1] == "genomics/research-use-note@1" and all(u.startswith("genomics/") for u in used)
    assert "Synthetic demonstration data" in out["sutra"]


def test_search_quality_for_the_example_questions():
    """For each example question the agent's wording finds the fragment a person would expect among the first results."""
    cases = {"Which limits are breached?": "limit-breach-list", "Show VaR history against the limit": "var-trend-limit", "What is the PFE profile of ACME Bank?": "pfe-profile",
             "Do we meet the LCR?": "lcr-gauge", "What is the stage 1, 2 and 3 mix of the loan book?": "credit-stage-mix", "Show the stress test results": "stress-scenario-table",
             "How is the VaR model performing? Show the backtest": "backtest-chart", "Where is exposure concentrated by rating and sector?": "exposure-heat-map"}
    for q, want in cases.items():
        res = mcp.call_tool("search_fragments", {"query": q, "limit": 6})["results"]
        assert any(r["name"] == want for r in res[:4]), (q, [r["id"] for r in res])


def test_fragment_library_page_and_api_need_a_session_and_list_everything(anon, client):
    assert anon.get("/api/fragments").status_code == 401
    assert anon.get("/fragments", headers={"accept": "text/html"}).status_code == 303
    page = client.get("/fragments", headers={"accept": "text/html"})
    assert page.status_code == 200 and "Fragment library" in page.text and "tbar" in page.text
    data = client.get("/api/fragments").json()
    assert data["count"] == RECORDED_TOTAL and {l["name"] for l in data["libraries"]} == set(RECORDED)
    f = next(f for l in data["libraries"] for f in l["fragments"] if f["id"] == "banking-risk/limit-breach-list@1")
    assert f["doc"]["use-when"] and f["params"]["actions"]["required"] and f["has_example"]
    ex = client.get("/api/fragments/banking-risk/limit-breach-list/example").json()
    assert "banking-risk/limit-breach-list@1" in ex["sutra"] and ex["libraries"] == ["banking-risk"]
    assert client.get("/api/fragments/banking-risk/nope/example").status_code == 404
