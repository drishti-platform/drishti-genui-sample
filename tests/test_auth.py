# Copyright (c) 2026 Ashutosh Sinha. Proprietary. All rights reserved.
"""Sign-in: good and bad, every route behind it, sign-out, the cookie's flags, the same-origin (CSRF) guard, the password in the config."""
import asyncio
import re

import httpx
import yaml
from conftest import ROOT, sign_in


def test_the_demo_credential_is_plain_in_the_config_and_flagged():
    cfg = yaml.safe_load((ROOT / "config.yaml").read_text(encoding="utf-8"))
    assert cfg["auth"]["users"][0]["user"] == "admin" and cfg["auth"]["users"][0]["password"] == "admin123"
    assert "DEMO CREDENTIAL" in (ROOT / "config.yaml").read_text(encoding="utf-8")


def test_the_sign_in_page_says_the_credential_is_a_demo(anon):
    r = anon.get("/login")
    assert r.status_code == 200 and "Demo credential" in r.text and "admin123" in r.text and 'name="token"' in r.text


def test_protected_routes_need_a_session(anon):
    for path in ("/api/config", "/api/examples", "/api/actions", "/api/compiler", "/rdp/data", "/libraries/core.json", "/b/nope/board.json", "/b/nope/events"):
        r = anon.get(path)
        assert r.status_code == 401, path
    for path in ("/api/ask", "/mcp", "/api/compiler"):
        assert anon.post(path, json={}).status_code == 401, path
    r = anon.get("/", headers={"accept": "text/html"})
    assert r.status_code == 303 and r.headers["location"].startswith("/login")
    r = anon.get("/b/x", headers={"accept": "text/html"})
    assert r.status_code == 303


def test_open_routes(anon):
    assert anon.get("/healthz").status_code == 200
    assert anon.get("/static/app.css").status_code == 200
    assert anon.get("/static/vendor/css/drishti_nav.css").status_code == 200
    assert anon.get("/login").status_code == 200


def test_good_sign_in_sets_a_hardened_cookie(anon):
    r = sign_in(anon)
    assert r.status_code == 303 and r.headers["location"] == "/"
    c = r.headers["set-cookie"].lower()
    assert "httponly" in c and "samesite=lax" in c and "max-age=" in c and "path=/" in c
    assert "admin123" not in r.headers["set-cookie"]
    assert anon.get("/api/config").json()["user"] == "admin"
    home = anon.get("/", headers={"accept": "text/html"})
    assert home.status_code == 200 and "tbar" in home.text and "Sign out" in home.text and "site-footer" in home.text


def test_bad_sign_in(anon):
    for user, pw in (("admin", "wrong"), ("nobody", "admin123"), ("", "")):
        r = sign_in(anon, user, pw)
        assert r.status_code == 401 and "Wrong user or password" in r.text and "set-cookie" not in r.headers
        assert "admin123" not in r.text.split("Demo credential")[0]
    assert anon.get("/api/config").status_code == 401


def test_sign_in_form_token_is_required(anon):
    r = anon.post("/login", data={"user": "admin", "password": "admin123", "token": "1.bad", "next": "/"})
    assert r.status_code == 200 and "expired" in r.text and "set-cookie" not in r.headers


def test_next_is_this_app_only(anon):
    tok = re.search(r'name="token" value="([^"]+)"', anon.get("/login").text).group(1)
    r = anon.post("/login", data={"user": "admin", "password": "admin123", "token": tok, "next": "//evil.example/x"})
    assert r.headers["location"] == "/"


def test_tampered_or_expired_cookie_is_refused(served):
    from app import auth
    with httpx.Client(base_url=served) as c:
        sign_in(c)
        good = c.cookies.get(auth.COOKIE)
        for bad in (good[:-2] + "00", "x." + good.split(".", 1)[1], "garbage", good.split(".")[0]):
            c2 = httpx.Client(base_url=served, cookies={auth.COOKIE: bad})
            assert c2.get("/api/config").status_code == 401
        import base64, json, time
        body = base64.urlsafe_b64encode(json.dumps({"u": "admin", "d": "admin", "x": int(time.time()) - 5, "n": "0"}).encode()).decode()
        expired = body + "." + auth._sign(body)                   # correctly signed, but its time has passed
        assert httpx.Client(base_url=served, cookies={auth.COOKIE: expired}).get("/api/config").status_code == 401


