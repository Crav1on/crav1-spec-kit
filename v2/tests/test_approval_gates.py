"""Approval gates (C046, 1.x gate-skip.md): implied, wait, or skip with a reason.

At verify, at the merge, at the ready check and in the build walk, an open approval on the step's tasks is implied
by a test-only, docs-only or chore-only change (``Approval implied: <kind> change (T<n>)``). Any other change gets
one card, wait or skip with a typed reason; the reason lands in the spec Trace and on the merge line, and a recorded
skip releases the hold. Synthetic names only; the host is replayed.
"""

from __future__ import annotations

import unittest

from build_support import SLUG, BuildCase, write
from host_replay import replay_many
from ship_support import commit_all, git
from support import SPECS
from test_ship_pr import GH_GREEN, GH_OPEN

from crav1_2 import handover, names, ship_git
from crav1_2 import view_model as vm
from crav1_2.build_plan import build_word
from crav1_2.claims import ordered_events
from crav1_2.errors import EngineError
from crav1_2.question_words import question_word
from crav1_2.ready_check import evaluate
from crav1_2.ship_git import commit_command
from crav1_2.verify import verify_word

SPEC = "# Spec: Feed intake\n\n## Constraints\n\n- The security lead gives a yes before the import ships.\n"
REASON = "person A said yes in the weekly meeting"


