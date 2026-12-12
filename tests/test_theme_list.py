# Copyright (c) 2026 Ashutosh Sinha. Proprietary. All rights reserved.
"""One list of themes: the menu, the pages and the tests read the vendored Drishti Elements' drishti-themes.json; this application keeps no
list of its own. Fails when a hand-written list of theme names (four or more theme ids quoted on one line) reappears."""
import json
import re

from app.config import ROOT, THEME_LIST
from app.web import THEMES


def _ids():
    return [t["id"] for t in json.loads(THEME_LIST.read_text(encoding="utf-8"))["themes"]]


def test_the_menu_is_the_vendored_list_and_includes_simple():
    assert [i for i, _ in THEMES] == _ids() and {"simple", "simple-dark"} <= set(_ids())


def test_no_hand_written_list_of_theme_names():
    ids, found = set(_ids()), []
    quoted = re.compile(r"""["']([a-z]+(?:-[a-z]+)?)["']""")
    for folder in ("app", "static", "templates", "tests", "tools"):
        for path in (ROOT / folder).rglob("*"):
            if path.suffix not in (".py", ".js", ".html") or not path.is_file() or path.name == "test_theme_list.py":
                continue
            for n, line in enumerate(path.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
                if len({m for m in quoted.findall(line) if m in ids}) >= 4:
                    found.append(f"{path.relative_to(ROOT)}:{n}")
    assert not found, found


def test_only_elements_writes_the_theme():
    """Drishti Elements (its boot script and core) puts a theme in force; no page, script or route of this application writes data-theme."""
    write = re.compile(r"""setAttribute\(\s*['"]data-theme['"]|dataset\.theme\s*=[^=]""")
    rendered = re.compile(r"""\bdata-theme\s*=\s*["'{]""")
    found = []
    for folder in ("app", "static", "templates", "tools"):
        for path in (ROOT / folder).rglob("*"):
            if path.suffix not in (".py", ".js", ".html") or not path.is_file():
                continue
            for n, line in enumerate(path.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
                if write.search(line) or (path.suffix == ".html" and rendered.search(line)):
                    found.append(f"{path.relative_to(ROOT)}:{n}")
    assert not found, "the theme is Elements' (Drishti.theme.set, drishti-theme-boot.js): " + ", ".join(found)
