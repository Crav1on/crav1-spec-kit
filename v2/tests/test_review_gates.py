"""Per-reviewer gates (2.0.0-alpha.39, decision 33), the security line and full-review.

One reviewer's review never clears another reviewer's changes-needed; the re-review base is your own latest review;
the security line is shown in chat and never posted; full-review stays an option word on re-review. Host calls are
answered from the hand-written fixtures, the second reviewer's among them; no test starts gh or az.
"""

from __future__ import annotations

import unittest

import support  # noqa: F401  puts v2/ on sys.path before crav1_2 imports
from crav1_2 import ids, review_post, ship_git, ship_pr
from crav1_2 import words as wt
from crav1_2.errors import EngineError
from crav1_2.ids import new_id
from crav1_2.repo import append_events, show_state
from test_review import AZ, BRANCH, GH, ReviewCase, commit_files
from ship_support import CODE, SLUG, git, write

GH_G = {**GH, "viewer": ("github-viewer", "person-b"), "viewer-a": ("github-viewer", "person-a"),
        "post": ("github-pr-review", "posted"), "t-none": ("github-review-threads", "none"),
        "second": ("github-pr-second-reviewer", "two-reviewers"), "c-none": ("github-pr-existing-comments", "none")}
AZ_G = {**AZ, "viewer": ("azure-account-user", "person-b"), "viewer-a": ("azure-account-user", "person-a"),
        "post": ("azure-pr-thread-create", "posted"), "a-none": ("azure-pr-existing-comments", "none")}
FEEDBACK = {"github": ["t-none", "c-none"], "azure": ["a-none"]}
FINDINGS = "bug: src/sample/module.py:1 The timeout is not named.\n"


