# Copyright (c) 2026 Ashutosh Sinha. Proprietary. All rights reserved.
"""Shared fixtures: the application served on a free port for the whole session, a stand-in for the browser's compile, and Node when there is one."""
import os
import shutil
import socket
import sys
import threading
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(Path(__file__).resolve().parent)]


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


PORT = _free_port()
os.environ["GENUI_APP_PORT"] = str(PORT)
os.environ.setdefault("GENUI_APP_ACTIVITY_DELAY_MS", "0")          # no pause between the mock agent's steps (a test of the sidebar sets planner.STEP_DELAY)
os.environ.setdefault("GENUI_APP_COMPILER_PREWARM", "false")      # no background compile of the gallery in tests (a test that wants it calls planner.prewarm)
os.environ.setdefault("GENUI_APP_COMPILER_SERVER", "browser")      # the default interpreter has no mini-racer; v8 tests skip themselves

HAVE_NODE = shutil.which("node") is not None
needs_node = pytest.mark.skipif(not HAVE_NODE, reason="Node.js is not installed: it stands in for the browser's compile in these tests")


def _mini_racer() -> bool:
    try:
        import py_mini_racer  # noqa: F401
        return True
    except ImportError:
        return False


needs_v8 = pytest.mark.skipif(not _mini_racer(), reason="NEED mini-racer: mini-racer not installed: owner decides the test interpreter (the v8 compiler mode cannot run)")


@pytest.fixture(scope="session")
def served():
    import uvicorn
    from app.main import app
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=PORT, log_level="warning"))
    t = threading.Thread(target=server.run, daemon=True)
    t.start()
    for _ in range(100):
        try:
            socket.create_connection(("127.0.0.1", PORT), timeout=0.2).close()
            break
        except OSError:
            time.sleep(0.1)
    yield f"http://127.0.0.1:{PORT}"
    server.should_exit = True
    t.join(timeout=5)


def sign_in(c, user="admin", password="admin123"):
    """Sign in through the real form (token and all); returns the response of the POST."""
    import re
    tok = re.search(r'name="token" value="([^"]+)"', c.get("/login").text).group(1)
    return c.post("/login", data={"user": user, "password": password, "token": tok, "next": "/"})


@pytest.fixture(scope="session")
def client(served):
    import httpx
    with httpx.Client(base_url=served, timeout=30) as c:
        assert sign_in(c).status_code == 303
        yield c


@pytest.fixture()
def anon(served):
    import httpx
    with httpx.Client(base_url=served, timeout=30) as c:
        yield c


@pytest.fixture(scope="session")
def node_engine():
    if not HAVE_NODE:
        pytest.skip("Node.js is not installed")
    from node_engine import NodeEngine
    e = NodeEngine()
    yield e
    e.close()


class FakePage:
    """The browser's part of compiler.server = browser, in a thread: subscribes as a page would, compiles each request on the same
    bundle through Node and posts the verdict back (what static/compile-agent.js does in a real page)."""

    def __init__(self, engine):
        from app import compiler, mcp  # noqa: F401
        from drishti_rachana_genui import catalogue
        from drishti_rachana_genui.settings import settings
        self.compiler, self.engine, self.stop = compiler, engine, False
        self.catalogue = lambda: catalogue.load(settings().libraries)
        self.q = compiler.BROKER.subscribe()
        self.seen: list = []
        self.t = threading.Thread(target=self.run, daemon=True)
        self.t.start()

    def run(self):
        import queue
        while not self.stop:
            try:
                m = self.q.get(timeout=0.2)
            except queue.Empty:
                continue
            req = dict(m["request"])
            if m["fn"] == "check":
                res = self.engine.check(req["sutra"], req.get("file", "x.sutra.yaml"), req.get("since"), self.catalogue().library_files(m["libraries"]) if m["libraries"] else None)
            else:
                res = {"problems": self.engine.doc_lint(req["text"], req.get("file", "x"), req.get("kind"), req.get("severity"))}
            self.seen.append(m["fn"])
            self.compiler.BROKER.post(m["id"], res)

    def close(self):
        self.stop = True
        self.compiler.BROKER.unsubscribe(self.q)


@pytest.fixture()
def fake_page(node_engine):
    p = FakePage(node_engine)
    yield p
    p.close()


@pytest.fixture(scope="session")
def stream_engine():
    """The compiler on V8 with the vendored bundle's `rachana.stream` (Rachana 1.6.0: Core's StreamAssembler): the real engine, no stand-in."""
    from app import compiler
    if not compiler.v8_available():
        pytest.skip("NEED mini-racer: mini-racer not installed: owner decides the test interpreter")
    from drishti_rachana.engine import Rachana
    e = compiler.SharedV8(Rachana(bundle_dir=compiler.BUNDLE_DIR))
    if not hasattr(e._r, "stream"):
        pytest.skip("the vendored Rachana bundle has no rachana.stream")
    return e


@pytest.fixture()
def framed(stream_engine, monkeypatch):
    """The kit's engine slot answers framed streaming (begin_ui, add_panel, end_ui) for the test; nothing stays open after it."""
    from app import mcp
    from drishti_rachana_genui import boards, checker
    mcp.setup()
    monkeypatch.setattr(checker, "engine", lambda: stream_engine)
    yield stream_engine
    boards.STORE.streams.clear()
