"""Few questions, on plain cards with one closing yes (C003), through the real link-notes flow and the card rules.

The remaining questions share one batch card: its findings table and its `On yes:` line come first, and one yes
writes everything. Going one by one ends on one closing yes that lists every write. A gap this user already
answered is not asked again; another person's answer does not count. Synthetic data only.
"""

from __future__ import annotations

import subprocess
import unittest

import samples
import support  # noqa: F401  puts v2/ on sys.path before crav1_2 imports
from crav1_2 import cards
from crav1_2.errors import EngineError
from crav1_2.link_to_spec import link_to_spec
from crav1_2.repo import append_events, read_events
from test_link import NOTE, OUTBOUND, SLUG, Repo
from test_review import ReviewCase

TABLE = "| Id | Issue | Options | Recommendation |"


class Batch(Repo):
    def items(self):
        return [self.silent(), self.low("The weekly file can wait.")]

    def test_one_prompt_with_the_findings_table_and_on_yes_then_one_yes_writes_all(self):
        opened = link_to_spec(self.root, [SLUG], self.finder(self.items()))
        text = opened["card_text"]
        self.assertFalse(opened["wrote"])
        self.assertEqual(len(opened["cards"]), 1)  # one prompt, not one card per turn
        self.assertIn(TABLE, text)
        self.assertIn("Card: Apply all 3 recommendations?", text)
        lines = text.splitlines()
        card = lines.index("Card: Apply all 3 recommendations?")
        self.assertLess(lines.index(TABLE), card)  # the table comes before the card
        self.assertTrue(lines[card + 1].startswith("On yes: Silent gap: "))
        self.assertIn(": add-pointer", lines[card + 1])
        self.assertIn(": accept-all", lines[card + 1])
        self.assertIn(": close-all", lines[card + 1])
        self.assertTrue(lines[card + 2].startswith(f"- **Yes, write to `{support.SPECS}/{SLUG}/spec.md`"))
        self.assertIn("(Recommended)", lines[card + 2])
        self.assertIn("**Not now**", text)
        self.assertEqual(cards.text_problems(text), [])
        self.assertNotIn(OUTBOUND, self.spec_path().read_text(encoding="utf-8"))
        done = link_to_spec(self.root, ["apply-all"], {})
        self.assertTrue(done["wrote"])
        self.assertIn(OUTBOUND, self.spec_path().read_text(encoding="utf-8"))
        chosen = sorted(event["data"]["chosen"] for event in read_events(self.root)
                        if event["type"] == "decision.recorded")
        self.assertIn("add-pointer", chosen)
        self.assertTrue(all(rec["status"] == "answered" for rec in self.questions().values()))

    def test_one_by_one_ends_on_one_closing_yes_that_lists_every_write(self):
        link_to_spec(self.root, [SLUG], self.finder(self.items()))
        first = link_to_spec(self.root, ["one-by-one"], {})
        self.assertIn("Card: What should the spec do with this silent gap?", first["card_text"])
        self.assertNotIn(TABLE, first["card_text"])
        link_to_spec(self.root, ["add-pointer"], {})
        link_to_spec(self.root, ["accept-all"], {})
        closing = link_to_spec(self.root, ["close-all"], {})
        self.assertFalse(closing["wrote"])
        text = closing["card_text"]
        self.assertIn("Card: Write these", text)
        self.assertIn(f"`{support.SPECS}/{SLUG}/spec.md`: Constraints: {OUTBOUND}", text)
        self.assertIn("**Change something** (`change-something`)", text)
        self.assertIn(cards.CHANGE_HINT, text)  # the typed change carries its hint on that option
        self.assertIn("**Not now** (`not-now`)", text)
        self.assertEqual(cards.text_problems(text), [])
        self.assertNotIn(OUTBOUND, self.spec_path().read_text(encoding="utf-8"))  # nothing before the yes
        again = link_to_spec(self.root, ["change-something", "1"], {})
        self.assertIn("Card: What should the spec do with this silent gap?", again["card_text"])
        link_to_spec(self.root, ["leave-out"], {})
        link_to_spec(self.root, ["accept-all"], {})
        closing = link_to_spec(self.root, ["close-all"], {})
        self.assertNotIn(OUTBOUND, closing["card_text"])  # the changed answer writes no line
        parked = link_to_spec(self.root, ["not-now"], {})
        self.assertTrue(parked["parked"])
        self.assertNotIn(OUTBOUND, self.spec_path().read_text(encoding="utf-8"))
        with self.assertRaises(EngineError):
            link_to_spec(self.root, ["add-pointer"], {})
        done = link_to_spec(self.root, ["resume", "yes"], {})
        self.assertTrue(done["wrote"])
        chosen = [event["data"]["chosen"] for event in read_events(self.root) if event["type"] == "decision.recorded"]
        self.assertIn("leave-out", chosen)
        self.assertNotIn("add-pointer", chosen)

    def test_the_first_cards_own_word_on_the_batch_card_ends_on_the_closing_yes(self):
        from crav1_2.link_to_spec import EVENTS  # noqa: PLC0415

        opened = link_to_spec(self.root, [SLUG], self.finder(self.items()))
        self.assertIn(TABLE, opened["card_text"])
        spec, logged = self.spec_path().read_text(encoding="utf-8"), len(read_events(self.root))
        for word in ("add-pointer", "accept-all", "close-all"):  # add-pointer is the first card's own word
            shown = link_to_spec(self.root, [word], {})
            self.assertFalse(shown["wrote"])
            self.assertNotIn(TABLE, shown["card_text"])  # card by card from here
            self.assertEqual(self.spec_path().read_text(encoding="utf-8"), spec)  # nothing before the closing yes
            self.assertEqual(len(read_events(self.root)), logged)
        text = shown["card_text"]
        self.assertIn("Card: Write these 5 changes?", text)
        where = f"{support.SPECS}/{SLUG}"
        for row in (f"1. `{where}/spec.md`: Constraints: {OUTBOUND}",
                    f"2. `{where}/spec.md`: Constraints: The weekly file can wait.",
                    f"3. `{where}/status.md`: Answered questions: ", f"4. `{where}/status.md`: Answered questions: ",
                    f"5. `{EVENTS}`: 3 answers, as events"):
            self.assertIn("\n" + row, text)
        self.assertIn("**Change something** (`change-something`)", text)
        self.assertIn("**Not now** (`not-now`)", text)
        self.assertEqual(cards.text_problems(text), [])
        # Changing an answer goes back to that card and ends on the closing yes again, still writing nothing.
        again = link_to_spec(self.root, ["change-something", "2"], {})
        self.assertIn("Card: These low-impact gaps can be recorded as assumptions.", again["card_text"])
        link_to_spec(self.root, ["skip"], {})
        closing = link_to_spec(self.root, ["close-all"], {})
        self.assertFalse(closing["wrote"])
        self.assertIn("Card: Write these 4 changes?", closing["card_text"])
        self.assertNotIn("The weekly file can wait.", closing["card_text"])
        self.assertEqual(self.spec_path().read_text(encoding="utf-8"), spec)
        self.assertEqual(len(read_events(self.root)), logged)
        done = link_to_spec(self.root, ["yes"], {})
        self.assertTrue(done["wrote"])
        after = self.spec_path().read_text(encoding="utf-8")
        self.assertIn(OUTBOUND, after)
        self.assertNotIn("The weekly file can wait.", after)
        self.assertTrue(all(rec["status"] == "answered" for rec in self.questions().values()))
        chosen = sorted(event["data"]["chosen"] for event in read_events(self.root)
                        if event["type"] == "decision.recorded")
        self.assertIn("add-pointer", chosen)

    def test_a_single_card_is_not_batched_and_batch_words_need_a_batch(self):
        opened = link_to_spec(self.root, [SLUG], self.finder([self.silent(holds=[])]))
        self.assertIn(TABLE, opened["card_text"])  # a gap and the answers: two cards, one batch
        link_to_spec(self.root, ["one-by-one"], {})
        last = link_to_spec(self.root, ["add-pointer"], {})
        self.assertNotIn(TABLE, last["card_text"])
        with self.assertRaises(EngineError):
            link_to_spec(self.root, ["apply-all"], {})


