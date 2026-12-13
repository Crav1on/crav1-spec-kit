"""1.219.0: write at the source, gates with a recorded reason, root cause first, small script fixes.

Synthetic fixtures only (contoso, feature/some-feature, partner A, person A).
No host or cloud is called: threads, runs and paths come from files or
arguments, and the git repos are temporary.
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
SPEC_LINES = SK / "crav1-add-to-spec/scripts/spec_lines.py"
PR_COMMON = SK / "crav1-open-pr/scripts/pr_common.py"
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
    return Path(tempfile.mkdtemp(prefix="kit1219-"))


def read(rel: str) -> str:
    return (SK / rel).read_text(encoding="utf-8")


SPEC = """# Orders notes

Synced at: orders-api develop@aaaaaaa, 2026-11-01

## Problem

Notes on an order.

## Match

- Status: partial
- Branch: orders-api feature/some-feature

## In the code

- `src/orders/api.py`: the orders API

## Trace

- Trace: docs/sources/2026-11-01-call/ — This pass marked new: the note field. Already there: none. Inferred: none written.
"""


def spec_folder(text: str = SPEC) -> Path:
    base = tmpdir()
    folder = base / "docs/specs/orders-notes"
    folder.mkdir(parents=True)
    (folder / "spec.md").write_text(text, encoding="utf-8")
    return folder


# ---------- A. write at the source ----------

class A1SpecLinesCollect(unittest.TestCase):
    """The script collects the candidate lines; the model only words them."""

    def test_collect_finds_code_stamp_match_and_trace(self):
        folder = spec_folder()
        out = js(SPEC_LINES, "collect", "--root", str(folder), "--repo", "orders-api",
                 "--branch", "fix/orders-note-length", "--sha", "abcdef1234", "--date", "2026-12-03",
                 "--path", "src/orders/notes.py", "--path", "src/orders/api.py",
                 "--path", "tests/test_notes.py", "--path", "docs/specs/orders-notes/tasks.md")
        self.assertTrue(out["ask"])
        wheres = [line["where"] for line in out["lines"]]
        self.assertEqual(wheres.count("In the code"), 2)
        lines = [line["line"] for line in out["lines"]]
        # The folder already names api.py, so only the new file gets a line.
        self.assertIn("- `src/orders/notes.py`: <what this code does now>", lines)
        self.assertIn("- `tests/`: <what this code does now>", lines)
        self.assertIn("Synced at: orders-api fix/orders-note-length@abcdef1, 2026-12-03", lines)
        self.assertIn("- Branch: orders-api fix/orders-note-length", lines)
        self.assertTrue(any(line.startswith("- Trace: ") for line in lines))
        self.assertFalse(any("docs/specs" in line for line in lines))
        self.assertEqual(out["count"], len(out["lines"]))

    def test_nothing_new_asks_nothing(self):
        text = SPEC.replace("Synced at: orders-api develop@aaaaaaa, 2026-11-01",
                            "Synced at: orders-api develop@aaaaaaa, 2026-11-01\nSynced at: orders-api develop@abcdef1, 2026-12-03")
        folder = spec_folder(text)
        out = js(SPEC_LINES, "collect", "--root", str(folder), "--repo", "orders-api", "--branch", "develop",
                 "--sha", "abcdef1234", "--date", "2026-12-03", "--path", "src/orders/api.py")
        self.assertEqual(out["count"], 0)
        self.assertFalse(out["ask"])
        self.assertNotIn("card", out)

    def test_base_branch_never_gets_a_match_line(self):
        folder = spec_folder()
        out = js(SPEC_LINES, "collect", "--root", str(folder), "--repo", "orders-api", "--branch", "main",
                 "--sha", "abcdef1234", "--date", "2026-12-03", "--path", "src/orders/new.py")
        self.assertNotIn("Match", [line["where"] for line in out["lines"]])

    def test_collect_reads_the_range_from_git(self):
        repo = tmpdir() / "code"
        repo.mkdir()
        g(repo, "init")
        (repo / "README.md").write_text("x\n", encoding="utf-8")
        g(repo, "add", ".")
        g(repo, "commit", "-m", "first")
        first = g(repo, "rev-parse", "HEAD")
        (repo / "src").mkdir()
        (repo / "src/orders.py").write_text("print(1)\n", encoding="utf-8")
        g(repo, "add", ".")
        g(repo, "commit", "-m", "add orders")
        head = g(repo, "rev-parse", "HEAD")
        folder = spec_folder()
        out = js(SPEC_LINES, "collect", "--root", str(folder), "--repo", "orders-api", "--branch", "feature/some-feature",
                 "--sha", head, "--date", "2026-12-03", "--code-repo", str(repo), "--from", first, "--to", head)
        self.assertIn("- `src/`: <what this code does now>", [line["line"] for line in out["lines"]])


class A1SpecLinesCard(unittest.TestCase):
    LINES = ["In the code=- `tests/`: tests for the note length",
             "Match=- Branch: orders-api fix/orders-note-length",
             "Synced at=Synced at: orders-api fix/orders-note-length@abcdef1, 2026-12-03",
             "Trace=- Trace: fix/orders-note-length@abcdef1 — This pass marked new: the note length check. "
             "Already there: none. Inferred: none written."]

    def args(self, *extra):
        out = []
        for line in self.LINES:
            out += ["--line", line]
        return out + list(extra)

    def test_card_prints_lines_then_three_outcome_options(self):
        folder = spec_folder()
        out = js(SPEC_LINES, "card", "--root", str(folder), *self.args())
        text = out["text"]
        self.assertIn("Card: Add these 4 lines to the spec?", text)
        self.assertLess(text.index("Under `## In the code`:"), text.index("Card:"))
        self.assertIn("**Yes, write them (Recommended)**", text)
        self.assertIn("**Change something**", text)
        self.assertIn("**Not now**", text)
        self.assertNotIn("edit the spec", text.lower())

    def test_card_refuses_an_unworded_line(self):
        folder = spec_folder()
        out = js(SPEC_LINES, "card", "--root", str(folder), "--line", "In the code=- `src/`: <what this code does now>")
        self.assertFalse(out["ok"])
        self.assertEqual(out["error"], "line")

    def test_one_line_card_is_singular(self):
        folder = spec_folder()
        out = js(SPEC_LINES, "card", "--root", str(folder), "--line", self.LINES[0])
        self.assertIn("Card: Add this line to the spec?", out["text"])
        self.assertIn("**Yes, write it (Recommended)**", out["text"])

    def test_write_needs_yes_then_writes_every_line(self):
        folder = spec_folder()
        before = (folder / "spec.md").read_text(encoding="utf-8")
        out = js(SPEC_LINES, "write", "--root", str(folder), *self.args())
        self.assertTrue(out.get("needs_yes"))
        self.assertEqual((folder / "spec.md").read_text(encoding="utf-8"), before)
        out = js(SPEC_LINES, "write", "--root", str(folder), *self.args("--yes"))
        self.assertTrue(out["written"])
        text = (folder / "spec.md").read_text(encoding="utf-8")
        self.assertIn("Synced at: orders-api develop@aaaaaaa, 2026-11-01\nSynced at: orders-api fix/orders-note-length@abcdef1, 2026-12-03\n", text)
        self.assertIn("- Branch: orders-api feature/some-feature\n- Branch: orders-api fix/orders-note-length\n", text)
        self.assertIn("- `src/orders/api.py`: the orders API\n- `tests/`: tests for the note length\n", text)
        self.assertTrue(text.rstrip().endswith("Inferred: none written."))
        self.assertEqual(text.count("- Trace: "), 2)
        # A second write changes nothing.
        out = js(SPEC_LINES, "write", "--root", str(folder), *self.args("--yes"))
        self.assertFalse(out["written"])


class A2MatchAnyWorkBranch(unittest.TestCase):
    def setUp(self):
        self.pc = load(PR_COMMON, "pc1219")

    def test_fix_branch_gets_a_match_line_with_the_pr(self):
        text, status = self.pc.match_branch_update(SPEC, "fix/orders-note-length", "orders-api", 31)
        self.assertEqual(status, "added")
        self.assertIn("- Branch: orders-api feature/some-feature\n- Branch: orders-api fix/orders-note-length (PR 31)\n", text)

    def test_listed_branch_gets_the_pr_mark_replaced(self):
        text, status = self.pc.match_branch_update(SPEC.replace("feature/some-feature", "feature/some-feature (PR 3)"),
                                                   "feature/some-feature", "orders-api", 12)
        self.assertEqual(status, "pr-set")
        self.assertIn("- Branch: orders-api feature/some-feature (PR 12)\n", text)
        self.assertNotIn("(PR 3)", text)

    def test_base_branches_are_never_added(self):
        for name in ("main", "develop", "release/2026-12"):
            self.assertEqual(self.pc.match_branch_update(SPEC, name, "orders-api")[1], "base")
        self.assertEqual(self.pc.match_branch_update(SPEC, "integration", "orders-api", protect=["integration"])[1], "base")

    def test_missing_match_heading_is_added_at_the_end(self):
        text, status = self.pc.match_branch_update("# Orders\n\n## Problem\n\nx\n", "fix/x", None, 4)
        self.assertEqual(status, "added")
        self.assertTrue(text.endswith("## Match\n\n- Branch: fix/x (PR 4)\n"))

    def test_cli_plans_then_writes(self):
        folder = spec_folder()
        spec = folder / "spec.md"
        out = js(PR_COMMON, "match-line", "--spec", str(spec), "--head", "fix/orders-note-length", "--repo", "orders-api", "--pr", "31")
        self.assertFalse(out["written"])
        out = js(PR_COMMON, "match-line", "--spec", str(spec), "--head", "fix/orders-note-length", "--repo", "orders-api", "--pr", "31", "--yes")
        self.assertTrue(out["written"])
        self.assertIn("fix/orders-note-length (PR 31)", spec.read_text(encoding="utf-8"))

    def test_open_pr_rule_names_any_work_branch(self):
        after = read("crav1-open-pr/references/after.md")
        self.assertIn("`fix/...`", after)
        self.assertIn("match-line", after)
        self.assertNotIn("When the head is `feat/<slug>` or `spec/<slug>` and is not listed", after)


NOTE = """---
kind: pull request
source: PR 12 orders-api
---

