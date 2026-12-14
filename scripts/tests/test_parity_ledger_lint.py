"""Kit lint's parity ledger check: one Part per capability, and every
`ported` row names a test that exists under v2/tests/.

Synthetic ledgers in a temporary folder only.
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
    spec = importlib.util.spec_from_file_location("kit_lint_ledger", KIT_LINT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


LINT = load_lint()

TEST_FILE = '''import unittest


class Sample(unittest.TestCase):
    def test_one(self):
        pass


class Other(unittest.TestCase):
    def test_two(self):
        pass
'''

HEADER = (
    "| ID | Area | Capability | Status | Part | Record files | Functions | Rows |\n"
    "| --- | --- | --- | --- | --- | --- | ---: | --- |\n"
)
ROW_HEADER = (
    "| Function | 1.x skill | 1.x source | 2.0 home | Status | Note |\n"
    "| --- | --- | --- | --- | --- | --- |\n"
)


class LedgerCheck(unittest.TestCase):
    def kit(self, caps, rows):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        (root / "v2" / "docs").mkdir(parents=True)
        (root / "v2" / "tests").mkdir(parents=True)
        (root / "v2" / "tests" / "test_sample.py").write_text(TEST_FILE, encoding="utf-8")
        text = "# Ledger\n\n## Capabilities\n\n" + HEADER + caps + "\n## Function rows\n\n" + ROW_HEADER + rows
        (root / "v2" / "docs" / "parity-ledger.md").write_text(text, encoding="utf-8")
        return str(root)

    def test_a_clean_ledger_has_no_problem(self):
        kit = self.kit("| C001 | Kit | Do it | `ported` | alpha.25 | no | 1 | rows |\n"
                       "| C002 | Kit | Carry it | `carried` | carried | reads | 1 | rows |\n",
                       "| A | `crav1-docs` | `x.md` | `v2/a.py` | ported (test_sample.py::Sample::test_one) |  |\n"
                       "| B | `crav1-docs` | `x.md` | none yet | carried |  |\n")
        self.assertEqual(LINT.ledger_problems(kit), [])

    def test_a_missing_or_unknown_part_is_flagged(self):
        kit = self.kit("| C001 | Kit | Do it | `not yet` |  | no | 1 | rows |\n"
                       "| C002 | Kit | Do it | `not yet` | alpha.40 | no | 1 | rows |\n"
                       "| C003 | Kit | Do it | `not yet` | alpha.22, alpha.23 | no | 1 | rows |\n", "")
        problems = LINT.ledger_problems(kit)
        self.assertEqual(len(problems), 3, problems)
        self.assertIn("C001 Part is empty", problems[0])
        self.assertIn("C002 Part is alpha.40", problems[1])

    def test_a_table_without_the_part_column_is_flagged(self):
        kit = self.kit("", "")
        path = Path(kit) / "v2" / "docs" / "parity-ledger.md"
        path.write_text("| ID | Area | Status |\n| --- | --- | --- |\n| C001 | Kit | `not yet` |\n", encoding="utf-8")
        self.assertIn("C001 has no Part column value", LINT.ledger_problems(kit)[0])

    def test_a_ported_row_must_name_a_real_test(self):
        kit = self.kit("| C001 | Kit | Do it | `partial` | alpha.25 | no | 4 | rows |\n",
                       "| A | `crav1-docs` | `x.md` | none yet | ported (test_missing.py::Sample::test_one) |  |\n"
                       "| B | `crav1-docs` | `x.md` | none yet | ported (test_sample.py::Sample::test_two) |  |\n"
                       "| C | `crav1-docs` | `x.md` | none yet | ported (test_sample.py) |  |\n"
                       "| D | `crav1-docs` | `x.md` | none yet | ported (test_sample.py::Other::test_two) |  |\n")
        problems = LINT.ledger_problems(kit)
        self.assertEqual(len(problems), 3, problems)
        self.assertIn("test_missing.py::Sample::test_one) names no test", problems[0])
        self.assertIn("test_sample.py::Sample::test_two) names no test", problems[1])
        self.assertIn("does not name file::Class::test", problems[2])

    def test_no_ledger_is_no_problem(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(LINT.ledger_problems(tmp), [])

    def test_the_real_ledger_passes(self):
        self.assertEqual(LINT.ledger_problems(str(ROOT)), [])


if __name__ == "__main__":
    unittest.main()
