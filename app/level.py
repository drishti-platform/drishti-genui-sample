# Copyright (c) 2026 Ashutosh Sinha. Proprietary. All rights reserved.
"""The newest released Rachana language level: the one place every Sutra writer of this application takes it from (owner rule 2026-12-10: every Sutra
writer uses the LATEST level). It is recorded in `vendor/VERSIONS.json` by `vendor/refresh.py` from the release headings of Rachana's CHANGELOG (the rule
Rachana's own libraries follow: a draft level in the language table never moves a writer), so re-vendoring Rachana moves every writer; no writer holds a
level literal (tests/test_latest_level.py)."""
from __future__ import annotations

import json

from .config import VENDOR

VERSIONS = VENDOR / "VERSIONS.json"


def latest() -> str:
    return str(json.loads(VERSIONS.read_text(encoding="utf-8"))["rachana"]["language_level"])


def order(level) -> tuple[int, ...]:
    """A level as its numbers, so that levels compare as versions: 1.9 is older than 1.12."""
    return tuple(int(n) for n in str(level or 0).split("."))


LATEST = latest()
