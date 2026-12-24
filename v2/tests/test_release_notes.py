"""The draft 2.0.0 release notes (2.0.0-alpha.49, rollup 3.3 and 3.15): plain text that names every lossy point.

Every kind of line the 1.x move puts under "What the move does not keep" has its plain entry in the notes. A new
lossy kind in the move fails the test until the notes name it. The notes pass the shared posted-text check.
"""

from __future__ import annotations

import re
import unittest

import support  # noqa: F401  puts v2/ on sys.path before crav1_2 imports
from support import V2, temp_dir

import test_move_from_1x as one_x
from crav1_2 import names, review_post
from test_cli import run

NOTES = V2 / "docs" / "release-notes-2.0.0.md"
MOVE = V2 / "crav1_2" / "move_1x.py"
# What the move preview says (crav1_2/move_1x.py) -> the plain entry in the release notes.
LOSSY = {
    "are dropped; kit 2.0 installs": "The coding tools named for the project.",
    "kit 2.0 merges with a merge commit": "The squash-merge setting.",
    "becomes a whole-spec hold": "A hold on part of a feature.",
    "names an order; 2.0 ranks promotion": "The order written beside an environment.",
    "a binary or non-UTF-8 file": "Binary files and files that are not UTF-8 text.",
    "a See also line with no answered question": "A cross-reference with no answered question.",
}


def preview_rows() -> list[str]:
    """The not-kept lines of the move preview on the 1.x fixture of test_move_from_1x."""
    case = one_x.MoveFrom1x("test_preview_lists_every_lossy_point")
    case.setUp()
    try:
        one_x.write(case.root, {names.LEGACY_1X_PROMOTION: one_x.PROMOTION_AFTER})
        one_x.commit_all(case.root, "a yaml promotion line in the after form")
        return case.not_kept("with-designs")
    finally:
        case.doCleanups()


class ReleaseNotes(unittest.TestCase):
    def test_release_notes_list_every_move_lossy_point(self):
        notes = NOTES.read_text(encoding="utf-8")
        entries = [line for line in notes.splitlines() if line.startswith("- ")]
        self.assertEqual(len(entries), len(LOSSY), "one entry per lossy kind, no more")
        for phrase in LOSSY.values():
            self.assertEqual(len([line for line in entries if line.startswith(f"- {phrase}")]), 1, phrase)
        # Every lossy line the move can write is one of these kinds: the move's own sites, then a real preview.
        source = MOVE.read_text(encoding="utf-8")
        sites = re.findall(r'lossy"?\]?\.append\(', source) + re.findall(r"binaries = \[", source)
        self.assertEqual(len(sites), len(LOSSY), "a new lossy kind in the move needs its entry here")
        for marker in LOSSY:
            self.assertIn(marker, re.sub(r'"\s*\n\s*"', "", source), marker)
        rows = preview_rows()
        self.assertGreaterEqual(len(rows), 5)
        for row in rows:
            with self.subTest(row=row):
                self.assertEqual(len([marker for marker in LOSSY if marker in row]), 1)
        self.assertIn(names.LEGACY_1X_KIT, "\n".join(rows))

    def test_release_notes_are_plain(self):
        text = NOTES.read_text(encoding="utf-8")
        self.assertEqual(review_post.plain_problems(text), [])
        root = temp_dir()
        try:
            done = run(root, "review", "plain", stdin=text)
        finally:
            support.remove(root)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("It can be posted outside the kit.", done.stdout)
        self.assertIn("release-notes-2.0.0.md", names.DOCS_SKIPPED)


if __name__ == "__main__":
    unittest.main()
