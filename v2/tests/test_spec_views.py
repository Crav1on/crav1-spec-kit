"""Per-spec generated views: tasks.md, verify.md, status.md, and the intent-only spec fingerprint."""

from __future__ import annotations

import json
import shutil
import subprocess
import unittest

import support  # noqa: F401  puts v2/ on sys.path before crav1_2 imports
from crav1_2 import generated as gen
from crav1_2.paths import PROJECT_DIR
from crav1_2.spec_views import intent_text, spec_fingerprint
from test_cli import run

from support import temp_dir

SPEC = """# Feed intake

## Problem

The feed arrives late and nobody sees it.

## Goals

- Read the feed every hour.

## Acceptance checks

### AC1: The feed is read
Given a feed file
When the hour turns
Then the feed is read

## Constraints

- Runs inside the current host.

Status: [status.md](status.md) (generated: branches, pull requests, open questions, approvals, claims)
"""


def body(out) -> dict:
    return json.loads(out.stdout)


class FixtureRepo(unittest.TestCase):
    """A repo with a log: one slice, three tasks, a branch, a pull request, a question, an approval, a claim."""

    def setUp(self):
        self.root = temp_dir()
        self.addCleanup(lambda: shutil.rmtree(self.root, ignore_errors=True))
        if shutil.which("git"):
            subprocess.run(["git", "init", "-q"], cwd=self.root, check=True)
            subprocess.run(["git", "config", "user.name", "person A"], cwd=self.root, check=True)
        self.assertEqual(run(self.root, "init").returncode, 0)
        spec_dir = self.root / "docs" / "specs" / "feed-intake"
        spec_dir.mkdir(parents=True)
        (spec_dir / "spec.md").write_text(SPEC, encoding="utf-8")
        self.slice = self.add("slice.created", "--slug", "feed-intake", "--label", "Feed intake", "--by", "engine")
        self.t1 = self.add("task.created", "--slice", self.slice, "--label", "Write the runbook", "--by", "engine")
        self.t2 = self.add("task.created", "--slice", self.slice, "--label", "Read the feed", "--after-tasks", self.t1,
                           "--by", "engine")
        self.t3 = self.add("task.created", "--slice", self.slice, "--label", "Alert on a late feed",
                           "--after-tasks", self.t2, "--by", "engine")
        self.branch = self.add("branch.created", "--name", "feat/feed-intake", "--base", "main", "--slice", self.slice,
                               "--tasks", f"{self.t1},{self.t2}", "--by", "walk")
        self.question = self.add("question.opened", "--slice", self.slice, "--text", "Which feed format comes first?",
                                 "--by", "engine")

    def add(self, kind, *args):
        out = run(self.root, "append", kind, *args)
        self.assertEqual(out.returncode, 0, out.stderr)
        return body(out).get("item")

    def view(self):
        out = run(self.root, "view")
        self.assertEqual(out.returncode, 0, out.stderr)
        return body(out)

    def read(self, rel):
        return (self.root / rel).read_text(encoding="utf-8")