# PR 12

## PR record

- Point: src/orders/api.py:10 | open | person A | thread 98; to spec | Notes are capped at 500 characters
- Point: src/orders/db.py:4 | agreed | person B | thread 99; to decision | Keep notes in the orders table for now
- Read: person A | abcdef1, push 2, newest comment 2026-12-01T10:00Z | 2026-12-01
- State: active | 2026-12-01
"""


def note_file() -> Path:
    base = tmpdir()
    path = base / "docs/notes/2026-12/2026-12-01-pr-orders-api-12.md"
    path.parent.mkdir(parents=True)
    path.write_text(NOTE, encoding="utf-8")
    return path


class A3NewThreadsAsPoints(unittest.TestCase):
    def threads(self) -> Path:
        path = tmpdir() / "threads.json"
        path.write_text(json.dumps([
            {"id": 98, "anchor": "src/orders/api.py:10", "author": "person A", "text": "already a Point"},
            {"id": 104, "anchor": "general", "author": "person B", "text": "Should the cap | be 1000?"},
            {"id": 105, "anchor": "general", "author": "bot", "text": "build passed", "system": True},
        ]), encoding="utf-8")
        return path

    def test_card_then_yes_writes_only_new_threads(self):
        note = note_file()
        threads = self.threads()
        out = js(SPEC_LINES, "points-new", "--note", str(note), "--threads", str(threads), "--date", "2026-12-03", "--by", "merge-pr")
        self.assertEqual(out["count"], 1)
        self.assertIn("Card: Add this review thread to the PR record?", out["text"])
        self.assertIn("**Not now**", out["text"])
        self.assertEqual(note.read_text(encoding="utf-8"), NOTE)
        out = js(SPEC_LINES, "points-new", "--note", str(note), "--threads", str(threads), "--date", "2026-12-03", "--by", "merge-pr", "--yes")
        self.assertTrue(out["written"])
        text = note.read_text(encoding="utf-8")
        self.assertIn("- Point: general | open | person B | thread 104; from merge-pr 2026-12-03 | Should the cap / be 1000?\n"
                      "- Point: src/orders/api.py:10", text)
        self.assertNotIn("build passed", text)
        out = js(SPEC_LINES, "points-new", "--note", str(note), "--threads", str(threads), "--date", "2026-12-03", "--by", "pr-status")
        self.assertEqual(out["count"], 0)
        self.assertFalse(out["ask"])

    def test_merge_pr_and_pr_status_point_at_the_card(self):
        self.assertIn("New review threads as Points", read("crav1-merge-pr/references/after-merge.md"))
        self.assertIn("New review threads as Points", read("crav1-pr-status/references/offers.md"))
        self.assertIn("one Point per point (new threads on a yes)", read("crav1-pr-status/SKILL.md"))


class A4ToSpecPoints(unittest.TestCase):
    def test_to_spec_card_and_write(self):
        note = note_file()
        folder = spec_folder()
        args = ["points-spec", "--note", str(note), "--root", str(folder), "--slug", "orders-notes", "--date", "2026-12-03"]
        out = js(SPEC_LINES, *args)
        self.assertEqual(out["needs_where"], [1])
        out = js(SPEC_LINES, *args, "--where", "1=Acceptance criteria")
        self.assertIn("Card: Add this point to the spec?", out["text"])
        self.assertIn("**Change something**", out["text"])
        self.assertNotIn("Keep notes in the orders table", out["text"])  # to decision is not on this card
        out = js(SPEC_LINES, *args, "--where", "1=Acceptance criteria", "--yes")
        self.assertTrue(out["written"])
        spec = (folder / "spec.md").read_text(encoding="utf-8")
        self.assertIn('## Acceptance criteria\n\n- **New:** "Notes are capped at 500 characters" (From PR 12 record, 2026-12-03.)\n', spec)
        self.assertIn("thread 98; to spec; in spec orders-notes 2026-12-03 |", note.read_text(encoding="utf-8"))
        out = js(SPEC_LINES, *args, "--where", "1=Acceptance criteria")
        self.assertEqual(out["count"], 0)

    def test_pr_status_offers_the_card(self):
        offers = read("crav1-pr-status/references/offers.md")
        self.assertIn("Add these N points to the spec?", offers)


class AWriteAtSourceDocs(unittest.TestCase):
    def test_reference_page_and_load_path(self):
        page = (DOCS / "reference/write-at-source.md").read_text(encoding="utf-8")
        self.assertIn("Add these N lines to the spec?", page)
        self.assertIn("ask nothing", page)
        self.assertNotIn("rebase", page.lower())
        for rel in ("crav1-finalize-commit/SKILL.md", "crav1-merge-pr/SKILL.md", "crav1-pr-status/SKILL.md"):
            self.assertNotIn("write-at-source.md", read(rel), rel)
        self.assertIn("write-at-source.md", read("crav1-finalize-commit/references/commit.md"))
        self.assertIn("write-at-source.md", read("crav1-merge-pr/references/after-merge.md"))


# ---------- B. approval gates: implied, wait, or skip with a reason ----------

GATE = SK / "crav1-record-approval/scripts/gate_skip.py"
APPROVAL = SK / "crav1-record-approval/scripts/approval_needed.py"
GATE_SPEC = """# Orders

