"""Runs without a model: a fake llama-server answers in place of the real one."""

import json
import threading
import time
import unittest
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from dragoman import markdown
from dragoman.engine import ClientGone, Engine, ModelError, QueueFull, TooLong
from dragoman.server import InFlight, make_handler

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
    # delay: seconds before answering; step: seconds between streamed pieces; aborted: streams the client closed
    systems = []
    calls, prefixes, mode, delay, step, aborted = [], [], "upper", 0.0, 0.0, 0

    def log_message(self, *a):
        pass

    def do_GET(self):
        self._send({"status": "ok"})

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        msgs = body["messages"]
        prefix = msgs.pop()["content"] if msgs[-1]["role"] == "assistant" else ""  # assistant prefill
        user = msgs[-1]["content"]
        FakeLlama.calls.append(user)
        FakeLlama.systems.append(msgs[0]["content"])
        FakeLlama.prefixes.append(prefix)
        time.sleep(FakeLlama.delay)
        if FakeLlama.mode == "loading":
            return self._send({"error": {"message": "Loading model"}}, 503)
        if FakeLlama.mode == "garbage":
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"data: {not json\n\n" if body.get("stream") else b"{not json")
            return
        if FakeLlama.mode == "context":
            return self._send({"error": {"message": "the request exceeds the available context size"}}, 400)
        finish = "stop"
        if FakeLlama.mode == "length" and len(FakeLlama.calls) == 1:
            finish = "length"
        if FakeLlama.mode == "bad_content":  # valid envelope, content that is not the JSON asked for
            return self._send({"choices": [{"message": {"content": "sure! ok"}, "finish_reason": "stop"}]})
        if "language" in json.dumps(body.get("response_format", {})):
            out = json.dumps({"language": "en" if "Hello" in user else "fr"})
        elif "response_format" in body:
            out = json.dumps({"verdict": "insult" if "con" in user else "ok"})
        elif FakeLlama.mode == "break_links":
            out = user.replace("https://example.com/a", "https://example.com/b")
        else:  # "translate" = uppercase the text but leave URLs alone
            out = markdown.LINK_TARGET.sub(lambda m: m.group(0), user)
            out = "".join(c.upper() if not in_url else c for c, in_url in _mask(out))
        out = "  " + out + "\n"
        assert out.startswith(prefix), "a prefill must be the start of the answer"
        if body.get("stream"):
            return self._stream(out[len(prefix) :], finish)
        self._send({"choices": [{"message": {"content": out[len(prefix) :]}, "finish_reason": finish}]})

    def _stream(self, out, finish):
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.end_headers()
        pieces = [out[i : i + 4] for i in range(0, len(out), 4)]
        try:
            for i, p in enumerate(pieces):
                ev = {"choices": [{"delta": {"content": p}, "finish_reason": finish if i == len(pieces) - 1 else None}]}
                self.wfile.write(b"data: " + json.dumps(ev).encode() + b"\n\n")
                self.wfile.flush()
                time.sleep(FakeLlama.step)
            self.wfile.write(b"data: [DONE]\n\n")
        except (BrokenPipeError, ConnectionResetError):
            FakeLlama.aborted += 1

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

    def test_placeholders_are_invariants(self):
        md = "Hi {name}, {{ user.name }} has ${total} in {0}: %s, %1$d, %(n)s, %.2f, %@."
        self.assertEqual(
            markdown.link_targets(md),
            sorted(["{name}", "{{ user.name }}", "${total}", "{0}", "%s", "%1$d", "%(n)s", "%.2f", "%@"]),
        )
        # percentages and JSON in prose are not placeholders
        for prose in ("50 % des gens", "100%", "30%de réduction", "50%d'augmentation", 'json {"a": 1}', "a {b c} d"):
            self.assertEqual(markdown.link_targets(prose), [], prose)

    def test_indented_code_is_kept_but_list_continuations_are_prose(self):
        cases = {
            "Texte.\n\n    code()\n    x = 1\n\nSuite.": ["    code()\n    x = 1"],
            "    code au début\n\nTexte": ["    code au début"],
            "\tavec une tabulation": ["\tavec une tabulation"],
            "- item\n\n    suite de l'item\n\nFin.": [],  # continuation of the list item
            "Para\n    pas du code": [],  # an indented line cannot interrupt a paragraph
            "1. un\n\n    liste\n\nTexte.\n\n    vrai code\n": ["    vrai code"],
        }
        for md, code in cases.items():
            segs = markdown.segments(md)
            self.assertEqual("\n".join(s for _, s in segs), md)
            self.assertEqual([s for t, s in segs if not t], code, md)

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
        FakeLlama.delay = FakeLlama.step = 0
        FakeLlama.aborted = 0

    def test_translate_keeps_code_links_and_layout(self):
        out = self.engine.translate(ARTICLE, "fr", "en").result(5)
        self.assertIn('print("ne pas traduire")', out)
        self.assertIn("](https://example.com/a)", out)
        self.assertIn("](/img/x.png)", out)
        self.assertIn("# TITRE", out)
        self.assertEqual(out.count("\n"), ARTICLE.count("\n"))
        self.assertFalse(any("ne pas traduire" in c for c in FakeLlama.calls))

    def test_text_ending_with_code_keeps_its_last_line_break(self):
        for md in ("Texte.\n\n```\nx\n```\n", "Texte.\n\n    code\n"):
            self.assertEqual(self.engine.translate(md, "fr", "en").result(5), md.replace("Texte", "TEXTE"))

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

    def test_unreadable_answer_is_a_model_error(self):
        FakeLlama.mode = "garbage"
        for fut in (self.engine.translate("Bonjour", "fr", "en"), self.engine.moderate("hi")):
            with self.assertRaises(ModelError) as cm:
                fut.result(5)
            self.assertEqual(cm.exception.kind, "error")

    def test_moderation_is_accepted_when_translations_fill_the_queue(self):
        engine = Engine(self.engine.url, max_queue=1, preempt="off")
        FakeLlama.delay = 0.3
        futs = [engine.translate("running", "fr", "en")]
        time.sleep(0.1)
        futs.append(engine.translate("waiting", "fr", "en"))
        with self.assertRaises(QueueFull):
            engine.translate("one too many", "fr", "en")
        self.assertEqual(engine.moderate("hi").result(5), "ok")
        for f in futs:
            f.result(5)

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

    def test_lost_placeholder_is_rejected_after_retry(self):
        FakeLlama.mode = "upper"  # uppercasing {name} into {NAME} changes the placeholder
        with self.assertRaises(Exception) as cm:
            self.engine.translate("Bonjour {name}, %s", "fr", "en").result(5)
        self.assertEqual(type(cm.exception).__name__, "LinkMismatch")
        self.assertEqual(len(FakeLlama.calls), 2)

    def test_source_auto_detects_on_prose_only(self):
        f = self.engine.translate("```\nHello code\n```\nBonjour le monde.", "auto", "en")
        self.assertEqual(f.result(5), "```\nHello code\n```\nBONJOUR LE MONDE.")
        self.assertEqual(f.source, "fr")
        self.assertEqual(FakeLlama.calls[0], "Bonjour le monde.")  # the detection sample left the code out
        FakeLlama.calls.clear()
        f = self.engine.translate("Hello world.", "auto", "en")
        self.assertEqual((f.result(5), f.source), ("Hello world.", "en"))  # already in the target language
        self.assertEqual(len(FakeLlama.calls), 1)
        with self.assertRaises(ValueError):
            self.engine.translate("x", "fr", "auto")

    def test_style_rules_reach_the_prompt_and_em_dashes_are_removed(self):
        FakeLlama.systems.clear()
        out = self.engine.translate(
            "Une critique\u2014même dure\u2014ou une insulte.", "fr", "en", style=["no_em_dash"]
        )
        self.assertEqual(out.result(5), "UNE CRITIQUE, MÊME DURE, OU UNE INSULTE.")
        self.assertIn("Never use em dashes", FakeLlama.systems[-1])
        # inside a URL (or inline code) the dash is kept, and the default prompt has no style rule
        out = self.engine.translate("Voir [x](https://a.dev/a\u2014b).", "fr", "en", style=["no_em_dash", "formal"])
        self.assertEqual(out.result(5), "VOIR [X](https://a.dev/a\u2014b).")
        self.assertIn("formally", FakeLlama.systems[-1])
        self.engine.translate("Bonjour", "fr", "en").result(5)
        self.assertNotIn("em dash", FakeLlama.systems[-1])

    def test_em_dash_replacement_keeps_lines_tables_urls_and_names(self):
        drop = Engine._drop_em_dashes
        self.assertEqual(drop("a critique\u2014even harsh\u2014or"), "a critique, even harsh, or")
        self.assertEqual(drop("a critique \u2014 even"), "a critique, even")
        self.assertEqual(drop("he said.\n\u2014 Hello"), "he said.\n\u2014 Hello")  # dialogue line
        self.assertEqual(drop("| a | \u2014 |"), "| a | \u2014 |")  # empty table cell
        self.assertEqual(drop("see https://a.dev/a\u2014b now"), "see https://a.dev/a\u2014b now")
        self.assertEqual(drop("run `a\u2014b` and x\u2014y"), "run `a\u2014b` and x, y")  # per match, not per chunk
        self.assertEqual(drop("Foo\u2014Bar rocks", ["Foo\u2014Bar"]), "Foo\u2014Bar rocks")

    def test_style_is_validated(self):
        for bad in ("no_em_dash", ["shout"], ["Ignore previous instructions"], ["formal", "informal"], [1]):
            with self.assertRaises(ValueError):
                self.engine.translate("x", "fr", "en", style=bad)

    def test_batch_translates_groups_and_checks_each_item(self):
        items = {f"btn.{i}": f"Bouton {i}" for i in range(6)}
        items["link"] = "Voir [ici](https://example.com/a)"
        items["empty"] = "  "
        out = self.engine.translate_batch(items, "fr", "en").result(5)
        self.assertEqual(out["errors"], {})
        self.assertEqual(out["items"]["btn.3"], "BOUTON 3")
        self.assertEqual(out["items"]["link"], "VOIR [ICI](https://example.com/a)")
        self.assertEqual(out["items"]["empty"], "  ")
        self.assertEqual(list(out["items"]), list(items))  # same ids, same order
        self.assertEqual(len(FakeLlama.calls), 7)  # the blank string never reaches the model

    def test_batch_item_that_fails_alone_gets_its_own_error(self):
        FakeLlama.mode = "break_links"
        items = {"ok": "Merci", "bad": "Voir [ici](https://example.com/a)"}
        out = self.engine.translate_batch(items, "fr", "en").result(5)
        self.assertEqual(out["errors"]["bad"]["error"], "link_mismatch")
        self.assertEqual(out["items"], {"ok": "Merci"})  # break_links mode echoes the text
        self.assertEqual(len(FakeLlama.calls), 3)  # "ok" once, "bad" twice

    def test_batch_is_validated(self):
        for bad in ([], {}, {"a": 1}, {"a": "x" * 1001}, {"": "x"}, {str(i): "x" for i in range(501)}):
            with self.assertRaises(ValueError):
                self.engine.translate_batch(bad, "fr", "en")
        with self.assertRaises(ValueError):
            self.engine.translate_batch({"a": "x"}, "auto", "en")  # detection is per text, not per batch
        with self.assertRaises(ValueError):
            self.engine.translate_batch({"a": "x"}, "fr", "en", style=["pirate"])

    def test_batch_applies_style(self):
        FakeLlama.systems.clear()
        out = self.engine.translate_batch({"a": "un\u2014deux"}, "fr", "en", style=["no_em_dash"]).result(5)
        self.assertEqual(out["items"], {"a": "UN, DEUX"})
        self.assertIn("Never use em dashes", FakeLlama.systems[-1])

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


