"""2.0.0-alpha.46: the kit-side swap-over rehearsal (scripts/swap_over_kit.py), on a temporary copy only.

One rehearsal of this checkout runs for the whole class: 1.x into v1/, v2/ to the root, the 2.0 prefix renamed, the
kit2 flag and cards dropped from the moved 1.x update-kit copies, then install dry-run, the moved 1.x kit lint and
a scratch run of a few modules, the 2.0 lint on the swapped root (2.0.0-alpha.48), and the rollback. The checkout itself is never written.
"""
from __future__ import annotations

import importlib.util
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.dont_write_bytecode = True

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts/swap_over_kit.py"
# Modules that do not spell the 2.0 prefix themselves, so they show the moved engine runs under scratch names.
MODULES = ["test_ids", "test_time"]
CURSOR_KIT = ".cursor/skills/crav1/crav1-update-kit"


def load(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


KIT = load(SCRIPT, "swap_over_kit")
LINT = load(ROOT / "scripts/kit-lint.py", "kit_lint_for_gate")
names = KIT.names


class KitRehearsal(unittest.TestCase):
    seen: dict = {}

    @classmethod
    def setUpClass(cls):
        def inspect(copy: Path) -> None:
            seen = cls.seen
            seen["tree"] = sorted(path.relative_to(copy).as_posix() for path in copy.rglob("*")
                                  if ".git" not in path.relative_to(copy).parts)
            flags_path = copy / KIT.V1_DIR / CURSOR_KIT / "scripts/flags.py"
            seen["registry"] = dict(load(flags_path, "moved_flags").REGISTRY)
            update = load(copy / KIT.V1_DIR / CURSOR_KIT / "scripts/update_kit.py", "moved_update_kit")
            seen["kit2_card"] = update.update_card(0, True)
            seen["update_card"] = update.update_card(3, False, "develop")
            with tempfile.TemporaryDirectory() as project:
                seen["uninstall"] = subprocess.run([sys.executable, str(flags_path), "uninstall-kit2", "--root", project],
                                                   capture_output=True, text=True, check=False)
                seen["flags_on"] = subprocess.run([sys.executable, str(flags_path), "flags-on", "kit2", "--root",
                                                   project, "--home", project], capture_output=True, text=True,
                                                  check=False)
            seen["card_text"] = [path.relative_to(copy).as_posix()
                                 for base in KIT.UPDATE_KIT_COPIES for path in (copy / base).rglob("*.md")
                                 if any(word in path.read_text(encoding="utf-8") for word in KIT.CARD_WORDS)
                                 or KIT.KIT2_ROW in path.read_text(encoding="utf-8")]
            seen["plugin"] = (copy / "cursor-plugin/plugin.json").read_text(encoding="utf-8")
            seen["scratch_commands"] = KIT.commands(copy, "scratch", [])

        cls.before = KIT._source_state(ROOT)
        cls.report = KIT.rehearse(ROOT, KIT.CHECKS, MODULES, inspect=inspect)

    def test_rehearsal_on_temp_copy_only(self):
        report = self.report
        self.assertNotIn("error", report, report.get("error"))
        self.assertTrue(report["source_unchanged"])
        self.assertEqual(KIT._source_state(ROOT), self.before)
        copy = Path(report["copy"])
        self.assertTrue(copy.is_relative_to(Path(tempfile.gettempdir()).resolve())
                        or copy.is_relative_to(Path(tempfile.gettempdir())))
        self.assertFalse(copy.is_relative_to(ROOT))
        self.assertTrue(report["copy_removed"])
        self.assertFalse(copy.exists())
        # This branch keeps its layout: 1.x where it is, 2.0 under v2/, no v1/.
        self.assertFalse((ROOT / KIT.V1_DIR).exists())
        self.assertTrue((ROOT / ".cursor/skills/crav1/crav1-help").is_dir())
        self.assertTrue((ROOT / "v2/skills" / f"{names.SKILL_PREFIX}help").is_dir())
        self.assertIn('"kit2"', (ROOT / CURSOR_KIT / "scripts/flags.py").read_text(encoding="utf-8"))
        checks = {row["check"]: row for row in report["checks"]}
        self.assertEqual(set(checks), {"install", "lint", "root-lint", "gate", "scratch"})
        for name, row in checks.items():
            self.assertTrue(row["ok"], (name, row.get("tail")))
        self.assertIn("kit lint: ", checks["lint"]["last"])
        self.assertIn("kit lint (2.0 root): 0 problem(s)", checks["root-lint"]["last"])
        self.assertEqual((checks["scratch"]["modules"], checks["scratch"]["failed"]), (len(MODULES), []))
        self.assertGreater(checks["scratch"]["tests"], 0)
        self.assertTrue(report["ok"])

    def test_no_name_clash_after_move(self):
        tree = set(self.seen["tree"])
        self.assertEqual(self.report["clashes"], [])
        self.assertFalse(any(row["missing"] for row in self.report["moves"]), self.report["moves"])
        for skill in ("crav1-help", "crav1-review-pr"):
            # The final 2.0 name at the root, the 1.x folder only under v1/.
            self.assertIn(f"skills/{skill}/SKILL.md", tree)
            self.assertIn(f"{KIT.V1_DIR}/.claude/skills/{skill}/SKILL.md", tree)
            self.assertIn(f"{KIT.V1_DIR}/.cursor/skills/crav1/{skill}/SKILL.md", tree)
            self.assertIn(f"{KIT.V1_DIR}/plugins/crav1/skills/{skill}/SKILL.md", tree)
            self.assertIn(f"{KIT.V1_DIR}/vendors/copilot/.github/skills/{skill}/SKILL.md", tree)
            self.assertIn(f"{KIT.V1_DIR}/vendors/codex/.agents/skills/{skill}/SKILL.md", tree)
        self.assertFalse([rel for rel in tree if rel.startswith((".claude/skills/crav1-", ".cursor/skills/crav1/",
                                                                  "plugins/", "vendors/", "v2/"))])
        self.assertFalse([rel for rel in tree if names.SKILL_PREFIX in rel and not rel.startswith(KIT.V1_DIR + "/")])
        self.assertIn("install.py", tree)
        self.assertIn(f"{names.ENGINE_PACKAGE}/names.py", tree)
        self.assertIn(f'"name": "{names.NEW_PLUGIN_ID}"', self.seen["plugin"])

    def test_kit2_flag_and_cards_gone_in_copy(self):
        self.assertNotIn("kit2", self.seen["registry"])
        self.assertIsNone(self.seen["kit2_card"])
        self.assertIn("yes, write and commit", self.seen["update_card"]["words"])
        self.assertEqual(self.seen["uninstall"].returncode, 2)
        self.assertNotEqual(self.seen["flags_on"].returncode, 0)
        self.assertEqual(self.seen["card_text"], [])
        dropped = self.report["kit2_dropped"]
        for base in KIT.UPDATE_KIT_COPIES:
            self.assertIn(f"{base}/scripts/flags.py", dropped)
            self.assertIn(f"{base}/scripts/update_kit.py", dropped)

    def test_2_0_tooling_stays_at_root_after_move(self):
        """2.0.0-alpha.48 (1.2, 3.9): the 2.0 tooling sits at the swapped root; a file for both lines is in v1/ too."""
        tree = set(self.seen["tree"])
        for rel, both in KIT.ROOT_TOOLING:
            self.assertIn(rel, tree)
            self.assertEqual(f"{KIT.V1_DIR}/{rel}" in tree, both, rel)
        self.assertIn(f"{KIT.V1_DIR}/scripts/flags.py" if (ROOT / "scripts/flags.py").exists()
                      else f"{KIT.V1_DIR}/scripts/changelog.py", tree)
        moved = [row for row in self.report["moves"] if row["what"].startswith("2.0 tooling")]
        self.assertEqual(len(moved), len(KIT.ROOT_TOOLING))
        # The default scratch check runs every module of the swapped copy, one process each.
        self.assertEqual(len(self.seen["scratch_commands"]), len([rel for rel in tree if rel.startswith("tests/test_")
                                                                  and rel.endswith(".py")]))

    def test_folder_and_user_path_rename_rehearsed(self):
        """2.0.0-alpha.48 (1.3): the copy's engine takes the 2.0.0 project folder, prefix, plugin id and user paths."""
        got = self.report["renamed_names"]
        self.assertEqual(got["PROJECT_DIR"], names.NEW_PROJECT_DIR)
        self.assertEqual(got["USER_DIR"], names.NEW_PROJECT_DIR)
        self.assertEqual(got["SKILL_PREFIX"], names.NEW_SKILL_PREFIX)
        self.assertEqual(got["PLUGIN_ID"], names.NEW_PLUGIN_ID)
        self.assertEqual(got["CURSOR_PLUGIN"], f".cursor/plugins/local/{names.NEW_PLUGIN_ID}")
        self.assertEqual(got["ENGINE_HOME"], f"{names.NEW_PROJECT_DIR}/engine")
        self.assertEqual(got["INSTALL_RECORD"], f"{names.NEW_PROJECT_DIR}/installed.json")
        self.assertEqual(got["CODEX_COMMAND_PREFIX"], names.NEW_CODEX_COMMAND_PREFIX)
        # Nothing real is renamed: the checkout keeps today's names and has no parked folder.
        self.assertEqual(names.DEFAULT_PROJECT_DIR, names.PROJECT_DIR)
        self.assertNotEqual(names.DEFAULT_PROJECT_DIR, names.NEW_PROJECT_DIR)
        self.assertFalse((ROOT / names.LEGACY_1X_PARKED).exists())

    def test_rollback_clean(self):
        self.assertTrue(self.report["rollback_clean"])
        # Before, the swap, and its revert: history is never rewritten.
        self.assertEqual(self.report["commits"], "3")
        self.assertGreater(self.report["changed_paths"], 1000)

    def test_swap_over_kit_reports_gate(self):
        # 2.0.0-alpha.49 (2.13, 1.1): the rehearsal counts the cutover gate on the swapped root; 2.0.0 needs it met.
        gate = {row["check"]: row for row in self.report["checks"]}["gate"]
        real = LINT.ledger_gate(str(ROOT))
        self.assertTrue(gate["ok"], gate.get("tail"))
        self.assertEqual(gate["rows"], real["rows"], "the swapped copy counts the same ledger")
        self.assertEqual(gate["met"], real["rows"] == 0)
        self.assertTrue(gate["last"].startswith("ledger gate: "), gate["last"])
        self.assertIn("Check gate: " + ("met" if gate["met"] else "not met; 2.0.0 needs 0"), KIT.text(self.report))
        self.assertEqual(KIT.GATE_FLAG, LINT.GATE_FLAG)
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(KIT.commands(Path(tmp), "gate", [])[0][1:], ["scripts/kit-lint.py", ".", "--gate"])
        self.assertEqual(KIT.gate_report(1, ["x", "ledger gate: 12 not yet row(s) in 3 capabilities (most: C001 12)"]),
                         {"ok": True, "met": False, "rows": 12,
                          "last": "ledger gate: 12 not yet row(s) in 3 capabilities (most: C001 12)"})
        self.assertEqual(KIT.gate_report(0, ["ledger gate: 0 not yet rows; the 2.0.0 cutover gate is met"])["met"], True)
        self.assertFalse(KIT.gate_report(1, ["Traceback"])["ok"], "a gate that was not counted fails the check")


class KitSide(unittest.TestCase):
    """2.0.0-alpha.48 (3.9): the kit-only constants and the full rehearsal, without running the suite."""

    def test_kit_constants_not_in_shipped_names(self):
        for name in ("V1_DIR", "KIT_MOVES", "KIT2_CARDS"):
            self.assertFalse(hasattr(names, name), name)
            self.assertTrue(hasattr(KIT, name), name)
        shipped = (ROOT / "v2" / names.ENGINE_PACKAGE / "names.py").read_text(encoding="utf-8")
        self.assertNotIn("KIT_MOVES =", shipped)
        preview = (ROOT / "v2" / names.ENGINE_PACKAGE / "swap_preview.py").read_text(encoding="utf-8")
        self.assertNotIn("KIT_MOVES", preview)
        self.assertEqual(KIT.KIT_MOVES[8][1:], ("scripts/", f"{KIT.V1_DIR}/scripts/"))

    def test_default_runs_full_scratch_and_root_lint(self):
        self.assertEqual(KIT.CHECKS, ("install", "lint", "root-lint", "gate", "scratch"))
        with tempfile.TemporaryDirectory() as tmp:
            copy = Path(tmp)
            (copy / "tests").mkdir()
            for name in ("test_a.py", "test_b.py", "support.py"):
                (copy / "tests" / name).write_text("", encoding="utf-8")
            scratch = KIT.commands(copy, "scratch", [])
            self.assertEqual([command[1:] for command in scratch],
                             [["tests/scratch_run.py", ".kit-scratch", "-q", "test_a"],
                              ["tests/scratch_run.py", ".kit-scratch", "-q", "test_b"]])
            self.assertEqual([command[-1] for command in KIT.commands(copy, "scratch", ["test_b"])], ["test_b"])
            self.assertEqual(KIT.commands(copy, "root-lint", [])[0][1:], ["scripts/kit-lint.py", "."])
            self.assertEqual(KIT.commands(copy, "lint", [])[0][1:], [f"{KIT.V1_DIR}/scripts/kit-lint.py", KIT.V1_DIR])
        self.assertGreater(KIT.SCRATCH_WORKERS, 1)
        self.assertLessEqual(KIT.SCRATCH_LIMIT, 3600)

    def test_helper_preview_lists_kit_moves(self):
        done = subprocess.run([sys.executable, str(SCRIPT), "preview", "json"], capture_output=True, text=True,
                              check=False)
        self.assertEqual(done.returncode, 0, done.stderr)
        import json  # noqa: PLC0415

        body = json.loads(done.stdout)
        self.assertEqual([(row["from"], row["to"]) for row in body["moves"]],
                         [(old, new) for _what, old, new in KIT.KIT_MOVES])
        self.assertEqual([row["file"] for row in body["tooling"]], [rel for rel, _both in KIT.ROOT_TOOLING])
        shown = subprocess.run([sys.executable, str(SCRIPT), "preview"], capture_output=True, text=True, check=False)
        self.assertIn("- 1.x kit scripts: scripts/ -> v1/scripts/", shown.stdout)
        self.assertIn("Nothing was copied or moved.", shown.stdout)


class Refusals(unittest.TestCase):
    def test_stray_word_refused(self):
        done = subprocess.run([sys.executable, str(SCRIPT), "now"], capture_output=True, text=True, check=False)
        self.assertEqual(done.returncode, 2)
        self.assertIn("Refused: words are", done.stderr)


if __name__ == "__main__":
    unittest.main()
