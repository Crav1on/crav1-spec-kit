"""task-add: one task by hand or from chat (2.0.0-alpha.22)."""

from __future__ import annotations

import json
import unittest

from support import SPECS, remove, snapshot, temp_dir

from crav1_2.events import load_jsonl
from crav1_2.paths import PROJECT_DIR
from crav1_2.view_run import bodies, view_state
from test_add_show import run


class TaskAdd(unittest.TestCase):
    def setUp(self):
        self.root = temp_dir()
        self.addCleanup(lambda: remove(self.root))
        self.ok("init")

    def ok(self, *args: str) -> dict:
        out = run(self.root, *args)
        self.assertEqual(out.returncode, 0, out.stderr + out.stdout)
        return json.loads(out.stdout)

    def refused(self, *args: str) -> str:
        out = run(self.root, *args)
        self.assertEqual(out.returncode, 2, out.stdout)
        self.assertTrue(out.stderr.startswith("Refused:"), out.stderr)
        return out.stderr

    def log_text(self) -> str:
        return (self.root / PROJECT_DIR / "events.jsonl").read_text(encoding="utf-8")

    def events(self) -> list[dict]:
        # strict: an unknown type or field is refused, as a reader that knows only the alpha.21 types would.
        return load_jsonl(self.log_text(), strict=True)

    def test_preview_writes_nothing(self):
        before = snapshot(self.root)
        out = self.ok("task-add", "feed-intake", "Add the nightly import")
        self.assertFalse(out["wrote"])
        self.assertIn("Would add to feed-intake: T1 Add the nightly import", out["text"])
        self.assertTrue(out["ending"].startswith("Run next:"))
        after = snapshot(self.root)
        after.pop(f"{PROJECT_DIR}/engine.json", None)
        before.pop(f"{PROJECT_DIR}/engine.json", None)
        self.assertEqual(before, after)

    def test_a_new_slice_is_created_with_the_task(self):
        out = self.ok("task-add", "feed-intake", "Add the nightly import", "yes")
        self.assertTrue(out["wrote"])
        self.assertEqual(out["appended"], ["slice.created", "task.created"])
        events = self.events()
        self.assertEqual([e["type"] for e in events], ["slice.created", "task.created"])
        self.assertEqual(events[0]["data"]["slug"], "feed-intake")
        self.assertEqual(events[0]["data"]["label"], "feed intake")
        self.assertEqual(events[1]["data"]["slice"], events[0]["data"]["slice"])
        self.assertEqual(events[1]["data"]["label"], "Add the nightly import")
        tasks = (self.root / SPECS / "feed-intake" / "tasks.md").read_text(encoding="utf-8")
        self.assertIn("- [ ] T1 Add the nightly import <!-- task_", tasks)

    def test_two_tasks_with_after_and_the_view_matches_a_rebuild(self):
        first = self.ok("task-add", "feed-intake", "Add the nightly import", "yes")
        self.ok("task-add", "feed-intake", "Add the retry", "after", "T1", "yes")
        third = self.ok("task-add", "feed-intake", "Write the runbook", "after", first["task"], "T2", "yes")
        self.assertEqual(third["handle"], "T3")
        created = [e["data"] for e in self.events() if e["type"] == "task.created"]
        self.assertEqual(len([e for e in self.events() if e["type"] == "slice.created"]), 1)
        self.assertEqual(created[1]["after_tasks"], [created[0]["task"]])
        self.assertEqual(created[2]["after_tasks"], [created[0]["task"], created[1]["task"]])
        text = (self.root / SPECS / "feed-intake" / "tasks.md").read_text(encoding="utf-8")
        body = bodies(view_state(self.root))[f"{SPECS}/feed-intake/tasks.md"]
        self.assertIn(body.rstrip("\n"), text)
        self.assertIn("| T3 | T1, T2 |", text)

    def test_refusals(self):
        self.ok("task-add", "feed-intake", "Add the nightly import", "yes")
        self.assertIn("already has this task: T1 Add the nightly import",
                      self.refused("task-add", "feed-intake", "add the  nightly IMPORT", "yes"))
        self.assertIn("T7 is not a task of feed-intake", self.refused("task-add", "feed-intake", "X", "after", "T7"))
        self.assertIn("not a slug", self.refused("task-add", "Feed_Intake", "X", "yes"))
        self.assertIn("twice", self.refused("task-add", "feed-intake", "X", "after", "T1", "T1"))
        self.assertIn("takes a slug and a label", self.refused("task-add", "feed-intake"))
        before = self.log_text()
        self.refused("task-add", "feed-intake", "X", "after", "T9", "yes")
        self.assertEqual(self.log_text(), before)

    def test_a_cycle_is_refused(self):
        one = self.ok("task-add", "feed-intake", "One", "yes")["task"]
        two = self.ok("task-add", "feed-intake", "Two", "after", "T1", "yes")["task"]
        # An order edited by hand into a cycle: T1 waits on T2, T2 on T1.
        self.ok("append", "task.changed", "--task", one, "--after-tasks", two, "--by", "hand")
        before = self.log_text()
        self.assertIn("cycle", self.refused("task-add", "feed-intake", "Three", "after", "T2", "yes"))
        self.assertEqual(self.log_text(), before)

    def test_an_alpha_21_reader_reads_the_log(self):
        self.ok("task-add", "feed-intake", "One", "yes")
        self.ok("task-add", "feed-intake", "Two", "after", "T1", "yes")
        from crav1_2 import event_types  # noqa: PLC0415

        for event in self.events():
            self.assertIn(event["type"], ("slice.created", "task.created"))
            self.assertLessEqual(set(event["data"]), set(event_types.KEYS[event["type"]]))


if __name__ == "__main__":
    unittest.main()
