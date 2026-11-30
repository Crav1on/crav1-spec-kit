"""1.213.0: add-to-spec sweep and its walk check, from a manual-flow sweep.

Generic examples only: contoso-orders, partner B, person A.
"""
from __future__ import annotations

import importlib.util
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.dont_write_bytecode = True

ROOT = Path(__file__).resolve().parents[2]
SK = ROOT / ".cursor/skills/crav1"
SWEEP_DIR = SK / "crav1-update-specs-from-changes-and-prs"
SWEEP = SWEEP_DIR / "scripts/sweep_progress.py"
WALK = SK / "crav1-tighten-and-plan-ready-to-build/scripts/walk_progress.py"
WHEN = "2026-11-30T10:00:00+00:00"
SPECS_URL = "https://github.com/contoso/contoso-specs"
REPOS = """# Repos

| Repo | Purpose | Status | URL | Merges into | Work items go to |
| --- | --- | --- | --- | --- | --- |
| contoso-orders | API | active | https://github.com/contoso/contoso-orders | develop | |
| contoso-specs | Specs | active | https://github.com/contoso/contoso-specs | main | |
"""

SPEC = """# Contoso orders

Synced at: contoso-orders develop@00344be, 2026-11-20

## Problem

- Partner B sends the same order twice.

## Acceptance criteria

- [ ] A retried order is stored once.

## Open questions

- None open.

## Match

- Branch: contoso-orders feat/orders-retry

## In the code

> The handler keys on the order id.

## Trace

- 2026-11-20: code-change contoso-orders develop marked 1 new.
"""


