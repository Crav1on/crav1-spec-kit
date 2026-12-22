"""Nominations as events (2.0.0-alpha.37; A6 D2, D10, C103): nominate list, add and dismiss.

A nomination is one item for the fix queue. ``nominate dismiss`` is the only user word that closes one; how
``fixed`` is written only by the shared close-check of 2.0.0-alpha.38, so every user path refuses it.
"""

from __future__ import annotations

import json
import unittest

import support  # noqa: F401  puts v2/ on sys.path before crav1_2 imports
import test_import_source_changes as source_changes
from build_support import SLUG, BuildCase
from test_add_show import run

from crav1_2 import event_types, ids, nominate
from crav1_2.build_plan import build_word
from crav1_2.errors import EngineError
from crav1_2.names import COMMAND_PREFIX

KINDS = ("bug", "change", "finding", "thread", "small-fix")


class Nominations(BuildCase):
    def add(self, kind: str, text: str, *more: str) -> dict:
        return self.ok("nominate", "add", kind, text, "spec", SLUG, *more, "yes")

    def test_kinds_bug_change_finding_thread_small_fix(self):
        self.assertEqual(event_types.NOMINATION_KINDS, KINDS)
        self.assertEqual(ids.KINDS["nomination"], "NM")
        self.assertEqual(list(ids.KINDS.values()).count("NM"), 1)  # the handle clashes with no other kind
        before = self.log_bytes()
        preview = self.ok("nominate", "add", "change", "Rename the import flag", "spec", SLUG)
        self.assertFalse(preview["wrote"])
        self.assertIn("Would nominate change: Rename the import flag for feed-intake", preview["text"])
        self.assertEqual(self.log_bytes(), before)
        made = [self.add(kind, f"Item {number}", "ref", f"note {number}") for number, kind in enumerate(KINDS, 1)]
        recorded = self.of("nomination.recorded")
        self.assertEqual([row["kind"] for row in recorded], list(KINDS))
        self.assertTrue(all(row["slice"] for row in recorded))
        self.assertEqual(recorded[0]["ref"], "note 1")
        self.assertTrue(all(event.get("for") == "tester" for event in self.events()
                            if event["type"] == "nomination.recorded"))
        self.assertIn("evidence", made[0]["ending"])  # a bug goes to the root-cause page first
        self.assertIn(f"`{COMMAND_PREFIX}build fix-item {SLUG}`", made[1]["ending"])
        listed = self.ok("nominate", "list", SLUG)
        self.assertEqual(listed["nominations"], [item["nomination"] for item in made])  # oldest first
        self.assertIn("Nominated, oldest first (5 open):", listed["text"])
        self.assertIn(f"- {made[0]['handle']} bug: Item 1 (note 1; cause not confirmed)", listed["text"])
        self.assertIn("nominate takes a word", self.cli_refused("nominate", "close", "x"))
        self.assertIn("nominate add takes the kind", self.cli_refused("nominate", "add", "idea", "x", "yes"))
        self.assertIn("no yes", self.cli_refused("nominate", "list", "yes"))

    def test_dismiss_closes_with_dismissed(self):
        one = self.add("finding", "The retry has no limit")
        two = self.add("small-fix", "Typo in the import log line")
        three = self.add("change", "Retry three times, not forever")
        before = self.log_bytes()
        preview = self.ok("nominate", "dismiss", one["handle"])
        self.assertFalse(preview["wrote"])
        self.assertEqual(self.log_bytes(), before)
        done = self.ok("nominate", "dismiss", one["handle"], "yes")
        self.assertEqual(done["how"], "dismissed")
        self.assertEqual(self.of("nomination.closed"), [{"nomination": one["nomination"], "how": "dismissed"}])
        merged = self.ok("nominate", "dismiss", three["handle"], "into", two["handle"], "yes")
        self.assertEqual(merged["how"], "merged-into")
        self.assertEqual(self.of("nomination.closed")[-1]["into"], two["nomination"])
        self.assertEqual(self.ok("nominate", "list", SLUG)["nominations"], [two["nomination"]])
        self.assertIn("Closed: 2.", self.ok("nominate", "list", SLUG)["text"])
        self.assertIn("already closed", self.cli_refused("nominate", "dismiss", one["handle"], "yes"))
        self.assertIn("not merged into itself", self.cli_refused("nominate", "dismiss", two["handle"], "into",
                                                                 two["handle"], "yes"))
        state = self.state()
        self.assertEqual(state["nominations"][one["nomination"]]["closed"]["how"], "dismissed")

    def test_fixed_close_refused_from_user_words(self):
        item = self.add("bug", "The import drops the last row")
        before = self.log_bytes()
        said = self.cli_refused("nominate", "dismiss", item["handle"], "fixed", "yes")
        self.assertIn("only by the shared close-check (2.0.0-alpha.38)", said)
        self.assertIn("both verified and merged", said)
        typed = run(self.project, "append", "nomination.closed", "--nomination", item["nomination"], "--how", "fixed",
                    "--by", "user")
        self.assertEqual(typed.returncode, 2)
        self.assertIn("written by its own engine word", typed.stderr)
        line = {"v": 1, "id": "01JAAAAAAAAAAAAAAAAAAAAAAA", "at": "2026-12-22T10:00:00Z", "by": "user",
                "type": "nomination.closed", "data": {"nomination": item["nomination"], "how": "fixed"}}
        piped = run(self.project, "append", stdin=json.dumps(line))
        self.assertEqual(piped.returncode, 2)
        self.assertIn("written by its own engine word", piped.stderr)
        self.assertIn("nomination.closed", event_types.ENGINE_WORD_ONLY)
        with self.assertRaises(EngineError) as caught:
            nominate.close(item["nomination"], "fixed")
        self.assertIn("No user word writes it.", caught.exception.message)
        self.assertEqual(self.log_bytes(), before)
        self.assertEqual(self.of("nomination.closed"), [])

    def test_ending_has_nominations_line(self):
        plain = self.call(build_word, "next", SLUG)["ending"]
        self.assertNotIn("nominated", plain)
        self.add("thread", "Name the retry constant", "ref", "pull request 41, thread 3")
        self.add("small-fix", "Typo in the import log line")
        ending = self.call(build_word, "next", SLUG)["ending"]
        self.assertTrue(ending.startswith("Run next:\n"))
        self.assertEqual([line for line in ending.splitlines() if "nominated" in line],
                         [f"2 items nominated: `{COMMAND_PREFIX}build fix-item {SLUG}`"])
        self.assertEqual(nominate.ending_line(self.state(), "other-spec"), "")


