"""Approval gates and the recorded yes (C046), and the data policy on drafts, posted text and imports (C031).

Synthetic names only; no host is called.
"""

from __future__ import annotations

import json
import unittest

import support  # noqa: F401  puts v2/ on sys.path before crav1_2 imports
from crav1_2 import approval_gates as ag
from crav1_2 import ids, redact
from crav1_2 import view_model as vm
from crav1_2.build_live import live_word
from crav1_2.errors import EngineError
from crav1_2.fold import fold_events
from crav1_2.paths import note_rel, spec_rel
from crav1_2.question_words import question_word
from crav1_2.repo import append_events, git_user, init_repo, read_events
from crav1_2.schema import now_utc
from ship_support import new_repo
from support import make_2_0_spec, remove, temp_dir
from test_data_policy import MOBILE, ok, run
from test_question_words import event

SLUG = "feed-gates"
GATE = "Needs a yes from the security lead before the feed is read."
SPEC = ("# Spec: Feed gates\n\n## Problem\n\nPerson A sends a daily feed.\n\n## Constraints\n\n"
        f"- {GATE}\n- The product owner signs off the colour scheme.\n- Files are kept for 30 days.\n")


class Approvals(unittest.TestCase):
    def setUp(self):
        self.root = temp_dir()
        self.addCleanup(lambda: remove(self.root))
        new_repo(self.root)
        init_repo(self.root)
        self.slice = make_2_0_spec(self.root, SLUG, SPEC, label="Feed gates")
        self.t1, self.t2, self.t3 = (ids.new_id("task") for _ in range(3))
        append_events(self.root, [
            event("task.created", {"task": self.t1, "slice": self.slice, "label": "Store the files"}),
            event("task.created", {"task": self.t2, "slice": self.slice, "label": "Read the feed"}),
            event("task.created", {"task": self.t3, "slice": self.slice, "label": "Write the guide",
                                   "files": ["docs/guide.md"]}),
        ])

    def q(self, *words, payload=None):
        return question_word(self.root, ["approval", SLUG, *words], payload)

    def state(self):
        return fold_events(read_events(self.root))

    def requested(self):
        made = self.q("gates", "yes")
        return next(rec for rec in self.state()["approvals"].values() if rec.get("what") == GATE), made

    def test_gates_suggest_the_holds_once_and_never_write_approved(self):
        spec_before = (self.root / spec_rel(SLUG)).read_bytes()
        preview = self.q("gates")
        self.assertFalse(preview["wrote"])
        self.assertIn(f"- security lead gives a yes before: {GATE} Suggested holds: T2.", preview["text"])
        self.assertEqual(preview["ask"], ["product owner"])
        self.assertIn("Card: Which tasks wait for the yes of product owner?", preview["card_text"])
        rec, made = self.requested()
        self.assertEqual(made["appended"], ["approval.requested"])
        self.assertEqual((rec["role"], rec["holds"]), ("security lead", [self.t2]))
        self.assertEqual(vm.task_states(self.state(), SLUG)[self.t2]["state"], "held")
        again = self.q("gates", "yes")
        self.assertFalse(again["wrote"])
        self.assertIn("no second item for the same person and what", again["text"])
        with self.assertRaises(EngineError) as caught:
            self.q("request", "security", "lead", "holds", "T2", "yes")
        self.assertIn("no second item for the same person and what", caught.exception.message)
        self.assertEqual((self.root / spec_rel(SLUG)).read_bytes(), spec_before)
        self.assertNotIn("Approved:", (self.root / spec_rel(SLUG)).read_text(encoding="utf-8"))

    def test_the_recorded_line_dates_quote_constraint_and_ending(self):
        rec, _made = self.requested()
        handle = ids.handle(rec["approval"])
        base = [handle, "role", "security", "lead", "who", "person", "B"]
        for bad in (["said-on", "20-12-2026"], ["said-on", "2026-02-30"], ["accepted-on", "yesterday"]):
            with self.assertRaises(EngineError) as caught:
                self.q(*base, *bad)
            self.assertIn("is not a date as YYYY-MM-DD", caught.exception.message)
        with self.assertRaises(EngineError) as caught:
            self.q(*base, "quote", 'say "yes"')
        self.assertIn("holds a double quote", caught.exception.message)
        words = [*base, "source", "mail", "said-on", "2026-12-20", "quote", "Yes, go ahead; call", "me", "on",
                 *MOBILE.split(), "password=hunter2abc"]
        preview = self.q(*words)
        self.assertFalse(preview["wrote"])
        today = now_utc()[:10]
        self.assertIn(f'Approved: person B, 2026-12-20, mail, "Yes, go ahead; call me on [redacted: personal data] '
                      f'password=[redacted: secret]" (accepted by {git_user(self.root)} {today})', preview["text"])
        self.assertIn(f"Constraint: {GATE}", preview["text"])
        self.assertIn("Removed from the quote before the write: secret", preview["text"])
        self.assertNotIn("hunter2abc", json.dumps(preview))
        done = self.q(*words, "yes")
        self.assertEqual(done["unblocked"], [self.t2])
        self.assertIn("For: the yes of security lead.", done["text"])
        self.assertIn("It unblocks Read the feed (T2).", done["text"])
        self.assertIn("That approval is on record and the task can start:", done["ending"])
        self.assertIn(f"build-task {SLUG} T2`", done["ending"])
        self.assertIn("Uncommitted: the event log holds the new yes. Commit it:", done["ending"])
        self.assertNotIn("hunter2abc", json.dumps(read_events(self.root)))

    def test_a_constraint_line_is_shown_or_its_absence_said(self):
        made = question_word(self.root, ["approval", SLUG, "request", "release", "manager", "holds", "T1", "yes"])
        handle = ids.handle(made["approval"])
        preview = self.q(handle, "role", "release", "manager", "who", "person", "C")
        self.assertIn("No line under ## Constraints names person C or release manager; the yes is still recorded "
                      "only on your closing yes.", preview["text"])

    def test_a_cleared_yes_is_void_and_the_same_words_count_again(self):
        rec, _made = self.requested()
        handle = ids.handle(rec["approval"])
        words = [handle, "role", "security", "lead", "who", "person", "B", "quote", "Yes."]
        self.q(*words, "yes")
        self.assertEqual(vm.task_states(self.state(), SLUG)[self.t2]["state"], "ready")
        with self.assertRaises(EngineError):
            self.q(handle, "clear", "yes")
        self.q(handle, "clear", "the", "feed", "format", "changed", "yes")
        self.assertEqual(vm.task_states(self.state(), SLUG)[self.t2]["state"], "held")
        listed = self.q()["text"]
        self.assertIn("Cleared: ", listed)
        self.assertIn("material change: the feed format changed: the yes above no longer counts.", listed)
        again = self.q(*words, "yes")
        self.assertTrue(again["wrote"])
        self.assertEqual(vm.task_states(self.state(), SLUG)[self.t2]["state"], "ready")
        self.assertEqual(len(self.state()["approvals"][rec["approval"]]["voided"]), 1)

    def test_skip_needs_a_reason_on_its_card_and_releases_the_hold(self):
        rec, _made = self.requested()
        handle = ids.handle(rec["approval"])
        card = self.q(handle, "skip")
        self.assertFalse(card["wrote"])
        self.assertIn("**Wait for the approval** (Recommended)", card["card_text"])
        self.assertIn("**Skip it, with a reason**", card["card_text"])
        self.assertIn("never silent", card["text"])
        self.assertEqual(vm.task_states(self.state(), SLUG)[self.t2]["state"], "held")
        done = self.q(handle, "skip", "why", "the", "lead", "is", "away", "and", "it", "is", "flagged", "yes")
        self.assertEqual(done["appended"], ["approval.skipped"])
        self.assertEqual(vm.task_states(self.state(), SLUG)[self.t2]["state"], "ready")
        self.assertIn("Skipped: the lead is away and it is flagged (recorded", self.q()["text"])

    def test_an_approval_yes_is_not_an_answer(self):
        rec, _made = self.requested()
        with self.assertRaises(EngineError) as caught:
            question_word(self.root, ["settle", SLUG, "answer", "yes"],
                          {"question": ids.handle(rec["approval"]), "answer": "yes"})
        self.assertIn("is an approval, not a question. A yes for it is not an answer", caught.exception.message)
        self.assertIn(f"record-approval {SLUG}", caught.exception.message)

    def test_test_docs_and_chore_only_changes_are_implied_approvals(self):
        question_word(self.root, ["approval", SLUG, "request", "product", "owner", "holds", "T1", "T3", "yes"])
        rows = vm.task_states(self.state(), SLUG)
        self.assertEqual(rows[self.t1]["state"], "held")
        self.assertEqual(rows[self.t3]["state"], "ready")
        self.assertEqual(rows[self.t3]["implied"], "Approval implied: docs-only change (T3)")
        self.assertIn("Approval implied: docs-only change (T3)", self.q()["text"])
        self.assertEqual(ag.implied_kind({"files": ["tests/test_feed.py", "src/feed.test.ts"]}), "test-only")
        self.assertEqual(ag.implied_kind({"files": [".github/workflows/ci.yml", "package-lock.json"]}), "chore-only")
        self.assertIsNone(ag.implied_kind({"files": ["src/feed.py", "docs/guide.md"]}))
        self.assertIsNone(ag.implied_kind({}))

    def test_a_live_apply_still_needs_the_users_own_yes(self):
        rec, _made = self.requested()
        live_word(self.root, [SLUG, "T2", "mark"], None, True)
        done = self.q(ids.handle(rec["approval"]), "role", "security", "lead", "who", "person", "B", "yes")
        self.assertEqual(done["unblocked"], [])
        self.assertIn("T2 still needs your own live yes in the build run, after its dry run; it stays unticked",
                      done["text"])
        row = vm.task_states(self.state(), SLUG)[self.t2]
        self.assertEqual((row["state"], row["kind"]), ("held", "live"))
        self.assertFalse(self.state()["tasks"][self.t2].get("done"))
        live = next(item for item in self.state()["approvals"].values() if item.get("role") == "live")
        with self.assertRaises(EngineError) as caught:
            self.q(ids.handle(live["approval"]), "role", "live", "who", "person", "B", "yes")
        self.assertIn("the live yes, which is your own, given in the build run", caught.exception.message)


