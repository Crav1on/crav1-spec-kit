"""The ship words, host side (2.0.0-alpha.22): pr, merge, tidy, in both setups and on both hosts.

Host calls are answered from the hand-written fixtures through ``host_replay.replay_many``; git runs for
real on temporary repos with a local bare remote. No test starts gh or az, and nothing is pushed anywhere
but the local bare repo.
"""

from __future__ import annotations

import ast
import unittest

from support import V2

from crav1_2 import host_read, host_write, ship_git, words
from crav1_2.errors import EngineError
from crav1_2.repo import append_events
from host_replay import replay_many
from ship_support import CODE, SLUG, ShipCase, git, write

GH_OPEN = [("github-pr-list", "none"), ("github-pr-create", "created")]
# 2.0.0-alpha.28: the merge lists the open pull requests into the branch (none here), so the branch is deleted.
GH_GREEN = [("github-pr-view", "open-mergeable"), ("github-pr-checks-cases", "all-green"),
            ("github-pr-view", "open-mergeable"), ("github-pr-merge", "merge-commit"), ("github-pr-view", "merged"),
            ("github-pr-list-base", "none")]
AZ_OPEN = [("azure-pr-list", "none"), ("azure-pr-create", "created")]
AZ_GREEN = [("azure-pr-show", "active"), ("azure-pr-policies-cases", "approved"), ("azure-pr-show", "active"),
            ("azure-pr-complete-delete", "merge-commit-deleted"), ("azure-pr-list", "none")]


