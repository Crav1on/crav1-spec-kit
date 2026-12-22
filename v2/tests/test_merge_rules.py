"""The merge rules (2.0.0-alpha.28; owner decision point 6).

merge-pr takes pr <n> and never picks the newest by itself; the source branch is kept with keep-branch or while
another open pull request goes into it; a pull request merged or closed on the host is recorded, not refused; a
changes-needed in one reviewer's latest review blocks until merge-anyway; the merge ticks the merged tasks with the
safety net; a failing check names the build fix-bug word with seen-in-ci. GitHub host calls are replayed from
host_fixtures; git runs on temporary repos with a local bare remote. Both setups.
"""

from __future__ import annotations

import unittest

import support  # noqa: F401  puts v2/ on sys.path before crav1_2 imports
from crav1_2 import names, ship_git
from crav1_2.errors import EngineError
from crav1_2.repo import append_events
from host_replay import replay_many
from ship_support import SLUG, ShipCase, git, write
from test_ship_pr import GH_GREEN, GH_OPEN

VIEWER = ("github-viewer", "person-a")


class Inside(ShipCase):
    beside = False

    def setUp(self):
        super().setUp()
        # One task on the work branch: make the branch again after the task exists, so its record lists it.
        self.ok_in(self.project, "task-add", SLUG, "Add the import", "yes")
        git(self.code, "switch", "-q", "main")
        git(self.code, "branch", "-q", "-d", f"feat/{SLUG}")
        self.ok("ship", "branch", SLUG, "yes")
        write(self.code, {"src/app.py": "print('change')\n"})
        self.ok("commit", SLUG, "files", "src/app.py", "message", "Sample change", "and-push", "yes")
        self.body = self.tmp / "body.md"
        self.body.write_text("The change.\n", encoding="utf-8")
        self.ship(GH_OPEN, "pr", SLUG, "title", "Sample change", "body-file", str(self.body), "yes")

    def ship(self, pairs, *words):
        with replay_many(pairs) as fake:
            out = ship_git.ship_word(self.project, [*words, *self.where])
        return out, fake.hosts

    def refused_with(self, pairs, *words) -> str:
        before = self.log_bytes()
        with self.assertRaises(EngineError) as caught:
            self.ship(pairs, *words)
        self.assertEqual(self.log_bytes(), before)
        return caught.exception.message

    def second_pr(self) -> None:
        """A second open pull request of the same spec, from another branch (synthetic records)."""
        opened = self.of("pr.opened")[0]
        made = self.of("branch.created")[-1]
        branch = ship_git.event("branch.created", {"branch": "branch_01J00000000000000000000002", "name":
                                                   f"feat/{SLUG}-more", "base": "main", "slice": made["slice"],
                                                   "tasks": [], **({"repo": made["repo"]} if made.get("repo") else {})})
        pr = ship_git.event("pr.opened", {"pr": "pr_01J00000000000000000000002", "number": 42,
                                          "branch": "branch_01J00000000000000000000002", "into": "main",
                                          **({"repo": opened["repo"]} if opened.get("repo") else {})})
        append_events(self.project, [branch, pr])

    def review(self, who: str, verdict: str) -> None:
        """One review.posted written as ``who`` (the git user is the event's for)."""
        opened = self.of("pr.opened")[0]
        git(self.project, "config", "user.name", who)
        try:
            append_events(self.project, [ship_git.event("review.posted", {
                "pr": opened["pr"], "number": 41, "head": "a1b2c3d4e5f60718293a4b5c6d7e8f9012345678",
                "reviewer": who.replace(" ", "-").lower(), "verdict": verdict, "kind": "review"})])
        finally:
            git(self.project, "config", "user.name", "tester")

    def test_merge_with_two_open_prs_asks(self):
        self.second_pr()
        out, hosts = self.ship(GH_GREEN, "merge", SLUG, "yes")
        self.assertFalse(out["wrote"])
        self.assertEqual(out["open"], [41, 42])
        self.assertIn("Which pull request?", out["text"])
        self.assertIn("- pull request 41:", out["text"])
        self.assertIn("- pull request 42:", out["text"])
        self.assertEqual(hosts, [])  # asked before any host call; nothing merged
        self.assertEqual(self.of("pr.merged"), [])
        self.assertIn(f"{names.COMMAND_PREFIX}ship merge-pr {SLUG} pr <n>", out["ending"])
        picked, _ = self.ship(GH_GREEN, "merge", SLUG, "pr", "41")
        self.assertEqual(picked["number"], 41)
        self.assertIn("Would merge pull request 41", picked["text"])
        self.assertIn("no pull request 7", self.refused_with(GH_GREEN, "merge", SLUG, "pr", "7"))

    def test_keep_branch_when_shared_base(self):
        pairs = [pair for pair in GH_GREEN if pair[0] != "github-pr-list-base"] + [("github-pr-list-base",
                                                                                     "stacked-open")]
        preview, _ = self.ship(pairs, "merge", SLUG)
        self.assertTrue(preview["keep_branch"])
        self.assertIn("pull request 42 still goes into", preview["text"])
        out, hosts = self.ship(pairs, "merge", SLUG, "yes")
        self.assertTrue(out["keep_branch"])
        self.assertEqual(out["appended"][:1], ["pr.merged"])
        self.assertNotIn("branch.deleted", out["appended"])
        merge = [call for call in hosts if call[:3] == ["gh", "pr", "merge"]]
        self.assertEqual(len(merge), 1)
        self.assertNotIn("--delete-branch", merge[0])
        self.assertIn("--merge", merge[0])

    def test_keep_branch_word(self):
        out, hosts = self.ship([pair for pair in GH_GREEN if pair[0] != "github-pr-list-base"], "merge", SLUG,
                               "keep-branch", "yes")
        self.assertTrue(out["keep_branch"])
        self.assertNotIn("--delete-branch", [part for call in hosts for part in call])
        self.assertEqual([call for call in hosts if call[:3] == ["gh", "pr", "list"]], [])

    def test_host_merged_pr_is_recorded(self):
        pairs = [("github-pr-host-merged", "merged-on-host"), VIEWER]
        preview, _ = self.ship(pairs, "merge", SLUG)
        self.assertFalse(preview["wrote"])
        self.assertIn("merged on the host", preview["text"])
        out, hosts = self.ship(pairs, "merge", SLUG, "yes")
        self.assertEqual(out["appended"][0], "pr.merged")
        merged = self.of("pr.merged")[0]
        self.assertEqual((merged["commit"], merged["seen"]), ("c0ffee00c0ffee00c0ffee00c0ffee00c0ffee00", "host"))
        self.assertEqual(merged["login"], "person-a")
        self.assertEqual([call for call in hosts if call[:3] == ["gh", "pr", "merge"]], [])
        # The merge ticks the merged branch's task.
        self.assertEqual(len(self.of("task.ticked")), 1)
        self.assertIn("Ticked T1", out["text"])

    def test_host_closed_pr_is_recorded(self):
        out, _ = self.ship([("github-pr-host-merged", "closed-on-host"), VIEWER], "merge", SLUG, "yes")
        self.assertEqual(out["appended"], ["pr.closed"])
        closed = self.of("pr.closed")[0]
        self.assertEqual(closed["pr"], self.of("pr.opened")[0]["pr"])
        self.assertEqual((closed["reason"], closed["seen"], closed["login"]), ("closed on the host", "host",
                                                                               "person-a"))
        self.assertEqual(self.of("task.ticked"), [])

    def test_changes_needed_by_one_reviewer_blocks(self):
        self.review("person A", "approve")
        self.review("person B", "changes-needed")
        message = self.refused_with(GH_GREEN, "merge", SLUG, "yes")
        self.assertIn("changes needed by person-b", message)
        self.assertIn("merge-anyway", message)
        self.assertNotIn("person-a", message)
        preview, _ = self.ship(GH_GREEN, "merge", SLUG, "merge-anyway")
        self.assertIn("overridden by this yes", preview["text"])
        # The same reviewer's later approve lifts it; another reviewer's approve does not.
        self.review("person A", "approve")
        self.refused_with(GH_GREEN, "merge", SLUG, "yes")
        self.review("person B", "approve")
        out, _ = self.ship(GH_GREEN, "merge", SLUG, "yes")
        self.assertTrue(out["wrote"])

    def test_merge_ticks_the_merged_tasks(self):
        out, _ = self.ship(GH_GREEN, "merge", SLUG, "yes")
        self.assertEqual(out["appended"], ["pr.merged", "branch.deleted", "task.ticked"])
        self.assertEqual(len(out["ticked"]), 1)

    def test_failing_check_names_fix_bug(self):
        message = self.refused_with([GH_GREEN[0], ("github-pr-checks-cases", "one-failing")], "merge", SLUG, "yes")
        self.assertIn(f'`{names.COMMAND_PREFIX}build fix-bug {SLUG} "<what fails>" seen-in-ci`', message)

    def test_on_branch_and_for_release_are_accepted(self):
        preview, _ = self.ship(GH_GREEN, "merge", SLUG, "on-branch", "for-release")
        self.assertFalse(preview["wrote"])
        self.assertIn("On-branch noted.", preview["text"])
        self.assertIn("For-release noted; no hold of this spec waits for this release.", preview["text"])


class Beside(Inside):
    beside = True


if __name__ == "__main__":
    unittest.main()
