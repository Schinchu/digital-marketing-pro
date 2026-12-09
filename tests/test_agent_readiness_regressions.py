"""Regression tests for agent-readiness-audit.py bugs fixed in the 2026-12 review."""
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from _helpers import run_json

SCRIPT = "agent-readiness-audit.py"
ATOM = """<feed xmlns="http://www.w3.org/2005/Atom" xmlns:g="http://base.google.com/ns/1.0"><entry>
<g:id>1</g:id><title>T</title><summary>Some description</summary><link href="https://x.example/1"/>
<g:image_link>https://x.example/i.jpg</g:image_link><g:availability>in_stock</g:availability>
<g:price>1.00 USD</g:price></entry></feed>"""


class TestRegressions(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.tmp = Path(self._tmp.name)

    def write(self, name, text):
        p = self.tmp / name
        p.write_text(text, encoding="utf-8")
        return p

    @staticmethod
    def check(report, cid):
        return next(c for c in report["checks"] if c["id"] == cid)

    def test_jsonl_line_that_is_not_an_object_exits_2(self):
        data, code = run_json(SCRIPT, "--acp-feed", self.write("bad.jsonl", '{"item_id": "1"}\n[1, 2]\n'))
        self.assertEqual(code, 2)
        self.assertIn("line 2", data["error"])

    def test_json_array_feed_is_read(self):
        f = self.write("feed.json", json.dumps([{"item_id": "1", "title": "T"}]))
        data, _ = run_json(SCRIPT, "--acp-feed", f)
        self.assertEqual(self.check(data, "acp_feed")["rows"], 1)

    def test_atom_link_href_and_summary_are_read(self):
        data, _ = run_json(SCRIPT, "--feed", self.write("atom.xml", ATOM))
        missing = self.check(data, "merchant_feed")["required_missing"]
        self.assertEqual((missing["link"], missing["description"]), (0, 0))

    def test_xml_with_doctype_is_refused(self):
        f = self.write("bomb.xml", '<?xml version="1.0"?><!DOCTYPE l [<!ENTITY a "aaaa">]><rss><channel>'
                                    "<item><title>&a;</title></item></channel></rss>")
        data, code = run_json(SCRIPT, "--feed", f)
        self.assertEqual(code, 2)
        self.assertIn("DOCTYPE", data["error"])

    def test_img_alt_names_a_button(self):
        f = self.write("b.html", '<html lang="en"><body><main><h1>x</h1>'
                                  '<button><img src="a.png" alt="Add to cart"></button></main></body></html>')
        data, _ = run_json(SCRIPT, "--html", f, "--min-text", "1")
        self.assertEqual(self.check(data, "accessibility_basics")["status"], "pass")


if __name__ == "__main__":
    unittest.main()
