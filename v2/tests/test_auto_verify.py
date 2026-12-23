"""The automatic verify after a build (2.0.0-alpha.38; C099, C100, C101, C042, A7 D6, D8), in both setups.

A range build verifies the tasks it built with no card, then pushes and opens a normal pull request under the one
start yes; a single-task build verifies and ticks its task, and the push and the pull request keep their own yes.
A failure informs, suggests fix-item and never makes the pull request a draft. The proof line comes from covers.
GitHub host calls are replayed from host_fixtures.
"""

from __future__ import annotations

import unittest

from build_support import SLUG
from host_replay import replay_many
from test_ship_pr import GH_OPEN
from test_verify import SPEC, VerifyCase

from crav1_2 import ship_git
from crav1_2.names import COMMAND_PREFIX
from crav1_2.paths import spec_rel


class AutoVerify(VerifyCase):
    beside = False

    def after(self, *words: str) -> dict:
        return self.verify("after-build", SLUG, *words)

    def open_pr(self) -> tuple[dict, list]:
        self.ok("commit", SLUG, "and-push", "yes")
        with replay_many(GH_OPEN) as fake:
            out = ship_git.ship_word(self.project, ["pr", SLUG, "title", "Nightly import", "yes", *self.where])
        return out, fake.hosts

    def test_two_task_range_ends_with_normal_pr_and_two_verify_rows_no_card(self):
        one, two = self.build("T1"), self.build("T2")
        before = self.log_bytes()
        plan = self.after("branch", self.branch)
        self.assertEqual(self.log_bytes(), before)  # read-only
        self.assertEqual((plan["mode"], plan["card"], plan["start_yes"]), ("range", False, True))
        self.assertEqual(plan["verify"], ["T1", "T2"])
        self.assertNotIn("?", plan["text"])  # no card is asked
        self.assertIn("verify record", plan["ending"])
        self.record("T1", "verified", self.proof("T1", one))
        self.record("T2", "verified", self.proof("T2", two))
        done = self.after("branch", self.branch)
        self.assertEqual((done["verify"], done["verified"]), ([], ["T1", "T2"]))
        self.assertIn(f"`{COMMAND_PREFIX}commit and-push {SLUG}`", done["ending"])
        self.assertIn(f"`{COMMAND_PREFIX}ship open-pr {SLUG}`", done["ending"])
        self.assertIn("under the one start yes", done["ending"])
        out, hosts = self.open_pr()
        self.assertEqual((out["action"], out["draft"]), ("opened", False))
        self.assertNotIn("--draft", [part for call in hosts for part in call])
        self.assertEqual(len(self.of("verify.recorded")), 2)
        self.assertEqual(self.of("approval.requested"), [])
        self.assertEqual({row["seen"] for row in self.of("task.ticked")}, {"verify"})

    def test_single_task_verifies_and_ticks_push_still_asks(self):
        one = self.build("T1")
        plan = self.after("task", "T1")
        self.assertEqual((plan["mode"], plan["card"], plan["start_yes"], plan["own_yes"]),
                         ("single", False, False, True))
        self.assertEqual(plan["verify"], ["T1"])
        done = self.record("T1", "verified", self.proof("T1", one))
        self.assertEqual(done["ticked"], [self.task("T1")])
        self.assertTrue(self.state()["tasks"][self.task("T1")]["done"])
        then = self.after("task", "T1")
        self.assertIn("Push it, with its own yes:", then["ending"])
        self.assertIn("Then the pull request, with its own yes:", then["ending"])
        self.assertNotIn("start yes", then["ending"])
        # The push itself still previews and writes nothing without its yes.
        preview = self.ok("commit", SLUG, "and-push")
        self.assertFalse(preview["wrote"])

    def test_failure_suggests_fix_item_and_opens_no_draft(self):
        one, two = self.build("T1"), self.build("T2")
        self.record("T1", "verified", self.proof("T1", one))
        self.record("T2", "failed", self.proof("T2", two))
        out = self.after("branch", self.branch)
        self.assertEqual(out["failed"], ["T2"])
        self.assertIn(f"`{COMMAND_PREFIX}build fix-item {SLUG} T2`", out["text"])
        self.assertIn("The build goes on.", out["text"])
        self.assertIn(f"`{COMMAND_PREFIX}ship open-pr {SLUG}`", out["ending"])  # it does not stop
        self.assertFalse(self.state()["tasks"][self.task("T2")]["done"])
        opened, hosts = self.open_pr()
        self.assertFalse(opened["draft"])
        self.assertNotIn("--draft", [part for call in hosts for part in call])
        self.assertTrue(any("not a draft" in line for line in opened["told"]))

    def test_proof_line_from_covers(self):
        (self.project / spec_rel(SLUG)).parent.mkdir(parents=True, exist_ok=True)
        (self.project / spec_rel(SLUG)).write_text(SPEC, encoding="utf-8")
        self.ok_in(self.project, "task-add", SLUG, "T1", "covers", "A1,AC4", "yes")
        one = self.build("T1")
        plan = self.after("task", "T1")
        line = "Proof: A1 A nightly file is imported; AC4 The import is reported."
        self.assertEqual(plan["proof"]["T1"], line)
        done = self.record("T1", "verified", self.proof("T1", one))
        self.assertIn(line, done["text"])
        # A box ticks only from a passing row (C042).
        self.assertEqual(self.verify("tick-acceptance", SLUG)["would_tick"], ["A1"])
        bare = self.after("branch", self.branch)
        self.assertNotIn("T2", bare["proof"])  # not built, not in the verify


class AutoVerifyBeside(AutoVerify):
    beside = True


if __name__ == "__main__":
    unittest.main()
