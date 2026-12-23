"""2.0.0-alpha.46: the kit-side swap-over rehearsal (scripts/swap_over_kit.py), on a temporary copy only.

One rehearsal of this checkout runs for the whole class: 1.x into v1/, v2/ to the root, the 2.0 prefix renamed, the
kit2 flag and cards dropped from the moved 1.x update-kit copies, then install dry-run, the moved 1.x kit lint and
a scratch run of a few modules, and the rollback. The checkout itself is never written.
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
names = KIT.names


class KitRehearsal(unittest.TestCase):
    seen: dict = {}

    @classmethod
    def setUpClass(cls):
        def inspect(copy: Path) -> None:
            seen = cls.seen
            seen["tree"] = sorted(path.relative_to(copy).as_posix() for path in copy.rglob("*")
                                  if ".git" not in path.relative_to(copy).parts)
            flags_path = copy / names.V1_DIR / CURSOR_KIT / "scripts/flags.py"
            seen["registry"] = dict(load(flags_path, "moved_flags").REGISTRY)
            update = load(copy / names.V1_DIR / CURSOR_KIT / "scripts/update_kit.py", "moved_update_kit")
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

        cls.before = KIT._source_state(ROOT)
        cls.report = KIT.rehearse(ROOT, ("install", "lint", "scratch"), MODULES, inspect=inspect)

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
        self.assertFalse((ROOT / names.V1_DIR).exists())
        self.assertTrue((ROOT / ".cursor/skills/crav1/crav1-help").is_dir())
        self.assertTrue((ROOT / "v2/skills" / f"{names.SKILL_PREFIX}help").is_dir())
        self.assertIn('"kit2"', (ROOT / CURSOR_KIT / "scripts/flags.py").read_text(encoding="utf-8"))
        checks = {row["check"]: row for row in report["checks"]}
        self.assertEqual(set(checks), {"install", "lint", "scratch"})
        for name, row in checks.items():
            self.assertTrue(row["ok"], (name, row.get("tail")))
        self.assertIn("kit lint: ", checks["lint"]["last"])
        self.assertIn("green", checks["scratch"]["last"])
        self.assertTrue(report["ok"])

    def test_no_name_clash_after_move(self):
        tree = set(self.seen["tree"])
        self.assertEqual(self.report["clashes"], [])
        self.assertFalse(any(row["missing"] for row in self.report["moves"]), self.report["moves"])
        for skill in ("crav1-help", "crav1-review-pr"):
            # The final 2.0 name at the root, the 1.x folder only under v1/.
            self.assertIn(f"skills/{skill}/SKILL.md", tree)
            self.assertIn(f"{names.V1_DIR}/.claude/skills/{skill}/SKILL.md", tree)
            self.assertIn(f"{names.V1_DIR}/.cursor/skills/crav1/{skill}/SKILL.md", tree)
            self.assertIn(f"{names.V1_DIR}/plugins/crav1/skills/{skill}/SKILL.md", tree)
            self.assertIn(f"{names.V1_DIR}/vendors/copilot/.github/skills/{skill}/SKILL.md", tree)
            self.assertIn(f"{names.V1_DIR}/vendors/codex/.agents/skills/{skill}/SKILL.md", tree)
        self.assertFalse([rel for rel in tree if rel.startswith((".claude/skills/crav1-", ".cursor/skills/crav1/",
                                                                  "plugins/", "vendors/", "v2/"))])
        self.assertFalse([rel for rel in tree if names.SKILL_PREFIX in rel and not rel.startswith(names.V1_DIR + "/")])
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

    def test_rollback_clean(self):
        self.assertTrue(self.report["rollback_clean"])
        # Before, the swap, and its revert: history is never rewritten.
        self.assertEqual(self.report["commits"], "3")
        self.assertGreater(self.report["changed_paths"], 1000)


class Refusals(unittest.TestCase):
    def test_stray_word_refused(self):
        done = subprocess.run([sys.executable, str(SCRIPT), "now"], capture_output=True, text=True, check=False)
        self.assertEqual(done.returncode, 2)
        self.assertIn("Refused: words are", done.stderr)


if __name__ == "__main__":
    unittest.main()
