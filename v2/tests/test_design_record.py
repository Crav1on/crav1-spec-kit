"""The design session record (2.0.0-alpha.13): decision.made, note.captured, design.parked, the design word.

Synthetic fixtures only: topic sample-topic, parties as roles.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import unittest
from unittest import mock

import support  # noqa: F401  puts v2/ on sys.path before crav1_2 imports
from crav1_2 import event_types, schema
from crav1_2.errors import SchemaError
from crav1_2.events import load_jsonl
from crav1_2.fold import fold_events
from crav1_2.schema import validate_event
from crav1_2.ulid import encode
from crav1_2.views import render_decisions
from test_cli import run

from support import note_event, temp_dir, ulid_n


def iid(kind: str, n: int) -> str:
    return f"{kind}_{encode(1_800_000_000_000 + n, 11 * n + 5)}"


DESIGN = iid("design", 1)
QUESTION = iid("question", 1)
D1 = iid("decision", 1)
D2 = iid("decision", 2)
GATEWAY = "Where the API gateway runs"


class Log:
    """Events with a chain and a clock, validated as a writer would."""

    def __init__(self, start: int = 100):
        self.n = start
        self.last = None
        self.events: list[dict] = []

    def add(self, kind: str, data: dict, by: str = "design") -> dict:
        self.n += 1
        event = validate_event({
            "v": 1, "id": ulid_n(self.n), "after": self.last, "at": f"2026-12-09T09:{self.n % 60:02d}:00Z",
            "by": by, "for": "person A", "type": kind, "data": data,
        })
        self.last = event["id"]
        self.events.append(event)
        return event

    def text(self) -> str:
        return "".join(json.dumps(event) + "\n" for event in self.events)


def made(decision: str = D1, chosen: str = "Managed gateway", **over) -> dict:
    data = {"decision": decision, "design": DESIGN, "question": GATEWAY,
            "options": ["Managed gateway", "Self-hosted gateway"], "chosen": chosen,
            "why": "Nobody owns patching a self-hosted gateway."}
    data.update(over)
    return data


def sample_log() -> Log:
    log = Log()
    log.add("design.opened", {"design": DESIGN, "topic": "sample-topic", "end_state": "The gateway fails over."})
    log.add("question.opened", {"question": QUESTION, "design": DESIGN, "who": "platform owner",
                                "text": "Where should the gateway run?"})
    log.add("decision.made", made(answers=QUESTION))
    log.add("note.captured", {"design": DESIGN, "kind": "concern", "text": "The failover test may be skipped."})
    log.add("design.parked", {"design": DESIGN, "where": "Gateway is decided."})
    return log


def refused(data: dict, kind: str = "decision.made") -> str:
    with unittest.TestCase().assertRaises(SchemaError) as caught:
        Log().add(kind, data)
    return caught.exception.message


class Shapes(unittest.TestCase):
    def test_two_options_a_pick_and_a_why_validate(self):
        event = Log().add("decision.made", made())
        self.assertEqual(event["data"]["options"], ["Managed gateway", "Self-hosted gateway"])
        self.assertEqual(event["by"], "design")

    def test_one_option_needs_no_alternative(self):
        Log().add("decision.made", made(options=["Managed gateway"], no_alternative="Only one vendor is approved."))
        message = refused(made(options=["Managed gateway"]))
        self.assertIn("one option and no no_alternative", message)
        self.assertIn(event_types.DECISION_RULE, message)

    def test_incomplete_decisions_are_refused_with_the_rule(self):
        cases = (
            (made(chosen="Gateway inside the existing cluster"), "the pick is not one of the options"),
            ({key: value for key, value in made().items() if key != "why"}, "the decision has no why"),
            ({key: value for key, value in made().items() if key != "question"}, "the decision has no question"),
            (made(options=[]), "the decision has no options"),
            ({key: value for key, value in made().items() if key != "design"}, "the decision has no design"),
        )
        for data, words in cases:
            message = refused(data)
            self.assertIn(words, message)
            self.assertIn(event_types.DECISION_RULE, message)

    def test_the_pick_is_compared_case_ignored(self):
        Log().add("decision.made", made(chosen="managed gateway"))

    def test_options_must_be_distinct_and_at_most_twelve(self):
        self.assertIn("repeats an entry", refused(made(options=["Managed gateway", "managed gateway"])))
        many = [f"Option {n}" for n in range(13)]
        self.assertIn("more than 12", refused(made(options=many, chosen="Option 1")))

    def test_superseded_takes_both_id_forms(self):
        Log().add("decision.superseded", {"decision": D1, "by": D2})
        Log().add("decision.superseded", {"decision": "D-0001", "by": "D-0002"}, by="engine")
        self.assertIn("wrong id shape", refused({"decision": "decision_x", "by": D2}, "decision.superseded"))

    def test_note_kinds_are_concern_and_idea_and_a_check_is_a_question(self):
        for kind in ("concern", "idea"):
            Log().add("note.captured", {"design": DESIGN, "kind": kind, "text": "x"})
        message = refused({"design": DESIGN, "kind": "check", "text": "Check the DNS owner."}, "note.captured")
        self.assertIn("a check is not a note", message)
        self.assertIn("question.opened", message)

    def test_note_text_round_trips_verbatim(self):
        text = 'I said "keep it simple" and meant it; the façade stays.'
        log = Log()
        log.add("design.opened", {"design": DESIGN, "topic": "sample-topic"})
        log.add("note.captured", {"design": DESIGN, "kind": "idea", "text": text})
        events = load_jsonl(log.text())
        self.assertEqual(events[1]["data"]["text"], text)
        self.assertEqual(fold_events(events)["designs"][DESIGN]["notes"][0]["text"], text)

    def test_slice_is_optional_on_design_and_question(self):
        log = Log()
        log.add("design.opened", {"design": DESIGN, "topic": "sample-topic"})
        log.add("question.opened", {"question": QUESTION, "design": DESIGN, "who": "security owner", "text": "Who?"})
        slice_id = iid("slice", 1)
        log.add("design.opened", {"design": iid("design", 2), "slice": slice_id, "topic": "other-topic"})
        log.add("question.opened", {"question": iid("question", 2), "slice": slice_id, "text": "Which format?"})
        state = fold_events(log.events)
        self.assertEqual(state["questions"][QUESTION]["who"], "security owner")
        self.assertNotIn("slice", state["designs"][DESIGN])


class Fold(unittest.TestCase):
    def test_made_folds_into_the_decisions_map_and_closes_the_question(self):
        state = fold_events(sample_log().events)
        rec = state["decisions"][D1]
        self.assertTrue(rec["made"])
        self.assertEqual(rec["over"], ["Self-hosted gateway"])
        self.assertIsNone(rec["superseded_by"])
        self.assertEqual(state["questions"][QUESTION]["status"], "answered")
        design = state["designs"][DESIGN]
        self.assertEqual(design["notes"][0]["kind"], "concern")
        self.assertEqual(design["parked"]["where"], "Gateway is decided.")
        self.assertEqual(design["clashes"], [])

    def test_replacing_keeps_the_old_one_as_replaced(self):
        log = sample_log()
        log.add("decision.made", made(D2, "Self-hosted gateway", replaces=D1))
        log.add("decision.superseded", {"decision": D1, "by": D2})
        state = fold_events(log.events)
        self.assertEqual(state["decisions"][D1]["superseded_by"], D2)
        self.assertEqual(state["decisions"][D1]["chosen"], "Managed gateway")
        self.assertIsNone(state["decisions"][D2]["superseded_by"])

    def test_legacy_decisions_render_exactly_as_before(self):
        from test_views import _events  # noqa: PLC0415  the legacy link-to-spec fixture

        events = _events()
        before = render_decisions(fold_events(events))
        self.assertIn("chosen", before)
        self.assertNotIn("Question:", before)
        # The same legacy log next to a design decision renders the legacy blocks unchanged.
        log = Log(start=500)
        log.add("design.opened", {"design": DESIGN, "topic": "sample-topic"})
        log.add("decision.made", made())
        both = render_decisions(fold_events(events + log.events))
        self.assertTrue(both.startswith(before.rstrip("\n")))


ALPHA12_TYPES = {key: value for key, value in event_types.TYPES.items()
                 if key not in ("decision.made", "note.captured", "design.parked")}
ALPHA12_TYPES["design.opened"] = (("design", "id:design", True), ("slice", "id:slice", True), ("topic", "text", True))
ALPHA12_TYPES["question.opened"] = (("question", "id:question", True), ("slice", "id:slice", True),
                                    ("text", "text", True))
ALPHA12_KEYS = {key: value for key, value in schema.DATA_KEYS.items()
                if key not in ("decision.made", "note.captured", "design.parked")}
ALPHA12_KEYS.update({kind: tuple(field for field, _shape, _req in fields) for kind, fields in ALPHA12_TYPES.items()})
ALPHA12_KEYS["note.added"] = tuple(key for key in schema.NOTE_KEYS if key != "design")


def alpha12_reader():
    """The alpha.12 reader: its type table, with the same tolerance code."""
    return mock.patch.multiple(event_types, TYPES=ALPHA12_TYPES), mock.patch.dict(schema.DATA_KEYS, clear=True)


class OlderReader(unittest.TestCase):
    def setUp(self):
        schema.reset_skipped()
        self.addCleanup(schema.reset_skipped)

    def read_as_alpha12(self, text: str) -> list[dict]:
        types, keys = alpha12_reader()
        with types, keys:
            schema.DATA_KEYS.update(ALPHA12_KEYS)
            return load_jsonl(text)

    def test_new_types_and_fields_are_skipped_with_one_warning(self):
        slice_id = iid("slice", 1)
        log = Log()
        log.add("design.opened", {"design": DESIGN, "slice": slice_id, "topic": "sample-topic", "end_state": "x"})
        log.add("question.opened", {"question": QUESTION, "slice": slice_id, "design": DESIGN, "who": "platform owner",
                                    "text": "Where should the gateway run?"})
        log.add("decision.made", made())
        log.add("note.captured", {"design": DESIGN, "kind": "idea", "text": "Keep it simple."})
        log.add("design.parked", {"design": DESIGN, "where": "Gateway is decided."})
        note = note_event(200, design=DESIGN, captured_from="live-context", vendor="claude")
        note["after"] = log.last
        text = log.text() + json.dumps(note) + "\n"
        events = self.read_as_alpha12(text)
        self.assertEqual([event["type"] for event in events], ["design.opened", "question.opened", "note.added"])
        self.assertNotIn("end_state", events[0]["data"])
        self.assertNotIn("who", events[1]["data"])
        self.assertNotIn("design", events[2]["data"])
        state = fold_events(events)
        self.assertIn(DESIGN, state["designs"])
        self.assertEqual(state["questions"][QUESTION]["status"], "open")
        warning = schema.skipped_warning()
        for word in ("decision.made", "note.captured", "design.parked", "design.opened.end_state",
                     "question.opened.who", "note.added.design"):
            self.assertIn(word, warning)
        self.assertIsNone(schema.skipped_warning())

    def test_a_slice_less_design_line_is_refused_by_alpha12_and_read_by_alpha13(self):
        # The break the CHANGELOG states: alpha.11 and alpha.12 check the required fields of types they know.
        log = Log()
        log.add("design.opened", {"design": DESIGN, "topic": "sample-topic"})
        with self.assertRaises(SchemaError) as caught:
            self.read_as_alpha12(log.text())
        self.assertIn("missing data field slice", caught.exception.message)
        self.assertEqual(len(load_jsonl(log.text())), 1)


class Append(unittest.TestCase):
    def setUp(self):
        self.root = temp_dir()
        self.addCleanup(lambda: shutil.rmtree(self.root, ignore_errors=True))
        self.assertEqual(run(self.root, "init").returncode, 0)

    def test_decision_made_is_refused_by_append(self):
        out = run(self.root, "append", "decision.made", "--design", DESIGN, "--by", "design")
        self.assertEqual(out.returncode, 2)
        self.assertIn("written by its own engine word", out.stderr)
        event = Log().add("decision.made", made())
        out = run(self.root, "append", stdin=json.dumps(event))
        self.assertEqual(out.returncode, 2)
        self.assertIn("written by its own engine word", out.stderr)

    def test_design_writer_appends_notes_and_questions(self):
        out = run(self.root, "append", "note.captured", "--design", DESIGN, "--kind", "idea", "--text", "Keep it.",
                  "--by", "design")
        self.assertEqual(out.returncode, 0, out.stderr)
        out = run(self.root, "append", "question.opened", "--design", DESIGN, "--who", "platform owner",
                  "--text", "How long are access logs kept?", "--by", "design")
        self.assertEqual(out.returncode, 0, out.stderr)
        lines = (self.root / ".crav1-2" / "events.jsonl").read_text(encoding="utf-8").splitlines()
        self.assertEqual([json.loads(line)["by"] for line in lines], ["design", "design"])


if __name__ == "__main__":
    unittest.main()