class GitHubInside(ReviewCase):
    HOST = GH_G
    host_name = "github"

    def setUp(self):
        super().setUp()
        self.host_head = self.first
        self.pr_id = new_id("pr")
        append_events(self.project, [ship_git.event("pr.opened", {
            "pr": self.pr_id, "number": 41, "branch": self.branch_id, "into": "main",
            **({"repo": CODE} if self.beside else {})})])

    def login(self, who: str) -> str:
        return who if self.host_name == "github" else f"{who}@example.com"

    def posted(self, user: str, reviewer: str, verdict: str, head: str, kind: str = "review") -> None:
        """One review.posted written for ``user`` (the git name is the event's for) by host login ``reviewer``."""
        git(self.project, "config", "user.name", user)
        try:
            append_events(self.project, [ship_git.event("review.posted", {
                "pr": self.pr_id, "number": 41, "head": head, "reviewer": reviewer, "verdict": verdict, "kind": kind,
                **({"repo": CODE} if self.beside else {})})])
        finally:
            git(self.project, "config", "user.name", "tester")

    def fixup(self) -> str:
        write(self.code, {"src/sample/module.py": "TIMEOUT_SECONDS = 30\n"})
        sha = commit_files(self.code, "Fixup", "src/sample/module.py")
        git(self.code, "push", "-q", "origin", BRANCH)
        self.host_head = sha
        return sha

    def test_review_by_b_does_not_clear_a_changes_needed(self):
        pr = next(rec for rec in show_state(self.project)["prs"].values() if rec["pr"] == self.pr_id)
        self.posted("person A", self.login("person-a"), "changes-needed", self.first)
        self.posted("person B", self.login("person-b"), "approve", self.first)
        self.assertEqual([row["user"] for row in ship_pr.changes_needed(self.project, pr)], ["person A"])
        # Two logins on one machine (one git name): each keeps its own latest review.
        self.posted("tester", self.login("person-c"), "changes-needed", self.first)
        self.posted("tester", self.login("person-d"), "approve", self.first)
        self.assertEqual(sorted(row["reviewer"] for row in ship_pr.changes_needed(self.project, pr)),
                         [self.login("person-a"), self.login("person-c")])
        # Only the same reviewer's later review lifts it; a reply is never a review.
        with self.assertRaises(Exception):
            self.posted("person A", self.login("person-a"), "approve", self.first, kind="reply")
        self.posted("person A", self.login("person-a"), "approve", self.first)
        self.posted("tester", self.login("person-c"), "approve-with-comments", self.first)
        self.assertEqual(ship_pr.changes_needed(self.project, pr), [])

    def test_rereview_base_is_my_latest_review(self):
        me, other = self.login("person-b"), self.login("person-a")
        # Only another reviewer's review: a full review, never their head as your base.
        self.posted("person A", other, "changes-needed", self.first)
        out, _ = self.review(["open", "viewer"], "pick", "41")
        self.assertEqual(out["rereview"]["reason"], "another reviewer")
        # Yours, then a newer one by the other reviewer at a newer head: the base is still yours.
        self.posted("tester", me, "changes-needed", self.first)
        fixup = self.fixup()
        self.posted("person A", other, "approve", fixup, kind="re-review")
        out, _ = self.review(["open", "viewer"], "pick", "41")
        self.assertEqual(out["rereview"]["mode"], "re-review")
        self.assertEqual(out["rereview"]["since"], self.first)
        self.assertEqual([line.split()[0] for line in out["rereview"]["commits"]], [fixup[:7]])
        # The threads' request point is your own review too.
        out, _ = self.review(["open", "viewer", "threads", "checks", "checks"], "threads", "41", "since-last")
        self.assertIn(f"Since your last review at {self.first[:12]}", out["text"])
        # As the other reviewer (their own latest is the newest), the base is theirs.
        self.posted("person A", other, "approve", fixup)
        git(self.project, "config", "user.name", "person A")
        try:
            out, _ = self.review(["open", "viewer-a"], "pick", "41")
        finally:
            git(self.project, "config", "user.name", "tester")
        self.assertEqual(out["rereview"]["lines"], [f"Nothing new since your last review at {fixup[:12]}."])
        # The second reviewer's review body on the host is read, read-only, when the re-review is drafted.
        if self.host_name == "github":
            findings = self.tmp / "findings.md"
            findings.write_text(FINDINGS, encoding="utf-8")
            out, _ = self.review(["open", "viewer", "t-none", "second"], "draft", "41", "findings-file", str(findings),
                                 "kind", "re-review")
            self.assertIsNone(out["block"])
            self.assertIn("already raised by person-a", out["text"])

    def test_security_line_shown_not_posted(self):
        review = new_id("review")
        finding = new_id("finding")
        append_events(self.project, [
            ship_git.event("review.ran", {"review": review, "check": "security", "target": "spec", "ref": SLUG,
                                          "agent": "security-review-agent"}),
            ship_git.event("finding.recorded", {"finding": finding, "review": review, "severity": "major",
                                                "text": "The feed endpoint takes uploads with no size limit.",
                                                "state": "kept"})])
        handle = ids.handle(finding)
        findings = self.tmp / "findings.md"
        findings.write_text(FINDINGS, encoding="utf-8")
        out, _ = self.review(["open", *FEEDBACK[self.host_name]], "draft", "41", "findings-file", str(findings))
        self.assertIn(f"Security (shown here only, never posted): 1 open security finding: {handle}", out["text"])
        self.assertEqual(out["security"].count(handle), 1)
        self.assertNotIn(handle, out["block"])
        self.assertNotIn("Security", out["block"])
        self.assertEqual(review_post.plain_problems(out["block"]), [])
        body = self.tmp / "review.md"
        body.write_text(out["block"], encoding="utf-8")
        with self.subTest("the preview shows it apart from the text"):
            preview, _ = self.review(["open", *FEEDBACK[self.host_name], "viewer", "post"], "post", "41", "body-file",
                                     str(body))
            self.assertTrue(preview["text"].index("Security (shown") > preview["text"].index("Exactly this text"))
            self.assertEqual(preview["body"], out["block"])
        posted, hosts = self.review(["open", *FEEDBACK[self.host_name], "viewer", "post"], "post", "41", "body-file",
                                    str(body), "yes")
        self.assertTrue(posted["wrote"])
        writes = [named for named in hosts if named[:3] in (["gh", "pr", "review"], ["gh", "pr", "comment"])
                  or "POST" in named]
        self.assertEqual(len(writes), 1)
        self.assertFalse([part for part in writes[0] if handle in part or "Security" in part])
        # The security line itself is kit bookkeeping: the posted-text check refuses it.
        body.write_text(out["block"] + "\n" + out["security"] + "\n", encoding="utf-8")
        message = self.refused_review(["open", *FEEDBACK[self.host_name], "viewer", "post"], "post", "41",
                                      "body-file", str(body), "yes")
        self.assertIn("kit bookkeeping (the security line)", message)
        self.assertIn(f"kit handle {handle}", message)

    def test_full_review_option(self):
        row = wt.word("review-pr", "re-review")
        self.assertEqual(row.options, ("full-review",))
        self.assertIn("full-review", wt.command("review-pr", "re-review", "41", "full-review"))
        self.posted("tester", self.login("person-b"), "changes-needed", self.first)
        self.fixup()
        out, _ = self.review(["open", "viewer"], "pick", "41", "full")
        self.assertEqual(out["rereview"]["reason"], "full was given")
        self.assertEqual(out["rereview"]["mode"], "full")
        out, _ = self.review(["open", "viewer"], "pick", "41")
        self.assertEqual(out["rereview"]["mode"], "re-review")
        with self.assertRaises(EngineError):
            self.review(["open"], "pick", "41", "full-reviews")


class GitHubBeside(GitHubInside):
    beside = True


class AzureInside(GitHubInside):
    HOST = AZ_G
    host_name = "azure"


class AzureBeside(AzureInside):
    beside = True


if __name__ == "__main__":
    unittest.main()
