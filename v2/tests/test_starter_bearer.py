"""The Bearer rule of 2.0.0-alpha.20, shared by the starter and add-to-sot: "Bearer authentication" is prose; a
bearer token is removed. Synthetic fixtures built in the test; the token is assembled at run time.
"""

from __future__ import annotations

import json
import unittest

import support  # noqa: F401  puts v2/ on sys.path before crav1_2 imports
from crav1_2.paths import EVENT_LOGS, note_rel
from test_add_show import body_of, run
from test_starter_alpha20 import state_of
from test_starter_apply import SmallRepo

TOKEN = "Bearer " + "abc123XYZ" * 3  # assembled at run time; letters and digits, as a token looks
AUTH = ("# Auth\n| Scheme | Notes |\n| --- | --- |\n| Bearer authentication | for the API |\n"
        f"Authorization: {TOKEN}\n")


class BearerRule(SmallRepo):
    """Bug 4: "Bearer authentication" is prose, in the starter and in add-to-sot; a bearer token is removed."""

    FILES = {"docs/auth.md": AUTH.encode()}

    def test_the_shared_rule(self):
        from crav1_2.redact import redact_text, secret_spans  # noqa: PLC0415

        for prose in ("| Bearer authentication | for the API |", "Use Bearer authentication.",
                      "Send Bearer YOUR_TOKEN in the header."):
            self.assertEqual(redact_text(prose), (prose, []))
            self.assertEqual(secret_spans(prose), [])
        self.assertEqual(redact_text(f"Authorization: {TOKEN}"), ("Authorization: Bearer [redacted: token]", ["token"]))
        [sure] = secret_spans(f"Authorization: {TOKEN}")
        self.assertTrue(sure["sure"])
        # Not an ordinary word and not sure: a candidate in the starter, removed in add-to-sot.
        [maybe] = secret_spans("Bearer abcdefghIJKLmnop")
        self.assertFalse(maybe["sure"])

    def test_the_starter_keeps_the_prose_and_removes_the_token(self):
        payload = {"paths": ["docs"], "date": "2026-12-14",
                   "verdicts": [{"path": "docs/", "verdict": "store", "reason": "documents a reader needs"}],
                   "notes": [{"slug": "auth", "title": "Auth", "kinds": ["document"],
                              "passages": [{"kind": "document", "who": "auth page",
                                            "quote": "| Bearer authentication | for the API |"}]}]}
        preview = body_of(self.apply(payload=payload))
        self.assertEqual(preview["plan"]["flags"], [])
        self.assertIn("Removed, always: token at docs/auth.md L5", preview["text"])
        body_of(self.apply("yes", payload=payload))
        stored = (self.root / note_rel("2026-12-14-auth", "auth.md")).read_text(encoding="utf-8")
        self.assertIn("| Bearer authentication | for the API |\n", stored)
        self.assertIn("Authorization: Bearer [redacted: token]\n", stored)
        self.assertNotIn(TOKEN, stored)

    def test_add_to_sot_keeps_the_prose_and_removes_the_token(self):
        payload = {"title": "Auth", "date": "2026-12-14", "slug": "auth",
                   "extractor": {"passages": [{"kind": "document", "who": "auth page",
                                               "quote": "| Bearer authentication | for the API |"}]},
                   "originals": [{"name": "auth.md", "text": AUTH}]}
        written = body_of(run(self.root, "add-to-sot", "from-document", stdin=json.dumps(payload)))
        stored = (self.root / note_rel(written["note_id"], "auth.md")).read_text(encoding="utf-8")
        self.assertIn("| Bearer authentication | for the API |\n", stored)
        self.assertIn("Authorization: Bearer [redacted: token]\n", stored)
        [quote] = [item["quote"] for item in state_of(self.root)["notes"][written["note_id"]]["passage_list"]]
        self.assertEqual(quote, "| Bearer authentication | for the API |")
        self.assertNotIn(TOKEN, (self.root / EVENT_LOGS[0]).read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