## Constraints

- Sam Lee gives a yes before the merge to main.

## Approval needed

- Robin Kay approves the contoso migration.
  - Person: Robin Kay
  - Holds: T4

## Trace

- Trace: docs/sources/2026-11-01-call/ — This pass marked new: the cap. Already there: none. Inferred: none written.
"""
GATE_TASKS = "- [ ] T4 Run the contoso migration\n- [ ] T5 Add the note tests\n"


def gate_folder(text: str = GATE_SPEC) -> Path:
    folder = spec_folder(text)
    (folder / "tasks.md").write_text(GATE_TASKS, encoding="utf-8")
    return folder


class BClassify(unittest.TestCase):
    def setUp(self):
        self.gs = load(GATE, "gs1219")

    def test_kinds(self):
        self.assertEqual(self.gs.classify(["tests/test_orders.py", "src/orders/test_notes.py"])["kind"], "test-only")
        self.assertEqual(self.gs.classify(["README.md", "docs/guide/setup.md"])["kind"], "docs-only")
        self.assertEqual(self.gs.classify([".gitignore", ".editorconfig"])["kind"], "chore-only")
        mixed = self.gs.classify(["tests/test_x.py", "docs/x.md"])
        self.assertTrue(mixed["implied"])
        self.assertEqual(mixed["kind"], "test and docs only")
        for code in (["src/orders/api.py"], ["tests/test_x.py", "src/x.py"], [".github/workflows/ci.yml"],
                     ["azure-pipelines.yml"], ["docs/build.sh"]):
            self.assertFalse(self.gs.classify(code)["implied"], code)
        self.assertFalse(self.gs.classify([])["implied"])


class BGateCheck(unittest.TestCase):
    def test_merge_test_only_change_is_implied(self):
        folder = gate_folder()
        out = js(GATE, "check", "--root", str(folder), "--gate", "merge", "--task", "T69", "--pr", "12",
                 "--path", "tests/test_orders.py")
        self.assertEqual(out["result"], "implied")
        self.assertEqual(out["line"], "Approval implied: test-only change (T69, PR 12)")
        self.assertNotIn("card", out)

    def test_code_change_gets_wait_or_skip_card(self):
        folder = gate_folder()
        out = js(GATE, "check", "--root", str(folder), "--gate", "merge", "--task", "T5", "--path", "src/orders/api.py")
        self.assertEqual(out["result"], "ask")
        card = out["card"]
        self.assertIn("**Wait for the approval (Recommended)**", card)
        self.assertIn("**Skip it, with a reason**", card)
        self.assertLess(card.index("Wait for the approval"), card.index("Skip it"))

    def test_empty_reviewers_with_a_constraint_is_said_plainly(self):
        folder = gate_folder()
        out = js(GATE, "check", "--root", str(folder), "--gate", "merge", "--task", "T5", "--reviewers", "-",
                 "--path", "src/orders/api.py")
        self.assertIn("no reviewers, and that is not a pass", out["empty_reviewers"])
        self.assertIn("Sam Lee", out["empty_reviewers"])
        self.assertEqual(out["result"], "ask")

    def test_host_approval_by_the_named_person_passes(self):
        folder = gate_folder()
        out = js(GATE, "check", "--root", str(folder), "--gate", "merge", "--task", "T5", "--approved-by", "Sam Lee",
                 "--path", "src/orders/api.py")
        self.assertEqual(out["result"], "none")

    def test_ready_gate_only_for_held_tasks(self):
        folder = gate_folder()
        self.assertEqual(js(GATE, "check", "--root", str(folder), "--gate", "ready", "--task", "T5",
                            "--path", "src/x.py")["result"], "none")
        self.assertEqual(js(GATE, "check", "--root", str(folder), "--gate", "ready", "--task", "T4",
                            "--path", "src/x.py")["result"], "ask")


class BGateRecord(unittest.TestCase):
    def test_skip_needs_a_reason_and_a_name(self):
        folder = gate_folder()
        base = ["record", "--root", str(folder), "--gate", "ready", "--kind", "skipped", "--task", "T4", "--date", "2026-12-03"]
        self.assertEqual(js(GATE, *base, "--reason", "", "--who", "person A", "--yes")["error"], "reason")
        self.assertEqual(js(GATE, *base, "--reason", "<the typed reason>", "--who", "person A", "--yes")["error"], "reason")
        self.assertEqual(js(GATE, *base, "--reason", "partner A ran it on staging", "--yes")["error"], "who")
        self.assertEqual((folder / "spec.md").read_text(encoding="utf-8"), GATE_SPEC)

    def test_skip_writes_trace_and_releases_the_hold(self):
        folder = gate_folder()
        an = load(APPROVAL, "an1219")
        self.assertIn("T4", an.holds(GATE_SPEC, ["T4", "T5"]))
        out = js(GATE, "record", "--root", str(folder), "--gate", "ready", "--kind", "skipped",
                 "--reason", "partner A ran it on staging", "--task", "T4", "--who", "person A", "--date", "2026-12-03")
        self.assertFalse(out["written"])
        out = js(GATE, "record", "--root", str(folder), "--gate", "ready", "--kind", "skipped",
                 "--reason", "partner A ran it on staging", "--task", "T4", "--who", "person A", "--date", "2026-12-03", "--yes")
        self.assertTrue(out["written"])
        self.assertEqual(out["merge_note"], "Approval skipped: partner A ran it on staging (T4)")
        text = (folder / "spec.md").read_text(encoding="utf-8")
        line = "- Trace: approval gate, ready — Approval skipped: partner A ran it on staging (T4), by person A, 2026-12-03."
        self.assertIn(line, text)
        self.assertNotIn("T4", an.holds(text, ["T4", "T5"]))
        item = an.items(text, ["T4", "T5"])[0]
        self.assertFalse(item["approved"])  # a skip is not an Approved line
        self.assertIn("T4", item["released"])
        self.assertIn("Holds: T4", text)  # the item stays

    def test_merge_line_carries_every_gate_note(self):
        folder = gate_folder()
        js(GATE, "record", "--root", str(folder), "--gate", "ready", "--kind", "skipped", "--reason", "signed off in the call",
           "--task", "T4", "--who", "person A", "--date", "2026-12-03", "--yes")
        js(GATE, "record", "--root", str(folder), "--gate", "merge", "--kind", "implied", "--reason", "test-only change",
           "--task", "T5", "--pr", "12", "--date", "2026-12-03", "--yes")
        out = js(GATE, "merge-line", "--root", str(folder), "--task", "T4", "--task", "T5", "--pr", "12")
        self.assertEqual(out["notes"], ["Approval skipped: signed off in the call (T4)",
                                        "Approval implied: test-only change (T5, PR 12)"])

    def test_trace_lines_match_the_marks(self):
        import re
        import yaml  # noqa: F401  (the marks file is YAML; skip cleanly without it)
        marks = yaml.safe_load((DOCS / "reference/marks.yaml").read_text(encoding="utf-8"))
        mark = next(m for m in marks["marks"] if m["id"] == "approval-gate-note")
        gs = load(GATE, "gs1219b")
        for line in (gs.trace_line("merge", "implied", "test-only change", "T69", None, "2026-12-03"),
                     gs.trace_line("ready", "skipped", "partner A ran it", "T4, PR 12", "person A", "2026-12-03")):
            self.assertRegex(line, mark["pattern"])
            self.assertTrue(re.match(next(m for m in marks["marks"] if m["id"] == "trace")["pattern"], line))


class BGateDocs(unittest.TestCase):
    def test_one_reference_loaded_only_when_a_gate_triggers(self):
        page = (DOCS / "reference/gate-skip.md").read_text(encoding="utf-8")
        self.assertIn("Never skip silently", page)
        self.assertIn("An empty reviewer list is never a pass", page)
        for rel in ("crav1-merge-pr/references/pr-record-gate.md", "crav1-tasks-ready-to-build/references/approval-holds.md",
                    "crav1-build-walk/references/live.md", "crav1-verify-build-against-spec/references/ui-checks.md"):
            self.assertIn("gate-skip.md", read(rel), rel)
        for skill in ("crav1-merge-pr", "crav1-tasks-ready-to-build", "crav1-build-walk", "crav1-verify-build-against-spec"):
            self.assertNotIn("gate-skip.md", read(f"{skill}/SKILL.md"), skill)


# ---------- C. root cause first, and run history ----------

ROOT_CAUSE = SK / "crav1-fix-bug/scripts/root_cause.py"
PIPELINE_RUN = SK / "crav1-merge-pr/scripts/pipeline_run.py"


class CRootCause(unittest.TestCase):
    def test_unconfirmed_cause_proposes_no_fix_and_names_missing_evidence(self):
        out = js(ROOT_CAUSE, "verdict", "--cause", "the deploy job reads the old variable group",
                 "--evidence", "neutral|file|azure-pipelines.yml names the group orders-dev",
                 "--missing", "the log of the failing deploy run")
        self.assertEqual(out["state"], "unconfirmed")
        self.assertFalse(out["may_offer_fix"])
        self.assertIn("Missing evidence: the log of the failing deploy run.", out["text"])
        self.assertTrue(out["ending"].startswith("Waiting: the cause is not confirmed"))
        for skill in ("/crav1-build-tasks", "/crav1-fix-build-gaps", "/crav1-plan-from-spec"):
            self.assertNotIn(skill, out["ending"])

    def test_confirmed_cause_may_offer_a_fix(self):
        out = js(ROOT_CAUSE, "verdict", "--cause", "the trigger leaves out src/orders/",
                 "--evidence", "confirms|trigger|pipeline_trigger.py: the trigger paths leave out src/orders/",
                 "--evidence", "confirms|run-history|no run for commit abc1234 within an hour of the merge")
        self.assertEqual(out["state"], "confirmed")
        self.assertTrue(out["may_offer_fix"])
        self.assertNotIn("ending", out)

    def test_contradicting_evidence_rules_the_cause_out(self):
        out = js(ROOT_CAUSE, "verdict", "--cause", "the cache is stale",
                 "--evidence", "confirms|log|a cache miss at 10:02",
                 "--evidence", "rules-out|host|the cache was flushed at 09:55 and the failure is at 10:20")
        self.assertEqual(out["state"], "ruled-out")
        self.assertFalse(out["may_offer_fix"])
        self.assertIn("Rules out (host)", out["text"])

    def test_no_evidence_is_unconfirmed(self):
        out = js(ROOT_CAUSE, "verdict", "--cause", "a race in the queue reader")
        self.assertEqual(out["state"], "unconfirmed")
        self.assertIn("Nothing was read yet.", out["text"])

    def test_bad_evidence_is_refused(self):
        proc = run(ROOT_CAUSE, "verdict", "--cause", "x", "--evidence", "maybe|file|y")
        self.assertEqual(proc.returncode, 2)

    def test_reference_loads_only_when_the_cause_is_inferred(self):
        skill = read("crav1-fix-bug/SKILL.md")
        self.assertIn("Read `references/root-cause.md` only when nobody has shown the cause yet", skill)
        ref = read("crav1-fix-bug/references/root-cause.md")
        self.assertIn("pipeline_run.py history", ref)
        self.assertIn("pipeline_trigger.py check", ref)
        self.assertIn("never hands off to a fix skill", ref)


RUNS = [
    # The host's order: the top row is another commit's newer run.
    {"id": 905, "buildNumber": "20261203.9", "definition": {"name": "orders-ci"}, "sourceVersion": "fff0000aaaa",
     "queueTime": "2026-12-03T12:40:00Z", "status": "completed", "result": "succeeded"},
    {"id": 902, "buildNumber": "20261203.6", "definition": {"name": "orders-ci"}, "sourceVersion": "abc1234def",
     "queueTime": "2026-12-03T10:20:00Z", "status": "completed", "result": "failed"},
    {"id": 901, "buildNumber": "20261203.5", "definition": {"name": "orders-ci"}, "sourceVersion": "abc1234def",
     "queueTime": "2026-12-03T10:05:00Z", "status": "completed", "result": "succeeded"},
    {"id": 899, "buildNumber": "20261202.2", "definition": {"name": "orders-ci"}, "sourceVersion": "abc1234def",
     "queueTime": "2026-12-02T08:00:00Z", "status": "completed", "result": "succeeded"},
]


class CRunHistory(unittest.TestCase):
    def setUp(self):
        self.pr = load(PIPELINE_RUN, "pr1219")

    def test_filters_by_commit_sorts_and_lists_all(self):
        out = self.pr.history(RUNS, commit="abc1234")
        self.assertEqual([row["id"] for row in out["matches"]], [899, 901, 902])
        self.assertFalse(out["first_row_matches"])
        self.assertIn("first row is not one of these runs", out["note"])
        self.assertEqual(out["count"], 3)

    def test_queue_time_window_around_the_event(self):
        out = self.pr.history(RUNS, commit="abc1234", around="2026-12-03T10:10:00Z", window=30)
        self.assertEqual([row["id"] for row in out["matches"]], [901, 902])
        out = self.pr.history(RUNS, around="2026-12-03T12:30:00Z", window=15)
        self.assertEqual([row["id"] for row in out["matches"]], [905])

    def test_needs_a_filter(self):
        out = self.pr.history(RUNS)
        self.assertFalse(out["ok"])
        self.assertIn("never read from its first row", out["line"])

    def test_github_runs_shape(self):
        runs = [{"databaseId": 7, "headSha": "abc1234def", "createdAt": "2026-12-03T10:00:00Z", "status": "completed",
                 "conclusion": "failure", "workflowName": "ci", "headBranch": "main"},
                {"databaseId": 6, "headSha": "abc1234def", "createdAt": "2026-12-03T09:00:00Z", "status": "completed",
                 "conclusion": "success", "workflowName": "ci", "headBranch": "main"}]
        out = self.pr.history(runs, commit="abc1234def")
        self.assertEqual([(row["id"], row["state"]) for row in out["matches"]], [(6, "succeeded"), (7, "failed")])

    def test_cli_reads_a_saved_list(self):
        path = tmpdir() / "runs.json"
        path.write_text(json.dumps({"value": RUNS}), encoding="utf-8")
        out = js(PIPELINE_RUN, "history", "--runs", str(path), "--commit", "abc1234")
        self.assertEqual(out["count"], 3)
        self.assertTrue(out["line"].startswith("3 of 4 runs match commit abc1234"))

    def test_no_top_one_run_list_left(self):
        for rel in ("crav1-add-to-spec/references/branches.md", "crav1-merge-pr/references/pipeline-run.md",
                    "crav1-verify-build-against-spec/references/promotion.md"):
            self.assertNotIn("--top 1 ", read(rel), rel)
            self.assertIn("history", read(rel), rel)


# ---------- D. small script fixes ----------

WALK_PROGRESS = SK / "crav1-tighten-and-plan-ready-to-build/scripts/walk_progress.py"
TASKS_MD = """# Tasks

