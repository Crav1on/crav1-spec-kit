"""2.0.0-alpha.43 (C148, owner decision 2026-12-21, point 12): the PR dry run's 2.0 mode.

kit_dry_run.py --v2 installs the kit head's own v2/install.py at user level into a scratch home (never an overlay,
never the real home), then runs the installed engine's ready-check on a detached worktree of the project. It never
commits, pushes or fetches into the project and writes only temp folders. A local kit repo stands in for the host.
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DRY = ROOT / "scripts/kit_dry_run.py"
V2 = ROOT / "v2"
G = ["git", "-c", "user.name=person A", "-c", "user.email=a@example.com", "-c", "init.defaultBranch=main",
     "-c", "commit.gpgsign=false"]
SLUG = "feed-intake"


def git(repo: Path, *args: str) -> str:
    return subprocess.run([*G, "-C", str(repo), *args], capture_output=True, text=True, check=True).stdout.strip()


def engine(cwd: Path, *args: str) -> subprocess.CompletedProcess:
    env = {**os.environ, "PYTHONPATH": str(V2)}
    return subprocess.run([sys.executable, "-X", "utf8", "-m", "crav1_2", *args], cwd=cwd, env=env,
                          capture_output=True, text=True, timeout=300)


def tree(root: Path) -> dict[str, bytes]:
    return {path.relative_to(root).as_posix(): path.read_bytes() for path in root.rglob("*") if path.is_file()}


@unittest.skipUnless(shutil.which("git"), "the dry run clones through git")
class DryRunV2(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base = Path(tempfile.mkdtemp(prefix="dryv2-"))
        # The kit: main with this kit's v2/ tree, and a pull request branch with one marker file.
        kit = cls.base / "kit"
        shutil.copytree(V2, kit / "v2", ignore=shutil.ignore_patterns("__pycache__", "tests"))
        subprocess.run([*G, "init", "-q", str(kit)], check=True)
        git(kit, "add", "-A")
        git(kit, "commit", "-qm", "kit main")
        git(kit, "checkout", "-qb", "feat/kit-v2")
        (kit / "v2" / "docs" / "dry-run-marker.md").write_text("# Marker\n\nOn the branch.\n", encoding="utf-8")
        git(kit, "add", "-A")
        git(kit, "commit", "-qm", "kit branch")
        git(kit, "checkout", "-q", "main")
        cls.kit = kit
        # The project: a kit 2.0 project with one spec and one task, committed and clean.
        proj = cls.base / "project"
        proj.mkdir()
        subprocess.run([*G, "init", "-q", str(proj)], check=True)
        git(proj, "config", "user.name", "person A")
        git(proj, "config", "user.email", "a@example.com")
        assert engine(proj, "init").returncode == 0
        added = engine(proj, "task-add", SLUG, "Read the feed", "yes")
        assert added.returncode == 0, added.stderr
        git(proj, "add", "-A")
        git(proj, "commit", "-qm", "project")
        cls.project = proj
        # The real home stands in as an empty folder: the dry run must never touch it.
        cls.home = cls.base / "home"
        cls.home.mkdir()
        cls.temp = cls.base / "tmp"
        cls.temp.mkdir()
        cls.before = tree(proj)
        cls.refs = git(proj, "for-each-ref")
        env = {**os.environ, "HOME": str(cls.home), "TMPDIR": str(cls.temp), "CRAV1_DRY_RUN_NO_CLIPBOARD": "1"}
        cls.done = subprocess.run([sys.executable, "-X", "utf8", str(DRY), "--v2", "--branch", "feat/kit-v2",
                                   "--spec", SLUG, "--add", "codex", "--repo", str(proj), "--kit-source", str(kit)],
                                  cwd=proj, env=env, capture_output=True, text=True, timeout=1200)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.base, ignore_errors=True)

    def test_v2_mode_installs_at_scratch_user_level(self):
        out = self.done.stdout
        self.assertEqual(self.done.returncode, 0, out + self.done.stderr)
        self.assertIn("--- Install (2.0, scratch home) ---", out)
        self.assertIn("$ v2/install.py install (scratch home, exit 0)", out)
        self.assertIn("$ v2/install.py add-vendor codex (scratch home, exit 0)", out)
        self.assertIn("vendors claude, codex, cursor", out)
        self.assertIn(f"$ ready-check {SLUG} (installed engine, exit 0)", out)
        self.assertIn(f"Ready check for {SLUG}", out)
        self.assertIn("Read the feed", out)
        self.assertIn("Cleanup: worktree and temp folders removed", out)
        self.assertIn("Your repo: unchanged", out)
        # Not the 1.x overlay: no update_kit.py ran and no 1.x walk check.
        self.assertNotIn("--- Update ---", out)
        self.assertNotIn("walk_progress", out)

    def test_writes_only_temp(self):
        self.assertEqual(self.done.returncode, 0, self.done.stdout + self.done.stderr)
        self.assertEqual(tree(self.project), self.before)
        self.assertEqual(git(self.project, "for-each-ref"), self.refs)
        self.assertEqual(git(self.project, "status", "--porcelain"), "")
        self.assertEqual(git(self.project, "worktree", "list", "--porcelain").count("worktree "), 1)
        self.assertEqual(list(self.home.iterdir()), [])
        # Every temp folder is gone; only the saved copy of the block stays in the temp folder.
        left = sorted(path.name for path in self.temp.iterdir())
        self.assertEqual(len(left), 1, left)
        self.assertTrue(left[0].startswith("crav1-dry-run-branch-") and left[0].endswith(".txt"), left)


if __name__ == "__main__":
    unittest.main()
