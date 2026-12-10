# Copyright (c) 2026 Ashutosh Sinha. Proprietary. All rights reserved.
"""The newest Rachana language level: the one place every Sutra writer of this application takes it from (owner rule 2026-12-10: every Sutra writer
uses the LATEST level). It is read from the language table of the vendored Rachana (`vendor/rachana/spec/rachana.lang.json`, key `language`: Core's
`Grammar.DEFAULT_LEVEL`), so re-vendoring Rachana moves every writer; no writer holds a level literal (tests/test_latest_level.py)."""
from __future__ import annotations

import json

from .config import VENDOR

LANG_TABLE = VENDOR / "rachana" / "spec" / "rachana.lang.json"


def latest() -> str:
    return str(json.loads(LANG_TABLE.read_text(encoding="utf-8"))["language"])


LATEST = latest()
