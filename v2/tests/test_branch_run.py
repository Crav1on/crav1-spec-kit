"""Claims that are never cleared on their own, and the branch run's guard, fair try and stops (C095, C096).

Claims are ``claim.taken`` and ``claim.released`` events; the event log records the run, so there is no progress
file. Synthetic names only; every remote is a local bare repo.
"""

from __future__ import annotations

import unittest
from datetime import datetime, timedelta, timezone

from build_support import SLUG, BuildCase, commit_all, git, raw, write
from crav1_2 import settings
from crav1_2.build_plan import build_word
from crav1_2.claims import claim_word
from crav1_2.errors import EngineError
from crav1_2.ready_check import evaluate
from crav1_2.ulid import ulid


def _utc(delta_hours: float) -> str:
    return (datetime.now(timezone.utc) + timedelta(hours=delta_hours)).strftime("%Y-%m-%dT%H:%M:%SZ")


def _claim_id() -> str:
    return "claim_" + ulid()


class Claims(BuildCase):
    def branch_id(self) -> str:
        return self.of("branch.created")[0]["branch"]

    def old_claim(self, owner: str = "person A", days: float = 4, tasks: tuple[str, ...] = ("T1",)) -> str:
        claim = _claim_id()
        self.as_person(owner, [raw("claim.taken", {"claim": claim, "branch": self.branch_id(),
                                                   "tasks": [self.task(t) for t in tasks], "owner": owner,
                                                   "until": _utc(10)}, at=_utc(-24 * days))])
        return claim

    def active(self) -> list[dict]:
        return self.call(claim_word, "list", SLUG)["claims"]

    def test_old_claim_warns_by_the_setting_and_is_never_cleared(self):
        self.old_claim(days=2)
        listed = self.call(claim_word, "list", SLUG)
        self.assertNotIn("Warning", listed["text"], "two days is under the default of three")
        settings.write(self.project, {**settings.read(self.project), "claim_max_age": 1})
        for _ in range(2):
            listed = self.call(claim_word, "list", SLUG)
            self.assertIn("Warning: held more than 1 day.", listed["text"])
            self.assertIn(f"claim release {SLUG} branch {self.branch}", listed["text"])
            self.assertIn("It is never cleared on its own.", listed["text"])
        self.assertEqual(self.of("claim.released"), [])
        out = evaluate(self.project, SLUG)
        self.assertEqual(len(out["claims"]), 1)
        self.assertIn("person A's claim on " + self.branch, out["claims"][0])
        self.assertIn("Claim: person A's claim", out["text"])
        self.assertIn("Warning: held more than 1 day", out["text"])
        self.assertEqual(self.of("claim.released"), [])
        with self.assertRaises(ValueError):
            settings.parse('{"claim_max_age": 0}')

    def test_verified_old_claim_gets_one_short_line(self):
        self.old_claim(tasks=("T1",))
        self.as_person("tester", [raw("verify.recorded", {"task": self.task("T1"), "result": "verified",
                                                          "how": "unit tests green"})])
        listed = self.call(claim_word, "list", SLUG)
        self.assertEqual(listed["claims"][0]["note"], "verified")
        self.assertIn("Verified; waits only for its pull request to merge.", listed["text"])
        self.assertNotIn("Warning", listed["text"])

    def test_old_claim_with_an_open_pull_request_is_not_stale(self):
        self.old_claim(tasks=("T1", "T2"))
        self.as_person("tester", [raw("pr.opened", {"pr": "pr_" + ulid(), "number": 7, "branch": self.branch_id(),
                                                    "into": "main"})])
        listed = self.call(claim_word, "list", SLUG)
        self.assertEqual(listed["claims"][0]["note"], "waits-pr")
        self.assertIn("Not stale: it waits for pull request 7 to merge.", listed["text"])
        self.assertNotIn("Warning", listed["text"])
        out = evaluate(self.project, SLUG)
        self.assertIn("waits for pull request 7 to merge", out["text"])
        self.assertNotIn("Warning: held more", out["text"])

    def test_claim_clears_on_tick_and_release_and_a_mid_walk_stop_keeps_it(self):
        self.call(claim_word, "take", SLUG, "branch", self.branch, "yes")
        stop = self.handover_file()
        self.call(build_word, "stop", SLUG, "T1", "reason", "needs_fix", "handover-file", stop, "yes")
        self.assertEqual(len(self.active()), 1, "a stop in the middle of the walk keeps the claim")
        self.call(claim_word, "release", SLUG, "branch", self.branch, "yes")
        self.assertEqual(self.active(), [])
        self.call(claim_word, "take", SLUG, "branch", self.branch, "yes")
        self.as_person("tester", [raw("task.ticked", {"task": self.task(t), "seen": "user"}) for t in ("T1", "T2", "T3")])
        self.assertIn("Cleared 1 finished claim", self.call(claim_word, "prune", SLUG)["text"])
        self.assertEqual(self.active(), [], "ticked tasks finish the claim; prune clears it with no card")
        self.assertEqual(self.of("claim.released")[-1]["why"], "finished")

    def test_prune_takes_no_card(self):
        self.call(claim_word, "take", SLUG, "branch", self.branch, "yes")
        self.call(claim_word, "take", SLUG, "branch", self.branch, "yes")
        self.as_person("tester", [raw("task.removed", {"task": self.task(t), "replaced_by": None})
                                  for t in ("T1", "T2", "T3")])
        out = self.call(claim_word, "prune", SLUG)
        self.assertTrue(out["wrote"])
        self.assertIn("Cleared 1 finished claim", out["text"])
        self.assertEqual(self.of("claim.released")[0]["why"], "finished")
        again = self.call(claim_word, "prune", SLUG)
        self.assertFalse(again["wrote"])
        self.assertIn("Cleared 0 finished claims", again["text"])

    def test_after_a_confirmed_merge_finished_claims_clear_silently(self):
        from crav1_2.ship_pr import _tick_after

        self.call(claim_word, "take", SLUG, "branch", self.branch, "yes")
        pr = "pr_" + ulid()
        self.as_person("tester", [raw("pr.opened", {"pr": pr, "number": 9, "branch": self.branch_id(), "into": "main"}),
                                  raw("pr.merged", {"pr": pr, "commit": "a" * 12, "on": _utc(0), "seen": "host"})])
        out = _tick_after(self.project, SLUG, {"appended": ["pr.merged"], "text": ""}, self.where[1] if self.where else None)
        self.assertIn("Cleared 1 finished claim.", out["text"])
        self.assertEqual(self.active(), [])


