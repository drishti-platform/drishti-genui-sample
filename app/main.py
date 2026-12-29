# Copyright (c) 2026 Ashutosh Sinha. Proprietary. All rights reserved.
"""The FastAPI application: the page, the mock MCP endpoint, the mock agent's /api/ask, the boards (SSE) and the Data Protocol host."""
from __future__ import annotations

import asyncio
import contextlib
import json
import queue
import re
import threading
from pathlib import Path
from urllib.parse import quote
from typing import Any

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles

from . import __version__, activity, dpclient, ticks, agent, auth, compiler, entities, expand, fragments_api, mcp, stream, web
from .config import CONFIG, ELEMENTS_VERSION, ROOT, VENDOR

mcp.setup()

from drishti_rachana.adapters.fastapi import RachanaRouter  # noqa: E402
from drishti_rachana_genui import boards as kit_boards, catalogue as kit_catalogue, links as kit_links  # noqa: E402
from drishti_rachana_genui.settings import settings as kit_settings  # noqa: E402

from . import planner, streams, views  # noqa: E402

STATIC = ROOT / "static"
HOST = views.BankHost()


def _stream_rpc():
    """The MCP function the live feeds are read through: this app's own mock tools (builtin), or a client of its own to the remote MCP server (its own
    session, so a long wait of a feed never holds the agent's calls)."""
    from . import mcpclient
    c = CONFIG.get("mcp") or {}
    return mcp.handle_rpc if c.get("mode", "builtin") == "builtin" else mcpclient.build(c).rpc


if streams.enabled():
    streams.setup(HOST, _stream_rpc())

CSP = ("default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; font-src 'self' data:; "
       "connect-src 'self'; worker-src 'self' blob:; base-uri 'none'; form-action 'self'; frame-ancestors 'none'; object-src 'none'")


TRUSTED_TYPES = str((CONFIG.get("security") or {}).get("trusted_types", "report")).lower()      # enforce | report | off (config.yaml security.trusted_types)
TT_DIRECTIVE = "require-trusted-types-for 'script'; trusted-types drishti-elements"        # Drishti Elements' one policy name (TRUSTED_POLICY of drishti-kernel)


SHUTDOWN = threading.Event()             # set when the process is told to stop: every SSE generator ends at its next turn (run.py sets it from the signal)


@contextlib.asynccontextmanager
async def lifespan(app: FastAPI):
    async def ticker() -> None:
        while True:
            await asyncio.sleep(2.0)
            HOST.tick()
    tasks = [asyncio.create_task(ticker())]
    if HOST.ticks_cfg["enabled"]:
        tasks.append(asyncio.create_task(HOST.ticker.run()))            # the ticking tables (app/ticks.py), at ticks.ticks_per_second
    if (CONFIG["compiler"].get("cache") or {}).get("prewarm", True):
        threading.Thread(target=planner.prewarm, name="prewarm", daemon=True).start()     # compile the gallery examples in the background
    yield
    SHUTDOWN.set()
    if streams.FEEDS is not None:
        streams.FEEDS.stop()                                            # close the upstream subscriptions
    for t in tasks:
        t.cancel()


app = FastAPI(title=CONFIG["product"], lifespan=lifespan, docs_url=None, redoc_url=None)

HOST.base = mcp.DATA_BASE                # the base document names {base}/links, so a reader finds the link map from it
HOST.set_links(lambda origin: kit_links.document(origin or ""))     # the kit's registry (entities.register_links), as describe_links answers it


def origin_of(request: Request) -> str:
    """The origin this reader reached the app at (the link map's base: its addresses are this app's own pages)."""
    return f"{request.url.scheme}://{request.headers.get('host') or request.url.netloc}"


@app.get(mcp.DATA_BASE + "/links")
async def rdp_links(request: Request) -> Response:
    """The link map of this data host (PROTOCOL 4.1): where a record of each kind opens, with ETag and 304."""
    r = HOST.handle("GET", "/links", headers=dict(request.headers), caller=origin_of(request))
    return Response(r.body, status_code=r.status, media_type=r.content_type, headers=r.headers)


