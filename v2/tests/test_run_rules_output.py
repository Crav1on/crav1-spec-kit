"""The engine run rules for output (C005): ``--get <field>`` prints one field, on JSON and on plain text, so nothing
is piped; long plain output is cut and says how to see all of it; kit-lint flags a big reference and big first
reads, and a file already over may not grow. Synthetic names only.
"""

from __future__ import annotations

import contextlib
import io
import os
import subprocess
import sys
import unittest
from pathlib import Path
from unittest import mock

import support  # noqa: F401  puts the engine on sys.path before crav1_2 imports
from crav1_2 import names, run_rules
from crav1_2 import words as wt
from support import V2, remove
from test_run_rules_paths import kit_lint, sample_kit

DOC = V2 / "docs" / "running-scripts.md"


def run_engine(*args: str, cwd: Path = V2) -> subprocess.CompletedProcess:
    env = {**os.environ, "PYTHONPATH": str(V2)}
    return subprocess.run([sys.executable, "-X", "utf8", "-m", "crav1_2", *args], text=True, capture_output=True,
                          env=env, timeout=120, cwd=cwd)


class OneField(unittest.TestCase):
    def test_get_prints_one_field_of_the_json_answer(self):
        done = run_engine("words", "run-next", "walk", "ready-check", "orders", "--get", "command")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(done.stdout, f"/{names.SKILL_PREFIX}walk ready-check orders\n")
        done = run_engine("guide", "skills", "--get", "starters.0")
        self.assertEqual(done.stdout.count("\n"), 1)
        self.assertTrue(done.stdout.startswith("/"))
        self.assertEqual(run_engine("guide", "skills", "--get", "no.such.field").stdout, "")
        self.assertEqual(run_rules.get_field({"a": {"b": [1, {"c": "x"}]}}, "a.b.1.c"), "x")
        self.assertEqual(run_rules.get_field({"a": [1, 2]}, "a"), "[\n  1,\n  2\n]")
        refused = run_engine("guide", "skills", "--get")
        self.assertEqual(refused.returncode, 2)
        self.assertIn("--get takes one field", refused.stderr)

    def test_get_works_on_plain_text_the_ready_check_and_the_walk(self):
        import flow_fixtures as fx  # noqa: PLC0415

        project = fx.make_project(fx.FRESH)
        self.addCleanup(remove, project)
        slug = fx.FRESH["slug"]
        full = run_engine("ready-check", slug, "plain", cwd=project)
        self.assertEqual(full.returncode, 0, full.stderr)
        one = run_engine("ready-check", slug, "plain", "--get", "run next", cwd=project)
        self.assertEqual(one.returncode, 0, one.stderr)
        self.assertEqual(one.stdout, run_rules.get_line(full.stdout, "Run next") + "\n")
        self.assertIn(f"/{names.SKILL_PREFIX}", one.stdout)
        self.assertNotIn("Run next", one.stdout)
        # A word that prints only text: the walk's next part.
        walk = run_engine("flow", "next", "tighten-and-plan", slug, "--get", "inside", cwd=project)
        self.assertEqual(walk.returncode, 0, walk.stderr)
        self.assertEqual(walk.stdout, wt.INSIDE + "\n")
        self.assertEqual(run_rules.get_line("Next part: tighten.\n  more\nOther: x\n", "next_part"), "tighten.\nmore")
        self.assertIsNone(run_rules.get_line("Nothing here\n", "run next"))

    def test_the_rule_names_get_for_json_and_plain_text(self):
        doc = DOC.read_text(encoding="utf-8")
        self.assertIn("When you need one value, add `--get <field>` to the words.", doc)
        self.assertIn("On plain text, and on a word that prints only text, the field is a line label", doc)


class LongOutput(unittest.TestCase):
    def test_long_plain_output_is_cut_and_says_how_to_see_all_of_it(self):
        from crav1_2 import cli  # noqa: PLC0415

        def run(*args: str) -> str:
            out = io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(cli.main(list(args)), 0)
            return out.getvalue()

        whole = run("guide", "skills", "plain")
        with mock.patch.object(run_rules, "CAP_LINES", 12):
            cut = run("guide", "skills", "plain")
            again = run("guide", "skills", "plain", "--get", "text")
        lines = cut.rstrip("\n").split("\n")
        self.assertEqual(len(lines), 12)
        self.assertEqual(lines[:10], whole.split("\n")[:10])
        self.assertEqual(lines[-1], whole.rstrip("\n").split("\n")[-1])
        self.assertRegex(lines[10], r"^\.\.\. \d+ more lines cut\. To see all of it, run "
                                    r"`python -X utf8 -m crav1_2 guide skills plain --get text`\.$")
        self.assertEqual(again, whole)
        self.assertEqual(run_rules.cap("a\nb\n", most=12), "a\nb\n")
        self.assertIn("Plain output over 400 lines is cut.", DOC.read_text(encoding="utf-8"))

    def test_kit_lint_flags_a_big_reference_and_big_first_reads_and_growth(self):
        lint = kit_lint()
        self.assertEqual(lint.load_size_2_0_problems(str(support.REPO)), [])
        small = sample_kit(self, reference=("fine.md", "x" * 6000))
        self.assertEqual(lint.load_size_2_0_problems(str(small)), [])
        big = sample_kit(self, reference=("big.md", "x" * 7000))
        found = lint.load_size_2_0_problems(str(big))
        self.assertTrue(any("big.md: 7000 bytes, over the 6 KB reference limit" in line for line in found), found)
        # A file already over may not grow: at its baseline it passes, one byte more fails.
        self.assertEqual(lint.load_size_2_0_problems(str(big), {"sample/references/big.md": 7000}), [])
        found = lint.load_size_2_0_problems(str(big), {"sample/references/big.md": 6999})
        self.assertTrue(any("grew past its baseline of 6999" in line for line in found), found)
        # The first reads: the SKILL.md and the reference its common word loads.
        heavy = sample_kit(self, "# sample\n\n" + "y" * 10000 + "\n\nEvery word: `references/common.md`.\n",
                           reference=("common.md", "z" * 6000))
        found = lint.load_size_2_0_problems(str(heavy))
        self.assertTrue(any("the first reads (SKILL.md, references/common.md)" in line and "over 15 KB" in line
                            for line in found), found)
        light = sample_kit(self, "# sample\n\n" + "y" * 8000 + "\n\nEvery word: `references/common.md`.\n",
                           reference=("common.md", "z" * 6000))
        self.assertEqual(lint.load_size_2_0_problems(str(light)), [])


if __name__ == "__main__":
    unittest.main()
