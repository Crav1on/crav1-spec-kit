"""Test suggestions and the exploratory pass (2.0.0-alpha.38; C049, C102, A2 D10, A7 D9), in both setups.

``verify suggest`` records each suggestion kept or dismissed as ``suggestion.recorded``; the latest record wins and
``bring-back`` brings a dismissed one back. The same engine serves add-scenarios and make-plan. ``verify explore``
records each real bug of an exploratory pass as ``nomination.recorded`` kind bug, and nothing else.
"""

from __future__ import annotations

import unittest

from build_support import SLUG
from support import make_2_0_spec
from test_verify import SPEC, VerifyCase

from crav1_2 import ids
from crav1_2.plan import missed
from crav1_2.repo import show_state
from crav1_2.scenarios import scenarios_command

OTHER = "sample-checks"


class Suggestions(VerifyCase):
    beside = False

    def suggest(self, *words: str) -> dict:
        return self.verify("suggest", SLUG, *words)

    def test_kept_and_dismissed_recorded(self):
        before = self.log_bytes()
        preview = self.suggest("keep", "Test an empty nightly file", "where", "AC4")
        self.assertFalse(preview["wrote"])
        self.assertEqual(self.log_bytes(), before)
        kept = self.suggest("keep", "Test an empty nightly file", "where", "AC4", "yes")
        gone = self.suggest("dismiss", "Test the import under load", "yes")
        rows = self.of("suggestion.recorded")
        slice_id = self.state()["slices"] and next(iter(self.state()["slices"]))
        self.assertEqual(rows, [
            {"suggestion": kept["suggestion"], "text": "Test an empty nightly file", "state": "kept",
             "slice": slice_id, "where": "AC4"},
            {"suggestion": gone["suggestion"], "text": "Test the import under load", "state": "dismissed",
             "slice": slice_id}])
        listed = self.suggest()
        self.assertEqual(listed["kept"], [f"{ids.handle(kept['suggestion'])} Test an empty nightly file (AC4)"])
        self.assertEqual(listed["dismissed"], [f"{ids.handle(gone['suggestion'])} Test the import under load"])
        self.assertNotIn("under load", listed["text"])  # a dismissed one is shown only with all
        self.assertIn("under load", self.suggest("all")["text"])
        # The same test is never suggested twice; a dismissed one names bring-back.
        said = self.refused(self.verify_fn(), "suggest", SLUG, "keep", "test the import under load", "yes")
        self.assertIn("bring-back", said)
        handle = ids.handle(kept["suggestion"])
        self.suggest("dismiss", handle, "yes")
        self.assertEqual(show_state(self.project)["suggestions"][kept["suggestion"]]["state"], "dismissed")
        self.assertIn("already dismissed", self.refused(self.verify_fn(), "suggest", SLUG, "dismiss", handle, "yes"))

    def test_bring_back_dismissed(self):
        gone = self.suggest("dismiss", "Test a file with a bad header", "where", "src/t1.py", "yes")
        handle = ids.handle(gone["suggestion"])
        self.assertEqual(self.suggest()["kept"], [])
        preview = self.suggest("bring-back", handle)
        self.assertFalse(preview["wrote"])
        back = self.suggest("bring-back", handle, "yes")
        self.assertEqual((back["suggestion"], back["state"]), (gone["suggestion"], "kept"))
        rec = show_state(self.project)["suggestions"][gone["suggestion"]]
        self.assertEqual((rec["state"], rec["where"]), ("kept", "src/t1.py"))
        self.assertEqual([row["state"] for row in rec["history"]], ["dismissed", "kept"])
        self.assertEqual(self.suggest()["kept"], [f"{handle} Test a file with a bad header (src/t1.py)"])
        self.assertIn("already kept", self.refused(self.verify_fn(), "suggest", SLUG, "bring-back", handle, "yes"))

    def test_shared_with_add_scenarios_and_make_plan(self):
        make_2_0_spec(self.project, OTHER, SPEC)
        kept = self.verify("suggest", OTHER, "keep", "Test a nightly file with one row", "where", "A1", "yes")
        self.verify("suggest", OTHER, "dismiss", "Test the colour of the report", "yes")
        line = f"{ids.handle(kept['suggestion'])} Test a nightly file with one row (A1)"
        listing = scenarios_command(self.project, [OTHER], None)
        self.assertEqual(listing["suggested_tests"], [line])
        self.assertIn(f"- {line}", listing["text"])
        self.assertNotIn("colour", listing["text"])
        points = missed(self.project, OTHER, show_state(self.project))
        self.assertIn(f"Suggested test {line}", points)
        self.assertFalse(any("colour" in point for point in points))

    def test_explore_bug_becomes_nomination(self):
        self.assertIn("nothing of", self.refused(self.verify_fn(), "explore", SLUG))
        self.build("T1")
        packet = self.verify("explore", SLUG)
        self.assertEqual(packet["tasks"], ["T1"])
        self.assertIn("Rules:", packet["text"])
        before = self.log_bytes()
        preview = self.verify("explore", SLUG, "bug", "A second run imports the file twice", "where",
                              "run the import twice")
        self.assertFalse(preview["wrote"])
        self.assertEqual(self.log_bytes(), before)
        kinds = [event["type"] for event in self.events()]
        done = self.verify("explore", SLUG, "bug", "A second run imports the file twice", "where",
                           "run the import twice", "yes")
        self.assertEqual(done["appended"], ["nomination.recorded"])
        self.assertEqual([event["type"] for event in self.events()], kinds + ["nomination.recorded"])  # nothing else
        rec = self.of("nomination.recorded")[-1]
        self.assertEqual((rec["kind"], rec["text"], rec["ref"]),
                         ("bug", "A second run imports the file twice", "run the import twice"))
        self.assertEqual(rec["slice"], next(iter(self.state()["slices"])))
        self.assertIn(f"build cause {SLUG} {done['handle']}", done["ending"])
        self.assertIn("fix-bug", done["text"])

    def verify_fn(self):
        from crav1_2.verify import verify_word  # noqa: PLC0415

        return verify_word


class SuggestionsBeside(Suggestions):
    beside = True


if __name__ == "__main__":
    unittest.main()
