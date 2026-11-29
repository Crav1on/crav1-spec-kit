"""1.212.0: build-walk and related fixes from project-repo sessions.

Generic examples only: orders-api, person A, person B.
"""
from __future__ import annotations

import contextlib
import importlib.util
import io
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
BW = SK / "crav1-build-walk/scripts/build_walk.py"
TS = SK / "crav1-tasks-ready-to-build/scripts/task_state.py"
BM = SK / "crav1-tasks-ready-to-build/scripts/build_map.py"
WP = SK / "crav1-tighten-and-plan-ready-to-build/scripts/walk_progress.py"


def load(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def run_json(script: Path, *args: str, env: dict | None = None) -> tuple[int, dict]:
    full = dict(os.environ, CRAV1_NO_HOST_LOOKUP="1")
    full.update(env or {})
    proc = subprocess.run([sys.executable, "-X", "utf8", str(script), *args], capture_output=True, text=True,
                          encoding="utf-8", env=full)
    try:
        return proc.returncode, json.loads(proc.stdout)
    except json.JSONDecodeError:
        return proc.returncode, {"raw": proc.stdout, "err": proc.stderr}


TASKS = """# Tasks: orders-api

- [ ] T5 Store a retried order once (spec: AC1) (branch: feat/orders-store)
- [ ] T6 Add the retry note (spec: AC2) (after: T5) (branch: feat/orders-store)
- [ ] T7 Add the build pipeline (spec: AC3) (after: T5) (branch: feat/orders-cicd)
"""

SPEC = "# Orders API\n\n## Acceptance\n\n- AC1 Store a retried order once.\n- AC2 Note the retry.\n- AC3 Build it.\n"
PLAN = ("# Plan: orders-api\n\n## Steps\n\n1. **Store.** Store a retried order once.\n\n"
        "## Risks\n\n- Do not deploy to PROD before the queue migration is done (T5).\n"
        "- The build pipeline needs the new agent pool (T7).\n")

PUSHED = """# Build progress

Walk: build-walk
Slice: docs/specs/orders-api/
Branch: feat/orders-store
Owner: self
Tasks: Store a retried order once (T5)
Cut from: develop
Merge list: none

- Step: build
  Done: 2026-11-28T10:00:00+01:00
  Result: done

- Step: verify
  Done: 2026-11-28T10:10:00+01:00
  Result: done

- Step: commit
  Done: 2026-11-28T10:20:00+01:00
  Result: done

- Step: open-pr
  Done: 2026-11-28T10:30:00+01:00
  Result: done (PR 41)
"""


def spec_folder(tmp: str, progress: str | None = PUSHED, tasks: str = TASKS, verify: str | None = None) -> Path:
    root = Path(tmp) / "orders-api"
    write(root / "tasks.md", tasks)
    write(root / "spec.md", SPEC)
    write(root / "plan.md", PLAN)
    if progress is not None:
        write(root / "build-progress/feat--orders-store.md", progress)
    if verify is not None:
        write(root / "verify.md", verify)
    return root


class TaskRouteReadsBranchProgress(unittest.TestCase):
    """Item 7: `next --task` reads build-progress/<branch>.md first."""

    def test_pushed_task_routes_like_the_branch(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = spec_folder(tmp)
            code, by_task = run_json(BW, "next", "--root", str(root), "--task", "T5", "--user", "person A")
            self.assertEqual(code, 0, by_task)
            code, by_branch = run_json(BW, "next", "--root", str(root), "--branch", "feat/orders-store")
            self.assertEqual(code, 0, by_branch)
            self.assertNotIn("start", by_task)
            self.assertNotIn("starts as new work", by_task["lead"])
            self.assertEqual(by_task["phase"], by_branch["phase"])
            self.assertEqual(by_task["lead"], by_branch["lead"])
            self.assertIn(by_task["phase"], ("merge-base", "merge-pr"))

    def test_task_with_no_branch_mark_finds_the_progress_branch(self):
        with tempfile.TemporaryDirectory() as tmp:
            tasks = TASKS.replace("(spec: AC1) (branch: feat/orders-store)", "(spec: AC1)")
            root = spec_folder(tmp, tasks=tasks)
            found = load(TS, "ts_1212_route").walk_start(root, "T5", "person A")
            self.assertEqual(found["branch"], "feat/orders-store")
            self.assertEqual(found["phase"], "wait-merge")
            self.assertEqual(found["pr"], 41)

    def test_progress_pushed_join_rule(self):
        ts = load(TS, "ts_1212_join")
        text = PUSHED + ("\n- Step: start T6\n  Done: 2026-11-28T11:00:00+01:00\n"
                         "  Result: started (new task on this branch)\n")
        shown = ts.progress_pushed(text)
        self.assertEqual(shown["pushed"], ["T5"])
        self.assertEqual(shown["verified"], ["T5"])
        walks = load(BM, "bm_1212_join").progress_state(spec_folder(tempfile.mkdtemp(), progress=text))
        self.assertEqual(walks["feat/orders-store"]["pushed"], {5})

    def test_ready_check_does_not_offer_the_pushed_task(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = spec_folder(tmp)
            starts = load(TS, "ts_1212_ready").walk_starts(root, "person A")
            self.assertFalse(starts["T5"]["startable"])
            self.assertEqual(starts["T5"]["phase"], "wait-merge")


class SameBranchAfter(unittest.TestCase):
    """Item 4: a pushed, verified task on the same branch is done for `after:`."""

    def test_walk_starts_the_next_task_on_the_same_branch(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = spec_folder(tmp)
            starts = load(TS, "ts_1212_same").walk_starts(root, "person A")
            self.assertTrue(starts["T6"]["startable"], starts["T6"])
            self.assertEqual(starts["T6"]["phase"], "build")
            # Another branch still waits for the merge.
            self.assertFalse(starts["T7"]["startable"])
            self.assertEqual(starts["T7"]["waits_on"], ["T5"])

    def test_not_verified_still_waits(self):
        with tempfile.TemporaryDirectory() as tmp:
            text = PUSHED.replace("- Step: verify\n  Done: 2026-11-28T10:10:00+01:00\n  Result: done\n\n", "")
            root = spec_folder(tmp, progress=text)
            starts = load(TS, "ts_1212_unverified").walk_starts(root, "person A")
            self.assertFalse(starts["T6"]["startable"])

    def test_ready_check_rows(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = spec_folder(tmp)
            wp = load(WP, "wp_1212_rows")
            rows = {row["task"]: row for row in wp.build_rows(root)}
            self.assertEqual(rows["T6"]["bucket"], "ready", rows["T6"])
            self.assertEqual(rows["T6"]["same_branch_done"], ["T5"])
            self.assertNotEqual(rows["T7"]["bucket"], "ready")
            wp.apply_task_branches(root, list(rows.values()))
            wp.apply_progress_waits(root, list(rows.values()))
            self.assertEqual(wp.apply_merge_deadlocks(list(rows.values())), [])
            wp.propagate_held(list(rows.values()), [wp._waiting(rows["T5"])] if rows["T5"].get("bucket") == "waiting" else [])
            self.assertEqual(rows["T6"]["bucket"], "ready")

    def test_ticked_dependency_with_an_open_pr_on_the_same_branch(self):
        bm = load(BM, "bm_1212_open")
        tasks = [
            {"id": 1, "done": True, "rest": "Land the README (PR 12) (branch: feat/orders-api)", "deps": [],
             "branch": "feat/orders-api"},
            {"id": 2, "done": False, "rest": "Delete the old queue (branch: feat/orders-api)", "deps": [1],
             "branch": "feat/orders-api"},
            {"id": 3, "done": False, "rest": "Write the note (branch: feat/orders-notes)", "deps": [1],
             "branch": "feat/orders-notes"},
        ]
        self.assertEqual(bm.dependency_open_prs(tasks, {}, None), {3: 12})


if __name__ == "__main__":
    unittest.main()
