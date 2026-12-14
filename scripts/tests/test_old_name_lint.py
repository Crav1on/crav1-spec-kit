"""Kit lint's old-name check (2.0.0-alpha.21): engine code and v2/install.py
never spell the kit 2.0 project folder or skill prefix outside
v2/crav1_2/names.py.

Synthetic kit trees in a temporary folder, plus one run on this checkout.
"""
from __future__ import annotations

import importlib.util
import sys
import tempfile
import unittest
from pathlib import Path

sys.dont_write_bytecode = True

ROOT = Path(__file__).resolve().parents[2]
KIT_LINT = ROOT / "scripts/kit-lint.py"


def load_lint():
    spec = importlib.util.spec_from_file_location("kit_lint_old_names", KIT_LINT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


LINT = load_lint()
OLD_DIR = "." + "crav1-2"
OLD_PREFIX = "crav1-2" + "-"


class OldNameLintTest(unittest.TestCase):
    def kit(self, files):
        folder = Path(tempfile.mkdtemp())
        self.addCleanup(lambda: __import__("shutil").rmtree(folder, ignore_errors=True))
        for rel, text in files.items():
            path = folder / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")
        return str(folder)

    def test_this_checkout_is_clean(self):
        self.assertEqual(LINT.old_name_problems(str(ROOT)), [])

    def test_folder_name_in_engine_code_fails(self):
        kit = self.kit({"v2/crav1_2/repo.py": f'EVENTS = "{OLD_DIR}/events.jsonl"\n'})
        problems = LINT.old_name_problems(kit)
        self.assertEqual(len(problems), 1)
        self.assertIn("v2/crav1_2/repo.py:1", problems[0])

    def test_prefix_in_install_fails(self):
        kit = self.kit({"v2/install.py": f'SKILL = "{OLD_PREFIX}help"\n'})
        self.assertEqual(len(LINT.old_name_problems(kit)), 1)

    def test_names_module_is_allowed(self):
        kit = self.kit({
            "v2/crav1_2/names.py": f'PROJECT_DIR = "{OLD_DIR}"\nSKILL_PREFIX = "{OLD_PREFIX}"\n',
            "v2/CHANGELOG.md": f"{OLD_DIR}\n",
            "v2/docs/parity-ledger.md": f"{OLD_DIR}\n",
            f"v2/skills/{OLD_PREFIX}help/SKILL.md": "name\n",
        })
        self.assertEqual(LINT.old_name_problems(kit), [])

    def test_other_names_pass(self):
        kit = self.kit({"v2/crav1_2/a.py": 'MARK = "crav1-2:item"\nONE_X = ".crav1/todos.md"\nPKG = "crav1_2"\n'})
        self.assertEqual(LINT.old_name_problems(kit), [])


if __name__ == "__main__":
    unittest.main()