class BranchRun(BuildCase):
    """Inside setup only: the guard merges into the work tree the engine sits in."""

    def setUp(self):
        super().setUp()
        git(self.code, "switch", "-q", self.branch) if git(self.code, "branch", "--show-current").strip() != self.branch else None
        self.call(claim_word, "take", SLUG, "branch", self.branch, "yes")
        commit_all(self.code, "the log so far")
        git(self.code, "push", "-q", "-u", "origin", self.branch)

    def guard(self, *words: str) -> dict:
        return self.call(build_word, "guard", SLUG, "branch", self.branch, *words)

    def test_guard_stops_on_another_claim_or_a_change_since_the_run_started(self):
        self.assertTrue(self.guard()["go"])
        self.as_person("person B", [raw("task.changed", {"task": self.task("T2"), "checks": ["lint", "unit"]})])
        out = self.guard()
        self.assertFalse(out["go"])
        self.assertIn("T2 was changed by person B since the run started", out["text"])
        self.assertTrue(out["ending"].startswith("Run next:"))

    def test_guard_catches_up_by_merge_and_a_conflict_is_a_stop(self):
        other = self.tmp / "other"
        git(self.tmp, "clone", "-q", str(self.remote), str(other))
        git(other, "config", "user.name", "person A")
        git(other, "config", "user.email", "person.a@example.com")
        write(other, {"README.md": "Base moved\n"})
        git(other, "commit", "-q", "-am", "Base moved")
        git(other, "push", "-q", "origin", "main")
        preview = self.guard()
        self.assertFalse(preview["wrote"])
        self.assertIn("never a rebase", preview["text"])
        out = self.guard("yes")
        self.assertTrue(out["go"])
        self.assertIn("origin/main", out["merged"])
        self.assertEqual(len(git(self.code, "log", "-1", "--format=%P").split()), 2, "a merge commit, not a rebase")
        write(self.code, {"src/app.py": "print('mine')\n"})
        commit_all(self.code, "Mine")
        write(other, {"src/app.py": "print('theirs')\n"})
        git(other, "commit", "-q", "-am", "Theirs")
        git(other, "push", "-q", "origin", "main")
        out = self.guard("yes")
        self.assertFalse(out["go"])
        self.assertEqual(out["stops"], ["sync conflict"])
        self.assertIn("src/app.py", out["text"])

    def test_after_a_fair_try_is_three_attempts_and_the_real_stops(self):
        self.assertEqual(self.call(build_word, "after", SLUG, "T1", "green")["decision"], "continue")
        with self.assertRaises(EngineError):
            self.call(build_word, "after", SLUG, "T1", "red")
        stop = self.handover_file()
        for attempt in (1, 2, 3):
            self.call(build_word, "stop", SLUG, "T1", "reason", "needs_fix", "handover-file", stop, "yes")
            out = self.call(build_word, "after", SLUG, "T1", "red")
            self.assertEqual(out["tries"], attempt)
            self.assertEqual(out["decision"], "fix" if attempt < 3 else "stop")
        self.assertIn("still red after a fair try of 3 attempts", out["text"])
        for outcome, said in (("out-of-scope", "outside the task"), ("push-rejected", "push was rejected"),
                              ("conflict", "sync conflict")):
            out = self.call(build_word, "after", SLUG, "T2", outcome)
            self.assertEqual(out["decision"], "stop")
            self.assertIn(said, out["text"])
        with self.assertRaises(EngineError):
            self.call(build_word, "after", SLUG, "T1", "red", "yes")