- [ ] T1 Add the orders note field (AC1)
- [ ] T2 Run the contoso migration (Runs live)
- [ ] T3 Show the note on the order page (AC2)
"""


class D1TasksFingerprint(unittest.TestCase):
    def setUp(self):
        self.root = spec_folder()
        (self.root / "plan.md").write_text("# Plan\n\n## Risks\n\n- none\n", encoding="utf-8")
        (self.root / "tasks.md").write_text(TASKS_MD, encoding="utf-8")
        out = js(WALK_PROGRESS, "record", "--root", str(self.root), "--step", "review-and-tighten-plan",
                 "--result", "done", "--when", "2026-12-03T10:00:00+00:00", "--yes")
        self.assertTrue(out.get("ok", True), out)

    def stamp(self) -> str:
        return js(WALK_PROGRESS, "version", "--root", str(self.root))["versions"]["tasks"]

    def test_ticks_and_live_yes_leave_the_fingerprint(self):
        before = (self.root / "walk-progress.md").read_text(encoding="utf-8")
        marked = TASKS_MD.replace("- [ ] T1", "- [x] T1").replace(
            "(Runs live)", "(Runs live) (live yes: person A, 2026-12-03)")
        (self.root / "tasks.md").write_text(marked, encoding="utf-8")
        out = js(WALK_PROGRESS, "tasks-stamp", "--root", str(self.root), "--yes")
        self.assertEqual(out["status"], "current")
        self.assertFalse(out["written"])
        self.assertEqual((self.root / "walk-progress.md").read_text(encoding="utf-8"), before)

    def test_real_change_moves_it_and_needs_yes(self):
        old = self.stamp()
        (self.root / "tasks.md").write_text(TASKS_MD.replace("Show the note", "Show the note and its author"),
                                            encoding="utf-8")
        new = self.stamp()
        self.assertNotEqual(old, new)
        out = js(WALK_PROGRESS, "tasks-stamp", "--root", str(self.root))
        self.assertTrue(out["needs_yes"])
        self.assertFalse(out["written"])
        out = js(WALK_PROGRESS, "tasks-stamp", "--root", str(self.root), "--yes")
        self.assertEqual(out["status"], "refreshed")
        self.assertTrue(out["written"])
        self.assertIn(f"Tasks version: {new}", (self.root / "walk-progress.md").read_text(encoding="utf-8"))

    def test_one_owner_function(self):
        wp = load(WALK_PROGRESS, "wp1219")
        self.assertIn("stamp_file(root / \"tasks.md\", \"tasks\")", WALK_PROGRESS.read_text(encoding="utf-8"))
        line = "- [x]  T2 Run the contoso migration (Runs live) (live yes: person A, 2026-12-03)"
        self.assertEqual(wp.normalize_text("tasks", line), "- [ ]  T2 Run the contoso migration (Runs live)")

    def test_tighten_plan_runs_it_when_it_finishes(self):
        self.assertIn("walk_progress.py tasks-stamp --root <spec-folder> --yes", read("crav1-tighten-plan/references/issues.md"))
        self.assertNotIn("tasks-stamp", read("crav1-tighten-plan/SKILL.md"))

    def test_no_progress_file_writes_nothing(self):
        folder = spec_folder()
        out = js(WALK_PROGRESS, "tasks-stamp", "--root", str(folder), "--yes")
        self.assertEqual(out["status"], "no-progress")
        self.assertFalse((folder / "walk-progress.md").exists())


class D2D3PrBody(unittest.TestCase):
    def setUp(self):
        self.pc = load(PR_COMMON, "pc1219d")
        self.root = tmpdir()
        (self.root / "tasks.md").write_text(
            "# Tasks\n\n- [ ] T1 Add the note (branch: feature/some-feature)\n- [ ] T2 Migrate (branch: feature/other)\n",
            encoding="utf-8")
        (self.root / "plan.md").write_text(
            "# Plan\n\n## Risks\n\n- T1 needs a feature flag.\n- T2 needs a backup.\n- Partner A API is slow.\n",
            encoding="utf-8")

    def test_body_has_only_this_branchs_risks_and_notes(self):
        out = js(PR_COMMON, "risks", "--root", str(self.root), "--branch", "feature/some-feature",
                 "--note", "Do not deploy to PROD before the contoso window.")
        self.assertEqual(out["lines"], ["T1 needs a feature flag.", "Do not deploy to PROD before the contoso window."])
        self.assertNotIn("other risk", out["section"])
        self.assertEqual(out["chat"], ["T2 needs a backup.", "Partner A API is slow."])
        self.assertIn("Not in the pull request body: 2 other risks", out["chat_line"])

    def test_fit_never_cuts_a_risk_line(self):
        long = "x" * 300
        body = ("Summary.\n\n### Tasks\n" + "".join(f"- T{n} Task {n}. {long}\n" for n in range(1, 15))
                + "\n### Risks / before merge\n- T5 must wait for partner A. " + long + "\n")
        out = self.pc.fit_body(body, 3000)
        risk = [line for line in out["body"].split("\n") if line.startswith("- T5 must wait")]
        self.assertEqual(len(risk), 1)
        self.assertTrue(risk[0].endswith(long))
        self.assertIn("task-names", out["trimmed"])

    def test_risk_bullets_are_not_task_lines(self):
        lines = ["### Tasks", "- T1 one", "### Risks / before merge", "- T1 needs a flag"]
        self.assertEqual(self.pc._task_lines(lines), [1])


class D4SafeDecode(unittest.TestCase):
    def setUp(self):
        self.pc = load(PR_COMMON, "pc1219e")

    def test_cp1252_ellipsis_and_bom(self):
        self.assertEqual(self.pc.decode_output("Waiting for review…".encode("cp1252")), "Waiting for review…")
        self.assertEqual(self.pc.decode_output("﻿{\"a\": 1}".encode("utf-8")), "{\"a\": 1}")
        self.assertEqual(self.pc.decode_output(b"\x81bad"), "�bad")
        self.assertEqual(self.pc.decode_output("already text"), "already text")

    def test_checks_from_a_cp1252_file(self):
        path = tmpdir() / "pr.json"
        view = {"status": "active", "isDraft": False, "title": "Orders notes … part 2", "reviewers": [], "policies": []}
        path.write_bytes(json.dumps(view, ensure_ascii=False).encode("cp1252"))
        proc = run(PR_COMMON, "checks", "--ref", "12", "--from-json", str(path))
        self.assertNotIn("Traceback", proc.stderr)
        json.loads(proc.stdout)


class D5TwoSpaces(unittest.TestCase):
    def test_parse_tasks_reads_two_spaces_after_the_checkbox(self):
        bm = load(SK / "crav1-tasks-ready-to-build/scripts/build_map.py", "bm1219")
        tasks = bm.parse_tasks("# Tasks\n\n- [ ]  T1 Add the note (branch: feature/some-feature)\n- [x]  T2 Show it\n- [ ] T3 One\n")
        self.assertEqual([(t["id"], t["done"]) for t in tasks], [(1, False), (2, True), (3, False)])
        self.assertEqual(tasks[0]["branch"], "feature/some-feature")

    def test_sibling_parsers_agree(self):
        line = "- [ ]  T7 Add the contoso export"
        an = load(APPROVAL, "an1219d")
        self.assertEqual(an._task_ids(line + "\n"), ["T7"])
        br = load(SK / "crav1-build-walk/scripts/branch_run.py", "br1219")
        self.assertTrue(br.TASK_LINE.match(line))
        tick = load(SK / "crav1-build-tasks/scripts/tick_only.py", "tick1219")
        self.assertTrue(tick.TASK.match(line))


class D6HoldsNameRealTasks(unittest.TestCase):
    def test_add_item_refuses_an_unknown_task(self):
        folder = gate_folder()
        before = (folder / "spec.md").read_text(encoding="utf-8")
        out = js(APPROVAL, "add-item", "--root", str(folder), "--person", "person A", "--what", "the export",
                 "--holds", "T4,T9", "--yes")
        self.assertEqual(out["code"], "unknown-task")
        self.assertEqual(out["message"], "T9 is not a task in tasks.md. A hold must name a real task: T4, T5.")
        self.assertEqual((folder / "spec.md").read_text(encoding="utf-8"), before)
        out = js(APPROVAL, "add-item", "--root", str(folder), "--person", "person A", "--what", "the export",
                 "--holds", "T5", "--yes")
        self.assertTrue(out["ok"])

    def test_no_tasks_yet(self):
        folder = spec_folder(GATE_SPEC)
        out = js(APPROVAL, "add-item", "--root", str(folder), "--person", "person A", "--what", "the export",
                 "--holds", "T1", "--yes")
        self.assertEqual(out["code"], "unknown-task")
        self.assertIn("plan first", out["message"])

    def test_existing_hold_on_a_missing_task_holds_nothing_and_is_reported(self):
        folder = gate_folder(GATE_SPEC.replace("Holds: T4", "Holds: T4, T9"))
        out = js(APPROVAL, str(folder))
        item = out["items"][0]
        self.assertEqual(item["unknown_tasks"], ["T9"])
        self.assertEqual(item["open_tasks"], ["T4"])
        self.assertEqual(len(out["problems"]), 1)
        self.assertIn("T9 is not a task in tasks.md", out["problems"][0])


UPDATE_KIT = SK / "crav1-update-kit/scripts/update_kit.py"


class D7AlwaysOnRule(unittest.TestCase):
    def setUp(self):
        self.uk = load(UPDATE_KIT, "uk1219")
        self.new = tmpdir()
        (self.new / ".cursor/rules").mkdir(parents=True)
        (self.new / ".cursor/rules/crav1.mdc").write_text(
            "---\ndescription: crav1 kit\nalwaysApply: true\n---\n\n# crav1 kit\n\nSpecs are the source of truth.\n",
            encoding="utf-8")

    def test_block_in_agents_md_keeps_the_projects_text(self):
        proj = tmpdir()
        (proj / "AGENTS.md").write_text("# contoso orders\n\nRun the tests first.\n", encoding="utf-8")
        self.assertEqual(self.uk.write_always_on(proj, self.new, {"cursor"}), "AGENTS.md")
        text = (proj / "AGENTS.md").read_text(encoding="utf-8")
        self.assertTrue(text.startswith("# contoso orders\n\nRun the tests first.\n\n<!-- crav1 always-on rule: start."))
        self.assertIn("# crav1 kit\n\nSpecs are the source of truth.\n<!-- crav1 always-on rule: end -->\n", text)
        self.assertNotIn("alwaysApply", text)
        # A new release replaces only the block.
        (self.new / ".cursor/rules/crav1.mdc").write_text("---\na: b\n---\n# crav1 kit\n\nNew rule.\n", encoding="utf-8")
        (proj / "AGENTS.md").write_text(text + "\nA later project line.\n", encoding="utf-8")
        self.uk.write_always_on(proj, self.new, {"cursor"})
        text = (proj / "AGENTS.md").read_text(encoding="utf-8")
        self.assertEqual(text.count("always-on rule: start"), 1)
        self.assertIn("New rule.", text)
        self.assertNotIn("Specs are the source of truth.", text)
        self.assertTrue(text.endswith("\nA later project line.\n"))
        self.assertIsNone(self.uk.write_always_on(proj, self.new, {"cursor"}))

    def test_grok_folder_gets_its_own_rule_file(self):
        proj = tmpdir()
        (proj / ".grok").mkdir()
        self.assertEqual(self.uk.write_always_on(proj, self.new, {"cursor"}), ".grok/rules/crav1.md")
        self.assertEqual((proj / ".grok/rules/crav1.md").read_text(encoding="utf-8"),
                         "# crav1 kit\n\nSpecs are the source of truth.\n")
        self.assertFalse((proj / "AGENTS.md").exists())

    def test_claude_only_install_writes_nothing(self):
        proj = tmpdir()
        self.assertIsNone(self.uk.write_always_on(proj, self.new, {"claude"}))
        self.assertFalse((proj / "AGENTS.md").exists())

    def test_commit_stages_agents_md_only_for_the_kits_own_change(self):
        proj = tmpdir()
        g(proj, "init")
        (proj / "AGENTS.md").write_text("# contoso orders\n", encoding="utf-8")
        g(proj, "add", ".")
        g(proj, "commit", "-m", "start")
        self.uk.write_always_on(proj, self.new, {"cursor"})
        self.assertTrue(self.uk.always_on_kit_owned(proj, "AGENTS.md"))
        (proj / "AGENTS.md").write_text((proj / "AGENTS.md").read_text(encoding="utf-8") + "hand edit\n", encoding="utf-8")
        self.assertFalse(self.uk.always_on_kit_owned(proj, "AGENTS.md"))

    def test_docs_name_it(self):
        self.assertIn("AGENTS.md", read("crav1-update-kit/references/overlay.md"))
        self.assertIn(".grok/rules/crav1.md", (DOCS / "install.md").read_text(encoding="utf-8"))


class Release(unittest.TestCase):
    def test_version_stamped(self):
        plugin = json.loads((ROOT / "plugins/crav1/.cursor-plugin/plugin.json").read_text(encoding="utf-8"))
        self.assertGreaterEqual(tuple(int(n) for n in plugin["version"].split(".")), (1, 219, 0))
        changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
        self.assertIn("\n## 1.219.0 (2026-12-03)\n", changelog)
        section = changelog.split("\n## 1.219.0 (2026-12-03)\n", 1)[1].split("\n## ", 1)[0]
        self.assertIn("test_kit_1219.py", section)
        for needle in ("Add these N lines to the spec?", "Skip it, with a reason", "never the first row",
                       "AGENTS.md", "fix/..."):
            self.assertIn(needle, section)
        self.assertNotIn("rebase", section.lower())

    def test_worktrees_ignored_and_not_tracked(self):
        ignore = (ROOT / ".gitignore").read_text(encoding="utf-8").splitlines()
        self.assertIn(".claude/worktrees/", ignore)
        tracked = subprocess.run(["git", "-C", str(ROOT), "ls-files", ".claude/worktrees"], capture_output=True,
                                 text=True, check=False).stdout.strip()
        self.assertEqual(tracked, "")

    def test_no_rebase_in_new_text(self):
        new = [DOCS / "reference/write-at-source.md", DOCS / "reference/gate-skip.md",
               SK / "crav1-fix-bug/references/root-cause.md", SPEC_LINES, GATE, ROOT_CAUSE]
        for path in new:
            text = path.read_text(encoding="utf-8").lower()
            self.assertNotIn("rebase", text, path)


if __name__ == "__main__":
    unittest.main()
