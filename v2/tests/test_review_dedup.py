"""Dedup (2.0.0-alpha.39, owner rule of log 12-19 21:38): a review never posts a point already raised.

``review draft`` reads every thread comment, the conversation comments and the review bodies (``pr-feedback``),
skips each point already raised (the same file and lines, or the same claim in plain words), says which and where,
and drafts only the rest; ``review post`` refuses a block that repeats one. Every host call is answered from the
hand-written fixtures; no test starts gh or az. Both setups and both hosts.
"""

from __future__ import annotations

import unittest

import support  # noqa: F401  puts v2/ on sys.path before crav1_2 imports
from crav1_2 import host_read, review_post
from crav1_2.errors import EngineError
from test_review import AZ, GH, ReviewCase
from ship_support import tree

FINDINGS = """bug: src/sample/module.py:1 The timeout is not named.
test: tests/test_module.py:1 Add a test for the late file.
question: Should the default stay at thirty seconds?
"""
GH_D = {**GH, "viewer": ("github-viewer", "person-b"), "post": ("github-pr-review", "posted"),
        "t-point-2": ("github-review-threads", "point-2"), "t-none": ("github-review-threads", "none"),
        "c-point-2": ("github-pr-existing-comments", "point-2"), "c-all": ("github-pr-existing-comments", "all-raised"),
        "c-two": ("github-pr-second-reviewer", "two-reviewers")}
AZ_D = {**AZ, "viewer": ("azure-account-user", "person-b"), "post": ("azure-pr-thread-create", "posted"),
        "a-point-2": ("azure-pr-existing-comments", "point-2"), "a-body": ("azure-pr-existing-comments", "review-body"),
        "a-all": ("azure-pr-existing-comments", "all-raised")}
SCENARIOS = {"github": {"point-2": ["t-point-2", "c-point-2"], "body": ["t-none", "c-two"], "all": ["t-point-2", "c-all"]},
             "azure": {"point-2": ["a-point-2"], "body": ["a-body"], "all": ["a-all"]}}


