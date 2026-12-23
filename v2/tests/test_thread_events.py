"""Pull request threads and findings as events (2.0.0-alpha.39): thread.recorded, PR findings, nominations, pr-status.

Every host call is answered from the hand-written fixtures through ``host_replay.replay_many``. No test starts gh
or az, and nothing reaches a network. Both setups (kit inside the code repo, kit beside it) and both hosts.
"""

from __future__ import annotations

import unittest

import support  # noqa: F401  puts v2/ on sys.path before crav1_2 imports
from crav1_2 import ids
from crav1_2.critique import critique_word
from crav1_2.fold_types import thread_key
from crav1_2.ids import new_id
from crav1_2.repo import append_events, show_state
from test_review import AZ, BRANCH, GH, ReviewCase
from crav1_2 import ship_git
from ship_support import CODE, git

GH_E = {**GH, "viewer": ("github-viewer", "person-b"), "viewer-a": ("github-viewer", "person-a"),
        "by-a": ("github-pr-author", "by-person-a")}
AZ_E = {**AZ, "viewer": ("azure-account-user", "person-b"), "viewer-a": ("azure-account-user", "person-a"),
        "by-a": ("azure-pr-show", "active-by-person-a")}
FINDINGS = """bug: src/sample/module.py:1 The timeout is not named.
question: Should the default stay at thirty seconds?
"""
FIRST = {"github": "PRRT_sample0001", "azure": "101"}


