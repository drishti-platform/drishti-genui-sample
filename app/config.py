# Copyright (c) 2026 Ashutosh Sinha. Proprietary. All rights reserved.
"""Application configuration: config.yaml, overridable by GENUI_APP_<KEY> environment variables (port, host, as_of, seed)."""
from __future__ import annotations

import os
import re
from pathlib import Path
from urllib.parse import urlsplit

import yaml

ROOT = Path(__file__).resolve().parents[1]
VENDOR = ROOT / "vendor"
_EL = sorted(d.name for d in (VENDOR / "drishti-elements").iterdir() if d.is_dir())
ELEMENTS_VERSION = _EL[-1]       # the one folder vendor/drishti-elements/<version> (refresh.py leaves exactly one)
#: the one list of themes: Drishti Elements generates it from its token sheet; this application keeps none of its own
THEME_LIST = VENDOR / "drishti-elements" / ELEMENTS_VERSION / "themes" / "drishti-themes.json"


def load() -> dict:
    cfg = yaml.safe_load((ROOT / "config.yaml").read_text(encoding="utf-8")) or {}
    for k in list(cfg):
        v = os.environ.get("GENUI_APP_" + k.upper())
        if v is not None and not isinstance(cfg[k], dict):
            cfg[k] = type(cfg[k])(v) if not isinstance(cfg[k], str) else v
    comp = cfg.get("compiler") or {}
    dr = cfg.get("drishti") or {}
    cfg["drishti"] = {"data_protocol": os.environ.get("GENUI_APP_DRISHTI_DATA_PROTOCOL", dr.get("data_protocol") or ""),
                      "timeout_seconds": float(dr.get("timeout_seconds", 3)), "cache_seconds": float(dr.get("cache_seconds", 60)),
                      "token_env": str(dr.get("token_env") or "GENUI_APP_DRISHTI_TOKEN"), "max_rows": int(dr.get("max_rows", 500)),
                      "tables": dict(dr.get("tables") or {})}
    cache = {"enabled": True, "max_entries": 256, "prewarm": True, **(comp.get("cache") or {})}
    if os.environ.get("GENUI_APP_COMPILER_PREWARM") is not None:
        cache["prewarm"] = os.environ["GENUI_APP_COMPILER_PREWARM"].lower() in ("1", "true", "yes")
    cfg["compiler"] = {"server": os.environ.get("GENUI_APP_COMPILER_SERVER", comp.get("server", "v8")), "cache": cache}
    cfg["ticks"] = dict(cfg.get("ticks") or {})
    act = {"mock_step_delay_ms": 120, **(cfg.get("activity") or {})}
    if os.environ.get("GENUI_APP_ACTIVITY_DELAY_MS") is not None:
        act["mock_step_delay_ms"] = float(os.environ["GENUI_APP_ACTIVITY_DELAY_MS"])
    cfg["activity"] = act
    cfg["agent"] = str(cfg.get("agent") or "mock")
    cfg["model"] = {"provider": "mock", **(cfg.get("model") or {})}
    cfg["mcp"] = {"mode": "builtin", "url": "", "headers": {}, "timeout": 30, "allowed_tools": [], "data_origins": [], **(cfg.get("mcp") or {})}
    st = {"enabled": False, "allowed_tools": [], "max_feeds": 16, "max_stream_tables": 4, "max_waiting": 4, "poll": 1.0, "linger": 30.0, "stale_after": 30.0,
          **((cfg["mcp"].get("streams") or {}))}
    st["enabled"] = os.environ.get("GENUI_APP_STREAMS", str(st["enabled"])).strip().lower() in ("1", "true", "yes", "on")
    cfg["mcp"]["streams"] = st
    cfg["providers"] = dict(cfg.get("providers") or {})
    cfg["live"] = dict(cfg.get("live") or {})
    cfg["links"] = {**(cfg.get("links") or {}), "kinds": check_link_kinds((cfg.get("links") or {}).get("kinds"))}
    return cfg


_PLACEHOLDER = re.compile(r"\{([^{}]*)\}")
_APP = "http" + ":" + "//app.invalid"      # stands for {base} while a template is checked
_KIND_NAME = re.compile(r"^[a-z][a-z0-9_.-]{0,63}$")


def check_link_kinds(kinds: object) -> dict:
    """links.kinds: {kind: address template}. A template is an http(s) address with only {kind}, {id} and {base} (this app's own address) in it;
    anything else is refused with a message naming the entry (the app does not start)."""
    if kinds in (None, {}):
        return {}
    if not isinstance(kinds, dict):
        raise ValueError("links.kinds: give a map of kind -> address template, for example trade: \"<scheme>://<host>/deal/{id}\"")
    out = {}
    for kind, tpl in kinds.items():
        what = f"links.kinds.{kind}"
        if not isinstance(kind, str) or not _KIND_NAME.match(kind):
            raise ValueError(f"links.kinds: '{kind}' is not a kind name (lower case letters, digits, - _ .)")
        if not isinstance(tpl, str) or not tpl.strip():
            raise ValueError(f"{what}: give an address template such as \"<scheme>://<host>/path/{{id}}\"")
        for name in _PLACEHOLDER.findall(tpl):
            if name not in ("kind", "id", "base"):
                raise ValueError(f"{what}: the placeholder {{{name}}} is not allowed; only {{kind}}, {{id}} and {{base}}")
        filled = _PLACEHOLDER.sub(lambda m: _APP if m.group(1) == "base" else "x", tpl.strip())
        probe = urlsplit(filled)
        if probe.scheme not in ("http", "https") or not probe.netloc or re.search(r"[{}\s]", filled):
            raise ValueError(f"{what}: the template must be an http or https address (<scheme>://<host>/path/{{id}}); {{base}} is this app's own address")
        out[kind] = tpl.strip()
    return out


CONFIG = load()


def public_url() -> str:
    """This application's own address as readers reach it: the public_url setting, else scheme://host:port from the config."""
    return str(CONFIG.get("public_url") or f"{CONFIG.get('scheme', 'http')}://{CONFIG['host']}:{CONFIG['port']}").rstrip("/")
