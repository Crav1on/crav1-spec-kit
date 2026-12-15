"""The host write side for the ship words (2.0.0-alpha.22).

Every host call is answered from a hand-written fixture through ``host_replay``; no test starts gh or az.
"""

from __future__ import annotations

import ast
import unittest
from pathlib import Path

from support import V2, remove, temp_dir

from crav1_2 import host_write
from crav1_2.errors import EngineError
from host_replay import fixture, replay_many

ADDED = ("github-pr-list.json", "azure-pr-list.json", "github-pr-edit.json", "azure-pr-update.json",
         "github-pr-merge-head.json", "azure-pr-complete-delete.json")
HEAD = "a1b2c3d4e5f60718293a4b5c6d7e8f9012345678"


class Base(unittest.TestCase):
    def setUp(self):
        self.root = temp_dir()
        self.addCleanup(lambda: remove(self.root))

    def run_with(self, pairs, action, *args):
        with replay_many(pairs) as fake:
            out = action(self.root, *args)
        for cmd, kwargs in fake.calls:
            self.assertIsInstance(cmd, list)
            self.assertFalse(kwargs.get("shell"))
            self.assertIsNotNone(kwargs.get("timeout"))
        for named in fake.hosts:
            host_write.check_command(named)
            self.assertNotIn("--squash", [p for p in named if not (named[:4] == ["az", "repos", "pr", "update"])])
        return out, fake.hosts


class AddedFixtures(unittest.TestCase):
    def test_each_added_fixture_says_it_is_a_sample_and_matches_its_command(self):
        for name in ADDED:
            with self.subTest(fixture=name):
                data = fixture(name)
                self.assertIn("Hand-written sample output", data["_sample"])
                self.assertEqual(list(data["command"][:len(data["match"])]), data["match"])
                host_write.check_command(data["command"])


class AllowList(unittest.TestCase):
    def test_refused_flags_and_commands_off_the_list(self):
        for cmd in (["gh", "pr", "merge", "41", "--squash"], ["gh", "pr", "merge", "41", "--rebase"],
                    ["gh", "pr", "merge", "41", "--admin"], ["gh", "pr", "merge", "41", "--auto"],
                    ["gh", "pr", "merge", "41", "-s"], ["gh", "pr", "merge", "41", "-r"],
                    ["az", "repos", "pr", "update", "--id", "4", "--squash", "true"],
                    ["az", "repos", "pr", "update", "--id", "4", "--bypass-policy", "true"],
                    ["az", "repos", "pr", "update", "--id", "4", "--auto-complete", "true"],
                    ["gh", "api", "graphql"], ["gh", "repo", "delete"], ["git", "push", "--force"],
                    ["az", "repos", "pr", "update", "--squash=true"]):
            with self.subTest(cmd=cmd):
                with self.assertRaises(EngineError):
                    host_write.check_command(cmd)

    def test_azure_no_squash_is_the_one_exception(self):
        host_write.check_command(["az", "repos", "pr", "update", "--id", "4", "--status", "completed",
                                  "--squash", "false"])

    def test_no_code_path_builds_a_squash_or_rebase_merge(self):
        # Every string literal in the module: none is a squash or rebase flag except the refusal list itself.
        tree = ast.parse((V2 / "crav1_2" / "host_write.py").read_text(encoding="utf-8"))
        refused = next(node for node in ast.walk(tree) if isinstance(node, ast.Assign)
                       and getattr(node.targets[0], "id", "") == "REFUSED")
        inside = {id(node) for node in ast.walk(refused)}
        literals = [node for node in ast.walk(tree) if isinstance(node, ast.Constant) and isinstance(node.value, str)
                    and id(node) not in inside]
        flags = [node.value for node in literals if node.value in ("--rebase", "--admin", "--auto", "-s", "-r")]
        self.assertEqual(flags, [])
        squash = [node.value for node in literals if node.value == "--squash"]
        self.assertEqual(len(squash), 2)  # the guard's own check, and the azure call followed by "false"
        source = (V2 / "crav1_2" / "host_write.py").read_text(encoding="utf-8")
        self.assertIn('"--squash", "false"', source)
        self.assertIn('"--merge", "--match-head-commit"', source)


