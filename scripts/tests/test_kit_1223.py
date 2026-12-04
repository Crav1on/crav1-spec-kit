"""1.223.0: loose fixes from a live session and a dry run.

The after-PR mark check skips done tasks and names their merged pull
requests, the mark write rebuilds the build map, the plan reviewer ends
without a next-step line, the tighten-plan batch card names its findings
with capitalised labels, Held lists only branches with nothing to run, and
an ending never prints the same Waiting line twice.

Synthetic fixtures only (contoso, feature/some-feature, person A).
No host is called: CRAV1_NO_HOST_LOOKUP is set.
"""
from __future__ import annotations

import importlib.util
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.dont_write_bytecode = True
os.environ["CRAV1_NO_HOST_LOOKUP"] = "1"

ROOT = Path(__file__).resolve().parents[2]
SK = ROOT / ".cursor/skills/crav1"
PLAN_CHECK = SK / "crav1-plan-from-spec/scripts/plan_check.py"


def load(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


pc = load(PLAN_CHECK, "plan_check_1223")

AFTER_PR_TASKS = """# Tasks

- [x] T1: Add the orders endpoint after PR 87 merges (branch: feature/some-feature)
- [ ] T2: Store the receipt after PR 87 merges (PR 91, merged) (branch: feature/some-feature)
- [ ] T3: Email the receipt after PR 87 merges (branch: feature/other-feature)
- [ ] T4: Archive the receipt after PR 87 merges (branch: feature/third-feature)
"""

AFTER_PR_SPEC = """# Spec

## Match

- Repo: orders-api https://github.com/contoso/orders-api
- Branch: orders-api feature/third-feature (PR 95, merged)
"""


def spec_folder(tasks: str = AFTER_PR_TASKS, spec: str = AFTER_PR_SPEC) -> Path:
    root = Path(tempfile.mkdtemp()) / "docs/specs/orders-api"
    root.mkdir(parents=True)
    (root / "tasks.md").write_text(tasks, encoding="utf-8")
    (root / "spec.md").write_text(spec, encoding="utf-8")
    return root


class AfterPrMarksSkipDoneTasks(unittest.TestCase):
    """Item 1: a ticked task, or one whose own pull request merged, is not missing a mark."""

    def test_only_the_open_task_is_listed(self):
        lines = pc.after_pr_lines(AFTER_PR_TASKS, AFTER_PR_SPEC)
        self.assertEqual(lines, ["- T3: the line says after PR 87 merges. Add (after: PR 87)."])

    def test_order_lists_only_the_open_task(self):
        root = spec_folder()
        text = "\n".join(pc.order_lines(root))
        self.assertIn("- T3: the line says after PR 87 merges.", text)
        for done in ("T1", "T2", "T4"):
            self.assertNotIn(f"- {done}: the line says", text)

    def test_yes_writes_the_mark_only_on_the_open_task(self):
        root = spec_folder()
        pc.apply_after_pr(root, yes=True)
        lines = (root / "tasks.md").read_text(encoding="utf-8").splitlines()
        marked = [line[:9] for line in lines if "(after: PR 87)" in line]
        self.assertEqual(marked, ["- [ ] T3:"])

    def test_without_a_spec_the_task_line_mark_still_counts(self):
        lines = pc.after_pr_lines(AFTER_PR_TASKS)
        self.assertNotIn("T1", " ".join(lines))
        self.assertNotIn("T2", " ".join(lines))


class AfterPrCardNamesMergedPrs(unittest.TestCase):
    """Item 2: the mark card says which pull requests are already merged."""

    SKIPPED = "Done, so not checked: T1 (ticked), T2 (PR 91 is merged), T4 (PR 95 is merged)."

    def test_after_pr_names_the_merged_pull_requests(self):
        root = spec_folder()
        text = pc.apply_after_pr(root, yes=False)
        self.assertIn(self.SKIPPED, text)
        self.assertTrue(text.rstrip().endswith("Nothing written."))

    def test_order_puts_the_line_under_the_flagged_task(self):
        lines = pc.order_lines(spec_folder())
        flagged = lines.index("- T3: the line says after PR 87 merges. Add (after: PR 87).")
        self.assertEqual(lines[flagged + 1], self.SKIPPED)

    def test_no_flagged_task_no_line_in_order(self):
        tasks = AFTER_PR_TASKS.replace("- [ ] T3: Email the receipt after PR 87 merges", "- [ ] T3: Email the receipt")
        lines = pc.order_lines(spec_folder(tasks))
        self.assertFalse([line for line in lines if line.startswith("Done, so not checked")])
        self.assertIn(self.SKIPPED, pc.apply_after_pr(spec_folder(tasks), yes=False))

    def test_no_done_task_no_line(self):
        tasks = "# Tasks\n\n- [ ] T3: Email the receipt after PR 87 merges\n"
        self.assertNotIn("Done, so not checked", pc.apply_after_pr(spec_folder(tasks), yes=False))


if __name__ == "__main__":
    unittest.main()
