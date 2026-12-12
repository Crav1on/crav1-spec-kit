"""The thin /crav1-2-starter skill (2.0.0-alpha.14; reworked 2.0.0-alpha.18): a decision tree that loads one
reference at a time."""

from __future__ import annotations

import importlib.util
import re
import unittest

import support  # noqa: F401  puts v2/ on sys.path before crav1_2 imports

SKILL = support.V2 / "skills" / "crav1-2-starter"
BRANCHES = ["addresses.md", "binaries.md", "candidates.md", "decisions.md", "documents.md", "judge.md", "rerun.md",
            "two-pass.md"]
LINT = support.V2.parent / "scripts" / "kit-lint.py"


def kit_lint():
    spec = importlib.util.spec_from_file_location("kit_lint_for_starter", LINT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class SkillText(unittest.TestCase):
    def setUp(self):
        self.text = (SKILL / "SKILL.md").read_text(encoding="utf-8")

    def test_the_skill_is_a_thin_decision_tree(self):
        self.assertLessEqual(len(self.text.encode("utf-8")), 3000)
        self.assertIn("name: crav1-2-starter", self.text)
        self.assertIn("Ask nothing first.", self.text)
        self.assertIn("Never commit.", self.text)
        self.assertIn("Do not pipe or redirect the engine output", self.text)
        self.assertIn("Before the yes:", self.text)
        self.assertIn("**Write this plan?** `yes (Recommended)`", self.text)
        self.assertIn("cited in place by\n  path, commit and SHA-256 unless judged worth storing", self.text)
        self.assertEqual(sorted(path.name for path in SKILL.iterdir()), ["SKILL.md", "references"])
        self.assertIn("/crav1-2-add-to-sot", self.text)
        self.assertEqual(len(re.findall(r"(?m)^Next:|`Next: ", self.text)), 1)

    def test_every_reference_in_the_tree_exists_and_none_is_unreachable(self):
        tree = self.text.split("```\n", 2)[1]
        named = re.findall(r"references/([\w-]+\.md)", tree)
        self.assertEqual(sorted(named), BRANCHES)
        self.assertEqual(sorted(path.name for path in (SKILL / "references").iterdir()), BRANCHES)
        self.assertEqual(re.findall(r"references/[\w-]+\.md", self.text.replace(tree, "")), [])
        self.assertRegex(tree, r"judge +-> references/judge\.md +\(always, after the scan\)")

    def test_every_load_word_the_engine_returns_is_a_reference(self):
        words = set()
        for module in ("starter_scan.py", "starter_apply.py"):
            source = (support.V2 / "crav1_2" / module).read_text(encoding="utf-8")
            for line in source.splitlines():
                if "load" in line:  # the load lists, not a temp file name
                    words |= set(re.findall(r'"([\w-]+\.md)"', line))
        self.assertEqual(words, {"judge.md", "binaries.md", "rerun.md", "candidates.md", "addresses.md"})
        for word in words:
            self.assertTrue((SKILL / "references" / word).is_file(), word)

    def test_references_stay_small_and_the_read_first_list_is_under_15_kb(self):
        for name in BRANCHES:
            data = (SKILL / "references" / name).read_bytes()
            self.assertLessEqual(len(data), 6 * 1024, name)
            self.assertNotRegex(data.decode("utf-8"), r"\]\((?!https?:)[^)]+\)", name)
        lint = kit_lint()
        files = lint.read_first_files(str(SKILL))
        self.assertEqual(files, ["SKILL.md"])
        self.assertLessEqual(sum((SKILL / name).stat().st_size for name in files), lint.READ_FIRST_MAX)

    def test_judge_rules_are_decisions_never_lists_of_extensions_or_names(self):
        judge = (SKILL / "references" / "judge.md").read_text(encoding="utf-8")
        for line in judge.splitlines():
            self.assertLess(len(re.findall(r"(?<![\w/])\.[a-z][a-z0-9]{0,6}\b", line)), 3, line)
        # The three rules, in spirit: the decision, what to record, what to do when unsure.
        for words in ("Cite by default.", "When unsure, cite.", "one-line reason",
                      "One note per thing a reader would look up", "Write anything you inferred as a guess",
                      "A decision needs a stated pick and a stated reason"):
            self.assertIn(words, judge)
        candidates = (SKILL / "references" / "candidates.md").read_text(encoding="utf-8")
        for words in ("**A suspected secret.**", "`secret`", "`not-secret`", "If you cannot tell, give no answer.",
                      "cited instead", "Never write a secret value anywhere"):
            self.assertIn(words, candidates)

    def test_install_lists_and_installs_the_skill(self):
        import install  # noqa: PLC0415  v2/install.py

        names = {rel for rel, _data in install.payloads(support.V2)}
        self.assertIn(".claude/skills/crav1-2-starter/SKILL.md", names)
        for name in BRANCHES:
            self.assertIn(f".claude/skills/crav1-2-starter/references/{name}", names)
        self.assertNotIn(".claude/skills/crav1-2-starter/references/people-data.md", names)
        self.assertIn(".cursor/plugins/local/crav1-2/skills/crav1-2-starter/SKILL.md", names)

    def test_help_names_the_starter(self):
        text = (support.V2 / "skills" / "crav1-2-help" / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("`/crav1-2-starter`", text)
        self.assertIn("cites code and files in place", text)


if __name__ == "__main__":
    unittest.main()
