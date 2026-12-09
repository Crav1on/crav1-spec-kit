"""Stable item ids: kind-prefixed ULIDs, short handles, the legacy mapping, and the id-clash lint."""

from __future__ import annotations

import unittest

import support  # noqa: F401  puts v2/ on sys.path before crav1_2 imports
from crav1_2 import ids
from crav1_2.fold import fold_events
from crav1_2.lint import lint_events
from crav1_2.schema import validate_event

from support import fact_event, note_event, ulid_n


class NewIds(unittest.TestCase):
    def test_every_kind_gets_a_prefixed_ulid(self):
        for kind in ("task", "branch", "pr", "slice", "question", "claim", "todo",
                     "design", "stage", "approval", "decision"):
            value = ids.new_id(kind)
            self.assertTrue(value.startswith(kind + "_"))
            self.assertTrue(ids.is_id(value, kind))
            self.assertFalse(ids.is_id(value, "fact" if kind != "fact" else "task"))
            self.assertEqual(ids.kind_of(value), kind)

    def test_ids_never_count(self):
        made = {ids.new_id("task", 1_800_000_000_000) for _ in range(50)}
        self.assertEqual(len(made), 50)

    def test_unknown_kind_and_bad_shapes(self):
        with self.assertRaises(ValueError):
            ids.new_id("thing")
        for bad in ("task_", "task_123", "T3", "Task_" + ulid_n(1), "task-" + ulid_n(1), None, 7):
            self.assertFalse(ids.is_id(bad))

    def test_handle_is_short_and_readable(self):
        value = "decision_" + ulid_n(5)
        self.assertEqual(ids.handle(value), "D-" + ulid_n(5)[-4:])
        self.assertTrue(ids.handle(ids.new_id("task")).startswith("T-"))
        self.assertEqual(ids.handle("D-0001"), "D-0001")


class LegacyMapping(unittest.TestCase):
    def test_counting_ids_map_once_and_the_same_everywhere(self):
        events = [validate_event(note_event(1)), validate_event(fact_event(2))]
        first = ids.legacy_ids(events)
        second = ids.legacy_ids([dict(event) for event in events])
        self.assertEqual(first, second)
        self.assertEqual(list(first), ["F-0031"])
        self.assertTrue(ids.is_id(first["F-0031"], "fact"))
        self.assertTrue(ids.is_ref("F-0031", "fact"))
        self.assertEqual(ids.kind_of("D-0001"), "decision")

    def test_fold_carries_the_mapping_without_touching_the_events(self):
        events = [validate_event(note_event(1)), validate_event(fact_event(2))]
        before = [dict(event) for event in events]
        state = fold_events(events)
        self.assertIn("F-0031", state["legacy_ids"])
        self.assertEqual(events, before)


class IdClashLint(unittest.TestCase):
    def test_two_lines_with_one_id_are_flagged(self):
        first = validate_event(note_event(1))
        second = validate_event(note_event(1, title="Another title"))
        second["run"] = "s-0009"
        codes = [row["code"] for row in lint_events([first, second])]
        self.assertIn("id-clash", codes)

    def test_an_exact_repeat_is_not_a_clash(self):
        event = validate_event(note_event(1))
        codes = [row["code"] for row in lint_events([event, dict(event)])]
        self.assertNotIn("id-clash", codes)


if __name__ == "__main__":
    unittest.main()
