"""make-plan turns a constraint where a named person gives a yes into an approval that holds its tasks (C046, 1.x
plan-from-spec write.md and approval_needed.py gates).

The holds are suggested from the task labels; the payload's approvals names them instead; a constraint with no
matching task is asked once; an approval with the same role and what is never written twice; no yes is recorded.
Synthetic names only.
"""

from __future__ import annotations

import unittest

from plan_fixtures import SLUG, git_repo, make_spec, plan_payload
from support import SPECS, remove, temp_dir

from crav1_2 import names
from crav1_2 import view_model as vm
from crav1_2.errors import EngineError
from crav1_2.fold import fold_events
from crav1_2.plan import plan_word
from crav1_2.ready_check import evaluate
from crav1_2.repo import read_events

SECURITY = "The security lead gives a yes before the retry goes live."
DASHBOARD = "Person B approves the dashboard."


class PlanApprovals(unittest.TestCase):
    def setUp(self):
        self.root = temp_dir()
        self.addCleanup(lambda: remove(self.root))
        git_repo(self.root)
        make_spec(self.root)
        path = self.root / SPECS / SLUG / "spec.md"
        text = path.read_text(encoding="utf-8")
        at = text.index("The feed stays on the secure channel.")
        end = text.index("\n", at)
        path.write_text(text[:end + 1] + f"- {SECURITY}\n- {DASHBOARD}\n" + text[end + 1:], encoding="utf-8")

    def write(self, yes=True, **over) -> dict:
        return plan_word(self.root, ["write", SLUG, *(["yes"] if yes else [])], plan_payload(**over))

    def events(self, kind: str) -> list[dict]:
        return [event["data"] for event in read_events(self.root) if event["type"] == kind]

    def test_suggested_holds_one_question_and_no_second_item(self):
        preview = self.write(yes=False)
        card = preview["card_text"]
        self.assertIn("- the yes of security lead before the retry goes live: holds T3 Retry a failed import once "
                      "(suggested)", card)
        self.assertIn("- the yes of Person B before the dashboard: no task matches. Which tasks does it hold?", card)
        before = len(read_events(self.root))
        with self.assertRaises(EngineError) as caught:
            self.write()
        self.assertIn("Refused: which tasks does each of these yeses hold? the yes of Person B before the dashboard.",
                      caught.exception.message)
        self.assertEqual(caught.exception.message.count("which tasks"), 1)
        self.assertEqual(len(read_events(self.root)), before)
        done = self.write(approvals={"Person B": ["#1"]})
        self.assertEqual(done["appended"].count("approval.requested"), 2)
        state = fold_events(read_events(self.root))
        handles = vm.task_handles(state)
        made = {item["role"]: ([handles[task] for task in item["holds"]], item["what"])
                for item in self.events("approval.requested")}
        self.assertEqual(made, {"security lead": (["T3"], "the retry goes live"),
                                "Person B": (["T1"], "the dashboard")})
        self.assertEqual(self.events("approval.recorded"), [])
        self.assertNotIn("Approved:", (self.root / SPECS / SLUG / "spec.md").read_text(encoding="utf-8"))
        self.assertNotIn("Approved:", (self.root / SPECS / SLUG / "plan.md").read_text(encoding="utf-8"))
        held = evaluate(self.root, SLUG)["held"]
        self.assertIn("T1", held)
        self.assertIn("T3", held)
        again = self.write(approvals={"Person B": ["#1"]})
        self.assertNotIn("approval.requested", again["appended"])
        self.assertEqual(len(self.events("approval.requested")), 2)
        self.assertIn("no second item", again["card_text"])

    def test_approvals_names_only_a_constraint_role(self):
        with self.assertRaises(EngineError) as caught:
            self.write(yes=False, approvals={"product owner": ["#1"]})
        self.assertIn("no constraint of the spec names as giving a yes", caught.exception.message)


class GuideText(unittest.TestCase):
    def test_make_plan_says_the_approval_rule(self):
        from support import V2  # noqa: PLC0415

        text = (V2 / "skills" / f"{names.SKILL_PREFIX}walk" / "references" / "make-plan.md").read_text(encoding="utf-8")
        for needle in ("gives a yes before", "`approvals`", "one approval that holds the tasks that do that work",
                       "never written a second time", "asks once", "never records the yes and never writes `Approved:`"):
            self.assertIn(needle, text)
        self.assertIn("The guided and host-setup runs come in a later version.", text)


if __name__ == "__main__":
    unittest.main()
