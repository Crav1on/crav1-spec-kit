"""The engine run rules between steps (C005): a refused command start is never a reason to stop, and a part that
runs inside the walk's step does not start its command again and prints no Run next of its own.

Command words replace opening another skill's file (owner decision 2026-12-26): the engine names the skill file's
word and its engine words, and the walk's packet says the part runs inside its step. Synthetic names only.
"""

from __future__ import annotations

import unittest

import support  # noqa: F401  puts the engine on sys.path before crav1_2 imports
from crav1_2 import names
from crav1_2 import words as wt
from support import V2
from test_walk_runner import FLOW, WalkCase  # the walk runner's project fixture (no tests of its own)

DOC = V2 / "docs" / "running-scripts.md"


class RefusedStart(WalkCase):
    def test_words_engine_names_the_skill_file_and_the_engine_words(self):
        out = wt.words_word(["engine", "walk", "ready-check", "orders"])
        self.assertEqual(out["skill_file"], f"{names.SKILL_PREFIX}walk/SKILL.md")
        self.assertEqual(out["engine"], "ready-check <slug>")
        self.assertIn(f"If the host refuses to start `/{names.SKILL_PREFIX}walk ready-check orders` because it is "
                      "command-only, that is never a reason to stop: follow its skill file", out["line"])
        self.assertIn("run its engine words, `ready-check <slug>`.", out["line"])
        self.assertFalse(out["wrote"])

    def test_the_walk_names_what_to_do_when_its_next_command_is_refused(self):
        out = self.next()
        gate = next(gate for gate in out["gates"] if gate["runs"])
        self.assertIn(f"`/{names.SKILL_PREFIX}review {gate['check']} {self.slug}` because it is command-only, that "
                      "is never a reason to stop", out["if_refused"])
        self.assertIn(out["if_refused"], out["text"])
        self.assertLess(out["text"].index(out["if_refused"]), out["text"].index("Run next:"))
        self.assertIn("A host that refuses to start a command because it is command-only is never a reason to stop: "
                      "follow the skill file instead", DOC.read_text(encoding="utf-8"))


class InsideAStep(WalkCase):
    def test_a_part_packet_says_it_runs_inside_the_walk_step(self):
        out = self.next()
        packet = out["next"]
        self.assertEqual(packet["inside"], wt.INSIDE)
        self.assertIn("do not start its command again, and print no Run next of its own", wt.INSIDE)
        self.assertIn(f"- Inside: {wt.INSIDE}", out["text"])
        # The walk's own reply is the only Run next.
        self.assertEqual(out["text"].count("Run next:"), 1)
        self.assertEqual(FLOW, out["flow"])
        self.assertIn("A part that runs inside a walk step does not start its command again, and prints no "
                      "`Run next:` of its own", DOC.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
