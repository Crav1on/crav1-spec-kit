"""Todos as script-owned JSONL in the project folder (2.0.0-alpha.26).

``todos.jsonl`` (team, committed, merged by union) and ``todos.local.jsonl`` (personal, gitignored) hold one JSON
object per change; the newest wins. ``todo convert`` turns the Markdown todo files of earlier versions into JSONL
once, and removes the Markdown only after the JSONL reads back the same.
"""

from __future__ import annotations

import json
import subprocess
import unittest
from pathlib import Path
from unittest import mock

from support import SPECS, VIEWS, remove, temp_dir

from crav1_2 import todos
from crav1_2.errors import EngineError
from crav1_2.paths import GITATTRIBUTES, PROJECT_DIR, TODOS_PERSONAL, TODOS_TEAM, VIEW_PAGES
from crav1_2.repo import init_repo
from test_add_show import run

SLUG = "feed-intake"


def git(root, *args) -> str:
    done = subprocess.run(["git", *args], cwd=root, capture_output=True, text=True, check=False)
    if done.returncode != 0:
        raise AssertionError(f"git {' '.join(args)}: {done.stderr}")
    return done.stdout


def md_line(data: dict) -> str:
    return f"- [ ] {data.get('text', 'x')} ({data['id']}) <!-- crav1-todo {json.dumps(data)} -->\n"


class TodoCase(unittest.TestCase):
    def setUp(self):
        self.root = temp_dir()
        self.addCleanup(lambda: remove(self.root))
        git(self.root, "init", "-q", "-b", "main")
        git(self.root, "config", "user.name", "person A")
        git(self.root, "config", "user.email", "person-a@example.com")
        git(self.root, "config", "commit.gpgsign", "false")
        init_repo(self.root)
        spec = self.root / SPECS / SLUG / "spec.md"
        spec.parent.mkdir(parents=True)
        spec.write_text("# Feed intake\n\n## Acceptance\n\n- [ ] AC1: the feed is read\n", encoding="utf-8")

    def todo(self, *words, payload=None) -> dict:
        return todos.todo_command(self.root, list(words), payload or {})

    def lines(self, rel: str) -> list[dict]:
        path = self.root / rel
        return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()] if path.is_file() else []


class RoundTrip(TodoCase):
    def test_add_close_move_round_trip_through_jsonl(self):
        team = self.todo("add", "team", payload={"text": "Check the feed window", "remind": "2026-12-30"})["todo"]
        mine = self.todo("add", payload={"text": "Read the partner B thread"})["todo"]
        work = self.todo("add", "team", payload={"text": "Add a retry for the feed", "spec": SLUG})["todo"]
        self.todo("close", team["id"], payload={"why": "the window is known"})
        self.todo("move", work["id"], "to-plan")
        self.todo("remind", mine["id"], "2027-01-04")
        rows = self.lines(TODOS_TEAM)
        self.assertEqual([(row["id"], row["op"]) for row in rows],
                         [(team["id"], "add"), (work["id"], "add"), (team["id"], "close"), (work["id"], "move")])
        self.assertEqual(rows[2]["why"], "the window is known")
        self.assertEqual((rows[3]["to"], rows[3]["spec"]), ("plan", SLUG))
        self.assertEqual([row["op"] for row in self.lines(TODOS_PERSONAL)], ["add", "remind"])
        for rel in (TODOS_TEAM, TODOS_PERSONAL):
            text = (self.root / rel).read_text(encoding="utf-8")
            self.assertTrue(text.endswith("\n") and "<!--" not in text and "# " not in text, rel)
        # The same records the Markdown mark carried: id, op, at and the change's own fields.
        self.assertEqual(set(rows[0]), {"id", "op", "at", "text", "remind"})
        listed = {row["id"]: row for row in self.todo("list")["todos"]}
        self.assertEqual(listed[team["id"]]["status"], "closed")
        self.assertEqual((listed[work["id"]]["status"], listed[work["id"]]["to"]), ("moved", "plan"))
        self.assertEqual((listed[mine["id"]]["status"], listed[mine["id"]]["remind"]), ("open", "2027-01-04"))
        self.assertEqual(listed[mine["id"]]["scope"], "personal")
        # The newest line wins: a reopen after the close.
        self.todo("reopen", team["id"])
        self.assertEqual({row["id"]: row for row in self.todo("list")["todos"]}[team["id"]]["status"], "open")
        self.assertFalse((self.root / ".crav1").exists())

    def test_views_hold_no_todos_md(self):
        self.todo("add", "team", payload={"text": "Check the feed window"})
        out = run(self.root, "view")
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertNotIn("todos.md", VIEW_PAGES)
        self.assertFalse((self.root / VIEWS / "todos.md").exists())
        self.assertNotIn(f"{VIEWS}/todos.md", json.loads(out.stdout)["wrote"])
        self.assertTrue(any(path.name == "ready.md" for path in (self.root / VIEWS).iterdir()))


