# Copyright (c) 2026 Ashutosh Sinha. Proprietary. All rights reserved.
"""A stop takes seconds, not the time systemd waits: SIGTERM ends the open SSE streams (app.main.SHUTDOWN) and uvicorn exits."""
import os
import signal
import socket
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def test_sigterm_ends_open_streams_quickly():
    import httpx
    port = _port()
    env = dict(os.environ, GENUI_APP_PORT=str(port), GENUI_APP_HOST="127.0.0.1", GENUI_APP_COMPILER_PREWARM="false",
               GENUI_APP_COMPILER_SERVER="browser")
    proc = subprocess.Popen([sys.executable, "run.py"], cwd=ROOT, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        for _ in range(150):
            try:
                socket.create_connection(("127.0.0.1", port), timeout=0.2).close()
                break
            except OSError:
                time.sleep(0.1)
        base = f"http://127.0.0.1:{port}"
        c = httpx.Client(base_url=base, timeout=30)
        import re
        tok = re.search(r'name="token" value="([^"]+)"', c.get("/login").text).group(1)
        assert c.post("/login", data={"user": "admin", "password": "admin123", "token": tok, "next": "/"}).status_code == 303
        streams = [c.stream("GET", "/api/compiler/requests"), c.stream("GET", "/api/ask/shutdown-test/events")]
        resp = [s.__enter__() for s in streams]
        assert all(r.status_code == 200 for r in resp)
        t0 = time.time()
        proc.send_signal(signal.SIGTERM)
        proc.wait(timeout=15)
        assert time.time() - t0 < 12
    finally:
        if proc.poll() is None:
            proc.kill()