@app.get("/api/links")
async def api_links(request: Request) -> Response:
    """Drishti's own link map for the kinds this host declares (only when drishti.data_protocol is set and its /links answers): the page
    resolves a link with it first and with the host's map otherwise. No Drishti (or none answering): a valid map with no kinds, so every
    kind falls to the sample's own page and the browser sees no failed request."""
    doc = await asyncio.to_thread(entities.drishti_map)
    if doc is None:
        doc = {"links": 1, "version": "none", "base": origin_of(request), "kinds": {}}
    return JSONResponse(doc, headers={"Cache-Control": "private, max-age=60"})


@app.get("/api/links/kinds")
async def api_link_kinds(request: Request) -> Response:
    """links.kinds of the config: {kind: address template}, the per-kind targets that win over Drishti's map and this app's own pages."""
    return JSONResponse(entities.link_overrides(origin_of(request)), headers={"Cache-Control": "private, max-age=60"})


@app.get("/api/drishti/status")
async def drishti_status() -> Response:
    """{configured, ok, message}: whether the configured Drishti answers (the token is never in it)."""
    await asyncio.to_thread(dpclient.banner)
    return JSONResponse(dpclient.status(), headers={"Cache-Control": "no-store"})


@app.get("/e/{kind}/{ident:path}")
async def entity_page(kind: str, ident: str, request: Request) -> Response:
    """The detail page of a record, for when no Drishti page opens it: the mock data's own fields."""
    rec = entities.record(kind, ident)
    if rec is None:
        return JSONResponse({"error": "no such record"}, status_code=404)
    return render(request, "entity.html", kind=kind, kind_title=entities.KINDS.get(kind, kind), ident=ident, rec=rec)


rdp = RachanaRouter()
rdp.host = HOST                       # the Data Protocol routes (/data, /data/tables/<t>/query, /data/changes) over the bank's views
app.include_router(rdp, prefix="/rdp")

from perf import hooks as perf_hooks  # noqa: E402  (measurement only: /api/perf/last and the Server-Timing header)
perf_hooks.install(app)


@app.middleware("http")
async def gate(request: Request, call_next):
    """Everything but the health probe, the static assets and the sign-in route needs a signed-in session; a state-changing request must
    also be same-origin (the CSRF guard). Registered before `headers`, so `headers` wraps it and the refusals carry the headers too."""
    path = request.url.path
    if request.method not in auth.SAFE_METHODS and not auth.same_origin(request.headers, request.headers.get("host", "")):
        return JSONResponse({"error": "cross-site request refused"}, status_code=403)
    if auth.is_open(path):
        return await call_next(request)
    session = auth.proxy_session(request.client, request.headers) or auth.read_session(request.cookies.get(auth.COOKIE))
    if auth.from_trusted_proxy(request.client) and request.headers.get("x-forwarded-proto") in ("http", "https"):
        request.scope["scheme"] = request.headers["x-forwarded-proto"]      # the proxy ends TLS: this app's own addresses say https
    if session is None:
        if request.method == "GET" and "text/html" in request.headers.get("accept", ""):
            return RedirectResponse("/login?next=" + quote(path), status_code=303)
        return JSONResponse({"error": "sign in required"}, status_code=401)
    request.state.session = session
    return await call_next(request)


@app.middleware("http")
async def headers(request: Request, call_next):
    resp = await call_next(request)
    resp.headers.setdefault("X-Content-Type-Options", "nosniff")
    resp.headers.setdefault("Referrer-Policy", "same-origin")
    ctype = resp.headers.get("content-type", "")
    if ctype.startswith("text/html"):
        resp.headers["Content-Security-Policy"] = CSP + ("; " + TT_DIRECTIVE if TRUSTED_TYPES == "enforce" else "")      # Elements 3.8.1: every HTML sink goes through its one policy
        if TRUSTED_TYPES == "report":
            resp.headers["Content-Security-Policy-Report-Only"] = TT_DIRECTIVE
        resp.headers["Cache-Control"] = "no-store"
    return resp


def render(request: Request, name: str, **extra) -> HTMLResponse:
    s = getattr(request.state, "session", None)
    return HTMLResponse(web.render(name, s, **extra))


@app.get("/login")
async def login_page(request: Request, next: str = "/") -> Response:
    if auth.proxy_session(request.client, request.headers) or auth.read_session(request.cookies.get(auth.COOKIE)):
        return RedirectResponse(auth.safe_next(next), status_code=303)
    return render(request, "login.html", next=auth.safe_next(next), token=auth.login_token())


