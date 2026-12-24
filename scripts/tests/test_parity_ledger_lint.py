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
                       "| C002 | Kit | Later it | `later` | later | reads | 1 | rows |\n",
                       "| A | `crav1-docs` | `x.md` | `v2/a.py` | ported (test_sample.py::Sample::test_one) |  |\n"
                       "| B | `crav1-docs` | `x.md` | later: none | later (A11 D12, 2026-12-20) |  |\n")
        self.assertEqual(LINT.ledger_problems(kit), [])

    def test_carried_status_refused(self):
        # 2.0.0-alpha.49 (1.1): `carried` was retired on 2026-12-20, as a row status, a capability status and a Part.
        kit = self.kit("| C001 | Kit | Carry it | `carried` | alpha.25 | reads | 1 | rows |\n"
                       "| C002 | Kit | Carry it | `not yet` | carried | reads | 1 | rows |\n",
                       "| A | `crav1-docs` | `x.md` | none yet | carried |  |\n"
                       "| B | `crav1-docs` | `x.md` | none yet | not yet | carried over in 1.x; the note may say it |\n")
        problems = LINT.ledger_problems(kit)
        self.assertEqual(len(problems), 3, problems)
        self.assertIn("C001 has the retired status `carried`", problems[0])
        self.assertIn("C002 Part is carried", problems[1])
        self.assertIn("the status `carried` was retired", problems[2])
        self.assertNotIn("carried", LINT.LEDGER_PARTS)

    def test_a_missing_or_unknown_part_is_flagged(self):
        kit = self.kit("| C001 | Kit | Do it | `not yet` |  | no | 1 | rows |\n"
                       "| C002 | Kit | Do it | `not yet` | alpha.50 | no | 1 | rows |\n"
                       "| C003 | Kit | Do it | `not yet` | alpha.22, alpha.23 | no | 1 | rows |\n", "")
        problems = LINT.ledger_problems(kit)
        self.assertEqual(len(problems), 3, problems)
        self.assertIn("C001 Part is empty", problems[0])
        self.assertIn("C002 Part is alpha.50", problems[1])

    def test_parts_through_alpha_49_accepted(self):
        # 2.0.0-alpha.46 to alpha.49: a deferred capability can name any alpha up to alpha.49 as its Part.
        caps = "".join(f"| C{n:03d} | Kit | Do it | `not yet` | alpha.{n} | no | 1 | rows |\n" for n in range(20, 50))
        self.assertEqual(LINT.ledger_problems(self.kit(caps, "")), [])
        self.assertIn("alpha.49", LINT.LEDGER_PARTS)
        self.assertNotIn("alpha.50", LINT.LEDGER_PARTS)
        self.assertNotIn("alpha.19", LINT.LEDGER_PARTS)

    def test_reconciled_part_values_accepted(self):
        # 2.0.0-alpha.49 (1.1): the reconciled plan's owner Parts, in or out of a code span.
        caps = ("| C001 | Kit | Do it | `later` | later | no | 1 | rows |\n"
                "| C002 | Kit | Do it | `kit tooling` | `kit tooling` | no | 1 | rows |\n"
                "| C003 | Kit | Do it | `dropped` | dropped | no | 1 | rows |\n"
                "| C004 | Kit | Do it | `not yet` | Part 0 | no | 1 | rows |\n")
        self.assertEqual(LINT.ledger_problems(self.kit(caps, "")), [])
        self.assertIn("later (owner)", LINT.ledger_problems(self.kit(
            "| C001 | Kit | Do it | `later` | later (owner) | no | 1 | rows |\n", ""))[0])

    def test_not_yet_count_reported(self):
        caps = ("| C001 | Kit | Do it | `partial` | alpha.25 | no | 3 | rows |\n"
                "| C002 | Kit | Do more | `not yet` | alpha.46 | no | 2 | rows |\n")
        kit = self.kit(caps, "| A | `crav1-docs` | `x.md` | `v2/a.py` | ported (test_sample.py::Sample::test_one) |  |\n"
                             "| B | `crav1-docs` | `x.md` | none yet | not yet | partial: half |\n"
                             "| C | `crav1-docs` | `x.md` | later: none | later (A11 D12, 2026-12-20) |  |\n")
        path = Path(kit) / "v2" / "docs" / "parity-ledger.md"
        path.write_text(path.read_text(encoding="utf-8").replace("## Function rows\n\n", "## Function rows\n\n"
                                                                  "### C001: Do it\n\n")
                        + "\n### C002: Do more\n\n" + ROW_HEADER
                        + "| D | none (new) | decision 1 | none yet | not yet (new by decision 1) |  |\n"
                          "| E | `crav1-docs` | `x.md` | none yet | not yet |  |\n", encoding="utf-8")
        gate = LINT.ledger_gate(kit)
        self.assertEqual({key: gate[key] for key in ("rows", "capabilities")},
                         {"rows": 3, "capabilities": {"C001": 1, "C002": 2}})
        # A report, never a problem: the ledger lint stays clean.
        self.assertEqual(LINT.ledger_problems(kit), [])
        line = LINT.ledger_gate_line(gate)
        self.assertIn("3 not yet row(s) in 2 capabilities", line)
        self.assertIn("most: C002 2, C001 1", line)
        self.assertEqual(LINT.ledger_gate_line({"rows": 0, "capabilities": {}}),
                         "ledger gate: 0 not yet rows; the 2.0.0 cutover gate is met")
        self.assertEqual(LINT.ledger_gate(str(Path(kit) / "nowhere")), {"rows": 0, "capabilities": {}, "items": []})
        self.assertEqual(gate["items"][0]["title"], "Do it")
        # The real ledger reports its true count, by capability.
        real = LINT.ledger_gate(str(ROOT))
        self.assertEqual(real["rows"], sum(real["capabilities"].values()))
        self.assertTrue(all(cap.startswith("C") for cap in real["capabilities"]))

    def gate_kit(self):
        caps = ("| C001 | Kit | Do it | `partial` | alpha.25 | no | 2 | rows |\n"
                "| C002 | Kit | Do more | `not yet` | alpha.46 | no | 3 | rows |\n")
        kit = self.kit(caps, "")
        path = Path(kit) / "v2" / "docs" / "parity-ledger.md"
        path.write_text(path.read_text(encoding="utf-8") + "### C001: Do it\n\n" + ROW_HEADER
                        + "| A | `crav1-docs` | `x.md` | `v2/a.py` | ported (test_sample.py::Sample::test_one) |  |\n"
                          "| B one | `crav1-docs` | `x.md` | none yet | not yet | partial: half |\n"
                        + "\n### C002: Do more\n\n" + ROW_HEADER
                        + "| C two | none (new) | decision 1 | none yet | not yet (new by decision 1) |  |\n"
                          "| D | `crav1-docs` | `x.md` | kit tooling: `scripts/` | kit tooling (A11 D4, 2026-12-20) |  |\n"
                          "| E three | `crav1-docs` | `x.md` | none yet | not yet |  |\n", encoding="utf-8")
        return kit, path

    def run_main(self, *argv):
        import contextlib  # noqa: PLC0415
        import io  # noqa: PLC0415

        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = LINT.main(["kit-lint.py", *argv])
        return code, out.getvalue()

    def test_gate_mode_fails_on_not_yet_rows(self):
        # 2.0.0-alpha.49 (1.1): `--gate` exits 1 while any row is `not yet`; kit tooling is outside the gate.
        kit, path = self.gate_kit()
        code, out = self.run_main(kit, LINT.GATE_FLAG)
        self.assertEqual(code, 1, out)
        self.assertIn("ledger gate: 3 not yet row(s) in 2 capabilities", out)
        self.assertIn("the gate fails until it is zero", out)
        path.write_text(path.read_text(encoding="utf-8").replace("| not yet (new by decision 1) |", "| later (A11 D12, "
                        "2026-12-20) |").replace("| not yet |", "| dropped (decision 1, 2026-12-02) |"), encoding="utf-8")
        code, out = self.run_main(LINT.GATE_FLAG, kit)
        self.assertEqual(code, 0, out)
        self.assertIn("ledger gate: 0 not yet rows; the 2.0.0 cutover gate is met", out)
        # A ledger problem fails the gate too, so a row cannot pass on a test that is not there.
        path.write_text(path.read_text(encoding="utf-8").replace("test_one", "test_gone"), encoding="utf-8")
        self.assertEqual(self.run_main(kit, LINT.GATE_FLAG)[0], 1)
        with tempfile.TemporaryDirectory() as tmp:
            code, out = self.run_main(tmp, LINT.GATE_FLAG)
        self.assertEqual(code, 1)
        self.assertIn("no parity ledger", out)

    def test_gate_lists_every_row(self):
        kit, path = self.gate_kit()
        gate = LINT.ledger_gate(kit)
        lines = path.read_text(encoding="utf-8").split("\n")
        self.assertEqual([(item["capability"], item["function"]) for item in gate["items"]],
                         [("C001", "B one"), ("C002", "C two"), ("C002", "E three")])
        for item in gate["items"]:
            self.assertTrue(lines[item["line"] - 1].startswith(f"| {item['function']} |"), item)
        code, out = self.run_main(kit, LINT.GATE_FLAG)
        printed = out.split("\n")
        self.assertIn("C001: 1 not yet row(s)", printed)
        self.assertIn("C002: 2 not yet row(s)", printed)
        for item in gate["items"]:
            self.assertIn(f"  line {item['line']}: {item['function']}", printed)
        self.assertLess(printed.index("C001: 1 not yet row(s)"), printed.index("C002: 2 not yet row(s)"))
        # The normal run still reports the gate line and exits on problems only.
        self.assertEqual(LINT.ledger_problems(kit), [])

    def test_release_checklist_gate_block_matches_ledger(self):
        # 2.0.0-alpha.49 (2.13): the checklist holds the full per-row gate list, and lint fails when it is stale.
        kit, path = self.gate_kit()
        checklist = Path(kit) / "v2" / "docs" / "release-checklist.md"
        checklist.write_text("# Release\n\nItem 7.\n\n" + "\n".join(LINT.GATE_BLOCK) + "\n\nAfter.\n", encoding="utf-8")
        self.assertIn("the ledger gate block is stale", LINT.gate_block_problems(kit)[0])
        code, out = self.run_main(kit, LINT.WRITE_GATE_BLOCK_FLAG)
        self.assertEqual(code, 0, out)
        self.assertEqual(LINT.gate_block_problems(kit), [])
        text = checklist.read_text(encoding="utf-8")
        self.assertTrue(text.startswith("# Release\n\nItem 7.\n\n<!-- ledger gate: start -->"))
        self.assertTrue(text.endswith("<!-- ledger gate: end -->\n\nAfter.\n"))
        self.assertIn("3 `not yet` rows in 2 capabilities", text)
        self.assertIn("#### C001: Do it (1 row)", text)
        self.assertIn("#### C002: Do more (2 rows)", text)
        for item in LINT.ledger_gate(kit)["items"]:
            self.assertIn(f"- line {item['line']}: {item['function']}\n", text)
        # A row that changes makes the block stale again.
        path.write_text(path.read_text(encoding="utf-8").replace("| E three | `crav1-docs` | `x.md` | none yet | not yet",
                        "| E three | `crav1-docs` | `x.md` | none yet | ported (test_sample.py::Sample::test_one)"),
                        encoding="utf-8")
        self.assertEqual(len(LINT.gate_block_problems(kit)), 1)
        checklist.write_text("# Release\n", encoding="utf-8")
        self.assertIn("no ledger gate block", LINT.gate_block_problems(kit)[0])
        self.assertEqual(self.run_main(kit, LINT.WRITE_GATE_BLOCK_FLAG)[0], 2)
        # The real checklist lists every gate row of the real ledger, grouped by capability, with the total.
        self.assertEqual(LINT.gate_block_problems(str(ROOT)), [])
        real = LINT.ledger_gate(str(ROOT))
        block = (ROOT / LINT.checklist_rel(str(ROOT))).read_text(encoding="utf-8")
        listed = [int(line.split(":")[0][len("- line "):]) for line in block.split("\n") if line.startswith("- line ")]
        self.assertEqual(listed, [item["line"] for item in real["items"]])
        self.assertIn(f"{real['rows']:,} `not yet` rows in {len(real['capabilities'])} capabilities", block)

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


