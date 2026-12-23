"""The review record, the draft, posting and re-review (2.0.0-alpha.24), in both setups and on both hosts.

Every host call is answered from the hand-written fixtures through ``host_replay.replay_many``; the one host write
(one review comment) is a fixture case too. No test starts gh or az, and nothing reaches a network.
"""

from __future__ import annotations

import json
import unittest
from unittest import mock

import support  # noqa: F401  puts v2/ on sys.path before crav1_2 imports
from crav1_2 import event_types, review_post, schema, ship_git
from crav1_2.errors import SchemaError
from crav1_2.events import load_jsonl
from crav1_2.ids import new_id
from crav1_2.paths import PROJECT_DIR
from crav1_2.repo import append_events, show_state
from crav1_2.schema import validate_event
from host_replay import replay_many
from test_review import AZ, BRANCH, GH, ReviewCase, commit_files
from ship_support import CODE, git, tree, write

GH_P = {**GH, "post": ("github-pr-review", "posted"), "viewer": ("github-viewer", "person-b"),
        "fail": ("github-pr-review", "not-signed-in"), "threads": ("github-review-threads", "one-unresolved")}
AZ_P = {**AZ, "viewer": ("azure-account-user", "person-b"), "signed-out": ("azure-account-user", "not-signed-in"), "post": ("azure-pr-thread-create", "posted"), "fail": ("azure-pr-thread-create", "failed")}
FINDINGS = """opening: I read the timeout change.
bug: src/sample/module.py:1 The timeout is not named.
test: tests/test_module.py:1 Add a test for the late file.
question: Should the default stay at thirty seconds?
"""


def event(kind: str, data: dict) -> dict:
    return ship_git.event(kind, data)


class Shapes(unittest.TestCase):
    def test_the_event_type_validates(self):
        data = {"pr": new_id("pr"), "number": 41, "head": "a" * 40, "reviewer": "person A",
                "verdict": "changes-needed", "kind": "re-review"}
        self.assertEqual(validate_event(event("review.posted", data))["data"]["verdict"], "changes-needed")
        for key, bad in (("verdict", "reject"), ("kind", "vote"), ("head", "not-a-sha")):
            with self.subTest(key=key), self.assertRaises(SchemaError):
                validate_event(event("review.posted", {**data, key: bad}))
        with self.assertRaises(SchemaError):
            validate_event(event("review.posted", {**data, "handover": "x"}))
        self.assertIn("review.posted", event_types.ENGINE_WORD_ONLY)

    def test_verdict_mapping_and_layout(self):
        found = review_post.parse_findings(FINDINGS)
        text, verdict = review_post.block(found, "c" * 40, {"host": "github", "owner": "sample-org",
                                                             "repo": "sample-repo"})
        self.assertEqual(verdict, "changes-needed")
        self.assertIn("Verdict: Changes needed", text)
        self.assertIn("Bugs\n- The timeout is not named.\n  https://github.com/sample-org/sample-repo/blob/"
                      + "c" * 40 + "/src/sample/module.py#L1", text)
        self.assertIn("Tests to add", text)
        self.assertIn("Questions\n- Should the default stay at thirty seconds?\n  the whole change", text)
        self.assertTrue(text.startswith("I read the timeout change."))
        self.assertNotIn("|", text)
        for word in ("crav1", "kit", "lane"):
            self.assertNotIn(word, text.lower())
        only = review_post.parse_findings("test: Add one.\n")
        self.assertEqual(review_post.verdict_of(only["items"]), "approve-with-comments")
        empty = review_post.parse_findings("")
        text, verdict = review_post.block(empty, "c" * 40, {})
        self.assertEqual(verdict, "approve")
        self.assertIn("Verdict: Approve\n\nI have nothing to add.", text)
        az = review_post.link({"host": "azure", "org": "sample-org", "project": "sample-project",
                               "repo": "sample-repo"}, "c" * 40, "/src/a.py", 3)
        self.assertTrue(az.endswith("?path=/src/a.py&version=GC" + "c" * 40 + "&line=3"))
        rereview, _ = review_post.block(empty, "c" * 40, {}, {"commits": ["abc1234 Fixup"]})
        self.assertTrue(rereview.startswith("Re-review at cccccccccccc\n\nSince last time:\n- abc1234 Fixup"))

    def test_findings_refusals(self):
        with self.assertRaises(Exception):
            review_post.parse_findings("praise: lovely\n")
        with self.assertRaises(Exception):
            review_post.parse_findings("bug: x\n" * 121)

    def test_compare(self):
        counts = review_post.compare("a\nb\nc\n", "a\nB\nc\nd\n")
        self.assertEqual(counts, {"as drafted": 2, "changed": 1, "not in posted": 0, "added": 1})


