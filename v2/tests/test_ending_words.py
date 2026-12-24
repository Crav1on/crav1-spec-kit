"""Endings name only 2.0 words (2.0.0-alpha.47, rollup 2.1 and 3.19).

Every ending the engine builds names a final skill and one of its table words, with its slug. None names a 1.x
command, a skill an earlier alpha folded in, or a word that 2.0.0-alpha.47 replaced. The check runs with the
command prefix swapped to the one after the swap-over, so a 1.x name that would collide then is caught now.
Synthetic names only.
"""

from __future__ import annotations

import re
import unittest
from unittest import mock

import support  # noqa: F401  puts v2/ on sys.path before crav1_2 imports
from crav1_2 import cards, ending, flows, names, ship_git, ship_release, slice_read, source_apply, verify_fix, words
from test_words_table import REPLACED

SLUG = "sample-feature"
NEW = "/" + names.NEW_SKILL_PREFIX
_COMMAND = re.compile(re.escape(NEW) + r"([a-z0-9-]+)(?: ([a-z0-9-]+))?")
_REPLACED = {word for group in REPLACED.values() for word in group}
_FOLDED = {old for old, _skill, _word in names.FOLDS}


def bug(text: str, seen: str) -> dict:
    return {"bug": text, "seen": seen, "slug": SLUG, "shipping": "no"}


def rendered() -> list[str]:
    """The endings the suite reaches, rendered in-process: the table's own, and the hand-built ones."""
    texts = []
    for row in words.rows(built_only=True):
        texts.append(words.run_next(row.description, row.skill, row.word, SLUG))
    texts += [cards.no_word_card(name) for name in words.shipped()]
    texts.append(words.list_text())
    texts.append(flows.show_text(flows.load_clean("tighten-and-plan")))
    texts += [slice_read.reviewed_warning("", SLUG) or ""]
    texts += [ship_git.ending("Do it:", word, SLUG) for word in ship_git.SKILL_WORDS]
    texts.append(ship_git.preview_ending(SLUG, "pr"))
    texts.append(ship_release._ending("Open the release pull request:", "into main"))
    for text, seen in (("The spec is silent on files over 2 GB", "production"),
                       ("The plan never named the retry check", "report"),
                       ("The import drops the last row", "production"),
                       ("The import drops the last row", "verify")):
        texts.append(verify_fix.classify(bug(text, seen), [], True)[2])
    change = {"main": False, "no_spec": {"branch": "feature/sample", "suggested": SLUG, "governing": []},
              "subject": "Add the sample", "files": [], "more_files": 0, "commit": "abc1234", "date": "2026-12-01",
              "author": "person A", "branch": "feature/sample", "left_out": [], "links": [], "notes": []}
    texts.append("\n".join(source_apply._change_lines(1, change)))
    return texts


class EndingWords(unittest.TestCase):
    def test_endings_name_their_slug(self):
        review = slice_read.reviewed_warning("", SLUG)
        self.assertIn(f"{names.command('walk')} review-plan {SLUG}", review)
        change = {"main": False, "no_spec": {"branch": "feature/sample", "suggested": SLUG, "governing": []},
                  "subject": "Add the sample", "files": [], "more_files": 0, "commit": "abc1234",
                  "date": "2026-12-01", "author": "person A", "branch": "feature/sample", "left_out": [],
                  "links": [], "notes": []}
        lines = "\n".join(source_apply._change_lines(1, change))
        self.assertIn(f"{names.command('spec')} new-spec {SLUG}", lines)
        # The five hand-built endings go through words.run_next, which checks the ending.
        with mock.patch.object(words, "run_next", wraps=words.run_next) as through:
            ship_git.ending("Open it:", "pr", SLUG)
            ship_release._ending("Open the release pull request:", "into main")
            plan = verify_fix.classify(bug("The plan never named the retry check", "report"), [], True)[2]
            spec = verify_fix.classify(bug("The spec is silent on files over 2 GB", "production"), [], True)[2]
            queued = verify_fix.classify(bug("The import drops the last row", "verify"), [], True)[2]
        called = {call.args[1:3] for call in through.call_args_list}
        self.assertEqual(called, {("ship", "open-pr"), ("ship", "release-pr"), ("walk", "make-plan"),
                                  ("spec", "new-spec"), ("build", "fix-item")})
        self.assertIn(f"`{names.command('walk')} make-plan {SLUG}`", plan)
        self.assertIn(f"`{names.command('spec')} new-spec`", spec)
        self.assertIn(f"`{names.command('build')} fix-item {SLUG}`", queued)
        for text in (plan, spec, queued):
            self.assertNotIn("later release", text)

    def test_no_ending_names_a_1x_or_retired_word(self):
        with mock.patch.object(names, "COMMAND_PREFIX", NEW):
            texts = rendered()
        self.assertGreater(len(texts), 100)
        # 2.0.0-alpha.49: an ending is told apart from a 1.x command by the command it names, never by the prefix
        # alone. The interim built prefix must not leak while there is one; from the swap-over the built prefix is
        # the final one, which every 2.0 command holds, and the 1.x commands (below) are checked by name.
        interim = names.SKILL_PREFIX if names.SKILL_PREFIX != names.NEW_SKILL_PREFIX else None
        for text in texts:
            self.assertNotIn("(1.x)", text)
            self.assertNotIn("later release", text)
            if interim:
                self.assertNotIn(interim, text)
            for match in _COMMAND.finditer(text):
                skill, word = match.group(1), match.group(2)
                with self.subTest(command=match.group(0)):
                    # Only a final skill: never a 1.x command (a words.ONE_X key) or a folded skill.
                    self.assertIn(skill, words.SKILL_NAMES)
                    self.assertNotIn(skill, _FOLDED)
                    self.assertNotIn(word, _REPLACED)
        one_x_only = {key[1:] for key in words.ONE_X} - {names.NEW_SKILL_PREFIX + name for name in words.SKILL_NAMES}
        self.assertTrue(one_x_only)
        joined = "\n".join(texts)
        for key in one_x_only:
            self.assertNotRegex(joined, rf"/{re.escape(key)}(?![a-z0-9-])")

    def test_run_next_checks_every_ending(self):
        # The check every ending goes through still refuses a Next line.
        with self.assertRaises(Exception):
            ending._check("Next: something\n")


if __name__ == "__main__":
    unittest.main()
