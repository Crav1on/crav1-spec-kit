"""`append <type> --field value ... --by <writer>`: the one writer of the events log."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import unittest

import support  # noqa: F401  puts v2/ on sys.path before crav1_2 imports
from crav1_2 import ids
from crav1_2.paths import PROJECT_DIR
from crav1_2.repo import read_events
from test_cli import run

from support import note_event, temp_dir


def lines(root) -> list[dict]:
    text = (root / PROJECT_DIR /"events.jsonl").read_text(encoding="utf-8")
    return [json.loads(line) for line in text.splitlines() if line.strip()]


class Append(unittest.TestCase):
    def setUp(self):
        self.root = temp_dir()
        self.addCleanup(lambda: shutil.rmtree(self.root, ignore_errors=True))
        if shutil.which("git"):
            subprocess.run(["git", "init", "-q"], cwd=self.root, check=True)
            subprocess.run(["git", "config", "user.name", "person A"], cwd=self.root, check=True)
        self.assertEqual(run(self.root, "init").returncode, 0)

    def append(self, *args):
        return run(self.root, "append", *args)

    def test_task_ticked_writes_one_full_line(self):
        task = ids.new_id("task")
        out = self.append("task.ticked", "--task", task, "--by", "walk")
        self.assertEqual(out.returncode, 0, out.stderr)
        written = lines(self.root)
        self.assertEqual(len(written), 1)
        line = written[0]
        self.assertEqual(list(line), ["v", "id", "after", "at", "by", "for", "type", "data"])
        self.assertIsNone(line["after"])
        self.assertRegex(line["at"], r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")
        self.assertEqual(line["by"], "walk")
        if shutil.which("git"):
            self.assertEqual(line["for"], "person A")
        self.assertEqual(line["data"], {"task": task})
        second = self.append("task.unticked", "--task", task, "--by", "hand")
        self.assertEqual(second.returncode, 0, second.stderr)
        self.assertEqual(lines(self.root)[1]["after"], line["id"])

    def test_created_items_get_a_new_id_and_lists_read_commas(self):
        slice_id = ids.new_id("slice")
        one, two = ids.new_id("task"), ids.new_id("task")
        out = self.append("task.created", "--slice", slice_id, "--label", "Write the runbook plain",
                          "--after-tasks", f"{one},{two}", "--by", "engine")
        self.assertEqual(out.returncode, 0, out.stderr)
        reply = json.loads(out.stdout)
        self.assertTrue(ids.is_id(reply["item"], "task"))
        data = lines(self.root)[0]["data"]
        self.assertEqual(data["label"], "Write the runbook plain")
        self.assertEqual(data["after_tasks"], [one, two])
        pr = self.append("pr.opened", "--number", "87", "--branch", ids.new_id("branch"), "--into", "main",
                         "--repo", "sample-org/code", "--by", "chain")
        self.assertEqual(pr.returncode, 0, pr.stderr)
        self.assertEqual(lines(self.root)[1]["data"]["number"], 87)

    def test_invalid_type_field_or_writer_is_refused_in_plain_words(self):
        task = ids.new_id("task")
        cases = (
            (("task.finished", "--task", task, "--by", "walk"), "unknown event type task.finished"),
            (("task.ticked", "--task", task, "--label", "x", "--by", "walk"), "has no field --label"),
            (("task.ticked", "--task", "T3", "--by", "walk"), "task must be a task id"),
            (("task.ticked", "--task", task), "needs --by"),
            (("task.ticked", "--task", task, "--by", "robot"), "--by must be engine, walk, chain, fuku, hand, or design"),
            (("pr.merged", "--pr", ids.new_id("pr"), "--commit", "1a2b3c4", "--on", "2026-12-09T00:50:00Z",
              "--seen", "evidence", "--by", "walk"), "seen must be git, host, walk, user, or verify"),
            (("note.added", "--note", "x", "--by", "engine"), "append it as JSON on stdin"),
        )
        for args, message in cases:
            out = self.append(*args)
            self.assertEqual(out.returncode, 2, args)
            self.assertIn(message, out.stderr)
            self.assertNotIn("Traceback", out.stderr)
        self.assertEqual(lines(self.root), [])

    def test_an_already_present_id_changes_nothing(self):
        task = ids.new_id("task")
        event_id = "01KC0000000000000000000000"
        first = self.append("task.ticked", "--task", task, "--id", event_id, "--by", "walk")
        self.assertEqual(first.returncode, 0, first.stderr)
        before = (self.root / PROJECT_DIR /"events.jsonl").read_bytes()
        again = self.append("task.ticked", "--task", task, "--id", event_id, "--by", "walk")
        self.assertEqual(again.returncode, 0, again.stderr)
        self.assertEqual(json.loads(again.stdout)["appended"], 0)
        self.assertEqual((self.root / PROJECT_DIR /"events.jsonl").read_bytes(), before)
        other = self.append("task.unticked", "--task", task, "--id", event_id, "--by", "walk")
        self.assertEqual(other.returncode, 2)
        self.assertIn("already used by a different event", other.stderr)

    def test_engine_writers_go_through_the_same_funnel(self):
        out = run(self.root, "append", stdin=json.dumps(note_event(1)) + "\n")
        self.assertEqual(out.returncode, 0, out.stderr)
        typed = self.append("todo.added", "--text", "Ask person A about the header", "--by", "hand")
        self.assertEqual(typed.returncode, 0, typed.stderr)
        events = read_events(self.root)
        self.assertEqual(events[1]["after"], events[0]["id"])
        self.assertTrue(events[0]["at"].endswith("Z"))
        self.assertIn("for", events[0])

    def test_plain_prints_one_line(self):
        out = run(self.root, "append", "todo.added", "--text", "Check the feed", "--by", "hand", "plain")
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertTrue(re.match(r"^Appended todo\.added for TD-", out.stdout))


if __name__ == "__main__":
    unittest.main()
