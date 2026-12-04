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
import subprocess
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


MAP_PLAN = """# Plan: orders-api

Reviewed: 2026-12-01, P# open: 0

## Approach

1. Record the decision. (T1)
2. Email the receipt. (T2)

## Risks
"""

MAP_TASKS = """# Tasks

- [ ] T1: Record the decision (branch: feature/some-feature) (after: )
- [ ] T2: Email the receipt after PR 87 merges (branch: feature/other-feature) (after: )
"""


class AfterPrMarkRebuildsTheMap(unittest.TestCase):
    """Item 6: writing an (after:) mark rebuilds build-map.md, so the map shows the new wait."""

    def setUp(self):
        self.root = spec_folder(MAP_TASKS, "# Spec\n\n## Open questions\n")
        (self.root / "plan.md").write_text(MAP_PLAN, encoding="utf-8")

    def branch_block(self, text: str, branch: str) -> str:
        start = text.index(branch)
        return text[start:start + 600]

    def test_yes_rebuilds_an_existing_map(self):
        bm = pc._build_map()
        bm.run_dir(self.root)
        (self.root / "build-map.md").write_text("# Build map\n\nOld map.\n", encoding="utf-8")
        out = pc.apply_after_pr(self.root, yes=True)
        self.assertIn("Wrote the mark on tasks.md and rebuilt build-map.md.", out)
        after = (self.root / "build-map.md").read_text(encoding="utf-8")
        self.assertIn("waits for PR 87 to merge", self.branch_block(after, "### feature/other-feature"))

    def git(self, *args):
        env = dict(os.environ, GIT_AUTHOR_NAME="person A", GIT_AUTHOR_EMAIL="a@example.com",
                   GIT_COMMITTER_NAME="person A", GIT_COMMITTER_EMAIL="a@example.com")
        subprocess.run(["git", "-c", "init.defaultBranch=main", "-C", str(self.root), *args],
                       check=True, capture_output=True, env=env)

    def committed_map(self):
        """A git repo where tasks.md and build-map.md are committed and current."""
        tasks = MAP_TASKS.replace(" after PR 87 merges", "")
        (self.root / "tasks.md").write_text(tasks, encoding="utf-8")
        pc._build_map().run_dir(self.root)
        self.git("init", "-q")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "plan")
        return tasks

    def test_recap_rebuilds_the_map_when_an_after_mark_changed(self):
        tasks = self.committed_map()
        before = (self.root / "build-map.md").read_text(encoding="utf-8")
        self.assertIn("Waits for: none", self.branch_block(before, "### feature/other-feature"))
        # A plan edit adds a wait on T1, on another branch.
        (self.root / "tasks.md").write_text(tasks.replace(
            "(branch: feature/other-feature) (after: )", "(branch: feature/other-feature) (after: T1)"), encoding="utf-8")
        out = pc.recap(self.root, "feature/some-feature", {}, None)
        self.assertIn("Rebuilt build-map.md: the (after:) marks in tasks.md changed.", out)
        self.assertIn("docs/specs/orders-api/build-map.md", out.splitlines()[0])
        after = (self.root / "build-map.md").read_text(encoding="utf-8")
        self.assertNotEqual(after, before)
        self.assertNotIn("Waits for: none", self.branch_block(after, "### feature/other-feature"))

    def test_recap_leaves_the_map_when_no_mark_changed(self):
        tasks = self.committed_map()
        (self.root / "tasks.md").write_text(tasks.replace("Record the decision", "Record the order decision"),
                                            encoding="utf-8")
        (self.root / "build-map.md").write_text("# Build map\n\nKept.\n", encoding="utf-8")
        out = pc.recap(self.root, "feature/some-feature", {}, None)
        self.assertNotIn("build-map", out.splitlines()[0])
        self.assertEqual((self.root / "build-map.md").read_text(encoding="utf-8"), "# Build map\n\nKept.\n")

    def test_empty_queue_rebuilds_the_map(self):
        tasks = self.committed_map()
        (self.root / "tasks.md").write_text(tasks.replace(
            "(branch: feature/other-feature) (after: )", "(branch: feature/other-feature) (after: T1)"), encoding="utf-8")
        items = [{"id": "P1", "issue": "T2 waits on T1", "tag": "plan", "status": "patched"}]
        out = pc.queue(items, self.root, False, None)
        self.assertIn("Rebuilt build-map.md: the (after:) marks in tasks.md changed.", out)
        self.assertLess(out.index("Rebuilt build-map.md"), out.index("Run next") if "Run next" in out else len(out))

    def test_no_map_yet_none_written(self):
        out = pc.apply_after_pr(self.root, yes=True)
        self.assertIn("Wrote the mark on tasks.md.", out)
        self.assertFalse((self.root / "build-map.md").exists())

    def test_without_yes_the_map_is_left_alone(self):
        bm = pc._build_map()
        bm.run_dir(self.root)
        before = (self.root / "build-map.md").read_text(encoding="utf-8")
        pc.apply_after_pr(self.root, yes=False)
        self.assertEqual((self.root / "build-map.md").read_text(encoding="utf-8"), before)