class TestNames(unittest.TestCase):
    """2.0.0-alpha.48 (1.2): a 2.0 test reads the 2.0 names and the kit layout from names.py or a tests/ helper."""

    def kit(self, engine: str, body: str) -> str:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        base = root / engine if engine else root
        (base / "crav1_2").mkdir(parents=True)
        (base / "crav1_2" / "names.py").write_text("", encoding="utf-8")
        (base / "tests").mkdir()
        (base / "tests" / "test_sample.py").write_text(body, encoding="utf-8")
        (base / "tests" / "support.py").write_text('V2 = "v2"\n', encoding="utf-8")
        return str(root)

    def test_tests_spell_no_2_0_names(self):
        spelled = 'import names\nSKILL = "crav1-2-help"\nKIT = root / "v2"\nok = names.SKILL_PREFIX + "help"\n'
        for engine in ("v2", ""):
            kit = self.kit(engine, spelled)
            found = LINT.test_name_problems(kit)
            self.assertEqual([row.split(":")[1] for row in found], ["2", "3"], found)
            self.assertTrue(all(row.startswith(f"{engine + '/' if engine else ''}tests/test_sample.py:")
                                for row in found), found)
            self.assertEqual(LINT.test_name_problems(self.kit(engine, 'NAME = "crav1-2"  # kit-name literal\n')), [])
        # The real suite spells none of them unmarked, and the swapped-root lint runs only the 2.0 checks.
        self.assertEqual(LINT.test_name_problems(str(ROOT)), [])
        root = self.kit("", 'x = 1\n')
        self.assertEqual(LINT.main(["kit-lint.py", root]), 0)


if __name__ == "__main__":
    unittest.main()
