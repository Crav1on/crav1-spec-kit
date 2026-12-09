"""1.225.0: stale-state reopen fixes and merge marks.

A. The plan review's own approved fixes never reopen it (Plan and Tasks
   version both follow the run's edits), merge marks in the Branches
   paragraph of tasks.md never count as a change, and the reopen card
   recommends Redo only when something besides the reopen holds the slice.
B. A task-changing fix's card is checked for branch loops before it is asked.
C. The readiness Run next for a reopened plan review names the full walk.
D. The merge-record step writes `(PR n, merged)` on the Match line and the
   branch's task lines, reopening nothing.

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


# ---------- B. loop check before a task-changing fix's card ----------

PLAN_CHECK = SK / "crav1-plan-from-spec/scripts/plan_check.py"
pc = load(PLAN_CHECK, "plan_check_1225")

LOOP_TASKS = """# Tasks

- [ ] T1: Store the record (map: feature/some-feature) (after: )
- [ ] T2: Send the note (map: feature/other-feature) (after: T1)
- [ ] T3: Mail the note (map: feature/some-feature) (after: )
"""

MAKES_LOOP = {"id": "a", "label": "Make T3 wait for the note", "text": "T3 waits for T2.",
              "task_lines": ["- [ ] T3: Mail the note (map: feature/some-feature) (after: T2)"]}
NO_LOOP = {"id": "b", "label": "Move T3 to its own branch", "text": "T3 goes on feature/third-feature after T2.",
           "task_lines": ["- [ ] T3: Mail the note (map: feature/third-feature) (after: T2)"]}
ADD_TASK = {"id": "c", "label": "Add a mail check task", "text": "A new T4 checks the mail.",
            "task_lines": ["- [ ] T4: Check the mail (map: feature/third-feature) (after: T3)"]}


class B1LoopCheckBeforeTheCard(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp()) / "docs/specs/orders-notes"
        self.root.mkdir(parents=True)
        (self.root / "spec.md").write_text("# Orders notes\n\n## Open questions\n\nNone.\n", encoding="utf-8")
        (self.root / "tasks.md").write_text(LOOP_TASKS, encoding="utf-8")

    def row(self, *choices, changes=True) -> dict:
        row = {"id": "P4", "issue": "T3 mails before the note is sent", "tag": "plan", "status": "open",
               "choices": [dict(choice) for choice in choices]}
        if changes:
            row["changes_tasks"] = True
        return row

    def test_a_loop_making_choice_is_dropped_and_the_next_best_shown(self):
        out = pc.loop_card(self.root, self.row(MAKES_LOOP, NO_LOOP, ADD_TASK))
        self.assertTrue(out["checked"])
        labels = [option["label"] for option in out["options"]]
        self.assertEqual(labels, ["Move T3 to its own branch (Recommended)", "Add a mail check task"])
        self.assertEqual(out["dropped"], ["Make T3 wait for the note"])
        self.assertTrue(out["branch_loop"].startswith("Branch loop: "))
        self.assertEqual(out["branch_loop"].count("\n"), 0)
        self.assertIn("feature/other-feature", out["branch_loop"])

    def test_one_left_gets_a_keep_option(self):
        out = pc.loop_card(self.root, self.row(MAKES_LOOP, NO_LOOP))
        labels = [option["label"] for option in out["options"]]
        self.assertEqual(labels, ["Move T3 to its own branch (Recommended)", "Keep the tasks as they are"])

    def test_a_batch_with_no_loop_leaves_the_card_unchanged(self):
        out = pc.loop_card(self.root, self.row(NO_LOOP, ADD_TASK))
        self.assertTrue(out["checked"])
        self.assertIsNone(out["branch_loop"])
        self.assertEqual(out["dropped"], [])
        self.assertEqual([option["label"] for option in out["options"]],
                         ["Move T3 to its own branch (Recommended)", "Add a mail check task"])

    def test_a_fix_that_does_not_change_tasks_is_not_checked(self):
        calls = []
        real = pc._loop_rows
        pc._loop_rows = lambda *args: calls.append(args) or []
        try:
            out = pc.loop_card(self.root, self.row(MAKES_LOOP, NO_LOOP, changes=False))
        finally:
            pc._loop_rows = real
        self.assertFalse(out["checked"])
        self.assertEqual(calls, [])
        self.assertIsNone(out["branch_loop"])

    def test_cli_and_order_on_a_candidate(self):
        items = Path(tempfile.mkdtemp()) / "items.json"
        items.write_text(json.dumps([self.row(MAKES_LOOP, NO_LOOP)]), encoding="utf-8")
        out = js(PLAN_CHECK, "loop-card", "--root", str(self.root), "--items", str(items), "--id", "P4")
        self.assertEqual(out["dropped"], ["Make T3 wait for the note"])
        candidate = Path(tempfile.mkdtemp()) / "tasks.md"
        candidate.write_text(pc.candidate_tasks(LOOP_TASKS, MAKES_LOOP["task_lines"], None), encoding="utf-8")
        proc = subprocess.run([sys.executable, "-X", "utf8", str(PLAN_CHECK), "order", "--root", str(self.root),
                               "--tasks", str(candidate)], capture_output=True, text=True, check=False)
        self.assertIn("Branch loop:", proc.stdout)
        self.assertEqual((self.root / "tasks.md").read_text(encoding="utf-8"), LOOP_TASKS)
        on_disk = subprocess.run([sys.executable, "-X", "utf8", str(PLAN_CHECK), "order", "--root", str(self.root)],
                                 capture_output=True, text=True, check=False)
        self.assertNotIn("Branch loop:", on_disk.stdout)

    def test_candidate_edits(self):
        text = pc.candidate_tasks(LOOP_TASKS, ADD_TASK["task_lines"], ["T1"])
        self.assertNotIn("T1:", text)
        self.assertTrue(text.rstrip().endswith("(after: T3)"))

    def test_rule_is_in_the_branch_reference(self):
        cards = read("crav1-tighten-plan/references/task-cards.md")
        self.assertIn("plan_check.py loop-card --root <spec-folder> --items <file> --id <P#>", cards)
        self.assertIn("[task-cards.md](task-cards.md)", read("crav1-tighten-plan/references/issues.md"))
        self.assertNotIn("loop-card", read("crav1-tighten-plan/references/issues.md"))
        self.assertNotIn("loop-card", read("crav1-tighten-plan/SKILL.md"))


# ---------- C. readiness Run next names the full walk ----------

class C1RunNextNamesTheWalk(unittest.TestCase):
    def test_reopened_review_names_the_walk_with_the_slug(self):
        entry = wp.not_ready_run("not-ready", "orders-notes",
                                 [{"bucket": "reopened", "step": "review-and-tighten-plan"}],
                                 ["T1"], None, {}, None, None, {}, None, False)
        text = "\n".join(entry)
        self.assertIn("`/crav1-tighten-and-plan-ready-to-build orders-notes`", text)
        self.assertNotIn("/crav1-tighten-plan", text)
        because = wp.not_ready_because("not-ready", [], [{"bucket": "reopened", "step": "review-and-tighten-plan"}],
                                       ["T1"], slug="orders-notes")
        self.assertIn("/crav1-tighten-and-plan-ready-to-build", because)
        self.assertNotIn("/crav1-tighten-plan ", because + " ")

    def test_readiness_ending_for_a_reopened_review(self):
        root = spec_folder()
        record_review(root)
        (root / "plan.md").write_text(PLAN.replace("Add the note field.", "Add the note field and its index."),
                                      encoding="utf-8")
        out = js(WALK_PROGRESS, "readiness", "--full", "--root", str(root))
        self.assertEqual(out["result"], "not-ready")
        self.assertIn("`/crav1-tighten-and-plan-ready-to-build orders-notes`", out["ending"])
        self.assertNotIn("/crav1-tighten-plan", out["ending"])
        self.assertNotIn("/crav1-tighten-plan", out["because"] or "")
        card = out["reopen_cards"][0]
        self.assertTrue(card["options"][0]["label"].startswith("Skip redoing"))

    def test_the_reference_names_the_walk(self):
        text = read("crav1-tighten-and-plan-ready-to-build/references/readiness.md")
        self.assertIn("`Finish the reopened plan review in the walk:` above `/crav1-tighten-and-plan-ready-to-build <slug>`",
                      text)
        self.assertNotIn("reopened /crav1-tighten-plan step", text)
        self.assertNotIn("wait until /crav1-tighten-plan finishes", text)


# ---------- D. the merge-record step writes the merge marks ----------

BUILD_WALK = SK / "crav1-build-walk/scripts/build_walk.py"

MERGE_SPEC = SPEC.replace("- Branch: orders-api feature/some-feature",
                          "- Branch: orders-api feature/other-feature\n- Branch: orders-api feature/some-feature (PR 87)")
MERGE_TASKS = """# Tasks

