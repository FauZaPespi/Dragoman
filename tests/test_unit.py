"""Runs without a model: a fake llama-server answers in place of the real one."""

import json
import threading
import time
import unittest
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from dragoman import markdown
from dragoman.engine import Engine
from dragoman.server import make_handler

ARTICLE = """# Titre

Un paragraphe avec un [lien](https://example.com/a) et une image ![logo](/img/x.png).

```python
print("ne pas traduire")
```

## Suite

- point un
- point deux
"""


class FakeLlama(BaseHTTPRequestHandler):
    calls, mode, delay = [], "upper", 0.0

    def log_message(self, *a):
        pass

    def do_GET(self):
        self._send({"status": "ok"})

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        user = body["messages"][-1]["content"]
        FakeLlama.calls.append(user)
        time.sleep(FakeLlama.delay)
        if "response_format" in body:
            out = json.dumps({"verdict": "insult" if "con" in user else "ok"})
        elif FakeLlama.mode == "break_links":
            out = user.replace("https://example.com/a", "https://example.com/b")
        else:  # "translate" = uppercase the text but leave URLs alone
            out = markdown.LINK_TARGET.sub(lambda m: m.group(0), user)
            out = "".join(c.upper() if not in_url else c for c, in_url in _mask(out))
        self._send({"choices": [{"message": {"content": "  " + out + "\n"}}]})

    def _send(self, obj):
        b = json.dumps(obj).encode()
        self.send_response(200)
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)


def _mask(s):
    spans = [m.span(1) for m in markdown.LINK_TARGET.finditer(s)]
    for i, c in enumerate(s):
        yield c, any(a <= i < b for a, b in spans)


def serve(handler):
    srv = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, f"http://127.0.0.1:{srv.server_address[1]}"


class MarkdownTests(unittest.TestCase):
    def test_segments_roundtrip_and_skip_code(self):
        segs = markdown.segments(ARTICLE)
        self.assertEqual("\n".join(s for _, s in segs), ARTICLE)
        code = [s for t, s in segs if not t]
        self.assertEqual(len(code), 1)
        self.assertIn("ne pas traduire", code[0])

    def test_chunks_roundtrip_and_limit(self):
        text = "\n\n".join(f"Paragraphe {i} " + "x" * 80 for i in range(30))
        cs = markdown.chunks(text, 400)
        self.assertEqual("".join(cs), text)
        self.assertTrue(all(len(c) <= 400 + 100 for c in cs))
        self.assertGreater(len(cs), 5)

    def test_link_targets(self):
        self.assertEqual(markdown.link_targets(ARTICLE), ["/img/x.png", "https://example.com/a"])


class EngineTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.llama, url = serve(FakeLlama)
        cls.engine = Engine(url, chunk_chars=60)

    def setUp(self):
        FakeLlama.calls.clear()
        FakeLlama.mode = "upper"
        FakeLlama.delay = 0

    def test_translate_keeps_code_links_and_layout(self):
        out = self.engine.translate(ARTICLE, "fr", "en").result(5)
        self.assertIn('print("ne pas traduire")', out)
        self.assertIn("](https://example.com/a)", out)
        self.assertIn("](/img/x.png)", out)
        self.assertIn("# TITRE", out)
        self.assertEqual(out.count("\n"), ARTICLE.count("\n"))
        self.assertFalse(any("ne pas traduire" in c for c in FakeLlama.calls))

    def test_same_language_skips_model(self):
        self.assertEqual(self.engine.translate("Bonjour", "fr", "fr").result(5), "Bonjour")
        self.assertEqual(FakeLlama.calls, [])

    def test_unknown_language(self):
        with self.assertRaises(ValueError):
            self.engine.translate("x", "fr", "xx")

    def test_link_change_is_rejected_after_retry(self):
        FakeLlama.mode = "break_links"
        with self.assertRaises(Exception) as cm:
            self.engine.translate("Voir [ici](https://example.com/a).", "fr", "en").result(5)
        self.assertEqual(type(cm.exception).__name__, "LinkMismatch")
        self.assertEqual(len(FakeLlama.calls), 2)

    def test_moderation_jumps_the_queue(self):
        FakeLlama.delay = 0.2
        t = [self.engine.translate(f"Texte {i}", "fr", "en") for i in range(3)]
        m = self.engine.moderate("sale con")
        self.assertEqual(m.result(5), "insult")
        for f in t:
            f.result(5)
        self.assertLess(FakeLlama.calls.index("sale con"), 3)


class ApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.llama, url = serve(FakeLlama)
        cls.api, cls.base = serve(make_handler(Engine(url), "secret"))

    def post(self, path, obj, token="secret"):
        req = urllib.request.Request(
            self.base + path,
            json.dumps(obj).encode(),
            {"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
        )
        try:
            with urllib.request.urlopen(req, timeout=5) as r:
                return r.status, json.load(r)
        except urllib.error.HTTPError as e:
            return e.code, json.load(e)

    def test_auth(self):
        self.assertEqual(self.post("/v1/moderate", {"text": "hi"}, token="nope")[0], 401)

    def test_moderate_and_translate(self):
        self.assertEqual(self.post("/v1/moderate", {"text": "t'es un con"}), (200, {"verdict": "insult"}))
        code, body = self.post("/v1/translate", {"text": "Bonjour", "source": "fr", "target": "en"})
        self.assertEqual((code, body["text"]), (200, "BONJOUR"))

    def test_bad_input(self):
        self.assertEqual(self.post("/v1/moderate", {"text": ""})[0], 400)
        self.assertEqual(self.post("/v1/translate", {"text": "x", "target": "xx"})[0], 400)

    def test_health_is_public(self):
        with urllib.request.urlopen(self.base + "/health", timeout=5) as r:
            body = json.load(r)
        self.assertTrue(body["ok"])
        self.assertTrue(body["model"])
        self.assertIn("version", body)


if __name__ == "__main__":
    unittest.main()