def test_sign_out_ends_the_session(served):
    with httpx.Client(base_url=served) as c:
        sign_in(c)
        assert c.get("/api/config").status_code == 200
        r = c.post("/logout")
        assert r.status_code == 303 and r.headers["location"] == "/login"
        assert "max-age=0" in r.headers["set-cookie"].lower() or "expires=" in r.headers["set-cookie"].lower()
        assert c.get("/api/config").status_code == 401


def test_cross_site_posts_are_refused(client):
    for path in ("/api/ask", "/mcp", "/logout", "/api/compiler"):
        r = client.post(path, json={"question": "x"}, headers={"origin": "http://evil.example"})
        assert r.status_code == 403, path
        r = client.post(path, json={"question": "x"}, headers={"sec-fetch-site": "cross-site"})
        assert r.status_code == 403, path
    ok = client.post("/api/ask", json={"question": ""}, headers={"origin": str(client.base_url).rstrip("/")})
    assert ok.status_code == 400                                     # same origin passes the guard (and the empty question is its own error)


def test_security_headers_on_every_answer(anon, client):
    for r in (anon.get("/login"), anon.get("/healthz"), anon.get("/api/config"), client.get("/", headers={"accept": "text/html"})):
        assert r.headers["x-content-type-options"] == "nosniff"
    csp = client.get("/", headers={"accept": "text/html"}).headers["content-security-policy"]
    assert "script-src 'self'" in csp and "unsafe-eval" not in csp and "http" not in csp.replace("'self'", "")


def test_the_password_is_never_logged(served, caplog):
    with caplog.at_level("DEBUG"):
        with httpx.Client(base_url=served) as c:
            sign_in(c, "admin", "wrong-secret-xyz")
    assert "wrong-secret-xyz" not in caplog.text and "admin123" not in caplog.text


# ---- single sign-on behind a sign-in proxy (auth.trusted_proxy) ----------------------------------------------------------------------
PROXY = ("192.0.2.10", 40000)
WHO = {"X-Forwarded-Email": "alice@example.com"}


def _get(peer, path="/api/config", headers=WHO):
    """One request to the app as a connection from `peer` would make it."""
    from app.main import app

    async def call():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app, client=peer), base_url="http://app.example.com") as c:
            return await c.get(path, headers=headers)

    return asyncio.run(call())


def _proxied(monkeypatch, **extra):
    from app.config import CONFIG
    monkeypatch.setitem(CONFIG["auth"], "trusted_proxy", {"addresses": [PROXY[0]], "default_role": "viewer", **extra})


def test_single_sign_on_is_off_as_shipped():
    cfg = yaml.safe_load((ROOT / "config.yaml").read_text(encoding="utf-8"))
    assert cfg["auth"]["trusted_proxy"]["addresses"] == []
    for peer in (PROXY, ("127.0.0.1", 40000)):
        assert _get(peer).status_code == 401


def test_a_trusted_proxy_signs_the_person_in(monkeypatch):
    _proxied(monkeypatch)
    r = _get(PROXY)
    assert r.status_code == 200 and r.json()["user"] == "alice@example.com" and r.json()["role"] == "viewer"
    assert _get(PROXY, "/login").status_code == 303
    _proxied(monkeypatch, roles={"alice@example.com": "admin"})
    assert _get(PROXY).json()["role"] == "admin"


def test_the_same_headers_from_anyone_else_are_ignored(monkeypatch):
    _proxied(monkeypatch)
    for peer in (("192.0.2.11", 40000), ("127.0.0.1", 40000), (PROXY[0], 0)):       # port 0: an address taken from a forwarding header
        assert _get(peer).status_code == 401, peer
    assert _get(("192.0.2.11", 40000), headers={**WHO, "X-Forwarded-For": PROXY[0]}).status_code == 401
    assert _get(PROXY, headers={}).status_code == 401                               # the proxy without a name: the ordinary sign-in
