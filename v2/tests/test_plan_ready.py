"""make-plan's plan check (C068): the files it reads beside spec.md, the spec as the source of truth, the kept-open
questions as Risks entries, and the make-plan rules that keep it to planning. Synthetic names only."""

from __future__ import annotations

import unittest

from plan_fixtures import SLUG, git_repo, make_spec, plan_payload
from support import SPECS, open_question, remove, snapshot, temp_dir

from crav1_2 import names
from crav1_2 import view_model as vm
from crav1_2 import words as wt
from crav1_2.errors import EngineError
from crav1_2.fold import fold_events
from crav1_2.plan import plan_word
from crav1_2.repo import append_events, read_events

DIAGRAM_OK = "# Diagrams\n\n```mermaid\nflowchart LR\n  S1[Read the feed] --> S2[Retry once]\n```\n"
EXPORT_OK = "# The Feed intake feature\n\n### Requirement: AC2\n\nA failed import shall retry once.\n"
ADR = "# 0001 One reader module\n\nStatus: accepted\n\nThe feed is read by one reader module.\n"


class Base(unittest.TestCase):
    def setUp(self):
        self.root = temp_dir()
        self.addCleanup(lambda: remove(self.root))
        git_repo(self.root)
        make_spec(self.root)

    def put(self, rel: str, text: str) -> None:
        path = self.root / SPECS / SLUG / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def check(self) -> dict:
        return plan_word(self.root, ["check", SLUG], None)

    def refused(self, *words: str, payload: dict | None = None) -> str:
        with self.assertRaises(EngineError) as caught:
            plan_word(self.root, list(words), payload)
        return str(caught.exception)


class SideFiles(Base):
    """Line 2380: reads spec.md plus diagrams.md, adr/ and export/; a contradicting export or diagram stops."""

    def test_reads_diagrams_adr_and_export_when_they_agree(self):
        self.put("diagrams.md", DIAGRAM_OK)
        self.put("adr/0001-one-reader.md", ADR)
        self.put("export/openspec/spec.md", EXPORT_OK)
        out = self.check()
        self.assertTrue(out["ready"])
        rel = f"{SPECS}/{SLUG}"
        self.assertEqual(out["reads"], [f"{rel}/diagrams.md", f"{rel}/adr/0001-one-reader.md",
                                        f"{rel}/export/openspec/spec.md"])
        self.assertIn(f"Read beside spec.md: {rel}/diagrams.md, {rel}/adr/0001-one-reader.md, "
                      f"{rel}/export/openspec/spec.md", out["text"])
        self.assertTrue(self.write(yes=False)["card_text"])

    def test_nothing_beside_the_spec(self):
        out = self.check()
        self.assertEqual(out["reads"], [])
        self.assertIn("Read beside spec.md: nothing else", out["text"])

    def test_export_that_contradicts_the_spec_stops(self):
        self.put("export/openspec/spec.md", EXPORT_OK.replace("retry once", "retry 3 times"))
        self.assert_stops("export/openspec/spec.md line 5 says 3 for AC2")

    def test_export_that_adds_an_item_stops(self):
        self.put("export/ears.md", "- AC1: The nightly import shall read the partner feed.\n"
                                   "- AC9: The import shall mail the partner.\n")
        self.assert_stops("export/ears.md line 2 names AC9, which the spec does not have")

    def test_diagram_that_contradicts_the_spec_stops(self):
        self.put("diagrams.md", DIAGRAM_OK.replace("S2[Retry once]", "S2[Retry once] --> S3[Mail the partner]"))
        self.assert_stops("diagrams.md line 5 names S3, which the spec does not have")

    def test_an_adr_never_stops_the_check(self):
        self.put("adr/0001-one-reader.md", ADR + "\nIt covers AC7 and retries 5 times.\n")
        self.assertTrue(self.check()["ready"])

    def assert_stops(self, said: str) -> None:
        before = snapshot(self.root)
        for word in ("check", "missed"):
            text = self.refused(word, SLUG)
            self.assertIn("The spec is the source of truth", text)
            self.assertIn(said, text)
            self.assertIn(f"tighten-spec, `{wt.one_x('crav1-tighten-spec', SLUG)}`", text)
            self.assertIn(f"export-spec, `{wt.one_x('crav1-export-spec', SLUG)}`", text)
            self.assertNotIn(wt.command("walk", None, SLUG) + "`", text, "the stop names the skills, not the walk")
            self.assertIn("Nothing was written.", text)
        text = self.refused("write", SLUG, "yes", payload=plan_payload())
        self.assertIn(said, text)
        self.assertEqual(before, snapshot(self.root), "a stopped check writes nothing")
        self.assertFalse((self.root / SPECS / SLUG / "plan.md").exists())

    def write(self, yes: bool = True, payload: dict | None = None) -> dict:
        return plan_word(self.root, ["write", SLUG, *(["yes"] if yes else [])], payload or plan_payload())

    def test_make_plan_guide_says_what_the_check_reads(self):
        text = make_plan_text()
        self.assertIn("Beside `spec.md` it reads the spec's `diagrams.md`, `adr/` and `export/`", text)
        self.assertIn("The spec is the source of truth", text)
        self.assertIn("points to tighten-spec or export-spec", text)


def make_plan_text() -> str:
    from support import V2  # noqa: PLC0415

    return (V2 / "skills" / f"{names.SKILL_PREFIX}walk" / "references" / "make-plan.md").read_text(encoding="utf-8")


if __name__ == "__main__":
    unittest.main()
