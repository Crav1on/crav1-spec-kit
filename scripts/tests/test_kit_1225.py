"""1.225.0: stale-state reopen fixes and merge marks.

A. The plan review's own approved fixes never reopen it (Plan and Tasks
   version both follow the run's edits), merge marks in the Branches
   paragraph of tasks.md never count as a change, and the reopen card
   recommends Redo only when something besides the reopen holds the slice.

Synthetic fixtures only (contoso, feature/some-feature, person A).
No host is called: CRAV1_NO_HOST_LOOKUP is set.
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
os.environ["CRAV1_NO_HOST_LOOKUP"] = "1"

ROOT = Path(__file__).resolve().parents[2]
SK = ROOT / ".cursor/skills/crav1"
WALK_PROGRESS = SK / "crav1-tighten-and-plan-ready-to-build/scripts/walk_progress.py"


def load(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def read(rel: str) -> str:
    return (SK / rel).read_text(encoding="utf-8")


def js(script: Path, *args: str) -> dict:
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", CRAV1_NO_HOST_LOOKUP="1")
    proc = subprocess.run([sys.executable, "-X", "utf8", str(script), *args], capture_output=True, text=True,
                          env=env, check=False)
    text = proc.stdout.strip()
    try:
        return json.loads(text)
    except ValueError as exc:  # pragma: no cover - shown on failure
        raise AssertionError(f"not JSON ({proc.returncode}): {text}\n{proc.stderr}") from exc


wp = load(WALK_PROGRESS, "wp1225")

SPEC = """# Orders notes

## Problem

Order notes are lost.

## Match

- Repo: orders-api https://github.com/contoso/orders-api
- Branch: orders-api feature/some-feature

## Acceptance

- [ ] AC1 A note is saved with the order.
"""

PLAN = "# Plan\n\nReviewed: 2026-12-03, P# open: 0\n\n## Steps\n\n1. Add the note field.\n\n## Risks\n\n- none\n"

TASKS = """# Tasks

Branches: `feature/some-feature` (T1, T2), `feature/other-feature` (T3).

