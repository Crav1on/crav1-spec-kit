"""Which spec the ready check is for (C068): the slug word, else the @-mentioned spec, else the latest edited spec
under the specs folder, never _template/; several that fit equally are asked about. Synthetic names only."""

from __future__ import annotations

import os
import subprocess
import sys
import unittest

from plan_fixtures import SLUG, git_repo, make_spec
from support import SPECS, V2, remove, snapshot, temp_dir

from crav1_2 import names

OTHER = "feed-export"
BASE_NS = 1_800_000_000 * 10**9


class SpecChoice(unittest.TestCase):
    def setUp(self):
        self.root = temp_dir()
        self.addCleanup(lambda: remove(self.root))
        git_repo(self.root)
        make_spec(self.root)
        make_spec(self.root, OTHER, init=False)
        template = self.root / SPECS / "_template"
        template.mkdir()
        (template / "spec.md").write_text("# Spec: <title>\n", encoding="utf-8")
        self.edit(SLUG, 1)
        self.edit(OTHER, 2)
        self.edit("_template", 9)

    def edit(self, folder: str, at: int) -> None:
        """Sets every file of one spec folder to the same modification time."""
        for path in (self.root / SPECS / folder).rglob("*"):
            if path.is_file():
                os.utime(path, ns=(BASE_NS + at * 10**9, BASE_NS + at * 10**9))

    def run_check(self, *words: str) -> subprocess.CompletedProcess:
        env = dict(os.environ, PYTHONPATH=str(V2))
        return subprocess.run([sys.executable, "-X", "utf8", "-m", "crav1_2", "ready-check", *words, "plain", "repo",
                               str(self.root)], capture_output=True, text=True, env=env)

    def test_no_slug_checks_the_latest_edited_spec(self):
        before = snapshot(self.root)
        out = self.run_check()
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertIn(f"Spec: {OTHER} (no slug was given, so the latest edited spec under {SPECS}/).", out.stdout)
        self.assertNotIn("_template", out.stdout, "_template/ is never the spec, even when it was edited last")
        self.assertEqual(before, snapshot(self.root), "picking the spec writes nothing")
        self.edit(SLUG, 3)
        again = self.run_check()
        self.assertIn(f"Spec: {SLUG} (no slug was given", again.stdout)

    def test_a_generated_view_is_not_an_edit(self):
        tasks = self.root / SPECS / SLUG / "tasks.md"
        tasks.write_text("# Tasks\n", encoding="utf-8")
        os.utime(tasks, ns=(BASE_NS + 5 * 10**9, BASE_NS + 5 * 10**9))
        out = self.run_check()
        self.assertIn(f"Spec: {OTHER} (no slug was given", out.stdout)

    def test_the_mentioned_spec_wins_over_the_latest_edited(self):
        for word in (f"@{SPECS}/{SLUG}/spec.md", f"@{SPECS}/{SLUG}/", f"@{SLUG}"):
            out = self.run_check(word)
            self.assertEqual(out.returncode, 0, out.stderr)
            self.assertIn(f"Spec: {SLUG} (the spec you mentioned).", out.stdout)
        bad = self.run_check("@notes/today.md")
        self.assertEqual(bad.returncode, 2)
        self.assertIn("names no spec", bad.stderr)

    def test_several_candidates_ask_which_slug(self):
        self.edit(SLUG, 2)
        before = snapshot(self.root)
        out = self.run_check()
        self.assertEqual(out.returncode, 2)
        self.assertIn("several specs were edited last, at the same time", out.stderr)
        self.assertIn(f"{OTHER}, {SLUG}", out.stderr)
        self.assertIn(f"Say which slug: `{names.command('walk')} ready-check <slug>`", out.stderr)
        self.assertEqual(before, snapshot(self.root))
        two = self.run_check(f"@{SPECS}/{SLUG}/", f"@{SPECS}/{OTHER}/")
        self.assertEqual(two.returncode, 2)
        self.assertIn(f"several specs are named ({SLUG}, {OTHER})", two.stderr)

    def test_a_slug_word_is_still_taken_as_it_is(self):
        out = self.run_check(SLUG)
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertNotIn("Spec: ", out.stdout)
        self.assertIn(SLUG, out.stdout)

    def test_ready_check_guide_says_how_the_spec_is_chosen(self):
        text = (V2 / "skills" / f"{names.SKILL_PREFIX}walk" / "references" / "ready-check.md").read_text(
            encoding="utf-8")
        self.assertIn("pass the spec the user `@`-mentions as it is", text)
        self.assertIn("the latest edited spec under `crav1/specs/` (never `_template/`", text)
        self.assertIn("it stops with `Refused:` and asks which slug", text)


if __name__ == "__main__":
    unittest.main()
