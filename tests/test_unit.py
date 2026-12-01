"""Runs without a model: a fake llama-server answers in place of the real one."""

import json
import threading
import time
import unittest
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from dragoman import markdown
from dragoman.engine import Engine, ModelError, QueueFull, TooLong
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
        if FakeLlama.mode == "loading":
            return self._send({"error": {"message": "Loading model"}}, 503)
        if FakeLlama.mode == "context":
            return self._send({"error": {"message": "the request exceeds the available context size"}}, 400)
        finish = "stop"
        if FakeLlama.mode == "length" and len(FakeLlama.calls) == 1:
            finish = "length"
        if "response_format" in body:
            out = json.dumps({"verdict": "insult" if "con" in user else "ok"})
        elif FakeLlama.mode == "break_links":
            out = user.replace("https://example.com/a", "https://example.com/b")
        else:  # "translate" = uppercase the text but leave URLs alone
            out = markdown.LINK_TARGET.sub(lambda m: m.group(0), user)
            out = "".join(c.upper() if not in_url else c for c, in_url in _mask(out))
        self._send({"choices": [{"message": {"content": "  " + out + "\n"}, "finish_reason": finish}]})

    def _send(self, obj, code=200):
        b = json.dumps(obj).encode()
        self.send_response(code)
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

    def test_invariants_cover_autolinks_refs_html_and_code(self):
        md = 'See <https://a.dev>, [x][1], <a href="/h">h</a>, run `npm i`.\n\n[1]: https://ref.dev'
        self.assertEqual(markdown.link_targets(md), ["/h", "`npm i`", "https://a.dev", "https://ref.dev"])

    def test_fences_follow_commonmark(self):
        md = "intro\n````md\n```python\nx = 1\n```\n````\nafter"
        segs = markdown.segments(md)
        self.assertEqual([t for t, _ in segs], [True, False, True])
        self.assertIn("x = 1", segs[1][1])
        self.assertEqual(segs[2][1], "after")
        # a closing line with an info string does not close the block
        segs = markdown.segments("```\ncode\n```js\nstill code\n```\ntext")
        self.assertIn("still code", segs[0][1])

    def test_long_paragraph_is_cut_on_lines_then_sentences(self):
        para = " ".join(f"Phrase numéro {i} assez longue pour compter." for i in range(200))
        cs = markdown.chunks(para, 500)
        self.assertEqual("".join(cs), para)
        self.assertTrue(all(len(c) <= 500 for c in cs))
        lines = "\n".join("ligne " + "x" * 90 for _ in range(30))
        cs = markdown.chunks(lines, 400)
        self.assertEqual("".join(cs), lines)
        self.assertTrue(all(len(c) <= 400 for c in cs))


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

    def test_cut_off_answer_is_retried_with_a_bigger_budget(self):
        FakeLlama.mode = "length"
        self.assertEqual(self.engine.translate("Bonjour", "fr", "en").result(5), "BONJOUR")
        self.assertEqual(len(FakeLlama.calls), 2)

    def test_context_overflow_and_loading_are_typed(self):
        FakeLlama.mode = "context"
        with self.assertRaises(TooLong):
            self.engine.translate("Bonjour", "fr", "en").result(5)
        FakeLlama.mode = "loading"
        with self.assertRaises(ModelError) as cm:
            self.engine.moderate("hi").result(5)
        self.assertEqual(cm.exception.kind, "loading")

    def test_queue_limit(self):
        engine = Engine(self.engine.url, max_queue=2)
        FakeLlama.delay = 0.3
        futs = [engine.translate("running", "fr", "en")]
        time.sleep(0.1)  # let the worker pick it up
        futs += [engine.translate(f"waiting {i}", "fr", "en") for i in range(2)]
        with self.assertRaises(QueueFull):
            engine.translate("one too many", "fr", "en")
        for f in futs:
            f.result(5)

    def test_kept_names_are_checked(self):
        FakeLlama.mode = "upper"  # uppercasing "NosProject" counts as changing the name
        with self.assertRaises(Exception) as cm:
            self.engine.translate("NosProject a grandi.", "fr", "en", ["NosProject"]).result(5)
        self.assertEqual(type(cm.exception).__name__, "LinkMismatch")
        self.assertEqual(len(FakeLlama.calls), 2)
        FakeLlama.calls.clear()
        self.assertEqual(self.engine.translate("Bonjour", "fr", "en", ["NosProject"]).result(5), "BONJOUR")

    def test_keep_is_validated(self):
        for bad in ("NosProject", [""], ["x" * 101], [1]):
            with self.assertRaises(ValueError):
                self.engine.translate("x", "fr", "en", bad)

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
        self.assertEqual(self.post("/v1/moderate", ["text"])[0], 400)
        self.assertEqual(self.post("/v1/translate", {"text": "x", "source": "fr", "target": "xx"})[0], 400)
        self.assertEqual(
            self.post("/v1/translate", {"text": "x", "source": "fr", "target": "en", "keep": "NosProject"})[0], 400
        )
        code, body = self.post("/v1/translate", {"text": "x", "source": "fr"})
        self.assertEqual((code, body["detail"]), (400, '"target" is required, see /v1/languages'))

    def raw(self, headers, body=b""):
        import http.client

        c = http.client.HTTPConnection(self.base.removeprefix("http://"), timeout=5)
        c.putrequest("POST", "/v1/moderate")
        for k, v in {"Authorization": "Bearer secret", **headers}.items():
            c.putheader(k, v)
        c.endheaders(body)
        return c.getresponse().status

    def test_content_length_is_validated(self):
        self.assertEqual(self.raw({"Content-Length": "abc"}), 400)
        self.assertEqual(self.raw({"Content-Length": "-5"}), 400)
        self.assertEqual(self.raw({}), 411)
        self.assertEqual(self.raw({"Content-Length": str(10**7)}), 413)

    def test_routes_ignore_query_and_trailing_slash(self):
        with urllib.request.urlopen(self.base + "/health/?probe=1", timeout=5) as r:
            self.assertEqual(r.status, 200)
        self.assertEqual(self.post("/v1/moderate/", {"text": "hi"}), (200, {"verdict": "ok"}))
        self.assertEqual(self.post("/v1/nope", {"text": "hi"})[0], 404)

    def test_health_is_public(self):
        with urllib.request.urlopen(self.base + "/health", timeout=5) as r:
            body = json.load(r)
        self.assertTrue(body["ok"])
        self.assertTrue(body["model"])
        self.assertIn("version", body)


if __name__ == "__main__":
    unittest.main()
