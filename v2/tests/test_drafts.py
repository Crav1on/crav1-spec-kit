"""The draft words (2.0.0-alpha.35, decision 34): draft-questions, draft-reply, research-request.

A draft is plain text for a person outside the kit: it says feature, names no kit word, task handle, kit id or kit
path, and passes the shared posted-text check. It is printed, never sent, and no file is written. Synthetic names
only; no host is called.
"""

from __future__ import annotations

import json
import re
import unittest

import support  # noqa: F401  puts v2/ on sys.path before crav1_2 imports
from crav1_2 import ids, names
from crav1_2.errors import EngineError
from crav1_2.repo import append_events, read_events
from crav1_2.review_post import _kit_paths, plain_problems
from support import snapshot
from test_question_words import SLUG, QuestionCase, event, run

KIND_HANDLE = re.compile(r"\b(?:" + "|".join(sorted(set(ids.KINDS.values()), key=len, reverse=True))
                         + r")-[0-9A-Z]{4,}\b")
KIT_ID = re.compile(r"\b[a-z]+_[0-9A-Z]{26}\b")


class DraftCase(QuestionCase):
    def setUp(self):
        super().setUp()
        # Kit wording in a question, as the kit itself writes it: the draft must say it plainly.
        self.kitty = ids.new_id("question")
        append_events(self.root, [event("question.opened", {
            "question": self.kitty, "slice": self.slice, "who": "person B",
            "text": f"Does spec {SLUG} need T2 before the import? See {names.SPECS_DIR}/{SLUG}/spec.md "
                    f"[src: F-0001] and {ids.handle(self.window)}; the slice waits on the handover."})])

    def assert_plain(self, text: str) -> None:
        self.assertEqual(plain_problems(text), [], text)
        self.assertIsNone(KIND_HANDLE.search(text), text)
        self.assertIsNone(KIT_ID.search(text), text)
        self.assertIsNone(re.search(r"(?<![\w-])T\d+(?![\w-])", text), text)
        for path in _kit_paths():
            self.assertNotIn(path, text)


class DraftQuestions(DraftCase):
    def test_draft_questions_passes_posted_text_check(self):
        for form in ("as-mail", "as-agenda", "as-chat"):
            with self.subTest(form=form):
                out = self.q("draft", SLUG, form)
                self.assertFalse(out["wrote"])
                self.assertEqual(out["to"], "person B")
                draft = out["draft"]
                self.assert_plain(draft)
                self.assertIn("Feed intake feature", draft)
                self.assertIn("Which upload window does partner A use for the daily feed?", draft)
                self.assertIn("Does feature Feed intake need one step before the import?", draft)
                self.assertIn("the feature waits on the hand-off notes", draft)
                self.assertIn("Nothing was sent and no file was written.", out["text"])
        mail = self.q("draft", SLUG, "as-mail")["draft"]
        self.assertTrue(mail.startswith("Subject: Open questions about the Feed intake feature\n\nHello person B,"))
        self.assertIn("1. Which upload window", mail)
        agenda = self.q("draft", SLUG, "as-agenda")["draft"]
        self.assertTrue(agenda.startswith("Agenda: open questions about the Feed intake feature, with person B"))
        chat = self.q("draft", SLUG, "as-chat")["draft"]
        self.assertTrue(chat.startswith("Hi person B, a few quick questions about the Feed intake feature:"))
        self.assertIn("- Which upload window", chat)

    def test_draft_has_no_task_handles_or_kit_paths(self):
        everything = self.q("draft", "all-open", "as-mail")
        self.assertIsNone(everything["draft"])  # two people: a card first
        self.assertIn("- to person A: 1 question", everything["card_text"])
        self.assertIn("- to person B: 2 questions", everything["card_text"])
        for_b = self.q("draft", "all-open", "as-agenda", "to", "person B")
        self.assert_plain(for_b["draft"])
        self.assertEqual(set(for_b["questions"]), {self.window, self.kitty})
        for_a = self.q("draft", "all-open", "as-chat", "to", "person A")
        self.assertEqual(for_a["questions"], [self.report])
        self.assertIn("partner report feature", for_a["draft"])
        self.assert_plain(for_a["draft"])
        design = self.q("draft", "for-design", "Gateway choice", "as-mail")
        self.assertIn("Gateway choice feature", design["draft"])
        self.assert_plain(design["draft"])
        with self.assertRaises(EngineError) as caught:
            self.q("draft", SLUG, "as-mail", "to", "person Z")
        self.assertIn("is for person Z", caught.exception.message)
        with self.assertRaises(EngineError) as caught:
            self.q("draft", SLUG)
        self.assertIn("takes a form", caught.exception.message)


