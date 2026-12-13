"""1.215.0: add-to-spec sweep and its walk check, from a manual-flow sweep.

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


def git(root: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(root), "-c", "user.name=person-a", "-c", "user.email=a@example.com", *args],
                   check=True, capture_output=True)


class Item3EndingSeesTheWalk(unittest.TestCase):
    """The sweep's ending names a reopened walk, offers the restamp, and counts uncommitted files."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        write(self.root / "docs/system/repos.md", REPOS)
        self.folder = self.root / "docs/specs/contoso-orders"
        write(self.folder / "spec.md", SPEC)
        record_walk(self.folder)
        git(self.root, "init", "-q", "-b", "main")
        git(self.root, "add", "-A")
        git(self.root, "commit", "-q", "-m", "seed")
        code, out = sweep(self.root, "start", "--flow", "manual-flow", "--specs-url", SPECS_URL, "--when", WHEN, "--yes")
        self.assertEqual(code, 0, out)
        sweep(self.root, "note-fetch", "--repo", "contoso-orders", "--result", "ok", "--open", "-", "--when", WHEN, "--yes")
        sweep(self.root, "add-item", "--kind", "branch", "--repo", "contoso-orders", "--ref", "feat/orders-retry", "--yes")
        code, res = sweep(self.root, "resume", "--now", WHEN)
        self.ident = res["next_item"]["id"]
        sweep(self.root, "begin-item", "--id", self.ident, "--now", WHEN, "--yes")

    def tearDown(self):
        self.tmp.cleanup()

    def finish_item(self, text: str, slug: bool = True) -> dict:
        (self.folder / "spec.md").write_text(text, encoding="utf-8")
        args = ["--slug", "contoso-orders"] if slug else []
        code, out = sweep(self.root, "complete", "--id", self.ident, "--outcome", "spec", *args, "--now", WHEN, "--yes")
        self.assertEqual(code, 0, out)
        sweep(self.root, "finish", "--yes")
        code, out = sweep(self.root, "ending")
        self.assertEqual(code, 0, out)
        return out

    def test_reopened_walk_is_run_next_and_names_the_steps(self):
        edited = sync_edit(SPEC).replace("sends the same order twice.", "sends the same order twice or three times.")
        out = self.finish_item(edited)
        self.assertNotIn("nothing needed now", out["next"])
        self.assertTrue(out["next"].startswith("Run next:\n"))
        self.assertIn("contoso-orders reopens tighten-spec", out["next"])
        self.assertIn("plan-from-spec", out["next"])
        self.assertIn("`/crav1-tighten-and-plan-ready-to-build contoso-orders`", out["next"])
        self.assertEqual(out["reopened"][0]["slug"], "contoso-orders")

    def test_uncommitted_files_are_counted_without_files(self):
        out = self.finish_item(sync_edit(SPEC))
        # spec.md and sweep-progress.md, found by git, not passed with --files.
        self.assertIn("docs/specs/contoso-orders/spec.md", out["uncommitted_files"])
        self.assertIn("docs/system/sweep-progress.md", out["uncommitted_files"])
        self.assertTrue(out["uncommitted"].startswith("Uncommitted: 2 files"), out["uncommitted"])
        self.assertIn("`/crav1-finalize-commit`", out["uncommitted"])
        self.assertTrue(out["text"].rstrip().endswith(out["uncommitted"]))

    def test_restamp_only_offers_the_restamp_card_and_run_next(self):
        out = self.finish_item(sync_edit(SPEC), slug=False)  # found from the uncommitted spec.md
        self.assertIn("restamp_card", out)
        # 1.226.0: a printed text card opens with the questions-tool fallback line.
        self.assertTrue(out["restamp_card"].startswith("Questions tool not available: reply yes, or type changes.\n"
                                                       "Card: Restamp the walk on contoso-orders?"))
        self.assertIn("**Restamp (Recommended)**", out["restamp_card"])
        self.assertIn("Restamp the walk on contoso-orders:", out["next"])
        self.assertIn("restamp-covered --root docs/specs/contoso-orders --yes`", out["next"])
        self.assertNotIn("nothing needed now", out["next"])
        code, left = sweep(self.root, "ending", "--leave-stamps")
        self.assertEqual(left["next"], "Run next: nothing needed now.")
        self.assertNotIn("restamp_card", left)
        command = out["restamp"][0]["command"].split()
        self.assertIn("restamp-covered", command)
        code, stamped = run(WALK, "restamp-covered", "--root", str(self.folder), "--yes")
        self.assertEqual(code, 0, stamped)
        code, after = sweep(self.root, "ending")
        self.assertEqual(after["next"], "Run next: nothing needed now.")
        self.assertIn("/crav1-finalize-commit", after["uncommitted"])

    def test_pending_items_still_come_first(self):
        sweep(self.root, "add-item", "--kind", "branch", "--repo", "contoso-orders", "--ref", "feat/orders-zz", "--yes")
        (self.folder / "spec.md").write_text(SPEC.replace("twice.", "twice or more."), encoding="utf-8")
        sweep(self.root, "complete", "--id", self.ident, "--outcome", "spec", "--slug", "contoso-orders",
              "--now", WHEN, "--yes")
        code, out = sweep(self.root, "ending")
        self.assertIn("1 item is still pending.", out["next"])
        self.assertTrue(any(line.startswith("Walk on contoso-orders: Changed: Problem.") for line in out["walk"]),
                        out["walk"])


