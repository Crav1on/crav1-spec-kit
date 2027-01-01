"""make-plan's plan check (C068): the files it reads beside spec.md, the spec as the source of truth, the kept-open
questions as Risks entries, and the make-plan rules that keep it to planning. Synthetic names only."""

from __future__ import annotations

import unittest

from plan_fixtures import SLUG, git_repo, make_spec, plan_payload, spec_payload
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
    """Line 2380: reads spec.md plus diagrams.md, adr/ and export/; a clear contradiction stops, a fuzzy one warns."""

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
        # A clear contradiction: the spec's AC2 says 2, the export's AC2 says 3, both written as digits.
        self.use_digit_spec()
        self.put("export/openspec/spec.md", EXPORT_OK.replace("retry once", "retry 3 times"))
        self.assert_stops("export/openspec/spec.md line 5 says 3 for AC2, which the spec's AC2 does not say")

    def test_a_digit_against_a_number_in_words_warns(self):
        # Was a stop: the spec says once and the export a digit. A number in words against digits only warns.
        self.put("export/openspec/spec.md", EXPORT_OK.replace("retry once", "retry 3 times"))
        self.assert_warns("export/openspec/spec.md", 5, "says 3 for AC2, where the spec's AC2 says once")

    def test_once_against_1_time_warns_and_becomes_a_risk(self):
        state = fold_events(read_events(self.root))
        question = open_question(self.root, vm.slices_by_slug(state)[SLUG]["slice"], "Which partner sends it?", 1)
        self.put("export/openspec/spec.md", EXPORT_OK.replace("retry once", "retry 1 time"))
        risks = self.assert_warns("export/openspec/spec.md", 5, "says 1 for AC2, where the spec's AC2 says once")
        from crav1_2.ids import handle  # noqa: PLC0415

        self.assertEqual(len([line for line in risks if handle(question) in line and "is kept open" in line]), 1,
                         "the kept-open question keeps its own Risks entry beside the warning")

    def test_a_number_in_words_against_digits_in_the_spec_warns(self):
        self.use_digit_spec()
        self.put("export/openspec/spec.md", EXPORT_OK.replace("retry once", "retry twice"))
        self.assert_warns("export/openspec/spec.md", 5, "says twice for AC2, where the spec's AC2 says 2")

    def test_an_s3_storage_name_warns_without_stopping(self):
        self.put("diagrams.md", DIAGRAM_OK.replace("S2[Retry once]\n", "S2[Retry once]\n"
                                                   "  S2 -->|keeps a copy in S3| Store[(Feed store)]\n"))
        self.assert_warns("diagrams.md", 6, "names S3, which the spec does not have as an item id")

    def test_an_s3_in_running_text_warns_without_stopping(self):
        self.put("export/openspec/spec.md", EXPORT_OK + "The import keeps the feed files in S3 between runs.\n")
        self.assert_warns("export/openspec/spec.md", 6, "names S3, which the spec does not have as an item id")

    def test_a_clear_contradiction_stops_beside_a_fuzzy_mismatch(self):
        self.put("export/openspec/spec.md", EXPORT_OK.replace("retry once", "retry 3 times")
                 + "- AC9: The import shall mail the partner.\n")
        self.assert_stops("export/openspec/spec.md line 6 names AC9, which the spec does not have")

    def test_export_that_adds_an_item_stops(self):
        self.put("export/ears.md", "- AC1: The nightly import shall read the partner feed.\n"
                                   "- AC9: The import shall mail the partner.\n")
        self.assert_stops("export/ears.md line 2 names AC9, which the spec does not have")

    def test_diagram_that_contradicts_the_spec_stops(self):
        self.put("diagrams.md", DIAGRAM_OK.replace("S2[Retry once]", "S2[Retry once] --> S3[Mail the partner]"))
        self.assert_stops("diagrams.md line 5 names S3, which the spec does not have")

    def test_an_adr_is_read_with_the_same_rule(self):
        # Was: an ADR never stops. ADRs are read now: an agreeing one passes, a fuzzy one warns, a clear one stops.
        self.put("adr/0001-one-reader.md", ADR)
        self.assertEqual(self.check()["warnings"], [])
        self.put("adr/0001-one-reader.md", ADR + "\n- AC7: The import mails the partner.\n")
        self.assert_stops("adr/0001-one-reader.md line 7 names AC7, which the spec does not have")
        self.put("adr/0001-one-reader.md", ADR + "\nIt covers AC7 and retries 5 times.\n")
        self.assert_warns("adr/0001-one-reader.md", 7, "names AC7, which the spec does not have as an item id")

    def test_an_adr_that_gives_another_digit_stops(self):
        self.use_digit_spec()
        self.put("adr/0002-retry.md", "# 0002 Retry\n\n## AC2\n\nA failed import retries 5 times.\n")
        self.assert_stops("adr/0002-retry.md line 5 says 5 for AC2, which the spec's AC2 does not say")

    def test_other_digits_stop_even_beside_a_number_in_words(self):
        # The spec's AC2 says 2 and also one partner in words; the export's AC2 says 3. Differing digits always stop.
        self.use_digit_spec("AC2: A failed import retries 2 times for one partner.")
        self.put("export/openspec/spec.md", EXPORT_OK.replace("shall retry once", "retries 3 times"))
        self.assert_stops("export/openspec/spec.md line 5 says 3 for AC2, which the spec's AC2 does not say")

    def test_an_adr_that_writes_the_number_in_words_warns(self):
        self.use_digit_spec()
        self.put("adr/0002-retry.md", "# 0002 Retry\n\n## AC2\n\nA failed import retries two times.\n")
        self.assert_warns("adr/0002-retry.md", 5, "says two for AC2, where the spec's AC2 says 2")

    def test_a_yaml_export_is_read_and_a_binary_one_is_only_listed(self):
        self.put("export/spec.yaml", "requirements:\n  - id: AC2\n    kind: rule\n    text: A failed import retries "
                                     "once.\n")
        self.put("export/spec.pdf", "%PDF AC9 retries 7 times\n")
        self.put("adr/sketch.png", "PNG AC9 retries 7 times\n")
        out = self.check()
        self.assertIn(f"{SPECS}/{SLUG}/export/spec.pdf", out["reads"])
        self.assertIn(f"{SPECS}/{SLUG}/adr/sketch.png", out["reads"])
        self.assertEqual(out["warnings"], [], "a binary file is listed, not compared")
        # Was a stop: the spec's AC2 says once and the export 4. Now a warning; a clear one in the yaml stops.
        self.put("export/spec.yaml", "requirements:\n  - id: AC9\n    kind: rule\n    text: A failed import mails "
                                     "the partner.\n")
        self.assert_stops("export/spec.yaml line 2 names AC9, which the spec does not have")
        self.put("export/spec.yaml", "requirements:\n  - id: AC2\n    kind: rule\n    text: A failed import retries "
                                     "4 times.\n")
        self.assert_warns("export/spec.yaml", 4, "says 4 for AC2, where the spec's AC2 says once")

    def use_digit_spec(self, ac2: str = "AC2: A failed import retries 2 times.") -> None:
        """A fresh repo whose spec writes its AC2 number as a digit: A failed import retries 2 times."""
        from crav1_2.repo import init_repo  # noqa: PLC0415
        from crav1_2.spec_new import new_spec  # noqa: PLC0415
        from crav1_2.spec_steps import split_steps_word  # noqa: PLC0415

        self.root = temp_dir()
        self.addCleanup(lambda root=self.root: remove(root))
        git_repo(self.root)
        init_repo(self.root)
        payload = spec_payload()
        payload["sections"]["Acceptance checks"][1] = {"text": ac2}
        new_spec(self.root, [SLUG, "yes"], payload)
        split_steps_word(self.root, [SLUG, "yes"], {"steps": [{"outcome": "The import reads the feed"},
                                                              {"outcome": "The import retries"}]})

    def assert_warns(self, rel: str, line: int, said: str) -> list[str]:
        """check, missed and write go on; the warning names the file and its line, and plan.md gets one Risks line
        naming the side file and what differs. Nobody is asked about it. Returns the Risks lines."""
        path = f"{SPECS}/{SLUG}/{rel}"
        out = self.check()
        self.assertTrue(out["ready"])
        warned = f"{path} line {line} {said}"
        self.assertTrue(any(row.startswith(warned) for row in out["warnings"]), out["warnings"])
        self.assertIn(f"  - Warning: {path} line {line} {said}", out["text"])
        plan_word(self.root, ["missed", SLUG], None)
        card = self.write(yes=False)["card_text"]
        self.assertEqual(card.count("Card:"), 1, "the one recap card is the only question")
        self.write()
        text = (self.root / SPECS / SLUG / "plan.md").read_text(encoding="utf-8")
        risks = [row[2:] for row in text.split("## Risks", 1)[1].splitlines() if row.startswith("- ")]
        self.assertIn("The partner may change the feed columns.", risks, "the worker's own risks stay")
        self.assertIn(f"The side file {path} differs from the spec at line {line}: it {said}", "\n".join(risks))
        self.assertEqual(len([row for row in risks if row.startswith(f"The side file {path} ")]),
                         len([row for row in out["warnings"] if row.startswith(f"{path} ")]))
        return risks

    def assert_stops(self, said: str) -> None:
        before = snapshot(self.root)
        for word in ("check", "missed"):
            text = self.refused(word, SLUG)
            self.assertIn("The spec is the source of truth", text)
            self.assertIn("an export, a diagram or an ADR beside it contradicts it", text)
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
        self.assertIn("is a warning with its file and line, and `plan write` adds it as its own line under "
                      "`## Risks`; do not ask about it", text)