class DraftReply(DraftCase):
    def add_asked(self) -> list[str]:
        made = [ids.new_id("asked") for _ in range(4)]
        append_events(self.root, [
            event("asked.opened", {"asked": made[0], "text": "Can you confirm the retry window for spec feed-intake?",
                                   "who": "person B"}),
            event("asked.opened", {"asked": made[1], "text": "Is the archive kept for 30 days?", "who": "person B"}),
            event("asked.opened", {"asked": made[2], "text": "Who owns the gateway?", "who": "person A"}),
            event("asked.opened", {"asked": made[3], "text": "Was the old feed stopped?", "who": "person B"}),
            event("asked.closed", {"asked": made[3], "how": "skipped"}),
        ])
        return made

    def test_draft_reply_lists_every_open_asked(self):
        made = self.add_asked()
        card = self.q("reply")
        self.assertEqual(card["asked"], made[:3])
        for asked in made[:3]:
            self.assertIn(ids.handle(asked), card["text"])
        self.assertNotIn(ids.handle(made[3]), card["text"])
        self.assertIn("Card: Which person is the reply for?", card["card_text"])
        out = self.q("reply", "to", "person B",
                     payload={"answers": {ids.handle(made[1]): "Yes, the archive keeps each file for 30 days."}})
        self.assertEqual(out["asked"], made[:3])  # every open one is listed, the reply is for person B
        draft = out["draft"]
        self.assert_plain(draft)
        self.assertTrue(draft.startswith("Hello person B,"))
        self.assertIn("1. Can you confirm the retry window for feature Feed intake?\n   [your answer]", draft)
        self.assertIn("2. Is the archive kept for 30 days?\n   Yes, the archive keeps each file for 30 days.", draft)
        self.assertNotIn("Who owns the gateway?", draft)
        shown = run(self.root, "question", "reply", "to", "person B",
                    stdin=json.dumps({"answers": {made[0]: "The window is Monday."}}))
        self.assertEqual(shown.returncode, 0, shown.stderr)
        self.assertIn("The window is Monday.", json.loads(shown.stdout)["draft"])
        before = read_events(self.root)
        preview = self.q("reply", "to", "person B", "sent")
        self.assertIn(f"Would close {ids.handle(made[0])}, {ids.handle(made[1])} as answered", preview["text"])
        self.assertEqual(read_events(self.root), before)
        done = self.q("reply", "to", "person B", "sent", "yes")
        self.assertEqual(done["appended"], ["asked.closed", "asked.closed"])
        closed = [item for item in read_events(self.root) if item["type"] == "asked.closed"][-2:]
        self.assertEqual([(item["data"]["asked"], item["data"]["how"]) for item in closed],
                         [(made[0], "answered"), (made[1], "answered")])
        self.assertTrue(all(item["for"] for item in closed))
        state = self.state()
        self.assertEqual(state["asked"][made[2]]["status"], "open")
        self.assertEqual(self.q("reply")["asked"], [made[2]])


class ResearchRequest(DraftCase):
    def test_research_request_tracked_on_log(self):
        before = snapshot(self.root)
        preview = self.q("research", ids.handle(self.window))
        self.assertFalse(preview["wrote"])
        self.assertEqual(snapshot(self.root), before)
        draft = preview["draft"]
        self.assert_plain(draft)
        self.assertTrue(draft.startswith("Research request: Which upload window does partner A use"))
        self.assertIn("Background: we are working on the Feed intake feature. Partner A sends a daily feed.", draft)
        self.assertIn("What to bring back:", draft)
        done = self.q("research", ids.handle(self.window), "role", "data team", "yes")
        self.assertEqual(done["appended"], ["question.opened"])
        tracked = self.state()["questions"][done["question"]]
        self.assertEqual(tracked["who"], "data team")
        self.assertEqual(tracked["slice"], self.slice)
        self.assertTrue(tracked["text"].startswith("Research request: Which upload window"))
        opened = [item for item in read_events(self.root) if item["type"] == "question.opened"][-1]
        self.assertTrue(opened["for"])
        listed = self.q("list", SLUG)
        self.assertIn(done["question"], [row["id"] for row in listed["questions"]])
        self.assertIn("for data team", listed["text"])
        self.q("settle", SLUG, "answer", "yes", payload={"question": self.window, "answer": "Monday."})
        with self.assertRaises(EngineError) as caught:
            self.q("research", self.window)
        self.assertIn("is answered", caught.exception.message)


class WritesNoFile(DraftCase):
    def test_drafts_write_no_file(self):
        append_events(self.root, [event("asked.opened", {"asked": ids.new_id("asked"), "text": "Is it live?",
                                                         "who": "person B"})])
        before = snapshot(self.root)
        for words in (["draft", SLUG, "as-mail"], ["draft", SLUG, "as-agenda"], ["draft", SLUG, "as-chat"],
                      ["draft", "all-open", "as-mail"], ["reply"], ["reply", "to", "person B", "sent"],
                      ["research", ids.handle(self.window)]):
            with self.subTest(words=words):
                self.q(*words)
                shown = run(self.root, "question", *words)
                self.assertEqual(shown.returncode, 0, shown.stderr)
                self.assertFalse(json.loads(shown.stdout)["wrote"])
        self.assertEqual(snapshot(self.root), before)
        self.q("research", ids.handle(self.window), "yes")
        after = snapshot(self.root)
        changed = sorted(key for key in set(before) | set(after) if before.get(key) != after.get(key))
        # The log, and the engine's own read cache of it; no draft file anywhere.
        self.assertEqual(set(changed) - {f"{names.PROJECT_DIR}/snapshot.json"}, {f"{names.PROJECT_DIR}/events.jsonl"})


if __name__ == "__main__":
    unittest.main()
