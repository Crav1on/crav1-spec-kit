"""The claim word (2.0.0-alpha.23, C095, C094): take, renew, release, prune and list, in both setups.

Claims are claim.taken and claim.released events; a write word without yes writes nothing. A double claim is
made the way it happens: two branches of the kit's repo each append a claim, and git merges the log by union.
"""

from __future__ import annotations

import unittest
from datetime import datetime, timedelta, timezone

from build_support import SLUG, BuildCase, commit_all, git, raw
from crav1_2.claims import claim_word
from crav1_2.events import load_jsonl
from crav1_2.paths import PROJECT_DIR


def _utc(delta_hours: float) -> str:
    return (datetime.now(timezone.utc) + timedelta(hours=delta_hours)).strftime("%Y-%m-%dT%H:%M:%SZ")


class ClaimsInside(BuildCase):
    beside = False

    def take(self, *words: str) -> dict:
        return self.call(claim_word, "take", SLUG, "branch", self.branch, *words)

    def branch_id(self) -> str:
        return self.of("branch.created")[0]["branch"]

    def test_preview_writes_nothing_then_yes_takes_the_open_tasks(self):
        before, files = self.log_bytes(), self.trees()
        preview = self.take()
        self.assertFalse(preview["wrote"])
        self.assertIn("Would claim T1, T2, T3", preview["text"])
        self.assertEqual(self.log_bytes(), before)
        self.assertEqual(self.trees(), files)
        out = self.take("yes")
        self.assertTrue(out["wrote"])
        taken = self.of("claim.taken")
        self.assertEqual(len(taken), 1)
        self.assertEqual(taken[0]["owner"], "tester")
        self.assertEqual(taken[0]["tasks"], [self.task("T1"), self.task("T2"), self.task("T3")])
        self.assertEqual(taken[0]["branch"], self.branch_id())
        hours = (datetime.fromisoformat(taken[0]["until"][:-1] + "+00:00") - datetime.now(timezone.utc)).total_seconds()
        self.assertAlmostEqual(hours / 3600, 24, delta=0.1)
        self.assertTrue(out["ending"].startswith("Run next:"))

    def test_renew_keeps_the_claim_id_and_hours_are_checked(self):
        first = self.take("tasks", "T1", "yes")
        again = self.take("tasks", "T1", "T2", "hours", "48", "yes")
        self.assertTrue(again["renew"])
        self.assertEqual(first["claim"], again["claim"])
        taken = self.of("claim.taken")
        self.assertEqual([item["claim"] for item in taken], [first["claim"]] * 2)
        self.assertEqual(len(self.state()["claims"]), 1)
        self.assertIn("hours", self.refused(claim_word, "take", SLUG, "branch", self.branch, "hours", "169"))
        self.assertIn("hours", self.refused(claim_word, "take", SLUG, "branch", self.branch, "hours", "0"))

    def test_a_task_claimed_by_someone_else_is_refused_with_owner_and_until(self):
        until = _utc(5)
        self.as_person("person A", [raw("claim.taken", {"claim": "claim_01JABCDEFGHJKMNPQRSTVWXYZ0", "branch": self.branch_id(),
                                                        "tasks": [self.task("T2")], "owner": "person A",
                                                        "until": until})])
        message = self.refused(claim_word, "take", SLUG, "branch", self.branch, "yes")
        self.assertIn("T2 is claimed by person A until " + until, message)
        # A task the other claim does not hold is free.
        self.assertTrue(self.take("tasks", "T1", "yes")["wrote"])

    def test_an_expired_claim_is_gone(self):
        self.as_person("person A", [raw("claim.taken", {"claim": "claim_01JABCDEFGHJKMNPQRSTVWXYZ1", "branch": self.branch_id(),
                                                        "tasks": [self.task("T1")], "owner": "person A",
                                                        "until": _utc(-1)}, at=_utc(-30))])
        self.assertTrue(self.take("yes")["wrote"])
        listed = self.call(claim_word, "list", SLUG)
        self.assertEqual([row["owner"] for row in listed["claims"]], ["tester"])

    def test_release_own_and_refuse_another_owners(self):
        self.take("yes")
        before = self.log_bytes()
        preview = self.call(claim_word, "release", SLUG, "branch", self.branch)
        self.assertFalse(preview["wrote"])
        self.assertEqual(self.log_bytes(), before)
        self.call(claim_word, "release", SLUG, "branch", self.branch, "yes")
        self.assertEqual(self.of("claim.released")[0]["why"], "released by the owner of the claim")
        self.as_person("person B", [raw("claim.taken", {"claim": "claim_01JABCDEFGHJKMNPQRSTVWXYZ2", "branch": self.branch_id(),
                                                        "tasks": [self.task("T1")], "owner": "person B",
                                                        "until": _utc(5)})])
        message = self.refused(claim_word, "release", SLUG, "branch", self.branch, "yes")
        self.assertIn("person B", message)

    def test_refusals_for_tasks_and_branches(self):
        self.ok_in(self.project, "task-add", SLUG, "Later work", "yes")
        self.assertIn("not a task of", self.refused(claim_word, "take", SLUG, "branch", self.branch, "tasks", "T4"))
        self.as_person("tester", [raw("task.ticked", {"task": self.task("T1"), "seen": "user"})])
        self.assertIn("done", self.refused(claim_word, "take", SLUG, "branch", self.branch, "tasks", "T1"))
        message = self.refused(claim_word, "take", SLUG, "branch", "feat/other")
        self.assertIn("build launch", message)
        self.assertIn("ship branch", message)
        git(self.project, "config", "user.name", "")
        self.assertIn("user.name", self.refused(claim_word, "take", SLUG, "branch", self.branch))
        git(self.project, "config", "user.name", "tester")

    def test_prune_clears_finished_claims_only(self):
        self.take("yes")
        out = self.call(claim_word, "prune", SLUG, "yes")
        self.assertEqual(out["cleared"], 0)
        self.assertIn("Cleared 0 finished claims", out["text"])
        self.assertEqual(self.of("claim.released"), [])
        self.as_person("tester", [raw("task.ticked", {"task": self.task(handle), "seen": "host"})
                                  for handle in ("T1", "T2", "T3")])
        before = self.log_bytes()
        self.assertFalse(self.call(claim_word, "prune", SLUG)["wrote"])
        self.assertEqual(self.log_bytes(), before)
        out = self.call(claim_word, "prune", SLUG, "yes")
        self.assertEqual(out["cleared"], 1)
        self.assertIn("Cleared 1 finished claim", out["text"])
        self.assertEqual(self.of("claim.released")[0]["why"], "finished")

    def test_list_warns_on_an_old_claim_and_is_read_only(self):
        self.as_person("tester", [raw("claim.taken", {"claim": "claim_01JABCDEFGHJKMNPQRSTVWXYZ3", "branch": self.branch_id(),
                                                      "tasks": [self.task("T1")], "owner": "tester",
                                                      "until": _utc(10)}, at=_utc(-24 * 4))])
        before, files = self.log_bytes(), self.trees()
        out = self.call(claim_word, "list", SLUG)
        self.assertEqual(self.log_bytes(), before)
        self.assertEqual(self.trees(), files)
        self.assertTrue(out["claims"][0]["old"])
        self.assertTrue(out["claims"][0]["yours"])
        self.assertIn("Warning: held more than 3 days", out["text"])
        self.assertIn(f"claim release {SLUG} branch {self.branch}", out["text"])
        with self.assertRaises(Exception):
            self.call(claim_word, "list", SLUG, "yes")

    def test_double_claim_from_a_union_merge(self):
        commit_all(self.project, "log so far")
        start = git(self.project, "symbolic-ref", "--short", "HEAD").strip()
        git(self.project, "switch", "-q", "-c", "side-a")
        self.take("tasks", "T1", "yes")
        commit_all(self.project, "claim a")
        git(self.project, "switch", "-q", start)
        git(self.project, "switch", "-q", "-c", "side-b")
        self.as_person("person A", [raw("claim.taken", {"claim": "claim_01JABCDEFGHJKMNPQRSTVWXYZ4", "branch": self.branch_id(),
                                                        "tasks": [self.task("T1")], "owner": "person A",
                                                        "until": _utc(8)})])
        commit_all(self.project, "claim b")
        git(self.project, "merge", "-q", "--no-edit", "side-a")
        text = (self.project / PROJECT_DIR / "events.jsonl").read_text(encoding="utf-8")
        self.assertNotIn("<<<<<<<", text)
        taken = [event for event in load_jsonl(text, strict=True) if event["type"] == "claim.taken"]
        self.assertEqual({event["data"]["owner"] for event in taken}, {"tester", "person A"})
        out = self.call(claim_word, "list", SLUG)
        self.assertEqual(len(out["doubles"]), 1)
        self.assertEqual(set(out["doubles"][0]["owners"]), {"tester", "person A"})
        self.assertIn("Double claim on T1", out["text"])
        self.assertIn("The earlier one stands", out["text"])

    def test_the_command_line_word(self):
        out = self.ok("claim", "take", SLUG, "branch", self.branch, "yes")
        self.assertTrue(out["wrote"])
        listed = self.ok("claim", "list", SLUG)
        self.assertEqual(len(listed["claims"]), 1)
        self.assertIn("branch", self.cli_refused("claim", "take", SLUG))
        # Every line still reads as an alpha.22 log: claims add no type and no field.
        load_jsonl(self.log_bytes().decode("utf-8"), strict=True)


class ClaimsBeside(ClaimsInside):
    beside = True


if __name__ == "__main__":
    unittest.main()
