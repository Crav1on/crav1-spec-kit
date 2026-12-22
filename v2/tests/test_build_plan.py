"""build next and build map (2.0.0-alpha.23; C086, C090, C094, C098, C085 partial), in both setups.

The plan reads the log only: ready, waiting, held, claimed, built and stopped tasks; the branch pick, a second
branch.created for the same name, task and range; another person's branch; and the Run next / Waiting ending.
"""

from __future__ import annotations

import unittest
from datetime import datetime, timedelta, timezone

from build_support import OPEN_ITEMS, SLUG, BuildCase, raw, write

from crav1_2.build_plan import build_word
from crav1_2.claims import claim_word
from crav1_2.ids import new_id
from crav1_2.names import COMMAND_PREFIX
from crav1_2.ship_git import commit_command
from crav1_2.sot_views import render_build_map


def _until(hours: float = 5) -> str:
    return (datetime.now(timezone.utc) + timedelta(hours=hours)).strftime("%Y-%m-%dT%H:%M:%SZ")


class Plan(BuildCase):
    beside = False

    def next(self, *words: str) -> dict:
        return self.call(build_word, "next", SLUG, *words)

    def ready(self, out: dict) -> dict[str, list[str]]:
        return {entry["name"]: [row["handle"] for row in entry["tasks"]] for entry in out["branches"]}

    def waiting(self, out: dict) -> dict[str, str]:
        return {row["handle"]: row["why"] for row in out["waiting"]}

    def branch_id(self) -> str:
        return self.of("branch.created")[0]["branch"]

    def commit(self, handle: str, text: str | None = None) -> None:
        from build_support import SAMPLE  # noqa: PLC0415

        write(self.code, {f"src/{handle}.py": f"print('{handle}')\n"})
        self.call(commit_command,SLUG, "files", f"src/{handle}.py", "message", f"Build {handle}", "tasks",
                  handle, "handover-file", self.handover_file(text or SAMPLE, f"{handle}.md"), "yes")

    def test_ready_waiting_and_the_ending(self):
        before, files = self.log_bytes(), self.trees()
        out = self.next()
        self.assertEqual(self.ready(out), {self.branch: ["T1", "T2"]})
        self.assertEqual(self.waiting(out), {"T3": "waits on T2"})
        ending = out["ending"]
        self.assertTrue(ending.startswith("Run next:\n"))
        self.assertIn(f"`{COMMAND_PREFIX}build build-branch {SLUG} {self.branch}`", ending)
        self.assertLess(ending.index(f"{COMMAND_PREFIX}build build-branch"), ending.index("build launch"))
        self.assertIn("Waiting: T3 Report the import result: waits on T2\n", ending)
        self.assertEqual(self.log_bytes(), before)
        self.assertEqual(self.trees(), files)

    def test_a_built_task_frees_its_same_branch_dependant_and_is_not_offered(self):
        self.commit("T2")
        out = self.next()
        self.assertEqual(self.ready(out), {self.branch: ["T1", "T3"]})
        self.assertEqual([(row["handle"], row["why"]) for row in out["built"]],
                         [("T2", "built, waiting for the merge")])
        self.assertIn("Built, waiting for the merge:", out["text"])

    def test_a_cross_branch_dependency_waits_for_the_merge(self):
        self.commit("T1")
        self.ok_in(self.project, "task-add", SLUG, "Publish the import", "after", "T1", "yes")
        out = self.next()
        self.assertIn("T4", self.waiting(out))
        self.assertTrue(self.waiting(out)["T4"].startswith(f"waits for branch {self.branch} to merge"))

    def test_held_claimed_and_own_claim(self):
        self.as_person("tester", [raw("approval.requested", {"approval": new_id("approval"), "role": "security",
                                                             "holds": [self.task("T1")]})])
        self.as_person("person A", [raw("claim.taken", {"claim": new_id("claim"), "branch": self.branch_id(),
                                                        "tasks": [self.task("T2")], "owner": "person A",
                                                        "until": _until()})])
        out = self.next()
        self.assertEqual(self.waiting(out)["T1"], "held for approval by security")
        self.assertTrue(self.waiting(out)["T2"].startswith("claimed by person A until "))
        self.assertEqual(out["branches"], [])
        self.assertIn("Nothing can be built now", out["ending"])

    def test_own_claim_does_not_hold(self):
        self.call(claim_word, "take", SLUG, "branch", self.branch, "yes")
        self.assertEqual(self.ready(self.next()), {self.branch: ["T1", "T2"]})

    def test_a_stopped_task_is_offered_with_its_resume_line_and_an_overrun_waits(self):
        self.call(build_word, "stop", SLUG, "T1", "reason", "failed", "handover-file",
                  self.handover_file(OPEN_ITEMS, "t1.md"), "yes")
        self.call(build_word, "stop", SLUG, "T2", "reason", "overrun", "handover-file",
                  self.handover_file(OPEN_ITEMS, "t2.md"), "yes")
        out = self.next()
        row = out["branches"][0]["tasks"][0]
        self.assertEqual(row["handle"], "T1")
        self.assertEqual(row["resume"], "resume: one test fails: `python3 -m unittest tests.test_app -k parse`")
        self.assertIn("too big for the last worker: split it: `build split", self.waiting(out)["T2"])

    def test_the_branch_pick_and_a_second_record_of_the_same_name(self):
        self.ok_in(self.project, "task-add", SLUG, "Archive old rows", "yes")
        out = self.next()
        picked = [name for name in self.ready(out) if name != self.branch]
        self.assertEqual(len(picked), 1)
        self.assertTrue(picked[0].startswith(f"feat/{SLUG}-"), picked)
        self.assertEqual(self.ready(out)[picked[0]], ["T4"])
        custom = self.next("branch", "feat/archive")
        self.assertEqual(self.ready(custom), {"feat/archive": ["T4"]})
        self.assertIn("base branch", self.refused(build_word, "next", SLUG, "branch", "main"))
        # Recorded on the same name a second time (what build launch writes): every lookup sees both records.
        data = {"branch": new_id("branch"), "name": self.branch, "base": "main",
                "slice": self.of("slice.created")[0]["slice"], "tasks": [self.task("T4")]}
        if self.beside:
            data["repo"] = self.where[1]
        self.as_person("tester", [raw("branch.created", data)])
        self.assertEqual(self.ready(self.next()), {self.branch: ["T1", "T2", "T4"]})
        taken = self.call(claim_word, "take", SLUG, "branch", self.branch, "yes")
        self.assertEqual(len(taken["tasks"]), 4)
        self.assertEqual(self.of("claim.taken")[-1]["branch"], data["branch"])  # the newest record
        lines = self.call(build_word, "handover", "show", SLUG, "branch", self.branch)["text"]
        self.assertIn("T4 not started", lines)

    def test_task_and_range(self):
        self.assertEqual(self.ready(self.next("task", "T2")), {self.branch: ["T2"]})
        self.assertEqual(self.ready(self.next("range", "T1-T2")), {self.branch: ["T1", "T2"]})
        self.assertIn("T3 is not ready: waits on T2", self.refused(build_word, "next", SLUG, "range", "T1-T3"))
        self.assertIn("backwards", self.refused(build_word, "next", SLUG, "range", "T2-T1"))
        self.assertIn("not a task", self.refused(build_word, "next", SLUG, "task", "T9"))

    def test_another_persons_branch_waits(self):
        self.ok_in(self.project, "task-add", SLUG, "Archive old rows", "yes")
        data = {"branch": new_id("branch"), "name": "feat/theirs", "base": "main",
                "slice": self.of("slice.created")[0]["slice"], "tasks": [self.task("T4")]}
        if self.beside:
            data["repo"] = self.where[1]
        self.as_person("person B", [raw("branch.created", data)])
        out = self.next()
        self.assertEqual(self.waiting(out)["T4"], "started by person B on feat/theirs: switch to their branch and "
                                                  "work with them, or build other tasks on your own branch")
        self.assertNotIn("feat/theirs", self.ready(out))

    def test_the_map_shows_claims_and_unit_statuses(self):
        self.commit("T1")
        self.call(claim_word, "take", SLUG, "branch", self.branch, "yes")
        before = self.log_bytes()
        out = self.call(build_word, "map", SLUG)
        self.assertEqual(self.log_bytes(), before)
        line = next(line for line in out["text"].splitlines() if line.startswith("- Wave"))
        self.assertIn(f"{self.branch} (T1 ready, T2 ready, T3 waiting)", line)  # task_states (2.0.0-alpha.34)
        self.assertIn("claimed by tester until ", line)
        self.assertIn("T1 built (", line)
        self.assertIn("T2 not started", line)
        view = render_build_map(self.state())
        self.assertIn("claimed by tester until ", view)
        self.assertNotIn("not started", view)  # unit statuses are build map's, not the generated view's
        self.assertIn("no yes", self.refused(build_word, "next", SLUG, "yes"))
        # 2.0.0-alpha.34: build map takes yes, and only then writes the view (test_build_map).

    def test_the_command_line_word(self):
        out = self.ok("build", "next", SLUG)
        self.assertEqual(out["branches"][0]["name"], self.branch)
        plain = self.ok_in(self.project, "build", "map", SLUG, *self.where)
        self.assertIn("# Build map", plain["text"])


class PlanBeside(Plan):
    beside = True


if __name__ == "__main__":
    unittest.main()
