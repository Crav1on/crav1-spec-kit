"""Task fields (2.0.0-alpha.36): covers, checks and files on task.created and task.changed, the derived kind, the
trace, a wait on an earlier spec step, and verify reading covers first."""

from __future__ import annotations

import unittest

from support import SPECS, remove, temp_dir

from crav1_2 import task_fields, verify
from crav1_2.errors import EngineError
from crav1_2.event_types import TYPES
from crav1_2.events import load_jsonl
from crav1_2.paths import PROJECT_DIR
from crav1_2.repo import append_events, show_state
from crav1_2.task_add import _event, task_add_word
from crav1_2 import view_model as vm
from test_add_show import run

SPEC = """# Feed intake

## Steps

- S1: The import reads the feed
- S2: The import retries
- S3: The runbook is written

## Acceptance checks

- [ ] AC1: The nightly import reads the feed
- [ ] AC2: A failed import retries once
"""


class TaskFields(unittest.TestCase):
    def setUp(self):
        self.root = temp_dir()
        self.addCleanup(lambda: remove(self.root))
        out = run(self.root, "init")
        self.assertEqual(out.returncode, 0, out.stderr)
        spec = self.root / SPECS / "feed-intake" / "spec.md"
        spec.parent.mkdir(parents=True, exist_ok=True)
        spec.write_text(SPEC, encoding="utf-8")

    def add(self, *words: str) -> dict:
        return task_add_word(self.root, ["feed-intake", *words, "yes"])

    def events(self) -> list[dict]:
        return load_jsonl((self.root / PROJECT_DIR / "events.jsonl").read_text(encoding="utf-8"), strict=True)

    def task(self, task_id: str) -> dict:
        return show_state(self.root)["tasks"][task_id]

    def test_covers_checks_files_round_trip(self):
        out = self.add("Read the feed", "step", "S1", "covers", "AC1,S1", "checks", "unit", "lint",
                       "files", "src/feed/*.py", "tests/test_feed.py")
        created = [e["data"] for e in self.events() if e["type"] == "task.created"][0]
        self.assertEqual(created["covers"], ["AC1", "S1"])
        self.assertEqual(created["checks"], ["unit", "lint"])
        self.assertEqual(created["files"], ["src/feed/*.py", "tests/test_feed.py"])
        rec = self.task(out["task"])
        self.assertEqual((rec["step"], rec["covers"], rec["checks"], rec["files"]),
                         ("S1", ["AC1", "S1"], ["unit", "lint"], ["src/feed/*.py", "tests/test_feed.py"]))
        # task.changed carries them too, and the fold keeps the latest.
        append_events(self.root, [_event("task.changed", {"task": out["task"], "checks": ["unit", "integration"]})])
        self.assertEqual(self.task(out["task"])["checks"], ["unit", "integration"])
        self.assertEqual(self.task(out["task"])["covers"], ["AC1", "S1"])
        with self.assertRaises(EngineError) as caught:
            self.add("Bad check", "checks", "smoke")
        self.assertIn("checks must list words from", str(caught.exception))
        with self.assertRaises(EngineError):
            self.add("Bad cover", "covers", "Goal1")
        with self.assertRaises(EngineError):
            self.add("Bad file", "files", "../outside")

    def test_kind_is_a_checks_value_not_a_field(self):
        for kind in ("task.created", "task.changed"):
            self.assertNotIn("kind", [key for key, _shape, _req in TYPES[kind]])
        guided = self.add("Walk the operator through the cut-over", "checks", "manual")
        host = self.add("Set up the pipeline secret", "checks", "host-setup")
        build = self.add("Read the feed", "checks", "unit")
        plain = self.add("Write the retry")
        kinds = {key: task_fields.kind(self.task(out["task"])) for key, out in
                 (("guided", guided), ("host", host), ("build", build), ("plain", plain))}
        self.assertEqual(kinds, {"guided": "guided", "host": "host-setup", "build": "build", "plain": "build"})
        for event in self.events():
            self.assertNotIn("kind", event["data"])

    def test_trace_derived_from_covers(self):
        first = self.add("Read the feed", "covers", "AC1")
        self.add("Retry the import AC1", "covers", "AC2")  # the label names AC1; the trace does not read labels
        self.add("Write the runbook AC2")  # no covers: not in the trace
        state = show_state(self.root)
        slice_id = vm.slices_by_slug(state)["feed-intake"]["slice"]
        self.assertEqual(task_fields.trace(state, slice_id), {"AC1": ["T1"], "AC2": ["T2"]})
        self.assertEqual(first["handle"], "T1")

    def test_wait_on_earlier_spec_step(self):
        one = self.add("Read the feed", "step", "S1")
        two = self.add("Parse the feed", "covers", "S1")
        three = self.add("Retry the import", "step", "S2", "after", "S1")
        self.assertEqual(self.task(three["task"])["after_tasks"], [one["task"], two["task"]])
        with self.assertRaises(EngineError) as caught:
            self.add("Write the runbook", "step", "S2", "after", "S3")
        self.assertIn("waits only on an earlier step", str(caught.exception))
        with self.assertRaises(EngineError) as caught:
            self.add("Write the runbook", "step", "S3", "after", "S2", "S1", "after", "T1")
        self.assertIn("said twice", str(caught.exception))
        with self.assertRaises(EngineError) as caught:
            self.add("Write the runbook", "step", "S9")
        self.assertIn("has no step S9", str(caught.exception))
        preview = task_add_word(self.root, ["feed-intake", "Write the runbook", "step", "S3", "after", "S2"])
        self.assertFalse(preview["wrote"])
        self.assertIn("after T3; step S3", preview["text"])

    def test_verify_reads_covers_first(self):
        self.add("Read the feed AC2", "covers", "AC1")  # covers wins over the label's AC2
        state = show_state(self.root)
        slice_id = vm.slices_by_slug(state)["feed-intake"]["slice"]
        rows = verify.task_rows(state, slice_id, [])
        spec = verify.acceptance(self.root, "feed-intake")
        self.assertEqual([item["id"] for item in verify.no_task(spec, state, rows)], ["AC2"])
        # A task with no covers falls back to the refs its label names (A7 D6).
        self.add("Retry once AC2")
        state = show_state(self.root)
        rows = verify.task_rows(state, slice_id, [])
        self.assertEqual(verify.no_task(spec, state, rows), [])


if __name__ == "__main__":
    unittest.main()
