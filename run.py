#!/usr/bin/env python3
# Copyright (c) 2026 Ashutosh Sinha. Proprietary. All rights reserved.
"""Start the sample application:  python run.py [--port 8765] [--host 127.0.0.1] [--compiler v8|browser|auto]

The port and host default to config.yaml (8765, 127.0.0.1); GENUI_APP_PORT / GENUI_APP_HOST / GENUI_APP_COMPILER_SERVER override the file."""
import argparse
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))


def main() -> int:
    ap = argparse.ArgumentParser(description="GenUI sample application")
    ap.add_argument("--port", type=int)
    ap.add_argument("--host")
    ap.add_argument("--compiler", choices=("v8", "browser", "auto"), help="where check_sutra compiles (config.yaml compiler.server)")
    a = ap.parse_args()
    if a.port:
        os.environ["GENUI_APP_PORT"] = str(a.port)
    if a.host:
        os.environ["GENUI_APP_HOST"] = a.host
    if a.compiler:
        os.environ["GENUI_APP_COMPILER_SERVER"] = a.compiler
    from app import auth
    from app.config import CONFIG, public_url
    import uvicorn
    print(f"{CONFIG['product']}: {public_url()}/  (Ctrl-C to stop)", flush=True)
    from app.main import app, SHUTDOWN

    class Server(uvicorn.Server):
        def handle_exit(self, sig, frame):          # SIGTERM / Ctrl-C: end the open SSE streams first, or uvicorn waits on them
            SHUTDOWN.set()
            super().handle_exit(sig, frame)

    Server(uvicorn.Config(app, host=str(CONFIG["host"]), port=int(CONFIG["port"]), log_level="warning", proxy_headers=not auth.trusted_proxies(),
                          timeout_graceful_shutdown=int(CONFIG.get("shutdown_timeout", 5)))).run()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
