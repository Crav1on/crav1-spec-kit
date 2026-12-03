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


if __name__ == "__main__":
    unittest.main()
