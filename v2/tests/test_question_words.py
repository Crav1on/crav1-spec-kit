"""The open-questions words (2.0.0-alpha.35, A11 D6): list-questions, settle-questions, hold-tasks, record-approval.

One shared function on the event log; each word takes a spec slug, for-design <topic> or all-open. The answer is
folded into the right spec section through the guarded spec write, and a contradicted line gets a Conflict line
instead of being overwritten. Synthetic names only; no host is called.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import unittest

import support  # noqa: F401  puts v2/ on sys.path before crav1_2 imports
from crav1_2 import ids, ship_git
from crav1_2.errors import EngineError
from crav1_2.fold import fold_events
from crav1_2.lines import strip_owned
from crav1_2.paths import spec_rel
from crav1_2.question_words import question_word
from crav1_2.ready_check import evaluate
from crav1_2.repo import append_events, init_repo, read_events
from ship_support import git, new_repo
from support import V2, make_2_0_spec, note_event, remove, snapshot, temp_dir

SLUG, OTHER = "feed-intake", "partner-report"
SPEC = ("# Spec: Feed intake\n\n## Problem\n\nPartner A sends a daily feed.\n\n## Goals\n\n- Take the feed into a "
        "queue.\n\n## Non-goals\n\n- A second partner.\n\n## Constraints\n\n- Files are kept for 30 days. "
        "[src: F-0001] <!-- crav1-2:item F-0001 -->\n  Full source: crav1/sot/facts.md#F-0001\n- The feed runs over "  # kit-name literal: the stored item mark
        "the secure channel.\n")
WINDOW = "Which upload window does partner A use for the daily feed?"


_CLOCK = [0]


def event(kind: str, data: dict) -> dict:
    """One event a second apart, so the tasks number T1, T2 in the order they are made."""
    _CLOCK[0] += 1
    out = ship_git.event(kind, data)
    out["at"] = f"2026-12-21T10:{_CLOCK[0] // 60 % 60:02d}:{_CLOCK[0] % 60:02d}Z"
    return out


def run(root, *args, stdin=""):
    env = {**os.environ, "PYTHONPATH": str(V2)}
    return subprocess.run([sys.executable, "-X", "utf8", "-m", "crav1_2", *args], cwd=root, env=env, input=stdin,
                          capture_output=True, text=True, timeout=120)


class QuestionCase(unittest.TestCase):
    def setUp(self):
        self.root = temp_dir()
        self.addCleanup(lambda: remove(self.root))
        new_repo(self.root)
        init_repo(self.root)
        self.slice = make_2_0_spec(self.root, SLUG, SPEC, label="Feed intake")
        self.other = make_2_0_spec(self.root, OTHER, "# Spec: Partner report\n\n## Constraints\n\n- Weekly.\n")
        self.design = ids.new_id("design")
        self.t1, self.t2 = ids.new_id("task"), ids.new_id("task")
        self.window, self.report, self.gateway = (ids.new_id("question") for _ in range(3))
        append_events(self.root, [
            event("task.created", {"task": self.t1, "slice": self.slice, "label": "Store the files", "step": "S1"}),
            event("task.created", {"task": self.t2, "slice": self.slice, "label": "Read the feed", "step": "S2"}),
            event("question.opened", {"question": self.window, "slice": self.slice, "text": WINDOW,
                                      "who": "person B"}),
            event("question.opened", {"question": self.report, "slice": self.other,
                                      "text": "Who reads the weekly report?", "who": "person A"}),
            event("design.opened", {"design": self.design, "topic": "Gateway choice"}),
            event("question.opened", {"question": self.gateway, "design": self.design,
                                      "text": "Which gateway sits in front of the feed?"}),
        ])

    def state(self) -> dict:
        return fold_events(read_events(self.root))

    def q(self, *words, payload=None) -> dict:
        return question_word(self.root, list(words), payload)


class ListQuestions(QuestionCase):
    def test_list_questions_spec_design_all_open(self):
        append_events(self.root, [
            event("question.held", {"question": self.window, "scope": "S2", "waits_for": "the partner release"}),
            event("asked.opened", {"asked": ids.new_id("asked"), "text": "Can you confirm the retry window?",
                                   "who": "person B"}),
            event("approval.requested", {"approval": ids.new_id("approval"), "role": "security lead",
                                         "holds": [self.t2], "slice": self.slice}),
            note_event(1, note="2026-12-20-partner-mail", date="2026-12-20", passage_list=[{
                "id": "p-001", "kind": "mail", "who": "person B", "quote": "We upload in the Monday window.",
                "answers": "which upload window partner A uses for the daily feed"}]),
        ])
        spec = self.q("list", SLUG)
        self.assertEqual([row["id"] for row in spec["questions"]], [self.window])
        self.assertIn(f"{ids.handle(self.window)}: {WINDOW}", spec["text"])
        self.assertIn("holds the tasks of step S2, waits for the partner release", spec["text"])
        self.assertIn("May answer it: 2026-12-20-partner-mail#p-001 (not linked yet)", spec["text"])
        self.assertIn("Asked of you, still open:", spec["text"])
        self.assertIn("Can you confirm the retry window? (from person B)", spec["text"])
        self.assertIn("the yes of security lead (holds T2)", spec["text"])
        self.assertIn("Per person: person B 1", spec["text"])
        self.assertIn("settle-questions feed-intake`", spec["ending"])
        design = self.q("list", "for-design", "Gateway choice")
        self.assertEqual([row["id"] for row in design["questions"]], [self.gateway])
        self.assertIn("design topic Gateway choice", design["text"])
        self.assertIn("settle-questions for-design Gateway choice`", design["ending"])
        everything = self.q("list", "all-open")
        self.assertEqual({row["id"] for row in everything["questions"]}, {self.window, self.report, self.gateway})
        self.assertIn("holds nothing", everything["text"])
        self.assertEqual(everything["per_person"], {"person A": 1, "person B": 1, "nobody named yet": 1})
        for words, needle in ((["list", "no-such-spec"], "is not a target"),
                              (["list", "for-design", "No topic"], "no design topic"), (["list"], "is not a target")):
            with self.subTest(words=words), self.assertRaises(EngineError) as caught:
                self.q(*words)
            self.assertIn(needle, caught.exception.message)

    def test_list_questions_writes_nothing(self):
        append_events(self.root, [event("question.held", {"question": self.window, "scope": "full"})])
        before = snapshot(self.root)
        for words in ([SLUG], ["for-design", "Gateway choice"], ["all-open"]):
            with self.subTest(words=words):
                shown = run(self.root, "question", "list", *words)
                self.assertEqual(shown.returncode, 0, shown.stderr)
                self.assertFalse(json.loads(shown.stdout)["wrote"])
                self.q("list", *words)
                self.q("settle", *words)
        self.assertEqual(snapshot(self.root), before)


class SettleQuestions(QuestionCase):
    def test_settle_folds_answer_into_section(self):
        append_events(self.root, [event("question.held", {"question": self.window, "scope": "full"})])
        card = self.q("settle", SLUG)
        self.assertEqual(card["question"], self.window)
        self.assertIn(f"Card: {WINDOW}", card["card_text"])
        self.assertIn("- answer (Recommended when you have it)", card["card_text"])
        self.assertIn("- keep-open:", card["card_text"])
        path = self.root / spec_rel(SLUG)
        before_spec, before_log = path.read_bytes(), read_events(self.root)
        answer = {"question": ids.handle(self.window), "answer": "Partner A uploads in the Monday window.",
                  "section": "Constraints", "source": "person B, mail of 2026-12-20"}
        preview = self.q("settle", SLUG, "answer", payload=answer)
        self.assertFalse(preview["wrote"])
        self.assertIn("one line goes into Constraints", preview["text"])
        self.assertEqual(path.read_bytes(), before_spec)
        self.assertEqual(read_events(self.root), before_log)
        done = self.q("settle", SLUG, "answer", "yes", payload=answer)
        self.assertEqual(done["appended"], ["question.answered", "question.unheld"])
        text = path.read_text(encoding="utf-8")
        handle = ids.handle(self.window)
        line = (f"- Partner A uploads in the Monday window. (answer to {handle}, from person B, mail of 2026-12-20) "
                f"<!-- crav1-2:item {handle} -->")  # kit-name literal: the stored item mark
        constraints = text.split("## Constraints", 1)[1]
        self.assertIn(line, constraints)
        self.assertEqual(strip_owned(text), strip_owned(before_spec.decode("utf-8")))
        state = self.state()
        self.assertEqual(state["questions"][self.window]["status"], "answered")
        self.assertEqual(state["questions"][self.window]["holds"], [])
        self.assertEqual([row["how"] for row in state["questions"][self.window]["lifted"]], ["answered"])
        unheld = [item for item in read_events(self.root) if item["type"] == "question.unheld"]
        self.assertTrue(unheld[0]["for"])
        # The next card is the next open question; none is left on this spec.
        self.assertIsNone(self.q("settle", SLUG)["question"])
        # A design question has no spec: only the log changes.
        design = self.q("settle", "for-design", "Gateway choice", "answer", "yes",
                        payload={"question": self.gateway, "answer": "The managed gateway."})
        self.assertEqual(design["paths"], [])
        self.assertEqual(design["appended"], ["question.answered"])

    def test_section_is_guessed_and_unknown_sections_refused(self):
        out = self.q("settle", SLUG, "answer", payload={"question": self.window,
                                                         "answer": "A second upload window is not in scope."})
        self.assertEqual(out["fold"]["section"], "Non-goals")
        with self.assertRaises(EngineError) as caught:
            self.q("settle", SLUG, "answer", payload={"question": self.window, "answer": "Monday.",
                                                      "section": "Budget"})
        self.assertIn("not a spec section", caught.exception.message)
        with self.assertRaises(EngineError) as caught:
            self.q("settle", SLUG, "answer", payload={"question": self.report, "answer": "Person A."})
        self.assertIn("not an open question of spec feed-intake", caught.exception.message)

    def test_conflicting_quote_writes_conflict_line(self):
        path = self.root / spec_rel(SLUG)
        before = path.read_text(encoding="utf-8")
        answer = {"question": self.window, "answer": "Files are kept for 90 days.",
                  "contradicts": "Files are kept for 30 days.", "source": "person B"}
        preview = self.q("settle", SLUG, "answer", payload=answer)
        self.assertIn("not overwritten", preview["text"])
        self.q("settle", SLUG, "answer", "yes", payload=answer)
        text = path.read_text(encoding="utf-8")
        handle = ids.handle(self.window)
        self.assertIn("- Files are kept for 30 days. [src: F-0001]", text)  # the quoted line stays
        conflict = next(line for line in text.splitlines() if "**Conflict:**" in line)
        self.assertEqual(conflict, f"  - **Conflict:** Files are kept for 90 days. (answer to {handle}, from person "
                                   "B) disagrees with this line (spec line from F-0001); both are kept until one is "
                                   f"settled. <!-- crav1-2:item {handle} -->")  # kit-name literal: the stored item mark
        lines = text.splitlines()
        at = lines.index(conflict)
        self.assertTrue(lines[at - 1].startswith("  Full source:"))  # under the whole quoted bullet
        self.assertEqual(strip_owned(text), strip_owned(before))
        self.assertEqual(self.state()["questions"][self.window]["status"], "answered")
        with self.assertRaises(EngineError) as caught:
            self.q("settle", OTHER, "answer", payload={"question": self.report, "answer": "Person B.",
                                                       "contradicts": "Daily."})
        self.assertIn("has no line that says", caught.exception.message)


class HoldTasks(QuestionCase):
    def test_hold_tasks_preview_then_yes(self):
        before = snapshot(self.root)
        handle = ids.handle(self.window)
        preview = self.q("hold", handle, "scope", "S2", "waits-for", "the partner release")
        self.assertFalse(preview["wrote"])
        self.assertEqual(preview["tasks"], ["Read the feed (T2)"])
        self.assertIn("Would hold", preview["text"])
        self.assertIn(f"hold-tasks {handle} scope S2`", preview["ending"])
        self.assertEqual(snapshot(self.root), before)
        self.assertEqual(evaluate(self.root, SLUG)["result"], "ready")
        done = self.q("hold", handle, "scope", "S2", "waits-for", "the partner release", "yes")
        self.assertEqual(done["appended"], ["question.held"])
        held = [item for item in read_events(self.root) if item["type"] == "question.held"][-1]
        self.assertEqual(held["data"], {"question": self.window, "scope": "S2", "waits_for": "the partner release"})
        self.assertTrue(held["for"])
        out = evaluate(self.root, SLUG)
        self.assertEqual({row["task"]: row["bucket"] for row in out["tasks"]}, {"T1": "ready", "T2": "waiting"})
        for words, needle in (([handle, "scope", "part-b"], "full or a spec step"),
                              ([handle, "S2"], "then scope"),
                              ([ids.handle(self.gateway), "scope", "full"], "has no spec yet")):
            with self.subTest(words=words), self.assertRaises(EngineError) as caught:
                self.q("hold", *words)
            self.assertIn(needle, caught.exception.message)


class RecordApproval(QuestionCase):
    def test_record_approval_by_role_and_user(self):
        preview = self.q("approval", SLUG, "request", "security lead", "holds", "T2")
        self.assertFalse(preview["wrote"])
        made = self.q("approval", SLUG, "request", "security lead", "holds", "T2", "yes")
        approval = made["approval"]
        handle = ids.handle(approval)
        self.assertEqual(evaluate(self.root, SLUG)["counts"]["waiting"] + evaluate(self.root, SLUG)["counts"]["blocked"],
                         1)
        with self.assertRaises(EngineError) as caught:
            self.q("approval", SLUG, handle, "role", "product owner", "who", "person A", "yes")
        self.assertIn("One role's yes never clears another role's approval", caught.exception.message)
        with self.assertRaises(EngineError) as caught:
            self.q("approval", SLUG, handle, "role", "security lead", "yes")
        self.assertIn("names the role and who said it", caught.exception.message)
        # A raw record of another role, written by hand, clears nothing either (the fold keeps the rule).
        append_events(self.root, [event("approval.recorded", {"approval": approval, "role": "product owner"})])
        self.assertIsNone(self.state()["approvals"][approval]["recorded"])
        done = self.q("approval", SLUG, handle, "role", "security lead", "who", "person B", "quote",
                      "Yes, ship it once the scan is clean.", "yes")
        self.assertEqual(done["appended"], ["approval.recorded"])
        rec = self.state()["approvals"][approval]
        self.assertEqual((rec["recorded"]["who"], rec["recorded"]["role"]), ("person B", "security lead"))
        self.assertEqual(evaluate(self.root, SLUG)["result"], "ready")
        self.assertIn("(you recorded it)", self.q("approval", SLUG)["text"])
        with self.assertRaises(EngineError) as caught:
            self.q("approval", SLUG, handle, "role", "security lead", "who", "person B", "yes")
        self.assertIn("already recorded (you recorded it)", caught.exception.message)
        # Another user sees the yes as recorded, but not as theirs (repo.by_user).
        git(self.root, "config", "user.name", "person C")
        listed = self.q("approval", SLUG)["text"]
        self.assertIn("yes recorded from person B", listed)
        self.assertNotIn("(you recorded it)", listed)


if __name__ == "__main__":
    unittest.main()