class NoReAsk(Repo):
    def test_an_answer_on_record_is_not_asked_again_and_only_counts_for_its_user(self):
        link_to_spec(self.root, [SLUG], self.finder([self.silent()]))
        for word in ("one-by-one", "leave-out", "skip", "yes"):
            out = link_to_spec(self.root, [word], {})
        self.assertTrue(out["wrote"])
        again = link_to_spec(self.root, [SLUG, f"note-{NOTE}"], self.finder([self.silent()]))
        text = again["card_text"]
        self.assertEqual(len(again["settled"]), 1)
        self.assertTrue(text.startswith("Already settled: the silent gap"))
        self.assertIn("was answered leave-out on", text)
        self.assertNotIn("What should the spec do with this silent gap?", text)
        self.assertNotIn("Silent gap:", text)
        link_to_spec(self.root, ["skip"], {})
        # A yes on record counts for the user who gave it: another person is asked.
        subprocess.run(["git", "init", "-q"], cwd=self.root, check=True)
        subprocess.run(["git", "config", "user.name", samples.ORG], cwd=self.root, check=True)
        other = link_to_spec(self.root, [SLUG, f"note-{NOTE}"], self.finder([self.silent()]))
        self.assertEqual(other["settled"], [])
        self.assertIn("Silent gap:", other["card_text"])


