"""Tests for dc-news-digest rendering and parsing. Stdlib unittest only.

Run:  python3 -m unittest discover -s tests
"""

import datetime as dt
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import digest  # noqa: E402

TODAY = dt.date(2026, 12, 7)

SAMPLE_BODY = """## Hyperscaler construction

**Big build announced** — A hyperscaler announced a new campus.
Details at [the source](https://example.com/story).

**Second story** — Another item without a link on the headline line.
(https://example.org/other)

## Outages

**Site incident** — A short outage was reported.
"""


class RenderTests(unittest.TestCase):
    def test_render_digest_has_header_and_footer(self):
        out = digest.render_digest(SAMPLE_BODY, TODAY, "grok-4")
        self.assertTrue(out.startswith("# Data Center News Digest — 2026-12-07"))
        self.assertIn("Grok Live Search", out)
        self.assertNotIn("Demo output", out)

    def test_render_digest_demo_is_labelled(self):
        out = digest.render_digest(SAMPLE_BODY, TODAY, "grok-4", demo=True)
        self.assertIn("Demo output", out)

    def test_prompt_includes_topics_and_date(self):
        prompt = digest.build_prompt(TODAY, "en", ["topic one", "topic two"])
        self.assertIn("2026-12-07", prompt)
        self.assertIn("topic one", prompt)
        self.assertIn("Never invent news", prompt)


class IndexTests(unittest.TestCase):
    def test_extract_index_sections_and_items(self):
        entry = digest.extract_index(SAMPLE_BODY, TODAY)
        self.assertEqual(entry["date"], "2026-12-07")
        self.assertEqual(len(entry["sections"]), 2)
        first = entry["sections"][0]
        self.assertEqual(first["section"], "Hyperscaler construction")
        self.assertEqual(len(first["items"]), 2)
        self.assertEqual(first["items"][0]["source"], "https://example.com/story")
        # A source link on the following line is still picked up.
        self.assertEqual(first["items"][1]["source"], "https://example.org/other")

    def test_update_index_roundtrip(self):
        import json
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "index.json")
            digest.update_index(path, digest.extract_index(SAMPLE_BODY, TODAY))
            with open(path, encoding="utf-8") as fh:
                index = json.load(fh)
            self.assertIn("2026-12-07", index)


class HtmlTests(unittest.TestCase):
    def test_md_to_html_basics(self):
        out = digest.md_to_html("## Heading\n\n**Bold** text with [a link](https://x.example).")
        self.assertIn("<h2>Heading</h2>", out)
        self.assertIn("<strong>Bold</strong>", out)
        self.assertIn('<a href="https://x.example">a link</a>', out)

    def test_md_to_html_escapes_raw_html(self):
        out = digest.md_to_html("<script>alert(1)</script>")
        self.assertNotIn("<script>", out)


if __name__ == "__main__":
    unittest.main()