class KeptOpenRisks(Base):
    """Line 2383: ready with leftovers; each kept-open question is its own Risks entry, and nobody is asked."""

    def setUp(self):
        super().setUp()
        state = fold_events(read_events(self.root))
        self.slice = vm.slices_by_slug(state)[SLUG]["slice"]
        self.first = open_question(self.root, self.slice, "Which partner sends the test feed?", 1)
        self.second = open_question(self.root, self.slice, "Does a late feed count as failed after 2 hours?", 2)

    def hold(self, question: str) -> None:
        from crav1_2.ulid import ulid  # noqa: PLC0415

        append_events(self.root, [{"v": 1, "id": ulid(), "at": "2026-11-26T10:00:00+01:00", "by": "engine",
                                   "type": "question.held", "data": {"question": question, "scope": "full"}}])

    def risks(self) -> list[str]:
        text = (self.root / SPECS / SLUG / "plan.md").read_text(encoding="utf-8")
        part = text.split("## Risks", 1)[1]
        return [line[2:] for line in part.splitlines() if line.startswith("- ")]

    def test_each_kept_open_question_is_its_own_risks_entry(self):
        from crav1_2.ids import handle  # noqa: PLC0415

        out = self.check()
        self.assertTrue(out["ready"], "an open question that holds nothing does not stop the plan")
        self.assertEqual(len(out["kept_open"]), 2)
        self.assertIn("Kept-open questions, each its own Risks entry in plan.md: 2", out["text"])
        plan_word(self.root, ["write", SLUG, "yes"], plan_payload())
        risks = self.risks()
        self.assertIn("The partner may change the feed columns.", risks, "the worker's own risks stay")
        first = [line for line in risks if handle(self.first) in line]
        second = [line for line in risks if handle(self.second) in line]
        self.assertEqual(len(first), 1)
        self.assertEqual(len(second), 1)
        self.assertNotEqual(first, second, "each question is its own entry")
        self.assertTrue(first[0].endswith("Which partner sends the test feed?"))
        self.assertTrue(second[0].endswith("Does a late feed count as failed after 2 hours?"))
        self.assertIn("is kept open and the plan goes around it", first[0])

    def test_no_question_about_parking_keeping_or_answering(self):
        from crav1_2.ids import handle  # noqa: PLC0415

        out = plan_word(self.root, ["write", SLUG], plan_payload())
        self.assertIn(f"Question {handle(self.first)} is still open: Which partner sends the test feed?",
                      out["missed"], "what-have-I-missed lists the open question as a point, not a question")
        card = out["card_text"]
        self.assertEqual(card.count("Card:"), 1, "the one recap card is the only question")
        for word in ("park", "Keep it", "keep it open?", "Answer it", "answer it now"):
            self.assertNotIn(word, card)
        self.assertEqual(sum(1 for line in out["plan_text"].splitlines() if "is kept open" in line), 2)
        text = make_plan_text()
        self.assertIn("Do not ask whether to park it, keep it or answer it", text)
        self.assertIn("writes each such question as its own entry under `## Risks` in plan.md", text)

    def test_a_question_that_holds_planning_still_stops(self):
        self.hold(self.first)
        before = snapshot(self.root)
        text = self.refused("check", SLUG)
        self.assertIn("holds planning", text)
        self.assertIn("Which partner sends the test feed?", text)
        self.refused("write", SLUG, "yes", payload=plan_payload())
        self.assertEqual(before, snapshot(self.root))
        self.assertFalse((self.root / SPECS / SLUG / "plan.md").exists())


