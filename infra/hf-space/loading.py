"""Placeholder on the app port while the graph loads: every request gets 503 {"status": "loading"}."""

import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

BODY = json.dumps(
    {"status": "loading", "error": "loading", "message": "The evidence graph is loading."}
).encode()


class LoadingHandler(BaseHTTPRequestHandler):
    def _reply(self) -> None:
        self.send_response(503)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(BODY)))
        self.send_header("Retry-After", "30")
        self.send_header("Cache-Control", "no-store")
        origins = os.environ.get("CORROBORATE_WEB_ORIGINS", "")
        origin = self.headers.get("Origin", "")
        if origin and origin in {o.strip() for o in origins.split(",")}:
            self.send_header("Access-Control-Allow-Origin", origin)
            self.send_header("Vary", "Origin")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(BODY)

    do_GET = do_POST = do_HEAD = do_OPTIONS = _reply

    def log_message(self, format: str, *args: object) -> None:  # noqa: A002 - stdlib signature
        pass


if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", int(os.environ.get("PORT", "7860"))), LoadingHandler).serve_forever()  # noqa: S104 - the Space proxy is the only route in
