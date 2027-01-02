"""Threads (2.0.0-alpha.24): review threads and review fix-plan, in both setups and on both hosts.

Thread statuses come from the hand-written thread fixtures of both hosts; the done rule runs on the temporary
repo's own history. No test starts gh or az, and nothing is written.
"""

from __future__ import annotations

import unittest

import support  # noqa: F401  puts v2/ on sys.path before crav1_2 imports
from crav1_2 import review_threads as rt
from test_review import AZ, GH, BRANCH, ReviewCase, commit_files
from ship_support import git, tree, write

GH_T = {**GH, "resolved": ("github-review-threads", "all-resolved")}
AZ_T = {**AZ, "resolved": ("azure-pr-threads-cases", "all-fixed")}


def row(status_input: dict) -> dict:
    base = {"id": 1, "author": "person A", "file": "src/a.py", "line": 3, "first_line": "Name it.",
            "resolved": False, "declined": False}
    return {**base, **status_input}


class Statuses(unittest.TestCase):
    def test_each_status(self):
        self.assertEqual(rt._status(row({}), None, None)[0], "waiting on the author")
        self.assertEqual(rt._status(row({"first_line": "Why this?"}), None, None)[0], "needs the author")
        self.assertEqual(rt._status(row({"author": None}), None, None)[0], "open")
        self.assertEqual(rt._status(row({"author": "person B"}), "person B", None)[0], "waiting on the reviewer")
        self.assertEqual(rt._status(row({"resolved": True}), None, None), ("agreed", ["resolved, code unchanged"]))
        self.assertEqual(rt._status(row({"resolved": True, "file": None}), None, None), ("agreed",
                                                                                         ["changed, check it"]))
        self.assertEqual(rt._status(row({"resolved": True, "declined": True}), None, None)[0], "declined")
        self.assertEqual(rt._status(row({}), None, "a" * 40), ("done " + "a" * 12, ["done, thread still active"]))

    def test_fix_plan_rows_and_their_order(self):
        rows = [{**row({"id": 1}), "status": "declined"}, {**row({"id": 2}), "status": "needs the author"},
                {**row({"id": 3}), "status": "waiting on the author"}, {**row({"id": 4}), "status": "agreed"},
                {**row({"id": 5}), "status": "done abc"}, {**row({"id": 6}), "status": "waiting on the reviewer"}]
        plan = rt.plan_rows(rows)
        self.assertEqual([(item["thread"], item["kind"]) for item in plan],
                         [(3, "fix"), (4, "fix"), (2, "decision"), (1, "skip")])
        self.assertTrue(all(item["why"] for item in plan))


class GitHubInside(ReviewCase):
    HOST = GH_T

    def test_threads_statuses_mode_and_ready_line(self):
        before, files = self.log_bytes(), (tree(self.project), tree(self.code))
        out, _ = self.review(["open", "threads", "checks", "checks"], "threads", "41", "as-author")
        self.assertEqual(out["mode"], "as-author")
        self.assertFalse(out["guessed"])
        statuses = [item["status"] for item in out["rows"]]
        self.assertIn("waiting on the author", statuses)
        self.assertIn("agreed", statuses)
        self.assertEqual(out["ready"], "no")
        self.assertTrue(any("open thread" in reason for reason in out["reasons"]))
        self.assertTrue(out["drafts"])
        self.assertTrue(out["drafts"][0]["text"].startswith("I "))
        self.assertIn("Waiting on you:", out["text"])
        self.assertIn("Reply drafts (nothing is posted):", out["text"])
        self.assertEqual(self.log_bytes(), before)
        self.assertEqual((tree(self.project), tree(self.code)), files)

    def test_the_mode_is_guessed_and_said(self):
        out, _ = self.review(["open", "threads", "checks", "checks"], "threads", "41")
        self.assertTrue(out["guessed"])
        self.assertEqual(out["mode"], "as-author")  # the head branch is checked out here
        self.assertIn("guessed", out["text"])
        git(self.code, "switch", "-q", "main")
        out, _ = self.review(["open", "threads", "checks", "checks"], "threads", "41")
        self.assertEqual(out["mode"], "as-reviewer")
        self.assertIn("Run next:", out["ending"])

    def test_all_resolved_with_green_checks_and_a_draft(self):
        out, _ = self.review(["open", "resolved", "checks", "checks"], "threads", "41", "as-reviewer")
        self.assertEqual({item["status"] for item in out["rows"]}, {"agreed"})
        self.assertIn("agreed, not done", "; ".join(out["reasons"]))
        out, _ = self.review(["draft", "resolved", "checks", "checks"], "threads", "41", "as-reviewer")
        self.assertIn("draft", out["reasons"])

    def test_the_done_rule_with_and_without_an_anchor(self):
        since = git(self.code, "rev-parse", "HEAD").strip()
        write(self.code, {"src/sample/module.py": "TIMEOUT = 45\n"})
        fixed = commit_files(self.code, "Fix the timeout", "src/sample/module.py")
        self.assertEqual(rt.done_commit(self.code, fixed, "src/sample/module.py", 1, since), fixed)
        self.assertEqual(rt.done_commit(self.code, fixed, "/src/sample/module.py", 1, since), fixed)
        self.assertIsNone(rt.done_commit(self.code, fixed, None, None, since))
        self.assertIsNone(rt.done_commit(self.code, fixed, "src/sample/module.py", 1, None))
        self.assertIsNone(rt.done_commit(self.code, fixed, "tests/test_module.py", 1, since))

    def test_fix_plan_is_read_only_and_asks(self):
        before = self.log_bytes()
        out, _ = self.review(["open", "threads"], "fix-plan", "41")
        self.assertEqual(out["question"], "Apply this fix plan?")
        # The card asks it, once: the text before it does not ask it again (C003).
        from crav1_2.cli import _plain_text  # noqa: PLC0415  the plain output the engine prints

        self.assertIn("\nCard: Apply this fix plan?\n", "\n" + out["card_text"])
        self.assertNotIn("Apply this fix plan?", out["text"])
        self.assertEqual(_plain_text(out).count("Apply this fix plan?"), 1)
        self.assertEqual(out["rows"][0]["kind"], "fix")
        self.assertIn(BRANCH, out["text"])
        self.assertEqual(self.log_bytes(), before)
        self.assertIn("no yes", self.refused_review(["open", "threads"], "fix-plan", "41", "yes"))

    def test_an_unreadable_host_shows_the_recorded_state(self):
        out, _ = self.review(["open"], "threads", "41")
        self.assertEqual(out["read"], "host-unreadable")
        self.assertIn("Recorded state: no review recorded", out["text"])
        self.assertIn("No fix plan", self.refused_review(["open"], "fix-plan", "41"))

    def test_since_last_with_no_record(self):
        out, _ = self.review(["open", "threads", "checks", "checks"], "threads", "41", "since-last")
        self.assertIn("No review recorded for it yet", out["text"])


class GitHubBeside(GitHubInside):
    beside = True


class AzureInside(GitHubInside):
    HOST = AZ_T


class AzureBeside(AzureInside):
    beside = True


if __name__ == "__main__":
    unittest.main()
