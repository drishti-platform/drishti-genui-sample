# Copyright (c) 2026 Ashutosh Sinha. Proprietary. All rights reserved.
"""The fragment library as data for its page: every fragment of every library the mock MCP searches (the vendored Rachana libraries and
banking-risk), with its doc block and interface, and the example Sutra of each. Read from the same catalogue the tools use."""
from __future__ import annotations

from typing import Any, Optional

from drishti_rachana_genui import catalogue as kit_catalogue
from drishti_rachana_genui.settings import settings as kit_settings


def _cat() -> kit_catalogue.Catalogue:
    return kit_catalogue.load(kit_settings().libraries)


def listing() -> dict:
    """Libraries with their fragments, and the total; each fragment carries doc, params, slots and events."""
    cat = _cat()
    libs = []
    for name in sorted(cat.libraries):
        lib = cat.libraries[name]
        entries = sorted((e for e in cat.entries.values() if e.library == name), key=lambda e: e.name)
        libs.append({"name": name, "version": lib.get("version", ""), "title": lib.get("title") or name, "summary": lib.get("summary", ""),
                     "fragments": [{**e.full_json(), "has_example": f"examples/{e.name}.sutra.yaml" in lib["files"]} for e in entries]})
    return {"count": sum(len(l["fragments"]) for l in libs), "libraries": libs}


def example(library: str, name: str) -> Optional[dict]:
    """The example Sutra of a fragment and the libraries it needs, ready for a <rachana-view>."""
    cat = _cat()
    lib = cat.libraries.get(library)
    text = (lib or {}).get("files", {}).get(f"examples/{name}.sutra.yaml")
    if text is None:
        return None
    return {"id": f"{library}/{name}", "sutra": text, "libraries": [library]}


def counts() -> dict[str, Any]:
    d = listing()
    return {"total": d["count"], "by_library": {l["name"]: len(l["fragments"]) for l in d["libraries"]}}
