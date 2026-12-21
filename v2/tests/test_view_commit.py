"""Commit or not: the gitignore split, rebuild on every command, and merge conflicts in views."""

from __future__ import annotations

import shutil
import subprocess
import unittest

import support  # noqa: F401  puts v2/ on sys.path before crav1_2 imports
from crav1_2 import generated as gen
from crav1_2 import snapshot
from crav1_2.paths import PROJECT_DIR
from test_cli import run
from test_spec_views import FEED, FixtureRepo

from support import SOT, VIEWS


@unittest.skipUnless(shutil.which("git"), "git is needed to ask what git ignores")
class GitignoreSplit(FixtureRepo):
    def ignored(self, rel: str) -> bool:
        out = subprocess.run(["git", "check-ignore", "-q", rel], cwd=self.root, check=False)
        return out.returncode == 0

    def test_fast_churn_views_and_caches_are_ignored(self):
        self.view()
        for rel in (f"{VIEWS}/claims.md", f"{VIEWS}/ready.md", f"{VIEWS}/build-map.md", f"{PROJECT_DIR}/snapshot.json",
                    f"{PROJECT_DIR}/events.local.jsonl"):
            self.assertTrue(self.ignored(rel), rel)
        for rel in (f"{FEED}/tasks.md", f"{FEED}/verify.md", f"{FEED}/status.md", f"{VIEWS}/todos.md",
                    f"{VIEWS}/designs.md", f"{SOT}/facts.md", f"{SOT}/decisions.md", f"{SOT}/assumptions.md",
                    f"{PROJECT_DIR}/events.jsonl"):
            self.assertFalse(self.ignored(rel), rel)

    def test_init_writes_both_ignore_files(self):
        self.assertEqual((self.root / PROJECT_DIR /".gitignore").read_bytes(), snapshot.IGNORE_TEXT)
        self.assertEqual((self.root / VIEWS / ".gitignore").read_bytes(), gen.SOT_IGNORE_TEXT)
        self.assertFalse((self.root / SOT / ".gitignore").exists())


class RebuildEveryCommand(FixtureRepo):
    def test_views_off_until_view_runs(self):
        self.add("task.ticked", "--task", self.t1, "--by", "walk")
        self.assertFalse((self.root / VIEWS / "ready.md").exists())

    def test_any_command_rebuilds_a_stale_view(self):
        self.view()
        self.add("task.ticked", "--task", self.t1, "--by", "walk")
        self.assertIn(f"- [x] T1 Write the runbook <!-- {self.t1} -->", self.read(f"{FEED}/tasks.md"))
        self.assertIn("T1 Write the runbook | done |", self.read(f"{VIEWS}/ready.md"))

    def test_merge_conflict_in_a_committed_view_is_rebuilt_from_the_log(self):
        self.view()
        path = self.root / FEED / "tasks.md"
        clean = path.read_text(encoding="utf-8")
        lines = clean.splitlines()
        conflicted = "\n".join([lines[0], "<<<<<<< HEAD", lines[1], "=======", "<!-- upto none -->",
                                ">>>>>>> feat/feed-intake", *lines[2:]]) + "\n"
        path.write_text(conflicted, encoding="utf-8")
        result = self.view()
        self.assertIn(f"{FEED}/tasks.md", result["rebuilt_after_merge"])
        self.assertIn("never resolved by hand", result["text"])
        self.assertEqual(path.read_text(encoding="utf-8"), clean)

    def test_read_word_rebuilds_after_a_log_change(self):
        self.view()
        ready = self.root / VIEWS / "ready.md"
        ready.unlink()
        self.assertEqual(run(self.root, "show-state").returncode, 0)
        self.assertFalse(ready.exists())  # views are off again until `view` writes the ready view
        self.view()
        self.assertTrue(ready.exists())


if __name__ == "__main__":
    unittest.main()
