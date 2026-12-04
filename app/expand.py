# Copyright (c) 2026 Ashutosh Sinha. Proprietary. All rights reserved.
"""A Sutra with its ``use:`` fragments written out ("expanded"), for the raw views of an answer.

The Rachana compiler expands a use itself, internally, and has no text form of it. This module reads the fragment's source from the catalogue and
writes the use out the way the language says a use is expanded (a compile-time step; SUTRA_EXPANSION): the fragment's panels with ``arg.<name>``
replaced by what the use passed (or the parameter's default), ``%{name}`` replaced by the structure passed, a key left out when its whole value is an
optional parameter the use leaves unbound, a table parameter's ``columns:`` mapping applied as a rename of ``@.<column>`` (and of the field-name options
of a panel that reads the parameter's rows as they are), and ``as:`` as a prefix of the panel ids. It is an honest reading, not the compiler's output:
``tests/test_anatomy.py`` compiles the expanded text on the vendored compiler and compares its ViewModel panels with the original's, for every example.
Nothing here is ever sent to the painter."""
from __future__ import annotations

import copy
import re
from typing import Any, Optional

import yaml

class _Drop:
    """An optional parameter the use leaves unbound: the key that holds it is left out."""
    def __deepcopy__(self, memo: dict) -> "_Drop":
        return self

    def __repr__(self) -> str:
        return "DROP"


DROP = _Drop()
MARK = "§{"                         # %{ with a character YAML accepts anywhere
FIELD_OPTIONS = ("x", "y", "label", "value", "by", "across", "group", "size", "color", "key", "parent", "series", "low", "high", "open", "close", "volume")
ARG = re.compile(r"\barg\.([A-Za-z][A-Za-z0-9_-]*)")


class Expander:
    def __init__(self, cat: Any):
        self.cat = cat
        self.used: list[str] = []
        self.origins: list[int] = []            # for each expanded top-level panel: the place of the written panel it came from

    # ---- the fragment's source ----------------------------------------------------------------------------------
    def fragment(self, ref: str) -> Optional[dict]:
        e = self.cat.find(ref)
        if e is None:
            return None
        text = self.cat.libraries[e.library]["files"][e.file]
        d = yaml.safe_load(text.replace("%{", MARK)) or {}
        d["_id"] = e.id
        return d

    # ---- one use -----------------------------------------------------------------------------------------------------
    def use(self, item: dict, depth: int = 0) -> list[dict]:
        frag = self.fragment(str(item["use"]))
        if frag is None or depth > 4:
            return [item]
        self.used.append(frag["_id"])
        params = frag.get("params") or {}
        given = copy.deepcopy(item.get("with") or {})
        bound: dict[str, Any] = {}
        renames: dict[str, dict] = {}
        for name, spec in params.items():
            spec = spec if isinstance(spec, dict) else {}
            if name in given:
                v = given[name]
                if spec.get("type") == "table" and isinstance(v, dict) and "from" in v:
                    renames[name] = {k: c for k, c in (v.get("columns") or {}).items() if k != c}
                    v = v["from"]
                bound[name] = v
            elif "default" in spec:
                bound[name] = spec["default"]
            else:
                bound[name] = DROP
        out: list[dict] = []
        prefix = str(item.get("as") or "")
        for p in frag.get("panels") or []:
            q = self.walk(copy.deepcopy(p), bound, renames, params)
            if q is DROP or not isinstance(q, dict):
                continue
            if "use" in q:
                out.extend(self.use(q, depth + 1))
                continue
            if prefix and "id" in q:
                q["id"] = f"{prefix}-{q['id']}"
            emits = q.pop("emits", None)
            if emits and item.get("on"):                     # the use wires a fragment's event (its name) to the panel's trigger
                for em in emits:
                    handlers = item["on"].get(em.get("name")) if isinstance(em, dict) else None
                    if handlers:
                        q.setdefault("on", {})[em.get("on")] = copy.deepcopy(handlers)
            out.append(q)
        return out

    # ---- substitution ------------------------------------------------------------------------------------------------
    def walk(self, v: Any, bound: dict, renames: dict, params: dict, rows_param: Optional[str] = None) -> Any:
        if isinstance(v, str):
            return self.text(v, bound, renames)
        if isinstance(v, list):
            return [x for x in (self.walk(i, bound, renames, params, rows_param) for i in v) if x is not DROP]
        if isinstance(v, dict):
            rp = rows_param
            if isinstance(v.get("rows"), str) and v["rows"].strip().startswith("arg.") and re.fullmatch(r"arg\.[A-Za-z0-9_-]+", v["rows"].strip()):
                rp = v["rows"].strip()[4:]
            out = {}
            for k, x in v.items():
                y = self.walk(x, bound, renames, params, rp)
                if y is DROP:
                    continue
                if rp and k in FIELD_OPTIONS and rp in renames:
                    y = self.rename_field(y, renames[rp])
                out[k] = y
            return out
        return v

    @staticmethod
    def rename_field(y: Any, mapping: dict) -> Any:
        if isinstance(y, str):
            return mapping.get(y, y)
        if isinstance(y, list):
            return [mapping.get(i, i) if isinstance(i, str) else i for i in y]
        return y

    def text(self, s: str, bound: dict, renames: dict) -> Any:
        t = s.strip()
        m = re.fullmatch(r"arg\.([A-Za-z][A-Za-z0-9_-]*)", t) or re.fullmatch(re.escape(MARK) + r"([A-Za-z][A-Za-z0-9_-]*)\}", t)
        if m and m.group(1) in bound:
            return copy.deepcopy(bound[m.group(1)])

        # a text parameter written as ${arg.name} is the compiler's own text step: its words go in as they are, not as an expression
        s = re.sub(r"\$\{arg\.([A-Za-z][A-Za-z0-9_-]*)\}", lambda mm: ("" if bound[mm.group(1)] is DROP or bound[mm.group(1)] is None else str(bound[mm.group(1)]))
                   if mm.group(1) in bound else mm.group(0), s)

        def lit(name: str) -> str:
            v = bound.get(name, DROP)
            if v is DROP or v is None:
                return "null"
            if isinstance(v, bool):
                return "true" if v else "false"
            if isinstance(v, (int, float)):
                return str(v)
            if isinstance(v, str) and (v.startswith(("$", "@", "ctl.", "state.", "arg.")) or re.fullmatch(r"[A-Za-z_][\w.]*", v) and False):
                return v
            return "'" + str(v).replace("'", "''") + "'"
        s = ARG.sub(lambda mm: lit(mm.group(1)) if mm.group(1) in bound else mm.group(0), s)
        s = re.sub(re.escape(MARK) + r"([A-Za-z][A-Za-z0-9_-]*)\}", lambda mm: str(bound.get(mm.group(1), "")) if bound.get(mm.group(1)) is not DROP else "", s)
        for mapping in renames.values():
            for param_col, source_col in mapping.items():
                s = re.sub(r"@\." + re.escape(param_col) + r"\b", "@." + source_col, s)
        return s

    # ---- a whole Sutra -------------------------------------------------------------------------------------------------
    def expand(self, sutra: dict) -> dict:
        out = copy.deepcopy(sutra)
        panels: list[Any] = []

        for i, p in enumerate(sutra.get("panels") or []):
            got = self.use(p) if isinstance(p, dict) and "use" in p else [p]
            panels.extend(got)
            self.origins.extend([i] * len(got))
        out["panels"] = panels
        return out