def load(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def run(script: Path, *args: str, cwd: Path | None = None) -> tuple[int, dict]:
    proc = subprocess.run([sys.executable, "-X", "utf8", str(script), *args], capture_output=True, text=True,
                          encoding="utf-8", cwd=cwd, env=dict(os.environ, CRAV1_NO_HOST_LOOKUP="1"))
    try:
        return proc.returncode, json.loads(proc.stdout)
    except json.JSONDecodeError:
        return proc.returncode, {"raw": proc.stdout, "err": proc.stderr}


def record_walk(folder: Path) -> None:
    write(folder / "plan.md", "# Plan\n\n## Steps\n\n1. Store once.\n")
    write(folder / "tasks.md", "# Tasks\n\n- [ ] T1 Store a retried order once (spec: AC1)\n")
    write(folder / "verify.md", "# Verify\n")
    for step, result in (("tighten-spec", "done"), ("resolve-open-questions", "done"),
                         ("plan-from-spec", "done"), ("review-and-tighten-plan", "done"),
                         ("tasks-ready-to-build", "ready")):
        code, out = run(WALK, "record", "--root", str(folder), "--slice", f"docs/specs/{folder.name}",
                        "--step", step, "--result", result, "--when", WHEN, "--yes")
        assert code == 0 and out.get("ok"), out


def walk_resume(folder: Path) -> dict:
    code, out = run(WALK, "resume", "--root", str(folder), "--no-playbook")
    assert code == 0, out
    return out


def sync_edit(text: str) -> str:
    """What a pure code sync writes: In the code quote, Match Branch, Synced at, Trace."""
    text = text.replace("Synced at: contoso-orders develop@00344be, 2026-11-20\n",
                        "Synced at: contoso-orders develop@00344be, 2026-11-20\n"
                        "Synced at: contoso-orders feat/orders-retry@155b5c4, 2026-11-30\n")
    text = text.replace("- Branch: contoso-orders feat/orders-retry\n",
                        "- Branch: contoso-orders feat/orders-dedupe\n- Branch: contoso-orders feat/orders-retry\n")
    text = text.replace("> The handler keys on the order id.\n",
                        "> The handler keys on the order id.\n> A second post with the same id returns 200.\n")
    return text + "- 2026-11-30: sweep contoso-orders feat/orders-retry marked 1 new, 2 already there.\n"


class Item2TraceIsRestampOnly(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.folder = Path(self.tmp.name) / "docs/specs/contoso-orders"
        write(self.folder / "spec.md", SPEC)
        record_walk(self.folder)

    def tearDown(self):
        self.tmp.cleanup()

    def test_restamp_set_has_trace_and_synced_at(self):
        mod = load(WALK, "walk_progress_1213")
        self.assertTrue({"match", "in-the-code", "trace", "synced-at"} <= set(mod.RESTAMP_SLUGS))
        self.assertEqual(mod.SECTION_STEPS["trace"], ())

    def test_pure_code_sync_reopens_nothing_and_is_restamp_only(self):
        spec = self.folder / "spec.md"
        spec.write_text(sync_edit(spec.read_text(encoding="utf-8")), encoding="utf-8")
        out = walk_resume(self.folder)
        self.assertEqual(out["reopen_steps"], [], out["reopen_line"])
        self.assertTrue(out["restamp_only"], out["reopen_line"])
        self.assertIn("Trace", out["reopen_line"])
        recorded = [row for row in out["steps"] if row.get("result") not in (None, "skipped")]
        self.assertEqual(len(recorded), 5)
        self.assertTrue(all(row["status"] == "keep" for row in recorded), out["steps"])
        code, stamped = run(WALK, "restamp-covered", "--root", str(self.folder), "--yes")
        self.assertEqual(code, 0, stamped)
        self.assertIsNone(walk_resume(self.folder)["reopen_line"])

    def test_a_synced_at_section_is_restamp_only(self):
        spec = self.folder / "spec.md"
        write(spec, spec.read_text(encoding="utf-8") + "\n## Synced at\n\n- contoso-orders develop@00344be, 2026-11-20\n")
        run(WALK, "restamp-covered", "--root", str(self.folder), "--yes")
        write(spec, spec.read_text(encoding="utf-8").replace("develop@00344be, 2026-11-20\n", "develop@abc1234, 2026-11-30\n"))
        out = walk_resume(self.folder)
        self.assertEqual(out["reopen_steps"], [])
        self.assertTrue(out["restamp_only"])

    def test_a_requirement_edit_still_reopens(self):
        spec = self.folder / "spec.md"
        write(spec, spec.read_text(encoding="utf-8").replace("stored once.", "stored once, within a day."))
        out = walk_resume(self.folder)
        self.assertIn("tighten-spec", out["reopen_steps"])
        self.assertFalse(out["restamp_only"])


def sweep(root: Path, command: str, *args: str) -> tuple[int, dict]:
    return run(SWEEP, command, "--root", str(root), *args, cwd=root)


def sweep_root() -> tempfile.TemporaryDirectory:
    tmp = tempfile.TemporaryDirectory()
    root = Path(tmp.name)
    write(root / "docs/system/repos.md", REPOS)
    code, out = sweep(root, "start", "--flow", "manual-flow", "--specs-url", SPECS_URL, "--when", WHEN, "--yes")
    assert code == 0, out
    return tmp


class Item4NoOpenPullRequests(unittest.TestCase):
    def setUp(self):
        self.tmp = sweep_root()
        self.root = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def progress(self) -> str:
        return (self.root / "docs/system/sweep-progress.md").read_text(encoding="utf-8")

    def test_dash_records_no_open_pull_requests(self):
        code, out = sweep(self.root, "note-fetch", "--repo", "contoso-orders", "--result", "ok", "--open", "-",
                          "--when", WHEN, "--yes")
        self.assertEqual(code, 0, out)
        self.assertIn("- contoso-orders | ok | ", self.progress())
        self.assertIn("| open - |", self.progress())

    def test_empty_value_records_none_too(self):
        code, out = sweep(self.root, "note-fetch", "--repo", "contoso-orders", "--result", "ok", "--open", "",
                          "--when", WHEN, "--yes")
        self.assertEqual(code, 0, out)
        self.assertIn("| open - |", self.progress())

    def test_numbers_still_sort_and_words_still_fail(self):
        code, _ = sweep(self.root, "note-fetch", "--repo", "contoso-orders", "--result", "ok", "--open", "73, 71",
                        "--when", WHEN, "--yes")
        self.assertEqual(code, 0)
        self.assertIn("| open 71,73 |", self.progress())
        code, out = sweep(self.root, "note-fetch", "--repo", "contoso-orders", "--result", "ok", "--open", "none-yet",
                          "--when", WHEN, "--yes")
        self.assertEqual(code, 1)
        self.assertIn("- for none", out["message"])

    def test_documented(self):
        text = (SWEEP_DIR / "references/common.md").read_text(encoding="utf-8")
        self.assertIn("`--open -`", text)


if __name__ == "__main__":
    unittest.main()
