"""The /crav1-2-ship skill (2.0.0-alpha.22): a decision tree on the first word that loads one reference."""

from __future__ import annotations

import importlib.util
import json
import re
import unittest

import support  # noqa: F401  puts v2/ on sys.path before crav1_2 imports
from support import REPO, V2, remove, temp_dir

from crav1_2 import names
from test_install import run

SKILL = V2 / "skills" / f"{names.SKILL_PREFIX}ship"
# commit.md moved to the commit skill (2.0.0-alpha.28); release.md holds release-pr and show-promotion (2.0.0-alpha.30);
# boards.md holds sync-boards (2.0.0-alpha.45).
REFERENCES = ["boards.md", "branch.md", "merge.md", "pr.md", "release.md"]


def kit_lint():
    spec = importlib.util.spec_from_file_location("kit_lint_for_ship", REPO / "scripts" / "kit-lint.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class SkillText(unittest.TestCase):
    def test_the_tree_names_every_reference_and_only_those(self):
        text = (SKILL / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn(f"name: {names.SKILL_PREFIX}ship", text)
        named = sorted(set(re.findall(r"`references/([\w-]+\.md)`", text)))
        present = sorted(path.name for path in (SKILL / "references").iterdir())
        self.assertEqual(named, REFERENCES)
        self.assertEqual(present, REFERENCES)
        for word in ("new-branch", "catch-up", "open-pr", "merge-pr", "tidy-up", "release-pr", "from-branch",
                     "keep-branch", "merge-anyway", "on-branch", "for-release", "sync-boards", "suggest-only",
                     "with-tasks", "pick-where", "pull-changes"):
            self.assertRegex(text, rf"`{word}[` ]")
        self.assertIn("Do not ask which word it was.", text)
        self.assertEqual(sorted(path.name for path in SKILL.iterdir()), ["SKILL.md", "references"])

    def test_sizes_and_the_load_size_check(self):
        for name in REFERENCES:
            self.assertLessEqual(len((SKILL / "references" / name).read_bytes()), 6 * 1024, name)
        self.assertLessEqual(len((SKILL / "SKILL.md").read_bytes()), 15 * 1024)
        # The kit lint's own load-size rule (its walk covers the 1.x tree), applied to this skill's folder.
        lint = kit_lint()
        for name in REFERENCES:
            self.assertLessEqual((SKILL / "references" / name).stat().st_size, lint.REF_MAX, name)
        files = lint.read_first_files(str(SKILL))
        self.assertIn("SKILL.md", files)
        self.assertLessEqual(sum((SKILL / name).stat().st_size for name in files), lint.READ_FIRST_MAX)

    def test_no_literal_folder_no_links_no_next_line_and_no_tool_calls(self):
        for path in [SKILL / "SKILL.md", *(SKILL / "references").iterdir()]:
            text = path.read_text(encoding="utf-8")
            with self.subTest(file=path.name):
                self.assertNotIn(names.DEFAULT_PROJECT_DIR, text)
                self.assertNotRegex(text, r"\]\((?!https?:)[^)]+\)")
                self.assertNotRegex(text, r"(?m)^Next:")
                self.assertNotRegex(text, r"`(?:git|gh|az) ")
                self.assertNotIn("--squash", text)
        self.assertIn(names.PROJECT_DIR_TOKEN, (SKILL / "SKILL.md").read_text(encoding="utf-8"))

    def test_help_names_the_skill_and_the_words(self):
        text = (V2 / "skills" / f"{names.SKILL_PREFIX}help" / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn(f"`{names.COMMAND_PREFIX}ship`", text)
        self.assertIn("`task-add <slug>", text)
        self.assertIn("`ship branch|catch-up|pr|merge|tidy <slug>`", text)
        self.assertIn("`commit [<slug>] files <path>... message \"<text>\" [and-push]`", text)


class Install(unittest.TestCase):
    def setUp(self):
        self.home = temp_dir()
        self.addCleanup(lambda: remove(self.home))

    def test_installed_for_cursor_and_claude_with_the_token_filled(self):
        done = run(self.home, "install")
        self.assertEqual(done.returncode, 0, done.stderr)
        json.loads(done.stdout)
        skill = f"{names.SKILL_PREFIX}ship"
        for rel in ["SKILL.md", *(f"references/{name}" for name in REFERENCES)]:
            claude = self.home / names.CLAUDE_SKILLS / skill / rel
            cursor = self.home / names.CURSOR_PLUGIN / "skills" / skill / rel
            with self.subTest(file=rel):
                self.assertEqual(claude.read_bytes(), cursor.read_bytes())
                installed = claude.read_text(encoding="utf-8")
                self.assertNotIn(names.PROJECT_DIR_TOKEN, installed)
                source = (SKILL / rel).read_text(encoding="utf-8")
                self.assertEqual(installed, names.fill(source))
        self.assertIn(f"~/{names.PROJECT_DIR}/engine", (self.home / names.CLAUDE_SKILLS / skill / "SKILL.md")
                      .read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