def expand_text(sutra_text: str, cat: Any) -> dict:
    """{text, used}: the Sutra with its uses written out, and the fragments used. Never raises: on a problem the text is the Sutra as written and ``error`` says why."""
    try:
        doc = yaml.safe_load(sutra_text)
        ex = Expander(cat)
        done = ex.expand(doc)
        done.pop("libraries", None)
        text = yaml.safe_dump(done, sort_keys=False, default_flow_style=None, width=140, allow_unicode=True)
        return {"text": text.replace(MARK, "%{"), "used": ex.used, "doc": done, "origins": ex.origins}
    except Exception as e:  # noqa: BLE001 - a raw view must never take the page down
        return {"text": sutra_text, "used": [], "doc": None, "error": f"{type(e).__name__}: {e}"}


def _dump(v: Any) -> str:
    return yaml.safe_dump(v, sort_keys=False, default_flow_style=None, width=140, allow_unicode=True).replace(MARK, "%{")


def anatomy(sutra_text: str, cat: Any) -> dict:
    """What the raw views need of a Sutra: as written, expanded, the data entries, and for every panel id (nested ones too) its piece of both."""
    written = yaml.safe_load(sutra_text) or {}
    ex = expand_text(sutra_text, cat)
    panels: dict[str, dict] = {}
    done = ex.get("doc")
    if done:
        wpanels = written.get("panels") or []

        def walk(items: list, origin: int) -> None:
            for p in items or []:
                if isinstance(p, dict):
                    if p.get("id"):
                        w = wpanels[origin] if 0 <= origin < len(wpanels) else p
                        panels[str(p["id"])] = {"expanded": _dump(p), "written": _dump(w), "used": w.get("use") if isinstance(w, dict) else None}
                    walk(p.get("panels"), origin)
        for p, origin in zip(done.get("panels") or [], ex["origins"]):
            walk([p], origin)
    entries = {n: {k: v for k, v in (e or {}).items()} for n, e in (written.get("data") or {}).items()}
    return {"written": sutra_text, "expanded": ex["text"], "used": ex["used"], "error": ex.get("error"), "entries": entries, "panels": panels,
            "controls": written.get("controls") or [], "overlays": list((written.get("overlays") or {}).keys())}
