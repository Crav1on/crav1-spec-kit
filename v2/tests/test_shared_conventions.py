"""The shared conventions (C001), carried by link-notes: sources are the flat redacted text copies in a note's folder,
every capture passes the personal-data and secrets check first, questions are events with their ``Answered:`` line,
a contradicted line is a conflicting gap card and no stale mark, and a note a spec quotes gets one ``Used by`` mark.
Through the real capture and link-notes flow. Synthetic names only."""

from __future__ import annotations

import json
import subprocess
import unittest

import support  # noqa: F401  puts v2/ on sys.path before crav1_2 imports
from crav1_2 import names, paths
from crav1_2.fold import fold_events
from crav1_2.link_to_spec import link_to_spec
from crav1_2.repo import append_events, read_events, rebuild_views
from crav1_2.schema import validate_event
from support import V2
from test_add_show import body_of, run
from test_link import NOTE, SLUG, Repo, _event

USED_BY = {"mark": "used_by", "value": f"spec {SLUG}"}
CAPTURED = "2026-12-21-partner-mail"
MAIL_QUOTE = "The partner sends the weekly file before 06:00 on Monday."


def _marks(events: list[dict]) -> list[dict]:
    return [event["data"] for event in events if event["type"] == "note.marked"]


class UsedBy(Repo):
    def test_a_quoted_note_gets_used_by_once(self):
        result = self.drive([self.silent(), self.low("The weekly file can wait.")],
                            ["add-pointer", "accept-all", "close-all"])
        self.assertTrue(result["wrote"])
        # One line, one assumption and two answers quote the note: one mark, not four.
        self.assertEqual(_marks(result["events"]), [{"note": NOTE, **USED_BY}])
        state = fold_events(read_events(self.root))
        self.assertEqual([(row["mark"], row["value"]) for row in state["marks"][NOTE]], [("used_by", f"spec {SLUG}")])
        rebuild_views(self.root)
        page = (self.root / paths.note_rel(NOTE)).read_text(encoding="utf-8")
        self.assertIn(f"Used by: spec {SLUG}", page.splitlines())

    def test_an_answer_alone_marks_the_note(self):
        result = self.drive([self.silent(holds=[])], ["skip", "pick-some 2"])
        self.assertTrue(result["wrote"])
        self.assertEqual(_marks(result["events"]), [{"note": NOTE, **USED_BY}])

    def test_a_note_already_marked_gets_no_second_mark(self):
        append_events(self.root, [_event(40, "note.marked", {"note": NOTE, **USED_BY}, 40)])
        result = self.drive([self.silent()], ["add-pointer", "close-all"])
        self.assertTrue(result["wrote"])
        self.assertEqual(_marks(result["events"]), [])
        self.assertEqual(len(fold_events(read_events(self.root))["marks"][NOTE]), 1)

    def test_a_run_that_quotes_nothing_marks_nothing(self):
        result = self.drive([self.silent()], ["skip", "skip"])
        self.assertTrue(result["wrote"])
        self.assertEqual(_marks(result["events"]), [])
        self.assertNotIn(NOTE, fold_events(read_events(self.root))["marks"])


class SourcesAndSecrets(Repo):
    def test_a_captured_source_is_a_flat_redacted_copy_and_the_spec_quotes_its_note(self):
        for args in (["init", "-q", "-b", "main"], ["config", "user.name", "tester"],
                     ["config", "user.email", "tester@example.com"]):
            subprocess.run(["git", "-C", str(self.root), *args], check=True, capture_output=True)
        payload = {"title": "Partner mail", "date": "2026-12-21", "slug": "partner-mail",
                   "at": "2026-12-21T10:00:00+01:00",
                   "extractor": {"passages": [{"kind": "mail", "who": "person A", "quote": MAIL_QUOTE}]},
                   "originals": [{"name": "mail.md", "text": f"{MAIL_QUOTE}\napi_key=supersecretvalue123\n"}]}
        done = run(self.root, "add-to-sot", "from-mail", stdin=json.dumps(payload))
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        self.assertTrue(body_of(done)["wrote"])
        folder = self.root / names.SOT_DIR / CAPTURED
        self.assertEqual(sorted(path.name for path in folder.iterdir()), ["mail.md", "note.md"])
        copy = (folder / "mail.md").read_text(encoding="utf-8")
        self.assertIn(MAIL_QUOTE, copy)
        self.assertNotIn("supersecretvalue123", copy)
        item = self.silent(note=CAPTURED, passages=["p-001"], text=MAIL_QUOTE, holds=[])
        result = link_to_spec(self.root, [SLUG, f"note-{CAPTURED}"], self.finder([item]))
        for word in ("add-pointer",):
            if not result.get("ending"):
                result = link_to_spec(self.root, word.split(), {})
        self.assertTrue(result["wrote"])
        spec = self.spec_path().read_text(encoding="utf-8")
        self.assertIn(MAIL_QUOTE, spec)
        self.assertNotIn("supersecretvalue123", spec)
        self.assertNotIn("mail.md", spec)
        self.assertIn({"note": CAPTURED, **USED_BY}, _marks(result["events"]))


class SkillText(unittest.TestCase):
    def test_link_notes_carries_each_shared_convention(self):
        text = (V2 / "skills" / f"{names.SKILL_PREFIX}spec" / "references" / "link-notes.md").read_text(encoding="utf-8")
        section = text.split("## Shared conventions", 1)[1].split("\n## ", 1)[0]
        for words in ("A source is kept as its note's flat, redacted text copy in `crav1/sot/<YYYY-MM-DD-slug>/`",
                      "it never copies the source",
                      "Every capture runs the personal-data and secrets check before it writes",
                      "An open question is a `question.opened` event on the status page, never a spec line",
                      "An answer closes it with `question.answered`, whose `Answered:` line cites the fact.",
                      "A 1.x spec's `Pending:`, `Asked:` and `Answered:` lines are read as they are and never written.",
                      "no stale mark is written into a note",
                      "gets one `Used by: spec <slug>` mark (`note.marked`)",
                      "A note already marked for that spec gets no second one."):
            with self.subTest(words=words):
                self.assertIn(words, section)
        self.assertEqual(paths.note_rel(CAPTURED), f"{names.SOT_DIR}/{CAPTURED}/note.md")


if __name__ == "__main__":
    unittest.main()
