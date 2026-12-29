"""A build that stops with needs_yes waits for a person's yes; it is not blocked (C046, 1.x approval-needed.md).

``build stop <slug> <T> reason needs_yes handover-file <path> role "<role>"`` offers the Approval needed item card:
``item write`` appends ``approval.requested`` holding the task, ``item leave`` records only the stop. The Waiting
line names the role's yes, and Run next is the request draft or record-approval. No yes is ever recorded here.
"""

from __future__ import annotations

import unittest

from build_support import OPEN_ITEMS, SLUG, BuildCase

from crav1_2 import names
from crav1_2.build_plan import build_word
from crav1_2.ready_check import evaluate


class NeedsYes(BuildCase):
    beside = False

    def stop(self, *extra: str) -> dict:
        return self.call(build_word, "stop", SLUG, "T1", "reason", "needs_yes", "handover-file",
                         self.handover_file(OPEN_ITEMS, "needs-yes.md"), *extra)

    def test_the_card_and_write_the_item(self):
        before = self.log_bytes()
        preview = self.stop("role", "security lead")
        self.assertFalse(preview["wrote"])
        self.assertIn("- write the item (Recommended): `item write`", preview["card_text"])
        self.assertIn("- leave it: `item leave`", preview["card_text"])
        missing = self.stop("role", "security lead", "yes")
        self.assertFalse(missing["wrote"])
        self.assertIn("Missing choice", missing["text"])
        self.assertEqual(self.log_bytes(), before)
        done = self.stop("role", "security lead", "item", "write", "yes")
        self.assertEqual(done["appended"], ["verify.recorded", "approval.requested"])
        request = self.of("approval.requested")[-1]
        self.assertEqual((request["role"], request["holds"]), ("security lead", [self.task("T1")]))
        self.assertEqual(self.of("approval.recorded"), [])
        self.assertNotIn("Approved:", self.log_bytes().decode("utf-8"))
        self.assertIn("Waiting: the yes of security lead for T1", done["text"])
        self.assertIn("T1 is waiting, not blocked", done["text"])
        self.assertIn("That yes is not on record yet", done["ending"])
        self.assertIn(f"`{names.command('walk')} record-approval {SLUG}`", done["ending"])
        ready = evaluate(self.project, SLUG)
        self.assertIn("T1", ready["held"])
        row = next(item for item in ready["tasks"] if item["task"] == "T1")
        self.assertEqual(row["bucket"], "waiting")
        self.assertEqual(ready["counts"]["blocked"], 0)
        waiting = self.call(build_word, "next", SLUG)["waiting"]
        self.assertIn("T1", [item["handle"] for item in waiting])

    def test_no_second_item_for_the_same_role(self):
        self.stop("role", "security lead", "item", "write", "yes")
        again = self.stop("role", "security lead", "yes")
        self.assertTrue(again["wrote"])
        self.assertEqual(again["appended"], ["verify.recorded"])
        self.assertEqual(len(self.of("approval.requested")), 1)
        self.assertIn("no second item is written", again["text"])

    def test_leave_it_records_only_the_stop(self):
        done = self.stop("role", "security lead", "item", "leave", "yes")
        self.assertEqual(done["appended"], ["verify.recorded"])
        self.assertEqual(self.of("approval.requested"), [])
        self.assertIn("Waiting: the yes of security lead for T1", done["text"])
        self.assertIn("That approval is not asked for yet; this drafts the request", done["ending"])
        self.assertIn(f"`{names.command('walk')} record-approval {SLUG} request \"security lead\" holds T1`",
                      done["ending"])

    def test_no_role_named_says_nobody_yet(self):
        done = self.stop("yes")
        self.assertEqual(done["appended"], ["verify.recorded"])
        self.assertIn("Nobody is named to give it yet.", done["text"])
        self.assertIn("record-approval", done["ending"])


class GuideText(unittest.TestCase):
    def test_the_build_guide_offers_the_item_card(self):
        from support import V2  # noqa: PLC0415

        build = V2 / "skills" / f"{names.SKILL_PREFIX}build" / "references"
        text = (build / "build-task.md").read_text(encoding="utf-8")
        for needle in ("The task is waiting, not blocked.", "**Write the item (Recommended)** (`item write`)",
                       "**Leave it** (`item leave`)", "never write `Approved:`",
                       "record-approval, or the request draft when the item is left"):
            self.assertIn(needle, text)
        branch = (build / "build-branch.md").read_text(encoding="utf-8")
        self.assertIn("`needs_yes`: the task is waiting, not blocked.", branch)


class NeedsYesBeside(NeedsYes):
    beside = True


if __name__ == "__main__":
    unittest.main()
