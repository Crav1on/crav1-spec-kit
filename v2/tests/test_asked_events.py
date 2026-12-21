"""asked.opened and asked.closed (2.0.0-alpha.29, A1 D15, decision 41): a question a captured source asks of the
user. Synthetic data only."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import unittest

import support  # noqa: F401  puts v2/ on sys.path before crav1_2 imports
from crav1_2 import ids
from crav1_2.errors import SchemaError
from crav1_2.event_types import CREATES, TYPES
from crav1_2.fold import fold_events
from crav1_2.paths import PROJECT_DIR
from crav1_2.schema import validate_event
from support import SOT, V2, temp_dir

QUESTION = "Can you confirm the retry window is 15 minutes?"


def run(repo, *args, stdin=None):
    env = {**os.environ, "PYTHONPATH": str(V2)}
    return subprocess.run([sys.executable, "-X", "utf8", "-m", "crav1_2", *args], cwd=repo, input=stdin, text=True,
                          capture_output=True, env=env, timeout=120)


def ok(result):
    assert result.returncode == 0, result.stderr
    return json.loads(result.stdout)


class AskedEvents(unittest.TestCase):
    def setUp(self):
        self.root = temp_dir()
        self.addCleanup(lambda: shutil.rmtree(self.root, ignore_errors=True))
        subprocess.run(["git", "init", "-q"], cwd=self.root, check=True)
        subprocess.run(["git", "config", "user.name", "Alex Example"], cwd=self.root, check=True)
        subprocess.run(["git", "config", "user.email", "alex@example.com"], cwd=self.root, check=True)
        ok(run(self.root, "init"))

    def capture(self):
        payload = {"title": "Retry window", "date": "2026-11-20", "slug": "retry-window", "extractor": {"passages": [
            {"kind": "chat", "who": "person B", "quote": "The import retries three times."},
            {"kind": "chat", "who": "person B", "quote": QUESTION, "asked": True}]}}
        return ok(run(self.root, "add-to-sot", "from-chat", "verbose", stdin=json.dumps(payload)))

    def events(self):
        text = (self.root / PROJECT_DIR / "events.jsonl").read_text(encoding="utf-8")
        return [json.loads(line) for line in text.splitlines() if line.strip()]

    def test_question_to_user_becomes_asked_opened(self):
        result = self.capture()
        asked = [event for event in self.events() if event["type"] == "asked.opened"]
        self.assertEqual(len(asked), 1)
        data = asked[0]["data"]
        self.assertTrue(ids.is_id(data["asked"], "asked"))
        self.assertEqual((data["text"], data["who"], data["note"], data["passage"]),
                         (QUESTION, "person B", result["note_id"], "p-002"))
        self.assertTrue(asked[0]["for"])  # every event carries a non-empty for
        # The mark is not a passage field: the note keeps its passages as before.
        note = next(event for event in self.events() if event["type"] == "note.added")["data"]
        self.assertNotIn("asked", note["passage_list"][1])
        refused = run(self.root, "add-to-sot", "from-chat", stdin=json.dumps({"extractor": {"passages": [
            {"who": "person B", "quote": "Is it fine?", "asked": "yes"}]}}))
        self.assertEqual(refused.returncode, 2)
        self.assertIn("asked on passage 1 is true or left out", refused.stderr)

    def test_asked_shows_in_index(self):
        result = self.capture()
        index = (self.root / SOT / "index.md").read_text(encoding="utf-8")
        self.assertIn("## Asked of you", index)
        self.assertIn(f'person B: "{QUESTION}"', index)
        self.assertIn(f"({result['note_id']}/note.md#p-002)", index)
        self.assertLess(index.index("## Asked of you"), index.index("## Notes"))
        shown = ok(run(self.root, "show-sot"))
        self.assertIn(QUESTION, shown["text"])

    def test_asked_closed_answered_or_skipped(self):
        self.capture()
        asked = next(event for event in self.events() if event["type"] == "asked.opened")["data"]["asked"]
        bad = run(self.root, "append", "asked.closed", "--asked", asked, "--how", "later", "--by", "engine")
        self.assertEqual(bad.returncode, 2)
        self.assertIn("answered or skipped", bad.stderr)
        ok(run(self.root, "append", "asked.closed", "--asked", asked, "--how", "answered", "--by", "engine"))
        state = fold_events(self.events())
        self.assertEqual(state["asked"][asked]["status"], "answered")
        ok(run(self.root, "rebuild-views"))  # append writes the log only, as for every other type
        index =(self.root / SOT / "index.md").read_text(encoding="utf-8")
        self.assertNotIn("## Asked of you", index)
        # skipped closes it too.
        other = ids.new_id("asked")
        state = fold_events(self.events() + [
            {"v": 1, "id": "01KAAAAAAAAAAAAAAAAAAAAAAA", "at": "2026-12-21T10:00:00Z", "by": "engine",
             "type": "asked.opened", "data": {"asked": other, "text": "Who owns the alert?", "who": "person A"}},
            {"v": 1, "id": "01KAAAAAAAAAAAAAAAAAAAAAAB", "at": "2026-12-21T10:01:00Z", "by": "engine",
             "type": "asked.closed", "data": {"asked": other, "how": "skipped"}}])
        self.assertEqual(state["asked"][other]["status"], "skipped")

    def test_the_types_are_wired(self):
        self.assertEqual(ids.KINDS["asked"], "AQ")
        self.assertEqual(CREATES["asked.opened"], ("asked", "asked"))
        self.assertEqual([key for key, _shape, required in TYPES["asked.opened"] if required], ["asked", "text", "who"])
        self.assertEqual([key for key, _shape, required in TYPES["asked.closed"] if required], ["asked", "how"])
        with self.assertRaises(SchemaError):
            validate_event({"v": 1, "id": "01KAAAAAAAAAAAAAAAAAAAAAAA", "at": "2026-12-21T10:00:00Z", "by": "engine",
                            "type": "asked.opened", "data": {"asked": ids.new_id("asked"), "text": "Why?",
                                                             "who": "person A", "passage": "3"}})


if __name__ == "__main__":
    unittest.main()
