"""Tiny demo web app (Python standard library only).

  /         HTML page showing which build is running and in which environment
  /healthz  JSON health check used by the Kargo verification (AnalysisTemplate)

APP_VERSION and GIT_SHA are baked into the image at build time. APP_ENV is set
per environment by the Kustomize overlay.

To demo a failed verification, add a file named BREAK_HEALTHCHECK next to this
one and push. That build's /healthz returns 503, so its verification fails in
dev and the build can't move on.
"""

import html
import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

VERSION = os.environ.get("APP_VERSION", "unknown")
GIT_SHA = os.environ.get("GIT_SHA", "unknown")
ENVIRONMENT = os.environ.get("APP_ENV", "unknown")
BROKEN = os.path.exists(os.path.join(os.path.dirname(os.path.abspath(__file__)), "BREAK_HEALTHCHECK"))

COLORS = {"dev": "#2f6fdf", "prod": "#1f9d55"}

PAGE = """<!DOCTYPE html>
<html lang="en">
<head><meta charset="utf-8"><title>release-demo ({env})</title>
<style>
  body {{ font-family: system-ui, sans-serif; margin: 0; display: grid; place-items: center; min-height: 100vh; background: #f6f7f9; }}
  main {{ background: #fff; border-top: 8px solid {color}; border-radius: 8px; padding: 2rem 3rem; box-shadow: 0 1px 4px rgba(0,0,0,.08); }}
  h1 {{ margin: 0 0 1rem; }}
  dt {{ color: #666; font-size: .85rem; }}
  dd {{ margin: 0 0 .75rem; font-family: ui-monospace, monospace; font-size: 1.1rem; }}
</style></head>
<body><main>
  <h1>release-demo</h1>
  <dl>
    <dt>Environment</dt><dd>{env}</dd>
    <dt>Built as</dt><dd>{version}</dd>
    <dt>Commit</dt><dd>{sha}</dd>
    <dt>Health</dt><dd>{health}</dd>
  </dl>
</main></body></html>
"""


class Handler(BaseHTTPRequestHandler):
    def _send(self, status, content_type, body):
        data = body.encode()
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path == "/healthz":
            status = "broken" if BROKEN else "ok"
            body = json.dumps({"status": status, "version": VERSION, "env": ENVIRONMENT, "sha": GIT_SHA})
            self._send(503 if BROKEN else 200, "application/json", body)
        elif self.path == "/":
            self._send(200, "text/html; charset=utf-8", PAGE.format(
                env=html.escape(ENVIRONMENT),
                color=COLORS.get(ENVIRONMENT, "#888"),
                version=html.escape(VERSION),
                sha=html.escape(GIT_SHA),
                health="broken" if BROKEN else "ok",
            ))
        else:
            self._send(404, "text/plain", "not found\n")

    def log_message(self, fmt, *args):
        print(f"{self.address_string()} {fmt % args}", flush=True)


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8080"))
    print(f"release-demo {VERSION} ({GIT_SHA}) env={ENVIRONMENT} listening on :{port}", flush=True)
    ThreadingHTTPServer(("", port), Handler).serve_forever()