Branches: `feature/some-feature` (T1, T2), `feature/other-feature` (T3).

- [x] T1 Add the orders note field (AC1) (branch: feature/some-feature)
- [ ] T2 Save the note with the order (AC1) (PR 87) (branch: orders-api feature/some-feature)
- [ ] T3 Show the note on the order page (AC1) (branch: feature/other-feature)
"""


class D1MergeMarks(unittest.TestCase):
    def walk(self, spec_text: str = MERGE_SPEC, tasks_text: str = MERGE_TASKS) -> tuple[Path, Path]:
        repo = Path(tempfile.mkdtemp())
        spec = repo / "docs/specs/orders-notes"
        spec.mkdir(parents=True)
        (spec / "spec.md").write_text(spec_text, encoding="utf-8")
        (spec / "plan.md").write_text(PLAN, encoding="utf-8")
        (spec / "tasks.md").write_text(tasks_text, encoding="utf-8")
        record_review(spec)
        js(BUILD_WALK, "progress", "init", "--root", str(spec), "--branch", "feature/some-feature",
           "--tasks", "T1,T2", "--yes")
        js(BUILD_WALK, "progress", "record", "--root", str(spec), "--branch", "feature/some-feature",
           "--step", "open-pr", "--result", "opened", "--pr", "87", "--yes")
        return repo, spec

    def record(self, repo: Path) -> dict:
        return js(BUILD_WALK, "merge-pr-record", "--specs-repo", str(repo), "--branch", "feature/some-feature",
                  "--pr", "87", "--sha", "abc1234def", "--date", "2026-12-03", "--yes")

    def test_marks_on_the_match_line_and_two_task_lines(self):
        repo, spec = self.walk()
        before = wp.versions(spec)
        out = self.record(repo)
        self.assertTrue(out["wrote"])
        spec_text = (spec / "spec.md").read_text(encoding="utf-8")
        self.assertIn("- Branch: orders-api feature/some-feature (PR 87, merged)", spec_text)
        self.assertIn("- Branch: orders-api feature/other-feature\n", spec_text)
        tasks = (spec / "tasks.md").read_text(encoding="utf-8")
        self.assertIn("- [x] T1 Add the orders note field (AC1) (PR 87, merged) (branch: feature/some-feature)", tasks)
        self.assertIn("- [ ] T2 Save the note with the order (AC1) (PR 87, merged) (branch: orders-api feature/some-feature)",
                      tasks)
        self.assertEqual(tasks.count("(PR 87"), 2)
        self.assertIn("- [ ] T3 Show the note on the order page (AC1) (branch: feature/other-feature)\n", tasks)
        self.assertIn("Branches: `feature/some-feature` (T1, T2), `feature/other-feature` (T3).\n", tasks)
        after = wp.versions(spec)
        for key in ("spec", "spec_body", "tasks", "plan"):
            self.assertEqual(before[key], after[key], key)
        self.assertEqual(review_status(spec), "keep")
        self.assertIn("docs/specs/orders-notes/spec.md", out["marked"])
        self.assertIn("docs/specs/orders-notes/tasks.md", out["marked"])
        mark_lines = [line for line in out["line"].split("\n") if line.startswith("Marked pull request 87")]
        self.assertEqual(len(mark_lines), 1)
        self.assertIn("(T1 and T2)", mark_lines[0])
        self.assertIn("uncommitted", mark_lines[0])
        self.assertLessEqual(len(out["line"].split("\n")), 3)

    def test_a_second_record_writes_nothing(self):
        repo, spec = self.walk()
        self.record(repo)
        spec_text = (spec / "spec.md").read_text(encoding="utf-8")
        tasks = (spec / "tasks.md").read_text(encoding="utf-8")
        again = self.record(repo)
        self.assertFalse(again["wrote"])
        self.assertEqual(again["marked"], [])
        self.assertEqual((spec / "spec.md").read_text(encoding="utf-8"), spec_text)
        self.assertEqual((spec / "tasks.md").read_text(encoding="utf-8"), tasks)
        self.assertIn("already", again["line"])

    def test_no_match_line_writes_nothing_there_and_says_so(self):
        repo, spec = self.walk(spec_text=SPEC.replace("- Branch: orders-api feature/some-feature\n", ""))
        before = (spec / "spec.md").read_text(encoding="utf-8")
        out = self.record(repo)
        self.assertEqual((spec / "spec.md").read_text(encoding="utf-8"), before)
        self.assertNotIn("docs/specs/orders-notes/spec.md", out["marked"])
        self.assertIn("No merge mark for feature/some-feature in orders-notes: no Match line names it.", out["line"])
        self.assertIn("(PR 87, merged)", (spec / "tasks.md").read_text(encoding="utf-8"))

    def test_no_task_line_writes_nothing_there(self):
        tasks = MERGE_TASKS.replace(" (branch: feature/some-feature)", "").replace(
            " (branch: orders-api feature/some-feature)", "")
        repo, spec = self.walk(tasks_text=tasks)
        out = self.record(repo)
        self.assertEqual((spec / "tasks.md").read_text(encoding="utf-8"), tasks)
        self.assertIn("no task line names it", out["line"])

    def test_a_pull_request_from_another_repo_with_no_git_evidence(self):
        # The specs folder is not a git repo at all: the marks come from the record.
        repo, spec = self.walk()
        self.assertFalse((repo / ".git").exists())
        out = self.record(repo)
        self.assertIn("(PR 87, merged)", (spec / "spec.md").read_text(encoding="utf-8"))
        self.assertIn(87, wp.recorded_merged_prs(spec))
        self.assertTrue(out["wrote"])

    def test_record_merge_in_the_walk_writes_the_marks_too(self):
        repo, spec = self.walk()
        out = js(BUILD_WALK, "progress", "record-merge", "--root", str(spec), "--branch", "feature/some-feature",
                 "--pr", "87", "--sha", "abc1234def", "--date", "2026-12-03", "--yes")
        self.assertIn("Marked pull request 87 merged", out["line"])
        self.assertIn("(PR 87, merged)", (spec / "tasks.md").read_text(encoding="utf-8"))

    def test_the_ready_check_sync_writes_no_marks(self):
        src = WALK_PROGRESS.read_text(encoding="utf-8")
        self.assertIn("record_pr_merged(Path(root), pr, state.get(\"sha\"), state.get(\"date\"), branch) if record",
                      src)

    def test_task_mark_rules(self):
        self.assertEqual(wp._task_merge_mark("- [ ] T2 Save (PR 87) merged (branch: b)", 87),
                         "- [ ] T2 Save (PR 87, merged) (branch: b)")
        self.assertEqual(wp._task_merge_mark("- [ ] T2 Save (PR 80) (branch: b)", 87),
                         "- [ ] T2 Save (PR 80) (PR 87, merged) (branch: b)")

    def test_rule_is_in_the_merge_reference(self):
        text = read("crav1-merge-pr/references/walk-merge.md")
        self.assertIn("`(PR <n>, merged)` on the spec's Match `Branch:` line", text)
        self.assertIn("never writes in the `Branches` paragraph", text)


if __name__ == "__main__":
    unittest.main()