class OpenOrUpdate(Base):
    def test_github_opens_when_none_then_updates(self):
        out, calls = self.run_with([("github-pr-list", "none"), ("github-pr-create", "created")],
                                   host_write.open_or_update, "work/sample-change", "main", "Sample change", "Body")
        self.assertEqual((out["action"], out["number"]), ("opened", 41))
        self.assertEqual(out["url"], "https://github.com/sample-org/sample-repo/pull/41")
        self.assertEqual([c[:3] for c in calls], [["gh", "pr", "list"], ["gh", "pr", "create"]])
        self.assertIn("--repo", calls[1])
        out, calls = self.run_with([("github-pr-list", "one-open"), ("github-pr-edit", "updated")],
                                   host_write.open_or_update, "work/sample-change", "main", "Sample change", "Body")
        self.assertEqual((out["action"], out["number"]), ("updated", 41))
        self.assertEqual([c[:3] for c in calls], [["gh", "pr", "list"], ["gh", "pr", "edit"]])

    def test_github_already_exists_updates(self):
        out, _calls = self.run_with([("github-pr-list", "none"), ("github-pr-create", "already-exists"),
                                     ("github-pr-edit", "updated")],
                                    host_write.open_or_update, "work/sample-change", "main", "T", "B")
        self.assertEqual((out["action"], out["number"]), ("updated", 41))

    def test_github_draft(self):
        _out, calls = self.run_with([("github-pr-list", "none"), ("github-pr-create", "created")],
                                    host_write.open_or_update, "work/sample-change", "main", "T", "B", True)
        self.assertIn("--draft", calls[1])

    def test_azure_opens_then_updates(self):
        out, calls = self.run_with([("azure-pr-list", "none"), ("azure-pr-create", "created")],
                                   host_write.open_or_update, "work/sample-change", "main", "Sample change", "Body")
        self.assertEqual((out["action"], out["number"]), ("opened", 41))
        self.assertIn("pullrequest/41", out["url"])
        self.assertIn("--organization", calls[1])
        out, calls = self.run_with([("azure-pr-list", "one-active"), ("azure-pr-update", "updated")],
                                   host_write.open_or_update, "work/sample-change", "main", "Sample change", "Body")
        self.assertEqual((out["action"], out["number"]), ("updated", 41))
        self.assertEqual(calls[1][:4], ["az", "repos", "pr", "update"])
        self.assertNotIn("--status", calls[1])

    def test_not_signed_in_is_a_plain_result(self):
        for name in ("github-pr-list", "azure-pr-list"):
            with self.subTest(host=name):
                out, calls = self.run_with([(name, "not-signed-in")], host_write.open_or_update, "b", "main", "T", "B")
                self.assertFalse(out["ok"])
                self.assertEqual(out["error"], "not-signed-in")
                self.assertIn("not signed in", out["reason"])
                self.assertEqual(len(calls), 1)


class State(Base):
    def test_github_states(self):
        expect = {"open-mergeable": ("open", False, True), "open-not-mergeable": ("open", False, False),
                  "draft": ("open", True, True), "merged": ("merged", False, None), "closed": ("closed", False, None)}
        for which, (state, draft, mergeable) in expect.items():
            with self.subTest(case=which):
                out, _ = self.run_with([("github-pr-view", which)], host_write.pr_state, 41)
                self.assertEqual((out["state"], out["draft"], out["mergeable"]), (state, draft, mergeable))
                self.assertEqual(out["head"], HEAD)

    def test_azure_states(self):
        expect = {"active": ("open", False), "draft": ("open", True), "completed": ("merged", False),
                  "abandoned": ("closed", False)}
        for which, (state, draft) in expect.items():
            with self.subTest(case=which):
                out, _ = self.run_with([("azure-pr-show", which)], host_write.pr_state, 41)
                self.assertEqual((out["state"], out["draft"]), (state, draft))
                self.assertEqual(out["branch"], "work/sample-change")