PLANNED = [
    "In the code=> A second post with the same id returns 200.",
    "Match=- Branch: contoso-orders feat/orders-dedupe",
    "Synced at=Synced at: contoso-orders feat/orders-retry@155b5c4, 2026-11-30",
    "Trace=- 2026-11-30: sweep contoso-orders feat/orders-retry marked 1 new, 2 already there.",
]


class Item1LinesBeforeTheWriteCard(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.spec = self.root / "docs/specs/contoso-orders/spec.md"
        write(self.spec, SPEC)

    def tearDown(self):
        self.tmp.cleanup()

    def card(self, *lines: str) -> tuple[int, dict]:
        args = []
        for line in lines:
            args += ["--line", line]
        return run(SWEEP, "write-card", "--spec", "docs/specs/contoso-orders/spec.md", *args, cwd=self.root)

    def test_no_lines_no_card(self):
        code, out = self.card()
        self.assertEqual(code, 1)
        self.assertEqual(out["error"], "no-lines")
        self.assertNotIn("card", out)
        self.assertNotIn("text", out)

    def test_every_planned_line_is_printed_before_the_card(self):
        code, out = self.card(*PLANNED)
        self.assertEqual(code, 0, out)
        text = out["text"]
        at_card = text.index("Card: ")
        for entry in PLANNED:
            line = entry.split("=", 1)[1]
            self.assertIn(line, text[:at_card], line)
            self.assertNotIn(line, out["card"])
        for label in ("Under `## In the code`:", "Under `## Match`:", "Before the first heading:", "Under `## Trace`:"):
            self.assertIn(label, text[:at_card])
        self.assertTrue(out["card"].startswith("Questions tool not available: reply yes, or type changes.\n"
                                               "Card: Write the lines above to `docs/specs/contoso-orders/spec.md`?"))
        self.assertIn("**Write the lines above (Recommended)**", out["card"])
        self.assertIn("the 4 lines above", out["card"])
        self.assertIn("**No, notes only**", out["card"])
        self.assertNotIn("as shown", text)
        self.assertIsNone(re.search(r"\bP\d+\b", text))
        self.assertEqual(self.spec.read_text(encoding="utf-8"), SPEC)  # writes nothing

    def test_a_bad_synced_at_line_is_refused(self):
        code, out = self.card("Synced at=Synced at: contoso-orders feat/orders-retry, today")
        self.assertEqual(code, 1)
        self.assertEqual(out["error"], "synced-at")

    def test_manual_flow_builds_the_card_from_the_lines(self):
        text = (SWEEP_DIR / "references/manual-flow.md").read_text(encoding="utf-8")
        self.assertIn("scripts/sweep_progress.py write-card --spec <spec.md>", text)
        self.assertIn("`the lines above`", text)
        self.assertIn("The write card never comes before the lines it writes.", text)


class Item5ScriptLinesFirst(unittest.TestCase):
    def test_run_ending_states_the_order(self):
        text = (ROOT / "docs/reference/run-ending.md").read_text(encoding="utf-8")
        self.assertIn("## A script's ending comes first (1.215.0)", text)
        section = text.split("## A script's ending comes first (1.215.0)", 1)[1].split("\n## ", 1)[0]
        first = section.index("1. The script's lines")
        second = section.index("2. Then, at most, a short summary")
        self.assertLess(first, second)
        self.assertIn("A long summary before `Run next:` is wrong.", section)
        # The vendored copy carries the same text once the docs are synced.
        copy = SK / "crav1-docs/reference/run-ending.md"
        self.assertEqual(copy.read_text(encoding="utf-8"), text)

    def test_sweep_files_agree_on_the_order(self):
        for rel in ("SKILL.md", "references/common.md", "references/auto-flow.md"):
            body = (SWEEP_DIR / rel).read_text(encoding="utf-8")
            self.assertIn("A script's ending comes first", body if rel != "references/auto-flow.md"
                          else (SWEEP_DIR / "references/common.md").read_text(encoding="utf-8"))
            self.assertNotIn("Print proposals first", body, rel)
            self.assertNotIn("The proposal list first", body, rel)
            self.assertIn("as-is", body, rel)
        walk = (ROOT / "docs/from-update-specs-from-changes-and-prs.md").read_text(encoding="utf-8")
        self.assertNotIn("Proposals, when there are any, are printed first", walk)

    def test_ending_text_is_in_print_order(self):
        sp = load(SWEEP, "sweep_progress_1213")
        state = {"items": [{"status": "pending", "flags": "-", "extra": "-"}],
                 "header": {"Flow": "auto-flow", "Scope": "all"},
                 "proposals": [{"key": "contoso-orders pr 71", "slug": "contoso-orders", "text": "Quote the retry rule."}],
                 "waiting": [{"repo": "contoso-web", "reason": "fetch failed", "detail": "login expired"}]}
        out = sp.ending_lines(state, 2)
        text = sp.ending_text(out)
        self.assertTrue(text.startswith("Run next:\n"))
        order = [text.index(part) for part in ("Run next:", "contoso-orders pr 71", "Waiting: contoso-web", "Uncommitted: 2 files")]
        self.assertEqual(order, sorted(order))
        self.assertTrue(text.endswith("when ready."))


class Item6CommandsListedInCommon(unittest.TestCase):
    def test_every_subcommand_and_argument_is_listed(self):
        import argparse
        sp = load(SWEEP, "sweep_progress_1213_cli")
        parser = sp.build()
        text = (SWEEP_DIR / "references/common.md").read_text(encoding="utf-8")
        section = text.split("## Commands (1.215.0)", 1)[1].split("\n## ", 1)[0]
        self.assertIn("do not run `--help`", section)
        sub = next(action for action in parser._actions if isinstance(action, argparse._SubParsersAction))
        self.assertGreaterEqual(len(sub.choices), 16)
        for name, command in sub.choices.items():
            bullet = next((line for line in section.splitlines() if line.startswith(f"- `{name} ")), None)
            self.assertIsNotNone(bullet, f"{name} is not listed")
            for action in command._actions:
                for flag in action.option_strings:
                    if flag in ("-h", "--help"):
                        continue
                    self.assertIn(flag, bullet, f"{name} {flag}")
                if action.required and action.option_strings:
                    self.assertNotIn(f"[{action.option_strings[0]}", bullet, f"{name} {action.option_strings[0]} is required")

    def test_skill_points_at_the_list(self):
        text = (SWEEP_DIR / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("**Commands**", text)


class Release(unittest.TestCase):
    def test_version_stamped(self):
        # 1.216.0: a later release moves the newest heading; 1.215.0 stays released.
        plugin = json.loads((ROOT / "plugins/crav1/.cursor-plugin/plugin.json").read_text(encoding="utf-8"))
        self.assertGreaterEqual(tuple(int(n) for n in plugin["version"].split(".")), (1, 215, 0))
        self.assertIn("\n## 1.215.0 (2026-11-30)\n", (ROOT / "CHANGELOG.md").read_text(encoding="utf-8"))

    def test_fixtures_use_generic_names(self):
        text = Path(__file__).read_text(encoding="utf-8")
        names = set(re.findall(r"\bcontoso-[a-z]+\b", text))
        self.assertTrue(names <= {"contoso-orders", "contoso-specs", "contoso-web"}, names)


if __name__ == "__main__":
    unittest.main()
