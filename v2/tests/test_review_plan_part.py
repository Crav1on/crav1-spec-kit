"""The review-plan part (2.0.0-alpha.36, A5 D6, C075, C076, C079): the plan review's findings one at a time, the
plan patch catalog, a spec finding back to its spec part, a blocking finding holding the plan, and the walk's end.
Synthetic names only."""

from __future__ import annotations

import unittest

from plan_fixtures import SLUG, git_repo, make_spec, plan_payload
from support import remove, temp_dir

from crav1_2.critique import critique_word
from crav1_2.errors import EngineError
from crav1_2.flows import load_clean
from crav1_2.fold import fold_events
from crav1_2.parts import part_finish, part_reopen
from crav1_2.plan import plan_word
from crav1_2.repo import read_events
from crav1_2.walk_runner import flow_next
from crav1_2 import view_model as vm

FLOW = "tighten-and-plan"


def answer(*findings: dict) -> dict:
    return {"check": "plan", "target": "spec", "ref": SLUG, "findings": list(findings)}


class Base(unittest.TestCase):
    def setUp(self):
        self.root = temp_dir()
        self.addCleanup(lambda: remove(self.root))
        git_repo(self.root)
        make_spec(self.root)
        plan_word(self.root, ["write", SLUG, "yes"], plan_payload())

    def record(self, *findings: dict) -> dict:
        return critique_word(self.root, ["record", "check-plan", SLUG, "yes"], answer(*findings))

    def review(self) -> dict:
        return plan_word(self.root, ["review", SLUG], None)

    def patch(self, *words: str) -> dict:
        return plan_word(self.root, ["patch", SLUG, *words], None)

    def state(self) -> dict:
        return fold_events(read_events(self.root))

    def tasks(self) -> list[dict]:
        state = self.state()
        rec = vm.slices_by_slug(state)[SLUG]
        return [task for task in vm.slice_tasks(state, rec["slice"]) if not task.get("removed")]

    def finish_all(self) -> None:
        for part in load_clean(FLOW, self.root)["parts"]:
            part_finish(self.root, FLOW, SLUG, part["id"])