class UnionMerge(TodoCase):
    def test_union_merge_of_two_branches_keeps_both_sides(self):
        self.assertEqual((self.root / PROJECT_DIR / ".gitattributes").read_bytes(), GITATTRIBUTES)
        base = self.todo("add", "team", payload={"text": "Check the feed window"})["todo"]
        git(self.root, "add", "-A")
        git(self.root, "commit", "-q", "-m", "base")
        git(self.root, "switch", "-q", "-c", "side-a")
        a = self.todo("add", "team", payload={"text": "Ask about the header row"})["todo"]
        self.todo("close", base["id"], payload={"why": "known"})
        git(self.root, "commit", "-q", "-am", "side a")
        git(self.root, "switch", "-q", "main")
        git(self.root, "switch", "-q", "-c", "side-b")
        b = self.todo("add", "team", payload={"text": "Ask about the footer row"})["todo"]
        git(self.root, "commit", "-q", "-am", "side b")
        git(self.root, "switch", "-q", "side-a")
        git(self.root, "merge", "-q", "--no-edit", "side-b")
        text = (self.root / TODOS_TEAM).read_text(encoding="utf-8")
        self.assertNotIn("<<<<<<<", text)
        listed = {row["id"]: row for row in self.todo("list")["todos"]}
        self.assertEqual(set(listed), {base["id"], a["id"], b["id"]})
        self.assertEqual(listed[base["id"]]["status"], "closed")
        self.assertEqual(len(text.splitlines()), 4)

    def test_an_older_gitattributes_gets_the_todo_line(self):
        attributes = self.root / PROJECT_DIR / ".gitattributes"
        attributes.write_bytes(b"events.jsonl merge=union\n")
        self.todo("add", "team", payload={"text": "Check the feed window"})
        self.assertEqual(attributes.read_bytes(), b"events.jsonl merge=union\ntodos.jsonl merge=union\n")


