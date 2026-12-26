"""The question rules (C003): settled answers are said, not asked; defaults are stated; the questions left are one
prompt with one closing yes listing every write; cards are short and plain and say where they land; kit lint checks
the 2.0 `Card:` blocks; and with no questions tool every printed card opens with one line."""

from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
import unittest
from pathlib import Path

import support
import test_link
from support import V2, remove, temp_dir

from crav1_2 import cards
from crav1_2 import names as kit_names
from crav1_2.errors import EngineError
from crav1_2.link_to_spec import link_to_spec

HELP = V2 / "skills" / f"{kit_names.SKILL_PREFIX}help"


def _kit_lint():
    spec = importlib.util.spec_from_file_location("kit_lint_for_cards", support.REPO / "scripts" / "kit-lint.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


GOOD = [("Yes, write to tasks.md", "Writes the two task lines into tasks.md."),
        ("Not now", "Writes nothing; run the same words later.")]


class Asking(unittest.TestCase):
    def test_settled_answer_is_said_in_one_line_and_not_asked(self):
        ask = [{"key": "base", "question": "Which base branch?", "text": "Card: Which base branch?\n"},
               {"key": "scope", "question": "Keep the export?", "text": "Card: Keep the export?\n- **Keep it** "
                "(`keep`): The export stays in the spec.\n- **Drop it** (`drop`): The export leaves the spec.\n"}]
        left, said = cards.ask_open(ask, {"base": {"answer": "develop", "where": "from the spec"}})
        self.assertEqual([card["key"] for card in left], ["scope"])
        self.assertEqual(said, ["Already settled: Which base branch: develop (from the spec). Not asked again."])
        prompt = cards.one_prompt(cards=ask, record={"base": {"answer": "develop", "where": "from the spec"}})
        self.assertIn("Already settled: Which base branch", prompt)
        self.assertNotIn("Card: Which base branch?", prompt)
        self.assertIn("Card: Keep the export?", prompt)

    def test_a_yes_on_record_is_never_asked_again(self):
        ask = [{"key": "AP-1", "question": "Did the owner say yes?", "text": "Card: Did the owner say yes?\n"}]
        prompt = cards.one_prompt(cards=ask, record={"AP-1": {"answer": "yes", "where": "recorded 2026-12-20"}})
        self.assertEqual(prompt, "Already settled: Did the owner say yes: yes (recorded 2026-12-20). "
                                 "Not asked again.\n")
        self.assertNotIn("Card:", prompt)

    def test_an_obvious_default_is_picked_and_stated(self):
        self.assertEqual(cards.default_line("develop", "base"), "Using develop as the base.")
        prompt = cards.one_prompt(defaults=[("develop", "base")], writes=[("one line", "`spec.md`")])
        self.assertTrue(prompt.startswith("Using develop as the base.\n"))

    def test_the_closing_yes_lists_every_write_and_has_a_way_out(self):
        text = cards.closing_card([("2 lines under Steps", "`spec.md`"), ("1 task", "`tasks.md`")])
        lines = text.splitlines()
        self.assertEqual(lines[0], "On yes: 2 lines under Steps to `spec.md`; 1 task to `tasks.md`.")
        self.assertEqual(lines[1], "Card: Write these 2 changes?")
        self.assertTrue(lines[2].startswith("- **Yes, write to `spec.md`, `tasks.md` (Recommended)** (`yes`):"))
        self.assertTrue(lines[3].startswith("- **Change something** (`change-something`):"))
        self.assertTrue(lines[4].startswith("- **Not now** (`stop`): Writes nothing"))
        self.assertEqual(cards.printed_problems(text), [])
        with self.assertRaises(EngineError):
            cards.closing_card([])

    def test_typed_changes_use_the_free_text_answer_with_its_hint(self):
        text = cards.closing_card([("one line", "`spec.md`")])
        hinted = [line for line in text.splitlines() if cards.TYPED_HINT in line]
        self.assertEqual(len(hinted), 1)
        self.assertIn("`change-something`", hinted[0])

    def test_batch_card_prints_the_findings_table_and_the_on_yes_line_first(self):
        prompt = cards.one_prompt(findings=[
            {"id": "F1", "issue": "The step has no check", "options": ["add-check", "skip"],
             "recommendation": "add-check"},
            {"id": "F2", "issue": "Two names | one thing", "options": ["merge", "skip"]}],
            writes=[("1 check", "`plan.md`")])
        lines = prompt.splitlines()
        table = lines.index("| Id | Issue | Options | Recommendation |")
        self.assertIn("| F1 | The step has no check | add-check, skip | add-check |", lines)
        self.assertIn("| F2 | Two names / one thing | merge, skip | none: you choose |", lines)
        on_yes = next(i for i, line in enumerate(lines) if line.startswith("On yes:"))
        card = next(i for i, line in enumerate(lines) if line.startswith("Card:"))
        self.assertLess(table, on_yes)
        self.assertLess(on_yes, card)


class Wording(unittest.TestCase):
    def test_question_is_short_and_plain(self):
        self.assertEqual(cards.wording_problems("Start Add login page (T3)?", GOOD), [])
        self.assertTrue(any("brackets" in p for p in cards.wording_problems("Write it [now]?", GOOD)))
        self.assertTrue(any("kit term `slug`" in p for p in cards.wording_problems("Which slug?", GOOD)))
        self.assertTrue(any("long" in p for p in cards.wording_problems(" ".join(["word"] * 30) + "?", GOOD)))
        bad = {"question": "Keep the lines (all of them)?", "recommended": None, "missing_fact": "none yet",
               "options": [{"word": "keep-all", "impact": "Store every line in one note.", "undo": "Run it again."},
                           {"word": "stop", "impact": "Write nothing.", "undo": "Run it again."}]}
        with self.assertRaises(EngineError) as caught:
            cards.format_card(bad, why="", preamble="")
        self.assertIn("brackets", caught.exception.message)

    def test_one_question_per_card_and_no_option_corrects_itself(self):
        self.assertTrue(any("two questions" in p for p in cards.wording_problems("Write it? Or wait?", GOOD)))
        fixed = [GOOD[0], ("Not now", "Writes nothing, actually it keeps the draft")]
        self.assertTrue(any("corrects itself" in p for p in cards.wording_problems("Write it?", fixed)))

    def test_no_option_only_says_to_type_elsewhere_and_no_edits_option(self):
        for option in (("Edits", "You change the lines yourself."), ("Fix it", "Edit the file and run it again.")):
            with self.subTest(option=option):
                problems = cards.wording_problems("Write it?", [GOOD[0], option])
                self.assertTrue(any("type elsewhere" in p for p in problems))

    def test_options_name_the_destination_and_say_outcomes_not_script_words(self):
        self.assertTrue(any("does not say where it lands" in p for p in cards.wording_problems(
            "Write the lines?", [("Yes", "Writes them."), ("Not now", "Writes nothing at all.")])))
        self.assertTrue(any("script word" in p for p in cards.wording_problems(
            "Write it?", [("Yes, write to tasks.md", "Runs plan_check.py lint --root first."), GOOD[1]])))

    def test_a_card_about_what_the_user_saw_recommends_nothing(self):
        saw = [("It loaded", "The check is recorded as passed in the status page."),
               ("An error", "The check is recorded as failed.")]
        self.assertEqual(cards.wording_problems("What did the page show?", saw), [])
        self.assertTrue(any("recommends nothing" in p for p in
                            cards.wording_problems("What did the page show?", saw, recommended="It loaded")))

    def test_a_confirm_card_needs_a_second_option(self):
        self.assertTrue(any("second option" in p for p in cards.wording_problems("Write it?", GOOD[:1])))


class LinkPrompt(test_link.Repo):
    def test_the_dry_run_is_one_prompt_with_one_closing_yes(self):
        dry = link_to_spec(self.root, [test_link.SLUG, "dry-run"], self.finder([
            self.silent(), self.low("The weekly file can wait.")]))
        prompt = dry["prompt"]
        self.assertGreaterEqual(len(dry["cards"]), 2)
        self.assertIn(f"Answer these {len(dry['cards'])} together, one answer each, in one reply:", prompt)
        self.assertEqual(prompt.count("Card: Write these"), 1)
        self.assertLess(prompt.index("Question 2 of"), prompt.index("On yes:"))
        files = {item["file"] for item in dry["proposed_items"]}
        on_yes = next(line for line in prompt.splitlines() if line.startswith("On yes:"))
        for path in files:
            self.assertIn(f"`{path}`", on_yes)
        self.assertEqual(cards.printed_problems(prompt), [])


class KitLint(unittest.TestCase):
    def setUp(self):
        self.kit = temp_dir()
        self.addCleanup(lambda: remove(self.kit))
        engine = self.kit / support.KIT_V2
        (engine / "crav1_2").mkdir(parents=True)
        (engine / "crav1_2" / "names.py").write_text("", encoding="utf-8")
        self.skill = engine / "skills" / "sample-skill" / "SKILL.md"
        self.skill.parent.mkdir(parents=True)
        self.lint = _kit_lint()

    def problems(self, text: str) -> list[str]:
        self.skill.write_text(text, encoding="utf-8")
        return self.lint.card_problems_2_0(str(self.kit))

    def test_kit_lint_checks_the_2_0_card_blocks(self):
        self.assertEqual(self.lint.card_problems_2_0(str(support.REPO)), [], "the shipped 2.0 cards pass")
        good = ("Card: Write these 2 changes?\n- **Yes, write to tasks.md (Recommended)** (`yes`): Writes the two "
                "task lines.\n- **Not now** (`stop`): Writes nothing; run it again later.\n")
        self.assertEqual(self.problems(good), [])
        cases = {
            "brackets": "Card: Write the lines (all)?\n" + good.split("\n", 1)[1],
            "one option": "Card: Write it?\n- **Yes, write to tasks.md** (`yes`): Writes the task lines.\n",
            "two questions": "Card: Write it? Or wait?\n" + good.split("\n", 1)[1],
            "not first": ("Card: Keep it?\n- **Drop** (`drop`): The line leaves the spec file.\n"
                          "- **Keep (Recommended)** (`keep`): The line stays in the spec file.\n"),
            "where it lands": ("Card: Write the lines?\n- **Yes** (`yes`): Writes them all now.\n"
                               "- **Not now** (`stop`): Writes nothing at all.\n"),
            "Recommended on a question about what the user saw": (
                "Card: What did the page show?\n- **It loaded (Recommended)** (`loaded`): Records a pass on it.\n"
                "- **An error** (`error`): Records a failure on it.\n"),
            "type elsewhere": ("Card: Keep it?\n- **Keep** (`keep`): The line stays in the spec file.\n"
                               "- **Edits** (`edits`): You change the lines yourself.\n"),
        }
        for why, text in cases.items():
            with self.subTest(why=why):
                found = self.problems(text)
                self.assertTrue(any(why in problem for problem in found), found)
                self.assertTrue(all("sample-skill/SKILL.md:1: card wording:" in problem for problem in found))

    def test_the_rule_text_is_in_the_help_skill(self):
        text = (HELP / "references" / "question-cards.md").read_text(encoding="utf-8")
        for rule in ("Never ask what the conversation, the files or an earlier answer already settles",
                     "Using develop as the base.", "one closing yes", "no `Edits` option", "free-text answer",
                     "Id, Issue, Options and Recommendation", "no kit terms", "One question per card",
                     "**Yes, write to tasks.md**", "**Change something**", "never a script word",
                     "has no recommended option", cards.NO_TOOL_OPENER, cards.NO_TOOL_ENV):
            with self.subTest(rule=rule):
                self.assertIn(rule, text)
        self.assertIn("references/question-cards.md",
                      (HELP / "SKILL.md").read_text(encoding="utf-8"))


class NoQuestionsTool(unittest.TestCase):
    def run_cli(self, *words: str, missing: bool) -> str:
        env = {key: value for key, value in os.environ.items() if key != cards.NO_TOOL_ENV}
        env["PYTHONPATH"] = str(V2)
        if missing:
            env[cards.NO_TOOL_ENV] = "1"
        done = subprocess.run([sys.executable, "-X", "utf8", "-m", "crav1_2", *words], text=True,
                              capture_output=True, timeout=120, cwd=V2, env=env)
        self.assertEqual(done.returncode, 0, done.stderr)
        return done.stdout

    def test_every_printed_card_opens_with_the_line(self):
        shown = self.run_cli("words", "card", "help", "plain", missing=True)
        lines = shown.splitlines()
        card = next(i for i, line in enumerate(lines) if line.startswith("Card:"))
        self.assertEqual(lines[card - 1], cards.NO_TOOL_OPENER)
        self.assertNotIn(cards.NO_TOOL_OPENER, self.run_cli("words", "card", "help", "plain", missing=False))
        as_json = json.loads(self.run_cli("words", "card", "help", missing=True))
        texts = [value for value in as_json.values() if isinstance(value, str) and "Card:" in value]
        self.assertTrue(texts)
        for text in texts:
            self.assertIn(cards.NO_TOOL_OPENER + "\nCard:", text)

    def test_the_opener_reaches_nested_texts_once(self):
        old = os.environ.get(cards.NO_TOOL_ENV)
        self.addCleanup(lambda: os.environ.pop(cards.NO_TOOL_ENV, None) if old is None
                        else os.environ.__setitem__(cards.NO_TOOL_ENV, old))
        os.environ[cards.NO_TOOL_ENV] = "1"
        payload = {"cards": ["Lead.\n\nCard: One?\n- a", "no card here"], "n": 3}
        opened = cards.open_cards(payload)
        self.assertEqual(opened["cards"][0], f"Lead.\n\n{cards.NO_TOOL_OPENER}\nCard: One?\n- a")
        self.assertEqual(opened["cards"][1], "no card here")
        self.assertEqual(cards.open_cards(opened), opened, "the opener is added once")
        os.environ[cards.NO_TOOL_ENV] = "0"
        self.assertEqual(cards.open_cards(payload), payload)


if __name__ == "__main__":
    unittest.main()
