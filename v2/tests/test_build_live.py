"""build live: run a live task only after a recorded yes (2.0.0-alpha.23, C097), in both setups.

mark appends approval.requested (role live) and holds the task; approve appends approval.recorded and the hold
clears. The hold shows in view_model.task_state, in build next (Waiting) and as a refusal in build launch. No
test starts a launcher: build launch is replayed and refuses before it would call one.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import unittest
from pathlib import Path

from build_support import SLUG, BuildCase, git
from host_replay import replay_many
from support import remove
from test_handover import _alpha22_engine

from crav1_2 import view_model as vm
from crav1_2.build_plan import build_word
from crav1_2.paths import PROJECT_DIR


class Live(BuildCase):
    beside = False

    def live(self, *words: str) -> dict:
        return self.call(build_word, "live", SLUG, *words)

    def waiting(self) -> dict[str, str]:
        return {row["handle"]: row["why"] for row in self.call(build_word, "next", SLUG)["waiting"]}

    def ready(self) -> list[str]:
        out = self.call(build_word, "next", SLUG)
        return [row["handle"] for entry in out["branches"] for row in entry["tasks"]]

    def task_state(self, handle: str) -> str:
        state = self.state()
        task = state["tasks"][self.task(handle)]
        return vm.task_state(state, task, vm.task_handles(state))[0]

    def test_mark_previews_then_holds_the_task(self):
        before, files = self.log_bytes(), self.trees()
        preview = self.live("T2", "mark")
        self.assertFalse(preview["wrote"])
        self.assertIn("Would mark T2 as a task that runs live", preview["text"])
        self.assertIn("Wrote nothing.", preview["text"])
        self.assertTrue(preview["ending"].startswith("Run next:\n"))
        self.assertIn(f"`build live {SLUG} T2 mark`", preview["ending"])
        self.assertEqual(self.log_bytes(), before)
        self.assertEqual(self.trees(), files)
        out = self.live("T2", "mark", "yes")
        self.assertTrue(out["wrote"])
        self.assertEqual(out["appended"], ["approval.requested"])
        made = self.of("approval.requested")
        self.assertEqual(len(made), 1)
        self.assertEqual(made[0]["role"], "live")
        self.assertEqual(made[0]["holds"], [self.task("T2")])
        self.assertEqual(made[0]["slice"], self.of("slice.created")[0]["slice"])
        self.assertEqual(self.task_state("T2"), "held")
        why = self.waiting()["T2"]
        self.assertTrue(why.startswith("needs the live yes"), why)
        self.assertIn(f"`build live {SLUG} T2 approve`", why)
        self.assertEqual(self.ready(), ["T1"])
        self.assertIn("Waiting: T2 Check the import rows: needs the live yes",
                      self.call(build_word, "next", SLUG)["ending"])

    def test_build_launch_refuses_a_held_live_task(self):
        self.live("T2", "mark", "yes")
        before = self.log_bytes()
        with replay_many([("launcher-launch", "queued")]) as fake:
            message = self.refused(build_word, "launch", SLUG, "task", "T2", "yes")
        self.assertIn("T2 is not ready: needs the live yes", message)
        self.assertEqual([cmd for cmd, _kw in fake.calls if Path(cmd[0]).name == "crav1-run"], [])
        self.assertEqual(self.log_bytes(), before)

    def test_approve_clears_the_hold(self):
        self.live("T2", "mark", "yes")
        before = self.log_bytes()
        preview = self.live("T2", "approve")
        self.assertIn("Would record the live yes for T2", preview["text"])
        self.assertEqual(self.log_bytes(), before)
        out = self.live("T2", "approve", "yes")
        self.assertEqual(out["appended"], ["approval.recorded"])
        recorded = self.of("approval.recorded")
        self.assertEqual(recorded, [{"approval": self.of("approval.requested")[0]["approval"], "role": "live"}])
        self.assertEqual(self.task_state("T2"), "ready")
        self.assertNotIn("T2", self.waiting())
        self.assertEqual(self.ready(), ["T1", "T2"])
        self.assertIn(f"build next {SLUG} task T2", out["ending"])

    def test_refusals(self):
        self.assertIn("not marked live", self.refused(build_word, "live", SLUG, "T1", "approve", "yes"))
        self.live("T1", "mark", "yes")
        self.assertIn("already marked live", self.refused(build_word, "live", SLUG, "T1", "mark", "yes"))
        self.live("T1", "approve", "yes")
        self.assertIn("already recorded", self.refused(build_word, "live", SLUG, "T1", "approve", "yes"))
        self.assertIn("already has its live yes", self.refused(build_word, "live", SLUG, "T1", "mark", "yes"))
        self.assertIn("not a task", self.refused(build_word, "live", SLUG, "T9", "mark"))
        self.assertIn("mark|approve", self.refused(build_word, "live", SLUG, "T1", "start"))
        self.assertIn("mark|approve", self.refused(build_word, "live", SLUG, "T1"))

    def test_approve_needs_a_person(self):
        self.live("T2", "mark", "yes")
        git(self.project, "config", "user.name", "")
        self.addCleanup(lambda: git(self.project, "config", "user.name", "tester"))
        self.assertIn("user.name", self.refused(build_word, "live", SLUG, "T2", "approve", "yes"))

    def test_the_command_line_word(self):
        out = self.ok("build", "live", SLUG, "T2", "mark", "yes")
        self.assertTrue(out["wrote"])
        self.assertEqual(len(self.of("approval.requested")), 1)


class LiveBeside(Live):
    beside = True

    def test_the_alpha22_engine_reads_the_log(self):
        engine = _alpha22_engine()
        if engine is None:
            self.skipTest("the alpha.22 tag is not in this checkout")
        self.addCleanup(lambda: remove(os.path.dirname(engine)))
        self.live("T2", "mark", "yes")
        self.live("T2", "approve", "yes")
        (self.project / PROJECT_DIR / "snapshot.json").unlink(missing_ok=True)
        env = {**os.environ, "PYTHONPATH": engine}
        done = subprocess.run([sys.executable, "-X", "utf8", "-m", "crav1_2", "show-state"], cwd=self.project,
                              capture_output=True, text=True, env=env, check=False)
        self.assertEqual(done.returncode, 0, done.stderr)
        approvals = json.loads(done.stdout)["approvals"]
        self.assertEqual([rec["role"] for rec in approvals.values()], ["live"])
        self.assertTrue(all(rec["recorded"] for rec in approvals.values()))


if __name__ == "__main__":
    unittest.main()