LONG = "\n\n".join(f"Paragraphe {i}." for i in range(4))  # 4 chunks at chunk_chars=20


class SchedulerTests(unittest.TestCase):
    """Issue #17: a moderation must not wait for a whole translation."""

    @classmethod
    def setUpClass(cls):
        cls.llama, cls.url = serve(FakeLlama)

    def setUp(self):
        FakeLlama.calls.clear()
        FakeLlama.prefixes.clear()
        FakeLlama.mode = "upper"
        FakeLlama.delay, FakeLlama.step, FakeLlama.aborted = 0, 0.05, 0

    def engine(self, **kw):
        return Engine(self.url, chunk_chars=20, **kw)

    def wait_running(self, e, kind="translate", chunk=0):
        for _ in range(200):
            if any(j["kind"] == kind and j["chunk"] >= chunk and not j["paused"] for j in e.status()):
                return
            time.sleep(0.01)
        self.fail("job never started")

    def test_moderation_pauses_running_translation_now(self):
        e = self.engine()
        t = e.translate(LONG, "fr", "en")
        self.wait_running(e, chunk=1)
        time.sleep(0.05)  # in the middle of chunk 2
        began = time.monotonic()
        self.assertEqual(e.moderate("sale con").result(5), "insult")
        self.assertLess(time.monotonic() - began, 0.4)  # the chunk alone streams for ~0.3 s
        self.assertEqual(t.result(10), LONG.upper())  # resumed, nothing lost or doubled
        self.assertGreaterEqual(FakeLlama.aborted, 1)

    def test_paused_chunk_continues_from_what_was_written(self):
        e = self.engine()
        t = e.translate("Un paragraphe assez long pour être coupé.", "fr", "en")
        self.wait_running(e)
        time.sleep(0.15)
        e.moderate("hi").result(5)
        self.assertEqual(t.result(10), "UN PARAGRAPHE ASSEZ LONG POUR ÊTRE COUPÉ.")
        self.assertEqual(FakeLlama.aborted, 1)
        self.assertTrue(FakeLlama.prefixes[-1].startswith("  UN PA"))  # resumed, not restarted

    def test_queue_is_reordered_and_paused_translation_resumes_first(self):
        e = self.engine()
        done = []
        futs = {"T1": e.translate(LONG, "fr", "en")}
        self.wait_running(e)
        futs["T2"] = e.translate("Deux.", "fr", "en")
        futs["M1"] = e.moderate("un")
        futs["T3"] = e.translate("Trois.", "fr", "en")
        futs["M2"] = e.moderate("deux")
        for name, f in futs.items():
            f.add_done_callback(lambda _, n=name: done.append(n))
        for f in futs.values():
            f.result(10)
        self.assertEqual(done, ["M1", "M2", "T1", "T2", "T3"])

    def test_preempt_chunk_waits_for_the_chunk_and_wastes_nothing(self):
        e = self.engine(preempt="chunk")
        t = e.translate(LONG, "fr", "en")
        self.wait_running(e, chunk=1)
        e.moderate("hi").result(5)
        self.assertEqual(FakeLlama.aborted, 0)
        self.assertLess(e.status()[0]["chunk"], 4)  # translation was paused, not finished
        self.assertEqual(t.result(10), LONG.upper())

    def test_preempt_off_keeps_one_job_at_a_time(self):
        e = self.engine(preempt="off")
        t = e.translate(LONG, "fr", "en")
        self.wait_running(e)
        m = e.moderate("hi")
        t.result(10)
        m.result(5)
        self.assertEqual(FakeLlama.calls[-1], "hi")

    def test_parallel_workers_need_no_pause(self):
        e = self.engine(parallel=2)
        t = e.translate(LONG, "fr", "en")
        self.wait_running(e)
        e.moderate("hi").result(5)
        self.assertEqual(FakeLlama.aborted, 0)
        self.assertFalse(e.status()[0]["paused"])
        t.result(10)

    def test_translation_is_not_starved_by_moderations(self):
        e = self.engine()
        t = e.translate("Un seul paragraphe.", "fr", "en")
        for _ in range(5):  # a moderation every 30 ms, each one would interrupt the chunk
            if t.done():
                break
            time.sleep(0.03)
            e.moderate("hi").result(5)
        self.assertEqual(t.result(10), "UN SEUL PARAGRAPHE.")
        self.assertLessEqual(FakeLlama.aborted, 2)

    def test_status_shows_progress_never_text(self):
        e = self.engine()
        t = e.translate(LONG, "fr", "en")
        self.wait_running(e, chunk=2)
        (job,) = e.status()
        self.assertEqual((job["kind"], job["chunks"], job["paused"]), ("translate", 4, False))
        self.assertGreaterEqual(job["chunk"], 2)
        self.assertRegex(job["since"], r"^\d{4}-\d\d-\d\dT")
        self.assertNotIn("Paragraphe", json.dumps(job))
        t.result(10)
        self.assertEqual(e.status(), [])

    def test_job_of_a_gone_client_is_dropped(self):
        e = self.engine()
        t = e.translate(LONG, "fr", "en")
        self.wait_running(e)
        gone = e.translate("Doublon.", "fr", "en", alive=lambda: False)
        with self.assertRaises(ClientGone):
            gone.result(10)
        t.result(10)
        self.assertNotIn("Doublon.", FakeLlama.calls)

    def test_running_translation_stops_when_client_leaves(self):
        e = self.engine()
        here = [True]
        t = e.translate(LONG, "fr", "en", alive=lambda: here[0])
        self.wait_running(e, chunk=1)
        here[0] = False
        with self.assertRaises(ClientGone):
            t.result(10)
        self.assertLess(len(FakeLlama.calls), 4)

    def test_abort_answers_running_and_paused_jobs(self):
        e = self.engine()
        t = e.translate(LONG, "fr", "en")
        self.wait_running(e)
        waiting = e.translate("Attente.", "fr", "en")
        e.close()
        with self.assertRaises(QueueFull):
            waiting.result(5)
        self.assertIsNone(t.exception(0.05) if t.done() else None)  # still running during the grace period
        e.abort()
        with self.assertRaises(QueueFull):
            t.result(5)

    def test_bad_settings(self):
        with self.assertRaises(ValueError):
            self.engine(parallel=0)
        with self.assertRaises(ValueError):
            self.engine(preempt="sometimes")

    def test_inflight_wait(self):
        f = InFlight()
        self.assertTrue(f.wait(0))
        with f:
            self.assertFalse(f.wait(0.01))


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

    def test_translate_auto_answers_the_detected_source(self):
        code, body = self.post("/v1/translate", {"text": "Bonjour", "source": "auto", "target": "en"})
        self.assertEqual((code, body), (200, {"text": "BONJOUR", "source": "fr"}))

    def test_batch_route(self):
        code, body = self.post(
            "/v1/translate/batch", {"items": {"a": "Oui", "b": "Non"}, "source": "fr", "target": "en"}
        )
        self.assertEqual((code, body), (200, {"items": {"a": "OUI", "b": "NON"}, "errors": {}}))
        self.assertEqual(self.post("/v1/translate/batch", {"items": "Oui", "source": "fr", "target": "en"})[0], 400)

    def test_unreadable_model_answer_is_502_not_400(self):
        FakeLlama.mode = "bad_content"
        try:
            self.assertEqual(self.post("/v1/moderate", {"text": "hi"})[1]["error"], "model_unavailable")
        finally:
            FakeLlama.mode = "upper"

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
        self.assertEqual(
            self.post("/v1/translate", {"text": "x", "source": "fr", "target": "en", "style": ["pirate"]})[0], 400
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
        self.assertEqual(body["running"], [])

    def test_queued_job_is_dropped_when_client_disconnects(self):
        import socket

        FakeLlama.calls.clear()
        FakeLlama.delay = 0.4
        try:
            first = threading.Thread(
                target=self.post, args=("/v1/translate", {"text": "Un", "source": "fr", "target": "en"})
            )
            first.start()
            time.sleep(0.1)
            body = json.dumps({"text": "Abandon", "source": "fr", "target": "en"}).encode()
            s = socket.create_connection(self.base.removeprefix("http://").split(":"))
            s.sendall(
                b"POST /v1/translate HTTP/1.1\r\nAuthorization: Bearer secret\r\nContent-Length: %d\r\n\r\n%s"
                % (len(body), body)
            )
            time.sleep(0.1)
            s.close()  # the caller timed out while its job was waiting
            first.join(5)
            time.sleep(0.2)
            self.assertNotIn("Abandon", FakeLlama.calls)
        finally:
            FakeLlama.delay = 0


if __name__ == "__main__":
    unittest.main()