class DataPolicyEverywhere(unittest.TestCase):
    def test_work_details_kept_private_and_unplaced_redacted(self):
        text = ("Office: +46 8 123 456 78\nMobile: +46 70 123 45 67\nMail person-a@sample-corp.se or "
                "person.a@gmail.com or contact@elsewhere.se\nVisiting address: 12 Harbour Street\n"
                "Home: Storgatan 5\nMeet at 7 Mill Road\n")
        finds = redact.personal_finds(text, ("sample-corp.se",))
        self.assertEqual([(f["kind"], f["place"], f["recommended"]) for f in finds], [
            ("phone", "work", "keep"), ("phone", "private", "redact"), ("email", "work", "keep"),
            ("email", "private", "redact"), ("email", "unplaced", "redact"), ("address", "work", "keep"),
            ("address", "private", "redact"), ("address", "unplaced", "redact")])
        out, count = redact.redact_personal(text, ("sample-corp.se",))
        self.assertEqual(count, 5)
        for kept in ("+46 8 123 456 78", "person-a@sample-corp.se", "12 Harbour Street"):
            self.assertIn(kept, out)
        for gone in ("+46 70 123 45 67", "gmail.com", "elsewhere.se", "Storgatan 5", "7 Mill Road"):
            self.assertNotIn(gone, out)

    def test_drafts_and_posted_text_get_the_same_check(self):
        out, removed = redact.data_check(f"Call {MOBILE}; token=ghp_abcdefghijklmnopqrstuvwxyz0123456789")
        self.assertNotIn(MOBILE, out)
        self.assertNotIn("ghp_abcdefghij", out)
        self.assertIn("personal data (phone)", removed)
        self.assertTrue(any(item.startswith("secret (") for item in removed))
        # With the policy off, personal data stays, but a secret is still removed: it is never a choice.
        out, removed = redact.data_check(f"Call {MOBILE}; password=hunter2abc", policy_on=False)
        self.assertIn(MOBILE, out)
        self.assertNotIn("hunter2abc", out)
        root = temp_dir()
        self.addCleanup(lambda: remove(root))
        new_repo(root)
        init_repo(root)
        slice_id = make_2_0_spec(root, SLUG, SPEC, label="Feed gates")
        append_events(root, [event("question.opened", {"question": ids.new_id("question"), "slice": slice_id,
                                                       "text": f"Can person B take calls on {MOBILE}?",
                                                       "who": "person B"})])
        draft = question_word(root, ["draft", SLUG, "as-mail"])
        self.assertNotIn(MOBILE, draft["draft"])
        self.assertIn("[redacted: personal data]", draft["draft"])
        self.assertIn("Removed from the draft before showing it: personal data (phone).", draft["text"])

    def test_import_notes_the_redaction_and_the_hard_cases(self):
        root = temp_dir()
        self.addCleanup(lambda: remove(root))
        new_repo(root)
        ok(run(root, "init"))
        chat = f"Mobile: {MOBILE}\nThe fee is ████ per month.\n[page 3 not extracted]\n"
        payload = {"title": "Support contact", "date": "2026-11-24", "slug": "support-contact",
                   "extractor": {"passages": [{"kind": "chat", "who": "Jordan Example", "when": "10:42",
                                               "quote": f"Mobile: {MOBILE}."}]},
                   "originals": [{"name": "chat.txt", "text": chat}]}
        result = ok(run(root, "add-to-sot", "from-chat", stdin=json.dumps(payload)))
        ending = result["ending"]
        self.assertEqual(ending.count("Not legal advice:"), 1)
        self.assertLess(ending.index("Not legal advice:"), ending.index("removed 2 phone numbers"))
        self.assertIn("Black-boxed text in chat.txt: it was hidden in the original and is kept hidden", ending)
        self.assertIn("Partial extract of chat.txt: a part was not read; check the original for it.", ending)
        note = (root / note_rel(result["note_id"], "note.md")).read_text(encoding="utf-8")
        self.assertIn("Redactions under the data policy: personal data", note)
        self.assertIn("The text copies are no longer the untouched originals", note)


if __name__ == "__main__":
    unittest.main()
