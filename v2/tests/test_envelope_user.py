"""The event envelope names its user (2.0.0-alpha.26): ``for`` required on new lines, the host login, ``by_user``.

Every appended line carries a non-empty one-line ``for`` (git user.name). With no name the append is refused
before anything is written. Older lines with ``for`` null or left out still load. pr.* and claim.* events from a
host writer carry the signed-in login, replayed from ``host_fixtures/github-viewer.json``; no test starts gh.
"""

from __future__ import annotations

import os
import subprocess
import unittest
from unittest import mock

from support import remove, temp_dir, ulid_n

from build_support import SLUG, BuildCase, raw
from crav1_2.claims import claim_word, own_claim, taken_by
from crav1_2.errors import SchemaError
from crav1_2.events import load_jsonl
from crav1_2.fold import fold_events
from crav1_2.ids import new_id
from crav1_2.paths import PROJECT_DIR
from crav1_2.repo import append_events, by_user, init_repo, read_events
from crav1_2.schema import require_for
from host_replay import replay_many


def _git(root, *args):
    subprocess.run(["git", *args], cwd=root, check=True, capture_output=True, text=True)


class NoName(unittest.TestCase):
    def setUp(self):
        self.root = temp_dir()
        self.addCleanup(lambda: remove(self.root))
        _git(self.root, "init", "-q")
        init_repo(self.root)
        # No global name and no repo name for this test only.
        empty = self.root.parent / f"{self.root.name}-empty-gitconfig"
        empty.write_text("", encoding="utf-8")
        self.addCleanup(lambda: empty.unlink(missing_ok=True))
        patcher = mock.patch.dict(os.environ, {"GIT_CONFIG_GLOBAL": str(empty), "GIT_CONFIG_NOSYSTEM": "1"})
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_append_without_user_name_writes_nothing_and_names_the_fix(self):
        log = self.root / PROJECT_DIR / "events.jsonl"
        before = log.read_bytes()
        files = sorted(path.relative_to(self.root).as_posix() for path in self.root.rglob("*"))
        event = raw("todo.added", {"todo": new_id("todo"), "text": "Ask about the rows"})
        with self.assertRaises(SchemaError) as caught:
            append_events(self.root, [event])
        message = caught.exception.message
        self.assertTrue(message.startswith("Refused: git has no user.name here."), message)
        self.assertIn('git config user.name "Your Name"', message)
        self.assertIn("run again", message)
        self.assertEqual(log.read_bytes(), before)
        self.assertEqual(sorted(path.relative_to(self.root).as_posix() for path in self.root.rglob("*")), files)


class OldLines(unittest.TestCase):
    def test_old_line_without_for_still_loads(self):
        base = {"v": 1, "at": "2026-11-25T10:00:00Z", "by": "engine", "type": "todo.added"}
        lines = [{**base, "id": ulid_n(1), "data": {"todo": new_id("todo"), "text": "No for at all"}},
                 {**base, "id": ulid_n(2), "for": None, "data": {"todo": new_id("todo"), "text": "for is null"}}]
        import json  # noqa: PLC0415

        events = load_jsonl("".join(json.dumps(line) + "\n" for line in lines))
        self.assertEqual(len(events), 2)
        self.assertEqual(len(fold_events(events)["todos"]), 2)
        # The write-side check refuses the same lines as new ones.
        for line in (lines[0], lines[1], {**lines[0], "for": "  "}, {**lines[0], "for": "two\nlines"}):
            with self.subTest(line=line.get("for")), self.assertRaises(SchemaError):
                require_for(line)
        self.assertEqual(require_for({**lines[0], "for": "person A"})["for"], "person A")