BATCH_ROWS = [
    {"id": "P4", "issue": "tasks miss the 400 path", "options": "add-regression; keep",
     "recommendation": "add-regression", "why": "the spec names a 400 reply"},
    {"id": "P7", "issue": "the retry check has no corner cases", "options": "add-cases; keep",
     "recommendation": "add-cases"},
    {"id": "P9", "issue": "the empty list is already covered", "options": "add-cases; keep",
     "recommendation": "keep"},
]


class BatchCardNamesTheFinding(unittest.TestCase):
    """Item 7: the batch card question names the finding; option labels start with a capital."""

    def setUp(self):
        self.bo = load(SK / "crav1-tighten-plan/scripts/batch_offer.py", "batch_offer_1223")

    def card(self, rows):
        text = self.bo.offer("Tighten-plan batch", rows)
        return text[text.index("Card: "):]

    def test_one_finding_is_named_in_the_question(self):
        card = self.card(BATCH_ROWS[:1])
        question = card.splitlines()[0]
        self.assertEqual(question, "Card: Tighten-plan batch: apply the recommendation for Tasks miss the 400 path (P4)?")

    def test_several_findings_are_named_by_code(self):
        self.assertEqual(self.card(BATCH_ROWS[:2]).splitlines()[0],
                         "Card: Tighten-plan batch: apply both recommendations (P4 and P7)?")
        self.assertEqual(self.card(BATCH_ROWS).splitlines()[0],
                         "Card: Tighten-plan batch: apply all 3 recommendations (P4, P7 and P9)?")

    def test_option_labels_are_capitalised_recommended_first(self):
        card = self.card(BATCH_ROWS)
        options = card[card.index("Options:\n") + len("Options:\n"):].splitlines()
        self.assertEqual(options[0], "- Yes, apply all 3 (Recommended): applies every recommendation on the On yes line.")
        self.assertEqual(options[1], "- Not now: nothing is written; the findings stay open.")
        for line in options:
            label = line[2:]
            self.assertTrue(label[0].isupper(), line)
        self.assertTrue(self.card(BATCH_ROWS[:1]).rstrip().splitlines()[-2].startswith("- Yes, apply it (Recommended)"))

    def test_plan_check_batch_prints_the_same_card(self):
        items = [dict(row, tag="plan", status="open") for row in BATCH_ROWS[:2]]
        text = pc.batch(items, "Tighten-plan batch")
        self.assertIn("Card: Tighten-plan batch: apply both recommendations (P4 and P7)?", text)
        self.assertIn("- Yes, apply both (Recommended):", text)


class PlanReviewerHasNoNextLine(unittest.TestCase):
    """Item 4: the plan reviewer's reply ends with its issues list, not its own next step."""

    COPIES = [
        ".cursor/agents/crav1-plan-reviewer-agent.md",
        ".claude/agents/crav1-plan-reviewer-agent.md",
        "plugins/crav1/agents/crav1-plan-reviewer-agent.md",
        "vendors/codex/.agents/skills/crav1-docs/agents/crav1-plan-reviewer-agent.md",
        "vendors/copilot/.github/skills/crav1-docs/agents/crav1-plan-reviewer-agent.md",
    ]

    def test_every_copy_drops_the_closing_next_step(self):
        for rel in self.COPIES:
            text = (ROOT / rel).read_text(encoding="utf-8")
            with self.subTest(rel):
                self.assertNotIn("End with: run `/crav1-tighten-plan`", text)
                self.assertIn("no `Next:` line, no Run next and no closing next-step sentence", text)
                self.assertFalse([line for line in text.splitlines() if line.lstrip().startswith("Next:")])

    def test_the_issues_list_is_still_required(self):
        text = (ROOT / self.COPIES[0]).read_text(encoding="utf-8")
        self.assertIn("**Issues for `/crav1-tighten-plan`** — required.", text)
        self.assertIn("Tag **plan**", text)


if __name__ == "__main__":
    unittest.main()
