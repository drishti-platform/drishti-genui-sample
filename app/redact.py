# Copyright (c) 2026 Ashutosh Sinha. Proprietary. All rights reserved.
"""Secrets: a key or token is read from the environment variable NAMED in config.yaml, never from the file; every value that was read is
remembered here so `scrub` can blank it out of anything that is shown, traced or logged."""
from __future__ import annotations

import os
import re
import threading
from typing import Any

_SEEN: set[str] = set()
_LOCK = threading.Lock()
_VAR = re.compile(r"\$\{([A-Za-z_][A-Za-z0-9_]*)\}")
MASK = "***"


class SecretError(ValueError):
    """A named environment variable is missing, or a secret was written into the file."""


def env_secret(name: str, what: str) -> str:
    if not name or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", name):
        raise SecretError(f"{what}: give the NAME of an environment variable (for example ANTHROPIC_API_KEY), never the key itself")
    v = os.environ.get(name, "")
    if not v:
        raise SecretError(f"{what}: the environment variable {name} is not set")
    remember(v)
    return v


def remember(value: str) -> None:
    if value and len(value) >= 4:
        with _LOCK:
            _SEEN.add(value)


def expand_header(name: str, template: str) -> str:
    """A header value must come from environment variables: it contains ${VAR} (for example "Bearer ${SAJHA_TOKEN}")."""
    if not _VAR.search(str(template)):
        raise SecretError(f"header {name}: the value must name an environment variable as ${{VAR}} (for example \"Bearer ${{SAJHA_TOKEN}}\"); "
                          "values are never written in the file")
    def sub(m: re.Match) -> str:
        return env_secret(m.group(1), f"header {name}")
    return _VAR.sub(sub, str(template))


def scrub(obj: Any) -> Any:
    """The same structure with every remembered secret replaced; strings and nested lists/dicts are handled."""
    with _LOCK:
        secrets = sorted(_SEEN, key=len, reverse=True)
    if not secrets:
        return obj

    def go(x: Any) -> Any:
        if isinstance(x, str):
            for s in secrets:
                if s in x:
                    x = x.replace(s, MASK)
            return x
        if isinstance(x, dict):
            return {k: go(v) for k, v in x.items()}
        if isinstance(x, (list, tuple)):
            return [go(v) for v in x]
        return x
    return go(obj)


def forget_all() -> None:
    with _LOCK:
        _SEEN.clear()
