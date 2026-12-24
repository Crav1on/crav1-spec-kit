"""The small starter items of 2.0.0-alpha.20: note kinds in judge.md, starter check on picks and spans, the
verdict table, the cited-in-place count, copies no passage quotes, the decisions order, plain, full stored paths
and clipped changed lines. Synthetic fixtures built in the test.
"""

from __future__ import annotations

import json
import re
import unittest
from pathlib import Path

import support  # noqa: F401  puts v2/ on sys.path before crav1_2 imports
from crav1_2 import names as kit_names  # noqa: E402
from crav1_2.paths import note_rel, sot_rel
from crav1_2.schema import KINDS
from crav1_2.starter_check import check
from test_add_show import body_of, run
from test_starter_alpha20 import OPS
from test_starter_apply import SmallRepo

SKILL = Path(__file__).resolve().parents[1] / "skills" / f"{kit_names.SKILL_PREFIX}add-to-sot"


class SkillText(unittest.TestCase):
    def test_judge_lists_the_kinds_and_the_kind_of_a_code_only_note(self):
        judge = (SKILL / "references" / "import-repo-judge.md").read_text(encoding="utf-8")
        for kind in KINDS:
            self.assertIn(f"`{kind}`", judge)
        self.assertIn("a note whose passages are all cited code or config is `fact`", judge)

    def test_the_tree_names_plain(self):
        self.assertIn("starter apply plain", (SKILL / "references" / "import-repo.md").read_text(encoding="utf-8"))


class Checks(SmallRepo):
    FILES = {"docs/guide.md": b"# Guide\nRun the sample.\n"}

    def test_a_pick_outside_its_options_is_named(self):
        result = check(self.root, {"decisions": [{"question": "Where does state live?", "options": ["a cache", "a file"],
                                                  "chosen": "a database", "source": "docs/guide.md"}]})
        self.assertFalse(result["ok"])
        self.assertEqual(result["problems"][0]["what"],
                         'the pick "a database" is not one of the options of "Where does state live?"')

    def test_a_span_past_the_end_names_the_line_count_and_the_check_exits_1(self):
        payload = {"quotes": [{"path": "docs/guide.md", "lines": "L40", "quote": "Run the sample."}]}
        done = run(self.root, "starter", "check", stdin=json.dumps(payload))
        self.assertEqual(done.returncode, 1)
        self.assertEqual(json.loads(done.stdout)["problems"][0]["what"],
                         "quote 1: L40-L40 is past the end of the file, which has 2 lines")
        fine = run(self.root, "starter", "check", stdin=json.dumps({"quotes": [
            {"path": "docs/guide.md", "lines": "L2", "quote": "Run the sample."}]}))
        self.assertEqual(fine.returncode, 0)

    def test_the_preview_names_the_decision_whose_pick_is_not_an_option(self):
        payload = {"paths": ["docs"], "date": "2026-12-14",
                   "notes": [{"slug": "guide", "title": "Guide", "kinds": ["document"],
                              "passages": [{"path": "docs/guide.md", "lines": "L2", "quote": "Run the sample."}]}],
                   "decisions": [{"note": "guide", "passage": 1, "question": "How is it run?",
                                  "options": ["one command", "two commands"], "chosen": "a script", "why": "simple"}]}
        refused = self.apply(payload=payload)
        self.assertEqual(refused.returncode, 2)
        self.assertIn('Refused: the decision "How is it run?" (note guide passage 1, pick "a script"): the pick is '
                      "not one of the options.", refused.stderr)


class PreviewLines(SmallRepo):
    FILES = {"docs/ops.md": OPS.encode(), "docs/guide.md": b"# Guide\nRun the sample.\n",
             "docs/extra.md": b"# Extra\nNothing quoted here.\n"}

    def payload(self, **over) -> dict:
        data = {"paths": ["docs"], "date": "2026-12-14",
                "verdicts": [{"path": "docs/", "verdict": "store", "reason": "documents a reader needs"}],
                "notes": [{"slug": "guide", "title": "Guide", "kinds": ["document"],
                           "passages": [{"kind": "document", "who": "guide", "quote": "Run the sample."}]}]}
        data.update(over)
        return data

    def test_the_verdict_table_lists_a_cited_instead_file_once_and_the_count_is_stable(self):
        preview = body_of(self.apply(payload=self.payload()))["text"]
        self.assertIn("- docs/: store, 2 files, documents a reader needs\n", preview)
        self.assertEqual(preview.count("docs/ops.md: store, cited instead"), 1)
        self.assertIn("Load next: references/candidates.md", preview)
        cited = re.search(r"Cited in place: .*", preview).group(0)
        done = body_of(self.apply("yes", payload=self.payload()))["text"]
        self.assertIn(cited, done)
        again = body_of(self.apply(payload=self.payload()))["text"]
        self.assertIn(cited, again)

    def test_a_copy_no_passage_quotes_is_reported_with_its_full_path(self):
        preview = body_of(self.apply(payload=self.payload()))["text"]
        self.assertIn("Stored with the first note, though no passage quotes or cites it (add a passage that quotes "
                      "it, or cite the file instead):\n- docs/extra.md with note guide\n", preview)
        self.assertIn(f"- docs/extra.md: stored as {note_rel('2026-12-14-guide', 'extra.md')}\n", preview)
        self.assertNotIn("- docs/guide.md with note guide", preview)

    def test_a_changed_line_is_cut_around_its_marker(self):
        from crav1_2.starter_apply import clip  # noqa: PLC0415

        line = "x" * 110 + " [redacted: personal data] tail " + "y" * 30
        shown = clip(line)
        self.assertIn("[redacted: personal data]", shown)
        self.assertLessEqual(len(shown), 130)
        self.assertEqual(clip("short [email]"), "short [email]")


class DecisionOrder(SmallRepo):
    FILES = {"docs/choices.md": "".join(f"Pick {n} is option a because reason {n}.\n" for n in range(1, 9)).encode()}

    def test_sot_decisions_and_show_sot_list_decisions_in_one_order(self):
        payload = {"paths": ["docs"], "date": "2026-12-14",
                   "notes": [{"slug": "choices", "title": "Choices", "kinds": ["document"],
                              "passages": [{"path": "docs/choices.md", "lines": f"L{n}",
                                            "quote": f"Pick {n} is option a because reason {n}."}
                                           for n in range(1, 9)]}],
                   "decisions": [{"note": "choices", "passage": n, "question": f"Question {n}?",
                                  "options": ["option a", "option b"], "chosen": "option a", "why": f"reason {n}"}
                                 for n in range(1, 9)]}
        body_of(self.apply("yes", payload=payload))
        written = (self.root / sot_rel("decisions.md")).read_text(encoding="utf-8")
        shown = body_of(run(self.root, "show-sot", "decisions"))["text"]
        order = re.findall(r"Question \d\?", written)
        self.assertEqual(len(order), 8)
        self.assertEqual(order, re.findall(r"Question \d\?", shown))


if __name__ == "__main__":
    unittest.main()