class GitHubInside(ReviewCase):
    HOST = GH_D
    host_name = "github"

    def setUp(self):
        super().setUp()
        self.host_head = self.first
        self.findings = self.tmp / "findings.md"
        self.findings.write_text(FINDINGS, encoding="utf-8")

    def draft(self, scenario: str) -> tuple[dict, list]:
        return self.review(["open", *SCENARIOS[self.host_name][scenario]], "draft", "41", "findings-file",
                           str(self.findings))

    def test_existing_comment_on_point_2_skips_point_2_and_says_so(self):
        out, _ = self.draft("point-2")
        self.assertEqual(out["feedback_read"], "ok")
        self.assertEqual([row["n"] for row in out["skipped"]], [2])
        self.assertIn("Skipped point 2 (test: Add a test for the late file.): already raised by person", out["text"])
        self.assertIn("the same file and lines", out["text"])
        self.assertNotIn("late file", out["block"])
        self.assertIn("The timeout is not named.", out["block"])
        self.assertIn("Should the default stay at thirty seconds?", out["block"])
        self.assertIn("I agree with the points already raised here and do not repeat them.", out["block"])
        self.assertEqual(review_post.plain_problems(out["block"]), [])

    def test_review_body_counts_as_raised(self):
        out, _ = self.draft("body")
        self.assertEqual([row["n"] for row in out["skipped"]], [1])
        self.assertEqual(out["skipped"][0]["raised"]["why"], "the same point in plain words")
        self.assertIn("Skipped point 1 (bug: The timeout is not named.): already raised by person", out["text"])
        self.assertNotIn("timeout is not named", out["block"])
        # The point is skipped, not forgotten: the verdict still counts it.
        self.assertEqual(out["verdict"], "changes-needed")
        self.assertIn("Verdict: Changes needed", out["block"])

    def test_nothing_new_posts_nothing(self):
        out, _ = self.draft("all")
        self.assertIsNone(out["block"])
        self.assertEqual([row["n"] for row in out["skipped"]], [1, 2, 3])
        self.assertIn("Nothing new to post: every point was already raised.", out["text"])
        self.assertEqual(out["ending"], "Run next: nothing needed now.\n")
        # A block written without the dedup is refused at post: nothing reaches the host or the log.
        text, _ = review_post.block(review_post.parse_findings(FINDINGS), self.first,
                                    {"host": "github", "owner": "sample-org", "repo": "sample-repo"}
                                    if self.host_name == "github" else {})
        body = self.tmp / "review.md"
        body.write_text(text, encoding="utf-8")
        before = self.log_bytes()
        with self.assertRaises(EngineError) as caught:
            self.review(["open", *SCENARIOS[self.host_name]["all"], "viewer", "post"], "post", "41", "body-file",
                        str(body), "yes")
        self.assertIn("repeats 3 points already raised", caught.exception.message)
        self.assertIn("Nothing was posted", caught.exception.message)
        self.assertEqual(self.log_bytes(), before)
        self.assertEqual(self.of("review.posted"), [])

    def test_dedup_reads_are_read_only(self):
        before, files = self.log_bytes(), (tree(self.project), tree(self.code))
        out, hosts = self.draft("point-2")
        self.assertTrue(out["skipped"])
        self.assertTrue(hosts)
        # The pull request's state is read first (gh pr view, az repos pr show); every other call is a host read.
        reads = (*host_read.READ_ONLY, ("az", "repos", "pr", "show"))
        for named in hosts:
            self.assertTrue(any(tuple(named[:len(prefix)]) == prefix for prefix in reads), named)
            self.assertNotIn("POST", named)
            self.assertFalse(any("mutation" in part for part in named), named)
        self.assertEqual(self.log_bytes(), before)
        self.assertEqual((tree(self.project), tree(self.code)), files)
        for host, place in (("github", {"owner": "sample-org", "repo": "sample-repo"}),
                            ("azure", {"org": "sample-org", "project": "sample-project", "repo": "sample-repo"})):
            for cmd in host_read.commands("pr-feedback", host, place, {"pr": 41}).values():
                self.assertTrue(any(tuple(cmd[:len(prefix)]) == prefix for prefix in host_read.READ_ONLY), cmd)
        with self.assertRaises(EngineError):
            host_read.run_read_only(["gh", "pr", "comment", "41"], cwd=self.code, timeout=5)


class GitHubBeside(GitHubInside):
    beside = True


class AzureInside(GitHubInside):
    HOST = AZ_D
    host_name = "azure"


class AzureBeside(AzureInside):
    beside = True


class Matching(unittest.TestCase):
    def test_same_place_and_same_claim(self):
        rows = [{"kind": "thread", "author": "person-a", "file": "/src/a.py", "line": 10, "text": "Rename this.",
                 "where": "thread 1"}]
        hit, _ = review_post.raised({"text": "The loop drops a row.", "path": "src/a.py", "line": 11}, rows)
        self.assertEqual(hit["why"], "the same file and lines")
        hit, weak = review_post.raised({"text": "The loop drops a row.", "path": "src/a.py", "line": 30}, rows)
        self.assertIsNone(hit)
        self.assertEqual(weak["why"], "the same file")
        rows = [{"kind": "review", "author": "person-b", "file": None, "line": None, "where": None,
                 "text": "Looks fine overall.\nThe import drops the last row of the file."}]
        hit, _ = review_post.raised({"text": "The import drops the last row.", "path": None, "line": None}, rows)
        self.assertEqual(hit["why"], "the same point in plain words")
        hit, weak = review_post.raised({"text": "Retry the import twice.", "path": None, "line": None}, rows)
        self.assertIsNone(hit)

    def test_body_points_read_the_block(self):
        found = review_post.parse_findings(FINDINGS)
        text, _ = review_post.block(found, "c" * 40, {"host": "github", "owner": "sample-org", "repo": "sample-repo"},
                                    {"commits": ["abc1234 Fixup"]})
        points = review_post.body_points(text)
        self.assertEqual([(row["text"], row["path"], row["line"]) for row in points], [
            ("The timeout is not named.", "src/sample/module.py", 1),
            ("Add a test for the late file.", "tests/test_module.py", 1),
            ("Should the default stay at thirty seconds?", None, None)])


if __name__ == "__main__":
    unittest.main()