class Gates(BuildCase):
    beside = False

    def setUp(self):
        super().setUp()
        spec = self.project / SPECS / SLUG / "spec.md"
        spec.parent.mkdir(parents=True, exist_ok=True)
        spec.write_text(SPEC, encoding="utf-8")
        commit_all(self.project, "spec")
        made = question_word(self.project, ["approval", SLUG, "request", "security lead", "holds", "T1", "yes"])
        self.approval = made["approval"]

    def spec(self) -> str:
        return (self.project / SPECS / SLUG / "spec.md").read_text(encoding="utf-8")

    def commit(self, path: str, push: bool = False) -> None:
        write(self.code, {path: "one change\n"})
        self.call(commit_command, SLUG, "files", path, "message", "T1", "tasks", "T1", "handover-file",
                  self.handover_file(), *(["and-push"] if push else []), "yes")

    def verify(self, *extra: str) -> dict:
        unit = handover.unit_statuses(self.state(), ordered_events(self.project))[self.task("T1")]
        return self.call(verify_word, "record", SLUG, "T1", "verified", "how",
                         f"{unit['branch']} {unit['commit'][:7]}: the unit tests pass", *extra)

    def kind_of(self, handle: str) -> str | None:
        return vm.task_states(self.state(), SLUG)[self.task(handle)].get("kind")

    def gate(self, *words: str) -> dict:
        return question_word(self.project, ["approval", SLUG, "gate", *words])

    def test_each_implied_kind_at_verify(self):
        for path, kind in (("tests/test_import.py", "test-only"), ("docs/import.md", "docs-only"),
                           (".gitignore", "chore-only")):
            with self.subTest(kind=kind):
                self.setUp()
                self.commit(path)
                self.assertIn(f"Approval implied: {kind} change (T1)", self.gate("ready")["text"])
                self.assertIn(f"Approval implied: {kind} change (T1)", self.gate("walk")["text"])
                done = self.verify("yes")
                self.assertIn(f"Approval implied: {kind} change (T1)", done["text"])
                self.assertIn("approval.skipped", done["appended"])
                skipped = self.of("approval.skipped")[-1]
                self.assertEqual((skipped["how"], skipped["gate"], skipped["reason"]), ("implied", "verify",
                                                                                       f"{kind} change"))
                self.assertIn(f"- approval gate, verify: Approval implied: {kind} change (T1).", self.spec())
                ready = evaluate(self.project, SLUG)
                self.assertNotIn("T1", ready["held"])
                self.assertIn(f"Approval implied: {kind} change (T1)", ready["text"])
                # Implied is not the yes: a later real yes is still recorded.
                self.assertIsNone(self.state()["approvals"][self.approval]["recorded"])

    def test_any_other_change_gets_one_card_and_never_a_silent_skip(self):
        self.commit("src/app.py")
        before = self.log_bytes()
        with self.assertRaises(EngineError) as caught:
            self.verify("yes")
        message = caught.exception.message
        self.assertIn("Card: Wait for the approval of security lead before verify (T1)?", message)
        self.assertIn("- Wait for the approval (Recommended): nothing changes", message)
        self.assertIn("- Skip it, with a reason:", message)
        self.assertEqual(self.log_bytes(), before)
        card = self.gate("walk")
        self.assertIn("Card: Wait for the approval of security lead before the build walk (T1)?", card["card_text"])
        self.assertFalse(card["wrote"])
        # Wait: nothing changes; the task stays held.
        waited = self.gate("verify", "yes")
        self.assertFalse(waited["wrote"])
        self.assertIn("Wait for the approval", waited["ending"])
        self.assertEqual(self.kind_of("T1"), "approval")
        for words in (("skip",), ("skip", "reason"), ("skip", "reason", " ")):
            with self.subTest(words=words), self.assertRaises(EngineError) as caught:
                self.gate("verify", *words, "yes")
            self.assertIn("never a silent skip", caught.exception.message)
        self.assertEqual(self.log_bytes(), before)
        self.assertNotIn("## Trace", self.spec())
        # Skip, with a reason: the spec Trace has it and the hold is released.
        done = self.gate("verify", "skip", "reason", REASON, "yes")
        self.assertEqual(done["appended"], ["approval.skipped"])
        skipped = self.of("approval.skipped")[-1]
        self.assertEqual((skipped["how"], skipped["reason"], skipped["who"]), ("skipped", REASON, "tester"))
        self.assertIn(f"- approval gate, verify: Approval skipped: {REASON} (T1), by tester, "
                      f"{skipped['on']}.", self.spec())
        self.assertNotEqual(self.kind_of("T1"), "approval")
        self.assertIn(f"Approval skipped: {REASON} (T1)", evaluate(self.project, SLUG)["text"])
        self.assertTrue(self.verify("yes")["wrote"])
        # A recorded skip is not the yes: the real yes is still recorded later.
        later = question_word(self.project, ["approval", SLUG, self.approval, "role", "security lead", "who",
                                             "person B", "quote", "Fine.", "yes"])
        self.assertTrue(later["wrote"])

    def test_build_walk_names_the_gate(self):
        # No change yet, so nothing implies the approval: the task stays held, nothing is recorded, the one card is
        # shown, and neither step points at a gate word as an extra step.
        before = self.log_bytes()
        out = self.call(build_word, "next", SLUG)
        row = next(item for item in out["waiting"] if item["handle"] == "T1")
        self.assertEqual(row["why"], "held for approval by security lead")
        self.assertNotIn("T1", [task["handle"] for entry in out["branches"] for task in entry["tasks"]])
        self.assertIn("Card: Wait for the approval of security lead before the build walk (T1)?", out["ending"])
        self.assertNotIn("Approval gate:", out["ending"])
        self.assertNotIn(f"`record-approval {SLUG} gate walk`", out["ending"])
        self.assertFalse(out["wrote"])
        ready = evaluate(self.project, SLUG)
        self.assertIn("T1", ready["held"])
        self.assertIn("Card: Wait for the approval of security lead before the ready check (T1)?", ready["text"])
        self.assertNotIn(f"`record-approval {SLUG} gate ready`", ready["text"])
        self.assertNotIn("An approval still waits", ready["text"])
        self.assertEqual(ready["wrote"], [])
        self.assertEqual(self.log_bytes(), before)
        self.assertEqual(self.of("approval.skipped"), [])
        self.assertEqual(self.kind_of("T1"), "approval")


