"""2.0.0-alpha.34: the walk runner. ``flow next`` names the next part and its packet for one fresh worker, writes
nothing, and the runner records each part with ``part-start`` and ``part-finish ... handover``.

The project is a git repo whose ``user.name`` is switched to write as person A or person B, so every part event
carries its ``for`` and resume reads only the caller's own (``repo.by_user``). All names are samples.
"""

from __future__ import annotations

import unittest

from support import SPECS, remove, snapshot, ulid_n
from crav1_2 import names as kit_names  # noqa: E402

import flow_fixtures as fx
from crav1_2.errors import SchemaError
from crav1_2.fold import fold_events, part_key
from crav1_2.ids import new_id
from crav1_2.parts import part_finish, part_reopen, part_start, read_handover
from crav1_2.repo import append_events, read_events
from crav1_2.schema import PART_HANDOVER_MAX, validate_event
from crav1_2.walk_runner import flow_next
from ship_support import git

FLOW = "tighten-and-plan"
A, B = "person A", "person B"


class WalkCase(unittest.TestCase):
    def setUp(self):
        self.project = fx.make_project(fx.FRESH)
        self.addCleanup(remove, self.project)
        self.slug = fx.FRESH["slug"]
        git(self.project, "init", "-q")
        git(self.project, "config", "user.email", "person-a@example.com")
        self.as_user(A)

    def as_user(self, name: str) -> None:
        git(self.project, "config", "user.name", name)

    def next(self, user: str = A) -> dict:
        return flow_next(self.project, FLOW, self.slug, user)

    def run_part(self, part: str, handover: str | None = None) -> None:
        part_start(self.project, FLOW, self.slug, part)
        part_finish(self.project, FLOW, self.slug, part, handover)

    def review(self, check: str, finding: dict | None = None) -> None:
        review = new_id("review")
        events = [{"v": 1, "id": ulid_n(9000 + len(read_events(self.project))), "at": "2099-01-01T10:00:00Z",
                   "by": "engine", "type": "review.ran",
                   "data": {"review": review, "check": check, "target": "spec", "ref": self.slug,
                            "agent": f"{check}-reviewer"}}]
        if finding:
            events.append({"v": 1, "id": ulid_n(9500 + len(read_events(self.project))), "at": "2099-01-01T10:01:00Z",
                           "by": "engine", "type": "finding.recorded",
                           "data": {"finding": new_id("finding"), "review": review, "severity": "major",
                                    "state": "kept", **finding}})
        append_events(self.project, events)


