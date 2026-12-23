"""verify tick-acceptance, verify fix and verify bug (2.0.0-alpha.24; C042, C103, C104), in both setups."""

from __future__ import annotations

import unittest

from build_support import OPEN_ITEMS, SLUG, git, raw
from test_verify import SPEC, VerifyCase

from crav1_2.build_plan import build_word
from crav1_2.names import COMMAND_PREFIX
from crav1_2.paths import spec_rel
from crav1_2.verify import verify_word


class Fix(VerifyCase):
    def fix(self, *words: str) -> dict:
        before, trees = self.log_bytes(), self.trees()
        out = self.verify("fix", SLUG, *words)
        self.assertEqual(self.log_bytes(), before)
        self.assertEqual(self.trees(), trees)
        return out

    def test_queue_order_and_exclusions(self):
        (self.project / spec_rel(SLUG)).write_text(SPEC, encoding="utf-8")
        empty = self.fix()
        self.assertIn("Nothing in the fix queue.", empty["text"])
        self.assertIn("Not built (T1, T2, T3): goes to build", empty["text"])
        self.assertIn("Acceptance with no task (A1, A2, A3, AC4): goes to the plan", empty["text"])
        self.call(build_word, "stop", SLUG, "T1", "reason", "needs_fix", "handover-file",
                  self.handover_file(OPEN_ITEMS, "stop.md"), "yes")
        two = self.build("T2")
        self.build("T3")
        self.record("T3", "failed", "`python3 -m unittest tests.test_t3` failed: 2 rows short")
        out = self.fix()
        self.assertEqual(out["queue"], ["T3", "T2", "T1"])  # failed, claimed done unverified, stopped
        self.assertIn("Fix F1: T3 Report the import result (failed)", out["text"])
        self.assertIn("Latest verify row: failed: `python3 -m unittest tests.test_t3` failed: 2 rows short", out["text"])
        self.assertIn(f"Fix on: {self.branch}", out["text"])
        self.assertIn("Also in the queue: F2 T2 (claimed done, unverified); F3 T1 (stopped: needs_fix).", out["text"])
        # 2.0.0-alpha.37: the settled rule text replaces "Smallest fix only", and one fresh worker per item.
        for rule in ("Make the smallest change that removes the confirmed cause.", "Never edit spec.md",
                     "never weaken the failing check", "no unrelated refactor", "quote the failure",
                     "the repository tests", "tick only after the merge", "One fresh worker per item",
                     "one item per turn"):
            self.assertIn(rule, out["text"])
        self.assertNotIn("Smallest fix only", out["text"])
        self.assertIn("verify record feed-intake T3", out["ending"])
        self.record("T2", "verified", self.proof("T2", two))
        self.assertEqual(self.fix()["queue"], ["T3", "T1"])

    def test_queue_order_failed_unverified_then_nominations_oldest_first(self):
        # A7 D3 (2.0.0-alpha.37): failed tasks, tasks claimed done but unverified, stopped, then open nominations.
        first = self.ok("nominate", "add", "small-fix", "Typo in the log line", "spec", SLUG, "yes")
        second = self.ok("nominate", "add", "change", "Retry three times", "spec", SLUG, "yes")
        bug = self.ok("nominate", "add", "bug", "The import drops a row", "spec", SLUG, "yes")
        two = self.build("T2")
        three = self.build("T3")
        self.record("T3", "failed", "`python3 -m unittest tests.test_t3` failed")
        out = self.fix()
        self.assertEqual(out["queue"], ["T3", "T2", first["handle"], second["handle"], bug["handle"]])
        self.assertEqual(out["item"], "T3")
        self.assertIn(f"F3 {first['handle']} (nominated small-fix)", out["text"])
        self.assertIn("3 items nominated:", out["ending"])
        self.record("T3", "verified", self.proof("T3", three))
        self.record("T2", "verified", self.proof("T2", two))
        oldest = self.fix()
        self.assertEqual(oldest["item"], first["handle"])
        self.assertIn("Rules:", oldest["text"])
        self.ok("nominate", "dismiss", first["handle"], "yes")
        self.ok("nominate", "dismiss", second["handle"], "yes")
        # A nominated bug with no confirmed cause goes to the root-cause page; it gets no fix rules yet.
        cause = self.fix()
        self.assertEqual(cause["item"], bug["handle"])
        self.assertIn("Cause: not confirmed. The root-cause page comes first", cause["text"])
        self.assertNotIn("Rules:", cause["text"])
        self.assertIn(f"build cause {SLUG} {bug['handle']} evidence", cause["ending"])
        self.assertIn("is closed", self.refused(verify_word, "fix", SLUG, first["handle"]))

    def test_a_named_task_inside_and_outside_the_queue(self):
        self.build("T1")
        self.build("T2")
        self.record("T2", "failed", "`make test` failed")
        out = self.fix("T1")
        self.assertEqual(out["item"], "T1")
        self.assertEqual(out["queue"], ["T1", "T2"])
        outside = self.fix("T3")
        self.assertIsNone(outside["item"])
        self.assertIn("T3 is not built: it goes to build", outside["text"])
        self.assertIn(f"`{COMMAND_PREFIX}build build-branch {SLUG}`", outside["ending"])
        self.assertIn("not a task of", self.refused(verify_word, "fix", SLUG, "T9"))

    def test_a_base_branch_is_refused(self):
        self.build("T1")
        git(self.code, "switch", "-q", "-c", "release/sample")  # a base branch with the same tree and log
        said = self.refused(verify_word, "fix", SLUG)
        self.assertIn("release/sample is a base branch", said)
        self.assertIn(f"`{COMMAND_PREFIX}ship new-branch {SLUG}`", said)
        self.assertIn(f"fix/{SLUG}", said)


