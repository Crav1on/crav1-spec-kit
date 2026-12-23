"""Guided tasks (2.0.0-alpha.38; C150, A6 D5, A7 D7), in both setups.

A guided task is a ``checks: manual`` task: the steps file ``<specs>/<slug>/manual/<T>.md`` lists steps a person
follows, each with its read-only check. Done is a verified row ticked by the user, with no pull request, and the
build stops at it without counting it as a failure.
"""

from __future__ import annotations

import unittest

from build_support import SLUG, BuildCase

from crav1_2.build_guided import steps_rel
from crav1_2.build_plan import build_word
from crav1_2.verify import verify_word

STEPS = """# Guided steps: T4 Turn on the nightly schedule

## Step 1: Turn on the nightly schedule in the scheduler settings
Do: open the settings page and switch the nightly run on.
Check: `gh api repos/sample-org/sample-repo/actions/workflows --jq .workflows[0].state`

## Step 2: Confirm the first run is queued
Check: `gh run list --limit 1`
"""


class Guided(BuildCase):
    beside = False

    def setUp(self):
        super().setUp()
        self.ok_in(self.project, "task-add", SLUG, "Turn on the nightly schedule", "checks", "manual", "yes")
        self.steps = self.project / steps_rel(SLUG, "T4")

    def guided(self, *words: str) -> dict:
        return self.call(build_word, "guided", SLUG, "T4", *words)

    def write_steps(self, text: str = STEPS) -> None:
        self.steps.parent.mkdir(parents=True, exist_ok=True)
        self.steps.write_text(text, encoding="utf-8")

    def test_guided_task_ticks_with_no_pr(self):
        self.write_steps()
        waits = {row["handle"]: row["why"] for row in self.call(build_word, "next", SLUG)["waiting"]}
        self.assertIn("not a failure", waits["T4"])
        self.assertIn(f"`build guided {SLUG} T4`", waits["T4"])
        fix = self.call(verify_word, "fix", SLUG)
        self.assertNotIn("T4", [item.get("handle") for item in fix.get("queue_items", [])])
        self.assertNotIn("T4", fix.get("queue", []))  # not in the fix queue: not a failure
        how = "`gh run list --limit 1` shows the nightly run queued"
        preview = self.guided("done", "how", how)
        self.assertFalse(preview["wrote"])
        done = self.guided("done", "how", how, "yes")
        self.assertEqual(done["appended"], ["verify.recorded", "task.ticked"])
        task = self.task("T4")
        self.assertEqual(self.of("task.ticked"), [{"task": task, "seen": "user"}])
        self.assertEqual(self.of("verify.recorded")[-1], {"task": task, "result": "verified", "how": how})
        self.assertTrue(self.state()["tasks"][task]["done"])
        self.assertEqual(self.of("pr.opened"), [])
        self.assertEqual([row["status"] for row in self.call(verify_word, "show", SLUG)["tasks"]
                          if row["handle"] == "T4"], ["verified"])
        self.assertIn("already done", self.refused(build_word, "guided", SLUG, "T4", "done", "how", how, "yes"))

    def test_each_step_shows_read_only_check(self):
        self.assertIn("has no steps file yet", self.refused(build_word, "guided", SLUG, "T4"))
        self.write_steps()
        shown = self.guided()
        self.assertEqual(shown["problems"], [])
        self.assertEqual([step["check"] for step in shown["steps"]],
                         ["gh api repos/sample-org/sample-repo/actions/workflows --jq .workflows[0].state",
                          "gh run list --limit 1"])
        self.assertIn("1. Turn on the nightly schedule in the scheduler settings. Check (read-only): `gh api",
                      shown["text"])
        self.assertIn("2. Confirm the first run is queued. Check (read-only): `gh run list --limit 1`", shown["text"])
        # A step with no check, or a check that writes, is named and blocks done.
        self.write_steps(STEPS + "\n## Step 3: Set the schedule secret\nCheck: `gh secret set NIGHTLY`\n\n"
                                 "## Step 4: Tell the team\n")
        shown = self.guided()
        self.assertIn("step 3's check `gh secret set NIGHTLY` writes; a check only reads", shown["problems"])
        self.assertIn("step 4 has no `Check:` line with its read-only command in a code span", shown["problems"])
        said = self.refused(build_word, "guided", SLUG, "T4", "done", "how", "`gh run list` shows it", "yes")
        self.assertIn("Each step shows its read-only check", said)

    def test_the_make_plan_stub_is_read_and_its_placeholders_are_no_check(self):
        from crav1_2.plan import manual_stub  # noqa: PLC0415

        self.write_steps(manual_stub({"label": "Turn on the nightly schedule", "steps": ["Switch it on", "Confirm"]}))
        shown = self.guided()
        self.assertEqual([step["what"] for step in shown["steps"]], ["Switch it on", "Confirm"])
        self.assertEqual(shown["problems"], [f"step {n} has no `Check:` line with its read-only command in a code span"
                                             for n in (1, 2)])
        self.write_steps("# Guided steps\n\n1. Switch it on\n   Check: `gh run list --limit 1`\n")
        self.assertEqual(self.guided()["problems"], [])

    def test_only_a_guided_task(self):
        self.assertIn("is not a guided task", self.refused(build_word, "guided", SLUG, "T1"))


class GuidedBeside(Guided):
    beside = True


if __name__ == "__main__":
    unittest.main()
