"""The thin starter (2.0.0-alpha.14; reworked 2.0.0-alpha.18; add-to-sot import-repo since 2.0.0-alpha.27): a
decision tree that loads one reference at a time."""

from __future__ import annotations

import importlib.util
import re
import unittest

import support  # noqa: F401  puts v2/ on sys.path before crav1_2 imports
from crav1_2 import names as kit_names  # noqa: E402

SKILL = support.V2 / "skills" / f"{kit_names.SKILL_PREFIX}add-to-sot"
TREE = SKILL / "references" / "import-repo.md"
WORDS = ["addresses.md", "binaries.md", "candidates.md", "decisions.md", "documents.md", "judge.md", "owner.md",
         "rerun.md", "two-pass.md"]
BRANCHES = ["import-repo-" + name for name in WORDS]
LINT = support.V2.parent / "scripts" / "kit-lint.py"


def kit_lint():
    spec = importlib.util.spec_from_file_location("kit_lint_for_starter", LINT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class SkillText(unittest.TestCase):
    def setUp(self):
        self.text = TREE.read_text(encoding="utf-8")

    def test_the_skill_is_a_thin_decision_tree(self):
        self.assertLessEqual(len(self.text.encode("utf-8")), 3600)
        self.assertIn("# import-repo", self.text)
        self.assertIn("`references/import-repo.md`", (SKILL / "SKILL.md").read_text(encoding="utf-8"))
        self.assertIn("Ask nothing first.", self.text)
        self.assertIn("Never commit.", self.text)
        self.assertIn("Do not pipe or redirect the engine output", self.text)
        self.assertIn("Before the yes:", self.text)
        self.assertIn("**Write this plan?** `yes (Recommended)`", self.text)
        self.assertIn("cited in place, at the commit read, unless judged worth storing", self.text)
        self.assertNotIn("SHA-256", self.text)  # cited files are pinned by the commit, not hashed (2.0.0-alpha.19)
        self.assertIn("repos list", self.text)
        self.assertEqual(sorted(path.name for path in SKILL.iterdir()), ["SKILL.md", "references"])
        self.assertIn(f"{kit_names.COMMAND_PREFIX}add-to-sot", self.text)
        self.assertEqual(len(re.findall(r"(?m)^Next:|`Next: ", self.text)), 1)

    def test_every_reference_in_the_tree_exists_and_none_is_unreachable(self):
        tree = self.text.split("```\n", 2)[1]
        named = re.findall(r"references/([\w-]+\.md)", tree)
        self.assertEqual(sorted(named), BRANCHES)
        self.assertEqual(sorted(path.name for path in (SKILL / "references").iterdir()
                                if path.name.startswith("import-repo-")), BRANCHES)
        self.assertEqual(re.findall(r"references/[\w-]+\.md", self.text.replace(tree, "")), [])
        self.assertRegex(tree, r"judge +-> references/import-repo-judge\.md +\(always, after the scan\)")

    def test_every_load_word_the_engine_returns_is_a_reference(self):
        words = set()
        for module in ("starter_scan.py", "starter_apply.py"):
            source = (support.V2 / "crav1_2" / module).read_text(encoding="utf-8")
            for line in source.splitlines():
                if "load" in line:  # the load lists, not a temp file name
                    words |= set(re.findall(r'"([\w-]+\.md)"', line))
        self.assertEqual(words, {"judge.md", "binaries.md", "rerun.md", "candidates.md", "addresses.md"})
        for word in words:
            self.assertTrue((SKILL / "references" / ("import-repo-" + word)).is_file(), word)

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
        judge = (SKILL / "references" / "import-repo-judge.md").read_text(encoding="utf-8")
        for line in judge.splitlines():
            self.assertLess(len(re.findall(r"(?<![\w/])\.[a-z][a-z0-9]{0,6}\b", line)), 3, line)
        # The three rules, in spirit: the decision, what to record, what to do when unsure. Since 2.0.0-alpha.19
        # the fallback has two parts: prose is stored, anything run, built or configured is cited.
        for words in ("When unsure about prose, store it.", "When unsure about anything run, built or configured, "
                      "cite it.", "Store prose that explains the system", "one-line reason",
                      "One note per thing a reader would look up", "Write anything you inferred as a guess",
                      "A decision needs a stated pick and a stated reason", "It owns no files."):
            self.assertIn(words, judge)
        self.assertNotIn("When unsure, cite.", judge)
        # The fields a know block and each passage shape take, and what starter check takes.
        for words in ('`{"heading": one line, "body": one line, "cites": [', '"repo": the repo name',
                      '"path": relative to the repo root', '"lines": "L10-L14" or "L12"', '"quote": one line word',
                      '`{"kind": "document", "who": a name for the document', "No `kind` or `who`",
                      "are different shapes", "it takes `path`, `lines` and `quote`", "never type one"):
            self.assertIn(words, judge)
        candidates = (SKILL / "references" / "import-repo-candidates.md").read_text(encoding="utf-8")
        for words in ("**A suspected secret.**", "`secret`", "`not-secret`", "If you cannot tell, give no answer.",
                      "cited instead", "Never write a secret value anywhere"):
            self.assertIn(words, candidates)

    def test_the_owner_and_two_pass_branches_each_say_when_they_apply(self):
        owner = (SKILL / "references" / "import-repo-owner.md").read_text(encoding="utf-8")
        two_pass = (SKILL / "references" / "import-repo-two-pass.md").read_text(encoding="utf-8")
        self.assertLess(len(owner.encode("utf-8")), 3 * 1024)
        self.assertIn("This applies only when the run says to answer the yes yourself", owner)
        self.assertIn("use `import-repo-two-pass.md` instead", owner)
        self.assertIn("This applies only when nobody can answer during the run and nobody is named to", two_pass)
        self.assertIn("use `import-repo-owner.md` instead", two_pass)
        for words in ("`not-secret`", "`not-personal`", "`keep once`", "`allow address`", "`allow range`", "`redact`",
                      "Leave an answer out only on purpose", "cited instead"):
            self.assertIn(words, owner)
        tree = self.text.split("```\n", 2)[1]
        self.assertRegex(tree, r"the run says to answer the yes yourself +-> references/import-repo-owner\.md")
        self.assertRegex(tree, r"nobody can answer and nobody is named to +-> references/import-repo-two-pass\.md")

    def test_the_skill_never_sends_the_model_into_a_script_owned_record(self):
        for path in [TREE, *sorted((SKILL / "references").glob("import-repo-*.md"))]:
            text = path.read_text(encoding="utf-8")
            for line in text.splitlines():
                if "repos.json" in line or "starter.json" in line:
                    self.assertRegex(line, r"[Nn]ever open", path.name)
        judge = (SKILL / "references" / "import-repo-judge.md").read_text(encoding="utf-8")
        self.assertIn("Run `repos list` to read the record.", judge)

    def test_install_lists_and_installs_the_skill(self):
        import install  # noqa: PLC0415  v2/install.py

        names = {rel for rel, _data in install.payloads(support.V2)}
        self.assertIn(f".claude/skills{kit_names.COMMAND_PREFIX}add-to-sot/references/import-repo.md", names)
        for name in BRANCHES:
            self.assertIn(f".claude/skills{kit_names.COMMAND_PREFIX}add-to-sot/references/{name}", names)
        self.assertNotIn(f".claude/skills{kit_names.COMMAND_PREFIX}add-to-sot/references/import-repo-people-data.md", names)
        self.assertIn(f"{kit_names.CURSOR_PLUGIN}/skills{kit_names.COMMAND_PREFIX}add-to-sot/references/import-repo.md", names)

    def test_help_names_the_starter(self):
        text = (support.V2 / "skills" / f"{kit_names.SKILL_PREFIX}help" / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("`import-repo [<paths>]`", text)
        self.assertIn("cites code and files in place", text)


if __name__ == "__main__":
    unittest.main()
