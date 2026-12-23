"""make-plan (2.0.0-alpha.36, C068 to C071): plan check, what-have-I-missed, plan.md as build reasoning only, and
the tasks cut as events grouped by spec step. Synthetic names only."""

from __future__ import annotations

import unittest

from plan_fixtures import SLUG, git_repo, make_spec, plan_payload
from support import SPECS, remove, snapshot, temp_dir

from crav1_2.errors import EngineError
from crav1_2.fold import fold_events
from crav1_2.plan import plan_word
from crav1_2.repo import read_events
from crav1_2.spec_lifecycle import lifecycle_word
from crav1_2.task_fields import kind
from crav1_2 import view_model as vm


class Base(unittest.TestCase):
    def setUp(self):
        self.root = temp_dir()
        self.addCleanup(lambda: remove(self.root))
        git_repo(self.root)

    def write(self, payload=None, yes=True) -> dict:
        return plan_word(self.root, ["write", SLUG, *(["yes"] if yes else [])], payload or plan_payload())

    def tasks(self) -> list[dict]:
        state = fold_events(read_events(self.root))
        rec = vm.slices_by_slug(state)[SLUG]
        return [task for task in vm.slice_tasks(state, rec["slice"]) if not task.get("removed")]

    def created(self) -> list[dict]:
        return [event for event in read_events(self.root) if event["type"] == "task.created"]


class PlanCheck(Base):
    def test_plan_check_stops_without_primary_user(self):
        make_spec(self.root, primary=False)
        with self.assertRaises(EngineError) as caught:
            plan_word(self.root, ["check", SLUG], None)
        self.assertIn("plan check stops", str(caught.exception))
        self.assertIn("a primary user", str(caught.exception))
        self.assertNotIn("a v0", str(caught.exception))
        before = snapshot(self.root)
        with self.assertRaises(EngineError):
            self.write()
        self.assertEqual(before, snapshot(self.root), "a stopped check writes nothing")

    def test_plan_check_names_every_missing_part(self):
        make_spec(self.root, v0=False, non_goals=False)
        with self.assertRaises(EngineError) as caught:
            plan_word(self.root, ["check", SLUG], None)
        self.assertIn("a v0", str(caught.exception))
        self.assertIn("non-goals", str(caught.exception))

    def test_plan_check_passes_and_names_the_facts(self):
        make_spec(self.root)
        out = plan_word(self.root, ["check", SLUG], None)
        self.assertTrue(out["ready"])
        self.assertTrue(out["facts"]["v0"].startswith("v0"))
        self.assertIn("Person A, the operator", out["facts"]["primary_user"])
        self.assertIn("make-plan", out["ending"])

    def test_retired_spec_refused(self):
        make_spec(self.root)
        lifecycle_word(self.root, "retire", [SLUG, "yes"])
        for word in ("check", "missed"):
            with self.assertRaises(EngineError) as caught:
                plan_word(self.root, [word, SLUG], None)
            self.assertIn("retired", str(caught.exception))
        with self.assertRaises(EngineError):
            self.write()
        self.assertEqual(self.created(), [])

    def test_not_a_2_0_spec_refused(self):
        make_spec(self.root)
        with self.assertRaises(EngineError) as caught:
            plan_word(self.root, ["check", "no-such-spec"], None)
        self.assertIn("make-plan plans only a 2.0 spec", str(caught.exception))