class ReadyAndWalkRecord(Gates):
    """The ready check and the build walk record an implied approval themselves, once, with no other command."""

    KINDS = (("tests/test_import.py", "test-only"), ("docs/import.md", "docs-only"), (".gitignore", "chore-only"))

    @staticmethod
    def reason(ready: dict, handle: str) -> str:
        return next(row["reason"] for row in ready["tasks"] if row["task"] == handle)

    def hint_absent(self, text: str) -> None:
        for gate in ("ready", "walk"):
            self.assertNotIn(f"record-approval {SLUG} gate {gate}`", text)
        self.assertNotIn("Approval gate:", text)
        self.assertNotIn("An approval still waits", text)
        self.assertNotIn("Card: Wait for the approval", text)

    def test_the_ready_check_records_each_implied_kind(self):
        for path, kind in self.KINDS:
            with self.subTest(kind=kind):
                self.setUp()
                self.commit(path)
                line = f"Approval implied: {kind} change (T1)"
                ready = evaluate(self.project, SLUG)
                self.assertIn(line, ready["text"])
                self.hint_absent(ready["text"])
                self.assertNotIn("approval", self.reason(ready, "T1"))
                self.assertNotEqual(self.kind_of("T1"), "approval")
                skipped = self.of("approval.skipped")
                self.assertEqual([(item["how"], item["gate"], item["reason"], item["tasks"]) for item in skipped],
                                 [("implied", "ready", f"{kind} change", [self.task("T1")])])
                self.assertIn(f"- approval gate, ready: {line}.", self.spec())
                self.assertIn(f"{SPECS}/{SLUG}/spec.md", ready["wrote"])
                # Implied is not the yes.
                self.assertIsNone(self.state()["approvals"][self.approval]["recorded"])
                # Once: the ready check, the build walk and the ready check again add nothing.
                walk = self.call(build_word, "next", SLUG)
                again = evaluate(self.project, SLUG)
                self.assertEqual(len(self.of("approval.skipped")), 1)
                self.assertEqual(self.spec().count(line), 1)
                self.assertIn(line, again["text"])
                self.assertEqual(again["wrote"], [])
                self.assertFalse(walk["wrote"])
                self.hint_absent(walk["text"] + walk["ending"])
                self.assertNotIn("T1", [row["handle"] for row in walk["waiting"]])

    def test_the_build_walk_records_each_implied_kind(self):
        for path, kind in self.KINDS:
            with self.subTest(kind=kind):
                self.setUp()
                self.commit(path)
                line = f"Approval implied: {kind} change (T1)"
                walk = self.call(build_word, "next", SLUG)
                self.assertTrue(walk["wrote"])
                self.assertEqual(walk["appended"], ["approval.skipped"])
                self.assertIn(line, walk["text"])
                self.hint_absent(walk["text"] + walk["ending"])
                self.assertNotIn("T1", [row["handle"] for row in walk["waiting"]])
                self.assertNotEqual(self.kind_of("T1"), "approval")
                skipped = self.of("approval.skipped")
                self.assertEqual([(item["how"], item["gate"], item["reason"]) for item in skipped],
                                 [("implied", "walk", f"{kind} change")])
                self.assertIn(f"- approval gate, walk: {line}.", self.spec())
                self.assertIsNone(self.state()["approvals"][self.approval]["recorded"])
                # Once: the walk again and the ready check add nothing.
                again = self.call(build_word, "next", SLUG)
                ready = evaluate(self.project, SLUG)
                self.assertFalse(again["wrote"])
                self.assertEqual(ready["wrote"], [])
                self.assertEqual(len(self.of("approval.skipped")), 1)
                self.assertEqual(self.spec().count(line), 1)
                self.assertIn(line, ready["text"])
                self.assertNotIn("approval", self.reason(ready, "T1"))

    def test_another_change_stays_held_and_records_nothing(self):
        self.commit("src/app.py")
        before, spec = self.log_bytes(), self.spec()
        for _ in range(2):
            walk = self.call(build_word, "next", SLUG)
            ready = evaluate(self.project, SLUG)
            self.assertFalse(walk["wrote"])
            self.assertEqual(ready["wrote"], [])
            self.assertIn("Card: Wait for the approval of security lead before the build walk (T1)?", walk["ending"])
            self.assertIn("- Skip it, with a reason:", walk["ending"])
            self.assertIn("Never a silent skip.", walk["ending"])
            self.assertIn("Card: Wait for the approval of security lead before the ready check (T1)?", ready["text"])
            self.assertIn("T1", ready["held"])
            self.assertNotIn("Approval implied", walk["text"] + walk["ending"] + ready["text"])
            self.assertNotIn(f"`record-approval {SLUG} gate ready`", ready["text"])
            self.assertNotIn("Approval gate:", walk["ending"])
        self.assertEqual(self.kind_of("T1"), "approval")
        self.assertEqual(self.log_bytes(), before)
        self.assertEqual(self.spec(), spec)
        self.assertEqual(self.of("approval.skipped"), [])


