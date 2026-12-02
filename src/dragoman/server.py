"""Small HTTP API in front of llama-server. Standard library only.

POST /v1/moderate  {"text": "..."}                               -> {"verdict": "ok"|"insult"}
POST /v1/translate {"text": "...", "source": "fr", "target": "en"} -> {"text": "..."}
GET  /v1/languages                                               -> {"languages": {"fr": "French", ...}}
GET  /health                                         -> {"ok": true, "model": true, "queued": 0, "running": [...]}
"""

import argparse
import contextlib
import hmac
import json
import logging
import os
import signal
import socket
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

from . import __version__
from .engine import LANGS, PREEMPT_MODES, ClientGone, Engine, LinkMismatch, ModelError, QueueFull, TooLong

log = logging.getLogger("dragoman")

MAX_BODY = 512 * 1024
MODEL_ERRORS = {
    "loading": (503, "model_loading"),
    "timeout": (504, "model_timeout"),
    "error": (502, "model_unavailable"),
}


class BadRequest(Exception):
    def __init__(self, code: int, error: str, detail: str):
        super().__init__(detail)
        self.code, self.error = code, error


class InFlight:
    """POST requests not answered yet, so a shutdown can wait for them."""

    def __init__(self):
        self.n, self.cond = 0, threading.Condition()

    def __enter__(self):
        with self.cond:
            self.n += 1

    def __exit__(self, *exc):
        with self.cond:
            self.n -= 1
            self.cond.notify_all()

    def wait(self, timeout: float) -> bool:
        with self.cond:
            return self.cond.wait_for(lambda: self.n == 0, timeout)


