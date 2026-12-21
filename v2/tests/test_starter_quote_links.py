"""2.0.0-alpha.20: a relative Markdown link inside a quote points at the cited source, or becomes its text. The
log keeps the quote word for word. Synthetic fixtures built in the test.
"""

from __future__ import annotations

import posixpath
import unittest

import support  # noqa: F401  puts v2/ on sys.path before crav1_2 imports
from crav1_2.paths import note_rel
from support import SOT
from test_add_show import body_of
from test_starter_alpha20 import state_of
from test_starter_apply import SmallRepo

LINKED = "# Architecture\nSee [the design](design.md#store) for the store.\nRead [the overview](overview.md) first.\n"


class QuoteLinks(SmallRepo):
    """Bug 6: a relative Markdown link inside a quote points at the cited source, or becomes its text."""

    FILES = {"docs/arch.md": LINKED.encode(), "docs/design.md": b"# Design\n",
             "docs/overview.md": b"# Overview\n"}

    def test_the_rule(self):
        from crav1_2.citations import quote_links  # noqa: PLC0415

        cited = {"repo": "sample", "path": "docs/arch.md", "commit": "a" * 40}
        hosted = [{"repo": "sample", "url": "https://github.com/example/sample.git", "location": "."}]
        quote = "See [the design](design.md#store), [the site](https://example.com) and ![a sketch](sketch.png)."
        self.assertEqual(quote_links(quote, cited, hosted, f"{SOT}/2026-12-14-x"),
                         f"See [the design](https://github.com/example/sample/blob/{'a' * 40}/docs/design.md#store), "
                         "[the site](https://example.com) and a sketch.")
        self.assertEqual(quote_links("Up [there](../../outside.md).", cited, hosted, SOT), "Up there.")
        self.assertEqual(quote_links("See [the design](design.md).", {"copy": note_rel("2026-12-14-x", "a.md")},
                                     hosted, SOT), "See the design.")

    def test_the_note_page_and_the_facts_view(self):
        payload = {"paths": ["docs"], "date": "2026-12-14",
                   "verdicts": [{"path": "docs/overview.md", "verdict": "store", "reason": "a page a reader needs"},
                                {"path": "docs/arch.md", "verdict": "store", "reason": "a page a reader needs"}],
                   "notes": [{"slug": "architecture", "title": "Architecture", "kinds": ["document"],
                              "passages": [{"kind": "document", "who": "architecture page",
                                            "quote": "Read [the overview](overview.md) first."},
                                           {"path": "docs/design.md", "lines": "L1", "quote": "# Design"}]},
                             {"slug": "design", "title": "Design", "kinds": ["document"],
                              "passages": [{"path": "docs/arch.md", "lines": "L2",
                                            "quote": "See [the design](design.md#store) for the store."}]}]}
        body_of(self.apply("yes", payload=payload))
        page = (self.root / note_rel("2026-12-14-architecture")).read_text(encoding="utf-8")
        self.assertIn('"Read the overview first."', page)
        self.assertNotIn("](overview.md)", page)
        design = (self.root / note_rel("2026-12-14-design")).read_text(encoding="utf-8")
        # Links are relative to the page's own folder, so they climb out of the content root to the repo file.
        from_note = posixpath.relpath("docs/design.md", f"{SOT}/2026-12-14-design")
        self.assertTrue(from_note.startswith("../../../"))
        self.assertIn(f'"See [the design]({from_note}#store) for the store."', design)
        facts = (self.root / SOT / "facts.md").read_text(encoding="utf-8")
        from_facts = posixpath.relpath("docs/design.md", SOT)
        self.assertIn(f'"See [the design]({from_facts}#store) for the store."', facts)
        self.assertNotIn("](design.md", facts + design)
        # The log keeps the quote word for word.
        quotes = [item["quote"] for note in state_of(self.root)["notes"].values() for item in note["passage_list"]]
        self.assertIn("See [the design](design.md#store) for the store.", quotes)


if __name__ == "__main__":
    unittest.main()