class NominationsBeside(Nominations):
    beside = True


class ImportNominates(source_changes.Repo):
    def test_import_changes_nominates_when_spec_wins(self):
        self.branch("feature/login")
        sha = self.commit("Form posts to the old endpoint", {"src/login/form.py": "post('/v1')\n"})
        payload = {"disagreements": [{"commit": sha[:12], "spec": "login", "text": "The spec says /v2.",
                                      "answer": "spec"}]}
        result = self.apply_yes(payload)
        self.assertEqual(result["nominated"], 1)
        nominated = self.of("nomination.recorded")
        self.assertEqual(len(nominated), 1)
        self.assertEqual(nominated[0]["kind"], "change")
        self.assertEqual(nominated[0]["text"], "Change the code to match spec login: The spec says /v2.")
        self.assertTrue(nominated[0]["ref"].startswith(f"spec login; commit {sha[:12]} (note "))
        self.assertIn(f"`{COMMAND_PREFIX}build fix-item login`", result["ending"])
        self.assertIn(f"1 item nominated: `{COMMAND_PREFIX}build fix-item login`", result["ending"])
        listed = self.ok("nominate", "list", "login")
        self.assertEqual(len(listed["nominations"]), 1)

    def test_implementation_wins_nominates_nothing(self):
        self.branch("feature/login")
        sha = self.commit("Form posts to the old endpoint", {"src/login/form.py": "post('/v1')\n"})
        self.apply_yes({"disagreements": [{"commit": sha[:12], "spec": "login", "text": "The spec says /v2.",
                                           "answer": "implementation"}]})
        self.assertEqual(self.of("nomination.recorded"), [])


if __name__ == "__main__":
    unittest.main()