class Runner(WalkCase):
    def test_walk_runs_parts_in_order_one_worker_each(self):
        seen = []
        for number, part in enumerate(fx.ORDER, 1):
            before = snapshot(self.project)
            out = self.next()
            self.assertEqual(snapshot(self.project), before, "flow next writes nothing")
            self.assertFalse(out["wrote"])
            packet = out["next"]
            self.assertEqual(packet["part"], part)
            self.assertEqual(packet["start"], f"part-start {FLOW} {self.slug} {part}")
            self.assertTrue(packet["finish"].endswith("handover-file <path>"))
            previous = packet["previous_handover"]
            self.assertEqual(previous["text"] if previous else None, seen[-1] if seen else None)
            self.assertEqual(out["text"].count("Run next:"), 1)
            self.assertNotRegex(out["text"], r"(?m)^Next:")
            handover = f"done: part {number}\nleft: none"
            self.run_part(part, handover)
            seen.append(handover)
        done = self.next()
        self.assertIsNone(done["next"])
        self.assertIn("ready-check", done["run_next"])
        kinds = [event["type"] for event in read_events(self.project)]
        self.assertEqual(kinds.count("part.started"), len(fx.ORDER), "one start, so one fresh worker, per part")
        self.assertEqual(kinds.count("part.finished"), len(fx.ORDER))

    def test_edit_reruns_only_touched_parts(self):
        for part in fx.ORDER:
            self.run_part(part)
        self.assertIsNone(self.next()["next"])
        fx.edit(self.project, self.slug, "spec.md", "under 20 MB", "under 10 MB")
        out = self.next()
        self.assertEqual(out["rerun"], ["tighten-constraints", "code-check", "plan-approach", "cut-tasks", "review-plan"])
        self.assertEqual(out["next"]["part"], "tighten-constraints")
        self.assertIn("Constraints (spec:constraints), which changed since it finished", out["next"]["reason"])
        self.assertEqual(out["skipped"], ["tighten", "tighten-scope", "tighten-checks", "patch-catalog",
                                          "settle-questions"])
        self.assertIn("Untouched, not rerun: tighten, tighten-scope", out["text"])

    def test_handover_stored_on_part_finished(self):
        secret = "ghp_" + "a1B2c3D4e5F6g7H8i9J0k1L2m3N4o5P6q7R8"
        path = self.project / "handover.md"
        path.write_text(f"done: tightened the goals\nwatch: the token {secret} was in a log\nleft: none\n",
                        encoding="utf-8")
        text = read_handover(str(path))
        self.assertNotIn(secret, text)
        self.run_part("tighten", text)
        finished = [event for event in read_events(self.project) if event["type"] == "part.finished"][-1]
        self.assertEqual(finished["data"]["handover"], text)
        rec = fold_events(read_events(self.project))["parts"][part_key(FLOW, self.slug, "tighten")]
        self.assertEqual(rec["handover"], text)
        self.assertEqual(self.next()["next"]["previous_handover"]["text"], text)
        base = {"v": 1, "id": ulid_n(1), "at": "2026-12-01T10:00:00Z", "by": "engine", "for": A,
                "type": "part.finished",
                "data": {"flow": FLOW, "spec": self.slug, "part": "tighten", "inputs": {},
                         "outputs": {"spec:users-and-journeys": "absent"}}}
        for bad, needle in (("x" * (PART_HANDOVER_MAX + 1), "at most"), (f"key {secret}", "holds a secret"),
                            ("  ", "non-empty")):
            with self.subTest(needle=needle), self.assertRaises(SchemaError) as caught:
                validate_event({**base, "data": {**base["data"], "handover": bad}})
            self.assertIn(needle, caught.exception.message)
        validate_event(base)  # the handover stays optional

    def test_carte_blanche_once_at_new_spec_walk(self):
        first = self.next()
        self.assertEqual([gate["check"] for gate in first["gates"]],
                         ["check-architecture", "check-security", "carte-blanche"])
        self.assertEqual([gate["runs"] for gate in first["gates"]], [True, False, True])
        self.assertIn(f"`{kit_names.COMMAND_PREFIX}review check-architecture {self.slug}`", first["run_next"])
        self.review("architecture")
        self.review("carte-blanche")
        self.assertEqual([gate["check"] for gate in self.next()["gates"]], ["check-security"])
        self.run_part("tighten")
        self.assertEqual(self.next()["gates"], [], "the gates are the first card's only")
        # Person B starts their own walk on a spec that is no longer new: no carte-blanche, security offered once.
        self.as_user(B)
        theirs = self.next(B)
        self.assertEqual([gate["check"] for gate in theirs["gates"]], ["check-security"])

    def test_kept_architecture_finding_reopens_part(self):
        for part in fx.ORDER:
            self.run_part(part)
        self.review("architecture", {"text": "The tasks skip the retry path.", "where": "cut-tasks"})
        out = self.next()
        self.assertEqual(out["next"]["part"], "cut-tasks")
        self.assertIn("a kept architecture finding names it", out["next"]["reason"])
        command = out["next"]["reopen"].split()
        self.assertEqual(command[:4], ["part-reopen", FLOW, self.slug, "cut-tasks"])
        part_reopen(self.project, FLOW, self.slug, command[3:])
        reopened = [event for event in read_events(self.project) if event["type"] == "part.reopened"][-1]
        self.assertEqual(reopened["data"]["finding"], {"part": "cut-tasks", "what": "tasks:all"})
        self.assertEqual(self.next()["next"]["part"], "cut-tasks")
        self.run_part("cut-tasks")
        self.assertIsNone(self.next()["next"], "the part finished after the finding")

    def test_other_users_part_finished_does_not_skip_mine(self):
        self.as_user(B)
        self.run_part("tighten")
        self.assertEqual(self.next(B)["next"]["part"], "tighten-scope")
        self.as_user(A)
        mine = self.next(A)
        self.assertEqual(mine["next"]["part"], "tighten")
        self.assertEqual(mine["next"]["reason"], "it has not finished on this spec yet")
        self.assertIsNone(mine["next"]["previous_handover"])
        self.assertTrue((self.project / SPECS / self.slug / "spec.md").is_file())


if __name__ == "__main__":
    unittest.main()
