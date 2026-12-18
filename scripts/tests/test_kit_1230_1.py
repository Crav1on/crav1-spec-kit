"""Kit 1.230.1: the tick offer prints a command that runs as written.

The printed tick command uses the form in crav1-docs/reference/running-scripts.md
(`<interpreter> -X utf8 <skill ...>/scripts/verify_rows.py tick ...`) and has no
`--yes`, so running it as printed shows the offer and its card and writes nothing.
Synthetic fixtures only.
"""
from __future__ import annotations

import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.dont_write_bytecode = True
os.environ["CRAV1_NO_HOST_LOOKUP"] = "1"

ROOT = Path(__file__).resolve().parents[2]
SK = ROOT / ".cursor/skills/crav1"
VR = SK / "crav1-verify-build-against-spec/scripts/verify_rows.py"
PREFIX = "<interpreter> -X utf8 <skill crav1-verify-build-against-spec>/scripts/verify_rows.py tick "


def load(rel: str, name: str):
    spec = importlib.util.spec_from_file_location(name, SK / rel)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


ts = load("crav1-tasks-ready-to-build/scripts/task_state.py", "ts_1230_1")


def command_of(run_next: str) -> str:
    label, command = run_next.split("\n")
    assert label.endswith(":"), label
    assert command.startswith("`") and command.endswith("`"), command
    return command.strip("`")


class PrintedTickCommand(unittest.TestCase):
    def assert_runnable_offer(self, command: str, slug: str, task: str):
        self.assertTrue(command.startswith(PREFIX), command)
        self.assertFalse(command.rstrip().endswith("--yes"), command)
        self.assertNotIn("--yes", command.split())
        self.assertIn(f"--file docs/specs/{slug}/verify.md --task {task} --merged yes", command)

    def test_verify_rows_tick_offer_runs_as_written_and_writes_nothing(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / "orders-api"
            folder.mkdir()
            tasks = folder / "tasks.md"
            verify = folder / "verify.md"
            tasks.write_text("- [ ] T5 Merge the PR\n", encoding="utf-8")
            verify.write_text("| Task | Title | Status | Verify |\n|---|---|---|---|\n"
                              "| T5 | Merge | Implemented, verified | pass |\n", encoding="utf-8")
            before = {path: path.read_bytes() for path in (tasks, verify)}
            proc = subprocess.run([sys.executable, str(VR), "tick", "--file", str(verify), "--task", "T5",
                                   "--merged", "yes"], capture_output=True, text=True)
            self.assertEqual(proc.returncode, 0, proc.stderr)
            out = json.loads(proc.stdout)
            self.assertTrue(out["offer"])
            self.assertIn("card", out)
            self.assertFalse(out.get("wrote"))
            self.assert_runnable_offer(command_of(out["run_next"]), "orders-api", "T5")
            for path, data in before.items():
                self.assertEqual(path.read_bytes(), data, f"{path.name} changed without --yes")
            self.assertEqual(sorted(p.name for p in folder.iterdir()), ["tasks.md", "verify.md"])

    def test_commit_check_tick_offer_runs_as_written(self):
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp) / "orders-api-tick-pending"
            shutil.copytree(ROOT / "scripts/tests/snapshots/orders-api-tick-pending/spec", work)
            verify = work / "verify.md"
            verify.write_text(verify.read_text(encoding="utf-8").replace(
                "| T1 | Store a retried order once | Not implemented | not checked |",
                "| T1 | Store a retried order once | Implemented, verified | pass |"), encoding="utf-8")
            check = ts.commit_check(work)
            self.assertEqual(check["tick_pending"], ["T1"])
            self.assertTrue(check["run_next"].startswith("Tick T1 in tasks.md"), check["run_next"])
            self.assert_runnable_offer(command_of(check["run_next"]), "orders-api-tick-pending", "T1")

    def test_one_form_shared_by_both_printers(self):
        self.assertEqual(ts.tick_command("orders-api", "T2"),
                         PREFIX + "--file docs/specs/orders-api/verify.md --task T2 --merged yes")
        text = VR.read_text(encoding="utf-8")
        self.assertIn("tick_command(slug, task)", text)
        self.assertNotIn("--merged yes --yes", text)


if __name__ == "__main__":
    unittest.main()
