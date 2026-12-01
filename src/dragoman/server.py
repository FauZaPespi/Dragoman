"""Small HTTP API in front of llama-server. Standard library only.

POST /v1/moderate  {"text": "..."}                               -> {"verdict": "ok"|"insult"}
POST /v1/translate {"text": "...", "source": "fr", "target": "en"} -> {"text": "..."}
GET  /v1/languages                                               -> {"languages": {"fr": "French", ...}}
GET  /health                                                     -> {"ok": true, "model": true, "queued": 0}
"""

import argparse
import contextlib
import hmac
import json
import logging
import os
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import __version__
from .engine import LANGS, Engine, LinkMismatch

log = logging.getLogger("dragoman")

MAX_BODY = 512 * 1024


def make_handler(engine: Engine, token: str):
    class Handler(BaseHTTPRequestHandler):
        server_version = f"dragoman/{__version__}"

        def log_message(self, fmt, *args):  # no request bodies in logs
            pass

        def send(self, code, obj):
            body = json.dumps(obj).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            if self.path == "/health":
                return self.send(
                    200, {"ok": True, "model": engine.healthy(), "queued": engine.pending(), "version": __version__}
                )
            if self.path == "/v1/languages":
                return self.send(200, {"languages": LANGS})
            self.send(404, {"error": "not_found"})

        def do_POST(self):
            if token and not hmac.compare_digest(self.headers.get("Authorization", ""), f"Bearer {token}"):
                return self.send(401, {"error": "unauthorized"})
            n = int(self.headers.get("Content-Length") or 0)
            if n > MAX_BODY:
                return self.send(413, {"error": "too_large"})
            try:
                data = json.loads(self.rfile.read(n) or b"{}")
                text = data["text"]
                assert isinstance(text, str) and text.strip()
            except Exception:
                return self.send(
                    400, {"error": "bad_request", "detail": 'JSON body with a non-empty "text" is required'}
                )
            try:
                if self.path == "/v1/moderate":
                    return self.send(200, {"verdict": engine.moderate(text[:4000]).result()})
                if self.path == "/v1/translate":
                    fut = engine.translate(text, data.get("source", "fr"), data.get("target", "en"))
                    return self.send(200, {"text": fut.result()})
            except ValueError as e:
                return self.send(400, {"error": "bad_request", "detail": str(e)})
            except LinkMismatch as e:
                return self.send(422, {"error": "link_mismatch", "detail": str(e)})
            except Exception:
                log.exception("model call failed")
                return self.send(502, {"error": "model_unavailable"})
            self.send(404, {"error": "not_found"})

    return Handler


def env(name, default):
    return os.environ.get(f"DRAGOMAN_{name}", default)


def parse_args(argv=None):
    p = argparse.ArgumentParser(
        prog="dragoman",
        description=__doc__.split("\n")[0],
        epilog="Every option can also be set with an environment variable (shown in brackets).",
    )
    p.add_argument(
        "--host", default=env("HOST", "127.0.0.1"), help="listen address [DRAGOMAN_HOST] (default: %(default)s)"
    )
    p.add_argument(
        "--port", type=int, default=int(env("PORT", "8090")), help="listen port [DRAGOMAN_PORT] (default: %(default)s)"
    )
    p.add_argument(
        "--llama-url",
        default=env("LLAMA_URL", "http://127.0.0.1:8080"),
        help="llama-server base URL [DRAGOMAN_LLAMA_URL] (default: %(default)s)",
    )
    p.add_argument(
        "--chunk-chars",
        type=int,
        default=int(env("CHUNK_CHARS", "2500")),
        help="max characters per translation request [DRAGOMAN_CHUNK_CHARS] (default: %(default)s)",
    )
    p.add_argument("--no-token", action="store_true", help="run without API_TOKEN (local testing only)")
    p.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    return p.parse_args(argv)


def main(argv=None):
    a = parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    token = env("API_TOKEN", "") or os.environ.get("API_TOKEN", "")
    if not token and not a.no_token:
        sys.exit("error: set API_TOKEN (or pass --no-token for local testing)")
    engine = Engine(a.llama_url, a.chunk_chars)
    srv = ThreadingHTTPServer((a.host, a.port), make_handler(engine, token))
    log.info("dragoman %s on http://%s:%d, model at %s", __version__, a.host, a.port, a.llama_url)
    with contextlib.suppress(KeyboardInterrupt):
        srv.serve_forever()


if __name__ == "__main__":
    main()
