"""Time: appended lines say at in UTC with Z; old offsets still load and order as UTC; seen values."""

from __future__ import annotations

import json
import re
import shutil
import unittest

import support  # noqa: F401  puts v2/ on sys.path before crav1_2 imports
from crav1_2.fold import fold_events
from crav1_2.paths import PROJECT_DIR
from crav1_2.repo import append_events, init_repo, read_events
from crav1_2.schema import SEEN, now_utc, seen_problem, utc_at, validate_event

from support import fact_event, note_event, temp_dir


class Utc(unittest.TestCase):
    def test_now_is_utc_with_z(self):
        self.assertRegex(now_utc(), r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")

    def test_offsets_turn_into_utc(self):
        self.assertEqual(utc_at("2026-12-09T01:50:00+01:00"), "2026-12-09T00:50:00Z")
        self.assertEqual(utc_at("2026-12-09T00:50:00Z"), "2026-12-09T00:50:00Z")
        self.assertEqual(utc_at("2026-12-08T19:50:00-05:00"), "2026-12-09T00:50:00Z")

    def test_old_offsets_order_by_utc(self):
        # 11:41+01:00 is 10:41 UTC, before 10:50Z, even though the text sorts later.
        early = validate_event(note_event(1))
        later = validate_event(fact_event(2))
        later["at"] = "2026-11-25T10:50:00Z"
        state = fold_events([later, early])
        self.assertEqual(state["facts"]["F-0031"]["at"], "2026-11-25T10:50:00Z")
        self.assertEqual(state["notes"]["2026-11-25-outbound-channel"]["at"], "2026-11-25T11:41:00+01:00")

    def test_seen_values(self):
        self.assertEqual(SEEN, ("git", "host", "walk", "user", "verify"))  # verify: 2.0.0-alpha.38
        for value in SEEN:
            self.assertIsNone(seen_problem(value))
        for value in ("evidence", "", None, "Host"):
            self.assertTrue(seen_problem(value))


class Appended(unittest.TestCase):
    def setUp(self):
        self.root = temp_dir()
        self.addCleanup(lambda: shutil.rmtree(self.root, ignore_errors=True))
        init_repo(self.root)

    def test_every_appended_line_is_utc_z_and_old_lines_are_not_rewritten(self):
        log = self.root / PROJECT_DIR /"events.jsonl"
        old_line = json.dumps(note_event(1), ensure_ascii=False, separators=(",", ":")) + "\n"
        log.write_text(old_line, encoding="utf-8")
        append_events(self.root, [fact_event(2)])
        lines = log.read_text(encoding="utf-8").splitlines()
        self.assertEqual(lines[0] + "\n", old_line)
        self.assertEqual(json.loads(lines[1])["at"], "2026-11-25T11:02:10Z")
        for event in read_events(self.root):
            self.assertTrue(re.search(r"(Z|[+-]\d{2}:\d{2})$", event["at"]))


if __name__ == "__main__":
    unittest.main()
