"""The shared posted-text check and the engine-built pull request body (2.0.0-alpha.28).

Everything written outside the kit is plain: it says feature and names no kit word, task handle, kit id or kit
path. One check, ``review plain``, used by open-pr, release-pr, review post and replies. The engine builds the
pull request body; a failed task stays out of it, the pull request still opens as a normal one, and the user is
told. Host calls are replayed from host_fixtures; git runs on temporary repos with a local bare remote.
"""

from __future__ import annotations

import os
import subprocess
import sys
import unittest

from support import V2

from crav1_2 import names, ship_git, ship_pr
from crav1_2.errors import EngineError
from crav1_2.review_post import plain_problems, post_word
from host_replay import replay_many
from ship_support import SLUG, ShipCase, write
from test_ship_pr import GH_OPEN
from test_verify import VerifyCase

PLAIN = ("Adds the nightly import feature.\n\nThe import reads the feed each night and counts the rows. Run the "
         "import once and compare the row count with the file.\n")


def review_plain(text: str) -> subprocess.CompletedProcess:
    env = {**os.environ, "PYTHONPATH": str(V2)}
    return subprocess.run([sys.executable, "-X", "utf8", "-m", "crav1_2", "review", "plain"], input=text, text=True,
                          capture_output=True, env=env, timeout=120, cwd=V2)


class Check(unittest.TestCase):
    def test_body_with_T3_or_specs_path_is_refused(self):
        for text, found in (("Builds T3 and the import.\n", "task handle T3"),
                            (f"See {names.SPECS_DIR}/feed-intake/spec.md.\n", f"kit path {names.SPECS_DIR}/"),
                            (f"Notes in {names.PROJECT_DIR}/events.jsonl\n", f"kit path {names.PROJECT_DIR}/"),
                            ("Closes task_01J00000000000000000000001\n", "kit id task_01J00000000000000000000001"),
                            ("The spec and the SoT say so.\n", "kit word spec"),
                            ("Per the handover of the slice.\n", "kit word handover"),
                            ("Run ready-check first.\n", "kit word ready-check")):
            with self.subTest(text=text):
                done = review_plain(text)
                self.assertEqual(done.returncode, 2, done.stdout)
                self.assertTrue(done.stderr.startswith("Refused:"), done.stderr)
                self.assertIn(f"line 1: {found}", done.stderr)
        self.assertIn("line 2: kit word SoT", "\n".join(plain_problems("Plain.\nThe SoT says so.\n")))

    def test_plain_body_passes(self):
        done = review_plain(PLAIN)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("Plain:", done.stdout)
        # Ordinary English stays allowed: build, design, review, catch up, go ahead, HTTP/2, Python3.
        self.assertEqual(plain_problems("Fix the build; review the design; catch-up and go-ahead; HTTP/2, "
                                        "Python3, AT3.\n"), [])
        body = ship_pr.pr_body("Add the nightly import", None, ["Read the feed", "Count the rows"])
        self.assertEqual(plain_problems(body), [])
        self.assertIn("## About this feature", body)
        self.assertNotRegex(body, r"\bT\d|Verified:")


class Post(ShipCase):
    beside = False

    def test_review_post_runs_the_check(self):
        block = self.tmp / "review.md"
        block.write_text("I read the change.\n\nVerdict: Changes needed\n\nBugs\n- T2 breaks the spec\n  the whole "
                         "change\n", encoding="utf-8")
        before = self.log_bytes()
        with replay_many([("github-pr-view", "open-mergeable")]) as fake:
            with self.assertRaises(EngineError) as caught:
                post_word(self.project, 41, None, ["body-file", str(block)], True)
        message = caught.exception.message
        self.assertIn("the review is written outside the kit and must be plain", message)
        self.assertIn("task handle T2", message)
        self.assertIn("kit word spec", message)
        self.assertEqual([call for call in fake.hosts if call[:3] in (["gh", "pr", "review"],
                                                                     ["gh", "pr", "comment"])], [])
        self.assertEqual(self.log_bytes(), before)


class FailedTask(VerifyCase):
    beside = False

    def test_failed_task_still_opens_normal_pr_and_tells_user(self):
        one = self.build("T1")
        self.record("T1", "verified", self.proof("T1", one))
        two = self.build("T2")
        self.record("T2", "failed", self.proof("T2", two))
        self.call(ship_git.commit_command, SLUG, "and-push", "yes")
        about = self.tmp / "about.md"
        about.write_text("The import reads the feed each night.\n", encoding="utf-8")
        with replay_many(GH_OPEN) as fake:
            out = ship_git.ship_word(self.project, ["pr", SLUG, "title", "Add the nightly import", "body-file",
                                                   str(about), "yes", *self.where])
        self.assertTrue(out["wrote"])
        self.assertFalse(out["draft"])
        create = [call for call in fake.hosts if call[:3] == ["gh", "pr", "create"]]
        self.assertEqual(len(create), 1)
        self.assertNotIn("--draft", create[0])
        # The user is told, with suggestions; the body names neither the failure nor any handle.
        self.assertTrue(any(line.startswith("T2 ") and "failed" in line for line in out["told"]))
        self.assertIn("Told: T2", out["text"])
        self.assertIn(f"{names.COMMAND_PREFIX}build fix-item {SLUG}", out["text"])
        body = next(kwargs for cmd, kwargs in fake.calls if cmd[1:4] == ["pr", "create", "--base"])["input"]
        self.assertEqual(plain_problems(body), [])
        self.assertIn("The import reads the feed each night.", body)
        self.assertNotIn("failed", body)
        self.assertNotRegex(body, r"\bT\d")


if __name__ == "__main__":
    unittest.main()
