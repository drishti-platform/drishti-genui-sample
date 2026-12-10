#!/usr/bin/env python3
# Copyright (c) 2026 Ashutosh Sinha. Proprietary. All rights reserved.
"""Writes the banking-risk fragment library (app/fragments/banking-risk/) in Rachana's library format from the specs in br_spec_a.py and
br_spec_b.py: one fragment file and one example Sutra per fragment, the library manifest, the README and the LICENSE. Then it runs the
Rachana command line (jars from RACHANA_JARS, a folder with the four rachana-*.jar files) to build the manifest exports and the MANIFEST
hashes and to run the library gate, and LibCheck for the golden ViewModels:

    python tools/build_banking_risk.py [--no-rachana]

The generated files are what the app reads; this script is only how they are written (the Rachana jars are not needed to run the app)."""
from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
import br_spec_a  # noqa: E402,F401
import br_spec_b  # noqa: E402,F401
import br_spec_d  # noqa: E402,F401
from br_spec_c import EXTRA  # noqa: E402
from br_spec_a import FRAGMENTS  # noqa: E402

LIB = ROOT / "app" / "fragments" / "banking-risk"
HEADER = ("# Copyright (c) 2026 Ashutosh Sinha. Proprietary. All rights reserved.\n"
          "# banking-risk: this application's own fragment library (Rachana library format).\n")
sys.path.insert(0, str(ROOT))
from app.level import LATEST as LEVEL  # noqa: E402  (the newest Rachana level, read from the vendored Rachana: never a literal)
CATEGORIES = [("market-risk", "Market risk"), ("limits", "Limits"), ("pnl", "P&L"), ("counterparty", "Counterparty and collateral"), ("credit", "Credit"),
              ("liquidity", "Liquidity"), ("trading", "Trading")]


def dump(obj) -> str:
    return yaml.safe_dump(obj, sort_keys=False, default_flow_style=None, width=160, allow_unicode=True)


def fragment_text(f: dict) -> str:
    kind, in_words, sample = f["data"]
    data = {"in-words": in_words, "sample-row": sample}
    if not kind.startswith("("):
        data = {"table": kind, **data}
    doc = {"summary": f["summary"], "description": f["description"], "category": f["category"], "tags": f["tags"], "use-when": f["use_when"], "avoid-when": f["avoid_when"], "data": data}
    if f.get("aggregates"):
        doc["aggregates"] = f["aggregates"]
    doc["example"] = {"use": f"banking-risk/{f['name']}@1", "with": f["example_min"]}
    doc["see-also"] = f["see_also"]
    if f["name"] in EXTRA:                             # what the fragment answers and what it combines with (br_spec_c.py)
        doc["questions"] = EXTRA[f["name"]]["questions"]
        doc["combines-with"] = EXTRA[f["name"]]["combines_with"]
    doc["keywords"] = f["keywords"]
    top = {"rachana": float(LEVEL), "fragment": f["name"], "version": 1, "doc": doc, "params": f["params"]}
    if f.get("emits"):
        top["emits"] = f["emits"]
    # a panel with no title would show its id in its frame: the headerless ones (tiles, status lines, prose) get a blank title; alerts take none
    top["panels"] = [({**p, "title": " "} if "kind" in p and "title" not in p and p["kind"] != "alert" else p) for p in f["panels"]]
    return HEADER + dump(top)


def example_text(f: dict) -> str:
    data: dict = {}
    for k, rows in (f.get("example_rows") or {}).items():
        data[k] = {"rows": rows}
    for k, spec in (f.get("example_live") or {}).items():          # a live panel names a live table of the host: {table, key, live}
        data[k] = {"table": spec[0], "key": spec[1], "live": True}
    for k, rec in (f.get("example_data_record") or {}).items():
        data[k] = {"record": rec}
    top: dict = {"rachana": float(LEVEL), "sutra": f"{f['name']}-example", "version": 1, "libraries": ["banking-risk@1"], "title": {"id": f"'{f['name']}'"}}
    if data:
        top["data"] = data
    if f.get("example_state"):
        top["state"] = f["example_state"]
    top["panels"] = [{"use": f"banking-risk/{f['name']}@1", "with": f["example_min"]}]
    if f.get("example_full"):                         # one use only where a repeated use would repeat the panel ids inside a group
        top["panels"].append({"use": f"banking-risk/{f['name']}@1", "as": "full", "with": f["example_full"]})
    return HEADER + "# Synthetic demo content.\n" + dump(top)


