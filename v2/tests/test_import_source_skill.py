"""The thin import of source changes (2.0.0-alpha.15; add-to-sot import-changes since 2.0.0-alpha.27): a decision
tree that loads one branch at a time."""

from __future__ import annotations

import re
import unittest

import support  # noqa: F401  puts v2/ on sys.path before crav1_2 imports
from crav1_2 import names as kit_names  # noqa: E402

SKILL = support.V2 / "skills" / f"{kit_names.SKILL_PREFIX}add-to-sot"
TREE = SKILL / "references" / "import-changes.md"
WORDS = ["compare.md", "guess.md", "include.md", "no-plan.md", "no-spec.md", "rewritten.md", "signal.md",
         "start.md"]
BRANCHES = ["import-changes-" + name for name in WORDS]
DESCRIPTION = ("imports committed changes made in the source outside the kit, such as code, build, test and CI/CD "
               "files, config and dependency files, documents in the source tree and product binaries, and records "
               "each one as an entry in the SoT that points at its commit. It links the entries to specs and flags "
               "disagreements as questions.")


class SkillText(unittest.TestCase):
    def test_the_skill_is_thin_and_loads_only_named_branches(self):
        text = TREE.read_text(encoding="utf-8")
        self.assertLessEqual(len(text.encode("utf-8")), 3000)
        self.assertIn("# import-changes", text)
        self.assertIn(DESCRIPTION, " ".join(text.split()))
        self.assertIn("`references/import-changes.md`", (SKILL / "SKILL.md").read_text(encoding="utf-8"))
        self.assertIn("**What is imported:**", text)
        self.assertIn("**How it is stored:**", text)
        self.assertIn("Never edit a spec. Never commit.", text)
        self.assertIn("Do not pipe or redirect the engine output", text)
        self.assertEqual(sorted(path.name for path in (SKILL / "references").iterdir()
                                if path.name.startswith("import-changes-")), BRANCHES)
        self.assertEqual(sorted(set(re.findall(r"`([\w-]+\.md)`", text))), WORDS)
        self.assertEqual(len(re.findall(r"(?m)^Next:|`Next: ", text)), 1)

    def test_branches_stay_small_and_hold_no_names_or_links(self):
        for name in BRANCHES:
            data = (SKILL / "references" / name).read_bytes()
            self.assertLessEqual(len(data), 6 * 1024, name)
            self.assertNotRegex(data.decode("utf-8"), r"\]\((?!https?:)[^)]+\)", name)

    def test_the_scan_names_the_same_branches(self):
        source = (support.V2 / "crav1_2" / "source_scan.py").read_text(encoding="utf-8")
        named = set(re.findall(r'(?:load\.append\(|"load": \[)"([\w-]+\.md)"', source))
        self.assertTrue(named <= set(WORDS), named - set(WORDS))
        self.assertEqual(named, set(WORDS) - {"include.md", "signal.md"})

    def test_install_lists_and_installs_the_skill(self):
        import install  # noqa: PLC0415  v2/install.py

        names = {rel for rel, _data in install.payloads(support.V2)}
        self.assertIn(f".claude/skills{kit_names.COMMAND_PREFIX}add-to-sot/references/import-changes.md", names)
        self.assertIn(f".claude/skills{kit_names.COMMAND_PREFIX}add-to-sot/references/import-changes-compare.md", names)
        self.assertIn(f"{kit_names.CURSOR_PLUGIN}/skills{kit_names.COMMAND_PREFIX}add-to-sot/references/import-changes.md", names)

    def test_help_names_the_skill(self):
        text = (support.V2 / "skills" / f"{kit_names.SKILL_PREFIX}help" / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("`import-changes`", text)


if __name__ == "__main__":
    unittest.main()
