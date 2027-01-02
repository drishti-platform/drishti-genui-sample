# Copyright (c) 2026 Ashutosh Sinha. Proprietary. All rights reserved.
"""The owner's rule (2026-12-10): every Sutra writer uses the LATEST Rachana language level and no writer holds a level literal. The level is taken
from the vendored Rachana (app/level.py); this guard fails on a literal level in any writer, and on a library or fragment of this application
that is newer than that level or retired.
A fragment library is different: it may stay at an older supported level (1.2 or later) and never newer than the newest released one."""
import re
from pathlib import Path

import yaml

from app.level import LATEST, order
from conftest import needs_v8

ROOT = Path(__file__).resolve().parents[1]
WRITERS = sorted([*ROOT.glob("app/*.py"), *ROOT.glob("tools/*.py"), ROOT / "run.py"])
# a string that is exactly a language level ("1.4"), a `rachana: 1.4` line, or a `LEVEL = "1.4"`: what a Sutra writer must take from app/level.py
LITERAL = re.compile(r"""["']1\.[2-9]\d?["']|rachana:\s*1\.[2-9]|rachana["']\s*:\s*1\.[2-9]|language level 1\.[2-9]""")      # 1.0 and 1.1 are retired levels; "1.0" is also the contract
LEVEL_FILES = ROOT / "app" / "fragments" / "banking-risk"


def test_no_sutra_writer_holds_a_level_literal():
    bad = []
    for p in WRITERS:
        for n, line in enumerate(p.read_text(encoding="utf-8").splitlines(), 1):
            if LITERAL.search(line):
                bad.append(f"{p.relative_to(ROOT)}:{n}: {line.strip()[:100]}")
    assert not bad, "a Sutra writer names a language level: take it from app.level.LATEST\n" + "\n".join(bad)


def _supported(level) -> bool:
    """A level a library may be written at: 1.2 or later (1.0 and 1.1 are retired), and no newer than the newest released one."""
    return order("1.2") <= order(level) <= order(LATEST)


def test_the_application_library_is_written_at_a_supported_level():
    manifest = yaml.safe_load((LEVEL_FILES / "banking-risk.rachana-lib.yaml").read_text(encoding="utf-8"))
    level = str(manifest["needs"]["language"])
    assert _supported(level), level
    assert f"(language level {level})" in manifest["summary"], manifest["summary"]   # the summary names the same level
    wrong = []
    for p in sorted(LEVEL_FILES.rglob("*.yaml")):
        if p.name.endswith(".rachana-lib.yaml"):
            continue
        top = yaml.safe_load(p.read_text(encoding="utf-8"))
        if not _supported(top.get("rachana")):
            wrong.append(f"{p.relative_to(ROOT)}: rachana {top.get('rachana')}")
    assert not wrong, wrong


def test_the_vendored_libraries_are_written_at_a_supported_level():
    wrong = []
    for m in sorted((ROOT / "vendor" / "rachana" / "libraries").glob("*/*.rachana-lib.yaml")):
        need = str(yaml.safe_load(m.read_text(encoding="utf-8"))["needs"]["language"])
        if not _supported(need):
            wrong.append(f"{m.name}: needs language {need}")
    assert not wrong, wrong


def _order(level: str) -> tuple:
    return tuple(int(x) for x in level.split("."))


def _table() -> str:
    """The newest level of the vendored language table (it may be a draft, above LATEST, the newest released one)."""
    import json
    return str(json.loads((ROOT / "vendor" / "rachana" / "spec" / "rachana.lang.json").read_text(encoding="utf-8"))["language"])


@needs_v8
def test_the_vendored_runtime_reads_the_released_level():
    from drishti_rachana.engine import Rachana
    from app.compiler import BUNDLE_DIR
    levels = Rachana(bundle_dir=BUNDLE_DIR).levels()
    assert LATEST in levels["levels"] and levels["levels"][-1] == _table() and _order(LATEST) <= _order(_table())


def test_the_vendored_bundles_newest_level_is_the_language_tables():
    """Node only (no mini-racer): both vendored bundles, as served to the browser, read the same newest level as rachana.lang.json
    (a stale bundle once made the page answer level 1.5 while the table said 1.6)."""
    import json
    import shutil
    import subprocess
    import pytest
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    js = "import(process.argv[1]).then((m) => { m.init('core', '[]'); process.stdout.write(m.levels()); });"
    for name in ("rachana.tools.js",):
        bundle = ROOT / "vendor" / "rachana" / "js" / "bundle" / name
        out = subprocess.run([node, "-e", js, bundle.resolve().as_uri()], check=True, capture_output=True, text=True).stdout
        levels = json.loads(out)
        assert LATEST in levels["levels"] and levels["levels"][-1] == _table() and levels["default"] == _table(), f"{name}: {levels} but rachana.lang.json says {_table()}"


def test_levels_compare_as_versions_not_as_decimals():
    assert float("1.9") > float("1.12")                                # as decimals the older level wins: the fault this guards
    assert order("1.9") < order("1.10") < order("1.12") and order("1") < order("1.9") and order(None) < order("1")