class SpecViews(FixtureRepo):
    def test_view_writes_three_spec_views_with_the_header(self):
        result = self.view()
        for name in ("tasks.md", "verify.md", "status.md"):
            rel = f"docs/specs/feed-intake/{name}"
            self.assertIn(rel, result["wrote"])
            text = self.read(rel)
            self.assertEqual(text.splitlines()[0], gen.HEADER)
            self.assertEqual(
                gen.HEADER,
                f"<!-- generated from {PROJECT_DIR}/events.jsonl, edits are picked up. Rebuild: python -m crav1_2 view -->",
            )
        tasks = self.read("docs/specs/feed-intake/tasks.md")
        self.assertIn(f"- [ ] T1 Write the runbook <!-- {self.t1} -->", tasks)
        self.assertIn("| T2 | T1 | feat/feed-intake |", tasks)
        self.assertIn("| T3 | T2 | (no branch) |", tasks)
        status = self.read("docs/specs/feed-intake/status.md")
        self.assertIn("| feat/feed-intake | T1, T2 | none | no pull request yet |", status)
        self.assertIn("Which feed format comes first?", status)

    def test_running_view_twice_changes_nothing(self):
        self.view()
        before = {path: path.read_bytes() for path in self.root.rglob("*.md")}
        second = self.view()
        self.assertEqual([rel for rel in second["wrote"]], [])
        self.assertEqual(before, {path: path.read_bytes() for path in self.root.rglob("*.md")})

    def test_status_shows_merge_answer_approval_and_claim(self):
        pr = self.add("pr.opened", "--number", "87", "--branch", self.branch, "--into", "main", "--by", "walk")
        self.add("pr.merged", "--pr", pr, "--commit", "abc1234", "--on", "2026-12-08T10:00:00Z", "--seen", "git",
                 "--by", "chain")
        self.add("pr.merged", "--pr", pr, "--commit", "abc1234", "--on", "2026-12-08T10:00:00Z", "--seen", "host",
                 "--by", "chain")
        self.add("question.answered", "--question", self.question, "--answer", "The daily file first.", "--by", "hand")
        self.add("approval.requested", "--role", "product owner", "--holds", self.t3, "--slice", self.slice,
                 "--by", "engine")
        self.add("claim.taken", "--branch", self.branch, "--tasks", self.t2, "--owner", "person A",
                 "--until", "2026-12-10T12:00:00Z", "--by", "walk")
        self.view()
        status = self.read("docs/specs/feed-intake/status.md")
        self.assertIn("| 87 into main | merged 2026-12-08 (seen in git, confirmed by the pull request host) |", status)
        self.assertIn("  - Answer: The daily file first.", status)
        self.assertIn("product owner: waiting · holds T3", status)
        self.assertIn("feat/feed-intake: T2 · person A · until 2026-12-10T12:00:00Z", status)

    def test_verify_view_shows_results(self):
        self.add("verify.recorded", "--task", self.t1, "--result", "verified", "--how", "ran the runbook", "--by", "walk")
        self.view()
        verify = self.read("docs/specs/feed-intake/verify.md")
        self.assertIn("| T1 Write the runbook | verified | ran the runbook |", verify)
        self.assertIn("| T2 Read the feed | not yet |", verify)

    def test_rename_moves_the_label_in_every_view(self):
        self.add("item.renamed", "--item", self.t1, "--label", "Write the feed runbook", "--by", "engine")
        self.view()
        self.assertIn("T1 Write the feed runbook", self.read("docs/specs/feed-intake/tasks.md"))

    def test_spec_fingerprint_ignores_tick_merge_and_claim(self):
        spec = self.root / "docs" / "specs" / "feed-intake" / "spec.md"
        self.view()
        before_bytes = spec.read_bytes()
        before = spec_fingerprint(spec.read_text(encoding="utf-8"))
        pr = self.add("pr.opened", "--number", "87", "--branch", self.branch, "--into", "main", "--by", "walk")
        self.add("task.ticked", "--task", self.t1, "--by", "walk")
        self.add("pr.merged", "--pr", pr, "--commit", "abc1234", "--on", "2026-12-08T10:00:00Z", "--seen", "git",
                 "--by", "chain")
        self.add("claim.taken", "--branch", self.branch, "--tasks", self.t2, "--owner", "person A",
                 "--until", "2026-12-10T12:00:00Z", "--by", "walk")
        self.view()
        self.assertEqual(spec.read_bytes(), before_bytes)
        self.assertEqual(spec_fingerprint(spec.read_text(encoding="utf-8")), before)

    def test_authored_tasks_md_is_kept(self):
        tasks = self.root / "docs" / "specs" / "feed-intake" / "tasks.md"
        tasks.write_text("# Tasks\n\n- [ ] T1 Write the runbook\n", encoding="utf-8")
        result = self.view()
        self.assertIn("docs/specs/feed-intake/tasks.md", result["kept_authored"])
        self.assertEqual(tasks.read_text(encoding="utf-8"), "# Tasks\n\n- [ ] T1 Write the runbook\n")


class Fingerprint(unittest.TestCase):
    def test_state_lines_and_sections_do_not_count(self):
        with_state = SPEC.replace(
            "## Constraints",
            "Branches: feat/feed-intake (merged)\nMatch Branch: feat/feed-intake\n\n## Constraints",
        ) + "\n## Open questions\n\n- Which feed format?\n\n## Approval needed\n\n- Go-live\n  Approved: person A\n"
        self.assertEqual(spec_fingerprint(with_state), spec_fingerprint(SPEC))
        self.assertNotIn("Match Branch", intent_text(with_state))

    def test_intent_change_moves_it(self):
        self.assertNotEqual(spec_fingerprint(SPEC.replace("every hour", "every day")), spec_fingerprint(SPEC))


if __name__ == "__main__":
    unittest.main()