class Stacking(BuildCase):
    def test_a_stacked_branch_shows_cut_from_and_the_merge_order(self):
        from crav1_2.ship_git import commit_command

        write(self.code, {"src/T1.py": "print('T1')\n"})
        self.call(commit_command, SLUG, "files", "src/T1.py", "message", "Build T1", "tasks", "T1", "handover-file",
                  self.handover_file(), "yes")
        self.ok_in(self.project, "task-add", SLUG, "Show the import result", "after", "T1", "yes")
        plan = self.call(build_word, "next", SLUG)
        line = next((text for text in plan["stacks"] if text.startswith(f"Cut from: {self.branch}")), None)
        self.assertIsNotNone(line, plan["stacks"])
        self.assertIn(f"ship branch {SLUG} from-branch {self.branch}", line)
        self.assertIn(f"Merge order: {self.branch}, then the new branch.", line)


class ClaimsOnPlanRewrite(unittest.TestCase):
    """A plan rewrite leaves a claimed task unchanged and clears the finished claims at its start (C095)."""

    def setUp(self):
        from plan_fixtures import git_repo, make_spec, plan_payload
        from support import remove, temp_dir

        from crav1_2.plan import plan_word

        self.root = temp_dir()
        self.addCleanup(lambda: remove(self.root))
        git_repo(self.root)
        make_spec(self.root)
        self.payload = plan_payload()
        plan_word(self.root, ["write", "feed-intake", "yes"], self.payload)

    def _state(self):
        from crav1_2.fold import fold_events
        from crav1_2.repo import read_events

        return fold_events(read_events(self.root))

    def _claims(self) -> tuple[str, str]:
        from crav1_2 import view_model as vm
        from crav1_2.ids import new_id
        from crav1_2.repo import append_events

        state = self._state()
        rec = vm.slices_by_slug(state)["feed-intake"]
        handles = {name: tid for tid, name in vm.task_handles(state).items()}
        live, done = new_id("branch"), new_id("branch")
        events = [raw("branch.created", {"branch": live, "name": "feat/feed-intake", "base": "main",
                                         "slice": rec["slice"], "tasks": [handles["T1"]]}),
                  raw("branch.created", {"branch": done, "name": "feat/feed-intake-two", "base": "main",
                                         "slice": rec["slice"], "tasks": [handles["T2"]]}),
                  raw("claim.taken", {"claim": _claim_id(), "branch": live, "tasks": [handles["T1"]],
                                      "owner": "person A", "until": _utc(10)}, at=_utc(-24 * 4)),
                  raw("claim.taken", {"claim": _claim_id(), "branch": done, "tasks": [handles["T2"]],
                                      "owner": "person B", "until": _utc(10)}),
                  raw("task.ticked", {"task": handles["T2"], "seen": "user"})]
        append_events(self.root, events)
        return handles["T1"], handles["T2"]

    def test_plan_write_keeps_claimed_tasks_and_prunes_finished_claims(self):
        from crav1_2.plan import plan_word

        claimed, _done = self._claims()
        self.payload = {**self.payload, "pieces": {"feat/feed-intake": "leave", "feat/feed-intake-two": "leave"}}
        before = self._state()["tasks"][claimed]
        preview = plan_word(self.root, ["write", "feed-intake"], self.payload)
        self.assertIn("Would clear 1 finished claim.", preview["text"])
        self.assertIn("Kept claimed tasks as they are: T1 (claimed by person A).", preview["text"])
        out = plan_word(self.root, ["write", "feed-intake", "yes"], self.payload)
        self.assertIn("Cleared 1 finished claim.", out["text"])
        self.assertIn("person A's claim on feat/feed-intake (T1), held 4 days: Warning: held more than 3 days",
                      out["text"])
        self.assertEqual(out["appended"][0], "claim.released")
        self.assertEqual(out["appended"].count("claim.released"), 1, "the old open claim is never cleared")
        self.assertEqual(self._state()["tasks"][claimed], before, "the claimed task is left unchanged")

    def test_plan_patch_refuses_a_claimed_task(self):
        from crav1_2.critique import critique_word
        from crav1_2.plan import plan_word

        self._claims()
        found = critique_word(self.root, ["record", "check-plan", "feed-intake", "yes"],
                              {"check": "plan", "target": "spec", "ref": "feed-intake",
                               "findings": [{"severity": "major", "text": "T1 is too big.", "where": "T1"}]})
        with self.assertRaises(EngineError) as caught:
            plan_word(self.root, ["patch", "feed-intake", found["handles"][0], "split-task", "T1", "into", "Read it",
                                  "Parse it", "yes"], None)
        self.assertIn("claimed task, which is kept as it is: T1 (claimed by person A", caught.exception.message)


class SkillText(unittest.TestCase):
    def test_the_branch_run_reference_names_guard_after_and_the_stops(self):
        from support import V2

        from crav1_2 import names

        text = (V2 / "skills" / f"{names.SKILL_PREFIX}build" / "references" / "build-branch.md").read_text(
            encoding="utf-8")
        for needle in ("build guard <slug> branch <name>", "build after <slug> <T>", "a fair try is three attempts",
                       "Cut from:", "claim prune <slug>", "never a rebase"):
            self.assertIn(needle, text)


if __name__ == "__main__":
    unittest.main()
