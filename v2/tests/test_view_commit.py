"""Commit or not: the gitignore split, rebuild on every command, and merge conflicts in views."""

from __future__ import annotations

import shutil
import subprocess
import unittest

import support  # noqa: F401  puts v2/ on sys.path before crav1_2 imports
from crav1_2 import generated as gen
from crav1_2.paths import PROJECT_DIR
from test_cli import run
from test_spec_views import FixtureRepo


@unittest.skipUnless(shutil.which("git"), "git is needed to ask what git ignores")
class GitignoreSplit(FixtureRepo):
    def ignored(self, rel: str) -> bool:
        out = subprocess.run(["git", "check-ignore", "-q", rel], cwd=self.root, check=False)
        return out.returncode == 0

    def test_fast_churn_views_and_caches_are_ignored(self):
        self.view()
        for rel in ("sot/claims.md", "sot/ready.md", "sot/build-map.md", f"{PROJECT_DIR}/snapshot.json",
                    f"{PROJECT_DIR}/events.local.jsonl"):
            self.assertTrue(self.ignored(rel), rel)
        for rel in ("docs/specs/feed-intake/tasks.md", "docs/specs/feed-intake/verify.md",
                    "docs/specs/feed-intake/status.md", "sot/todos.md", "sot/facts.md", "sot/decisions.md",
                    "sot/assumptions.md", f"{PROJECT_DIR}/events.jsonl"):
            self.assertFalse(self.ignored(rel), rel)

    def test_init_writes_both_ignore_files(self):
        self.assertEqual((self.root / PROJECT_DIR /".gitignore").read_bytes(), b"snapshot.json\nevents.local.jsonl\n")
        self.assertEqual((self.root / "sot" / ".gitignore").read_bytes(), gen.SOT_IGNORE_TEXT)


class RebuildEveryCommand(FixtureRepo):
    def test_views_off_until_view_runs(self):
        self.add("task.ticked", "--task", self.t1, "--by", "walk")
        self.assertFalse((self.root / "sot" / "ready.md").exists())

    def test_any_command_rebuilds_a_stale_view(self):
        self.view()
        self.add("task.ticked", "--task", self.t1, "--by", "walk")
        self.assertIn(f"- [x] T1 Write the runbook <!-- {self.t1} -->", self.read("docs/specs/feed-intake/tasks.md"))
        self.assertIn("T1 Write the runbook | done |", self.read("sot/ready.md"))

    def test_merge_conflict_in_a_committed_view_is_rebuilt_from_the_log(self):
        self.view()
        path = self.root / "docs" / "specs" / "feed-intake" / "tasks.md"
        clean = path.read_text(encoding="utf-8")
        lines = clean.splitlines()
        conflicted = "\n".join([lines[0], "<<<<<<< HEAD", lines[1], "=======", "<!-- upto none -->",
                                ">>>>>>> feat/feed-intake", *lines[2:]]) + "\n"
        path.write_text(conflicted, encoding="utf-8")
        result = self.view()
        self.assertIn("docs/specs/feed-intake/tasks.md", result["rebuilt_after_merge"])
        self.assertIn("never resolved by hand", result["text"])
        self.assertEqual(path.read_text(encoding="utf-8"), clean)

    def test_read_word_rebuilds_after_a_log_change(self):
        self.view()
        ready = self.root / "sot" / "ready.md"
        ready.unlink()
        self.assertEqual(run(self.root, "show-state").returncode, 0)
        self.assertFalse(ready.exists())  # views are off again until `view` writes sot/ready.md
        self.view()
        self.assertTrue(ready.exists())


if __name__ == "__main__":
    unittest.main()
