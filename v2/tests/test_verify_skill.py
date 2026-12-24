"""The verify skill (2.0.0-alpha.24; C099 to C104, C042; decision N).

A decision tree on the first word that loads one reference. Verify and fix run one fresh worker per task; the
skill never ticks a task and never edits spec.md by hand.
"""

from __future__ import annotations

import json
import re
import unittest

import support  # noqa: F401  puts v2/ on sys.path before crav1_2 imports
from support import V2, remove, temp_dir

from crav1_2 import names
from test_build_skill import negated
from test_install import run
from test_ship_skill import kit_lint

SKILL = V2 / "skills" / f"{names.SKILL_PREFIX}verify"
# 2.0.0-alpha.28: the final word; fix and bug moved to the build skill's fix-item and fix-bug.
WORDS = ["verify-tasks", "suggest-tests", "explore-test"]  # the two later words: 2.0.0-alpha.38
REFERENCES = sorted(f"{word}.md" for word in WORDS)


def texts() -> dict[str, str]:
    files = {"SKILL.md": (SKILL / "SKILL.md").read_text(encoding="utf-8")}
    for path in sorted((SKILL / "references").iterdir()):
        files[f"references/{path.name}"] = path.read_text(encoding="utf-8")
    return files


class SkillText(unittest.TestCase):
    def test_the_tree_names_every_reference_and_only_those(self):
        text = (SKILL / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn(f"name: {names.SKILL_PREFIX}verify\n", text)
        named = sorted(set(re.findall(r"`references/([\w-]+\.md)`", text)))
        self.assertEqual(named, REFERENCES)
        self.assertEqual(sorted(path.name for path in (SKILL / "references").iterdir()), REFERENCES)
        for word in WORDS:
            self.assertIn(f"| `{word}` | `references/{word}.md` |", text)
        self.assertIn("A bare slug means `verify-tasks`.", text)
        self.assertIn("Any other word, or none: run `python -X utf8 -m crav1_2 words card verify plain`", text)
        self.assertIn(f"`{names.COMMAND_PREFIX}build fix-item <slug>`", text)
        self.assertIn(f"`{names.COMMAND_PREFIX}build fix-bug <slug> \"<bug>\"`", text)
        self.assertEqual(sorted(path.name for path in SKILL.iterdir()), ["SKILL.md", "references"])

    def test_sizes_and_the_load_size_check(self):
        lint = kit_lint()
        for name in REFERENCES:
            size = (SKILL / "references" / name).stat().st_size
            self.assertLessEqual(size, 6 * 1024, name)
        files = lint.read_first_files(str(SKILL))
        self.assertEqual(files, ["SKILL.md"])
        self.assertLessEqual(sum((SKILL / name).stat().st_size for name in files) + 6 * 1024, 15 * 1024)

    def test_no_literal_folder_no_links_no_next_line_no_tool_calls(self):
        for name, text in texts().items():
            with self.subTest(file=name):
                self.assertNotIn(names.DEFAULT_PROJECT_DIR, text)
                self.assertNotRegex(text, r"\]\((?!https?:)[^)]+\)")
                self.assertNotRegex(text, r"(?m)^Next:")
                self.assertNotRegex(text, r"`(?:git|gh|az|podman|docker|crav1-run) ")
        self.assertIn(names.PROJECT_DIR_TOKEN, texts()["SKILL.md"])

    def test_the_fresh_worker_rule(self):
        files = texts()
        self.assertIn("**One fresh worker per task.**", files["SKILL.md"])
        self.assertIn("No sub-agents here.", files["SKILL.md"])
        self.assertIn("verify only one task in the chat", files["SKILL.md"])
        fix = (V2 / "skills" / f"{names.SKILL_PREFIX}build" / "references" / "fix-item.md").read_text(encoding="utf-8")
        for name, text in (("references/verify-tasks.md", files["references/verify-tasks.md"]), ("fix-item", fix)):
            with self.subTest(file=name):
                self.assertIn("fresh worker", text)
                self.assertIn("`build handover show <slug> <T>`", text)
                self.assertIn("`build handover check <path>`", text)
                self.assertIn("five-field handover", text)
        self.assertIn("writes nothing to the log", files["references/verify-tasks.md"])
        self.assertIn("One item per worker and per turn", fix)

    def test_never_tells_the_skill_to_tick_a_task_or_edit_the_spec(self):
        bad = re.compile(r"\b(tick (the|a|each|every) task|build tick|edit\w* `?spec\.md`?)", re.IGNORECASE)
        for name, text in texts().items():
            for found in bad.finditer(text):
                with self.subTest(file=name, at=found.start()):
                    before = text[max(0, found.start() - 120):found.start()]
                    self.assertTrue(negated(text, found.start()) or re.search(r"only after|after the merge|"
                                                                              r"after its pull request", before
                                                                              + text[found.start():found.end() + 40]),
                                    f"{name}: {found.group(0)}")
        # 2.0.0-alpha.38 (owner decision point 6): the verified row ticks; the merge tick is the safety net.
        self.assertIn("**A verified row ticks; never edit the spec.**", texts()["SKILL.md"])

    def test_each_word_follows_the_plan(self):
        files = texts()
        verify = files["references/verify-tasks.md"]
        for needle in ("`verify deps <slug>`", "podman first, then docker", "**start**", "**skip**", "**stop**",
                       "`Skipped tests`", "never to verified", "`verify show <slug>`", "one closing question for the "
                       "whole batch", "`verify tick-acceptance <slug>`", "`verify next <slug>`", "not an event"):
            self.assertIn(needle, verify)

    def test_help_and_manifest_name_the_skill_and_the_words(self):
        help_text = (V2 / "skills" / f"{names.SKILL_PREFIX}help" / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn(f"`{names.COMMAND_PREFIX}verify`", help_text)
        self.assertIn("`verify show|record|next|deps|tick-acceptance|fix|bug|after-build|suggest|explore <slug>`",
                      help_text)
        manifest = json.loads((V2 / "cursor-plugin" / "plugin.json").read_text(encoding="utf-8"))
        self.assertIn("verify", manifest["description"])


class Install(unittest.TestCase):
    def setUp(self):
        self.home = temp_dir()
        self.addCleanup(lambda: remove(self.home))

    def test_installed_for_cursor_and_claude_with_the_token_filled(self):
        done = run(self.home, "install")
        self.assertEqual(done.returncode, 0, done.stderr)
        skill = f"{names.SKILL_PREFIX}verify"
        for rel in ["SKILL.md", *(f"references/{name}" for name in REFERENCES)]:
            claude = self.home / names.CLAUDE_SKILLS / skill / rel
            cursor = self.home / names.CURSOR_PLUGIN / "skills" / skill / rel
            with self.subTest(file=rel):
                self.assertEqual(claude.read_bytes(), cursor.read_bytes())
                installed = claude.read_text(encoding="utf-8")
                self.assertNotIn(names.PROJECT_DIR_TOKEN, installed)
                self.assertEqual(installed, names.fill((SKILL / rel).read_text(encoding="utf-8")))


class VerifyDoc(unittest.TestCase):
    def test_verify_doc_says_a_passing_row_ticks(self):
        # 2.0.0-alpha.49 (2.8): verify record ticks the task on a passing row and unticks it on a later failed or
        # unverified row (verify.tick_events); the doc no longer says it never ticks.
        text = (V2 / "docs" / "verify.md").read_text(encoding="utf-8")
        row = next(line for line in text.splitlines() if line.startswith("| `verify record "))
        self.assertIn("A passing row ticks the task (`task.ticked seen: verify`)", row)
        self.assertIn("a later failed or unverified row unticks it while its branch is not merged", row)
        self.assertNotIn("never ticks", text)
        self.assertNotIn("tick only after the merge", text)


if __name__ == "__main__":
    unittest.main()