def make_handler(engine: Engine, token: str, inflight: InFlight | None = None):
    inflight = inflight or InFlight()

    class Handler(BaseHTTPRequestHandler):
        server_version = f"dragoman/{__version__}"

        def alive(self) -> bool:
            """False once the caller has closed its connection. It has sent its whole request, so a readable
            socket means EOF (or a reset): peek without blocking."""
            sock = self.connection
            try:
                sock.setblocking(False)
                return sock.recv(1, socket.MSG_PEEK) != b""
            except BlockingIOError:
                return True
            except OSError:
                return False
            finally:
                with contextlib.suppress(OSError):
                    sock.setblocking(True)

        def log_message(self, fmt, *args):  # replaced by the access line in send()
            pass

        @property
        def route(self):
            return urlsplit(self.path).path.rstrip("/") or "/"

        def send(self, code, obj, headers=()):
            body = json.dumps(obj).encode()
            started = getattr(self, "started", None)
            took = f"{(time.monotonic() - started) * 1000:.0f}ms" if started else "-"
            # Method, route, status, duration, queue length. Never the body or the token.
            log.info(
                "%s %s %d %s queued=%d running=%d",
                self.command,
                self.route,
                code,
                took,
                engine.pending(),
                engine.busy(),
            )
            self.send_response(code)
            for k, v in headers:
                self.send_header(k, v)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            try:
                self.end_headers()
                self.wfile.write(body)
            except (BrokenPipeError, ConnectionResetError):
                # The caller timed out or was restarted while its job ran: nothing to answer to.
                log.warning("%s %s: client went away before the answer", self.command, self.route)

        def do_GET(self):
            self.started = time.monotonic()
            if self.route == "/health":
                return self.send(
                    200,
                    {
                        "ok": True,
                        "model": engine.healthy(),
                        "queued": engine.pending(),
                        "running": engine.status(),
                        "version": __version__,
                    },
                )
            if self.route == "/v1/languages":
                return self.send(200, {"languages": LANGS})
            self.send(404, {"error": "not_found"})

        def read_json(self):
            raw = self.headers.get("Content-Length")
            if raw is None:
                raise BadRequest(411, "length_required", "Content-Length is required")
            try:
                n = int(raw)
            except ValueError:
                raise BadRequest(400, "bad_request", "invalid Content-Length") from None
            if n < 0:
                raise BadRequest(400, "bad_request", "invalid Content-Length")
            if n > MAX_BODY:
                raise BadRequest(413, "too_large", f"the body is limited to {MAX_BODY // 1024} KB")
            try:
                data = json.loads(self.rfile.read(n) or b"{}")
            except (ValueError, UnicodeDecodeError):
                raise BadRequest(400, "bad_request", "the body is not valid JSON") from None
            if not isinstance(data, dict):
                raise BadRequest(400, "bad_request", 'a JSON object with a non-empty "text" string is required')
            if self.route == "/v1/translate/batch":
                return data, None
            text = data.get("text")
            if not isinstance(text, str) or not text.strip():
                raise BadRequest(400, "bad_request", 'a non-empty "text" string is required')
            return data, text

        def do_POST(self):
            with inflight:
                self.post()

        def submit(self, fn, *args):
            """Validation errors from the engine are the caller's fault (400); a ValueError raised later, while the
            job runs, is ours and must not be reported as a bad request."""
            try:
                return fn(*args)
            except ValueError as e:
                raise BadRequest(400, "bad_request", str(e)) from None

        def post(self):
            self.started = time.monotonic()
            if token and not hmac.compare_digest(self.headers.get("Authorization", ""), f"Bearer {token}"):
                return self.send(401, {"error": "unauthorized"})
            if self.route not in ("/v1/moderate", "/v1/translate", "/v1/translate/batch"):
                return self.send(404, {"error": "not_found"})
            try:
                data, text = self.read_json()
                if self.route == "/v1/moderate":
                    return self.send(200, {"verdict": self.submit(engine.moderate, text[:4000], self.alive).result()})
                for field in ("source", "target"):
                    if not isinstance(data.get(field), str):
                        raise BadRequest(400, "bad_request", f'"{field}" is required, see /v1/languages')
                if text is None:
                    fut = self.submit(
                        engine.translate_batch,
                        data.get("items"),
                        data["source"],
                        data["target"],
                        data.get("keep", []),
                        self.alive,
                        data.get("style", []),
                    )
                    return self.send(200, fut.result())
                fut = self.submit(
                    engine.translate,
                    text,
                    data["source"],
                    data["target"],
                    data.get("keep", []),
                    self.alive,
                    data.get("style", []),
                )
                answer = {"text": fut.result()}
                if data["source"] == "auto":
                    answer["source"] = getattr(fut, "source", None)
                return self.send(200, answer)
            except ClientGone:
                self.close_connection = True  # dropped before or while it ran: nobody to answer
                return
            except BadRequest as e:
                return self.send(e.code, {"error": e.error, "detail": str(e)})
            except QueueFull as e:
                return self.send(503, {"error": "busy", "detail": str(e)}, [("Retry-After", "30")])
            except LinkMismatch as e:
                return self.send(422, {"error": "link_mismatch", "detail": str(e)})
            except TooLong as e:
                return self.send(422, {"error": "too_long", "detail": str(e)})
            except ModelError as e:
                code, error = MODEL_ERRORS[e.kind]
                return self.send(
                    code, {"error": error, "detail": str(e)}, [("Retry-After", "30")] if code != 502 else ()
                )
            except Exception:
                log.exception("unexpected error")
                return self.send(500, {"error": "internal"})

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
    p.add_argument(
        "--max-queue",
        type=int,
        default=int(env("MAX_QUEUE", "32")),
        help="jobs allowed to wait before answering 503 [DRAGOMAN_MAX_QUEUE] (default: %(default)s)",
    )
    p.add_argument(
        "--parallel",
        type=int,
        default=int(env("PARALLEL", "1")),
        help="jobs run at the same time; match llama-server --parallel [DRAGOMAN_PARALLEL] (default: %(default)s)",
    )
    p.add_argument(
        "--preempt",
        choices=PREEMPT_MODES,
        default=env("PREEMPT", "now"),
        help="when every worker is busy, pause a translation for a moderation: at once, after the current chunk, "
        "or never [DRAGOMAN_PREEMPT] (default: %(default)s)",
    )
    p.add_argument(
        "--grace",
        type=float,
        default=float(env("GRACE", "30")),
        help="seconds running jobs get to finish on SIGTERM [DRAGOMAN_GRACE] (default: %(default)s)",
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
    engine = Engine(a.llama_url, a.chunk_chars, max_queue=a.max_queue, parallel=a.parallel, preempt=a.preempt)
    inflight = InFlight()
    srv = ThreadingHTTPServer((a.host, a.port), make_handler(engine, token, inflight))
    srv.daemon_threads = True

    def drain():
        if not inflight.wait(a.grace):
            log.warning("grace period of %.0f s over: running jobs get 503", a.grace)
            engine.abort()
            inflight.wait(5)
        srv.shutdown()

    def stop(signum, _frame):
        log.info("got signal %d, stopping: waiting jobs get 503, running ones get %.0f s", signum, a.grace)
        engine.close()
        threading.Thread(target=drain, daemon=True).start()

    signal.signal(signal.SIGTERM, stop)
    log.info(
        "dragoman %s on http://%s:%d, model at %s, parallel=%d preempt=%s",
        __version__,
        a.host,
        a.port,
        a.llama_url,
        a.parallel,
        a.preempt,
    )
    with contextlib.suppress(KeyboardInterrupt):
        srv.serve_forever()


if __name__ == "__main__":
    main()
