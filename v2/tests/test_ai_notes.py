"""The explain words and kept AI notes (2.0.0-alpha.41, C139 to C141, A10 D10).

explain-tech keep-note keeps the answer as one note under the AI notes folder, marked ai-summary, after a yes; with
in <slug> one note.marked (used_by spec <slug>) links it to the spec. Without keep-note, and for explain-code and
explain-system, nothing is written. Both setups; synthetic names only.
"""

from __future__ import annotations

import json
import unittest

import support  # noqa: F401  puts v2/ on sys.path before crav1_2 imports
from crav1_2 import known, names
from crav1_2.paths import system_rel
from known_support import CODE_FILE, CODE_TEXT, KnownCase
from ship_support import SLUG, commit_all, write
from support import snapshot
from test_add_show import run

EXPLAIN = "The gateway keeps a retry window: a failed pull is tried again for 30 minutes. token=abc123secretvalue9"
CALLER = "src/main.py"
CALLER_TEXT = ("import retry\n\n\ndef main():\n    retry.pull_again('feed')\n\n\n"
               "if __name__ == \"__main__\":\n    main()\n")


def changed(before: dict, after: dict) -> set[str]:
    return {path for path in set(before) | set(after) if before.get(path) != after.get(path)}


class AiNotesInside(KnownCase):
    beside = False

    def keep(self, *words: str, text: str = EXPLAIN) -> dict:
        return known.known_word(self.project, ["keep-note", *words, *self.where], {"text": text})

    def test_keep_note_writes_only_in_ai_notes_marked_ai_summary(self):
        before, log = snapshot(self.project), self.log_bytes()
        preview = self.keep("retry", "window")
        self.assertFalse(preview["wrote"])
        self.assertIn("Wrote nothing.", preview["text"])
        self.assertIn("explain-tech retry window keep-note", preview["ending"])
        self.assertEqual(snapshot(self.project), before)
        out = self.keep("retry", "window", "yes")
        self.assertTrue(out["wrote"])
        rel = out["path"]
        self.assertTrue(rel.startswith(names.AI_NOTES_DIR + "/"), rel)
        self.assertRegex(rel.rsplit("/", 1)[1], r"^\d{4}-\d{2}-\d{2}-retry-window\.md$")
        # Only the note: no event, no other file (the snapshot cache in the project folder aside).
        after = snapshot(self.project)
        self.assertEqual({path for path in changed(before, after) if not path.startswith(names.PROJECT_DIR + "/")},
                         {rel})
        self.assertEqual(self.log_bytes(), log)
        page = (self.project / rel).read_text(encoding="utf-8")
        self.assertIn("Marked: ai-summary.", page)
        self.assertIn("The gateway keeps a retry window", page)
        self.assertNotIn("abc123secretvalue9", page)
        self.assertIn("## Where this project uses it", page)
        self.assertIn(CODE_FILE, page)
        # Kept AI notes are only in the AI notes folder, and a later read cites them marked ai-summary.
        kept = [path for path in after if "ai-notes" in path]
        self.assertEqual(kept, [rel])
        read = self.read("gateway", "retry", "window")
        ours = [row for row in read["hits"]["sot"] if row["source"].startswith(rel)]
        self.assertTrue(ours)
        self.assertTrue(all(row.get("weak") == "ai-summary" for row in ours))
        self.assertIn("(ai-summary)", read["text"])
        # The same note again writes nothing more.
        again = self.keep("retry", "window", "yes")
        self.assertFalse(again["wrote"])
        self.assertEqual(snapshot(self.project), after)
        # Through the engine word, the text comes on stdin; yes with no text is refused.
        empty = run(self.project, "known", "keep-note", "kafka", "yes", *self.where, stdin="")
        self.assertEqual(empty.returncode, 2)
        self.assertIn("keep-note reads", empty.stderr)
        shown = run(self.project, "known", "keep-note", "kafka", "yes", *self.where,
                    stdin=json.dumps({"text": "Kafka is not used here yet."}))
        self.assertEqual(shown.returncode, 0, shown.stderr)
        self.assertTrue(json.loads(shown.stdout)["path"].startswith(names.AI_NOTES_DIR + "/"))

    def test_in_spec_links_by_event(self):
        preview = self.keep("retry", "window", "in", SLUG)
        self.assertFalse(preview["wrote"])
        self.assertEqual(preview["link"]["value"], f"spec {SLUG}")
        self.assertEqual(self.of("note.marked"), [])
        out = self.keep("retry", "window", "in", SLUG, "yes")
        self.assertEqual(out["appended"], ["note.marked"])
        note_id = out["path"].rsplit("/", 1)[1][:-3]
        marks = self.of("note.marked")
        self.assertEqual(marks, [{"note": note_id, "mark": "used_by", "value": f"spec {SLUG}"}])
        self.assertTrue(all(event.get("for") for event in self.events() if event["type"] == "note.marked"))
        self.assertIn(f"For spec: {SLUG}.", (self.project / out["path"]).read_text(encoding="utf-8"))
        # Linked once: the same words again append nothing.
        again = self.keep("retry", "window", "in", SLUG, "yes")
        self.assertEqual(again["appended"], [])
        self.assertEqual(len(self.of("note.marked")), 1)
        # A slug that is not a 2.0 spec is refused before anything is written.
        from crav1_2.errors import EngineError  # noqa: PLC0415

        with self.assertRaises(EngineError):
            self.keep("retry", "in", "no-such-spec", "yes")

    def test_ai_note_marked_without_note_added_passes_lint_and_folds(self):
        # 2.0.0-alpha.47 (rollup 3.22): a kept AI note is a file with no note.added; its note.marked still passes
        # lint and folds under the note's id.
        from crav1_2.fold import fold_events  # noqa: PLC0415
        from crav1_2.lint import lint_events  # noqa: PLC0415
        from crav1_2.repo import read_events  # noqa: PLC0415

        out = self.keep("retry", "window", "in", SLUG, "yes")
        note_id = out["path"].rsplit("/", 1)[1][:-3]
        events = read_events(self.project)
        self.assertEqual([event for event in events if event["type"] == "note.added"
                          and event["data"].get("note") == note_id], [])
        self.assertEqual(len([event for event in events if event["type"] == "note.marked"]), 1)
        self.assertEqual(lint_events(events, self.project), [])
        state = fold_events(events)
        self.assertEqual([(row["mark"], row["value"]) for row in state["marks"][note_id]],
                         [("used_by", f"spec {SLUG}")])
        self.assertNotIn(note_id, state["notes"])
        done = run(self.project, "lint")
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)

    def test_no_keep_note_writes_nothing(self):
        before, code = snapshot(self.project), snapshot(self.code)
        out = self.read("retry", "lens", "explain-tech")
        self.assertFalse(out["wrote"])
        self.assertEqual(out["primary"], ["code", "specs"])
        self.assertFalse(out["widened"])
        self.assertIn(f"{CODE_FILE}:1", " ".join(row["source"] for row in out["hits"]["code"]))
        self.assertTrue(out["hits"]["specs"])
        # A technology the code and specs do not name widens across the other areas.
        thin = self.read("glossary", "lens", "explain-tech")
        self.assertTrue(thin["widened"])
        # explain-system reads the system notes and glossary first, and names the specs they miss.
        write(self.project, {system_rel("components.md"): "# Components\n\n- gateway: the one way in.\n"})
        before, code = snapshot(self.project), snapshot(self.code)
        system = self.read("lens", "explain-system")
        self.assertEqual(system["areas"][:2], ["system", "glossary"])
        self.assertIn(f"Specs the system notes do not mention yet: {SLUG}.", system["text"])
        asked = self.read("gateway", "lens", "explain-system")
        self.assertFalse(asked["widened"])
        self.assertEqual(asked["areas"], ["system"])
        self.assertEqual(snapshot(self.project), before)
        self.assertEqual(snapshot(self.code), code)
        self.assertFalse((self.project / names.AI_NOTES_DIR).exists())

    def test_explain_code_writes_nothing(self):
        write(self.code, {CALLER: CALLER_TEXT})
        commit_all(self.code, "caller")
        write(self.code, {CODE_FILE: CODE_TEXT.replace("= 30", "= 45")})
        before, code = snapshot(self.project), snapshot(self.code)
        prefix = "sample-code:" if self.beside else ""
        walked = self.read(CALLER, "lens", "explain-code")
        steps = [row["source"] for row in walked["hits"]["code"]]
        # Run order: the entry point first, then the file's top-level steps in order.
        self.assertEqual(steps[0], f"{prefix}{CALLER}:8")
        self.assertEqual(steps[1:], [f"{prefix}{CALLER}:1", f"{prefix}{CALLER}:4"])
        self.assertIn("defines main", walked["text"])
        self.assertIn("The code hits are in run order", walked["text"])
        function = self.read("pull_again", "lens", "explain-code")
        kinds = [(row["kind"], row["source"]) for row in function["hits"]["code"]]
        self.assertEqual(kinds[0][0], "definition")
        self.assertIn(("call", f"{prefix}{CALLER}:5"), kinds)
        diff = self.read("diff", "lens", "explain-code")
        texts = " ".join(row["text"] for row in diff["hits"]["code"])
        self.assertIn(f"changed in {CODE_FILE}", texts)
        self.assertIn("adds: RETRY_WINDOW_MINUTES = 45", texts)
        for out in (walked, function, diff):
            self.assertFalse(out["wrote"])
            self.assertIn("Read-only: wrote nothing.", out["text"])
        self.assertEqual(snapshot(self.project), before)
        self.assertEqual(snapshot(self.code), code)


class AiNotesBeside(AiNotesInside):
    beside = True


if __name__ == "__main__":
    unittest.main()
