"""2.0.0-alpha.34: the ready check, the ready view and ``build next`` read one task-state function on the folded log.

Each kept Run next rule of the old 1.x parity fixtures (merge waits and merge order, release gates, approvals and
their recorded yes, claims) is written as an event log in ``ready_event_fixtures`` and must give the same Run next
and buckets from the log alone. No spec, plan or tasks file exists in these projects.
"""

from __future__ import annotations

import unittest

from support import SPECS, remove, snapshot
from crav1_2 import names as kit_names  # noqa: E402

import ready_event_fixtures as fx
from build_support import BuildCase, raw
from crav1_2 import view_model as vm
from crav1_2.ids import new_id
from crav1_2.build_plan import build_word
from crav1_2.fold import fold_events
from crav1_2.paths import PROJECT_DIR
from crav1_2.ready_check import evaluate
from crav1_2.repo import read_events
from crav1_2.sot_views import render_ready
from ship_support import SLUG


class SameRunNext(unittest.TestCase):
    """One test per kept rule: the same Run next and buckets as the old parity fixture, from events only."""

    @classmethod
    def setUpClass(cls):
        cls.fixtures = fx.build_all()
        cls.results = {}
        for key, fixture in cls.fixtures.items():
            project = fx.make_project(fixture)
            try:
                before = snapshot(project)
                out = evaluate(project, fixture["slug"], fixture["user"], now=fx.NOW)
                cls.results[key] = (out, before == snapshot(project), sorted(before))
            finally:
                remove(project)

    def check(self, key: str) -> dict:
        out, unchanged, files = self.results[key]
        expect = self.fixtures[key]["expect"]
        self.assertTrue(unchanged, "the ready check wrote a file")
        self.assertEqual(files, [f"{PROJECT_DIR}/events.jsonl"], "the project holds the event log only")
        self.assertEqual(out["read"], [f"{PROJECT_DIR}/events.jsonl"])
        self.assertEqual(out["result"], expect["result"], out["text"])
        self.assertEqual({row["task"]: row["bucket"] for row in out["tasks"]}, expect["buckets"], out["text"])
        self.assertTrue(out["run_next"].startswith(expect["run_next"]), out["run_next"])
        self.assertEqual(out["text"].count("Run next:"), 1)
        self.assertNotRegex(out["text"], r"(?m)^Next:")
        rows = {row["task"]: row for row in out["tasks"]}
        for task, reason in (expect.get("reasons") or {}).items():
            self.assertEqual(rows[task]["reason"], reason, out["text"])
        for task, who in (expect.get("who") or {}).items():
            self.assertEqual(rows[task]["who"], who)
        return out

    def test_same_run_next_as_old_parity_fixture_all_ready(self):
        out = self.check("all_ready")
        self.assertIn(f"`{kit_names.COMMAND_PREFIX}build build-branch sample-all-ready`", out["run_next"])
        self.assertTrue(out["text"].rstrip().endswith(f"`{kit_names.COMMAND_PREFIX}build build-branch sample-all-ready`"))
        self.assertEqual(out["counts"], {"ready": 2, "waiting": 0, "waits_in_order": 1, "blocked": 0,
                                         "needs_verify": 0, "done": 1})

    def test_same_run_next_as_old_parity_fixture_merge_wait(self):
        self.check("merge_wait")

    def test_same_run_next_as_old_parity_fixture_merged_outside(self):
        self.check("merged")

    def test_same_run_next_as_old_parity_fixture_same_branch(self):
        out = self.check("same_branch")
        self.assertIn(f"`{kit_names.COMMAND_PREFIX}walk look-ahead sample-same-branch`", out["run_next"])

    def test_same_run_next_as_old_parity_fixture_approval(self):
        self.check("approval")

    def test_same_run_next_as_old_parity_fixture_cleared(self):
        self.check("cleared")

    def test_same_run_next_as_old_parity_fixture_release_gate(self):
        self.check("release_gate")

    def test_same_run_next_as_old_parity_fixture_claims(self):
        self.check("claims")

    def test_same_run_next_as_old_parity_fixture_merge_deadlock(self):
        out = self.check("deadlock")
        rows = {row["task"]: row for row in out["tasks"]}
        self.assertTrue(rows["T2"]["reason"].startswith("Merge deadlock: T2 is on feat/sample-base and waits on T1"))
        self.assertEqual(out["result"], "not-ready")  # a deadlock is a blocker; T3 still starts
        self.assertIn("PR 42", rows["T1"]["reason"])

    def test_same_run_next_as_old_parity_fixture_branch_loop(self):
        out = self.check("loop")
        rows = {row["task"]: row for row in out["tasks"]}
        self.assertTrue(rows["T1"]["reason"].startswith("in a loop: feat/sample-one waits on feat/sample-two"))

    def test_same_run_next_as_old_parity_fixture_cycle(self):
        self.check("cycle")

    def test_same_run_next_as_old_parity_fixture_needs_verify(self):
        out = self.check("needs_verify")
        self.assertEqual(out["counts"]["needs_verify"], 1)
        self.assertNotIn("T1", out["can_start"])

    def test_same_run_next_as_old_parity_fixture_same_branch_settled(self):
        self.check("settled")

    def test_spec_with_no_tasks_in_the_log_is_a_problem(self):
        project = fx.make_project(fx.build_all()["all_ready"])
        self.addCleanup(remove, project)
        (project / SPECS / "sample-empty").mkdir(parents=True)
        out = evaluate(project, "sample-empty", fx.A)
        self.assertEqual(out["result"], "not-ready")
        self.assertEqual(out["problems"], ["sample-empty has no tasks in the event log yet."])
        self.assertEqual(out["tasks"], [])

    def test_kept_finding_that_blocks_the_plan_holds_open_tasks(self):
        out = self.check("finding")
        self.assertEqual(len(out["findings"]), 1)
        self.assertIn(f"`{kit_names.COMMAND_PREFIX}walk look-ahead sample-finding`", out["run_next"])

    def test_task_without_after_waits_on_nothing(self):
        out = self.check("no_after")
        self.assertEqual(out["can_start"], ["T1", "T2", "T3"])
        self.assertTrue(all(row["reason"] == "" for row in out["tasks"]))

    def test_claim_by_other_user_shows_claimed(self):
        fixture = fx.build_all()["claims"]
        project = fx.make_project(fixture)
        self.addCleanup(remove, project)
        state = fold_events(read_events(project))
        states = vm.task_states(state, fixture["slug"], fx.A, now=fx.NOW)
        handles = {item["handle"]: item for item in states.values()}
        self.assertEqual(handles["T1"]["state"], "claimed")
        self.assertEqual(handles["T2"]["state"], "ready")
        # Person B reads the same log: their claim is theirs, and person A's claim holds T2 for them.
        theirs = evaluate(project, fixture["slug"], fx.B, now=fx.NOW)
        rows = {row["task"]: row for row in theirs["tasks"]}
        self.assertEqual(rows["T1"]["bucket"], "ready")
        self.assertEqual(rows["T2"]["bucket"], "waiting")
        self.assertEqual(rows["T2"]["reason"], f"claimed by {fx.A} until {fx.UNTIL}")
        # A claim written for nobody named (no ``user``) holds for every reader.
        anyone = vm.task_states(state, fixture["slug"], now=fx.NOW)
        self.assertEqual({item["handle"]: item["state"] for item in anyone.values()},
                         {"T1": "claimed", "T2": "claimed", "T3": "ready"})

    def test_no_spec_in_the_log_is_refused(self):
        from crav1_2.errors import EngineError  # noqa: PLC0415

        project = fx.make_project(fx.build_all()["all_ready"])
        self.addCleanup(remove, project)
        with self.assertRaises(EngineError) as caught:
            evaluate(project, "sample-nothing-here", fx.A)
        self.assertIn("sample-nothing-here has no spec in the event log", caught.exception.message)