- [ ] T1 Add the orders note field (AC1) (branch: feature/some-feature)
- [ ] T2 Save the note with the order (AC1) (branch: feature/some-feature)
- [ ] T3 Show the note on the order page (AC1) (branch: feature/other-feature)
"""


def spec_folder() -> Path:
    folder = Path(tempfile.mkdtemp()) / "docs/specs/orders-notes"
    folder.mkdir(parents=True)
    (folder / "spec.md").write_text(SPEC, encoding="utf-8")
    (folder / "plan.md").write_text(PLAN, encoding="utf-8")
    (folder / "tasks.md").write_text(TASKS, encoding="utf-8")
    return folder


def record_review(root: Path) -> None:
    out = js(WALK_PROGRESS, "record", "--root", str(root), "--step", "review-and-tighten-plan",
             "--result", "done", "--when", "2026-12-03T10:00:00+00:00", "--yes")
    assert out.get("ok"), out


def review_status(root: Path) -> str:
    rows = wp.resume_payload(root, True)["steps"]
    return next(row["status"] for row in rows if row["id"] == "review-and-tighten-plan")


# ---------- A. own-edit restamp and no circular Redo ----------

class A1MarksNeverReopen(unittest.TestCase):
    def setUp(self):
        self.root = spec_folder()
        record_review(self.root)

    def write_tasks(self, text: str) -> None:
        (self.root / "tasks.md").write_text(text, encoding="utf-8")

    def test_a_tick_only_keeps_the_review(self):
        self.write_tasks(TASKS.replace("- [ ] T1", "- [x] T1"))
        self.assertEqual(review_status(self.root), "keep")

    def test_a_tick_and_a_merge_mark_on_a_task_line_keep_the_review(self):
        self.write_tasks(TASKS.replace("- [ ] T1 Add the orders note field (AC1)",
                                       "- [x] T1 Add the orders note field (AC1) (PR 87, merged)"))
        self.assertEqual(review_status(self.root), "keep")

    def test_a_merge_mark_in_the_branches_paragraph_keeps_the_review(self):
        self.write_tasks(TASKS.replace("`feature/some-feature` (T1, T2)",
                                       "`feature/some-feature` (T1, T2) (PR 87, merged)"))
        self.assertEqual(review_status(self.root), "keep")
        self.write_tasks(TASKS.replace("(T3).", "(T3) (merged)."))
        self.assertEqual(review_status(self.root), "keep")

    def test_a_real_branches_change_still_reopens(self):
        self.write_tasks(TASKS.replace("`feature/other-feature` (T3)", "`feature/third-feature` (T3)"))
        self.assertEqual(review_status(self.root), "reopen")

    def test_a_stamp_taken_with_a_mark_already_there_still_reads(self):
        marked = TASKS.replace("(T1, T2)", "(T1, T2) (PR 87, merged)")
        old_stamp = wp.version_text(wp.normalize_text("tasks", marked, paragraph=False))
        self.assertTrue(wp.stamp_matches(old_stamp, marked, "tasks", True))
        self.assertNotEqual(old_stamp, wp.version_text(wp.normalize_text("tasks", marked)))

    def test_paragraph_ends_at_the_first_task_line(self):
        text = TASKS.replace("(AC1) (branch: feature/some-feature)\n- [ ] T2",
                             "(AC1) (branch: feature/some-feature)\nNote (PR 5) merged\n- [ ] T2")
        self.assertIn("Note (PR 5) merged", wp.normalize_text("tasks", text))


class A2OwnEditRestamp(unittest.TestCase):
    def setUp(self):
        self.root = spec_folder()
        record_review(self.root)

    def test_patching_plan_and_tasks_then_exit_keeps_the_review(self):
        (self.root / "plan.md").write_text(PLAN.replace("- none", "- The note may be long."), encoding="utf-8")
        (self.root / "tasks.md").write_text(TASKS.replace("Save the note", "Save and trim the note"),
                                            encoding="utf-8")
        self.assertEqual(review_status(self.root), "reopen")
        out = js(WALK_PROGRESS, "tasks-stamp", "--root", str(self.root), "--yes")
        self.assertEqual(out["status"], "refreshed")
        self.assertEqual(out["moved"], ["plan", "tasks"])
        self.assertTrue(out["written"])
        self.assertEqual(review_status(self.root), "keep")
        text = (self.root / "walk-progress.md").read_text(encoding="utf-8")
        self.assertIn("Result: done", text)
        self.assertIn("2026-12-03T10:00:00+00:00", text)

    def test_part_way_exit_after_a_plan_only_patch_keeps_the_review(self):
        (self.root / "plan.md").write_text(PLAN.replace("Add the note field.", "Add the note field first."),
                                           encoding="utf-8")
        out = js(WALK_PROGRESS, "tasks-stamp", "--root", str(self.root), "--yes")
        self.assertEqual(out["status"], "refreshed")
        self.assertEqual(out["moved"], ["plan"])
        self.assertEqual(review_status(self.root), "keep")

    def test_nothing_patched_writes_nothing(self):
        before = (self.root / "walk-progress.md").read_text(encoding="utf-8")
        out = js(WALK_PROGRESS, "tasks-stamp", "--root", str(self.root), "--yes")
        self.assertEqual(out["status"], "current")
        self.assertEqual((self.root / "walk-progress.md").read_text(encoding="utf-8"), before)

    def test_rule_runs_at_every_exit_that_patched(self):
        issues = read("crav1-tighten-plan/references/issues.md")
        self.assertIn("At every exit of a run that patched `plan.md` or `tasks.md`, a part-way stop included", issues)
        self.assertIn("`Plan version` and `Tasks version`", issues)
        self.assertNotIn("tasks-stamp", read("crav1-tighten-plan/SKILL.md"))


class A3NoCircularRedo(unittest.TestCase):
    ROWS = [{"bucket": "ready", "task": "T1"}, {"bucket": "waits-in-order", "task": "T2"}]

    def reopen(self) -> dict:
        return wp.reopen_hit("review-and-tighten-plan", ["plan"])

    def test_reopen_alone_recommends_keep(self):
        hits = [self.reopen()]
        self.assertEqual(wp.slice_result(self.ROWS, hits)[0], "not-ready")
        advised = wp._not_ready_without_reopen(self.ROWS, hits)
        self.assertFalse(advised)
        card = wp.reopen_card("review-and-tighten-plan", ["plan"], advised)
        self.assertTrue(card["options"][0]["label"].startswith("Skip redoing"))
        self.assertTrue(card["options"][0]["label"].endswith("(Recommended)"))
        self.assertEqual(len(card["options"]), 2)

    def test_a_real_not_ready_reason_recommends_redo(self):
        blocker = {"task": "T2", "bucket": "blocked", "kind": "blocker", "can_jump_back": True,
                   "outside_walk": False, "command": "/crav1-plan-from-spec", "why": "cycle"}
        hits = [self.reopen(), blocker]
        advised = wp._not_ready_without_reopen(self.ROWS, hits)
        self.assertTrue(advised)
        card = wp.reopen_card("review-and-tighten-plan", ["plan"], advised)
        self.assertTrue(card["options"][0]["label"].startswith("Redo"))
        self.assertTrue(card["options"][0]["label"].endswith("(Recommended)"))

    def test_stale_seen_still_recommends_redo(self):
        card = wp.reopen_card("review-and-tighten-plan", ["plan"], False, stale_seen=True)
        self.assertTrue(card["options"][0]["label"].startswith("Redo"))

    def test_readiness_uses_the_reopen_free_result(self):
        src = WALK_PROGRESS.read_text(encoding="utf-8")
        self.assertIn('"recommend_jump": redo_advised', src)
        self.assertNotIn('bool(jump) and result == "not-ready",\n                        _stale_seen', src)


if __name__ == "__main__":
    unittest.main()
