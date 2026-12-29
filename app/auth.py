# Copyright (c) 2026 Ashutosh Sinha. Proprietary. All rights reserved.
"""Sign-in for the sample: users from config.yaml (auth.users), a signed HttpOnly SameSite=Lax session cookie with an expiry, sign-out, and a
same-origin check on every state-changing request. Standard library only (hmac, secrets, hashlib, base64). The demo credential is plain
text in the config by the owner's choice; it is compared with hmac.compare_digest and never logged or put in a page."""
from __future__ import annotations

import base64
import hashlib
import hmac
import ipaddress
import json
import secrets
import time
from urllib.parse import parse_qs, urlsplit

from .config import CONFIG

COOKIE = "genui_session"
#: reachable without a session: the health probe, the static assets (the sign-in page needs them), the sign-in route itself
OPEN_PREFIXES = ("/static/", "/vendor/")
OPEN_PATHS = ("/healthz", "/login", "/favicon.ico")
SAFE_METHODS = ("GET", "HEAD", "OPTIONS")


def _cfg() -> dict:
    return CONFIG.get("auth") or {}


def _secret() -> bytes:
    s = str(_cfg().get("secret") or "")
    return s.encode() if s else _RANDOM


_RANDOM = secrets.token_bytes(32)


def users() -> list[dict]:
    return [u for u in (_cfg().get("users") or []) if isinstance(u, dict) and u.get("user")]


def minutes() -> int:
    return max(1, int(_cfg().get("session_minutes") or 480))


def secure_cookie() -> bool:
    return bool(_cfg().get("secure_cookie"))


def _address(text: str):
    a = ipaddress.ip_address(text)
    return getattr(a, "ipv4_mapped", None) or a


def _proxy_cfg() -> dict:
    return _cfg().get("trusted_proxy") or {}


def trusted_proxies() -> set:
    """auth.trusted_proxy.addresses: the addresses whose identity header is believed. Empty (as shipped): the feature is off. A value
    that is not an IP address raises ValueError."""
    return {_address(str(a).strip()) for a in (_proxy_cfg().get("addresses") or [])}


trusted_proxies()                                   # a bad address stops the start


def from_trusted_proxy(client) -> bool:
    """True when the connection itself comes from a configured proxy. A port of 0 is an address the server took from a forwarding header
    rather than from the connection, so it is never believed."""
    allowed = trusted_proxies()
    if not allowed or client is None or not client[1]:
        return False
    try:
        return _address(client[0]) in allowed
    except ValueError:
        return False


def proxy_session(client, headers) -> dict | None:
    """The session of a person the sign-in proxy signed in, or None: the peer is not a trusted proxy, or it did not send exactly one
    usable identity header. The role is auth.trusted_proxy.roles[name], else auth.trusted_proxy.default_role."""
    if not from_trusted_proxy(client):
        return None
    cfg = _proxy_cfg()
    values = headers.getlist(str(cfg.get("user_header") or "X-Forwarded-Email"))
    name = values[0].strip() if len(values) == 1 else ""
    if not name or len(name) > 254 or not name.isprintable():
        return None
    role = str((cfg.get("roles") or {}).get(name) or cfg.get("default_role") or "viewer")
    return {"u": name, "d": name, "r": role}


def check_password(user: str, password: str) -> dict | None:
    """The configured user whose name and password both match, in constant time (every user is compared, so timing says nothing)."""
    found = None
    for u in users():
        ok_user = hmac.compare_digest(str(u["user"]).encode(), user.encode())
        ok_pass = hmac.compare_digest(str(u.get("password", "")).encode(), password.encode())
        if ok_user and ok_pass:
            found = u
    return found


def _sign(payload: str) -> str:
    return hmac.new(_secret(), payload.encode(), hashlib.sha256).hexdigest()


def permissions(role: str | None) -> list[str]:
    """What a role may do: the permission names (or families, ``limits.*``; ``*`` is all) that a Sutra's ``requires:`` is answered from."""
    return [str(x) for x in ((_cfg().get("roles") or {}).get(role or "") or [])]


def make_session(user: dict) -> str:
    body = base64.urlsafe_b64encode(json.dumps({"u": user["user"], "d": user.get("display") or user["user"], "r": user.get("role") or "",
                                                "x": int(time.time()) + minutes() * 60, "n": secrets.token_hex(8)}).encode()).decode()
    return body + "." + _sign(body)


def read_session(cookie: str | None) -> dict | None:
    """The session a cookie carries, or None: unsigned, tampered, expired, or for a user no longer in the config."""
    if not cookie or "." not in cookie:
        return None
    body, sig = cookie.rsplit(".", 1)
    if not hmac.compare_digest(sig.encode(), _sign(body).encode()):
        return None
    try:
        data = json.loads(base64.urlsafe_b64decode(body.encode()))
    except (ValueError, TypeError):
        return None
    if not isinstance(data, dict) or int(data.get("x", 0)) < time.time() or not any(u["user"] == data.get("u") for u in users()):
        return None
    return data


def login_token() -> str:
    """The hidden field of the sign-in form: a signed time stamp, so a form posted from elsewhere (or very old) is refused."""
    t = str(int(time.time()))
    return t + "." + _sign("login:" + t)


def login_token_ok(tok: str) -> bool:
    t, _, sig = tok.partition(".")
    return t.isdigit() and hmac.compare_digest(sig.encode(), _sign("login:" + t).encode()) and 0 <= time.time() - int(t) <= 3600


def is_open(path: str) -> bool:
    return path in OPEN_PATHS or path.startswith(OPEN_PREFIXES)


def same_origin(headers, host: str) -> bool:
    """CSRF guard for a state-changing request: a browser sends Origin (or Sec-Fetch-Site) on every cross-site POST. A request with neither
    is not a browser's cross-site post (a script or test client), and the SameSite=Lax cookie is not sent cross-site anyway."""
    origin = headers.get("origin")
    if origin:
        return urlsplit(origin).netloc == host
    site = headers.get("sec-fetch-site")
    return site in (None, "same-origin", "none")


def safe_next(n: str | None) -> str:
    """Where to go after sign-in: a path of this app only (never another site)."""
    return n if n and n.startswith("/") and not n.startswith("//") and "\\" not in n else "/"


def parse_form(body: bytes) -> dict[str, str]:
    return {k: v[0] for k, v in parse_qs(body.decode("utf-8", "replace"), keep_blank_values=True).items()}
