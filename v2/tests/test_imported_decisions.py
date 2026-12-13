"""Imported decisions, read_commit and policy.set (2.0.0-alpha.14).

Synthetic fixtures only: a sample architecture document, parties as roles.
"""

from __future__ import annotations

import json
import random
import unittest

import support  # noqa: F401  puts v2/ on sys.path before crav1_2 imports
from crav1_2 import event_types
from crav1_2.design import decide
from crav1_2.design_views import decision_block
from crav1_2.errors import EngineError, SchemaError
from crav1_2.events import load_jsonl
from crav1_2.fold import fold_events
from crav1_2.repo import init_repo
from crav1_2.schema import validate_event
from crav1_2.views import render_decisions
from test_design_record import D1, D2, Log, made, sample_log

from support import note_event, temp_dir, ulid_n

SOURCE = "2026-12-11-architecture-doc#p-003"
SESSION = "Where does session state live?"


def imported(decision: str = D1, **over) -> dict:
    data = {"decision": decision, "question": SESSION, "options": ["a shared cache"],
            "no_alternative": event_types.NOT_RECORDED, "chosen": "a shared cache",
            "why": "Several instances must see the same session", "original_date": "2025-03-04", "source": SOURCE}
    data.update(over)
    return data


def refused(data: dict, kind: str = "decision.made") -> str:
    with unittest.TestCase().assertRaises(SchemaError) as caught:
        Log().add(kind, data, by="engine")
    return caught.exception.message


class Shapes(unittest.TestCase):
    def test_an_imported_decision_needs_no_design(self):
        event = Log().add("decision.made", imported(), by="engine")
        self.assertNotIn("design", event["data"])
        self.assertEqual(event["data"]["original_date"], "2025-03-04")
        self.assertEqual(event["data"]["source"], SOURCE)

    def test_the_decision_rules_still_hold(self):
        self.assertIn("no no_alternative", refused({k: v for k, v in imported().items() if k != "no_alternative"}))
        self.assertIn("not one of the options", refused(imported(chosen="a local file")))
        self.assertIn("has no why", refused({k: v for k, v in imported().items() if k != "why"}))
        self.assertIn("has no question", refused(imported(question="")))

    def test_source_and_original_date_are_checked(self):
        for bad in ("2026-12-11-architecture-doc", "architecture-doc#p-003", "2026-12-11-architecture-doc#3",
                    f"{SOURCE}\nmore", "2026-12-11-Architecture#p-003"):
            self.assertIn("note id, #, and a passage id", refused(imported(source=bad)), bad)
        self.assertIn("YYYY-MM-DD", refused(imported(original_date="03/04/2025")))
        self.assertIn("YYYY-MM-DD", refused(imported(original_date="2025-02-30")))

    def test_design_decide_still_requires_a_design(self):
        root = temp_dir()
        self.addCleanup(lambda: __import__("shutil").rmtree(root, ignore_errors=True))
        init_repo(root)
        payload = {key: value for key, value in imported().items() if key not in ("decision", "original_date", "source")}
        with self.assertRaises(EngineError) as caught:
            decide(root, payload)
        self.assertIn("has no design", caught.exception.message)
        self.assertIn("decision.made", event_types.ENGINE_WORD_ONLY)

    def test_read_commit_on_note_events(self):
        added = validate_event(note_event(read_commit="3f9a1c2"))
        self.assertEqual(added["data"]["read_commit"], "3f9a1c2")
        with self.assertRaises(SchemaError):
            validate_event(note_event(read_commit="not-a-commit"))
        extended = validate_event({
            "v": 1, "id": ulid_n(9), "at": "2026-11-26T11:41:00+01:00", "by": "engine", "type": "note.extended",
            "data": {"note": "2026-11-25-outbound-channel", "passages": 0, "passage_list": [],
                     "read_commit": "4b8e0d1aa"},
        })
        state = fold_events([added, extended])
        self.assertEqual(state["notes"]["2026-11-25-outbound-channel"]["read_commit"], "4b8e0d1aa")

    def test_policy_set_shapes_and_latest_wins(self):
        log = Log()
        log.add("policy.set", {"types": "email, phone", "mode": "review", "hosted": "a private host"}, by="engine")
        log.add("policy.set", {"types": "email", "mode": "auto-accept", "hosted": "a public host"}, by="engine")
        policy = fold_events(log.events)["policy"]
        self.assertEqual((policy["types"], policy["mode"], policy["hosted"]), ("email", "auto-accept", "a public host"))
        self.assertIn("auto-accept or review", refused({"types": "email", "mode": "always", "hosted": "x"}, "policy.set"))
        self.assertIn("comma separated", refused({"types": "email,,phone", "mode": "review", "hosted": "x"}, "policy.set"))


