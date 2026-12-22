"""The spec lifecycle (2.0.0-alpha.32): slice.parked, slice.resumed and slice.retired, folded into a slice state.

Synthetic names only.
"""

from __future__ import annotations

import unittest

import support  # noqa: F401  puts v2/ on sys.path before crav1_2 imports
from crav1_2 import spec_lifecycle as sl
from crav1_2.errors import SchemaError
from crav1_2.fold import fold_events
from crav1_2.schema import validate_event
from crav1_2.ulid import encode

from support import ulid_n


def iid(kind: str, n: int) -> str:
    return f"{kind}_{encode(1_800_000_000_000 + n, 7 * n + 3)}"


FEED, STORE = iid("slice", 1), iid("slice", 2)
NOTE = "2026-12-11-feed-notes"


class Log:
    def __init__(self):
        self.n = 100
        self.last = None
        self.events: list[dict] = []

    def add(self, kind: str, data: dict) -> dict:
        self.n += 1
        event = validate_event({"v": 1, "id": ulid_n(self.n), "after": self.last,
                                "at": f"2026-12-09T00:{self.n - 100:02d}:00Z", "by": "engine", "for": "person A",
                                "type": kind, "data": data})
        self.last = event["id"]
        self.events.append(event)
        return event

    def state(self) -> dict:
        return fold_events(self.events)


def two_specs() -> Log:
    log = Log()
    log.add("slice.created", {"slice": FEED, "slug": "feed-intake", "label": "Feed intake"})
    log.add("slice.created", {"slice": STORE, "slug": "feed-store", "label": "Feed store"})
    return log


class Fold(unittest.TestCase):
    def test_park_resume_retire_fold_to_state(self):
        log = two_specs()
        self.assertEqual(sl.state_of(log.state(), "feed-intake"), "active")
        log.add("slice.parked", {"slice": FEED, "why": "Waiting for partner A."})
        state = log.state()
        self.assertEqual(sl.state_of(state, "feed-intake"), "parked")
        self.assertFalse(sl.is_active(state, "feed-intake"))
        self.assertTrue(sl.is_active(state, "feed-store"))
        self.assertEqual(sl.state_line(state, "feed-intake"), "State: parked since 2026-12-09: Waiting for partner A.")
        log.add("slice.resumed", {"slice": FEED})
        self.assertTrue(sl.is_active(log.state(), "feed-intake"))
        self.assertIsNone(sl.state_line(log.state(), "feed-intake"))
        log.add("slice.retired", {"slice": FEED, "how": "merged", "into": STORE})
        state = log.state()
        self.assertEqual(sl.state_of(state, "feed-intake"), "retired")
        self.assertFalse(sl.is_active(state, "feed-intake"))
        self.assertEqual([rec["slug"] for rec in sl.merged_from(state, STORE)], ["feed-intake"])
        self.assertIn("merged into feed-store", sl.state_line(state, "feed-intake"))
        # A retired spec stays retired: a later park or resume does not bring it back.
        log.add("slice.resumed", {"slice": FEED})
        log.add("slice.parked", {"slice": FEED})
        self.assertEqual(sl.state_of(log.state(), "feed-intake"), "retired")

    def test_merged_requires_into(self):
        log = two_specs()
        with self.assertRaises(SchemaError) as caught:
            log.add("slice.retired", {"slice": FEED, "how": "merged"})
        self.assertIn("needs into", caught.exception.message)
        with self.assertRaises(SchemaError):
            log.add("slice.retired", {"slice": FEED, "how": "merged", "into": FEED})
        with self.assertRaises(SchemaError):
            log.add("slice.retired", {"slice": FEED, "how": "retired", "into": STORE})
        with self.assertRaises(SchemaError):
            log.add("slice.retired", {"slice": FEED, "how": "dropped"})
        log.add("slice.retired", {"slice": FEED, "how": "merged", "into": STORE})

    def test_converted_requires_note(self):
        log = two_specs()
        with self.assertRaises(SchemaError) as caught:
            log.add("slice.retired", {"slice": FEED, "how": "converted"})
        self.assertIn("needs note", caught.exception.message)
        with self.assertRaises(SchemaError):
            log.add("slice.retired", {"slice": FEED, "how": "retired", "note": NOTE})
        log.add("slice.retired", {"slice": FEED, "how": "converted", "note": NOTE})
        self.assertIn(f"converted into note {NOTE}", sl.state_line(log.state(), "feed-intake"))

    def test_old_log_without_lifecycle_events_is_all_active(self):
        log = two_specs()
        state = log.state()
        self.assertTrue(all(sl.is_active(state, slug) for slug in ("feed-intake", "feed-store", "never-made")))
        # The slice records carry no new key when no lifecycle event names them: old logs fold as before.
        self.assertEqual(set(state["slices"][FEED]), {"slice", "slug", "label", "at"})

    def test_lifecycle_before_created_keeps_its_state(self):
        log = Log()
        log.add("slice.parked", {"slice": FEED})
        log.add("slice.created", {"slice": FEED, "slug": "feed-intake", "label": "Feed intake"})
        self.assertEqual(sl.state_of(log.state(), "feed-intake"), "parked")


if __name__ == "__main__":
    unittest.main()
