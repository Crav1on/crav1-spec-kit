"""The glossary words (2.0.0-alpha.42, C142, A10 D9): look-up and research-terms.

The glossary is one system notes page, written only through ``system_notes.write_system_page``, rows in sorted place
by term. look-up widens to the notes, specs, system notes and code when the glossary has no row; as-file writes only
the git-ignored working copy. research-terms captures a meaning as a note first, then adds the row with that note as
its source. A glossary gap never becomes a question. Both setups; synthetic names only.
"""

from __future__ import annotations

import json
import re
import unittest
from pathlib import Path
from unittest import mock

import support  # noqa: F401  puts v2/ on sys.path before crav1_2 imports
from crav1_2 import glossary, names, paths, system_notes
from known_support import KnownCase
from ship_support import git
from support import V2, snapshot

CACHE = f"{names.PROJECT_DIR}/snapshot.json"
MEANING = {"term": "cutoff", "meaning": "The hour after which a feed waits for the next night.", "from": "chat",
           "source": "person A", "quote": "The cutoff is the hour after which a feed waits for the next night."}


def changed(before: dict, after: dict) -> set[str]:
    return {path for path in set(before) | set(after) if before.get(path) != after.get(path)} - {CACHE}


class GlossaryInside(KnownCase):
    beside = False

    def look(self, *words: str) -> dict:
        return glossary.glossary_word(self.project, ["look-up", *words, *self.where])

    def research(self, *words: str, meanings: list[dict] | None = None) -> dict:
        payload = {"meanings": meanings} if meanings is not None else None
        return glossary.glossary_word(self.project, ["research", *words, *self.where], payload)

    def events(self) -> list[dict]:
        path = self.project / names.PROJECT_DIR / "events.jsonl"
        return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]

    def questions(self) -> int:
        return sum(1 for event in self.events() if event["type"] == "question.opened")

    def page(self) -> str:
        return (self.project / glossary.GLOSSARY).read_text(encoding="utf-8")

    def test_glossary_written_only_through_system_notes(self):
        real = system_notes.write_system_page
        calls = []

        def spy(repo, name, body, *, kind="page"):
            calls.append((name, kind))
            return real(repo, name, body, kind=kind)

        meanings = [MEANING, {**MEANING, "term": "Zeta feed", "meaning": "The last feed of the night.",
                              "quote": "The zeta feed is the last feed of the night."}]
        with mock.patch.object(system_notes, "write_system_page", spy):
            out = self.research("cutoff, zeta feed, alpha batch", "yes", meanings=meanings)
        self.assertTrue(out["wrote"], out)
        self.assertEqual(calls, [(glossary.GLOSSARY, "page")])
        # Every row in sorted place by term; the fixture's row with no source is marked to be researched.
        terms = [glossary.parse_row(line)["term"] for line in self.page().splitlines() if line.startswith("- ")]
        self.assertEqual(terms, ["alpha batch", "cutoff", "Retry window", "Zeta feed"])
        rows = {glossary.key(row["term"]): row for row in glossary.read_page(self.project)[1]}
        self.assertEqual(rows["alpha batch"]["meaning"], glossary.RESEARCH)
        self.assertIsNone(rows["retry window"]["source"])
        self.assertIn("- **Retry window**: how long a failed pull is tried again. (to be researched)", self.page())
        # No other engine module spells the glossary page or writes it.
        for path in sorted((V2 / "crav1_2").glob("*.py")):
            text = path.read_text(encoding="utf-8")
            if path.name != "known.py":
                self.assertNotRegex(text, r"[\"']glossary\.md[\"']", path.name)
        source = (V2 / "crav1_2" / "glossary.py").read_text(encoding="utf-8")
        self.assertNotRegex(source, r"guarded_write\(project, GLOSSARY")
        self.assertEqual(len(re.findall(r"write_system_page\(", source)), 1)

    def test_glossary_gap_produces_no_question(self):
        before = self.questions()
        gap = self.look("nightly", "cutoff")
        self.assertTrue(gap["widened"])
        self.assertIn(glossary.NO_QUESTION, gap["text"])
        self.assertIn("research-terms nightly cutoff", gap["ending"])
        self.assertNotIn("question", gap["ending"].replace("research-terms", ""))
        preview = self.research("nightly cutoff")
        self.assertFalse(preview["wrote"])
        out = self.research("nightly cutoff", "yes")
        self.assertTrue(out["wrote"])
        self.assertEqual(out["changed"], ["nightly cutoff"])
        self.assertIn("- **nightly cutoff**: to be researched.", self.page())
        # The whole glossary with a row to be researched: still no question, only the research word.
        whole = self.look()
        self.assertIn("research-terms", whole["ending"])
        self.assertEqual(self.questions(), before)

    def test_as_file_writes_only_glossary_list(self):
        before = snapshot(self.project)
        plain = self.look()
        self.assertFalse(plain["wrote"])
        self.assertEqual(changed(before, snapshot(self.project)), set())
        out = self.look("as-file")
        self.assertTrue(out["wrote"])
        self.assertEqual(out["paths"], [paths.GLOSSARY_LIST])
        self.assertEqual(changed(before, snapshot(self.project)), {paths.GLOSSARY_LIST})
        written = (self.project / paths.GLOSSARY_LIST).read_text(encoding="utf-8")
        self.assertIn("**Retry window**", written)
        self.assertNotIn("Wrote", written)
        # The working copy is git-ignored, so the work tree stays clean.
        self.assertEqual(git(self.project, "check-ignore", paths.GLOSSARY_LIST).strip(), paths.GLOSSARY_LIST)
        # One term, through the engine word as the skill runs it: still only the working copy.
        again = snapshot(self.project)
        shown = self.cli("glossary", "look-up", "gateway", "as-file")
        self.assertEqual(shown["paths"], [paths.GLOSSARY_LIST])
        self.assertEqual(changed(again, snapshot(self.project)), {paths.GLOSSARY_LIST})

    def test_research_meaning_captured_as_note_first(self):
        real = system_notes.write_system_page
        seen = []

        def spy(repo, name, body, *, kind="page"):
            # The note is on disk and on the log before the glossary row is written.
            notes = [event for event in self.events() if event["type"] == "note.added"]
            seen.append([event["data"]["note"] for event in notes])
            return real(repo, name, body, kind=kind)

        preview = self.research("cutoff", meanings=[MEANING])
        self.assertFalse(preview["wrote"])
        self.assertIn("capture 1 note through add-to-sot", preview["text"])
        before = snapshot(self.project)
        with mock.patch.object(system_notes, "write_system_page", spy):
            out = self.research("cutoff", "yes", meanings=[MEANING])
        self.assertTrue(out["wrote"])
        [note] = out["notes"]
        self.assertTrue((self.project / note).is_file())
        note_id = note.split("/")[-2]
        self.assertEqual(seen, [[*seen[0][:-1], note_id]])
        row = glossary.find(glossary.read_page(self.project)[1], "cutoff")
        self.assertEqual(row["source"], note)
        self.assertEqual(row["meaning"], MEANING["meaning"].rstrip("."))
        self.assertIn(MEANING["quote"], (self.project / note).read_text(encoding="utf-8"))
        self.assertEqual(changed(before, snapshot(self.project)) - {note, glossary.GLOSSARY}
                         - {path for path in snapshot(self.project) if path.startswith(names.SOT_DIR + "/")
                            and not path.startswith(names.SYSTEM_DIR)}
                         - {f"{names.PROJECT_DIR}/events.jsonl"}, set())
        # A row whose meaning a source states is never rewritten: no note, no change, and it says so.
        page = self.page()
        other = {**MEANING, "meaning": "Something else.", "quote": "The cutoff is something else."}
        again = self.research("cutoff", "yes", meanings=[other])
        self.assertEqual((again["settled"], again["notes"], again["changed"]), (["cutoff"], [], []))
        self.assertIn("Not rewritten", again["text"])
        self.assertEqual(self.page(), page)
        # A capture that is refused writes neither the note nor the row.
        bad = {**MEANING, "term": "batch", "source": "person A", "quote": "x" * 401}
        with self.assertRaises(Exception):
            self.research("batch", "yes", meanings=[bad])
        self.assertEqual(self.page(), page)

    def test_look_up_widens_when_no_row(self):
        out = self.look("gateway")
        self.assertTrue(out["widened"])
        self.assertIsNone(out["row"])
        self.assertIn("system", out["areas"])
        first = out["text"].splitlines()[2]
        self.assertTrue(first.startswith("The glossary has no row for gateway, so the answer widened to the notes, "
                                         "specs, system notes and code: "), first)
        for area in out["areas"]:
            for row in out["hits"][area]:
                self.assertIn(f"`{row['source']}`", out["text"])
        self.assertFalse(out["wrote"])
        # A row answers from the glossary, with where else it is used, and does not widen.
        row = self.look("retry", "window")
        self.assertFalse(row["widened"])
        self.assertEqual(row["row"]["term"], "Retry window")
        self.assertIn("marked to be researched", row["text"])
        self.assertIn("Where else it is used:", row["text"])
        # Nothing mentions it anywhere: said in one line, still no question.
        none = self.look("zzqx")
        self.assertIn("and they do not mention it either.", none["text"])


class GlossaryBeside(GlossaryInside):
    beside = True


if __name__ == "__main__":
    unittest.main()
