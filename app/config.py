# Copyright (c) 2026 Ashutosh Sinha. Proprietary. All rights reserved.
"""Application configuration: config.yaml, overridable by GENUI_APP_<KEY> environment variables (port, host, as_of, seed)."""
from __future__ import annotations

import os
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
VENDOR = ROOT / "vendor"
_EL = sorted(d.name for d in (VENDOR / "drishti-elements").iterdir() if d.is_dir())
ELEMENTS_VERSION = _EL[-1]       # the one folder vendor/drishti-elements/<version> (refresh.py leaves exactly one)


def load() -> dict:
    cfg = yaml.safe_load((ROOT / "config.yaml").read_text(encoding="utf-8")) or {}
    for k in list(cfg):
        v = os.environ.get("GENUI_APP_" + k.upper())
        if v is not None and not isinstance(cfg[k], dict):
            cfg[k] = type(cfg[k])(v) if not isinstance(cfg[k], str) else v
    comp = cfg.get("compiler") or {}
    dr = cfg.get("drishti") or {}
    cfg["drishti"] = {"data_protocol": os.environ.get("GENUI_APP_DRISHTI_DATA_PROTOCOL", dr.get("data_protocol") or ""),
                      "timeout_seconds": float(dr.get("timeout_seconds", 3)), "cache_seconds": float(dr.get("cache_seconds", 60))}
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
    cfg["providers"] = dict(cfg.get("providers") or {})
    cfg["live"] = dict(cfg.get("live") or {})
    return cfg


CONFIG = load()


def public_url() -> str:
    """This application's own address as readers reach it: the public_url setting, else scheme://host:port from the config."""
    return str(CONFIG.get("public_url") or f"{CONFIG.get('scheme', 'http')}://{CONFIG['host']}:{CONFIG['port']}").rstrip("/")
