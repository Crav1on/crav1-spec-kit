"""The help words (2.0.0-alpha.43, C002, C005, C008, C132): ask-kit, list-skills, name-table and whats-new.

Each reads only. ask-kit answers from the kit docs in a fixed order and cites a file and line; the lists come from
the words table and its maps; whats-new reads the changelog. Synthetic names only.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import unittest
from pathlib import Path

import support  # noqa: F401  puts v2/ on sys.path before crav1_2 imports
from crav1_2 import help_ask, names, words
from crav1_2.errors import EngineError
from support import ONE_X_TREE, V2, remove, snapshot, temp_dir

SKILL = V2 / "skills" / (names.SKILL_PREFIX + "help")
CITE = re.compile(r"\(`([^`]+):(\d+)`\)$")


def run(*args: str, cwd: Path = V2) -> subprocess.CompletedProcess:
    env = {**os.environ, "PYTHONPATH": str(V2)}
    return subprocess.run([sys.executable, "-X", "utf8", "-m", "crav1_2", *args], text=True, capture_output=True,
                          env=env, timeout=120, cwd=cwd)


class HelpWordsTest(unittest.TestCase):
    def test_ask_kit_cites_file_and_line(self):
        out = help_ask.ask("how do I park a spec")
        self.assertTrue(out["answers"])
        self.assertFalse(out["wrote"])
        self.assertEqual(out["order"], ["words", "readme", "docs", "skills"])
        # The words table comes first, then the README, the docs and the skill files, never out of that order.
        order = [out["order"].index(row["source"]) for row in out["answers"]]
        self.assertEqual(order, sorted(order))
        self.assertEqual(out["answers"][0]["source"], "words")
        for line in [line for line in out["text"].splitlines() if line.startswith("- ")]:
            match = CITE.search(line)
            self.assertIsNotNone(match, line)
            rel, number = match.group(1), int(match.group(2))
            path = V2 / rel  # 2.0.0-alpha.48: cited from the kit root
            self.assertTrue(path.is_file(), rel)
            self.assertGreaterEqual(len(path.read_text(encoding="utf-8").splitlines()), number)
        first = out["answers"][0]
        rel, number = first["cite"].rsplit(":", 1)
        self.assertEqual(rel, "crav1_2/words.py")
        self.assertIn('"park-spec"', (V2 / rel).read_text(encoding="utf-8").splitlines()[int(number) - 1])
        # A word no kit file holds gets no answer line, and says so.
        skill = help_ask.ask("todopickupcard")
        self.assertEqual(skill["answers"], [])
        self.assertIn("No kit file answers this", skill["text"])
        with self.assertRaises(EngineError):
            help_ask.ask("")
        shown = run("guide", "ask", "how", "do", "I", "park", "a", "spec", "plain")
        self.assertEqual(shown.returncode, 0, shown.stderr)
        self.assertIn("`crav1_2/words.py:", shown.stdout)

    def test_list_skills_and_name_table_from_words(self):
        out = help_ask.skills_text()
        self.assertIn(words.list_text().rstrip("\n"), out["text"])
        for skill, word in words.STARTERS.values():
            self.assertIn(f"`{words.command(skill, word)}`", out["text"])
        self.assertEqual(len(words.STARTERS), 6)
        self.assertIn(f"`{help_ask.ENGINE_CALL} <words>`", out["text"])
        table = help_ask.names_text()
        rows = {row["old"]: row for row in table["rows"]}
        for old, (skill, word) in words.ONE_X.items():
            self.assertEqual(rows[old]["new"], words.command(skill, word))
            self.assertEqual(rows[old]["status"], "folded in" if word else "new name")
        for old, (skill, word) in words.BUILT_TO_FINAL.items():
            self.assertEqual(rows[names.command(old)]["new"], words.command(skill, word))
        for old, (status, why) in words.ONE_X_ELSEWHERE.items():
            self.assertEqual(rows[old]["status"], status)
            self.assertIn(why, table["text"])
        self.assertEqual({row["status"] for row in table["rows"]}, {"folded in", "new name", "later", "dropped"})
        # Every 1.x skill folder of this kit repo is in the name table: renamed, folded in, later or dropped.
        one_x = ONE_X_TREE / "plugins" / "crav1" / "skills"
        if one_x.is_dir():
            for folder in sorted(path.name for path in one_x.iterdir() if path.is_dir()):
                self.assertIn("/" + folder, rows, folder)
        shown = run("guide", "names", "plain")
        self.assertEqual(shown.returncode, 0, shown.stderr)
        self.assertIn(words.name_text(), shown.stdout)
        card = run("words", "card", "help", "plain")
        for row in words.rows("help"):
            self.assertIn(f"`{row.word}", card.stdout)

    def test_whats_new_reads_changelog(self):
        out = help_ask.news()
        changelog = (V2 / "CHANGELOG.md").read_text(encoding="utf-8").splitlines()
        first = next(number for number, line in enumerate(changelog, 1) if line.startswith("## "))
        self.assertEqual(out["cite"], f"CHANGELOG.md:{first}")
        self.assertEqual(out["version"], changelog[first - 1].split()[1])
        self.assertIn(changelog[first + 1], out["text"])
        older = help_ask.news("2.0.0-alpha.41")
        self.assertEqual(older["version"], "2.0.0-alpha.41")
        with self.assertRaises(EngineError):
            help_ask.news("9.9.9")
        # A kit root with no changelog says so; one with a changelog reads its newest heading.
        root = temp_dir()
        self.addCleanup(lambda: remove(root))
        with self.assertRaises(EngineError) as caught:
            help_ask.news(root=root)
        self.assertIn("no changelog", caught.exception.message)
        (root / "CHANGELOG.md").write_text("# Changelog\n\n## 2.0.0-alpha.99 (2026-12-30)\n\nA sample build.\n\n"
                                           "**What happens**\n\n- more\n", encoding="utf-8")
        sample = help_ask.news(root=root)
        self.assertIn("A sample build.", sample["text"])
        self.assertNotIn("more", sample["text"])

    # whats-new since <version> (2.0.0-alpha.47, rollup 2.11).
    SINCE_LOG = ("# Changelog\n\n## 2.1.0 (2027-02-01)\n\nThe minor release.\n\n**What happens**\n\n- hidden\n\n"
                 "## 2.0.0 (2027-01-10)\n\nThe release.\n\n"
                 "## 2.0.0-alpha.10 (2026-12-30)\n\nAlpha ten.\n\n"
                 "## 2.0.0-alpha.9 (2026-12-29)\n\nAlpha nine.\n\n"
                 "## 1.9.2 (2026-11-01)\n\nThe last 1.x.\n")

    def since_root(self):
        root = temp_dir()
        self.addCleanup(lambda: remove(root))
        (root / "CHANGELOG.md").write_text(self.SINCE_LOG, encoding="utf-8")
        return root

    def test_whats_new_since_lists_newer_sections(self):
        root = self.since_root()
        before = snapshot(root)
        out = help_ask.news_since("2.0.0-alpha.9", root=root)
        self.assertEqual([row["version"] for row in out["versions"]], ["2.1.0", "2.0.0", "2.0.0-alpha.10"])
        self.assertEqual([row["cite"].rsplit("/", 1)[-1] for row in out["versions"]],
                         ["CHANGELOG.md:3", "CHANGELOG.md:11", "CHANGELOG.md:15"])
        text = out["text"]
        self.assertLess(text.index("The minor release."), text.index("The release."))
        self.assertLess(text.index("The release."), text.index("Alpha ten."))
        self.assertNotIn("hidden", text)
        self.assertNotIn("Alpha nine.", text)
        self.assertIn(f"2.1.0 (2027-02-01) (`{out['versions'][0]['cite']}`):", text)
        self.assertIn(words.REMINDER, text)
        self.assertFalse(out["wrote"])
        self.assertEqual(snapshot(root), before)
        # x.y is x.y.0, and a pre-release comes before its release.
        self.assertEqual([row["version"] for row in help_ask.news_since("1.9", root=root)["versions"]],
                         ["2.1.0", "2.0.0", "2.0.0-alpha.10", "2.0.0-alpha.9", "1.9.2"])
        self.assertEqual([row["version"] for row in help_ask.news_since("2.0", root=root)["versions"]], ["2.1.0"])
        self.assertEqual([row["version"] for row in help_ask.news_since("2.0.0-alpha.10", root=root)["versions"]],
                         ["2.1.0", "2.0.0"])
        # The real changelog, through the guide word the skill runs: newest first, each with its cite.
        real = help_ask.guide_word(root, ["news", "since", "2.0.0-alpha.44"])
        self.assertEqual([row["version"] for row in real["versions"]][-2:], ["2.0.0-alpha.46", "2.0.0-alpha.45"])
        self.assertTrue(all(row["cite"].startswith("CHANGELOG.md:") for row in real["versions"]))
        self.assertIn("since", words.word("help", "whats-new").options)

    def test_whats_new_since_newest_says_nothing_newer(self):
        root = self.since_root()
        out = help_ask.news_since("2.1.0", root=root)
        self.assertEqual(out["versions"], [])
        self.assertIn("Nothing in the changelog is newer than 2.1.0. Newest: 2.1.0.", out["text"])
        self.assertEqual(help_ask.news_since("3.0", root=root)["versions"], [])

    def test_whats_new_since_bad_version_refused(self):
        root = self.since_root()
        for bad in ("2", "two", "2.0.x", "2.0-alpha.1", "v2.0", "2.0.0-", "2.0.0-alpha..1", ""):
            with self.subTest(version=bad):
                with self.assertRaises(EngineError) as caught:
                    help_ask.news_since(bad, root=root)
                self.assertIn("since takes a version such as", caught.exception.message)
        with self.assertRaises(EngineError) as caught:
            help_ask.guide_word(root, ["news", "since"])
        self.assertIn("news since takes one version", caught.exception.message)

    def test_reminder_in_help(self):
        root = temp_dir()
        self.addCleanup(lambda: remove(root))
        for out in (help_ask.ask("ready check"), help_ask.skills_text(), help_ask.names_text(), help_ask.news()):
            self.assertIn(words.REMINDER, out["text"])
        text = (SKILL / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn(words.REMINDER, text)
        for row in words.rows("help"):
            self.assertEqual(row.built, "2.0.0-alpha.43")
            self.assertIn(f"`{row.word}", text)
        # Every help word reads only: no project is needed and nothing is written.
        shown = json.loads(run("guide", "skills", cwd=root).stdout)
        self.assertFalse(shown["wrote"])
        self.assertEqual(sorted(path.name for path in root.iterdir()), [])


class KitRootCites(unittest.TestCase):
    """2.0.0-alpha.48 (1.2): ask-kit cites from the kit root, so a swapped root cites README.md, not v2/README.md."""

    def test_ask_kit_cites_from_kit_root(self):
        root = temp_dir()
        self.addCleanup(lambda: remove(root))
        (root / "README.md").write_text("# kit\n", encoding="utf-8")
        self.assertEqual(help_ask._shown(root / "README.md", root), "README.md")
        self.assertEqual(help_ask._shown(V2 / "CHANGELOG.md", V2), "CHANGELOG.md")
        out = help_ask.ask("park a spec")
        for answer in out["answers"]:
            rel = answer["cite"].rsplit(":", 1)[0]
            self.assertFalse(rel.startswith(V2.name + "/"), rel)
            self.assertTrue((V2 / rel).is_file() or rel.startswith("~/"), rel)


if __name__ == "__main__":
    unittest.main()
