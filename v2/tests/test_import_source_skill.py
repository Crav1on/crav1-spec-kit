"""The thin /crav1-2-import-source-changes skill (2.0.0-alpha.15): a decision tree that loads one branch at a time."""

from __future__ import annotations

import re
import unittest

import support  # noqa: F401  puts v2/ on sys.path before crav1_2 imports

SKILL = support.V2 / "skills" / "crav1-2-import-source-changes"
BRANCHES = ["compare.md", "guess.md", "include.md", "no-plan.md", "no-spec.md", "rewritten.md", "signal.md",
            "start.md"]
DESCRIPTION = ("Imports committed changes made in the source outside the kit, such as code, build, test and CI/CD "
               "files, config and dependency files, documents in the source tree and product binaries, and records "
               "each one as an entry in the SoT that points at its commit. Links the entries to specs and flags "
               "disagreements as questions.")


class SkillText(unittest.TestCase):
    def test_the_skill_is_thin_and_loads_only_named_branches(self):
        text = (SKILL / "SKILL.md").read_text(encoding="utf-8")
        self.assertLessEqual(len(text.encode("utf-8")), 3000)
        self.assertIn("name: crav1-2-import-source-changes", text)
        front = text.split("---")[1]
        described = " ".join(front.split("description: >-", 1)[1].split())
        self.assertEqual(described, DESCRIPTION)
        self.assertIn("**What is imported:**", text)
        self.assertIn("**How it is stored:**", text)
        self.assertIn("Never edit a spec. Never commit.", text)
        self.assertIn("Do not pipe or redirect the engine output", text)
        self.assertEqual(sorted(path.name for path in SKILL.iterdir()), ["SKILL.md", "references"])
        self.assertEqual(sorted(path.name for path in (SKILL / "references").iterdir()), BRANCHES)
        self.assertEqual(sorted(set(re.findall(r"`([\w-]+\.md)`", text))), BRANCHES)
        self.assertEqual(len(re.findall(r"(?m)^Next:|`Next: ", text)), 1)

    def test_branches_stay_small_and_hold_no_names_or_links(self):
        for name in BRANCHES:
            data = (SKILL / "references" / name).read_bytes()
            self.assertLessEqual(len(data), 6 * 1024, name)
            self.assertNotRegex(data.decode("utf-8"), r"\]\((?!https?:)[^)]+\)", name)

    def test_the_scan_names_the_same_branches(self):
        source = (support.V2 / "crav1_2" / "source_scan.py").read_text(encoding="utf-8")
        named = set(re.findall(r'(?:load\.append\(|"load": \[)"([\w-]+\.md)"', source))
        self.assertTrue(named <= set(BRANCHES), named - set(BRANCHES))
        self.assertEqual(named, set(BRANCHES) - {"include.md", "signal.md"})

    def test_install_lists_and_installs_the_skill(self):
        import install  # noqa: PLC0415  v2/install.py

        names = {rel for rel, _data in install.payloads(support.V2)}
        self.assertIn(".claude/skills/crav1-2-import-source-changes/SKILL.md", names)
        self.assertIn(".claude/skills/crav1-2-import-source-changes/references/compare.md", names)
        self.assertIn(".cursor/plugins/local/crav1-2/skills/crav1-2-import-source-changes/SKILL.md", names)

    def test_help_names_the_skill(self):
        text = (support.V2 / "skills" / "crav1-2-help" / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("`/crav1-2-import-source-changes`", text)


if __name__ == "__main__":
    unittest.main()