class Acceptance(VerifyCase):
    def setUp(self):
        super().setUp()
        self.spec = self.project / spec_rel(SLUG)
        self.spec.write_text(SPEC, encoding="utf-8")
        git(self.project, "add", "-A")
        git(self.project, "commit", "-q", "-m", "spec")

    def test_ticks_only_from_a_passing_row_naming_the_item(self):
        one = self.build("T1")
        two = self.build("T2")
        three = self.build("T3")
        self.record("T1", "verified", self.proof("T1", one) + " (A1)")
        self.record("T2", "failed", "`python3 -m unittest tests.test_rows` failed for A2")
        self.record("T3", "verified", self.proof("T3", three) + " proves AC4")
        before, spec = self.log_bytes(), self.spec.read_bytes()
        preview = self.verify("tick-acceptance", SLUG)
        self.assertFalse(preview["wrote"])
        self.assertEqual(preview["would_tick"], ["A1"])
        self.assertIn("- open A2 The rows are counted: T2 failed", preview["text"])
        self.assertIn("- proven AC4 The import is reported (scenario, no box; proven by T3)", preview["text"])
        self.assertEqual((self.log_bytes(), self.spec.read_bytes()), (before, spec))
        done = self.verify("tick-acceptance", SLUG, "yes")
        self.assertEqual(done["ticked"], ["A1"])
        self.assertEqual(done["appended"], [])
        self.assertEqual(self.log_bytes(), before)  # a file edit, no event
        after = self.spec.read_text(encoding="utf-8")
        self.assertEqual(after, SPEC.replace("- [ ] A nightly file is imported", "- [x] A nightly file is imported"))
        self.assertIn("### AC4: The import is reported", after)  # a scenario is never rewritten
        self.assertIn("Nothing to tick", self.verify("tick-acceptance", SLUG)["text"])
        # tick-acceptance ticks no task; the verified rows ticked theirs (seen verify, 2.0.0-alpha.38).
        self.assertEqual({row["seen"] for row in self.of("task.ticked")}, {"verify"})
        self.record("T2", "verified", self.proof("T2", two) + " A2")
        self.assertEqual(self.verify("tick-acceptance", SLUG)["would_tick"], ["A2"])

    def test_unmatched_items_stay_open_and_no_spec_is_refused(self):
        one = self.build("T1")
        self.record("T1", "verified", self.proof("T1", one))
        out = self.verify("tick-acceptance", SLUG)
        self.assertIn("- open A1 A nightly file is imported: no passing verify row names it", out["text"])
        self.assertIn("- open AC4 The import is reported: no passing verify row names it (scenario, no box)",
                      out["text"])
        self.spec.unlink()
        self.assertIn("no spec.md", self.refused(verify_word, "tick-acceptance", SLUG, "yes"))

    def test_a_task_label_naming_the_item_counts(self):
        self.ok_in(self.project, "task-add", SLUG, "Count the rows (A2)", "yes")
        four = self.build("T4")
        self.record("T4", "verified", self.proof("T4", four))
        self.assertEqual(self.verify("tick-acceptance", SLUG)["would_tick"], ["A2"])