class Fold(unittest.TestCase):
    def test_a_decision_without_a_design_folds_and_renders(self):
        log = Log()
        log.add("decision.made", imported(), by="engine")
        state = fold_events(log.events)
        rec = state["decisions"][D1]
        self.assertTrue(rec["made"])
        self.assertEqual(state["designs"], {})
        block = decision_block(rec)
        day = rec["at"][:10]
        self.assertIn(f"· decided 2025-03-04 (imported {day}) · {SESSION}", block)
        self.assertIn(f"· source: [{SOURCE}](2026-12-11-architecture-doc/note.md#p-003)", block)
        self.assertIn(f"no alternative: {event_types.NOT_RECORDED}", block)
        self.assertIn("decided 2025-03-04", render_decisions(state))

    def test_replaces_works_and_imported_decisions_never_clash_on_a_design(self):
        log = Log()
        log.add("decision.made", imported(), by="engine")
        log.add("decision.made", imported(D2, options=["a database"], chosen="a database",
                                          original_date="2025-06-01", replaces=D1), by="engine")
        log.add("decision.superseded", {"decision": D1, "by": D2}, by="engine")
        state = fold_events(log.events)
        self.assertEqual(state["decisions"][D1]["superseded_by"], D2)
        self.assertIn(f"Replaced by", decision_block(state["decisions"][D1]))
        other = Log()
        other.add("decision.made", imported(), by="engine")
        other.add("decision.made", imported(D2, options=["a database"], chosen="a database"), by="engine")
        folded = fold_events(other.events)
        self.assertEqual(folded["designs"], {})
        self.assertFalse(folded["decisions"][D1].get("clash"))

    def test_a_design_decision_renders_as_before(self):
        state = fold_events(sample_log().events)
        block = decision_block(state["decisions"][D1])
        self.assertNotIn("decided", block)
        self.assertNotIn("source:", block)
        self.assertEqual(block.splitlines()[1], f"**{__import__('crav1_2.ids').ids.handle(D1)}** · 2026-12-09 · "
                                                "Where the API gateway runs")

    def test_new_fields_fold_the_same_in_any_line_order(self):
        log = sample_log()
        log.add("decision.made", imported(D2), by="engine")
        log.add("policy.set", {"types": "email", "mode": "review", "hosted": "a private host"}, by="engine")
        log.events.append(validate_event({**note_event(n=200, read_commit="3f9a1c2"), "after": log.last}))
        lines = log.text().splitlines(keepends=True)
        expected = fold_events(load_jsonl("".join(lines)))
        shuffler = random.Random(14)
        for _ in range(5):
            shuffler.shuffle(lines)
            state = fold_events(load_jsonl("".join(lines)))
            for key in ("decisions", "policy", "notes", "designs"):
                self.assertEqual(state[key], expected[key], key)

    def test_an_existing_log_without_the_new_fields_is_unchanged(self):
        state = fold_events(sample_log().events)
        self.assertNotIn("policy", state)
        self.assertEqual(state["decisions"][D1]["design"], made()["design"])


if __name__ == "__main__":
    unittest.main()
