"""Against the real model. Skipped unless DRAGOMAN_TEST_URL and DRAGOMAN_TEST_TOKEN are set (e.g. after `docker compose up`)."""

import json
import os
import pathlib
import re
import unittest
import urllib.request

URL, TOKEN = os.environ.get("DRAGOMAN_TEST_URL"), os.environ.get("DRAGOMAN_TEST_TOKEN")
BENCH = pathlib.Path(__file__).parent.parent / "bench"


def post(path, obj, timeout=1800):
    req = urllib.request.Request(
        URL + path, json.dumps(obj).encode(), {"Authorization": f"Bearer {TOKEN}", "Content-Type": "application/json"}
    )
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.load(r)


@unittest.skipUnless(URL and TOKEN, "set DRAGOMAN_TEST_URL and DRAGOMAN_TEST_TOKEN to run against a live model")
class LiveTests(unittest.TestCase):
    def test_moderation_set(self):
        wrong = [
            c["text"]
            for c in json.loads((BENCH / "comments.json").read_text())
            if post("/v1/moderate", {"text": c["text"]})["verdict"] != c["expect"]
        ]
        self.assertEqual(wrong, [])

    def test_article_translation(self):
        src = (BENCH / "article-fr.md").read_text()
        out = post("/v1/translate", {"text": src, "source": "fr", "target": "en"})["text"]

        def links(s):
            return sorted(re.findall(r"\]\(([^)\s]+)", s))

        self.assertEqual(links(out), links(src))
        self.assertNotIn("Voir le projet", out)
        self.assertEqual(out.count("\n#"), src.count("\n#"))


if __name__ == "__main__":
    unittest.main()
