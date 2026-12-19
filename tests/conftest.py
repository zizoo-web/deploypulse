"""Shared test setup.

- CHECK_INTERVAL=0 turns off the background checker, so tests decide when checks run.
- fake_site starts a tiny local web server, so tests never depend on real websites.
"""
import os
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

os.environ["CHECK_INTERVAL"] = "0"
os.environ["SLOW_SECONDS"] = "0.5"


class FakeSite(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/slow":
            time.sleep(0.8)                 # slower than SLOW_SECONDS
        code = 500 if self.path == "/broken" else 200
        self.send_response(code)
        self.end_headers()
        self.wfile.write(b"fake site")

    def log_message(self, *args):           # keep test output clean
        pass


@pytest.fixture(scope="session")
def fake_site():
    server = ThreadingHTTPServer(("127.0.0.1", 0), FakeSite)   # port 0 = any free port
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_port}"
    server.shutdown()