class GitHubInside(ShipCase):
    beside = False
    OPEN, GREEN = GH_OPEN, GH_GREEN
    PIPELINE, RUNS = ".github/workflows/deploy.yml", "github-run-list"

    def setUp(self):
        super().setUp()
        write(self.code, {"src/app.py": "print('change')\n"})
        self.ok("commit", SLUG, "files", "src/app.py", "message", "Sample change", "and-push", "yes")
        self.body = self.tmp / "body.md"
        self.body.write_text("The change adds the nightly import feature.\n", encoding="utf-8")  # plain words only

    def ship(self, pairs, *words):
        with replay_many(pairs) as fake:
            try:
                out = ship_git.ship_word(self.project, [*words, *self.where])
            finally:
                for named in fake.hosts:
                    if not any(tuple(named[:len(prefix)]) == prefix for prefix in host_read.READ_ONLY):
                        host_write.check_command(named)
                    self.assertFalse({"--squash", "--rebase", "--admin", "--auto", "-s", "-r"} & set(named)
                                     - ({"--squash"} if named[:4] == ["az", "repos", "pr", "update"] else set()))
                for cmd, kwargs in fake.calls:
                    self.assertIsInstance(cmd, list)
                    self.assertFalse(kwargs.get("shell"))
                    self.assertIsNotNone(kwargs.get("timeout"))
        return out, fake.hosts

    def refused(self, pairs, *words) -> str:
        before = self.log_bytes()
        with self.assertRaises(EngineError) as caught:
            self.ship(pairs, *words)
        self.assertTrue(caught.exception.message.startswith("Refused:"), caught.exception.message)
        self.assertEqual(self.log_bytes(), before)
        return caught.exception.message

    def pr(self, pairs=None, *extra):
        return self.ship(pairs or self.OPEN, "pr", SLUG, "title", "Sample change", "body-file", str(self.body),
                         *extra, "yes")

    def test_pr_opens_then_a_second_run_updates(self):
        before = self.log_bytes()
        preview, calls = self.ship(self.OPEN, "pr", SLUG, "title", "Sample change", "body-file", str(self.body))
        self.assertFalse(preview["wrote"])
        self.assertEqual(self.log_bytes(), before)
        self.assertEqual(len(calls), 1)  # the find only; nothing opened
        out, calls = self.pr()
        self.assertEqual((out["action"], out["number"]), ("opened", 41))
        opened = self.of("pr.opened")
        self.assertEqual(len(opened), 1)
        self.assertEqual((opened[0]["number"], opened[0]["into"]), (41, "main"))
        self.assertEqual(opened[0].get("repo"), CODE if self.beside else None)
        self.assertEqual(opened[0]["branch"], self.of("branch.created")[0]["branch"])
        self.assertIn("ship merge", out["ending"])
        again = [(n.replace("-create", "-edit").replace("azure-pr-edit", "azure-pr-update"), "updated")
                 for n, _ in self.OPEN[1:]]
        listed = [(self.OPEN[0][0], "one-open" if "github" in self.OPEN[0][0] else "one-active")]
        out, calls = self.pr(listed + again)
        self.assertEqual(out["action"], "updated")
        self.assertEqual(len(self.of("pr.opened")), 1)
        self.assertEqual(len(self.of("branch.created")), 1)

    def test_pr_refusals(self):
        self.assertIn("not signed in", self.refused([(self.OPEN[0][0], "not-signed-in")], "pr", SLUG, "title", "T",
                                                     "body-file", str(self.body), "yes"))
        write(self.code, {"src/app.py": "print('unpushed')\n"})
        self.ok("commit", SLUG, "files", "src/app.py", "message", "Unpushed", "yes")
        self.assertIn("not pushed", self.refused(self.OPEN, "pr", SLUG, "title", "T", "body-file", str(self.body),
                                                 "yes"))
        git(self.code, "switch", "-q", "main")
        self.assertIn("base branch", self.refused(self.OPEN, "pr", SLUG, "title", "T", "body-file", str(self.body),
                                                  "yes"))

    def test_merge_refuses_until_every_check_is_green(self):
        self.pr()
        name = self.GREEN[1][0]
        cases = (("one-pending", "pending") if "github" in name else ("running", "pending"),
                 ("one-failing", "fail") if "github" in name else ("rejected", "fail"))
        for which, state in cases:
            with self.subTest(case=which):
                pairs = [self.GREEN[0], (name, which)]
                message = self.refused(pairs, "merge", SLUG, "yes")
                self.assertIn(f"- {state}:", message)
        message = self.refused([self.GREEN[0]], "merge", SLUG, "yes")  # the checks cannot be read
        self.assertIn("never assumed green", message)
        self.assertEqual(self.of("pr.merged"), [])

    def test_merge_with_a_merge_commit_when_all_are_green(self):
        self.pr()
        preview, _ = self.ship(self.GREEN, "merge", SLUG)
        self.assertFalse(preview["wrote"])
        self.assertEqual(self.of("pr.merged"), [])
        out, calls = self.ship(self.GREEN, "merge", SLUG, "yes")
        self.assertTrue(out["wrote"])
        self.assertEqual(out["appended"], ["pr.merged", "branch.deleted"])
        merged = self.of("pr.merged")[0]
        self.assertEqual(merged["seen"], "host")
        self.assertEqual(merged["pr"], self.of("pr.opened")[0]["pr"])
        self.assertEqual(self.of("branch.deleted")[0]["branch"], self.of("branch.created")[0]["branch"])
        merge = [c for c in calls if c[:3] == ["gh", "pr", "merge"] or c[:4] == ["az", "repos", "pr", "update"]]
        self.assertEqual(len(merge), 1)
        if merge[0][0] == "gh":
            self.assertIn("--merge", merge[0])
            self.assertIn("--match-head-commit", merge[0])
        else:
            self.assertEqual(merge[0][merge[0].index("--squash") + 1], "false")
        self.assertIn("ship tidy-up", out["ending"])
        # 2.0.0-alpha.30: no pipeline is mapped to main, so no run is read and none is listed.
        self.assertNotIn("Pipeline runs", out["ending"])
        self.assertFalse(any(call[1:3] in (["run", "list"], ["pipelines", "runs"]) for call in calls))
        self.assertIn("no open pull request", self.refused(self.GREEN, "merge", SLUG, "yes"))

    def test_a_refused_merge_appends_nothing(self):
        self.pr()
        if self.GREEN[0][0].startswith("github"):
            for name, which in (("github-pr-merge", "refused-checks"), ("github-pr-merge-head", "head-moved")):
                with self.subTest(case=which):
                    message = self.refused(self.GREEN[:3] + [(name, which)], "merge", SLUG, "yes")
                    self.assertIn("not retried", message)
            self.assertIn("head commit moved", message)
        else:
            message = self.refused(self.GREEN[:3] + [("azure-pr-complete", "refused-policy")], "merge", SLUG, "yes")
            self.assertIn("required policy", message)
        self.assertEqual(self.of("pr.merged"), [])

    def test_tidy(self):
        before = self.log_bytes()
        self.assertIn("no merged pull request", self.refused([], "tidy", SLUG, "yes"))
        self.assertEqual(self.log_bytes(), before)
        self.pr()
        self.ship(self.GREEN, "merge", SLUG, "yes")
        # The host said merged, but the remote does not have it: git does not confirm, so the branch stays.
        out, calls = self.ship([], "tidy", SLUG, "yes")
        self.assertEqual(calls, [])
        self.assertFalse(out["deleted"])
        self.assertIn(f"Kept the local feat/{SLUG}", out["text"])
        git(self.code, "switch", "-q", "--merge", f"feat/{SLUG}")  # the log's new lines come along (union)
        # The host merges for real now (a merge commit on the bare remote) and deletes the branch there.
        other = self.clone("host")
        git(other, "merge", "-q", "--no-ff", "-m", "Merge pull request 41", f"origin/feat/{SLUG}")
        git(other, "push", "-q", "origin", "main")
        git(other, "push", "-q", "origin", "--delete", f"feat/{SLUG}")
        preview, _ = self.ship([], "tidy", SLUG)
        self.assertFalse(preview["wrote"])
        self.assertEqual(git(self.code, "branch", "--show-current").strip(), f"feat/{SLUG}")
        out, _ = self.ship([], "tidy", SLUG, "yes")
        self.assertTrue(out["deleted"])
        self.assertEqual(git(self.code, "branch", "--show-current").strip(), "main")
        self.assertEqual(git(self.code, "rev-parse", "main"), git(self.remote, "rev-parse", "main"))
        self.assertEqual(git(self.code, "branch", "--list", f"feat/{SLUG}").strip(), "")
        self.assertIn("ready-check", out["ending"])

    # The pipeline-run check after a merge (2.0.0-alpha.30, C117, C118, point 9).
    def map_main(self) -> None:
        """One promotion line that takes main to production, through this host's pipeline file."""
        write(self.code, {".github/workflows/deploy.yml": "name: Deploy\non: push\njobs: {}\n"})
        data = {"pipeline": self.PIPELINE, "env": "sample-prod", "branch": "main", "order": 1,
                **({"repo": CODE} if self.beside else {})}
        append_events(self.project, [ship_git.event("promotion.lined", data)])

    def test_merge_reports_pipeline_runs(self):
        self.pr()
        self.map_main()
        before = len(self.events())
        out, calls = self.ship(self.GREEN + [(self.RUNS, "green")], "merge", SLUG, "yes")
        self.assertTrue(out["ending"].startswith("Run next:\nPipeline runs on main:\n"))
        self.assertIn(f"- {self.PIPELINE}: pass https://", out["ending"])
        self.assertEqual(len(out["pipeline_runs"]), 1)  # the unmapped lint run is not listed
        self.assertIn("ship tidy-up", out["ending"])
        runs = [call for call in calls if call[:3] == ["gh", "run", "list"] or call[:4] == ["az", "pipelines", "runs",
                                                                                            "list"]]
        self.assertEqual(len(runs), 1)
        self.assertIn("main", " ".join(runs[0]))
        # Read-only: the run check appends nothing of its own.
        self.assertEqual([event["type"] for event in self.events()[before:]],
                         [kind for kind in out["appended"]])

    def test_failed_run_names_fix_bug(self):
        self.pr()
        self.map_main()
        out, _ = self.ship(self.GREEN + [(self.RUNS, "failed")], "merge", SLUG, "yes")
        self.assertTrue(out["wrote"])
        self.assertIn(f"- {self.PIPELINE}: fail https://", out["ending"])
        self.assertIn(f"A run failed on {self.PIPELINE}", out["ending"])
        self.assertIn(f"`{words.command('build', 'fix-bug', SLUG, chr(34) + '<what fails>' + chr(34), 'seen-in-ci')}`",
                      out["ending"])
        self.assertNotIn("tidy-up", out["ending"])