class PromiseCard(ReviewCase):
    """review-pr: a reply you posted that promised a change makes the fix plan card lead with keeping it."""

    def setUp(self):
        super().setUp()
        from crav1_2 import ship_git  # noqa: PLC0415
        from crav1_2.ids import new_id  # noqa: PLC0415

        append_events(self.project, [ship_git.event("pr.opened", {
            "pr": new_id("pr"), "number": 41, "branch": self.branch_id, "into": "main"})])

    def plan(self, login: str):
        from unittest import mock  # noqa: PLC0415
        from crav1_2 import host_read  # noqa: PLC0415

        with mock.patch.object(host_read, "signed_in", return_value=login):
            return self.review(["open", "threads"], "fix-plan", "41")[0]

    def test_the_fix_plan_card_keeps_a_posted_promise_first(self):
        from unittest import mock  # noqa: PLC0415
        from crav1_2 import host_read  # noqa: PLC0415

        plain = self.plan("person-a")
        self.assertIn("Card: Apply this fix plan?\n- **Yes, fix on ", plain["card_text"])
        self.assertNotIn("Promised:", plain["card_text"])
        self.assertEqual(cards.text_problems(plain["card_text"]), [])
        thread = str(plain["rows"][-1]["thread"])
        with mock.patch.object(host_read, "signed_in", return_value="person-a"):
            self.review(["open", "threads"], "thread", "41", thread, "reply", "I will fix the heading.", "yes")
        kept = self.plan("person-a")
        text = kept["card_text"]
        self.assertTrue(text.startswith(f"Promised: I will fix the heading. (thread {thread})\nCard: "))
        self.assertIn(f"- **Keep the promise: fix thread {thread} on ", text)
        self.assertEqual(str(kept["rows"][0]["thread"]), thread)  # the promised row comes first
        self.assertEqual(cards.text_problems(text), [])
        # The promise is the posted reply of the signed-in user only; another login's reply is not theirs.
        self.assertNotIn("Promised:", self.plan("person-b")["card_text"])


