"""The token baseline (2.0.0-alpha.46): per skill, SKILL.md plus the reference its common word loads."""

from __future__ import annotations

import subprocess
import sys
import unittest

from support import V2

from crav1_2 import measure, names


class TokenBaseline(unittest.TestCase):
    def test_common_reference_is_the_most_named_then_the_first(self):
        text = ("| `a` | `references/one.md` |\n| `b` | `references/two.md` |\n"
                "| `c` | `references/two.md` |\n")
        self.assertEqual(measure.common_reference(text), "references/two.md")
        self.assertEqual(measure.common_reference("| `a` | `references/one.md` |\n| `b` | `references/two.md` |\n"),
                         "references/one.md")
        self.assertIsNone(measure.common_reference("No table here."))

    def test_baseline_covers_every_skill_and_matches_the_doc(self):
        rows = measure.token_baseline(V2)
        skills = sorted(path.name[len(names.SKILL_PREFIX):] for path in (V2 / "skills").iterdir() if path.is_dir())
        self.assertEqual([row["skill"] for row in rows], skills)
        for row in rows:
            self.assertGreater(row["skill_md"], 0, row)
            self.assertTrue(row["reference"], row)
            self.assertGreater(row["reference_tokens"], 0, row)
            self.assertEqual(row["total"], row["skill_md"] + row["reference_tokens"])
        doc = (V2 / measure.BASELINE_DOC).read_text(encoding="utf-8")
        self.assertEqual(doc, measure.baseline_text(rows), f"rebuild it: {measure.BASELINE_COMMAND}")
        self.assertNotIn(b"\r", (V2 / measure.BASELINE_DOC).read_bytes())

    def test_print_writes_nothing_and_a_stray_word_is_refused(self):
        before = (V2 / measure.BASELINE_DOC).read_bytes()
        done = subprocess.run([sys.executable, "-m", "crav1_2.measure", "baseline"], cwd=V2, capture_output=True,
                              text=True, check=False)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(done.stdout, before.decode("utf-8"))
        refused = subprocess.run([sys.executable, "-m", "crav1_2.measure", "now"], cwd=V2, capture_output=True,
                                 text=True, check=False)
        self.assertEqual(refused.returncode, 2)
        self.assertEqual((V2 / measure.BASELINE_DOC).read_bytes(), before)


if __name__ == "__main__":
    unittest.main()