class GitHubBeside(GitHubInside):
    beside = True


class AzureInside(GitHubInside):
    OPEN, GREEN = AZ_OPEN, AZ_GREEN
    PIPELINE, RUNS = "azure-pipelines.yml", "azure-pipeline-runs"

    def ship(self, pairs, *words):
        # The Azure fixtures' remote answers the host lookup; git runs for real.
        return super().ship(pairs, *words)


class AzureBeside(AzureInside):
    beside = True


class NoSquashAnywhere(unittest.TestCase):
    def test_no_ship_code_path_can_build_a_squash_or_rebase(self):
        for name in ("ship_git.py", "ship_pr.py", "task_add.py"):
            tree = ast.parse((V2 / "crav1_2" / name).read_text(encoding="utf-8"))
            refused = [node for node in ast.walk(tree) if isinstance(node, ast.Assign)
                       and getattr(node.targets[0], "id", "") in ("REFUSED_GIT",)]
            inside = {id(node) for assign in refused for node in ast.walk(assign)}
            literals = [node.value for node in ast.walk(tree) if isinstance(node, ast.Constant)
                        and isinstance(node.value, str) and id(node) not in inside]
            with self.subTest(module=name):
                self.assertFalse([text for text in literals if text in ("--squash", "--rebase", "rebase", "--force",
                                                                         "-f", "--admin", "--auto", "--no-verify",
                                                                         "--amend", "-D")])


if __name__ == "__main__":
    unittest.main()