BAD_CARDS = """# A skill with broken cards

Card: Write the notes (all of them)?
- **Yes (Recommended)**: writes every note now.

Card: Keep the payload as it is?
- **Keep it (Recommended)**: keeps the lines as they are now.
- **Drop it**: drops the lines from this run.

Card: Which one? Or both?
- **First**: keeps the first note only.
- **Second (Recommended)**: keeps the second note only.

Card: Save this note?
- **Yes, save it (Recommended)**: saves the note and moves on.
- **Not now**: nothing is written at all.

Card: What did the check show just now?
- **No rows (Recommended)**: the step is shown again with what to do.
- **Rows**: the step goes on to the next one.

Promised: I will rename it.
Card: Apply the fixes?
- **Skip the thread (Recommended)**: leaves the thread as it is on feat/x.
- **Not now**: nothing is written at all.

Card: Go on with the build?
- **Follow the plan (Recommended)**: builds the next task on feat/x now.
- **Edits**: type your changes under Other to change the task.
- **Change it**: type your changes to the task list first.
- **Later**: stops here, no: on the next run it asks again.
"""


class KitLint(unittest.TestCase):
    """kit-lint checks every 2.0 Card: block: the skills' and the cards the engine prints (C003)."""

    @staticmethod
    def lint():
        import importlib.util  # noqa: PLC0415

        spec = importlib.util.spec_from_file_location("kit_lint_for_cards", support.REPO / "scripts" / "kit-lint.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module

    def test_the_kit_passes_and_a_broken_card_fails(self):
        import shutil  # noqa: PLC0415

        lint = self.lint()
        self.assertEqual(lint.card_2_0_problems(str(support.REPO)), [])
        self.assertGreaterEqual(len(lint.engine_sample_cards(str(support.REPO))), 7)
        kit = support.temp_dir()
        self.addCleanup(lambda: support.remove(kit))
        engine = kit if support.SWAPPED else kit / support.KIT_V2
        shutil.copytree(support.V2 / "crav1_2", engine / "crav1_2", ignore=shutil.ignore_patterns("__pycache__"))
        skill = engine / "skills" / "sample" / "SKILL.md"
        skill.parent.mkdir(parents=True)
        skill.write_text(BAD_CARDS, encoding="utf-8")
        found = "\n".join(lint.card_2_0_problems(str(kit)))
        for why in ("the question has brackets", "the question uses the kit term `payload`", "the card has one option", "two questions on one card",
                    "option `Second (Recommended)` is Recommended but not first",
                    "option `Yes, save it (Recommended)` writes or posts but does not say where it lands",
                    "option `No rows (Recommended)` is Recommended on a question about what you saw",
                    "a posted reply made a promise, but the card does not lead with keeping it",
                    "option `Skip the thread (Recommended)` drops a promise a posted reply made",
                    "option `Follow the plan (Recommended)` uses the script word",
                    "option `Edits` only tells you to type or edit elsewhere",
                    "option `Change it` takes typed changes but carries no hint",
                    "option `Later` corrects itself mid-sentence"):
            self.assertIn(why, found)

    def test_a_card_the_engine_prints_is_checked_too(self):
        from unittest import mock  # noqa: PLC0415
        from crav1_2 import update  # noqa: PLC0415

        lint = self.lint()
        with mock.patch.object(update, "install_card", return_value="Card: Install the kit?\n- **Yes**: installs "
                               "the kit for you now.\n"):
            found = lint.card_2_0_problems(str(support.REPO))
        self.assertTrue(any(line.startswith("crav1_2/update.py install_card: card wording: the card has one option")
                            for line in found), found)

    def test_a_kept_promise_passes(self):
        text = ("Promised: I will rename it. (thread 104)\nCard: Apply this fix plan?\n"
                "- **Keep the promise: fix thread 104 on feat/x (Recommended)** (`yes`): one commit on feat/x. Why: "
                "you said so.\n- **Not now** (`not-now`): nothing is committed on feat/x.\n")
        self.assertEqual(cards.text_problems(text), [])


class SkillText(unittest.TestCase):
    def test_link_notes_names_the_batch_card_the_closing_yes_and_no_re_ask(self):
        text = (support.V2 / "skills" / (support._names.SKILL_PREFIX + "spec") / "references"
                / "link-notes.md").read_text(encoding="utf-8")
        for part in ("findings table (Id, Issue, Options, Recommendation)", "`On yes:` line", "`apply-all` is the one "
                     "closing yes", "one closing yes lists every write", "never asked again", "`Already settled:`",
                     "`change-something <n>`"):
            self.assertIn(part, text)
        self.assertIn(f"opens with `{cards.NO_TOOL_LINE}`; with a questions tool, ask the card there", text)

    def test_review_pr_names_the_promise_card(self):
        text = (support.V2 / "skills" / (support._names.SKILL_PREFIX + "review-pr") / "references"
                / "answer-threads.md").read_text(encoding="utf-8")
        self.assertIn("when a reply you posted promised a change, that row comes first and the card leads with "
                      "keeping the promise", text)

    def test_update_kit_names_the_stated_default_and_the_settled_line(self):
        text = (support.V2 / "skills" / (support._names.SKILL_PREFIX + "misc") / "references"
                / "update-kit.md").read_text(encoding="utf-8")
        self.assertIn("states the version it took (`Using <v> as the version`)", text)
        self.assertIn("prints one `Already settled:` line and no card; print it and ask nothing", text)


class NoQuestionsTool(Repo):
    def test_every_printed_card_opens_with_the_no_tool_line(self):
        import json  # noqa: PLC0415
        from test_cli import run  # noqa: PLC0415  the engine as a script

        shown = run(support.V2, "words", "card", "misc", "plain")
        self.assertEqual(shown.returncode, 0, shown.stderr)
        self.assertTrue(shown.stdout.startswith(cards.NO_TOOL_LINE + "\nCard: Which word for "))
        self.assertEqual(shown.stdout.count(cards.NO_TOOL_LINE), 1)
        # The JSON output's card_text opens with the same line, from the same string, once.
        bare = run(self.root, "add-to-sot", stdin="")
        self.assertEqual(bare.returncode, 0, bare.stderr)
        card = json.loads(bare.stdout)["card_text"]
        self.assertTrue(card.startswith(cards.NO_TOOL_LINE + "\nCard: Which word for "), card)
        self.assertEqual(card.count(cards.NO_TOOL_LINE), 1)
        batch = run(self.root, "link-to-spec", SLUG, "repo", str(self.root),
                    stdin=json.dumps(self.finder([self.silent(), self.low("The weekly file can wait.")])))
        self.assertEqual(batch.returncode, 0, batch.stderr)
        card = json.loads(batch.stdout)["card_text"]
        self.assertIn(f"\n{cards.NO_TOOL_LINE}\nCard: Apply all 3 recommendations?\n", card)
        self.assertEqual(card.count(cards.NO_TOOL_LINE), 1)
        plain = run(self.root, "link-to-spec", "one-by-one", "repo", str(self.root), "plain", stdin="{}")
        self.assertEqual(plain.returncode, 0, plain.stderr)
        self.assertIn(f"\n{cards.NO_TOOL_LINE}\nCard: What should the spec do with this silent gap?\n", plain.stdout)
        self.assertEqual(plain.stdout.count(cards.NO_TOOL_LINE), 1)
        printed = cards.for_print("Background.\n\nCard: Write it?\n- **Yes**: a b c\n")
        self.assertEqual(printed, f"Background.\n\n{cards.NO_TOOL_LINE}\nCard: Write it?\n- **Yes**: a b c\n")
        self.assertEqual(cards.for_print(printed), printed)  # never twice


if __name__ == "__main__":
    unittest.main()