class PlanWrite(Base):
    def setUp(self):
        super().setUp()
        make_spec(self.root)

    def test_what_have_i_missed_runs_before_cut(self):
        preview = self.write(yes=False)
        self.assertFalse(preview["wrote"])
        self.assertEqual(self.created(), [], "the preview cuts nothing")
        self.assertFalse((self.root / SPECS / SLUG / "plan.md").exists())
        card = preview["card_text"]
        self.assertLess(card.index("What may this plan miss?"), card.index("Tasks for"))
        self.assertIn("The partner's test feed is not named yet.", preview["missed"])
        # A cut that leaves AC2 uncovered: the engine's own point names it, before any task exists.
        payload = plan_payload(tasks=plan_payload()["tasks"][:2])
        short = self.write(payload, yes=False)
        self.assertTrue(any(point.startswith("AC2 has no task") for point in short["missed"]))
        self.assertTrue(any(point.startswith("Step S2 has no task") for point in short["missed"]))
        alone = plan_word(self.root, ["missed", SLUG], None)
        self.assertTrue(any(point.startswith("AC1 has no task") for point in alone["missed"]))
        self.assertFalse(alone["wrote"])

    def test_plan_md_holds_reasoning_only(self):
        out = self.write()
        self.assertTrue(out["wrote"])
        text = (self.root / SPECS / SLUG / "plan.md").read_text(encoding="utf-8")
        for heading in ("## Build constraints", "## Approach", "## Built pieces", "## Risks"):
            self.assertIn(heading, text)
        self.assertIn("Lint with ruff.", text)
        for task in plan_payload()["tasks"]:
            self.assertNotIn(task["label"], text, "no task goes into plan.md")
        for word in ("- [ ]", "AC1", "AC2", "T1", "Given", "Then"):
            self.assertNotIn(word, text)
        self.assertIn("review-plan", out["ending"])

    def test_tasks_cut_as_events_grouped_by_step(self):
        payload = plan_payload()
        # Said out of step order: the cut groups them by spec step.
        payload["tasks"] = [payload["tasks"][3], payload["tasks"][0], payload["tasks"][2], payload["tasks"][1]]
        payload["tasks"][2]["after"] = ["S1"]
        out = self.write(payload)
        created = self.created()
        self.assertEqual([event["data"]["step"] for event in created], ["S1", "S1", "S2", "S2"])
        for event in created:
            self.assertTrue(event["data"]["covers"])
            self.assertTrue(event["data"]["checks"])
            self.assertTrue(event.get("for"))
        handles = [row["handle"] for row in out["tasks"]]
        self.assertEqual(handles, ["T1", "T2", "T3", "T4"])
        state = fold_events(read_events(self.root))
        names = vm.task_handles(state)
        self.assertEqual([names[event["data"]["task"]] for event in created], handles)
        build = next(event["data"] for event in created if event["data"]["label"] == "Read the partner feed")
        self.assertEqual((build["checks"], build["files"]), (["lint", "unit"], ["src/feed/*.py"]))
        tasks_md = (self.root / SPECS / SLUG / "tasks.md").read_text(encoding="utf-8")
        self.assertIn("Read the partner feed", tasks_md)

    def test_guided_task_gets_manual_check_and_steps_file(self):
        out = self.write()
        guided = [task for task in self.tasks() if kind(task) == "guided"]
        self.assertEqual(len(guided), 1)
        self.assertEqual(guided[0]["checks"], ["manual"])
        self.assertEqual(out["manual"], [f"{SPECS}/{SLUG}/manual/T2.md"])
        steps = (self.root / SPECS / SLUG / "manual" / "T2.md").read_text(encoding="utf-8")
        self.assertIn("1. Open the import log", steps)
        self.assertIn("2. Say whether the feed rows match", steps)
        self.assertEqual([kind(task) for task in self.tasks()], ["build", "guided", "build", "host-setup"])
        for task in self.tasks():
            self.assertNotIn("kind", task)

    def test_no_inferred_wait(self):
        self.write()
        tasks = self.tasks()
        waits = {task["label"]: task.get("after_tasks") for task in tasks}
        first, guided = tasks[0]["task"], tasks[1]["task"]
        self.assertEqual(waits["Read the partner feed"], [])
        self.assertEqual(waits["Check the feed by hand with the operator"], [], "same step, said no wait")
        self.assertEqual(waits["Set up the nightly schedule secret"], [], "a later step waits only when said")
        self.assertEqual(waits["Retry a failed import once"], [first, guided], "after S1: the tasks of S1")

    def test_checks_name_the_linter_and_a_verify_kind(self):
        payload = plan_payload()
        payload["tasks"][0]["checks"] = ["unit"]
        with self.assertRaises(EngineError) as caught:
            self.write(payload)
        self.assertIn("no lint check", str(caught.exception))
        payload["tasks"][0]["checks"] = ["lint"]
        with self.assertRaises(EngineError) as caught:
            self.write(payload)
        self.assertIn("no verify kind", str(caught.exception))
        payload = plan_payload()
        payload["tasks"][0]["covers"] = ["AC9"]
        with self.assertRaises(EngineError) as caught:
            self.write(payload)
        self.assertIn("which the spec does not have", str(caught.exception))
        payload = plan_payload()
        payload["tasks"][0]["after"] = ["#3"]
        with self.assertRaises(EngineError) as caught:
            self.write(payload)
        self.assertIn("not an earlier task", str(caught.exception))
        self.assertEqual(self.created(), [])

    def test_files_likely_touched_from_code_check_kept(self):
        plan = self.root / SPECS / SLUG / "plan.md"
        plan.write_text("# Plan\n\n## Files likely touched\n\n- src/feed/reader.py\n", encoding="utf-8")
        self.write()
        text = plan.read_text(encoding="utf-8")
        self.assertIn("## Files likely touched\n\n- src/feed/reader.py\n", text)
        self.assertLess(text.index("## Approach"), text.index("## Files likely touched"))

    def test_built_pieces_read_from_work_branches(self):
        self.write()
        state = fold_events(read_events(self.root))
        from crav1_2.plan import built_pieces  # noqa: PLC0415

        self.assertEqual(built_pieces(state, SLUG), [])
        # A work branch on the log that holds T1: the plan names it as a built piece, and nothing is checked out.
        from crav1_2.ids import new_id  # noqa: PLC0415
        from crav1_2.repo import append_events  # noqa: PLC0415
        from crav1_2.ship_git import event  # noqa: PLC0415

        first = self.tasks()[0]
        append_events(self.root, [event("branch.created", {"branch": new_id("branch"), "name": "feat/feed-reader",
                                                           "base": "main", "slice": first["slice"],
                                                           "tasks": [first["task"]]})])
        state = fold_events(read_events(self.root))
        self.assertEqual(built_pieces(state, SLUG),
                         ["feat/feed-reader: T1 Read the partner feed; no pull request yet"])
        # A rerun of the cut keeps the tasks already cut: no second task.created, the same handles.
        before = len(self.created())
        again = self.write(self.with_pieces({"feat/feed-reader": "leave"}))
        self.assertEqual(len(self.created()), before)
        self.assertEqual([row["handle"] for row in again["tasks"]], ["T1", "T2", "T3", "T4"])
        self.assertTrue(all(row["kept"] for row in again["tasks"]))
        self.assertIn("already cut", again["card_text"])
        text = (self.root / SPECS / SLUG / "plan.md").read_text(encoding="utf-8")
        self.assertIn("- feat/feed-reader: T1 Read the partner feed; no pull request yet; choice: leave", text)

    # Built pieces (2.0.0-alpha.47, rollup 2.5): finish, add-a-test or leave, one choice per piece.
    def with_pieces(self, pieces: dict) -> dict:
        return {**plan_payload(), "pieces": pieces}

    def one_piece(self) -> int:
        """The first cut, then one work branch holding T1: one built piece, feat/feed-reader."""
        from crav1_2.ids import new_id  # noqa: PLC0415
        from crav1_2.repo import append_events  # noqa: PLC0415
        from crav1_2.ship_git import event  # noqa: PLC0415

        self.write()
        first = self.tasks()[0]
        append_events(self.root, [event("branch.created", {"branch": new_id("branch"), "name": "feat/feed-reader",
                                                           "base": "main", "slice": first["slice"],
                                                           "tasks": [first["task"]]})])
        return len(self.created())

    def test_built_piece_finish_cuts_a_task(self):
        before = self.one_piece()
        preview = self.write(self.with_pieces({"feat/feed-reader": "finish"}), yes=False)
        self.assertIn("Built pieces, each finish (one task), add-a-test (one test task) or leave (nothing):",
                      preview["card_text"])
        self.assertIn("- feat/feed-reader: finish | add-a-test | leave (chosen: finish)", preview["card_text"])
        done = self.write(self.with_pieces({"feat/feed-reader": "finish"}))
        made = self.created()[before:]
        self.assertEqual(len(made), 1)
        self.assertEqual(made[0]["data"]["label"], "Finish the built piece feat/feed-reader")
        self.assertEqual(made[0]["data"]["checks"], ["lint", "unit"])
        self.assertEqual(done["pieces"], [{"name": "feat/feed-reader", "choice": "finish"}])
        text = (self.root / SPECS / SLUG / "plan.md").read_text(encoding="utf-8")
        self.assertIn("; no pull request yet; choice: finish", text)
        # A rerun keeps it: the same label is not cut twice.
        self.write(self.with_pieces({"feat/feed-reader": "finish"}))
        self.assertEqual(len(self.created()), before + 1)

    def test_built_piece_add_a_test_cuts_a_test_task(self):
        before = self.one_piece()
        self.write(self.with_pieces({"feat/feed-reader": {"choice": "add-a-test", "checks": "integration"}}))
        made = self.created()[before:]
        self.assertEqual(len(made), 1)
        self.assertEqual(made[0]["data"]["label"], "Add a test for the built piece feat/feed-reader")
        self.assertEqual(made[0]["data"]["checks"], ["integration"])
        text = (self.root / SPECS / SLUG / "plan.md").read_text(encoding="utf-8")
        self.assertIn("; choice: add-a-test", text)
        with self.assertRaises(EngineError) as caught:
            self.write(self.with_pieces({"feat/feed-reader": {"choice": "finish", "checks": "unit"}}))
        self.assertIn("only add-a-test takes checks", caught.exception.message)

    def test_built_piece_leave_cuts_nothing(self):
        before = self.one_piece()
        out = self.write(self.with_pieces({"feat/feed-reader": "leave"}))
        self.assertEqual(len(self.created()), before)
        self.assertEqual(out["pieces"], [{"name": "feat/feed-reader", "choice": "leave"}])
        text = (self.root / SPECS / SLUG / "plan.md").read_text(encoding="utf-8")
        self.assertIn("; choice: leave", text)

    def test_built_piece_without_choice_refused(self):
        self.one_piece()
        # The recap still shows the three choices before one is made; the yes refuses the piece by name.
        preview = self.write(yes=False)
        self.assertIn("- feat/feed-reader: finish | add-a-test | leave (no choice yet)", preview["card_text"])
        before = snapshot(self.root)
        for pieces in (None, {}, {"feat/other": "leave"}, {"feat/feed-reader": "skip"}):
            with self.subTest(pieces=pieces):
                payload = plan_payload() if pieces is None else self.with_pieces(pieces)
                with self.assertRaises(EngineError) as caught:
                    self.write(payload)
                self.assertIn("feat/", caught.exception.message)
                self.assertEqual(snapshot(self.root), before)
        with self.assertRaises(EngineError) as caught:
            self.write()
        self.assertIn("the built piece feat/feed-reader has no choice", caught.exception.message)


if __name__ == "__main__":
    unittest.main()
