"""Small HTTP API in front of llama-server. Standard library only.

POST /v1/moderate  {"text": "..."}                               -> {"verdict": "ok"|"insult"}
POST /v1/translate {"text": "...", "source": "fr", "target": "en"} -> {"text": "..."}
GET  /health                                                     -> {"ok": true, "model": true, "queued": 0}
"""
import hmac, json, os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from .engine import LANGS, Engine, LinkMismatch

MAX_BODY = 512 * 1024


def make_handler(engine: Engine, token: str):
    class Handler(BaseHTTPRequestHandler):
        server_version = "local-translator"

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
                return self.send(200, {"ok": True, "model": engine.healthy(), "queued": engine.pending(),
                                       "languages": sorted(LANGS)})
            self.send(404, {"error": "not_found"})

        def do_POST(self):
            if token and not hmac.compare_digest(self.headers.get("Authorization", ""), f"Bearer {token}"):
                return self.send(401, {"error": "unauthorized"})
            n = int(self.headers.get("Content-Length") or 0)
            if n > MAX_BODY: return self.send(413, {"error": "too_large"})
            try:
                data = json.loads(self.rfile.read(n) or b"{}")
                text = data["text"]
                assert isinstance(text, str) and text.strip()
            except Exception:
                return self.send(400, {"error": "bad_request", "detail": "JSON body with a non-empty \"text\" is required"})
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
                return self.send(502, {"error": "model_unavailable"})
            self.send(404, {"error": "not_found"})

    return Handler


def main():
    token = os.environ.get("API_TOKEN", "")
    if not token and os.environ.get("ALLOW_NO_TOKEN") != "1":
        raise SystemExit("API_TOKEN is required (or set ALLOW_NO_TOKEN=1 for local tests)")
    engine = Engine(os.environ.get("LLAMA_URL", "http://llama:8080"), int(os.environ.get("CHUNK_CHARS", "2500")))
    srv = ThreadingHTTPServer(("0.0.0.0", int(os.environ.get("PORT", "8090"))), make_handler(engine, token))
    srv.serve_forever()


if __name__ == "__main__":
    main()
