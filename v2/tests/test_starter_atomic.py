"""The starter's yes is all or nothing, the preview refuses what the yes refuses with the same words, a refusal
names the real problem, the preview shows redacted lines as written, and a rerun drops nothing in silence
(2.0.0-alpha.19). Every repo is built in the test."""

from __future__ import annotations

import json
import shutil
import unittest
from unittest import mock

import support  # noqa: F401  puts v2/ on sys.path before crav1_2 imports
from crav1_2.errors import EngineError
from crav1_2.paths import EVENT_LOGS, SETTINGS, note_rel
from test_add_show import body_of, run
from test_starter_repos import CODE, QUOTE, make_repo

from support import CONTENT, snapshot, temp_dir

SECRET = "Zq7Kw2Lp" * 5
DOC = f"# Ops\nThe service restarts nightly.\nDB_PASSWORD={SECRET}\nThe edge host is 8.8.4.4 today.\n"


def note(**over) -> dict:
    data = {"slug": "ops", "title": "Ops", "kinds": ["document"],
            "passages": [{"kind": "document", "who": "ops page", "quote": "The service restarts nightly."}],
            "know": [{"heading": "Restarts", "body": "Nightly.", "cites": [0]}]}
    data.update(over)
    return data


class Base(unittest.TestCase):
    def setUp(self):
        self.parent = temp_dir()
        self.addCleanup(lambda: shutil.rmtree(self.parent, ignore_errors=True))
        self.root = self.parent / "sample"
        make_repo(self.root, {"docs/ops.md": DOC, "src/Sample.App/Program.cs": CODE})
        self.assertEqual(run(self.root, "init").returncode, 0)

    def payload(self, **over) -> dict:
        data = {"paths": ["."], "date": "2026-12-12",
                "verdicts": [{"path": "docs/", "verdict": "store", "reason": "how the service is run"}],
                "notes": [note(), {"slug": "code-read", "title": "Code", "kinds": ["fact"],
                                   "passages": [{"path": "src/Sample.App/Program.cs", "lines": "L1", "quote": QUOTE}]}],
                "decisions": [{"note": "ops", "passage": 1, "question": "When does the service restart?",
                               "chosen": "nightly", "why": "Quiet hours"}],
                "answers": {"1": "secret", "A1": "keep once"}}
        data.update(over)
        return data

    def apply(self, payload: dict, *words: str):
        return run(self.root, "starter", "apply", *words, stdin=json.dumps(payload))

    def tree(self) -> dict:
        return {rel: data for rel, data in snapshot(self.root).items() if not rel.startswith(".git/")}

    def events(self) -> list[dict]:
        return [json.loads(line) for line in (self.root / EVENT_LOGS[0]).read_text().splitlines() if line.strip()]


class AllOrNothing(Base):
    def test_a_failure_at_any_placement_step_leaves_the_tree_and_the_log_as_they_were(self):
        from crav1_2 import starter_write  # noqa: PLC0415
        from crav1_2.starter_apply import apply_word  # noqa: PLC0415

        real = starter_write.guarded_write
        for fail_at in (1, 2, 3, 5, 99):  # a copy, the records, the views, the last write, the event append
            before = self.tree()
            calls = {"n": 0}

            def flaky(repo, rel, data, fail_at=fail_at):
                calls["n"] += 1
                if calls["n"] == fail_at:
                    raise OSError("disk full")
                return real(repo, rel, data)

            def no_append(*_args, **_kwargs):
                raise OSError("log locked")

            with mock.patch.object(starter_write, "guarded_write", flaky), \
                    mock.patch.object(starter_write, "append_events", no_append):
                with self.assertRaises(EngineError) as caught:
                    apply_word(self.root, ["yes"], self.payload())
            message = caught.exception.message
            self.assertIn("all of it is undone", message, fail_at)
            self.assertRegex(message, r"The log had (\d+) lines before and has \1 now\.")
            self.assertEqual(self.tree(), before, fail_at)
        # With nothing failing, the same plan writes, and the count is in the summary.
        done = body_of(self.apply(self.payload(), "yes"))
        self.assertRegex(done["text"], r"Events appended to the log: \d+")

    def test_a_failure_on_a_project_that_was_never_initialized_removes_everything_it_made(self):
        from crav1_2 import starter_write  # noqa: PLC0415
        from crav1_2.paths import PROJECT_DIR  # noqa: PLC0415
        from crav1_2.starter_apply import apply_word  # noqa: PLC0415

        shutil.rmtree(self.root / PROJECT_DIR)
        shutil.rmtree(self.root / CONTENT)
        before = self.tree()
        with mock.patch.object(starter_write, "append_events", side_effect=OSError("log locked")):
            with self.assertRaises(EngineError):
                apply_word(self.root, ["yes"], self.payload())
        self.assertEqual(self.tree(), before)
        self.assertFalse((self.root / PROJECT_DIR).exists())
        self.assertFalse((self.root / CONTENT).exists())


