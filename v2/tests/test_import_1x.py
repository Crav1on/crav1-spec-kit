"""`import-1x`: the one-time import of the four kinds of 1.x record file."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import unittest
from pathlib import Path

import support  # noqa: F401  puts v2/ on sys.path before crav1_2 imports
from crav1_2.paths import PROJECT_DIR
from test_cli import run

from support import SPECS, VIEWS, temp_dir

SPEC = "# Feed intake\n\n## Problem\n\nThe feed arrives late.\n"
TASKS = "# Tasks\n\n- [x] T1: Write the runbook\n- [ ] T2: Read the feed (after: T1)\n- [ ] T3: Alert on a late feed (after: T2)\n"
PROGRESS = f"""# Build progress

Walk: build-walk
Slice: {SPECS}/feed-intake/
Branch: feat/feed-intake
Owner: self
Tasks: Write the runbook (T1), Read the feed (T2)
Cut from: main

- Step: build T2
  Done: 2026-11-26T10:00:00+01:00
  Result: done

- Step: verify
  Done: 2026-11-26T10:10:00+01:00
  Result: done

- Step: open-pr
  Done: 2026-11-26T10:30:00+01:00
  Result: done (PR 87)

- Step: merge-pr
  Done: 2026-11-27T09:00:00+01:00
  Result: merged (PR 87)
"""
WALK = """# Walk progress

Walk: tighten-and-plan-ready-to-build

- Step: tighten-spec
  Done: 2026-11-20T10:00:00+01:00
  Result: done
  Spec version: 0123456789ab

- Step: resolve-open-questions
  Done: 2026-11-21T10:00:00+01:00
  Result: done
  Spec version: 0123456789ab
  Kept questions: 0123456789ab
  Question: 0123456789ab 0123456789ac Which feed format comes first?
