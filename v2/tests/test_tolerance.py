"""Schema tolerance: a reader skips unknown types and fields with one warning; a writer refuses them."""

from __future__ import annotations

import json
import shutil
import unittest

import support  # noqa: F401  puts v2/ on sys.path before crav1_2 imports
from crav1_2 import schema
from crav1_2.errors import SchemaError
from crav1_2.events import load_jsonl
from crav1_2.fold import fold_events
from crav1_2.paths import PROJECT_DIR
from crav1_2.schema import validate_event
from test_cli import run

from support import fact_event, note_event, temp_dir, ulid_n


def _future(n: int, after: str | None = None) -> dict:
    return {
        "v": 1, "id": ulid_n(n), "after": after, "at": "2026-12-09T00:50:00Z", "by": "engine",
        "for": "person A", "type": "feed.reshaped", "data": {"feed": "Feed intake"},
    }


def _log() -> str:
    note = note_event(1)
    fact = fact_event(2)
    fact["data"]["source_weight"] = 3  # a field a later engine added
    fact["mood"] = "calm"  # an envelope key a later engine added
    return "\n".join(json.dumps(item) for item in (note, _future(3), fact)) + "\n"


class Reader(unittest.TestCase):
    def setUp(self):
        schema.reset_skipped()
        self.addCleanup(schema.reset_skipped)

    def test_unknown_type_and_field_load_and_fold_the_rest(self):
        events = load_jsonl(_log())
        self.assertEqual([event["type"] for event in events], ["note.added", "fact.cited"])
        self.assertNotIn("source_weight", events[1]["data"])
        self.assertNotIn("mood", events[1])
        state = fold_events(events)
        self.assertIn("F-0031", state["facts"])
        warning = schema.skipped_warning()
        self.assertIn("feed.reshaped", warning)
        self.assertIn("fact.cited.source_weight", warning)
        self.assertIn("mood", warning)
        # Said once: the next ask is empty.
        self.assertIsNone(schema.skipped_warning())

    def test_chain_passes_over_a_skipped_line(self):
        nxt = validate_event(fact_event(4))
        nxt["after"] = ulid_n(3)
        text = json.dumps(_future(3, after=ulid_n(1))) + "\n" + json.dumps(nxt) + "\n"
        events = load_jsonl(text)
        self.assertEqual(events[0]["after"], ulid_n(1))

    def test_a_higher_version_is_still_refused(self):
        event = note_event(1)
        event["v"] = 2
        with self.assertRaises(SchemaError):
            load_jsonl(json.dumps(event) + "\n")


class Writer(unittest.TestCase):
    def test_unknown_type_and_field_are_refused_when_writing(self):
        with self.assertRaises(SchemaError) as caught:
            validate_event(_future(3))
        self.assertIn("unknown event type", caught.exception.message)
        fact = fact_event(2)
        fact["data"]["source_weight"] = 3
        with self.assertRaises(SchemaError) as caught:
            validate_event(fact)
        self.assertIn("unknown data field", caught.exception.message)
        with self.assertRaises(SchemaError):
            load_jsonl(json.dumps(_future(3)) + "\n", strict=True)


class CommandLine(unittest.TestCase):
    def setUp(self):
        self.root = temp_dir()
        self.addCleanup(lambda: shutil.rmtree(self.root, ignore_errors=True))

    def test_show_state_warns_once_and_writes_nothing(self):
        self.assertEqual(run(self.root, "init").returncode, 0)
        log = self.root / PROJECT_DIR /"events.jsonl"
        log.write_text(_log() + json.dumps(_future(5)) + "\n", encoding="utf-8")
        before = log.read_bytes()
        result = run(self.root, "show-state")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stderr.count("does not know"), 1)
        self.assertIn("F-0031", json.loads(result.stdout)["facts"])
        self.assertEqual(log.read_bytes(), before)


if __name__ == "__main__":
    unittest.main()