class PlanningOnly(unittest.TestCase):
    """Lines 2387 and 2388: the make-plan guide, which the walk's make-plan word reads, keeps the run to planning."""

    def setUp(self):
        self.text = make_plan_text()
        self.rules = self.text.split("## Planning only", 1)[1].split("\n## ", 1)[0]

    def test_the_walk_reads_the_make_plan_guide(self):
        from support import V2  # noqa: PLC0415

        skill = (V2 / "skills" / f"{names.SKILL_PREFIX}walk" / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("| `make-plan <slug>` | `references/make-plan.md` |", skill)
        self.assertIn("## Planning only", self.text)

    def test_refuses_application_code_and_sends_a_build_to_a_new_chat(self):
        self.assertIn("make-plan writes no feature file, no refactor and no scaffold", self.rules)
        self.assertIn("When the user asks to build, say no and tell them to start a new chat with the plan",
                      self.rules)

    def test_limits_of_planning(self):
        self.assertIn("Do not use the host plan UI (Cursor Plan Mode or Claude Code plan mode) as a substitute for "
                      "the files", self.rules)
        self.assertIn("write them even when the host shows its own plan", self.rules)
        self.assertIn("Do not invent endpoints, entities, screens or a performance goal the spec does not require",
                      self.rules)
        self.assertIn("Do not run review-security, review-pr or suggest-tests", self.rules)


def make_plan_text() -> str:
    from support import V2  # noqa: PLC0415

    return (V2 / "skills" / f"{names.SKILL_PREFIX}walk" / "references" / "make-plan.md").read_text(encoding="utf-8")


if __name__ == "__main__":
    unittest.main()
