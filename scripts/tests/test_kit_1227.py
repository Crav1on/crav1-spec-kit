"""Kit 1.227.0: one session-screen template for every design-session result.

Synthetic fixtures only (topic sample-topic, neutral decisions and roles).
"""
from __future__ import annotations

import importlib.util
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

sys.dont_write_bytecode = True
os.environ["CRAV1_NO_HOST_LOOKUP"] = "1"

ROOT = Path(__file__).resolve().parents[2]
SK = ROOT / ".cursor/skills/crav1"
DESIGN = SK / "crav1-design-architecture/scripts/design_run.py"
RUN_ENDING = SK / "crav1-tasks-ready-to-build/scripts/run_ending.py"
PAGE = ROOT / "docs/reference/session-screen.md"
BUNDLED = [SK / "crav1-docs/reference/session-screen.md",
           ROOT / "plugins/crav1/skills/crav1-docs/reference/session-screen.md"]


def load(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class SharedPage(unittest.TestCase):
    def test_page_exists_and_is_small(self):
        for path in [PAGE] + BUNDLED:
            self.assertTrue(path.is_file(), path)
            self.assertLess(path.stat().st_size, 6 * 1024, path)
        self.assertLess(PAGE.stat().st_size, 3 * 1024)

    def test_page_scope_and_samples(self):
        text = PAGE.read_text(encoding="utf-8")
        self.assertIn("session output only", text)
        self.assertIn("Every other output keeps Run next first", text)
        for state in ("open", "parked", "ended"):
            self.assertIn(f"**Design session {state}: sample-topic** · `design/sample-topic`", text)
        self.assertIn("Checkpoint: Settled Resilience level.", text)

    def test_run_ending_links_the_page(self):
        for path in (ROOT / "docs/reference/run-ending.md", SK / "crav1-docs/reference/run-ending.md"):
            text = path.read_text(encoding="utf-8")
            self.assertIn("## Session output (1.227.0)", text)
            self.assertIn("(session-screen.md)", text)

    def test_glossary_names_the_status_line(self):
        text = (ROOT / "docs/concepts/glossary.md").read_text(encoding="utf-8")
        entry = next(p for p in text.split("\n\n") if p.startswith("**Design session.**"))
        self.assertIn("starts with the bold session status line", entry)

    def test_check_ending_accepts_a_status_line_first(self):
        mod = load(RUN_ENDING, "run_ending_1227")
        text = "\n".join([
            "**Design session open: sample-topic** · `design/sample-topic`", "",
            "Checkpoint: Settled Resilience level.", "",
            "Run next:", "Next decision:", "`/crav1-design-architecture sample-topic next`", "",
            "Other commands:", "Park:", "`/crav1-design-architecture sample-topic park`", "",
            "Decisions: 2 open, next: Where the API gateway runs", ""])
        self.assertEqual(mod.check_ending(text), [])


if __name__ == "__main__":
    unittest.main()