class ByUser(unittest.TestCase):
    def test_by_user_filters_other_users(self):
        events = [{"id": ulid_n(1), "for": "person A", "type": "claim.taken", "data": {"claim": "c1", "owner": "person A"}},
                  {"id": ulid_n(2), "for": "person B", "type": "claim.taken", "data": {"claim": "c2", "owner": "person B"}},
                  {"id": ulid_n(3), "type": "claim.taken", "data": {"claim": "c3", "owner": "person A"}},
                  {"id": ulid_n(4), "for": None, "type": "todo.added", "data": {}},
                  {"id": ulid_n(5), "for": "person B", "type": "claim.taken", "data": {"claim": "c4", "owner": "person A"}}]
        self.assertEqual([event["id"] for event in by_user(events, "person A")], [ulid_n(1)])
        self.assertEqual([event["id"] for event in by_user(events, "person B")], [ulid_n(2), ulid_n(5)])
        self.assertEqual(by_user(events, None), [])
        self.assertEqual(by_user(events, ""), [])
        # The claims gate: a line person B wrote naming person A is not person A's; an old line counts by its owner.
        self.assertEqual(taken_by(events, "person A"), {"c1", "c3"})
        state = {"claims": {cid: {"claim": cid, "branch": "b", "owner": "person A", "until": "2999-01-01T00:00:00Z",
                                  "released": None, "at": "2026-11-25T10:00:00Z", "tasks": []} for cid in ("c4",)}}
        self.assertIsNone(own_claim(state, {"b"}, "person A", events=events))
        self.assertEqual(own_claim(state, {"b"}, "person A")["claim"], "c4")


class Flow(BuildCase):
    beside = False

    def test_every_suite_event_has_a_for(self):
        # A full scratch flow on top of the build setup (init, tasks, branch): claim, release, a todo, a tick.
        self.call(claim_word, "take", SLUG, "branch", self.branch, "yes")
        self.call(claim_word, "release", SLUG, "branch", self.branch, "yes")
        self.ok_in(self.project, "task-add", SLUG, "Later work", "yes")
        self.as_person("person B", [raw("task.ticked", {"task": self.task("T1"), "seen": "user"})])
        events = load_jsonl((self.project / PROJECT_DIR / "events.jsonl").read_text(encoding="utf-8"), strict=True)
        kinds = {event["type"] for event in events}
        self.assertTrue({"slice.created", "task.created", "branch.created", "claim.taken", "claim.released",
                         "task.ticked"} <= kinds, kinds)
        for event in events:
            with self.subTest(event=event["type"]):
                self.assertIsInstance(event.get("for"), str)
                self.assertTrue(event["for"].strip())
                self.assertNotIn("\n", event["for"])
        self.assertEqual({event["for"] for event in events}, {"tester", "person B"})
        state = fold_events(events)
        self.assertTrue(state["claims"])

    def test_pr_and_claim_events_carry_the_login_when_signed_in(self):
        pairs = [("github-viewer", "person-a")]
        with replay_many(pairs) as fake:
            self.call(claim_word, "take", SLUG, "branch", self.branch, "yes")
            self.call(claim_word, "release", SLUG, "branch", self.branch, "yes")
        self.assertTrue(any(named[:3] == ["gh", "api", "graphql"] for named in fake.hosts))
        self.assertEqual(self.of("claim.taken")[-1]["login"], "person-a")
        self.assertEqual(self.of("claim.released")[-1]["login"], "person-a")
        branch = self.of("branch.created")[0]["branch"]
        pr = new_id("pr")
        events = [raw("pr.opened", {"pr": pr, "number": 41, "branch": branch, "into": "main"}),
                  raw("pr.merged", {"pr": pr, "commit": "a" * 40, "on": "2026-12-21T10:00:00Z", "seen": "host"}),
                  raw("pr.closed", {"pr": new_id("pr"), "reason": "superseded"})]
        with replay_many([("github-viewer", "person-b")]):
            append_events(self.project, events, host_root=self.code)
        for kind in ("pr.opened", "pr.merged", "pr.closed"):
            with self.subTest(kind=kind):
                self.assertEqual(self.of(kind)[-1]["login"], "person-b")
        # Not signed in: the field is left out, and review.posted keeps its reviewer field as it is.
        # A GitHub remote with no viewer answer: the login read fails, as it does when gh is not signed in.
        with replay_many([("github-pr-view", "open-mergeable")]) as fake:
            append_events(self.project, [raw("claim.taken", {"claim": new_id("claim"), "branch": branch,
                                                              "tasks": [], "owner": "tester",
                                                              "until": "2999-01-01T00:00:00Z"})],
                          host_root=self.code)
        self.assertIn(["gh", "api", "graphql", "-f", "query=query { viewer { login } }"], fake.hosts)
        self.assertNotIn("login", self.of("claim.taken")[-1])
        # Without a host root no host is asked.
        append_events(self.project, [raw("pr.closed", {"pr": new_id("pr"), "reason": "not needed"})])
        self.assertNotIn("login", self.of("pr.closed")[-1])
        self.assertTrue(all(event.get("for") for event in read_events(self.project)))


if __name__ == "__main__":
    unittest.main()