class SameRefusals(Base):
    def test_the_preview_and_the_yes_refuse_a_bad_plan_with_the_same_words(self):
        cases = [
            (note(know=[{"heading": "Restarts"}]), "the know block 1 in note ops has no body (it needs heading and body)."),
            (note(passages=[{"kind": "document", "who": "ops page", "quote": ""}], know=[]),
             "the quote of passage 1 in note ops is empty."),
            (note(passages=[{"kind": "document", "who": "ops page", "quote": "one\ntwo"}], know=[]),
             "the quote of passage 1 in note ops has a line break."),
        ]
        before = self.tree()
        for bad, words in cases:
            payload = self.payload(notes=[bad], decisions=[])
            preview, yes = self.apply(payload), self.apply(payload, "yes")
            self.assertEqual(preview.returncode, 2, words)
            self.assertIn(words, preview.stderr)
            self.assertEqual(preview.stderr, yes.stderr)
            self.assertNotIn("single line", preview.stderr)
        pointless = self.payload(decisions=[{"note": "ops", "passage": 9, "question": "Q?", "chosen": "a", "why": "b"}])
        preview, yes = self.apply(pointless), self.apply(pointless, "yes")
        self.assertEqual(preview.stderr, yes.stderr)
        self.assertIn("names its note slug and passage number", yes.stderr)
        self.assertEqual(self.tree(), before)

    def test_add_to_sot_names_the_same_problems(self):
        payload = {"title": "Ops", "date": "2026-12-12", "slug": "ops", "extractor": {
            "passages": [{"kind": "document", "who": "ops page", "quote": " "}]}}
        refused = run(self.root, "add-to-sot", "from-document", stdin=json.dumps(payload))
        self.assertIn("Refused: the quote of passage 1 in note ops is empty.", refused.stderr)


class RedactedLines(Base):
    def test_the_preview_shows_each_changed_line_as_written_and_never_the_value(self):
        raw = self.apply(self.payload())
        text = body_of(raw)["text"]
        self.assertIn("Lines the yes changes, as it writes them:\n- docs/ops.md L3: DB_PASSWORD=[redacted: secret]\n",
                      text)
        self.assertNotIn(SECRET, raw.stdout + raw.stderr)


class NothingDropped(Base):
    def test_a_rerun_keeps_decisions_and_address_answers_once(self):
        body_of(self.apply(self.payload(), "yes"))
        made = [event for event in self.events() if event["type"] == "decision.made"]
        self.assertEqual(len(made), 1)
        # Nothing changed: keep once is asked again, the decision is already recorded, the answer is applied once.
        again = body_of(self.apply(self.payload(answers={"1": "secret"})))
        self.assertIn("Unchanged, skipped: 2 notes", again["text"])
        self.assertIn("Already recorded: 1 decision", again["text"])
        self.assertIn(f"A1. 8.8.4.4 at {note_rel('2026-12-12-ops', 'ops.md')} L4", again["text"])
        answered = self.payload(answers={"1": "secret", "A1": "allow address"})
        body_of(self.apply(answered, "yes"))
        self.assertEqual(len([event for event in self.events() if event["type"] == "decision.made"]), 1)
        self.assertIn('"8.8.4.4"', (self.root / SETTINGS).read_text(encoding="utf-8"))
        third = body_of(self.apply(answered))
        self.assertNotIn("A1.", third["text"])  # on the allow list now

    def test_a_decision_whose_note_is_already_written_is_still_recorded(self):
        body_of(self.apply(self.payload(decisions=[]), "yes"))  # as if an earlier yes stopped before the decision
        again = body_of(self.apply(self.payload()))
        self.assertIn("Decisions to write (1):", again["text"])
        body_of(self.apply(self.payload(), "yes"))
        made = [event["data"] for event in self.events() if event["type"] == "decision.made"]
        self.assertEqual([item["source"] for item in made], ["2026-12-12-ops#p-001"])


if __name__ == "__main__":
    unittest.main()