"""
CLAIMS = "# Claims\n\nIn progress: feat/feed-alerts, T3, person A, since 2026-11-28T09:00:00+01:00\n"


def todo_line(scope_text: str, data: dict) -> str:
    return f"- [ ] {scope_text} <!-- crav1-todo {json.dumps(data)} -->\n"


@unittest.skipUnless(shutil.which("git"), "the import commits through git")
class Import1x(unittest.TestCase):
    def setUp(self):
        self.root = temp_dir()
        self.addCleanup(lambda: shutil.rmtree(self.root, ignore_errors=True))
        self.git("init", "-q", "-b", "main")
        self.git("config", "user.name", "person A")
        self.git("config", "user.email", "person-a@example.invalid")
        self.assertEqual(run(self.root, "init").returncode, 0)
        spec = self.root / SPECS / "feed-intake"
        self.write(spec / "spec.md", SPEC)
        self.write(spec / "tasks.md", TASKS)
        self.write(spec / "build-progress" / "feat--feed-intake.md", PROGRESS)
        self.write(spec / "walk-progress.md", WALK)
        self.write(spec / "claims.md", CLAIMS)
        team = todo_line("Ask about the feed header", {
            "id": "td-abc234", "op": "add", "at": "2026-11-25T10:00:00+01:00", "text": "Ask about the feed header",
            "spec": "feed-intake"})
        closed = todo_line("closed", {"id": "td-abc234", "op": "close", "at": "2026-11-26T10:00:00+01:00",
                                      "why": "asked"})
        mine = todo_line("Read the feed notes", {
            "id": "td-def567", "op": "add", "at": "2026-11-25T10:00:00+01:00", "text": "Read the feed notes",
            "remind": "2026-12-12"})
        self.team_todos = "# Team todos\n\n" + team + closed
        self.personal_todos = "# Personal todos\n\n" + mine
        self.write(self.root / ".crav1" / "todos.md", self.team_todos)
        self.write(self.root / ".crav1" / "todos.local.md", self.personal_todos)
        self.write(self.root / ".crav1" / ".gitignore", "todos.local.md\n")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "1.x state")
        self.git("commit", "-q", "--allow-empty", "-m", "Merge pull request #87 from sample-org/feat/feed-intake")
        self.git("add", "-A")

    def git(self, *args, env: dict | None = None) -> str:
        full = {**os.environ, **env} if env else None
        out = subprocess.run(["git", *args], cwd=self.root, capture_output=True, text=True, check=True, env=full)
        return out.stdout

    @staticmethod
    def write(path: Path, text: str) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def events(self, name="events.jsonl") -> list[dict]:
        path = self.root / PROJECT_DIR /name
        if not path.exists():
            return []
        return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]

    def test_preview_changes_nothing(self):
        before = support.snapshot(self.root)
        out = run(self.root, "import-1x")
        self.assertEqual(out.returncode, 0, out.stderr)
        text = json.loads(out.stdout)["text"]
        self.assertIn("(Recommended)", text)
        self.assertIn("python -m crav1_2 import-1x yes", text)
        after = support.snapshot(self.root)
        after.pop(f"{PROJECT_DIR}/engine.json", None)
        before.pop(f"{PROJECT_DIR}/engine.json", None)
        self.assertEqual(before, after)

    def test_import_writes_events_removes_files_in_one_commit_and_is_idempotent(self):
        head = self.git("rev-parse", "HEAD").strip()
        out = run(self.root, "import-1x", "yes")
        self.assertEqual(out.returncode, 0, out.stderr)
        result = json.loads(out.stdout)
        events = self.events()
        kinds = [event["type"] for event in events]
        for kind in ("slice.created", "task.created", "task.ticked", "branch.created", "pr.opened", "pr.merged",
                     "verify.recorded", "question.opened", "claim.taken"):
            self.assertIn(kind, kinds)
        # No todo.* event is written (2.0.0-alpha.26); since 2.0.0-alpha.43 the move converts the Markdown todos
        # into the JSONL files instead, and removes them.
        self.assertFalse([kind for kind in kinds if kind.startswith("todo.")])
        self.assertEqual(kinds.count("task.created"), 3)
        merged = next(event for event in events if event["type"] == "pr.merged")
        self.assertEqual(merged["data"]["seen"], "git")
        question = next(event for event in events if event["type"] == "question.opened")
        self.assertEqual(question["data"]["text"], "Which feed format comes first?")
        claim = next(event for event in events if event["type"] == "claim.taken")
        self.assertEqual((claim["data"]["owner"], claim["data"]["until"]), ("person A", "2026-11-29T00:00:00Z"))
        self.assertFalse(any(event["type"].startswith("todo.") for event in self.events("events.local.jsonl")))
        self.assertFalse((self.root / ".crav1" / "todos.md").exists())
        self.assertFalse((self.root / ".crav1" / "todos.local.md").exists())
        self.assertIn("td-abc234", (self.root / PROJECT_DIR / "todos.jsonl").read_text(encoding="utf-8"))
        self.assertIn("td-def567", (self.root / PROJECT_DIR / "todos.local.jsonl").read_text(encoding="utf-8"))
        # The record files are gone, and one commit holds the removal and the events.
        for rel in (f"{SPECS}/feed-intake/build-progress/feat--feed-intake.md", f"{SPECS}/feed-intake/walk-progress.md",
                    f"{SPECS}/feed-intake/claims.md"):
            self.assertFalse((self.root / rel).exists(), rel)
        # 2.0.0-alpha.15: a record commit after it names the import commit (commit.created) and holds only the log.
        self.assertEqual(self.git("rev-list", "--count", f"{head}..HEAD").strip(), "2")
        self.assertEqual(self.git("show", "--name-only", "--format=", "HEAD").split(), [f"{PROJECT_DIR}/events.jsonl"])
        self.assertEqual(self.events()[-1]["type"], "commit.created")
        self.assertEqual(self.events()[-1]["data"]["commit"], self.git("rev-parse", "HEAD~1").strip()[:12])
        changed = self.git("show", "--name-status", "--format=", "HEAD~1")
        self.assertIn(f"D\t{SPECS}/feed-intake/claims.md", changed)
        self.assertIn("D\t.crav1/todos.md", changed)
        self.assertIn(f"{PROJECT_DIR}/todos.jsonl", changed)
        self.assertNotIn("todos.local", changed)
        self.assertIn(f"{PROJECT_DIR}/events.jsonl", changed)
        self.assertNotIn("events.local.jsonl", changed)
        self.assertNotIn(f"{VIEWS}/ready.md", changed)
        self.assertTrue(result["commit"])
        # No transition views under the old names; tasks.md is now a generated view.
        self.assertFalse((self.root / SPECS / "feed-intake" / "build-progress").exists())
        tasks = (self.root / SPECS / "feed-intake" / "tasks.md").read_text(encoding="utf-8")
        self.assertTrue(tasks.startswith(f"<!-- generated from {PROJECT_DIR}/events.jsonl"))
        self.assertIn("- [x] T2 Read the feed", tasks)
        status = (self.root / SPECS / "feed-intake" / "status.md").read_text(encoding="utf-8")
        self.assertIn("merged", status)
        self.assertIn("Which feed format comes first?", status)
        # There is no todos view any more, and the log holds no todo.
        self.assertFalse((self.root / VIEWS / "todos.md").exists())
        state = json.loads(run(self.root, "show-state").stdout)
        self.assertEqual(state["todos"], {})
        # The todos are in the JSONL files now, folded the same.
        listed = json.loads(run(self.root, "todo", "list").stdout)["text"]
        self.assertIn("Read the feed notes", listed)
        # A second run finds nothing to do.
        count = len(self.events())
        again = run(self.root, "import-1x", "yes")
        self.assertEqual(again.returncode, 0, again.stderr)
        self.assertIn("Nothing to import", json.loads(again.stdout)["text"])
        self.assertEqual(len(self.events()), count)
        self.assertEqual(self.git("rev-list", "--count", f"{head}..HEAD").strip(), "2")

    def test_merge_commit_time_in_utc_with_z_is_read(self):
        # Git prints a UTC committer time with a trailing Z, whatever the local time zone.
        # Python 3.10 cannot parse that Z, so the merge used to be missed there.
        utc = "2026-11-27T09:00:00Z"
        self.git("commit", "-q", "--amend", "--allow-empty", "--no-edit",
                 env={"GIT_COMMITTER_DATE": utc, "GIT_AUTHOR_DATE": utc})
        shown = self.git("log", "-1", "--format=%cI").strip()
        if shown != utc:
            self.skipTest(f"this git prints a UTC time as {shown}, not with Z")
        out = run(self.root, "import-1x", "yes")
        self.assertEqual(out.returncode, 0, out.stderr)
        merged = [event for event in self.events() if event["type"] == "pr.merged"]
        self.assertEqual(len(merged), 1)
        self.assertEqual(merged[0]["data"]["seen"], "git")
        self.assertEqual(merged[0]["data"]["on"], utc)
        # HEAD is the record commit, HEAD~1 the import, HEAD~2 the fixture's merge commit.
        self.assertEqual(merged[0]["data"]["commit"], self.git("rev-parse", "HEAD~2").strip())


if __name__ == "__main__":
    unittest.main()
