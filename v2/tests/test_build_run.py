"""The lean brief and the optional launch (2.0.0-alpha.23), in both setups, with the launcher stubbed.

The launcher answers from the hand-written fixtures in ``host_fixtures/launcher-*.json`` through
``host_replay.replay_many``; no test starts a real launcher, and nothing reaches a network.
"""

from __future__ import annotations

import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from build_support import SLUG, BuildCase, raw, write
from host_replay import replay_many
from support import remove

from crav1_2 import build_run
from crav1_2.build_plan import build_word
from crav1_2.ids import new_id
from crav1_2.names import SKILL_PREFIX

QUEUED = [("launcher-launch", "queued")]


class Run(BuildCase):
    beside = False

    def word(self, pairs, *words: str) -> tuple[dict, list]:
        with replay_many(pairs) as fake:
            out = self.call(build_word, *words)
        for cmd, kwargs in fake.calls:
            self.assertIsInstance(cmd, list)
            self.assertFalse(kwargs.get("shell"))
            self.assertIsNotNone(kwargs.get("timeout"))
        return out, fake.calls

    def launch_refused(self, pairs, *words: str) -> str:
        before = self.log_bytes()
        with replay_many(pairs):
            message = self.refused(build_word, "launch", SLUG, *words, "yes")
        self.assertEqual(self.log_bytes(), before)
        return message

    def test_the_brief_is_lean(self):
        spec = self.project / "docs" / "specs" / SLUG / "spec.md"
        spec.parent.mkdir(parents=True, exist_ok=True)
        spec.write_text("# Spec\n\nThe import keeps every row the sample source sends.\n", encoding="utf-8")
        before, files = self.log_bytes(), self.trees()
        out, calls = self.word(QUEUED, "brief", SLUG)
        text = out["text"]
        self.assertTrue(text.startswith("---\nrepo: sample-org/sample-repo\nbase: main\n"))
        for line in (f"branch: {self.branch}", "tier: kit", "profile: build", "timeout_min: 120", "chain: on"):
            self.assertIn(line + "\n", text)
        self.assertIn(f"- T1 ({self.task('T1')}): Add the nightly import", text)
        self.assertIn(f"- T2 ({self.task('T2')}): Check the import rows", text)
        self.assertNotIn("T3 (", text)  # waits on T2
        self.assertNotIn("keeps every row", text)
        self.assertIn("The walk: for each listed task, in order, start a fresh sub-agent", text)
        self.assertIn(SKILL_PREFIX + "build-task-agent", text)
        for heading in ("# Goal", "# Scope", "# How", "# Done means", "# Tests to run", "# Do not touch", "# Notes"):
            self.assertIn(heading + "\n", text)
        self.assertNotIn("203.0.113", text)
        self.assertNotIn("@", text.replace("`build handover show", ""))
        self.assertEqual(self.log_bytes(), before)
        self.assertEqual(self.trees(), files)
        self.assertEqual([cmd for cmd, _kw in calls if Path(cmd[0]).name == "crav1-run"], [])

    def test_preview_starts_nothing_then_launch_records_after_a_good_answer(self):
        before = self.log_bytes()
        out, calls = self.word(QUEUED, "launch", SLUG)
        self.assertFalse(out["wrote"])
        self.assertEqual(out["command"], ["crav1-run", "launch", "--brief", "<temporary brief file>",
                                          "--timeout-min", "120"])
        self.assertEqual([cmd for cmd, _kw in calls if Path(cmd[0]).name == "crav1-run"], [])
        self.assertEqual(self.log_bytes(), before)
        out, calls = self.word(QUEUED, "launch", SLUG, "yes")
        launched = [(cmd, kw) for cmd, kw in calls if Path(cmd[0]).name == "crav1-run"]
        self.assertEqual(len(launched), 1)
        cmd, kwargs = launched[0]
        self.assertEqual(cmd[:3], ["crav1-run", "launch", "--brief"])
        self.assertEqual(cmd[-2:], ["--timeout-min", "120"])
        self.assertEqual(kwargs["timeout"], 60)
        self.assertFalse(Path(cmd[3]).exists())  # the temporary brief is gone
        self.assertNotIn(str(self.project), cmd[3])
        self.assertEqual(out["run_id"], "20261201-120000-sample")
        self.assertIn("running in the background on the build machine", out["text"])
        self.assertIn(f"build status {SLUG}", out["ending"])
        self.assertEqual(out["appended"], ["claim.taken"])  # the branch is recorded already
        claim = self.of("claim.taken")[-1]
        self.assertEqual((claim["owner"], claim["tasks"]), ("tester", [self.task("T1"), self.task("T2")]))

    def test_a_second_launch_resumes_and_renews_the_claim(self):
        self.ok_in(self.project, "task-add", SLUG, "Archive old rows", "yes")
        first, _calls = self.word(QUEUED, "launch", SLUG, "branch", self.branch, "task", "T4", "yes")
        self.assertEqual(first["appended"], ["branch.created", "claim.taken"])
        second, _calls = self.word([("launcher-launch", "queued-again")], "launch", SLUG, "branch", self.branch,
                                   "task", "T4", "yes")
        self.assertTrue(second["renewed"])
        self.assertEqual(second["appended"], ["claim.taken"])
        created = [item for item in self.of("branch.created") if item["name"] == self.branch]
        self.assertEqual(len(created), 2)  # ship branch, then the one launch that placed T4
        self.assertEqual(created[1]["tasks"], [self.task("T4")])
        claims = self.of("claim.taken")
        self.assertEqual(claims[0]["claim"], claims[1]["claim"])

    def test_refusals_before_the_launcher(self):
        self.ok_in(self.project, "task-add", SLUG, "Archive old rows", "yes")
        data = {"branch": new_id("branch"), "name": "feat/theirs", "base": "main",
                "slice": self.of("slice.created")[0]["slice"], "tasks": [self.task("T4")]}
        if self.beside:
            data["repo"] = self.where[1]
        self.as_person("person B", [raw("branch.created", data)])
        self.assertIn("started by person B", self.launch_refused(QUEUED, "branch", "feat/theirs"))
        self.assertIn("T3 is not ready: waits on T2", self.launch_refused(QUEUED, "task", "T3"))
        self.as_person("tester", [raw("approval.requested", {"approval": new_id("approval"), "role": "security",
                                                             "holds": [self.task("T1")]})])
        self.assertIn("held for approval", self.launch_refused(QUEUED, "task", "T1"))
        self.as_person("person A", [raw("claim.taken", {"claim": new_id("claim"),
                                                        "branch": self.of("branch.created")[0]["branch"],
                                                        "tasks": [self.task("T2")], "owner": "person A",
                                                        "until": "2099-01-01T00:00:00Z"})])
        self.assertIn("claimed by person A", self.launch_refused(QUEUED, "task", "T2"))
        # No word takes a time: the launch always carries BUILD_TIMEOUT_MIN.
        for words in (("minutes", "60"), ("hours", "2"), ("timeout", "60")):
            self.assertIn("Refused", self.launch_refused(QUEUED, *words))

    def test_refusals_from_the_launcher(self):
        for case, said in (("check-failed", "a check failed before anything ran"),
                           ("refused", "policy refused it"), ("not-json", "not a JSON answer")):
            with self.subTest(case=case):
                self.assertIn(said, self.launch_refused([("launcher-launch", case)]))
        with mock.patch.dict(os.environ, {"CRAV1_RUN_LAUNCHER": str(self.tmp / "missing" / "run-tool")}):
            self.assertIn("could not be started", self.launch_refused(QUEUED))
        broken = SimpleNamespace(run=mock.Mock(side_effect=subprocess.TimeoutExpired("crav1-run", 60)),
                                 TimeoutExpired=subprocess.TimeoutExpired, DEVNULL=subprocess.DEVNULL)
        with mock.patch.object(build_run, "subprocess", broken):
            self.assertIn("no answer within 60 s", self.launch_refused(QUEUED))

    def test_a_bad_value_never_reaches_the_command_line(self):
        odd = Path(tempfile.mkdtemp(prefix="odd folder "))
        self.addCleanup(lambda: remove(odd))
        with mock.patch.object(tempfile, "tempdir", str(odd)):
            self.assertIn("cannot go on the launcher's command line", self.launch_refused(QUEUED))
        self.assertEqual(list(odd.iterdir()), [])
        with self.assertRaises(Exception):
            build_run.safe("-x")

    def test_the_configured_launcher_is_split_into_words(self):
        with mock.patch.dict(os.environ, {"CRAV1_RUN_LAUNCHER": "'/opt/sample tools/run-wrapper' --profile sample"}):
            self.assertEqual(build_run.launcher(), ["/opt/sample tools/run-wrapper", "--profile", "sample"])
        with mock.patch.dict(os.environ, {"CRAV1_RUN_LAUNCHER": "/opt/sample/crav1-run"}):
            out, calls = self.word(QUEUED, "launch", SLUG, "yes")
        self.assertTrue(out["wrote"])
        cmd = next(cmd for cmd, _kw in calls if Path(cmd[0]).name == "crav1-run")
        self.assertEqual(cmd[:2], ["/opt/sample/crav1-run", "launch"])
        self.assertEqual(cmd[-2:], ["--timeout-min", str(build_run.BUILD_TIMEOUT_MIN)])
        self.assertEqual(build_run.BUILD_TIMEOUT_MIN, 120)


class RunBeside(Run):
    beside = True


if __name__ == "__main__":
    unittest.main()