class Bug(VerifyCase):
    def bug(self, *words: str) -> dict:
        before, trees = self.log_bytes(), self.trees()
        out = self.verify("bug", SLUG, *words)
        self.assertEqual(self.log_bytes(), before)
        self.assertEqual(self.trees(), trees)
        return out

    def test_the_block_for_each_lane(self):
        (self.project / spec_rel(SLUG)).write_text(SPEC, encoding="utf-8")
        self.build("T1")
        cases = {
            "Specify": ("The spec is silent on files over 2 GB", "production"),
            "Plan": ("The plan never named the retry check", "report"),
            "Build": ("The import drops the last row", "production"),
            "host setup": ("The pipeline lacks the environment variable for the feed", "production"),
        }
        for lane, (text, seen) in cases.items():
            with self.subTest(lane=lane):
                out = self.bug(text, "seen", seen, "shipping", "yes", "breaks", "the nightly import")
                lines = out["text"].splitlines()
                self.assertEqual([line.split(":", 1)[0] for line in lines], ["Bug", "Seen", "Breaks", "Lane", "Why"])
                self.assertEqual(lines[3], f"Lane: {lane}")
                self.assertEqual(lines[2], "Breaks: the nightly import")
                self.assertTrue(out["ending"].startswith("Run next:"))
        # new-spec is built (2.0.0-alpha.31): the Specify lane offers it from the words table.
        self.assertIn(f"`{COMMAND_PREFIX}spec new-spec`", self.bug(cases["Specify"][0], "seen", "production")["ending"])
        # 2.0.0-alpha.47: the Plan lane names the built make-plan word, never a later release.
        plan_ending = self.bug(cases["Plan"][0], "seen", "report")["ending"]
        self.assertIn(f"`{COMMAND_PREFIX}walk make-plan {SLUG}`", plan_ending)
        self.assertNotIn("later release", plan_ending)
        # 2.0.0-alpha.37: the Build lane goes to the shared root-cause page, not straight to a build.
        self.assertIn(f'`build cause {SLUG} "The import drops the last row" seen production`',
                      self.bug(cases["Build"][0], "seen", "production")["ending"])

    def test_an_outside_defect_with_no_spec_starts_in_specify(self):
        out = self.bug("Exports fail for long names", "seen", "report")
        self.assertIn("Lane: Specify", out["text"])
        self.assertIn("Breaks: not said", out["text"])

    def test_the_missing_seen_question_and_no_bug_text(self):
        out = self.bug("The import drops the last row")
        self.assertEqual(out["options"], ["verify", "report", "production", "ci"])  # ci: 2.0.0-alpha.28
        self.assertIn("Where was it seen? Choose one: verify", out["text"])
        self.assertNotIn("Lane:", out["text"])
        # The build fix-bug option word says the same as seen <word>.
        self.assertEqual(self.bug("The import drops the last row", "seen-in-ci")["text"],
                         self.bug("The import drops the last row", "seen", "ci")["text"])
        self.assertIn("Seen: ci", self.bug("The import drops the last row", "seen-in-ci")["text"])
        self.assertIn("does not go hunting", self.refused(verify_word, "bug", SLUG))
        self.assertIn("does not go hunting", self.refused(verify_word, "bug", SLUG, "seen", "verify"))
        self.assertIn("seen is one of", self.refused(verify_word, "bug", SLUG, "x fails", "seen", "chat"))

    def test_not_a_real_bug_and_the_fix_queue(self):
        nothing = "Run next: nothing needed now.\n"
        flaky = self.bug("The rows check is flaky", "seen", "report")
        self.assertIn("Lane: not a real bug", flaky["text"])
        self.assertEqual(flaky["ending"], nothing)
        (self.project / spec_rel(SLUG)).write_text(SPEC, encoding="utf-8")
        self.assertIn("Lane: Build", self.bug("The rows check is flaky and keeps blocking the merge", "seen",
                                              "report")["text"])
        unfinished = self.bug("T2 does not count rows", "seen", "report")
        self.assertIn("T2 is not finished; it stays that task", unfinished["text"])
        self.assertEqual(unfinished["ending"], nothing)
        design = self.bug("A design gap: undecided retry count", "seen", "report")
        self.assertIn("a design gap found before build stays in the spec", design["text"])
        self.assertEqual(design["ending"], nothing)
        queue = self.bug("The import drops the last row", "seen", "verify", "shipping", "no")
        self.assertIn("Lane: fix queue", queue["text"])
        self.assertIn(f"`{COMMAND_PREFIX}build fix-item {SLUG}`", queue["ending"])


class FixBeside(Fix):
    beside = True


class AcceptanceBeside(Acceptance):
    beside = True


class BugBeside(Bug):
    beside = True


if __name__ == "__main__":
    unittest.main()