def manifest_text() -> str:
    top = {"rachana": 1, "library": "banking-risk", "version": "1.0.0", "title": "Banking risk",
           "summary": "Market-risk, limit, P&L, counterparty, credit and liquidity fragments for a bank's risk screens, written for this application (language level 1.4).",
           "publisher": {"name": "Ashutosh Sinha"}, "licence": "LicenseRef-Rachana-Library-Proprietary", "scope": "public", "profiles": [], "depends": [],
           "needs": {"language": LEVEL, "contract": "1.0"}, "categories": [{"id": i, "title": t} for i, t in CATEGORIES], "exports": {"fragments": []}}
    return HEADER + dump(top)


def write() -> None:
    names = [f["name"] for f in FRAGMENTS]
    assert len(names) == len(set(names)), "duplicate fragment names"
    for sub in ("fragments", "examples", "goldens"):
        (LIB / sub).mkdir(parents=True, exist_ok=True)
    for stale in list((LIB / "fragments").glob("*.yaml")) + list((LIB / "examples").glob("*.yaml")):
        stale.unlink()
    for f in FRAGMENTS:
        (LIB / "fragments" / f"{f['name']}.v1.fragment.yaml").write_text(fragment_text(f), encoding="utf-8")
        (LIB / "examples" / f"{f['name']}.sutra.yaml").write_text(example_text(f), encoding="utf-8")
    (LIB / "banking-risk.rachana-lib.yaml").write_text(manifest_text(), encoding="utf-8")
    lines = ["<!-- Copyright (c) 2026 Ashutosh Sinha. Proprietary. All rights reserved. -->", "# banking-risk", "",
             f"This application's own fragment library: {len(names)} reusable risk and banking fragments in Rachana's library format (language level {LEVEL}),",
             "written for the mock agent to find with `search_fragments` and compose with `use:` blocks. Every fragment has a full doc block (what it shows,",
             "when to use it and not, its data contract, parameters, events, what it combines with), an example Sutra and a golden ViewModel. Generated by",
             "`tools/build_banking_risk.py` from `tools/br_spec_a.py` and `tools/br_spec_b.py`; the list is also on the app's Fragment library page.", "",
             "| Fragment | Category | Summary |", "|---|---|---|"]
    lines += [f"| `banking-risk/{f['name']}@1` | {f['category']} | {f['summary']} |" for f in FRAGMENTS]
    (LIB / "README.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    lic = ROOT / "LICENSE"
    shutil.copy2(lic, LIB / "LICENSE")
    print(f"wrote {len(names)} fragments")


def jars() -> str:
    given = os.environ.get("RACHANA_JARS")
    if not given:
        raise SystemExit("RACHANA_JARS is not set: name the folder holding the Rachana jars (an absolute path)")
    return str(Path(given).expanduser() / "*")


def run(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["java", "-cp", jars(), *args], text=True, capture_output=True)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--no-rachana", action="store_true", help="write the files only")
    ap.add_argument("--libcheck", help="path of LibCheck.java from the Rachana repository (tools/libraries/LibCheck.java) for the goldens")
    a = ap.parse_args()
    write()
    if a.no_rachana:
        return 0
    def cli(*args):
        r = run("com.ash.drishtiplatform.rachana.cli.Main", "lib", *args)
        print((r.stdout + r.stderr).strip()[-3000:])
        return r.returncode
    if cli("build", str(LIB)):
        return 1
    if a.libcheck:
        r = run(a.libcheck, str(LIB.parent), "--update")
        print((r.stdout + r.stderr).strip()[-3000:])
        if r.returncode:
            return 1
        if cli("build", str(LIB)):
            return 1
        r = run(a.libcheck, str(LIB.parent))
        print((r.stdout + r.stderr).strip()[-1500:])
        if r.returncode:
            return 1
    return cli("gate", str(LIB))


if __name__ == "__main__":
    raise SystemExit(main())