class MergeLine(BuildCase):
    beside = False

    def setUp(self):
        super().setUp()
        spec = self.project / SPECS / SLUG / "spec.md"
        spec.parent.mkdir(parents=True, exist_ok=True)
        spec.write_text(SPEC, encoding="utf-8")
        commit_all(self.project, "spec")
        question_word(self.project, ["approval", SLUG, "request", "security lead", "holds", "T1", "yes"])
        self.body = self.tmp / "body.md"
        self.body.write_text("The change adds the nightly import feature.\n", encoding="utf-8")

    def ship(self, pairs, *words) -> dict:
        with replay_many(pairs):
            return ship_git.ship_word(self.project, [*words, *self.where])

    def change(self, path: str) -> None:
        write(self.code, {path: "one change\n"})
        self.call(commit_command, SLUG, "files", path, "message", "T1", "tasks", "T1", "handover-file",
                  self.handover_file(), "and-push", "yes")
        self.ship(GH_OPEN, "pr", SLUG, "title", "Import", "body-file", str(self.body), "yes")

    def test_an_implied_approval_goes_on_the_merge_line(self):
        self.change("docs/import.md")
        out = self.ship(GH_GREEN, "merge", SLUG, "yes")
        self.assertIn("; Approval implied: docs-only change (T1))", out["text"].splitlines()[0])
        self.assertIn("approval.skipped", out["appended"])
        spec = (self.project / SPECS / SLUG / "spec.md").read_text(encoding="utf-8")
        self.assertIn("- approval gate, merge: Approval implied: docs-only change (T1).", spec)

    def test_a_skip_reason_goes_on_the_merge_line(self):
        self.change("src/app.py")
        with self.assertRaises(EngineError) as caught:
            self.ship(GH_GREEN[:2], "merge", SLUG, "yes")
        self.assertIn("Card: Wait for the approval of security lead before the merge (T1)?", caught.exception.message)
        self.assertIn("Nothing was merged.", caught.exception.message)
        self.assertEqual(self.of("pr.merged"), [])
        question_word(self.project, ["approval", SLUG, "gate", "merge", "skip", "reason", REASON, "yes"])
        git(self.project, "add", "-A")
        git(self.project, "commit", "-q", "-m", "trace")
        out = self.ship(GH_GREEN, "merge", SLUG, "yes")
        self.assertIn(f"; Approval skipped: {REASON} (T1), by tester", out["text"].splitlines()[0])
        self.assertEqual(len(self.of("pr.merged")), 1)


class GuideText(unittest.TestCase):
    def test_the_guides_say_the_gate(self):
        from support import V2  # noqa: PLC0415

        text = (V2 / "skills" / f"{names.SKILL_PREFIX}walk" / "references" / "questions.md").read_text(encoding="utf-8")
        for needle in ("`Approval implied: <kind> change (T<n>)`", "**Wait for the approval (Recommended)**",
                       "**Skip it, with a reason**", "the spec Trace and on the merge line",
                       "releases the hold on its tasks", "Never a silent skip"):
            self.assertIn(needle, text)
        for parts, gate in ((("ship", "merge.md"), "gate merge skip reason"),
                            (("verify", "verify-tasks.md"), "gate verify skip reason"),
                            (("walk", "ready-check.md"), "gate ready"),
                            (("build", "build-task.md"), "gate walk")):
            with self.subTest(guide=parts):
                guide = (V2 / "skills" / f"{names.SKILL_PREFIX}{parts[0]}" / "references" / parts[1]).read_text(
                    encoding="utf-8")
                self.assertIn("`Approval implied: <kind> change (T<n>)`", guide)
                self.assertIn(gate, guide)
                if parts[1] != "ready-check.md":
                    self.assertIn("**Wait for the approval (Recommended)** or **Skip it, with a reason**", guide)


if __name__ == "__main__":
    unittest.main()
