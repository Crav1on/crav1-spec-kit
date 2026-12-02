"""1.218.0: fixes from a real-session review, plus one gap-and-fix path.

Synthetic fixtures only (contoso, feature/some-feature, partner A, person A).
No host or cloud is called: pipeline runs and approvals come from JSON files,
and the git repos are temporary.
"""
from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.dont_write_bytecode = True

ROOT = Path(__file__).resolve().parents[2]
SK = ROOT / ".cursor/skills/crav1"
DOCS = ROOT / "docs"
WALK_PROGRESS = SK / "crav1-tighten-and-plan-ready-to-build/scripts/walk_progress.py"
BUILD_WALK = SK / "crav1-build-walk/scripts/build_walk.py"
BRANCH_RUN = SK / "crav1-build-walk/scripts/branch_run.py"
GIT = ["git", "-c", "user.name=person A", "-c", "user.email=a@example.com",
       "-c", "init.defaultBranch=main"]


def load(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def run(script: Path, *args: str, cwd: Path | None = None, env: dict | None = None) -> subprocess.CompletedProcess:
    full_env = dict(os.environ)
    full_env.update(env or {})
    return subprocess.run([sys.executable, "-X", "utf8", str(script), *args], capture_output=True,
                          text=True, encoding="utf-8", check=False, cwd=cwd, env=full_env)


def js(script: Path, *args: str, cwd: Path | None = None, env: dict | None = None) -> dict:
    proc = run(script, *args, cwd=cwd, env=env)
    try:
        return json.loads(proc.stdout)
    except json.JSONDecodeError as exc:
        raise AssertionError(f"exit {proc.returncode}\n{proc.stderr}\n{proc.stdout}") from exc


def g(repo: Path, *args: str) -> str:
    return subprocess.run(GIT + ["-C", str(repo), *args], capture_output=True, text=True,
                          check=True).stdout.strip()


def tmpdir() -> Path:
    return Path(tempfile.mkdtemp(prefix="kit1218-"))


def read(rel: str) -> str:
    return (SK / rel).read_text(encoding="utf-8")


TASKS = """# Tasks

- [ ] T1 Add the orders note field (AC1)
- [ ] T2 Run the contoso migration (Runs live)
- [ ] T3 Show the note on the order page (AC2)
"""


class F1LiveYesStamp(unittest.TestCase):
    """A (live yes: …) note is progress: the tasks stamp does not change."""

    def setUp(self):
        self.wp = load(WALK_PROGRESS, "wp1218")

    def test_owner_strips_live_yes(self):
        rest = " Run the contoso migration (Runs live) (live yes: person A, 2026-11-30)"
        self.assertEqual(self.wp.task_progress_stripped(rest), " Run the contoso migration (Runs live)")

    def test_owner_strips_every_note(self):
        rest = " Add the field (live yes: person A, 2026-11-30) (PR 12, merged) (done)"
        self.assertEqual(self.wp.task_progress_stripped(rest), " Add the field")

    def test_walk_tasks_version_ignores_live_yes(self):
        marked = TASKS.replace("(Runs live)", "(Runs live) (live yes: person A, 2026-11-30)")
        before = self.wp.version_text(self.wp.normalize_text("tasks", TASKS))
        after = self.wp.version_text(self.wp.normalize_text("tasks", marked))
        self.assertEqual(before, after)

    def test_sentence_change_still_counts(self):
        edited = TASKS.replace("Run the contoso migration", "Run the contoso migration twice")
        self.assertNotEqual(self.wp.normalize_text("tasks", TASKS), self.wp.normalize_text("tasks", edited))

    def test_build_walk_and_branch_run_call_the_owner(self):
        bw = load(BUILD_WALK, "bw1218")
        br = load(BRANCH_RUN, "br1218")
        marked = TASKS.replace("(Runs live)", "(Runs live) (live yes: person A, 2026-11-30)")
        self.assertEqual(bw.tasks_hash(TASKS), bw.tasks_hash(marked))
        self.assertEqual(bw.tasks_hash(TASKS), self.wp.version_text(self.wp.normalize_text("tasks", marked)))
        line = "- [ ] T2 Run the contoso migration (Runs live)"
        self.assertEqual(br.task_stamp(line), br.task_stamp("- [x] T2 Run the contoso migration (Runs live)"
                                                             " (live yes: person A, 2026-11-30) (PR 4)"))
        self.assertNotIn("PROGRESS_NOTE", BRANCH_RUN.read_text(encoding="utf-8"))
        self.assertNotIn("LIVE_YES.sub(\"\", norm)", BUILD_WALK.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
