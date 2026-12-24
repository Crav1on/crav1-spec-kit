"""``ui-design``, a trial word of the design skill (2.0.0-alpha.40, A3 D6, decision 59).

It decides whether a spec needs a UI (no, unclear, or its screens) and describes the screens in chat; only on a yes
are they stored, one page per screen, under the spec's ``ui/`` folder. Sign-off and data modelling stay later.
Synthetic fixtures only.
"""

from __future__ import annotations

import json
import re
import unittest

import support  # noqa: F401  puts v2/ on sys.path before crav1_2 imports
from crav1_2 import names as kit_names  # noqa: E402
from crav1_2 import words
from support import SPECS, make_2_0_spec
from test_cli import snapshot
from test_design_record import Session

SLUG = "feed-intake"
SKILL = support.V2 / "skills" / f"{kit_names.SKILL_PREFIX}design"
SCREENS = {"screens": [
    {"name": "Feed list", "what": "Shows each feed and when it last ran.", "parts": ["A table of feeds", "A filter"]},
    {"name": "Feed detail", "what": "Shows one feed's last runs and its errors."},
]}


class UiDesign(Session):
    def setUp(self):
        super().setUp()
        make_2_0_spec(self.root, SLUG, "# Feed intake\n\n## Requirements\n\n- The feed is read once a night.\n")

    def test_ui_design_no_ui_writes_nothing(self):
        row = words.word("design", "ui-design")
        self.assertEqual((row.options, row.built), (("no", "unclear", "screens"), "2.0.0-alpha.40"))
        self.assertIn("Trial", row.description)
        before = snapshot(self.root)
        self.assertEqual(self.ok("design", "ui-design", SLUG, "no"),
                         f"No UI for {SLUG}: it needs no screens. Nothing is written.\n")
        self.assertIn("Nothing is written", self.ok("design", "ui-design", SLUG, "unclear"))
        # Screens without the yes only preview.
        preview = self.ok("design", "ui-design", SLUG, "screens", stdin=json.dumps(SCREENS))
        self.assertIn(f"Would store 2 screens for {SLUG}", preview)
        self.assertIn(f"{kit_names.COMMAND_PREFIX}design ui-design feed-intake screens", preview)
        self.assertEqual(snapshot(self.root), before)
        self.assertIn("no spec", self.no("design", "ui-design", "other-spec", "no"))
        self.assertIn("takes the spec slug and one answer", self.no("design", "ui-design", SLUG, "maybe"))
        self.assertIn("Refused", self.no("design", "ui-design", SLUG, "screens", "yes",
                                         stdin=json.dumps({"screens": [{"name": "x"}]})))
        self.assertEqual(snapshot(self.root), before)

    def test_ui_design_screens_stored_on_yes(self):
        before = snapshot(self.root)
        out = self.ok("design", "ui-design", SLUG, "screens", "yes", stdin=json.dumps(SCREENS))
        self.assertIn("Stored 2 screens", out)
        after = snapshot(self.root)
        changed = sorted(rel for rel in after if before.get(rel) != after[rel])
        self.assertEqual(changed, [f"{SPECS}/{SLUG}/ui/feed-detail.md", f"{SPECS}/{SLUG}/ui/feed-list.md"])
        page = after[f"{SPECS}/{SLUG}/ui/feed-list.md"].decode("utf-8")
        self.assertTrue(page.startswith("# Screen: Feed list\n\nShows each feed and when it last ran.\n"))
        self.assertIn("- A table of feeds\n- A filter\n", page)
        self.assertEqual(self.lines()[-1]["type"], "slice.created")  # no event: the pages are the record

    def test_skill_md_size_still_under_limit(self):
        text = (SKILL / "SKILL.md").read_text(encoding="utf-8")
        self.assertLessEqual(len(text.encode("utf-8")), 3000)
        self.assertEqual(re.findall(r"references/ui-design\.md", text), ["references/ui-design.md"])
        self.assertIn("| `ui-design` (trial) |", text)
        reference = (SKILL / "references" / "ui-design.md").read_bytes()
        self.assertLessEqual(len(reference), 1400)
        self.assertIn(b"Sign-off and data modelling are not part of this word.", reference)


if __name__ == "__main__":
    unittest.main()