@app.post("/login")
async def login_submit(request: Request) -> Response:
    form = auth.parse_form(await request.body())
    nxt = auth.safe_next(form.get("next"))
    if not auth.login_token_ok(form.get("token", "")):
        return render(request, "login.html", next=nxt, token=auth.login_token(), error="The sign-in form expired: try again.")
    user = auth.check_password(form.get("user", ""), form.get("password", ""))
    if user is None:
        await asyncio.sleep(0.5)                     # a wrong guess costs time
        resp = render(request, "login.html", next=nxt, token=auth.login_token(), error="Wrong user or password.", user_value=form.get("user", "")[:64])
        resp.status_code = 401
        return resp
    resp = RedirectResponse(nxt, status_code=303)
    resp.set_cookie(auth.COOKIE, auth.make_session(user), max_age=auth.minutes() * 60, httponly=True, samesite="lax", secure=auth.secure_cookie(), path="/")
    return resp


@app.post("/logout")
async def logout() -> Response:
    resp = RedirectResponse("/login", status_code=303)
    resp.delete_cookie(auth.COOKIE, path="/", httponly=True, samesite="lax")
    return resp


@app.get("/")
async def index(request: Request) -> HTMLResponse:
    return render(request, "index.html", ask=True)


@app.get("/fragments")
async def fragments_page(request: Request) -> HTMLResponse:
    return render(request, "fragments.html")


@app.get("/api/fragments")
async def api_fragments() -> dict:
    return fragments_api.listing()


@app.get("/api/fragments/{library}/{name}/example")
async def api_fragment_example(library: str, name: str) -> Response:
    ex = fragments_api.example(library, name)
    return JSONResponse(ex) if ex else JSONResponse({"error": "no such example"}, status_code=404)


@app.get("/healthz")
async def healthz() -> dict:
    return {"ok": True, "compiler": compiler.status()}


@app.get("/api/config")
async def api_config(request: Request) -> dict:
    return {"product": CONFIG["product"], "version": __version__, "tagline": CONFIG["tagline"], "bank": CONFIG["bank"], "as_of": CONFIG["as_of"],
            "elements": ELEMENTS_VERSION, "user": request.state.session["u"], "role": request.state.session.get("r", ""),
            "permissions": auth.permissions(request.state.session.get("r")), "compiler": compiler.status()}


@app.get("/api/live")
async def api_live() -> dict:
    """The ticking data: whether it runs, its rate, the ticks generated so far and how many readers follow the ticking tables right now."""
    h = HOST
    return {"enabled": bool(h.ticks_cfg["enabled"]), "ticks_per_second": h.ticks_cfg["ticks_per_second"], "ticks": h.ticker.count,
            "readers": sum(len(h.tables[n].subs) for n in ticks.TABLES), "by_table": {n: len(h.tables[n].subs) for n in ticks.TABLES if h.tables[n].subs}}


@app.get("/api/streams")
async def api_streams(board: str = "") -> dict:
    """The live feeds this app follows from MCP streaming tools (all, or one board's): state live / waiting / stale / off with the reason, readers."""
    return streams.status(board or None)


@app.get("/api/compiler")
async def api_compiler() -> dict:
    return compiler.status()


@app.post("/api/compiler")
async def api_compiler_set(request: Request) -> JSONResponse:
    """The settings panel: switch where check_sutra compiles (v8, browser or auto) at run time."""
    body = await request.json()
    try:
        return JSONResponse(await asyncio.to_thread(compiler.configure, str(body.get("server", ""))))
    except ValueError as e:
        return JSONResponse({"error": str(e)}, status_code=400)


@app.get("/api/compiler/requests")
async def api_compiler_requests(request: Request) -> Response:
    """Server-Sent Events: compile requests for the page (compiler.server = browser); the page answers at POST /api/compiler/result."""
    q = compiler.BROKER.subscribe()

    async def frames():
        loop = asyncio.get_running_loop()
        try:
            yield ": ready\n\n"
            while not SHUTDOWN.is_set() and not await request.is_disconnected():
                try:
                    msg = await loop.run_in_executor(None, lambda: q.get(timeout=1))
                    yield f"event: compile\ndata: {json.dumps(msg)}\n\n"
                except queue.Empty:
                    yield ": keep-alive\n\n"
        finally:
            compiler.BROKER.unsubscribe(q)
    return StreamingResponse(frames(), media_type="text/event-stream", headers={"Cache-Control": "no-store"})


