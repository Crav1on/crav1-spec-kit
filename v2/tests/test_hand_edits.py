"""Hand edits in generated views (Q7): clear edits recorded by hand with an undo notice, unclear ones on one card."""

from __future__ import annotations

import re
import unittest

import support  # noqa: F401  puts v2/ on sys.path before crav1_2 imports
from crav1_2.paths import PROJECT_DIR
from test_cli import run
from test_spec_views import FEED, FixtureRepo, body
from test_append import lines

from support import VIEWS

TASKS = f"{FEED}/tasks.md"


class HandEdits(FixtureRepo):
    def setUp(self):
        super().setUp()
        self.view()
        self.path = self.root / TASKS

    def edit(self, old: str, new: str) -> None:
        text = self.path.read_text(encoding="utf-8")
        self.assertIn(old, text)
        self.path.write_text(text.replace(old, new), encoding="utf-8")

    def log_bytes(self) -> bytes:
        return (self.root / PROJECT_DIR /"events.jsonl").read_bytes()

    def test_hand_tick_is_recorded_with_an_undo_notice(self):
        self.edit(f"- [ ] T1 Write the runbook <!-- {self.t1} -->", f"- [x] T1 Write the runbook <!-- {self.t1} -->")
        out = run(self.root, "show-state")
        self.assertEqual(out.returncode, 0, out.stderr)
        payload = body(out)
        notice = payload["hand_edits"]
        self.assertEqual(len(notice.splitlines()), 1)
        self.assertIn(f"Recorded your edit in `{TASKS}`: T1 Write the runbook ticked (by hand).", notice)
        undo = re.search(r"python -m crav1_2 undo (\w+)", notice).group(1)
        last = lines(self.root)[-1]
        self.assertEqual((last["type"], last["by"], last["id"]), ("task.ticked", "hand", undo))
        # A second command finds nothing new to record.
        again = body(run(self.root, "show-state"))
        self.assertNotIn("hand_edits", again)
        self.assertEqual(lines(self.root)[-1]["id"], undo)
        before = self.log_bytes()
        out = run(self.root, "undo", undo)
        self.assertEqual(out.returncode, 0, out.stderr)
        after = self.log_bytes()
        self.assertTrue(after.startswith(before), "undo appends; it never rewrites the log")
        last = lines(self.root)[-1]
        self.assertEqual((last["type"], last["by"], last["data"]["task"]), ("task.unticked", "hand", self.t1))
        self.assertIn(f"- [ ] T1 Write the runbook <!-- {self.t1} -->", self.read(TASKS))

    def test_label_change_is_item_renamed(self):
        self.edit("T2 Read the feed <!--", "T2 Read the hourly feed <!--")
        payload = body(run(self.root, "show-state"))
        self.assertIn('renamed to "Read the hourly feed"', payload["hand_edits"])
        last = lines(self.root)[-1]
        self.assertEqual(last["type"], "item.renamed")
        self.assertEqual(last["data"], {"item": self.t2, "label": "Read the hourly feed"})
        undo = re.search(r"python -m crav1_2 undo (\w+)", payload["hand_edits"]).group(1)
        run(self.root, "undo", undo)
        self.assertEqual(lines(self.root)[-1]["data"], {"item": self.t2, "label": "Read the feed"})

    def test_a_log_change_is_not_a_hand_edit(self):
        self.path.write_text(self.path.read_text(encoding="utf-8"), encoding="utf-8")
        self.add("task.ticked", "--task", self.t2, "--by", "walk")
        count = len(lines(self.root))
        payload = body(run(self.root, "show-state"))
        self.assertNotIn("hand_edits", payload)
        self.assertEqual(len(lines(self.root)), count)

    def test_deleted_line_raises_one_card_and_keeps_the_file(self):
        self.edit(f"- [ ] T2 Read the feed <!-- {self.t2} -->\n", "")
        edited = self.read(TASKS)
        count = len(lines(self.root))
        payload = body(run(self.root, "show-state"))
        text = payload["hand_edits"]
        self.assertEqual(text.count("What should happen to them?"), 1)
        self.assertIn("deleted line", text)
        self.assertIn("(Recommended)", text)
        self.assertIn("python -m crav1_2 hand-edits record", text)
        self.assertIn("python -m crav1_2 hand-edits undo", text)
        self.assertEqual(len(lines(self.root)), count, "an unclear edit writes nothing until the card is answered")
        self.assertEqual(self.read(TASKS), edited)
        out = run(self.root, "hand-edits", "record")
        self.assertEqual(out.returncode, 0, out.stderr)
        last = lines(self.root)[-1]
        self.assertEqual((last["type"], last["by"], last["data"]["task"]), ("task.removed", "hand", self.t2))
        self.assertNotIn(self.t2, self.read(TASKS))

    def test_card_undo_puts_the_file_back(self):
        self.edit(f"- [ ] T2 Read the feed <!-- {self.t2} -->\n", "")
        count = len(lines(self.root))
        out = run(self.root, "hand-edits", "undo")
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertEqual(len(lines(self.root)), count)
        self.assertIn(f"- [ ] T2 Read the feed <!-- {self.t2} -->", self.read(TASKS))

    def test_new_line_without_id_is_unclear_and_record_creates_the_task(self):
        self.edit(f"<!-- {self.t3} -->\n", f"<!-- {self.t3} -->\n- [ ] Write the release note\n")
        payload = body(run(self.root, "show-state"))
        self.assertIn("new line without an id", payload["hand_edits"])
        run(self.root, "hand-edits", "record")
        created = [line for line in lines(self.root) if line["type"] == "task.created"]
        self.assertEqual(created[-1]["data"]["label"], "Write the release note")
        self.assertEqual(created[-1]["by"], "hand")
        self.assertIn("T4 Write the release note", self.read(TASKS))

    def test_moved_lines_are_unclear(self):
        text = self.read(TASKS)
        one = f"- [ ] T1 Write the runbook <!-- {self.t1} -->\n"
        two = f"- [ ] T2 Read the feed <!-- {self.t2} -->\n"
        self.path.write_text(text.replace(one + two, two + one), encoding="utf-8")
        payload = body(run(self.root, "show-state"))
        self.assertIn("moved lines", payload["hand_edits"])

    def test_todo_tick_closes_the_todo(self):
        todo = self.add("todo.added", "--slice", self.slice, "--text", "Ask person A about the feed", "--by", "engine")
        todos = self.root / VIEWS / "todos.md"
        text = todos.read_text(encoding="utf-8")
        todos.write_text(text.replace(f"- [ ] Feed intake › Ask person A about the feed <!-- {todo} -->",
                                      f"- [x] Feed intake › Ask person A about the feed <!-- {todo} -->"),
                         encoding="utf-8")
        payload = body(run(self.root, "show-state"))
        self.assertIn("Ask person A about the feed ticked (by hand)", payload["hand_edits"])
        self.assertEqual(lines(self.root)[-1]["type"], "todo.closed")
        self.assertIn("## Closed\n\n- [x] Feed intake › Ask person A", todos.read_text(encoding="utf-8"))

    def test_plain_output_shows_the_notice(self):
        self.edit(f"- [ ] T1 Write", "- [x] T1 Write")
        out = run(self.root, "show-state", "plain")
        self.assertIn("ticked (by hand)", out.stdout)
        self.assertNotIn("{", out.stdout.splitlines()[0])


if __name__ == "__main__":
    unittest.main()