class Merge(Base):
    def test_github_merge_commit(self):
        out, calls = self.run_with([("github-pr-view", "open-mergeable"), ("github-pr-merge", "merge-commit"),
                                    ("github-pr-view", "merged")], host_write.merge, 41, HEAD)
        self.assertTrue(out["merged"])
        self.assertEqual(out["commit"], "f0e1d2c3b4a5968778695a4b3c2d1e0f98765432")
        self.assertTrue(out["branch_deleted"])
        merge = calls[1]
        self.assertEqual(merge[:4], ["gh", "pr", "merge", "41"])
        self.assertIn("--merge", merge)
        self.assertEqual(merge[merge.index("--match-head-commit") + 1], HEAD)

    def test_github_refusals_are_not_retried(self):
        for name, which in (("github-pr-merge", "refused-checks"), ("github-pr-merge", "refused-protection"),
                            ("github-pr-merge-head", "head-moved")):
            with self.subTest(case=which):
                out, calls = self.run_with([("github-pr-view", "open-mergeable"), (name, which)],
                                           host_write.merge, 41, HEAD)
                self.assertFalse(out["merged"])
                self.assertNotIn("--auto", out["reason"])
                self.assertEqual(sum(1 for c in calls if c[:3] == ["gh", "pr", "merge"]), 1)
        self.assertIn("head commit moved", out["reason"])

    def test_moved_head_is_refused_before_the_merge(self):
        out, calls = self.run_with([("github-pr-view", "open-mergeable")], host_write.merge, 41, "0" * 40)
        self.assertFalse(out["merged"])
        self.assertIn("head commit moved", out["reason"])
        self.assertFalse(any(c[:3] == ["gh", "pr", "merge"] for c in calls))

    def test_draft_closed_and_merged_are_refused(self):
        for which in ("draft", "closed", "merged"):
            with self.subTest(case=which):
                out, calls = self.run_with([("github-pr-view", which)], host_write.merge, 41, HEAD)
                self.assertFalse(out["merged"])
                self.assertEqual(len(calls), 1)

    def test_azure_complete_with_no_fast_forward(self):
        out, calls = self.run_with([("azure-pr-show", "active"), ("azure-pr-complete-delete", "merge-commit-deleted")],
                                   host_write.merge, 41, HEAD)
        self.assertTrue(out["merged"])
        self.assertTrue(out["branch_deleted"])
        self.assertEqual(out["commit"], "1a2b3c4d5e6f708192a3b4c5d6e7f80912345678")
        complete = calls[1]
        self.assertEqual(complete[complete.index("--squash") + 1], "false")
        self.assertEqual(complete[complete.index("--delete-source-branch") + 1], "true")
        out, _ = self.run_with([("azure-pr-show", "active"), ("azure-pr-complete", "merge-commit")],
                               host_write.merge, 41, HEAD)
        self.assertTrue(out["merged"])
        self.assertFalse(out["branch_deleted"])

    def test_azure_policy_refusal(self):
        out, calls = self.run_with([("azure-pr-show", "active"), ("azure-pr-complete", "refused-policy")],
                                   host_write.merge, 41, HEAD)
        self.assertFalse(out["merged"])
        self.assertIn("required policy", out["reason"])
        self.assertEqual(sum(1 for c in calls if c[:4] == ["az", "repos", "pr", "update"]), 1)

    def test_unreadable_host_writes_nothing(self):
        out, calls = self.run_with([("github-pr-list", "not-signed-in")], host_write.find_pr, "b")
        self.assertFalse(out["ok"])
        self.assertEqual(out["read"], "host-unreadable")
        empty = temp_dir()
        self.addCleanup(lambda: remove(empty))
        out = host_write.find_pr(Path(empty), "b")  # no git remote at all: no host, no call
        self.assertFalse(out["ok"])


if __name__ == "__main__":
    unittest.main()
