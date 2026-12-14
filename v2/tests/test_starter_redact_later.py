"""2.0.0-alpha.20: an address added to the redact list later reaches the copies already stored, and a cited
quote the yes would change is refused in plain words. Synthetic fixtures built in the test.
"""

from __future__ import annotations

import json
import unittest

import support  # noqa: F401  puts v2/ on sys.path before crav1_2 imports
from test_add_show import body_of
from test_starter_alpha20 import events_of
from test_starter_apply import SmallRepo

EDGE = "203.5.6.7"  # the public address the alpha.17 address tests use; a documentation address is never flagged
NET = f"# Network\nThe edge is {EDGE} today.\nRead the edge notes.\n"


class RedactListLater(SmallRepo):
    """Bug 5: an address added to the redact list later reaches the copies already stored, and a cited quote
    the yes would change is refused in plain words."""

    FILES = {"docs/net.md": NET.encode()}

    def settings(self, redact: list[str]) -> None:
        from crav1_2.paths import SETTINGS  # noqa: PLC0415

        (self.root / SETTINGS).write_text(json.dumps({"ip_allow": [], "ip_redact": redact}), encoding="utf-8")

    def payload(self, **over) -> dict:
        data = {"paths": ["docs"], "date": "2026-12-14",
                "verdicts": [{"path": "docs/", "verdict": "store", "reason": "documents a reader needs"}],
                "notes": [{"slug": "network", "title": "Network", "kinds": ["document"],
                           "passages": [{"kind": "document", "who": "network page", "quote": "Read the edge notes."}]}]}
        data.update(over)
        return data

    def test_a_stored_copy_is_rewritten_when_its_address_joins_the_redact_list(self):
        body_of(self.apply("yes", payload=self.payload(answers={"A1": "keep once"})))
        copy = self.root / "sot/originals/2026-12-14-network/net.md"
        self.assertIn(EDGE, copy.read_text(encoding="utf-8"))
        first = len(events_of(self.root))
        self.settings([EDGE])
        preview = body_of(self.apply(payload=self.payload()))
        self.assertIn("Stored copies the yes rewrites (an address on the redact list, or answered redact, is removed; "
                      "recorded as copy.redacted): sot/originals/2026-12-14-network/net.md L2", preview["text"])
        self.assertIn(EDGE, copy.read_text(encoding="utf-8"))  # the preview writes nothing
        done = body_of(self.apply("yes", payload=self.payload()))
        self.assertIn("Rewrote for the redact list: sot/originals/2026-12-14-network/net.md", done["text"])
        self.assertEqual(copy.read_text(encoding="utf-8"),
                         "# Network\nThe edge is [redacted: personal data] today.\nRead the edge notes.\n")
        [event] = events_of(self.root)[first:]
        self.assertEqual((event["type"], event["data"]["copy"], event["data"]["note"], event["data"]["count"]),
                         ("copy.redacted", "sot/originals/2026-12-14-network/net.md", "2026-12-14-network", 1))
        self.assertFalse(body_of(self.apply("yes", payload=self.payload()))["wrote"])

    def test_an_answer_redact_on_a_rerun_reaches_the_stored_copy(self):
        body_of(self.apply("yes", payload=self.payload(answers={"A1": "keep once"})))
        preview = body_of(self.apply(payload=self.payload(answers={"A1": "redact"})))
        self.assertIn("sot/originals/2026-12-14-network/net.md L2", preview["text"])
        body_of(self.apply("yes", payload=self.payload(answers={"A1": "redact"})))
        copy = self.root / "sot/originals/2026-12-14-network/net.md"
        self.assertNotIn(EDGE, copy.read_text(encoding="utf-8"))

    def test_a_cited_quote_holding_a_redact_list_address_is_refused_in_plain_words(self):
        self.settings([EDGE])
        payload = {"paths": ["docs"], "date": "2026-12-14",
                   "notes": [{"slug": "network", "title": "Network", "kinds": ["document"],
                              "passages": [{"path": "docs/net.md", "lines": "L2", "quote": f"The edge is {EDGE} today."}]}]}
        said = ("Note network passage 1 quotes docs/net.md L2-L2, and that line holds an address on the project's "
                f"redact list ({EDGE}). The yes would change the quote, so it would not match its source: quote "
                "around it, or cite other lines.")
        preview = body_of(self.apply(payload=payload))
        self.assertIn(f"Before the yes:\n- {said}", preview["text"])
        refused = self.apply("yes", payload=payload)
        self.assertEqual(refused.returncode, 2)
        self.assertIn(f"Refused: {said}", refused.stderr)
        self.assertNotIn("F-0", refused.stderr)


if __name__ == "__main__":
    unittest.main()
