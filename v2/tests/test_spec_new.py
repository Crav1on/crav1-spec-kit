"""spec new-spec (2.0.0-alpha.31): one sentence, at most 7 questions, one SoT note, one 2.0 spec.

Synthetic names only.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import unittest

import support  # noqa: F401  puts v2/ on sys.path before crav1_2 imports
from crav1_2 import names as kit_names  # noqa: E402
from crav1_2.errors import EngineError, PathGuardError
from crav1_2.fold import fold_events
from crav1_2.paths import guarded_spec_create, guarded_write
from crav1_2.repo import init_repo, read_events
from crav1_2.spec_new import MAX_QUESTIONS, is_2_0_spec, new_spec
from crav1_2.spec_views import STATUS_LINK

from support import SOT, SPECS, V2, remove, snapshot, temp_dir

SLUG = "partner-feed"
SENTENCE = "Partner B gets the weekly file over the secure channel."


def payload(answers: int = 2, **over) -> dict:
    rows = [{"question": f"Which window does partner B use for file {n}?", "answer": f"The Monday window, file {n}."}
            for n in range(1, answers + 1)]
    body = {
        "sentence": SENTENCE,
        "title": "Partner B weekly file",
        "answers": rows,
        "sections": {
            "Goals": [{"text": "Send the weekly file in the Monday window.", "from": [1]}],
            "Constraints": [{"text": "The file stays on the secure channel.", "from": [0, 1]}],
        },
    }
    body.update(over)
    return body


class Base(unittest.TestCase):
    def setUp(self):
        self.root = temp_dir()
        self.addCleanup(lambda: remove(self.root))
        for args in (["init", "-q", "-b", "main"], ["config", "user.name", "Alex Example"],
                     ["config", "user.email", "alex@example.com"]):
            subprocess.run(["git", "-C", str(self.root), *args], check=True, capture_output=True)
        init_repo(self.root)

    def spec(self, slug: str = SLUG) -> str:
        return (self.root / SPECS / slug / "spec.md").read_text(encoding="utf-8")


class NewSpec(Base):
    def test_one_sentence_writes_spec_with_at_most_7_questions(self):
        before = snapshot(self.root)
        preview = new_spec(self.root, [SLUG], payload(MAX_QUESTIONS))
        self.assertFalse(preview["wrote"])
        self.assertEqual(preview["questions"], 7)
        self.assertEqual(snapshot(self.root), before, "without yes nothing is written")
        done = new_spec(self.root, [SLUG, "yes"], payload(MAX_QUESTIONS))
        self.assertTrue(done["wrote"])
        text = self.spec()
        self.assertTrue(text.startswith("# Partner B weekly file\n"))
        self.assertIn(STATUS_LINK, text.splitlines())
        self.assertIn(SENTENCE, text, "with no Problem section the sentence is the problem")
        self.assertNotIn("person A signs in", text, "the template's sample checks are not copied")
        self.assertTrue(is_2_0_spec(self.root, SLUG))
        slices = [event for event in read_events(self.root) if event["type"] == "slice.created"]
        self.assertEqual([event["data"]["slug"] for event in slices], [SLUG])
        self.assertTrue(all(event.get("for") for event in read_events(self.root)), "every event has a for")
        # A one-sentence spec with no question at all is fine too.
        alone = new_spec(self.root, ["weekly-alert", "yes"], {"sentence": "Person A gets the expiry alert early."})
        self.assertTrue(alone["wrote"])
        self.assertIn("Person A gets the expiry alert early.", self.spec("weekly-alert"))

    def test_eight_questions_refused(self):
        before = snapshot(self.root)
        with self.assertRaises(EngineError) as caught:
            new_spec(self.root, [SLUG, "yes"], payload(8))
        self.assertIn("at most 7 questions", caught.exception.message)
        self.assertEqual(snapshot(self.root), before)
        with self.assertRaises(EngineError) as bad:
            new_spec(self.root, ["Not_A_Slug", "yes"], payload(1))
        self.assertIn("not a spec slug", bad.exception.message)
        with self.assertRaises(EngineError) as section:
            new_spec(self.root, [SLUG, "yes"], payload(1, sections={"Open questions": ["Who?"]}))
        self.assertIn("no section Open questions", section.exception.message)
        self.assertEqual(snapshot(self.root), before)

    def test_sentence_and_answers_are_one_sot_note(self):
        done = new_spec(self.root, [SLUG, "yes"], payload(3))
        notes = [event for event in read_events(self.root) if event["type"] == "note.added"]
        self.assertEqual(len(notes), 1)
        data = notes[0]["data"]
        self.assertEqual(data["kinds"], ["session"])
        self.assertEqual(data["note"], done["note_id"])
        quotes = [row["quote"] for row in data["passage_list"]]
        self.assertEqual(quotes[0], SENTENCE)
        self.assertEqual([row["id"] for row in data["passage_list"]], ["p-001", "p-002", "p-003", "p-004"])
        self.assertEqual(data["passage_list"][1]["answers"], "Which window does partner B use for file 1?")
        self.assertTrue((self.root / SOT / done["note_id"] / "note.md").is_file())

    def test_spec_lines_link_to_note_passages(self):
        done = new_spec(self.root, [SLUG, "yes"], payload(2))
        note = done["note_id"]
        text = self.spec()
        self.assertIn(f"- Send the weekly file in the Monday window. ([p-002](../../sot/{note}/note.md#p-002))", text)
        self.assertIn(f"([p-001](../../sot/{note}/note.md#p-001), [p-002](../../sot/{note}/note.md#p-002))", text)
        # Every link resolves from the spec folder to the note page.
        folder = self.root / SPECS / SLUG
        for target in {part.split(")")[0].split("#")[0] for part in text.split("](")[1:] if "note.md" in part}:
            self.assertTrue((folder / target).resolve().is_file(), target)

    def test_existing_slug_refused(self):
        new_spec(self.root, [SLUG, "yes"], payload(1))
        before = snapshot(self.root)
        with self.assertRaises(EngineError) as caught:
            new_spec(self.root, [SLUG, "yes"], payload(1))
        self.assertIn("already exists", caught.exception.message)
        self.assertEqual(snapshot(self.root), before)
        # A 1.x folder with other files is refused too, and the guard refuses on its own.
        old = self.root / SPECS / "old-feed"
        old.mkdir(parents=True)
        (old / "plan.md").write_text("# Plan\n", encoding="utf-8")
        with self.assertRaises(EngineError) as folder:
            new_spec(self.root, ["old-feed", "yes"], payload(1))
        self.assertIn("already holds plan.md", folder.exception.message)
        with self.assertRaises(PathGuardError):
            guarded_spec_create(self.root, "fresh-feed", "# Fresh\n\nNo status line.\n")
        with self.assertRaises(PathGuardError):
            guarded_write(self.root, f"{SPECS}/fresh-feed/spec.md", b"# Fresh\n")
        self.assertFalse((self.root / SPECS / "fresh-feed").exists())

    def test_offers_new_branch_without_running_it(self):
        done = new_spec(self.root, [SLUG, "yes"], payload(1))
        self.assertTrue(done["ending"].startswith("Run next:"))
        self.assertIn(f"`{kit_names.COMMAND_PREFIX}ship new-branch {SLUG}`", done["ending"])
        self.assertEqual(sum(line.startswith("Also recorded:") for line in done["ending"].splitlines()), 1)
        state = fold_events(read_events(self.root))
        self.assertEqual(state["branches"], {}, "no branch.created")
        heads = subprocess.run(["git", "-C", str(self.root), "branch", "--list"], capture_output=True, text=True)
        self.assertNotIn("feat/", heads.stdout)
        # The CLI word reads the same payload on stdin.
        cli = subprocess.run(
            [sys.executable, "-X", "utf8", "-m", "crav1_2", "spec", "new-spec", "other-feed", "repo", str(self.root)],
            input=json.dumps(payload(1)), capture_output=True, text=True, env={**os.environ, "PYTHONPATH": str(V2)})
        self.assertEqual(cli.returncode, 0, cli.stderr)
        self.assertFalse(json.loads(cli.stdout)["wrote"])
        self.assertFalse((self.root / SPECS / "other-feed").exists())


if __name__ == "__main__":
    unittest.main()
