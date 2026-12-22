"""task-add: one task by hand or from chat (2.0.0-alpha.22)."""

from __future__ import annotations

import json
import unittest

from support import SPECS, remove, snapshot, temp_dir

from crav1_2.events import load_jsonl
from crav1_2.paths import PROJECT_DIR
from crav1_2.repo import show_state
from crav1_2.view_run import bodies, view_state
from test_add_show import run

STEPS_SPEC = """# Feed intake

## Steps

- S1: The import reads the feed
- S2: The import retries
- S3: The runbook is written

## Acceptance checks

- [ ] AC1: The nightly import reads the feed
- [ ] AC2: A failed import retries once
"""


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

    def write_spec(self) -> None:
        spec = self.root / SPECS / "feed-intake" / "spec.md"
        spec.parent.mkdir(parents=True, exist_ok=True)
        spec.write_text(STEPS_SPEC, encoding="utf-8")

    def last(self) -> dict:
        return self.events()[-1]

    def test_task_add_changes_existing_task_by_handle(self):
        self.write_spec()
        one = self.ok("task-add", "feed-intake", "Read the feed", "step", "S1", "covers", "AC1", "checks", "unit",
                      "yes")["task"]
        two = self.ok("task-add", "feed-intake", "Retry the import", "step", "S2", "yes")["task"]
        before = snapshot(self.root)
        out = self.ok("task-add", "feed-intake", "T2", "after", "T1", "checks", "unit,lint")
        self.assertFalse(out["wrote"])
        self.assertIn("Would change in feed-intake: T2 Retry the import; after T1; checks unit, lint", out["text"])
        self.assertIn("task.changed", out["text"])
        self.assertIn(f"{SPECS}/feed-intake/tasks.md", out["text"])
        self.assertIn("edit-task feed-intake", out["ending"])
        after = snapshot(self.root)
        for name in (before, after):
            name.pop(f"{PROJECT_DIR}/engine.json", None)
        self.assertEqual(before, after)
        out = self.ok("task-add", "feed-intake", "T2", "after", "T1", "checks", "unit,lint", "yes")
        self.assertTrue(out["wrote"])
        self.assertEqual((out["task"], out["handle"], out["appended"]), (two, "T2", ["task.changed"]))
        self.assertIn(f"{SPECS}/feed-intake/tasks.md", out["views"])
        self.assertTrue(out["text"].startswith("Changed in feed-intake: T2 Retry the import"))
        self.assertEqual((self.last()["type"], self.last()["data"]),
                         ("task.changed", {"task": two, "after_tasks": [one], "checks": ["unit", "lint"]}))
        # Only files is said for T1: its step, covers and checks stay as they were.
        self.ok("task-add", "feed-intake", "T1", "files", "src/feed/*.py", "yes")
        self.assertEqual(self.last()["data"], {"task": one, "files": ["src/feed/*.py"]})
        tasks = show_state(self.root)["tasks"]
        self.assertEqual((tasks[one]["step"], tasks[one]["covers"], tasks[one]["checks"], tasks[one]["files"]),
                         ("S1", ["AC1"], ["unit"], ["src/feed/*.py"]))
        self.assertEqual((tasks[two]["step"], tasks[two]["after_tasks"], tasks[two]["checks"]),
                         ("S2", [one], ["unit", "lint"]))
        text = (self.root / SPECS / "feed-intake" / "tasks.md").read_text(encoding="utf-8")
        body = bodies(view_state(self.root))[f"{SPECS}/feed-intake/tasks.md"]
        self.assertIn(body.rstrip("\n"), text)
        self.assertIn("| T2 | T1 |", text)

    def test_task_add_changes_existing_task_by_id(self):
        self.write_spec()
        first = self.ok("task-add", "feed-intake", "Read the feed", "step", "S1", "yes")["task"]
        second = self.ok("task-add", "feed-intake", "Read the feed again", "covers", "S1", "yes")["task"]
        third = self.ok("task-add", "feed-intake", "Write the runbook", "yes")["task"]
        out = self.ok("task-add", "feed-intake", third, "step", "S3", "after", "S1", "covers", "AC2", "yes")
        self.assertEqual((out["task"], out["handle"]), (third, "T3"))
        self.assertEqual(self.last()["data"], {"task": third, "after_tasks": [first, second], "step": "S3",
                                               "covers": ["AC2"]})
        self.assertEqual(show_state(self.root)["tasks"][third]["step"], "S3")
        # The task's own step bounds `after S#` when step is not said again.
        before = self.log_text()
        self.assertIn("earlier step", self.refused("task-add", "feed-intake", third, "after", "S3", "yes"))
        self.assertEqual(self.log_text(), before)

    def test_task_add_change_refuses_no_fields(self):
        self.ok("task-add", "feed-intake", "Read the feed", "yes")
        before = self.log_text()
        for words in (("T1",), ("T1", "yes")):
            message = self.refused("task-add", "feed-intake", *words)
            self.assertIn("at least one of after, step, covers, checks, files", message)
            self.assertIn("label is not set here", message)
        self.assertEqual(self.log_text(), before)

    def test_task_add_change_refuses_self_wait_and_cycle(self):
        self.ok("task-add", "feed-intake", "One", "yes")
        self.ok("task-add", "feed-intake", "Two", "after", "T1", "yes")
        self.ok("task-add", "feed-intake", "Three", "after", "T2", "yes")
        before = self.log_text()
        self.assertIn("T1 cannot wait on itself", self.refused("task-add", "feed-intake", "T1", "after", "T1", "yes"))
        self.assertIn("T1 waits on T2", self.refused("task-add", "feed-intake", "T1", "after", "T2", "yes"))
        message = self.refused("task-add", "feed-intake", "T1", "after", "T3", "yes")
        self.assertIn("cycle", message)
        self.assertIn("T3 waits on T2", message)
        self.assertEqual(self.log_text(), before)

    def test_task_add_change_refuses_unknown_handle_and_bad_field(self):
        self.write_spec()
        self.ok("task-add", "feed-intake", "One", "yes")
        two = self.ok("task-add", "feed-intake", "Two", "yes")["task"]
        self.ok("append", "task.removed", "--task", two, "--replaced-by", "none", "--by", "hand")
        before = self.log_text()
        for ref in ("T9", "T2", two, "task_01ZZZZZZZZZZZZZZZZZZZZZZZZ"):
            message = self.refused("task-add", "feed-intake", ref, "checks", "unit", "yes")
            self.assertIn(f"{ref} is not an active task of feed-intake. Its active tasks: T1.", message)
        self.assertIn("checks", self.refused("task-add", "feed-intake", "T1", "checks", "smoke", "yes"))
        self.assertIn("covers", self.refused("task-add", "feed-intake", "T1", "covers", "XYZ", "yes"))
        self.assertIn("no step S9", self.refused("task-add", "feed-intake", "T1", "step", "S9", "yes"))
        self.assertIn("T7 is not a task of feed-intake",
                      self.refused("task-add", "feed-intake", "T1", "after", "T7", "yes"))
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