@app.post("/api/compiler/result")
async def api_compiler_result(request: Request) -> dict:
    body = await request.json()
    return {"accepted": compiler.BROKER.post(str(body.get("id", "")), body.get("result"))}


@app.get("/api/examples")
async def api_examples() -> dict:
    return {"examples": planner.ladder()}


@app.post("/mcp")
async def mcp_endpoint(request: Request) -> Response:
    try:
        msg = await request.json()
    except ValueError:
        return JSONResponse({"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "Parse error"}})
    if isinstance(msg, list):
        results = [await asyncio.to_thread(mcp.handle_rpc, m) for m in msg]
        out = [r for r in results if r is not None]
        return JSONResponse(out) if out else Response(status_code=202)
    res = await asyncio.to_thread(mcp.handle_rpc, msg)
    return JSONResponse(res) if res is not None else Response(status_code=202)


@app.post("/api/ask")
async def api_ask(request: Request) -> JSONResponse:
    body = await request.json()
    q = str(body.get("question", "")).strip()[:500]
    if not q:
        return JSONResponse({"error": "ask a question"}, status_code=400)
    ask_id = re.sub(r"[^A-Za-z0-9_-]", "", str(body.get("ask_id") or ""))[:40] or None       # the page's id for this question: its activity stream is /api/ask/<id>/events
    if ask_id:
        activity.HUB.start(ask_id)
    activity.HUB.emit(ask_id, {"kind": "stage", "text": "Understanding the question\u2026"})
    try:
        out = await asyncio.to_thread(agent.ask, q, str(body.get("session", "default"))[:64], body.get("example"), ask_id)
    except Exception as e:  # noqa: BLE001 - the stream must end
        stream.fail(ask_id, str(e))
        activity.HUB.finish(ask_id, False, error=str(e))
        raise
    if not out.get("ok"):
        stream.fail(ask_id, str(out.get("error") or ""))                         # the words of the failure, drawn in the stream's place
    activity.HUB.finish(ask_id, bool(out.get("ok")), str(out.get("title") or ""), str(out.get("error") or ""))
    return JSONResponse(out)


@app.get("/api/ask/{ask_id}/events")
async def api_ask_events(ask_id: str, request: Request) -> Response:
    """Server-Sent Events: each step of the agent for this question, the moment it happens (activity.py); ends with a `done` event."""
    ask_id = re.sub(r"[^A-Za-z0-9_-]", "", ask_id)[:40]
    it = activity.HUB.stream(ask_id, stop=SHUTDOWN.is_set, heartbeat=1.0)

    async def frames():
        loop = asyncio.get_running_loop()
        try:
            while not SHUTDOWN.is_set() and not await request.is_disconnected():
                frame = await loop.run_in_executor(None, next, it, None)
                if frame is None:
                    return
                yield frame
        finally:
            try:
                it.close()
            except ValueError:            # a read still waiting in the executor holds the generator: it ends by itself at the next heartbeat
                pass
    return StreamingResponse(frames(), media_type="text/event-stream", headers={"Cache-Control": "no-store"})


def _admin_only(request: Request) -> bool:
    return (request.state.session.get("r") or "") == "admin"


@app.get("/admin")
async def admin_page(request: Request) -> Response:
    if not _admin_only(request):
        return JSONResponse({"error": "administrators only"}, status_code=403)
    return render(request, "admin.html")


@app.get("/api/admin/status")
async def api_admin_status(request: Request) -> JSONResponse:
    """The active agent, model and MCP server and their health (a ping; no model call). Names of environment variables, never their values."""
    if not _admin_only(request):
        return JSONResponse({"error": "administrators only"}, status_code=403)
    return JSONResponse(await asyncio.to_thread(agent.status))


@app.post("/api/actions/{name}")
async def api_action(name: str, request: Request) -> dict:
    """Host actions a board hands over (Acknowledge, Raise to risk manager ...): mocked, they only answer and are remembered."""
    try:
        body = await request.json()
    except ValueError:
        body = {}
    return planner.record_action(name, body if isinstance(body, dict) else {})


@app.post("/api/forms/{board_id}/{panel}")
async def api_form(board_id: str, panel: str, request: Request) -> dict:
    """The mock backend's side of a form a board posts (host.post): its business rules, answered as the FormAnswer's parts (outcome, problems,
    notice). The compiler's own checks and the effects come from the page's runtime; the backend adds what only it knows."""
    try:
        body = await request.json()
    except ValueError:
        body = {}
    values = body.get("values") if isinstance(body, dict) and isinstance(body.get("values"), dict) else {}
    problems = []
    note = str(values.get("note", "")).strip()
    if "note" in values and len(note) < 10:
        problems.append({"field": "note", "message": "Say a little more: the risk manager needs at least 10 characters.", "severity": "error"})
    if values.get("severity") == "Today" and "note" in values and len(note) > 300:
        problems.append({"message": "An urgent note is read on a phone: keep it under 300 characters.", "severity": "warn"})
    if any(p["severity"] == "error" for p in problems):
        return {"outcome": "refused", "problems": problems}
    planner.record_action("form:" + panel, {"board": board_id, "values": values})
    return {"outcome": "sent", "notice": {"text": "Note recorded for the risk manager (mock: nothing outside this demo was changed)", "tone": "ok"}}


@app.get("/api/actions")
async def api_actions() -> dict:
    return {"actions": planner.ACTIONS[-50:]}


# ---- boards ---------------------------------------------------------------------------------------------------
@app.get("/b/{board_id}")
async def board_page(board_id: str, request: Request) -> Response:
    if kit_boards.STORE.get(board_id) is None:
        return JSONResponse({"error": "no such board (it may have expired)"}, status_code=404)
    return render(request, "board.html")


@app.get("/b/{board_id}/board.json")
async def board_json(board_id: str) -> Response:
    b = kit_boards.STORE.get(board_id)
    return JSONResponse(b.message()) if b else JSONResponse({"error": "no such board"}, status_code=404)


@app.get("/b/{board_id}/anatomy")
async def board_anatomy(board_id: str) -> Response:
    """The raw views of a board: its Sutra as written and expanded (the fragments written out), the data entries and each panel's piece of both."""
    b = kit_boards.STORE.get(board_id)
    if b is None:
        return JSONResponse({"error": "no such board"}, status_code=404)
    cat = kit_catalogue.load(kit_settings().libraries)
    return JSONResponse({**expand.anatomy(b.sutra, cat), "version": b.version, "title": b.title})


@app.get("/b/{board_id}/events")
async def board_events(board_id: str, request: Request) -> Response:
    b = kit_boards.STORE.get(board_id)
    if b is None:
        return JSONResponse({"error": "no such board"}, status_code=404)
    q: queue.Queue = queue.Queue()
    with kit_boards.STORE.lock:
        b.subscribers.append(q)
        q.put(b.message())

    async def frames():
        loop = asyncio.get_running_loop()
        try:
            while not SHUTDOWN.is_set() and not await request.is_disconnected():
                try:
                    msg = await loop.run_in_executor(None, lambda: q.get(timeout=1))
                    yield f"event: {'stream' if msg.get('type') == 'stream' else 'board'}\nid: {msg['version']}\ndata: {json.dumps(msg)}\n\n"
                except queue.Empty:
                    yield ": keep-alive\n\n"
        finally:
            with kit_boards.STORE.lock:
                if q in b.subscribers:
                    b.subscribers.remove(q)
    return StreamingResponse(frames(), media_type="text/event-stream", headers={"Cache-Control": "no-store"})


@app.get("/libraries/{name}.json")
async def library(name: str) -> Response:
    cat = kit_catalogue.load(kit_settings().libraries)
    if name not in cat.libraries:
        return JSONResponse({"error": "no such library"}, status_code=404)
    return JSONResponse(cat.library_files([name]))


class RevalidatingStaticFiles(StaticFiles):
    """StaticFiles that makes the browser revalidate (etag, 304) on every load: a re-vendored bundle is never served stale from a heuristic cache."""

    def file_response(self, *args, **kwargs):
        resp = super().file_response(*args, **kwargs)
        resp.headers["Cache-Control"] = "no-cache"
        return resp


app.mount("/static/vendor", RevalidatingStaticFiles(directory=VENDOR / "drishti-console-look"), name="console-look")   # before /static: the console sheets name their fonts here
app.mount("/static", RevalidatingStaticFiles(directory=STATIC), name="static")
app.mount("/vendor", RevalidatingStaticFiles(directory=VENDOR), name="vendor")
