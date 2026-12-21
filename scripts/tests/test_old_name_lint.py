"""Kit lint's old-name check (2.0.0-alpha.21): engine code and v2/install.py
never spell the kit 2.0 project folder or skill prefix outside
v2/crav1_2/names.py. The content-root check (2.0.0-alpha.25): engine code,
the installer, 2.0 skills and agents, and 2.0 tests never spell an old content
path outside v2/crav1_2/names.py.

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


class KitTrees(unittest.TestCase):
    def kit(self, files):
        folder = Path(tempfile.mkdtemp())
        self.addCleanup(lambda: __import__("shutil").rmtree(folder, ignore_errors=True))
        for rel, text in files.items():
            path = folder / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")
        return str(folder)


class OldNameLintTest(KitTrees):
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


OLD_SPECS = "docs/" + "specs"
OLD_SYSTEM = "docs/" + "system"
OLD_ARCH = "docs/" + "architecture"
OLD_SOT = "s" + "ot/"


class ContentRootLintTest(KitTrees):
    """2.0.0-alpha.25: engine code, the installer, 2.0 skills and agents, and 2.0 tests name content paths
    through v2/crav1_2/names.py or paths.py, never as an old content path."""

    def test_this_checkout_is_clean(self):
        self.assertEqual(LINT.content_root_problems(str(ROOT)), [])

    def test_each_old_path_fails_in_each_scope(self):
        cases = {
            "v2/crav1_2/a.py": f'ROOT = "{OLD_SPECS}/x"\n',
            "v2/crav1_2/templates/b.md": f"See {OLD_SYSTEM}/adr.\n",
            "v2/install.py": f'if rel.startswith("{OLD_SOT}"):\n',
            "v2/skills/crav1-2-help/SKILL.md": f"Writes `{OLD_ARCH}/spec.md`.\n",
            "v2/agents/crav1-2-sample-agent.md": f"Never edit the `{OLD_SOT}` views.\n",
            "v2/tests/test_sample.py": f'COPY = "{OLD_SOT}originals/a.md"\n',
        }
        problems = LINT.content_root_problems(self.kit(cases))
        self.assertEqual(sorted(problem.split(":")[0] for problem in problems), sorted(cases))

    def test_new_paths_names_module_and_outside_scope_pass(self):
        kit = self.kit({
            "v2/crav1_2/names.py": f'LEGACY_1X_SPECS = "{OLD_SPECS}"\nREFUSED = ("{OLD_SOT[:-1]}",)\n',
            "v2/crav1_2/a.py": 'SOT = f"{CONTENT_ROOT}/sot/index.md"\nKIND = "sot"\n',
            "v2/skills/crav1-2-add-to-sot/SKILL.md": "One note under `crav1/sot/`; see add-to-sot/ and show_sot/.\n",
            "v2/tests/test_sample.py": 'PAGE = f"{SOT}/index.md"\n',
            "v2/CHANGELOG.md": f"{OLD_SPECS} moved.\n",
            "v2/docs/flows/views.md": f"{OLD_SOT} moved.\n",
            ".cursor/skills/crav1/crav1-help/SKILL.md": f"{OLD_SPECS}/<slug>/\n",
        })
        self.assertEqual(LINT.content_root_problems(kit), [])


if __name__ == "__main__":
    unittest.main()