class GitHubInside(ReviewCase):
    HOST = GH_P

    def setUp(self):
        super().setUp()
        self.findings = self.tmp / "findings.md"
        self.findings.write_text(FINDINGS, encoding="utf-8")
        self.body = self.tmp / "review.md"
        self.body.write_text("I read the change at a1b2c3d4e5f6.\n\nVerdict: Changes needed\n\nBugs\n"
                             "- The timeout is not named.\n  src/sample/module.py:1\n", encoding="utf-8")
        # The host's head is the head on disk (2.0.0-alpha.39): a host head that is not here is a moved head.
        self.host_head = self.first

    def record(self, head: str, reviewer: str = "tester", verdict: str = "changes-needed") -> None:
        state = show_state(self.project)
        data = {"pr": review_post._pr_id(state, 41, CODE if self.beside else None), "number": 41, "head": head,
                "reviewer": reviewer, "verdict": verdict, "kind": "review", **({"repo": CODE} if self.beside else {})}
        append_events(self.project, [event("review.posted", data)])

    def fixup(self, files=("src/sample/module.py",)) -> str:
        write(self.code, {path: f"# fixup {path}\n" for path in files})
        sha = commit_files(self.code, "Fixup", *files)
        git(self.code, "push", "-q", "origin", BRANCH)
        self.host_head = sha
        return sha

    def posted(self) -> list[dict]:
        return self.of("review.posted")

    def test_draft_and_record_are_read_only(self):
        before, files = self.log_bytes(), (tree(self.project), tree(self.code))
        out, _ = self.review(["open"], "draft", "41", "findings-file", str(self.findings))
        self.assertEqual(out["verdict"], "changes-needed")
        self.assertIn("Verdict: Changes needed", out["block"])
        out, _ = self.review([], "record", "41")
        self.assertEqual(out["reviews"], [])
        self.assertEqual(self.log_bytes(), before)
        self.assertEqual((tree(self.project), tree(self.code)), files)
        inside = self.code / "findings.md"
        inside.write_text(FINDINGS, encoding="utf-8")
        self.assertIn("never committed", self.refused_review(["open"], "draft", "41", "findings-file", str(inside)))

    def test_post_preview_writes_nothing_and_posts_nothing(self):
        before = self.log_bytes()
        out, hosts = self.review(["open", "viewer", "post"], "post", "41", "body-file", str(self.body))
        self.assertFalse(out["wrote"])
        self.assertEqual(out["verdict"], "changes-needed")
        self.assertIn("The timeout is not named.", out["text"])
        self.assertIn("Posted nothing.", out["text"])
        self.assertFalse([named for named in hosts if named[:3] in (["gh", "pr", "review"], ["gh", "pr", "comment"])
                          or "POST" in named])
        self.assertEqual(self.log_bytes(), before)

    def test_post_with_yes_posts_once_and_records_it(self):
        out, hosts = self.review(["open", "viewer", "post"], "post", "41", "body-file", str(self.body), "yes")
        writes = [named for named in hosts if named[:3] in (["gh", "pr", "review"], ["gh", "pr", "comment"])
                  or "POST" in named]
        self.assertEqual(len(writes), 1)
        self.assertNotIn("reject", " ".join(writes[0]).lower())
        posted = self.posted()
        self.assertEqual(len(posted), 1)
        self.assertEqual((posted[0]["number"], posted[0]["verdict"], posted[0]["kind"]),
                         (41, "changes-needed", "review"))
        self.assertEqual(posted[0]["head"], self.first)
        self.assertEqual(posted[0].get("repo"), CODE if self.beside else None)
        if self.HOST is GH_P:
            self.assertEqual(posted[0]["reviewer"], "person-b")
            self.assertIn("--request-changes", writes[0])
            self.assertIsNone(out["compared"])
        else:
            self.assertEqual(posted[0]["reviewer"], self.reviewer_login())
            self.assertEqual(out["compared"]["as drafted"] > 0, True)
            self.assertEqual(out["compared"]["changed"], 1)
            self.assertIn("vote is not set here", out["text"])
        state = show_state(self.project)
        folded = [item for rec in state["prs"].values() for item in rec.get("reviews") or []]
        self.assertEqual(len(folded), 1)
        out, _ = self.review([], "record", "41")
        self.assertEqual(len(out["reviews"]), 1)
        self.assertIn("review by", out["text"])

    def test_a_failed_post_appends_nothing(self):
        message = self.refused_review(["open", "viewer", "fail"], "post", "41", "body-file", str(self.body), "yes")
        self.assertTrue("not signed in" in message or "did not take the review" in message, message)
        self.assertEqual(self.posted(), [])

    def test_review_posted_records_a_hand_post(self):
        before = self.log_bytes()
        out, hosts = self.review(["open", "viewer"], "posted", "41", "verdict", "approve", "kind", "re-review")
        self.assertFalse(out["wrote"])
        self.assertEqual(self.log_bytes(), before)
        out, hosts = self.review(["open", "viewer"], "posted", "41", "verdict", "approve", "kind", "re-review", "yes")
        self.assertFalse([named for named in hosts if "review" in named or "comment" in named or "POST" in named])
        self.assertEqual([(item["verdict"], item["kind"]) for item in self.posted()], [("approve", "re-review")])
        self.assertIn("verdict", self.refused_review(["open"], "posted", "41", "yes"))
        # 2.0.0-alpha.39: a thread reply is not a review.
        self.assertIn("not a review", self.refused_review(["open"], "posted", "41", "verdict", "approve", "kind",
                                                          "reply", "yes"))

    def test_review_posted_refused_without_login(self):
        # 2.0.0-alpha.47 (rollup 3.6): a review names the signed-in login, as a thread record does. With none, the post
        # and the record are refused with the sign-in line; nothing is posted or recorded, and no name is made up.
        out = ["open", *(["signed-out"] if "signed-out" in self.HOST else [])]
        before = self.log_bytes()
        for words in (("posted", "41", "verdict", "approve", "kind", "review"),
                      ("posted", "41", "verdict", "approve", "kind", "review", "yes"),
                      ("post", "41", "body-file", str(self.body)),
                      ("post", "41", "body-file", str(self.body), "yes")):
            with self.subTest(words=words[:1] + words[-1:]):
                with replay_many(self.pairs(*out, "post")) as fake:
                    with self.assertRaises(Exception) as caught:
                        from crav1_2 import review as rv  # noqa: PLC0415
                        rv.review_word(self.project, [*words, *self.where])
                message = caught.exception.message
                self.assertTrue(message.startswith("Refused: no signed-in host user was read"), message)
                self.assertIn("Sign the host CLI in (gh auth login, or az login)", message)
                self.assertFalse([named for named in fake.hosts if named[:3] in (["gh", "pr", "review"],
                                                                                 ["gh", "pr", "comment"])
                                  or "POST" in named])
        self.assertEqual(self.log_bytes(), before)
        self.assertEqual(self.posted(), [])
        self.assertNotIn(b"unknown", self.log_bytes())

    def test_reply_is_not_counted_as_review(self):
        """A reply is refused as a review.posted kind, and every reader counts only review and re-review."""
        data = {"pr": new_id("pr"), "number": 41, "head": "a" * 40, "reviewer": "person-b",
                "verdict": "approve", "kind": "reply"}
        with self.assertRaises(SchemaError):
            validate_event(event("review.posted", data))
        self.assertNotIn("reply", event_types.REVIEW_KINDS)
        self.record(self.first, reviewer=self.reviewer_login(), verdict="changes-needed")
        before = self.log_bytes()
        self.refused_review(["open", "viewer"], "posted", "41", "verdict", "approve", "kind", "reply", "yes")
        self.assertEqual(self.log_bytes(), before)
        # A reply item in a folded state (as an older log could hold) is not a review to any reader.
        state = show_state(self.project)
        rec = next(iter(state["prs"].values()))
        rec["reviews"].append({**rec["reviews"][0], "kind": "reply", "verdict": "approve", "at": "9999"})
        self.assertEqual([item["kind"] for item in review_post.reviews(state, 41, CODE if self.beside else None)],
                         ["review"])
        from crav1_2 import ship_pr  # noqa: PLC0415
        self.assertEqual([item["user"] for item in ship_pr.changes_needed(self.project, rec)], ["tester"])

    def test_reply_leaves_rereview_incremental(self):
        self.record(self.first, reviewer=self.reviewer_login())
        fixup = self.fixup()
        self.refused_review(["open", "viewer"], "posted", "41", "verdict", "approve", "kind", "reply", "yes")
        out, _ = self.review(["open", "viewer"], "pick", "41")
        self.assertEqual(out["rereview"]["mode"], "re-review")
        self.assertEqual(out["rereview"]["since"], self.first)
        self.assertEqual([line.split()[0] for line in out["rereview"]["commits"]], [fixup[:7]])

    def test_recorded_head_equals_head_read(self):
        from crav1_2 import review as rv  # noqa: PLC0415
        out, _ = self.review(["open", "viewer", "post"], "post", "41", "body-file", str(self.body), "yes")
        self.assertTrue(out["wrote"])
        disk = git(self.code, "rev-parse", f"refs/remotes/origin/{BRANCH}").strip()
        self.assertEqual(self.posted()[-1]["head"], disk)
        with replay_many(self.pairs("open")):
            ctx = rv.open_pr(self.project, 41, CODE if self.beside else None)
            self.assertEqual(rv.refs(ctx)["head_sha"], disk)
        draft, _ = self.review(["open"], "draft", "41", "findings-file", str(self.findings))
        self.assertEqual(draft["head"], disk)
        self.assertIn(f"head {disk[:12]}", draft["ending"])
        self.review(["open", "viewer"], "posted", "41", "verdict", "approve", "head", disk[:12], "yes")
        self.assertEqual(self.posted()[-1]["head"], disk)

    def test_moved_head_refused(self):
        # The host's head is not on disk: it moved since the read.
        self.host_head = "a1b2c3d4e5f60718293a4b5c6d7e8f9012345678"
        before = self.log_bytes()
        with replay_many(self.pairs("open", "viewer", "post")) as fake:
            with self.assertRaises(Exception) as caught:
                from crav1_2 import review as rv  # noqa: PLC0415
                rv.review_word(self.project, ["post", "41", "body-file", str(self.body), *self.where, "yes"])
        message = caught.exception.message
        self.assertTrue(message.startswith("Refused: the head moved since the read"), message)
        self.assertEqual(len(message.splitlines()), 1)
        self.assertIn("re-review 41", message)
        self.assertFalse([named for named in fake.hosts if named[:3] in (["gh", "pr", "review"],
                                                                         ["gh", "pr", "comment"]) or "POST" in named])
        self.assertEqual(self.log_bytes(), before)
        # The head the draft printed is not the head on disk now: refused the same way.
        self.host_head = self.first
        old = self.first
        self.fixup()
        message = self.refused_review(["open", "viewer", "post"], "post", "41", "body-file", str(self.body), "head",
                                      old[:12], "yes")
        self.assertIn("moved since the read", message)
        self.assertIn("re-review", self.refused_review(["open"], "posted", "41", "verdict", "approve", "head",
                                                       old[:12], "yes"))

    def reviewer_login(self) -> str:
        """The signed-in login the viewer fixture reads (2.0.0-alpha.47: a review always names it)."""
        return {("github-viewer", "person-b"): "person-b", ("github-viewer", "person-a"): "person-a",
                ("azure-account-user", "person-b"): "person-b@example.com"}[self.HOST["viewer"]]

    def test_the_rereview_plan(self):
        out, _ = self.review(["open", "viewer"], "pick", "41")
        self.assertEqual(out["rereview"]["reason"], "no recorded review")
        self.record(self.first, reviewer=self.reviewer_login())
        fixup = self.fixup()
        # The kit's own record commit (the events log) is never part of the change under review.
        write(self.code, {f"{PROJECT_DIR}/record-sample.txt": "a kit record line\n"})
        commit_files(self.code, "record kit commit", f"{PROJECT_DIR}/record-sample.txt")
        git(self.code, "push", "-q", "origin", BRANCH)
        out, _ = self.review(["open", "viewer"], "pick", "41")
        plan = out["rereview"]
        self.assertEqual(plan["mode"], "re-review")
        self.assertEqual(plan["files"], ["src/sample/module.py"])
        self.assertEqual([line.split()[0] for line in plan["commits"]], [fixup[:7]])
        self.assertIn("Re-review reads only these.", out["text"])
        self.assertIn("review-pr re-review 41", out["ending"])
        out, _ = self.review(["open", "viewer"], "pick", "41", "full")
        self.assertEqual(out["rereview"]["reason"], "full was given")
        self.fixup(("tests/test_module.py", "notes.txt"))
        out, _ = self.review(["open", "viewer"], "pick", "41")
        self.assertEqual(out["rereview"]["reason"], "half the files or more changed")

    def test_another_reviewer_and_a_head_that_is_not_an_ancestor(self):
        self.record(self.first, reviewer="person A")
        out, _ = self.review(["open", "viewer"], "pick", "41")
        self.assertEqual(out["rereview"]["reason"], "another reviewer")
        self.assertIn("Earlier review by another reviewer on", out["text"])
        git(self.code, "switch", "-q", "-c", "elsewhere", "main")
        write(self.code, {"other.txt": "x\n"})
        stray = commit_files(self.code, "Elsewhere", "other.txt")
        git(self.code, "switch", "-q", BRANCH)
        self.record(stray, reviewer=self.reviewer_login())
        out, _ = self.review(["open", "viewer"], "pick", "41")
        self.assertEqual(out["rereview"]["reason"], "the recorded head is not an ancestor")

    def test_threads_since_last(self):
        self.record(self.first)
        out, _ = self.review(["open", "threads", "checks", "checks"], "threads", "41", "since-last")
        self.assertIn("Nothing new since your last review.", out["text"])
        self.fixup()
        out, _ = self.review(["open", "threads", "checks", "checks"], "threads", "41", "since-last")
        self.assertIn("Since your last review at", out["text"])

    def test_an_alpha23_engine_reads_the_log(self):
        """The alpha.23 table has no review.posted: the reader skips the type with one warning, reads the rest."""
        self.record(self.first)
        old_types = {key: value for key, value in event_types.TYPES.items() if key != "review.posted"}
        old_keys = {key: value for key, value in schema.DATA_KEYS.items() if key != "review.posted"}
        schema.reset_skipped()
        self.addCleanup(schema.reset_skipped)
        text = (self.project / PROJECT_DIR / "events.jsonl").read_text(encoding="utf-8")
        with mock.patch.dict(event_types.TYPES, old_types, clear=True), \
                mock.patch.dict(schema.DATA_KEYS, old_keys, clear=True):
            events = load_jsonl(text)
            self.assertNotIn("review.posted", [item["type"] for item in events])
            self.assertIn("review.posted", schema.skipped_warning())
            self.assertIn("task.created", [item["type"] for item in events])
        self.assertTrue(json.loads(json.dumps(events)))


class GitHubBeside(GitHubInside):
    beside = True


class GitHubOwn(GitHubInside):
    HOST = {**GH_P, "open": ("github-pr-author", "by-person-a"), "viewer": ("github-viewer", "person-a"),
            "post": ("github-pr-comment", "posted")}

    def test_post_with_yes_posts_once_and_records_it(self):
        out, hosts = self.review(["open", "viewer", "post"], "post", "41", "body-file", str(self.body), "yes")
        self.assertTrue(out["own"])
        self.assertEqual(out["vote"], "comment-only")
        self.assertIn("your own pull request", out["text"])
        self.assertEqual([named[:3] for named in hosts if named[:3] == ["gh", "pr", "comment"]],
                         [["gh", "pr", "comment"]])
        self.assertEqual(len(self.posted()), 1)


class AzureInside(GitHubInside):
    HOST = AZ_P


class AzureBeside(AzureInside):
    beside = True


if __name__ == "__main__":
    unittest.main()