class OneStateFunction(BuildCase):
    """The walk's ready check, ``crav1/views/ready.md`` and ``build next`` give one answer per task."""

    beside = False

    def test_one_state_function_feeds_walk_view_and_build_next(self):
        nxt = build_word(self.project, ["next", SLUG, *self.where])
        build_ready = {row["handle"] for entry in nxt["branches"] for row in entry["tasks"]}
        build_waiting = {row["handle"]: row["why"] for row in nxt["waiting"]}
        out = evaluate(self.project, SLUG, "tester")
        view = render_ready(self.state())
        self.assertEqual(set(out["can_start"]), build_ready)
        self.assertEqual(build_ready, {"T1", "T2"})
        self.assertEqual(build_waiting, {"T3": "waits on T2"})
        rows = {row["task"]: row for row in out["tasks"]}
        self.assertEqual(rows["T3"]["reason"], "waits on T2 (recorded)")
        self.assertIn("| ready |", view)
        self.assertIn("T3 Report the import result | waiting | waits on T2 |", view)
        self.assertIn(f"`{kit_names.COMMAND_PREFIX}build build-branch", out["run_next"])

    def test_one_state_function_with_a_claim_by_someone_else(self):
        tid = self.task("T1")
        branch = self.of("branch.created")[0]["branch"]
        self.as_person("person B", [raw("claim.taken", {"claim": new_id("claim"), "branch": branch, "tasks": [tid],
                                                        "owner": "person B", "until": fx.UNTIL})])
        nxt = build_word(self.project, ["next", SLUG, *self.where])
        out = evaluate(self.project, SLUG, "tester")
        rows = {row["task"]: row for row in out["tasks"]}
        self.assertEqual(rows["T1"]["reason"], {row["handle"]: row["why"] for row in nxt["waiting"]}["T1"])
        self.assertIn("| claimed | claimed by person B until", render_ready(self.state()))


if __name__ == "__main__":
    unittest.main()