class Convert(TodoCase):
    def markdown(self) -> tuple[str, str]:
        add = {"id": "td-abc234", "op": "add", "at": "2026-11-25T10:00:00+01:00", "text": "Ask about the feed header",
               "spec": SLUG}
        close = {"id": "td-abc234", "op": "close", "at": "2026-11-26T10:00:00+01:00", "why": "answered"}
        other = {"id": "td-def567", "op": "add", "at": "2026-11-25T11:00:00+01:00", "text": "Check the window",
                 "remind": "2026-12-01"}
        mine = {"id": "td-ghk892", "op": "add", "at": "2026-11-25T12:00:00+01:00", "text": "Read the feed notes"}
        team = "# Team todos\n\nIntro text.\n\n" + md_line(add) + md_line(other) + md_line(close)
        personal = "# Personal todos\n\n" + md_line(mine)
        (self.root / ".crav1").mkdir()
        (self.root / ".crav1" / "todos.md").write_text(team, encoding="utf-8")
        (self.root / ".crav1" / "todos.local.md").write_text(personal, encoding="utf-8")
        return team, personal

    def test_convert_removes_markdown_only_after_identical_readback(self):
        self.markdown()
        # Not read before the conversion: no old-path reader.
        self.assertEqual(self.todo("list")["todos"], [])
        before = {path: path.read_bytes() for path in self.root.rglob("*") if path.is_file() and ".git" not in path.parts}
        preview = self.todo("convert")
        self.assertFalse(preview["wrote"])
        self.assertIn("2 in .crav1/todos.md, 1 in .crav1/todos.local.md", preview["text"])
        self.assertIn("todo convert", preview["ending"])
        after = {path: path.read_bytes() for path in self.root.rglob("*") if path.is_file() and ".git" not in path.parts}
        self.assertEqual(after, before)
        markdown = todos.fold(todos.read_markdown_records(self.root))
        commits = git(self.root, "rev-list", "--all", "--count")
        done = self.todo("convert", "yes")
        self.assertEqual(done["converted"], 4)
        self.assertFalse((self.root / ".crav1" / "todos.md").exists())
        self.assertFalse((self.root / ".crav1" / "todos.local.md").exists())
        self.assertEqual(todos.fold(todos.read_records(self.root)), markdown)
        self.assertEqual([row["op"] for row in self.lines(TODOS_TEAM)], ["add", "add", "close"])
        self.assertEqual([row["id"] for row in self.lines(TODOS_PERSONAL)], ["td-ghk892"])
        listed = {row["id"]: row for row in self.todo("list")["todos"]}
        self.assertEqual((listed["td-abc234"]["status"], listed["td-abc234"]["why"]), ("closed", "answered"))
        # It never commits, and a second run finds nothing to do.
        self.assertEqual(git(self.root, "rev-list", "--all", "--count"), commits)
        again = self.todo("convert", "yes")
        self.assertEqual(again["converted"], 0)
        self.assertIn("Nothing to convert", again["text"])

    def test_todo_conversion_failed_readback_leaves_no_partial_write(self):
        """2.0.0-alpha.48 (3.18): the staged files fold differently, so nothing is written and nothing is left."""
        self.markdown()
        before = {path: path.read_bytes() for path in self.root.rglob("*") if path.is_file() and ".git" not in path.parts}
        real = todos._differences
        calls = []

        def second_differs(want, got):
            calls.append(1)
            return real(want, got) if len(calls) == 1 else ["td-abc234 differs in why"]

        with mock.patch.object(todos, "_differences", second_differs), self.assertRaises(EngineError) as caught:
            self.todo("convert", "yes")
        self.assertEqual(len(calls), 2)
        self.assertIn("did not read back the same", caught.exception.message)
        self.assertIn("nothing was written", caught.exception.message)
        after = {path: path.read_bytes() for path in self.root.rglob("*") if path.is_file() and ".git" not in path.parts}
        self.assertEqual(after, before)
        self.assertFalse((self.root / TODOS_TEAM).exists())
        self.assertEqual(list((self.root / PROJECT_DIR).glob(".*.staged")), [])

    def test_todo_conversion_moves_staged_files_into_place(self):
        """2.0.0-alpha.48 (3.18): the full new files are staged beside the targets, then moved in with os.replace."""
        self.markdown()
        self.todo("add", "team", payload={"text": "Already here"})
        kept = (self.root / TODOS_TEAM).read_bytes()
        import os  # noqa: PLC0415

        real = os.replace
        moves = []

        def watched(src, dst):
            moves.append((Path(src).name, Path(dst)))
            return real(src, dst)

        with mock.patch("crav1_2.paths.os.replace", watched):
            done = self.todo("convert", "yes")
        self.assertEqual(done["converted"], 4)
        targets = {self.root / TODOS_TEAM, self.root / TODOS_PERSONAL}
        self.assertEqual({dst for _src, dst in moves if dst in targets}, targets)
        for src, dst in moves:
            if dst in targets:
                self.assertTrue(src.startswith(f".{dst.name}.") and src.endswith(".staged"), src)
        # The lines already there come first and are kept byte for byte; no staged file is left.
        self.assertTrue((self.root / TODOS_TEAM).read_bytes().startswith(kept))
        self.assertEqual(list((self.root / PROJECT_DIR).glob(".*.staged")), [])
        self.assertFalse((self.root / ".crav1" / "todos.md").exists())

    def test_convert_mismatch_changes_nothing(self):
        self.markdown()
        before = {path: path.read_bytes() for path in self.root.rglob("*") if path.is_file() and ".git" not in path.parts}
        real = todos.jsonl_line

        def drop_close(record: dict) -> str:
            # A converter that loses a field: the folded forms differ, so nothing may change.
            return real({key: value for key, value in record.items() if key != "why"})

        with mock.patch.object(todos, "jsonl_line", drop_close), self.assertRaises(EngineError) as caught:
            self.todo("convert", "yes")
        message = caught.exception.message
        self.assertTrue(message.startswith("Refused: the JSONL would not read the same"), message)
        self.assertIn("td-abc234 differs in why", message)
        after = {path: path.read_bytes() for path in self.root.rglob("*") if path.is_file() and ".git" not in path.parts}
        self.assertEqual(after, before)
        self.assertFalse((self.root / TODOS_TEAM).exists())


if __name__ == "__main__":
    unittest.main()
