"""Lenses that widen, and the wide no-word answer (2.0.0-alpha.41, decision 54).

A command word is a starting lens: with fewer than ``known.THIN`` hits in its first area, the answer widens across
the other areas and names where each part came from. With no word, a question or a target answers widely; the card
shows only with neither. Synthetic names only; both setups.
"""

from __future__ import annotations

import re
import unittest

import support  # noqa: F401  puts v2/ on sys.path before crav1_2 imports
from crav1_2 import known, names, words
from crav1_2.generated import SECURITY_VIEW
from crav1_2.ids import new_id
from crav1_2.repo import append_events
from known_support import KnownCase, ev
from ship_support import SLUG, git, write
from support import V2, open_question

SKILL = V2 / "skills" / (names.SKILL_PREFIX + "what-do-we-know")


class LensesInside(KnownCase):
    beside = False

    def test_no_word_question_cites_at_least_two_areas(self):
        out = self.read("who", "keeps", "the", "retry", "window")
        self.assertFalse(out["card"])
        self.assertIsNone(out["lens"])
        self.assertGreaterEqual(len(out["areas"]), 2, out["text"])
        line = next(line for line in out["text"].splitlines() if line.startswith("Answer from: "))
        self.assertGreaterEqual(line.count(",") + 1, 2, line)
        # The same through the engine word, as the skill runs it.
        shown = self.cli("known", "read", "who", "keeps", "the", "retry", "window")
        self.assertGreaterEqual(len(shown["areas"]), 2)

    def test_empty_lens_widens_and_names_sources(self):
        # No SoT note says gateway: the known-about lens finds nothing there and widens.
        out = self.read("gateway", "lens", "known-about")
        self.assertTrue(out["widened"])
        self.assertEqual(out["primary"], ["sot"])
        self.assertEqual(out["hits"]["sot"], [])
        first = out["text"].splitlines()[2]
        self.assertTrue(first.startswith("The known-about lens found little in SoT notes (0 hits), so the answer "
                                         "widened across the other areas: "), first)
        for area in ("system", "log"):
            self.assertIn(area, out["areas"])
            self.assertIn(known.LABELS[area], first)
        self.assertIn("Answer from: ", out["text"])
        for area in out["areas"]:
            for row in out["hits"][area]:
                self.assertIn(f"`{row['source']}`", out["text"])
        # A lens with enough hits answers from its first area alone.
        full = self.read("retry-window", "lens", "known-about")
        self.assertFalse(full["widened"])
        self.assertEqual(full["areas"], ["sot"])
        # where-we-stand reads the spec and its log items first; an unknown slug widens on its words.
        stand = self.read(SLUG, "lens", "where-we-stand")
        self.assertFalse(stand["widened"])
        self.assertIn("Who owns the retry window? (open)", stand["text"])
        self.assertIn("Feed intake", stand["text"])
        other = self.read("partner-feed", "lens", "where-we-stand")
        self.assertTrue(other["widened"])
        self.assertIn("The where-we-stand lens found little in specs and the event log (0 hits)", other["text"])
        self.assertIn("specs", other["areas"])

    def test_card_only_without_question_or_target(self):
        card = self.read()
        self.assertTrue(card["card"])
        self.assertFalse(card["wrote"])
        self.assertEqual(card["text"], words.card_text("what-do-we-know"))
        self.assertEqual(self.read("only-mine")["text"], words.card_text("what-do-we-know"))
        for asked in (("retry",), ("who", "owns", "it"), ("focus-pending",)):
            self.assertFalse(self.read(*asked)["card"], asked)
        # A lens that needs a target is refused without one, never shown as the card.
        from crav1_2.errors import EngineError  # noqa: PLC0415

        with self.assertRaises(EngineError):
            self.read("lens", "known-about")
        # The skill shows the card only with no word, no question and no target.
        text = (SKILL / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("No word, but a question or a target", text)
        self.assertIn("No word, no question and no target: run `python -X utf8 -m crav1_2 words card "
                      "what-do-we-know plain`, print its text, and stop. Only then.", text)
        self.assertNotIn("With no word, or a word that is not in this table", text)

    def test_only_mine_filters_by_user(self):
        # person A writes a second question; the caller (tester) wrote the rest.
        git(self.project, "config", "user.name", "person A")
        theirs = open_question(self.project, self.slice_id, "Is the retry window the same at night?", 2)
        git(self.project, "config", "user.name", "tester")
        everyone = self.read("retry", "window")
        ids = [row.get("id") for row in everyone["hits"]["log"]]
        self.assertIn(theirs, ids)
        self.assertIn(self.question, ids)
        mine = self.read("retry", "window", "only-mine")
        ids = [row.get("id") for row in mine["hits"]["log"]]
        self.assertNotIn(theirs, ids)
        self.assertIn(self.question, ids)
        self.assertEqual(mine["hits"]["code"], [])
        self.assertEqual(mine["hits"]["system"], [])
        self.assertIn("Only what the log says was written for tester", mine["text"])
        git(self.project, "config", "user.name", "person A")
        other = self.read("retry", "window", "only-mine")
        self.assertEqual([row.get("id") for row in other["hits"]["log"]], [theirs])
        self.assertEqual(other["hits"]["sot"], [])

    def test_focus_security_orders_findings_first(self):
        review, kept, struck = new_id("review"), new_id("finding"), new_id("finding")
        append_events(self.project, [
            ev("review.ran", {"review": review, "check": "security", "target": "system", "agent": "critic"}),
            ev("finding.recorded", {"finding": kept, "review": review, "severity": "major", "state": "kept",
                                    "text": "The pull endpoint takes no sign-in."}),
            ev("finding.recorded", {"finding": struck, "review": review, "severity": "minor", "state": "struck",
                                    "why": "not reachable", "text": "The retry window log is world readable."}),
        ])
        write(self.project, {SECURITY_VIEW: "# Security\n\n- The pull endpoint takes no sign-in (major).\n"})
        plain = self.read("retry", "window")
        self.assertNotEqual(plain["areas"][:2], ["system", "log"])
        out = self.read("retry", "window", "focus-security")
        self.assertEqual(out["areas"][:2], ["system", "log"])
        self.assertEqual(out["hits"]["log"][0]["id"], kept)
        self.assertEqual(out["hits"]["system"][0]["source"], f"{SECURITY_VIEW}:3")
        self.assertNotIn(struck, [row.get("id") for row in out["hits"]["log"][:1]])
        self.assertIn("Kept security findings and the security page come first.", out["text"])
        sections = re.findall(r"^## From (.+)$", out["text"], re.M)
        self.assertEqual(sections[:2], ["system notes", "the event log"])
        # focus-pending puts the open question and the task not yet verified first.
        pending = self.read("gateway", "focus-pending")
        self.assertEqual(pending["areas"][0], "log")
        self.assertEqual({row["id"] for row in pending["hits"]["log"][:2]}, {self.question, self.task})


class LensesBeside(LensesInside):
    beside = True


if __name__ == "__main__":
    unittest.main()