class GitHubInside(ReviewCase):
    HOST = GH_E
    host_name = "github"

    def setUp(self):
        super().setUp()
        self.host_head = self.first
        self.pr_id = new_id("pr")
        append_events(self.project, [ship_git.event("pr.opened", {
            "pr": self.pr_id, "number": 41, "branch": self.branch_id, "into": "main",
            **({"repo": CODE} if self.beside else {})})])
        self.findings = self.tmp / "findings.md"
        self.findings.write_text(FINDINGS, encoding="utf-8")

    @property
    def me(self) -> str:
        return "person-b" if self.host_name == "github" else "person-b@example.com"

    def thread(self, *words: str) -> dict:
        out, _ = self.review(["open", "viewer", "threads"], "thread", "41", FIRST[self.host_name], *words)
        return out

    def test_latest_thread_record_wins(self):
        before = self.log_bytes()
        preview = self.thread()
        self.assertFalse(preview["wrote"])
        self.assertEqual(self.log_bytes(), before)
        first = self.thread("yes")
        self.assertEqual(first["status"], "waiting-on-author")
        second = self.thread("reply", "I will name the timeout in the next commit.", "yes")
        self.assertEqual(second["status"], "answered")
        state = show_state(self.project)
        rec = state["threads"][thread_key(self.pr_id, FIRST[self.host_name])]
        self.assertEqual((rec["status"], rec["records"]), ("answered", 2))
        self.assertEqual(rec["reply"], "I will name the timeout in the next commit.")
        out, _ = self.review(["open", "viewer", "threads", "checks", "checks"], "threads", "41", "as-reviewer")
        row = next(row for row in out["rows"] if str(row["id"]) == FIRST[self.host_name])
        self.assertEqual(row["state"], "answered")
        self.assertIn("States (set by script):", out["text"])
        # The status is set by script; a reply that is not plain is refused before anything is read or written.
        message = self.refused_review(["open", "viewer", "threads"], "thread", "41", FIRST[self.host_name], "reply",
                                      "Fixed in T1.", "yes")
        self.assertIn("task handle T1", message)
        self.assertIn("has no thread", self.refused_review(["open", "viewer", "threads"], "thread", "41", "nope"))

    def test_thread_reply_not_plain_refused(self):
        # 2.0.0-alpha.47 (rollup 3.8): every reply text the engine records passes the shared plain check first.
        from crav1_2 import names  # noqa: PLC0415

        before = self.log_bytes()
        for reply in ("Fixed in T1.", "The spec says so.", f"See {names.SPECS_DIR}/sample/plan.md.",
                      f"Run {names.command('build')} fix-item first."):
            for words in (("reply", reply), ("reply", reply, "yes")):
                with self.subTest(reply=reply, yes=words[-1] == "yes"):
                    message = self.refused_review(["open", "viewer", "threads"], "thread", "41",
                                                  FIRST[self.host_name], *words)
                    self.assertTrue(message.startswith("Refused:"), message)
        self.assertEqual(self.log_bytes(), before)
        self.assertEqual([event for event in self.events() if event["type"] == "thread.recorded"], [])

    def test_thread_carries_login_and_for(self):
        self.thread("yes")
        events = [event for event in self.events() if event["type"] == "thread.recorded"]
        self.assertEqual(len(events), 1)
        self.assertEqual(events[0]["data"]["login"], self.me)
        self.assertEqual(events[0]["for"], "tester")
        self.assertEqual(events[0]["data"]["pr"], self.pr_id)
        # No signed-in host user: refused, nothing written.
        message = self.refused_review(["open", "threads"], "thread", "41", FIRST[self.host_name], "yes")
        self.assertIn("no signed-in host user", message)
        self.assertTrue(all(event.get("for") for event in self.events()))

    def test_pr_finding_kind_pr(self):
        before = self.log_bytes()
        preview, _ = self.review(["open"], "findings", "41", "findings-file", str(self.findings))
        self.assertFalse(preview["wrote"])
        self.assertEqual(self.log_bytes(), before)
        out, _ = self.review(["open"], "findings", "41", "findings-file", str(self.findings), "yes")
        self.assertEqual(out["appended"], ["review.ran", "finding.recorded", "finding.recorded"])
        run = self.of("review.ran")[0]
        self.assertEqual((run["target"], run["ref"], run["agent"]), ("pr", "pull request 41", "review-pr"))
        found = self.of("finding.recorded")
        self.assertEqual({item["kind"] for item in found}, {"pr"})
        self.assertEqual([item["severity"] for item in found], ["major", "minor"])
        self.assertEqual(found[0]["where"], "src/sample/module.py:1")
        self.assertTrue(all(handle.startswith("FN-") for handle in out["handles"]))
        # Never repeated: the same findings again record nothing.
        again, _ = self.review(["open"], "findings", "41", "findings-file", str(self.findings), "yes")
        self.assertFalse(again["wrote"])
        self.assertEqual(again["again"], 2)
        # The alpha.33 strike and bring-back, on the FN handle; the kind stays pr.
        handle = out["handles"][0]
        struck = critique_word(self.project, ["strike", handle, "why", "Covered by the gateway", "yes"])
        self.assertTrue(struck["wrote"])
        self.assertEqual((self.of("finding.recorded")[-1]["state"], self.of("finding.recorded")[-1]["kind"]),
                         ("struck", "pr"))
        back = critique_word(self.project, ["bring-back", "pr41", handle, *self.where, "yes"])
        self.assertTrue(back["wrote"])
        self.assertEqual((self.of("finding.recorded")[-1]["state"], self.of("finding.recorded")[-1]["kind"]),
                         ("kept", "pr"))

    def test_answer_threads_nominates_fix(self):
        before = self.log_bytes()
        preview, _ = self.review(["open", "threads"], "nominate", "41")
        self.assertFalse(preview["wrote"])
        self.assertEqual(self.log_bytes(), before)
        out, _ = self.review(["open", "threads"], "nominate", "41", "yes")
        self.assertTrue(out["wrote"])
        nominated = self.of("nomination.recorded")
        self.assertTrue(nominated)
        self.assertEqual({item["kind"] for item in nominated}, {"thread"})
        self.assertEqual({item["slice"] for item in nominated}, {self.slice_id})
        self.assertTrue(any(item["ref"].endswith(f"thread {FIRST[self.host_name]}") for item in nominated))
        self.assertIn("fix-item", out["ending"])
        self.assertTrue(all(ids.handle(item["nomination"]).startswith("NM-") for item in nominated))
        again, _ = self.review(["open", "threads"], "nominate", "41", "yes")
        self.assertFalse(again["wrote"])
        self.assertEqual(len(self.of("nomination.recorded")), len(nominated))

    def test_pr_status_uses_signed_in_user(self):
        # The pull request is by person A. Signed in as person A: as-author, even with the head branch not here.
        git(self.code, "switch", "-q", "main")
        out, _ = self.review(["by-a", "viewer-a", "threads", "checks", "checks"], "threads", "41")
        self.assertEqual(out["mode"], "as-author")
        self.assertIn("is the pull request's author", out["text"])
        self.assertTrue(out["me"].startswith("person-a"))
        # Signed in as person B: as-reviewer, even with the head branch checked out.
        git(self.code, "switch", "-q", BRANCH)
        out, _ = self.review(["by-a", "viewer", "threads", "checks", "checks"], "threads", "41")
        self.assertEqual(out["mode"], "as-reviewer")
        self.assertIn(f"Signed in as {self.me}.", out["text"])
        self.assertTrue(all(row["state"] in ("open", "answered", "resolved", "waiting-on-author",
                                             "waiting-on-reviewer") for row in out["rows"]))


class GitHubBeside(GitHubInside):
    beside = True


class AzureInside(GitHubInside):
    HOST = AZ_E
    host_name = "azure"


class AzureBeside(AzureInside):
    beside = True


if __name__ == "__main__":
    unittest.main()
