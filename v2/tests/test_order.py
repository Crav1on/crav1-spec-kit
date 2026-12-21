"""True order: the after chain first, (UTC time, id) only between events that did not see each other."""

from __future__ import annotations

import json
import shutil
import subprocess
import unittest

import support  # noqa: F401  puts v2/ on sys.path before crav1_2 imports
from crav1_2.events import load_jsonl
from crav1_2.fold import fold_events
from crav1_2.order import tip, true_order
from crav1_2.paths import GITATTRIBUTES, PROJECT_DIR
from crav1_2.repo import append_events, init_repo, read_events
from crav1_2.schema import validate_event

from support import fact_event, note_event, temp_dir, ulid_n


def _note(n: int, at: str, after: str | None = None) -> dict:
    event = validate_event(note_event(n, note=f"2026-11-25-feed-intake-{n:04d}", title=f"Feed intake {n}"))
    event["at"] = at
    if after:
        event["after"] = after
    return event


def _ids(events: list[dict]) -> list[str]:
    return [event["id"] for event in events]


def _git(root, *args):
    return subprocess.run(["git", *args], cwd=root, capture_output=True, text=True,
                          env={"GIT_AUTHOR_NAME": "person A", "GIT_AUTHOR_EMAIL": "a@example.com",
                               "GIT_COMMITTER_NAME": "person A", "GIT_COMMITTER_EMAIL": "a@example.com",
                               "PATH": __import__("os").environ["PATH"], "HOME": str(root)})


class Chain(unittest.TestCase):
    def test_chain_beats_a_wrong_clock(self):
        first = _note(1, "2026-12-09T10:00:00Z")
        # Written later on a machine whose clock is an hour behind.
        second = _note(2, "2026-12-09T09:00:00Z", after=first["id"])
        self.assertEqual(_ids(true_order([second, first])), [first["id"], second["id"]])

    def test_no_after_falls_back_to_time_then_id(self):
        a = _note(3, "2026-12-09T10:00:00+01:00")  # 09:00 UTC
        b = _note(1, "2026-12-09T09:30:00Z")
        c = _note(2, "2026-12-09T09:30:00Z")
        self.assertEqual(_ids(true_order([c, b, a])), [a["id"], b["id"], c["id"]])

    def test_two_branches_fold_the_same_in_either_line_order(self):
        base = _note(1, "2026-12-09T08:00:00Z")
        left = [_note(2, "2026-12-09T09:10:00Z", after=base["id"])]
        left.append(_note(3, "2026-12-09T09:20:00Z", after=left[0]["id"]))
        right = [_note(4, "2026-12-09T09:15:00Z", after=base["id"])]
        one = fold_events([base, *left, *right])
        two = fold_events([base, *right, *left])
        self.assertEqual(json.dumps(one, sort_keys=True), json.dumps(two, sort_keys=True))
        order = _ids(true_order([base, *right, *left]))
        self.assertEqual(order[0], base["id"])
        self.assertLess(order.index(left[0]["id"]), order.index(left[1]["id"]))

    def test_a_hand_made_loop_still_orders(self):
        a = _note(1, "2026-12-09T08:00:00Z", after=ulid_n(2))
        b = _note(2, "2026-12-09T09:00:00Z", after=ulid_n(1))
        self.assertEqual(_ids(true_order([b, a])), [a["id"], b["id"]])

    def test_unknown_after_counts_as_none_and_tip(self):
        a = _note(1, "2026-12-09T08:00:00Z", after=ulid_n(40))
        b = _note(2, "2026-12-09T07:00:00Z")
        self.assertEqual(_ids(true_order([a, b])), [b["id"], a["id"]])
        self.assertEqual(tip([a, b]), a["id"])
        self.assertIsNone(tip([]))


class Appends(unittest.TestCase):
    def setUp(self):
        self.root = temp_dir()
        self.addCleanup(lambda: shutil.rmtree(self.root, ignore_errors=True))
        init_repo(self.root)

    def test_each_append_names_the_last_event_seen(self):
        append_events(self.root, [note_event(1), fact_event(2)])
        events = read_events(self.root)
        self.assertIsNone(events[0]["after"])
        self.assertEqual(events[1]["after"], events[0]["id"])

    def test_init_keeps_the_union_merge_rule(self):
        self.assertEqual(GITATTRIBUTES, b"events.jsonl merge=union\ntodos.jsonl merge=union\n")
        self.assertEqual((self.root / PROJECT_DIR /".gitattributes").read_bytes(), GITATTRIBUTES)

    @unittest.skipUnless(shutil.which("git"), "git is not installed")
    def test_union_merge_of_two_branches_folds_like_either_line_order(self):
        root = self.root
        _git(root, "init", "-q", "-b", "main")
        append_events(root, [note_event(1)])
        _git(root, "add", "-A")
        _git(root, "commit", "-q", "-m", "base")
        _git(root, "checkout", "-q", "-b", "feature/some-feature")
        append_events(root, [_raw(2, "Feed intake left")])
        _git(root, "commit", "-q", "-am", "left")
        _git(root, "checkout", "-q", "main")
        append_events(root, [_raw(3, "Feed intake right")])
        _git(root, "commit", "-q", "-am", "right")
        merged = _git(root, "merge", "--no-edit", "feature/some-feature")
        self.assertEqual(merged.returncode, 0, merged.stdout + merged.stderr)
        text = (root / PROJECT_DIR /"events.jsonl").read_text(encoding="utf-8")
        lines = text.splitlines()
        self.assertEqual(len(lines), 3)
        swapped = "\n".join([lines[0], lines[2], lines[1]]) + "\n"
        one = fold_events(load_jsonl(text))
        two = fold_events(load_jsonl(swapped))
        self.assertEqual(json.dumps(one, sort_keys=True), json.dumps(two, sort_keys=True))
        # Both branch lines name the base line.
        events = read_events(root)
        self.assertEqual(events[1]["after"], events[0]["id"])
        self.assertEqual(events[2]["after"], events[0]["id"])


def _raw(n: int, title: str) -> dict:
    return note_event(n, note=f"2026-11-25-feed-intake-{n:04d}", title=title)


if __name__ == "__main__":
    unittest.main()
