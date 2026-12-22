"""The shared root-cause page (2.0.0-alpha.37; A6 D1, D3, C104): build cause, in both setups.

A bug is confirmed first (evidence and a one-line cause, recorded), and only a confirmed cause reaches the fix
options: full (with a regression test), now (a stopgap that keeps the cause nominated) or in steps (tasks).
"""

from __future__ import annotations

import unittest

from build_support import SLUG, BuildCase

from crav1_2 import build_cause, ids
from crav1_2.build_plan import build_word
from crav1_2.names import COMMAND_PREFIX
from crav1_2.verify import verify_word

BUG = "The import drops the last row"
EVIDENCE = "`python3 -m unittest tests.test_rows` fails: 9 rows of 10"
CAUSE = "The row loop stops at len(rows) - 1."


class RootCause(BuildCase):
    def cause(self, *words: str) -> dict:
        return self.call(build_word, "cause", SLUG, *words)

    def confirmed(self) -> dict:
        return self.cause(BUG, "evidence", EVIDENCE, "cause", CAUSE, "yes")

    def latest(self, nomination: str) -> dict:
        return self.state()["nominations"][nomination]

    def test_unconfirmed_bug_cannot_reach_fix_options(self):
        before = self.log_bytes()
        first = self.cause(BUG)
        self.assertFalse(first["wrote"])
        self.assertFalse(first["confirmed"])
        self.assertEqual(first["options"], [])
        self.assertIn("Confirm the cause first.", first["text"])
        for step in ("Reproduce it, or cite the evidence", "Name the cause in one line", "Record it."):
            self.assertIn(step, first["text"])
        self.assertIn("Fix options: none yet (no confirmed cause).", first["text"])
        self.assertNotIn("Card:", first["text"])
        self.assertIn(f'build cause {SLUG} "{BUG}" evidence', first["ending"])
        self.assertIn("needs both", self.refused(build_word, "cause", SLUG, BUG, "evidence", EVIDENCE))
        self.assertIn("needs both", self.refused(build_word, "cause", SLUG, BUG, "cause", CAUSE))
        preview = self.cause(BUG, "evidence", EVIDENCE, "cause", CAUSE)
        self.assertEqual(preview["options"], [])
        self.assertNotIn("Card:", preview["text"])
        self.assertEqual(self.log_bytes(), before)
        # A nominated bug with no confirmed cause: every fix option is refused.
        item = self.ok("nominate", "add", "bug", BUG, "spec", SLUG, "yes")
        before = self.log_bytes()
        for words in (("full", "test", "tests/test_rows.py::test_last_row", "yes"), ("now", "yes"),
                      ("steps", "Fix the loop", "yes")):
            with self.subTest(fix=words[0]):
                said = self.refused(build_word, "cause", SLUG, item["handle"], *words)
                self.assertIn("has no confirmed cause yet, so it has no fix options", said)
        self.assertEqual(self.log_bytes(), before)
        shown = self.cause(item["handle"])
        self.assertEqual(shown["options"], [])
        # Once the cause is recorded, the card offers the three fixes, the recommended one first.
        done = self.cause(item["handle"], "evidence", EVIDENCE, "cause", CAUSE, "yes")
        self.assertTrue(done["confirmed"])
        self.assertEqual(done["options"], ["full", "now", "steps"])
        self.assertIn("Card: How is it fixed?", done["text"])
        self.assertIn("- full (Recommended):", done["text"])
        self.assertEqual(done["nomination"], item["nomination"])  # the same nomination, recorded again
        rec = self.latest(item["nomination"])
        self.assertEqual((rec["cause"], rec["evidence"], rec["records"]), (CAUSE, EVIDENCE, 2))
        self.assertTrue(all(event.get("for") == "tester" for event in self.events()))

    def test_now_records_leftover_cause_nomination(self):
        card = self.confirmed()
        handle = card["handle"]
        before = self.log_bytes()
        preview = self.cause(handle, "now")
        self.assertFalse(preview["wrote"])
        self.assertEqual(self.log_bytes(), before)
        done = self.cause(handle, "now", "yes")
        self.assertEqual(done["appended"], ["nomination.recorded"])
        rec = self.latest(card["nomination"])
        self.assertEqual(rec["fix"], "now")
        self.assertEqual(rec["cause"], CAUSE)  # the leftover cause stays on the nomination
        self.assertIsNone(rec["closed"])
        self.assertIn("tracks the leftover cause", done["text"])
        self.assertIn(f"`{COMMAND_PREFIX}build fix-item {SLUG} {handle}`", done["ending"])
        self.assertIn(card["nomination"], self.ok("nominate", "list", SLUG)["nominations"])
        self.assertEqual(self.of("nomination.closed"), [])

    def test_full_requires_regression_test(self):
        card = self.confirmed()
        handle = card["handle"]
        said = self.refused(build_word, "cause", SLUG, handle, "full", "yes")
        self.assertIn("adds a regression test", said)
        done = self.cause(handle, "full", "test", "tests/test_rows.py::test_last_row", "yes")
        self.assertEqual(done["fix"], "full")
        rec = self.latest(card["nomination"])
        self.assertEqual((rec["fix"], rec["test"]), ("full", "tests/test_rows.py::test_last_row"))
        self.assertIsNone(rec["closed"])  # closed only by the alpha.38 close-check, once verified and merged

    def test_steps_cut_tasks(self):
        card = self.confirmed()
        handle = card["handle"]
        preview = self.cause(handle, "steps", "Count rows from zero", "Add the last-row test")
        self.assertIn("T4 Count rows from zero; T5 Add the last-row test (after T4)", preview["text"])
        done = self.cause(handle, "steps", "Count rows from zero", "Add the last-row test", "yes")
        self.assertEqual(done["tasks"], ["T4", "T5"])
        state = self.state()
        four, five = self.task("T4"), self.task("T5")
        self.assertEqual(state["tasks"][five]["after_tasks"], [four])
        for task in (four, five):
            self.assertEqual(state["tasks"][task]["links"], [card["nomination"]])
            self.assertEqual(build_cause.cause_line(state, task), f"Root cause ({handle}): {CAUSE}")
        self.assertIsNone(build_cause.cause_line(state, self.task("T1")))
        self.assertEqual(self.latest(card["nomination"])["fix"], "steps")
        self.assertIn(f"`{COMMAND_PREFIX}build build-task {SLUG} T4`", done["ending"])
        self.assertIn("same label", self.refused(build_word, "cause", SLUG, handle, "steps", "A", "a", "yes"))

    def test_seen_in_ci_has_its_lane(self):
        out = self.call(verify_word, "bug", SLUG, "The rows check fails on the pull request", "seen-in-ci")
        self.assertIn("Lane: CI check", out["text"])
        self.assertIn("root-cause page", out["text"])
        self.assertIn(f'`build cause {SLUG} "The rows check fails on the pull request" seen ci`', out["ending"])
        host = self.call(verify_word, "bug", SLUG, "The pipeline lacks the secret for the feed", "seen-in-ci")
        self.assertIn("Lane: host setup", host["text"])
        flaky = self.call(verify_word, "bug", SLUG, "The rows check is flaky on the pull request", "seen-in-ci")
        self.assertIn("Lane: not a real bug", flaky["text"])
        # The ending's words run as they are: the bug goes on to the root-cause page with its seen word.
        first = self.cause("The rows check fails on the pull request", "seen", "ci")
        self.assertIn("Seen: ci", first["text"])
        self.cause("The rows check fails on the pull request", "seen", "ci", "evidence", EVIDENCE, "cause", CAUSE,
                   "yes")
        rec = [row for row in self.of("nomination.recorded")][-1]
        self.assertIn("seen in ci", rec["ref"])
        self.assertTrue(ids.is_id(rec["nomination"], "nomination"))


class RootCauseBeside(RootCause):
    beside = True


if __name__ == "__main__":
    unittest.main()
