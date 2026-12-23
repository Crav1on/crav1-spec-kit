"""next-step (2.0.0-alpha.43, C133, C134): what to do next, ranked by rule from the event log.

The rule: held questions, kept security findings (counted as work), failed or unverified tasks, ready tasks, then
open nominations. only-mine keeps the items the events written for the caller name. Synthetic names only.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import unittest

import support  # noqa: F401  puts v2/ on sys.path before crav1_2 imports
from crav1_2 import help_rank, words
from crav1_2.ids import new_id
from crav1_2.repo import append_events, init_repo
from crav1_2.ship_git import event
from ship_support import git, new_repo
from support import V2, make_2_0_spec, open_question, remove, temp_dir

SLUG = "feed-intake"


class NextStepTest(unittest.TestCase):
    def setUp(self):
        self.root = temp_dir()
        self.addCleanup(lambda: remove(self.root))
        new_repo(self.root)
        init_repo(self.root)
        self.slice_id = make_2_0_spec(self.root, SLUG, "# Feed intake\n\n## Goal\n\nTake the feed in.\n")

    def task(self, label: str, **extra) -> str:
        task = new_id("task")
        append_events(self.root, [event("task.created", {"task": task, "slice": self.slice_id, "label": label,
                                                          **extra})])
        return task

    def ranks(self, *words_: str) -> list[str]:
        return [item["rank"] for item in help_rank.next_step(self.root, list(words_))["items"]]

    def test_held_question_ranks_above_ready_task(self):
        ready = self.task("Read the partner feed")
        question = open_question(self.root, self.slice_id, "Which window does the partner use?", 1)
        append_events(self.root, [event("question.held", {"question": question, "scope": "full"})])
        out = help_rank.next_step(self.root, [])
        ranks = [item["rank"] for item in out["items"]]
        self.assertEqual(ranks[0], "held-question", out["text"])
        self.assertLess(ranks.index("held-question"), len(ranks))
        # The question holds every task (scope full), so the ready task is not ready while it is held; lifting the
        # hold puts it back, still below a second held question.
        append_events(self.root, [event("question.unheld", {"question": question, "how": "answered"})])
        other = open_question(self.root, self.slice_id, "Who signs off the window?", 2)
        append_events(self.root, [event("question.held", {"question": other, "scope": "S2"})])
        out = help_rank.next_step(self.root, [])
        ids = [item["id"] for item in out["items"]]
        self.assertIn(ready, ids, out["text"])
        self.assertLess(ids.index(other), ids.index(ready))
        self.assertTrue(out["ending"].startswith("Run next:\nHeld question first:\n`"))
        self.assertIn(words.command("walk", "settle-questions", SLUG), out["ending"])
        self.assertIn(words.REMINDER, out["text"])
        self.assertFalse(out["wrote"])
        self.assertIn("Route position for feed-intake", out["text"])

    def test_security_finding_counts_as_work(self):
        self.task("Read the partner feed")
        failed = self.task("Store the feed")
        append_events(self.root, [event("verify.recorded", {"task": failed, "result": "failed",
                                                            "how": "the store test failed"})])
        review = new_id("review")
        finding = new_id("finding")
        struck = new_id("finding")
        nomination = new_id("nomination")
        append_events(self.root, [
            event("review.ran", {"review": review, "check": "security", "target": "spec", "ref": SLUG,
                                 "agent": "critic"}),
            event("finding.recorded", {"finding": finding, "review": review, "severity": "major",
                                       "text": "The feed token is logged", "state": "kept"}),
            event("finding.recorded", {"finding": struck, "review": review, "severity": "minor",
                                       "text": "A struck one", "state": "struck", "why": "not real"}),
            event("nomination.recorded", {"nomination": nomination, "kind": "bug", "text": "Retry loops forever",
                                          "slice": self.slice_id}),
        ])
        out = help_rank.next_step(self.root, [])
        ranks = [item["rank"] for item in out["items"]]
        self.assertEqual(ranks, ["security-finding", "failed-task", "ready-task", "nomination"], out["text"])
        ids = [item["id"] for item in out["items"]]
        self.assertIn(finding, ids)
        self.assertNotIn(struck, ids)
        self.assertIn("Kept security finding in feed-intake: The feed token is logged", out["text"])
        self.assertIn(words.command("walk", "edit-task", SLUG), out["text"])
        # A closed finding is no longer work.
        append_events(self.root, [event("finding.closed", {"finding": finding, "how": "fixed by a task"})])
        self.assertNotIn("security-finding", self.ranks())

    def test_only_mine(self):
        mine = self.task("Read the partner feed")
        git(self.root, "config", "user.name", "person B")
        theirs = self.task("Store the feed")
        git(self.root, "config", "user.name", "tester")
        every = [item["id"] for item in help_rank.next_step(self.root, [])["items"]]
        self.assertEqual(sorted(every), sorted([mine, theirs]))
        out = help_rank.next_step(self.root, ["only-mine"])
        self.assertEqual([item["id"] for item in out["items"]], [mine], out["text"])
        self.assertIn("Only the items written for tester", out["text"])
        # The same through the engine word, as the skill runs it, and plain text too.
        env = {**os.environ, "PYTHONPATH": str(V2)}
        done = subprocess.run([sys.executable, "-X", "utf8", "-m", "crav1_2", "guide", "next", "only-mine"],
                              cwd=self.root, env=env, capture_output=True, text=True, timeout=120)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual([item["id"] for item in json.loads(done.stdout)["items"]], [mine])
        with self.assertRaises(Exception):
            help_rank.next_step(self.root, ["only-mine", "only-mine"])

    def test_empty_log_names_the_starters(self):
        out = help_rank.next_step(self.root, ["with-designs"])
        self.assertEqual(out["items"], [])
        for skill, word in words.STARTERS.values():
            self.assertIn(words.command(skill, word), out["text"])
        self.assertIn(words.command("spec", "new-spec"), out["ending"])


if __name__ == "__main__":
    unittest.main()
