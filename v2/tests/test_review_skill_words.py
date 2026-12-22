"""The review skill (2.0.0-alpha.33): its words come from the table, each has a reference, and its agents read only."""

from __future__ import annotations

import re
import unittest

from support import V2
from test_words_table import skill_md_words

from crav1_2 import cards, critique, names, words
from test_ship_skill import kit_lint

SKILL = V2 / "skills" / (names.SKILL_PREFIX + "review")
AGENTS = V2 / "agents"
CHECKS = ("check-architecture", "check-security", "carte-blanche", "check-plan")
OPTIONS = ("strike", "bring-back", "keep-review")


class ReviewSkill(unittest.TestCase):
    def test_skill_words_in_table(self):
        built = {row.word: row for row in words.rows("review", built_only=True)}
        self.assertEqual(list(built), list(CHECKS))
        self.assertTrue(all(row.built == "2.0.0-alpha.33" and row.options == OPTIONS for row in built.values()))
        self.assertIsNone(words.skill("review").arrives)
        self.assertIn("review", words.shipped())
        text = (SKILL / "SKILL.md").read_text(encoding="utf-8")
        self.assertTrue(text.startswith(f"---\nname: {names.SKILL_PREFIX}review\n"))
        listed = skill_md_words(text)
        self.assertEqual(listed - set(OPTIONS), set(CHECKS))
        self.assertEqual(listed & set(OPTIONS), {"bring-back", "keep-review"})
        self.assertIn("`strike FN-xxxx why", text)
        # The engine word of every check is critique, and each check maps to its agent.
        for word in CHECKS:
            self.assertIn("critique", built[word].engine)
            self.assertEqual(critique.WORD_OF_CHECK[critique.check_of(word)], word)
        self.assertIn("`check-plan <slug>`", cards.no_word_card("review"))
        self.assertEqual(words.command("review", "carte-blanche"), names.command("review") + " carte-blanche")
        # The help list names the skill and its words.
        self.assertIn(f"`{names.command('review')}`: {words.skill('review').description}", words.list_text())

    def test_references_exist(self):
        text = (SKILL / "SKILL.md").read_text(encoding="utf-8")
        refs = sorted(path.name for path in (SKILL / "references").iterdir())
        self.assertEqual(refs, sorted(f"{word}.md" for word in (*CHECKS, "bring-back", "keep-review", "run")))
        for word in (*CHECKS, "bring-back", "keep-review"):
            with self.subTest(word=word):
                self.assertIn(f"`references/{word}.md`", text)
                body = (SKILL / "references" / f"{word}.md").read_text(encoding="utf-8")
                self.assertTrue(body.startswith(f"# {word}\n"))
                if word in CHECKS:
                    self.assertIn("`references/run.md`", body)
                    self.assertIn(f"`{critique.agent_name(critique.check_of(word))}`", body)
        lint = kit_lint()
        # SKILL.md reads no reference up front; a check adds its own reference and run.md.
        self.assertEqual(lint.read_first_files(str(SKILL)), ["SKILL.md"])
        for path in [SKILL / "SKILL.md", *(SKILL / "references").iterdir()]:
            with self.subTest(file=path.name):
                body = path.read_text(encoding="utf-8")
                self.assertLessEqual(path.stat().st_size, lint.REF_MAX)
                self.assertNotIn(names.PROJECT_DIR + "/", body)
                self.assertFalse(any(line.startswith("Next:") for line in body.splitlines()))
                self.assertNotIn(words.REMINDER, body)
        # Decision 11: the architecture review names no security review.
        architecture = (SKILL / "references" / "check-architecture.md").read_text(encoding="utf-8")
        self.assertNotIn("security", architecture.lower())
        # The pull request review stays its own skill.
        self.assertIn(names.command("review-pr"), text)

    def test_agents_are_read_only(self):
        found = sorted(path.name for path in AGENTS.glob(f"{names.SKILL_PREFIX}*-agent.md"))
        self.assertEqual(len(found), 6)
        for check, agent in sorted(critique.AGENTS.items()):
            path = AGENTS / f"{names.SKILL_PREFIX}{agent}.md"
            with self.subTest(check=check):
                self.assertTrue(path.is_file(), path.name)
                text = path.read_text(encoding="utf-8")
                head = text.split("---\n", 2)[1]
                self.assertEqual(re.findall(r"^([a-z]+):", head, re.M), ["name", "description", "tools", "readonly"])
                self.assertIn(f"name: {names.SKILL_PREFIX}{agent}\n", head)
                self.assertIn("description: >-\n", head)
                self.assertIn("tools: Read, Grep, Glob\n", head)
                self.assertIn("readonly: true\n", head)
                # Only the project-folder token, never the folder itself; it returns the checked answer shape.
                self.assertNotIn(names.PROJECT_DIR + "/", text)
                self.assertIn('"findings"', text)
                self.assertIn("You write nothing.", text)
                self.assertIn("It is the whole input.", text)
                for field in ("severity", "text", "where", "blocks", "review"):
                    self.assertIn(f"`{field}`", text)
        # The security agent writes no exploit steps; the architecture agent names no security review.
        self.assertIn("no exploit steps", (AGENTS / f"{names.SKILL_PREFIX}security-review-agent.md").read_text(
            encoding="utf-8"))
        self.assertNotIn("security", (AGENTS / f"{names.SKILL_PREFIX}architecture-critic-agent.md").read_text(
            encoding="utf-8").lower())


if __name__ == "__main__":
    unittest.main()
