"""The thin /crav1-2-starter skill (2.0.0-alpha.14): a decision tree that loads one branch at a time."""

from __future__ import annotations

import re
import unittest

import support  # noqa: F401  puts v2/ on sys.path before crav1_2 imports

SKILL = support.V2 / "skills" / "crav1-2-starter"
BRANCHES = ["binaries.md", "code.md", "decisions.md", "documents.md", "people-data.md", "rerun.md", "two-pass.md"]


class SkillText(unittest.TestCase):
    def test_the_skill_is_thin_and_loads_only_named_branches(self):
        text = (SKILL / "SKILL.md").read_text(encoding="utf-8")
        self.assertLessEqual(len(text.encode("utf-8")), 3000)
        self.assertIn("name: crav1-2-starter", text)
        self.assertIn("Ask nothing first.", text)
        self.assertIn("Do not pipe or redirect the engine output", text)
        self.assertEqual(sorted(path.name for path in SKILL.iterdir()), ["SKILL.md", "references"])
        self.assertEqual(sorted(path.name for path in (SKILL / "references").iterdir()), BRANCHES)
        self.assertEqual(sorted(set(re.findall(r"`([\w-]+\.md)`", text))), BRANCHES)
        self.assertNotIn("references/", re.sub(r"from `references/`", "", text))
        self.assertIn("/crav1-2-add-to-sot", text)
        self.assertEqual(len(re.findall(r"(?m)^Next:|`Next: ", text)), 1)

    def test_branches_stay_small_and_hold_no_names(self):
        for name in BRANCHES:
            data = (SKILL / "references" / name).read_bytes()
            self.assertLessEqual(len(data), 6 * 1024, name)
            self.assertNotRegex(data.decode("utf-8"), r"\]\((?!https?:)[^)]+\)", name)

    def test_the_scan_names_the_same_branches(self):
        from crav1_2 import starter_scan  # noqa: PLC0415

        source = (support.V2 / "crav1_2" / "starter_scan.py").read_text(encoding="utf-8")
        named = set(re.findall(r'load\.append\("([\w-]+\.md)"\)', source))
        self.assertTrue(named <= set(BRANCHES))
        self.assertTrue(starter_scan.people_finds("") == [])

    def test_install_lists_and_installs_the_skill(self):
        import install  # noqa: PLC0415  v2/install.py

        names = {rel for rel, _data in install.payloads(support.V2)}
        self.assertIn(".claude/skills/crav1-2-starter/SKILL.md", names)
        self.assertIn(".claude/skills/crav1-2-starter/references/people-data.md", names)
        self.assertIn(".cursor/plugins/local/crav1-2/skills/crav1-2-starter/SKILL.md", names)

    def test_help_names_the_starter(self):
        text = (support.V2 / "skills" / "crav1-2-help" / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("`/crav1-2-starter`", text)


if __name__ == "__main__":
    unittest.main()
