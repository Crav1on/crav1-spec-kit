"""build status, build result and build tick (2.0.0-alpha.23), in both setups.

The launcher answers from ``host_fixtures/launcher-*.json`` and the host from the existing GitHub and Azure
DevOps fixtures, through ``host_replay.replay_many``. No word here writes to a host.
"""

from __future__ import annotations

import unittest

from build_support import SLUG, BuildCase, raw
from host_replay import replay_many

from crav1_2 import host_read
from crav1_2.build_plan import build_word
from crav1_2.claims import claim_word

QUEUED = [("launcher-launch", "queued")]
GH_DONE = [("launcher-status", "succeeded"), ("launcher-result", "succeeded"), ("github-pr-list", "one-open"),
           ("github-pr-checks-cases", "all-green")]
LISTS = (("gh", "pr", "list"), ("az", "repos", "pr", "list"), ("crav1-run", "status"), ("crav1-run", "result"),
         ("crav1-run", "launch"))


class Results(BuildCase):
    beside = False

    def word(self, pairs, *words: str) -> dict:
        with replay_many(pairs) as fake:
            out = self.call(build_word, *words)
        for named in fake.hosts:
            reads = tuple(host_read.READ_ONLY) + LISTS
            self.assertTrue(any(tuple(named[:len(prefix)]) == tuple(prefix) for prefix in reads), named)
        for cmd, kwargs in fake.calls:
            self.assertFalse(kwargs.get("shell"))
        self.hosts = fake.hosts
        return out

    def refused_with(self, pairs, *words: str) -> str:
        with replay_many(pairs):
            return self.refused(build_word, *words)

    def launch(self, case: str = "queued") -> dict:
        return self.word([("launcher-launch", case)], "launch", SLUG, "yes")

    def test_each_launcher_state_says_the_right_thing(self):
        expect = {"running": "still running", "queued": "still running", "succeeded": "ready for `build result",
                  "failed": "stopped: run `build launch", "timed-out": "stopped: run `build launch",
                  "cost-capped": "stopped:", "limit-reached": "stopped:", "cancelled": "stopped:", "lost": "stopped:",
                  "not-pushed": "`crav1-run publish 20261201-120000-sample`",
                  "none": "No run of feat/feed-intake is known to the launcher"}
        before = self.log_bytes()
        for case, said in expect.items():
            with self.subTest(case=case):
                out = self.word([("launcher-status", case)], "status", SLUG)
                self.assertIn(said, out["text"])
                self.assertTrue(out["ending"].startswith("Run next:"))
        self.assertIn("could not be read", self.refused_with([("launcher-status", "broken")], "status", SLUG))
        self.assertEqual(self.log_bytes(), before)

    def test_status_picks_the_branchs_latest_run(self):
        out = self.word([("launcher-status", "succeeded")], "status", SLUG, "branch", self.branch)
        self.assertEqual((out["run"], out["state"]), ("20261201-120000-sample", "succeeded"))

    def test_result_records_the_pull_request_once_and_releases_the_claim(self):
        self.launch()
        before = self.log_bytes()
        preview = self.word(GH_DONE, "result", SLUG)
        self.assertEqual(preview["appends"], ["pr.opened", "claim.released"])
        self.assertEqual(self.log_bytes(), before)
        out = self.word(GH_DONE, "result", SLUG, "yes")
        self.assertEqual(out["appended"], ["pr.opened", "claim.released"])
        opened = self.of("pr.opened")[0]
        self.assertEqual(opened["number"], 41)
        self.assertEqual(opened["branch"], self.of("branch.created")[0]["branch"])
        self.assertEqual(opened.get("repo"), self.where[1] if self.beside else None)
        why = self.of("claim.released")[0]["why"]
        self.assertTrue(why.startswith("built: pull request 41; checks "), why)
        self.assertIn("0 pending, 0 fail", why)
        again = self.word(GH_DONE, "result", SLUG, "yes")
        self.assertFalse(again["wrote"])
        self.assertIn("Nothing new to record", again["text"])
        self.assertEqual(len(self.of("pr.opened")), 1)
        line = next(line for line in self.call(build_word, "map", SLUG)["text"].splitlines() if "Wave" in line)
        self.assertIn("pull request 41 open", line)
        self.assertIn("last run: built: pull request 41", line)

    def test_a_stopped_run_resumes_then_records_the_stop(self):
        first = self.launch()
        status = self.word([("launcher-status", "failed")], "status", SLUG)
        self.assertIn("stopped", status["text"])
        again = self.launch("queued-again")
        self.assertTrue(again["renewed"])
        claims = self.of("claim.taken")
        self.assertEqual(claims[0]["claim"], claims[1]["claim"])
        out = self.word([("launcher-status", "failed"), ("launcher-result", "failed")], "result", SLUG, "yes")
        self.assertEqual(out["appended"], ["claim.released"])
        self.assertEqual(self.of("claim.released")[0]["why"],
                         "stopped: failed: T2 tests fail: the sample parser rejects an empty row")
        self.assertEqual(first["run_id"], "20261201-120000-sample")

    def test_result_refuses_a_running_run(self):
        self.launch()
        self.assertIn("still running", self.refused_with([("launcher-status", "running")], "result", SLUG, "yes"))

    def test_no_run_after_a_walk_in_this_session(self):
        self.call(claim_word, "take", SLUG, "branch", self.branch, "yes")
        out = self.word([("github-pr-list", "one-open"), ("github-pr-checks-cases", "one-pending")],
                        "result", SLUG, "no-run", "yes")
        self.assertEqual(out["appended"], ["pr.opened", "claim.released"])
        self.assertIn("1 pending", self.of("claim.released")[0]["why"])
        self.assertFalse(any(named[0] == "crav1-run" for named in self.hosts))

    def test_azure_devops_with_no_run(self):
        self.call(claim_word, "take", SLUG, "branch", self.branch, "yes")
        out = self.word([("azure-pr-list", "one-active"), ("azure-pr-policies-cases", "approved")],
                        "result", SLUG, "no-run", "yes")
        self.assertIn("pr.opened", out["appended"])
        self.assertTrue(self.of("claim.released")[0]["why"].startswith("built: pull request "))

    def test_a_host_that_cannot_be_read_writes_nothing(self):
        self.call(claim_word, "take", SLUG, "branch", self.branch, "yes")
        message = self.refused_with([("github-pr-list", "not-signed-in")], "result", SLUG, "no-run", "yes")
        self.assertIn("never guessed", message)

    def test_a_good_run_without_a_pull_request_names_the_chain(self):
        self.launch()
        out = self.word([("launcher-status", "succeeded"), ("launcher-result", "succeeded"),
                         ("github-pr-list", "none")], "result", SLUG, "yes")
        self.assertIn("no pull request exists yet; the chain opens it", out["text"])
        self.assertEqual(self.of("claim.released")[0]["why"], "built: no pull request yet")

    def test_tick_refuses_an_unmerged_branch_then_ticks_a_merged_one(self):
        self.launch()
        self.assertIn("no pull request", self.refused(build_word, "tick", SLUG, "T1", "yes"))
        self.word(GH_DONE, "result", SLUG, "yes")
        self.assertIn("is open", self.refused(build_word, "tick", SLUG, "T1", "yes"))
        self.call(claim_word, "take", SLUG, "branch", self.branch, "yes")
        pr = self.of("pr.opened")[0]["pr"]
        self.as_person("tester", [raw("pr.merged", {"pr": pr, "commit": "a" * 40, "on": "2026-12-01T12:00:00Z",
                                                    "seen": "host"})])
        before = self.log_bytes()
        preview = self.call(build_word, "tick", SLUG)
        self.assertFalse(preview["wrote"])
        self.assertEqual(self.log_bytes(), before)
        out = self.call(build_word, "tick", SLUG, "yes")
        self.assertEqual(len(out["ticked"]), 3)
        self.assertEqual([item["seen"] for item in self.of("task.ticked")], ["host"] * 3)
        self.assertEqual(self.of("claim.released")[-1]["why"], "finished")
        self.assertFalse(self.call(build_word, "tick", SLUG, "yes")["wrote"])
        self.assertIn("Nothing to tick", self.call(build_word, "tick", SLUG)["text"])

    def test_tick_reads_every_record_of_the_branch_name(self):
        """A launch records the same name twice; the pull request on the newer record merges the older's tasks."""
        self.ok_in(self.project, "task-add", SLUG, "Archive old rows", "yes")
        self.word(QUEUED, "launch", SLUG, "branch", self.branch, "task", "T4", "yes")
        self.word(GH_DONE, "result", SLUG, "yes")
        opened = self.of("pr.opened")[0]
        self.assertEqual(opened["branch"], self.of("branch.created")[-1]["branch"])  # the newer record
        self.as_person("tester", [raw("pr.merged", {"pr": opened["pr"], "commit": "b" * 40,
                                                    "on": "2026-12-01T12:00:00Z", "seen": "host"})])
        out = self.call(build_word, "tick", SLUG, "yes")
        self.assertEqual(sorted(out["ticked"]), sorted(self.task(handle) for handle in ("T1", "T2", "T3", "T4")))

    def test_command_line_refusal_without_a_launcher_run(self):
        before = self.log_bytes()
        message = self.cli_refused("build", "result", SLUG, "branch", "feat/missing", "yes")
        self.assertTrue(message.startswith("Refused:"))
        self.assertEqual(self.log_bytes(), before)


class ResultsBeside(Results):
    beside = True


if __name__ == "__main__":
    unittest.main()