class ReviewPlan(Base):
    def test_review_plan_part_walks_findings_one_at_a_time(self):
        before = self.review()
        self.assertIsNone(before["next"])
        self.assertIn("check-plan", before["ending"])
        out = self.record({"severity": "major", "text": "T1 reads and parses in one task.", "where": "T1"},
                          {"severity": "minor", "text": "T3 has no integration check.", "where": "T3"},
                          {"severity": "minor", "text": "T4 is not needed for v0.", "where": "tasks"})
        first, second, third = out["handles"]
        shown = self.review()
        self.assertEqual((shown["next"]["handle"], shown["next"]["place"], shown["next"]["count"]), (first, 1, 3))
        self.assertEqual(shown["text"].count("Finding "), 1, "one card, never a batch")
        self.assertEqual([option["word"] for option in shown["next"]["options"]],
                         ["split-task", "add-verify", "add-wait", "fix-covers", "strike"])
        self.assertIn("review-plan", shown["ending"])
        # Strike the first with a why: the walk moves to the second.
        critique_word(self.root, ["strike", first, "why", "Reading and parsing are one small step", "yes"])
        shown = self.review()
        self.assertEqual((shown["next"]["handle"], shown["next"]["place"]), (second, 2))
        # Fix the second from the catalog: one more verify kind, and the finding is linked.
        preview = self.patch(second, "add-verify", "T3", "integration")
        self.assertFalse(preview["wrote"])
        self.assertEqual(self.review()["next"]["handle"], second, "a preview handles nothing")
        done = self.patch(second, "add-verify", "T3", "integration", "yes")
        self.assertEqual(done["appended"], ["task.changed"])
        retry = next(task for task in self.tasks() if task["label"] == "Retry a failed import once")
        self.assertEqual(retry["checks"], ["lint", "unit", "integration"])
        self.assertIn(done["finding"], retry["links"])
        self.assertEqual(self.review()["next"]["handle"], third)
        with self.assertRaises(EngineError) as caught:
            self.patch(second, "add-verify", "T3", "e2e")
        self.assertIn("already fixed", str(caught.exception))
        with self.assertRaises(EngineError) as caught:
            self.patch(third, "rewrite-plan", "T4")
        self.assertIn("plan patch catalog has", str(caught.exception))
        self.patch(third, "add-wait", "T4", "on", "T3", "yes")
        last = self.review()
        self.assertIsNone(last["next"])
        self.assertIn("fixed, struck or sent back", last["text"])

    def test_plan_patch_catalog_split_task(self):
        out = self.record({"severity": "major", "text": "T1 is too big to test on its own.", "where": "T1"})
        handle = out["handles"][0]
        first = self.tasks()[0]
        done = self.patch(handle, "split-task", "T1", "into", "Read the feed file", "Parse the feed rows", "yes")
        self.assertEqual(done["appended"], ["task.created", "task.created", "task.changed", "task.removed",
                                            "task.changed"])
        state = self.state()
        self.assertEqual(state["tasks"][first["task"]]["removed"]["replaced_by"] is not None, True)
        made = [task for task in self.tasks() if task["label"] in ("Read the feed file", "Parse the feed rows")]
        self.assertEqual(len(made), 2)
        for task in made:
            self.assertEqual((task["step"], task["covers"], task["checks"], task["files"]),
                             ("S1", ["AC1"], ["lint", "unit"], ["src/feed/*.py"]))
        self.assertEqual(made[1]["after_tasks"], [made[0]["task"]])
        retry = next(task for task in self.tasks() if task["label"] == "Retry a failed import once")
        self.assertIn(made[1]["task"], retry["after_tasks"], "a task that waited on T1 waits on the last new one")
        self.assertNotIn(first["task"], retry["after_tasks"])
        self.assertIn(done["finding"], made[0]["links"])
        self.assertIsNone(self.review()["next"])
        handles = vm.task_handles(state)
        self.assertEqual([handles[task["task"]] for task in made], ["T5", "T6"])

    def test_plan_patch_catalog_fix_covers(self):
        out = self.record({"severity": "major", "text": "T4 covers S2 but proves AC2.", "where": "T4"})
        with self.assertRaises(EngineError) as caught:
            self.patch(out["handles"][0], "fix-covers", "T4", "AC9")
        self.assertIn("the spec has no AC9", str(caught.exception))
        self.patch(out["handles"][0], "fix-covers", "T4", "AC2,S2", "yes")
        secret = next(task for task in self.tasks() if task["label"] == "Set up the nightly schedule secret")
        self.assertEqual(secret["covers"], ["AC2", "S2"])
        self.assertIsNone(self.review()["next"])

    def test_spec_tagged_finding_reopens_spec_part(self):
        self.finish_all()
        out = self.record({"severity": "major", "text": "The checks do not say what a failed import is.",
                           "where": "spec.md Acceptance checks"},
                          {"severity": "minor", "text": "T2 names no files.", "where": "T2"})
        spec_finding = out["handles"][0]
        card = self.review()["next"]
        self.assertEqual(card["spec_part"], "tighten-checks")
        self.assertEqual([option["word"] for option in card["options"]], ["reopen-spec", "strike"])
        call = card["options"][0]["call"]
        self.assertEqual(call, f"part-reopen {FLOW} {SLUG} tighten-checks because finding {spec_finding}")
        with self.assertRaises(EngineError) as caught:
            self.patch(spec_finding, "fix-covers", "T1", "AC1")
        self.assertIn("names the spec", str(caught.exception))
        words = call.split()
        part_reopen(self.root, words[1], words[2], words[3:])
        self.assertEqual(self.review()["next"]["place"], 2, "the walk continues with the next finding")
        walk = flow_next(self.root, FLOW, SLUG)
        self.assertEqual(walk["next"]["part"], "tighten-checks")
        self.assertIn(spec_finding, walk["next"]["reason"])

    def test_blocking_finding_holds_plan(self):
        out = self.record({"severity": "blocker", "text": "The spec does not say who owns a late feed.",
                           "where": "spec.md Users and journeys", "blocks": "plan"})
        self.assertEqual(len(out["questions"]), 1)
        state = self.state()
        held = vm.task_states(state, SLUG)
        self.assertTrue(held)
        self.assertTrue(all(row["state"] == "held" for row in held.values()))
        with self.assertRaises(EngineError) as caught:
            plan_word(self.root, ["check", SLUG], None)
        self.assertIn("holds planning", str(caught.exception))
        self.assertIn(out["questions"][0], str(caught.exception))
        card = self.review()["next"]
        self.assertIn("It blocks planning", card["text"])
        self.assertEqual(card["spec_part"], "tighten")

    def test_walk_ends_with_ready_check(self):
        flow = load_clean(FLOW, self.root)
        self.assertEqual(flow["parts"][-1]["id"], "review-plan")
        for part in flow["parts"][:-1]:
            part_finish(self.root, FLOW, SLUG, part["id"])
        walk = flow_next(self.root, FLOW, SLUG)
        self.assertEqual(walk["next"]["part"], "review-plan")
        self.assertEqual(walk["next"]["step"], "crav1-review-plan")
        part_finish(self.root, FLOW, SLUG, "review-plan")
        done = flow_next(self.root, FLOW, SLUG)
        self.assertIsNone(done["next"])
        self.assertIn("ready-check", done["run_next"])


if __name__ == "__main__":
    unittest.main()
