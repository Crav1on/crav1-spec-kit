"""record-approval keeps the 1.x Approved line's parts on the approval events (C046).

The recorded yes keeps the person, the source with its date, the quote, the recorder and the accepted date; dates
and quotes are checked before anything is written; the spec constraint that names the person is shown next to the
quote; the quote passes the personal-data and secrets check; a Cleared mark voids the yes and a new one counts; the
live yes is never given here; the ending names the tasks it unblocks, build-task and the Uncommitted line.
Synthetic names only; no host is called.
"""

from __future__ import annotations

import subprocess
import unittest
from unittest import mock

import support  # noqa: F401  puts v2/ on sys.path before crav1_2 imports
from crav1_2 import ids, names
from crav1_2.build_live import live_word
from crav1_2.build_plan import build_word
from crav1_2.errors import EngineError
from crav1_2.names import PROJECT_DIR
from crav1_2.paths import spec_rel
from crav1_2.question_words import uncommitted_line
from crav1_2.ready_check import evaluate
from crav1_2.names import INFRA_DIRS
from crav1_2.repo import append_events, read_events
from crav1_2.ship_git import event
from crav1_2.slice_read import approval_holds
from ship_support import git
from test_question_words import SLUG, QuestionCase

KEY = "AKIA" + "ABCDEFGHIJKLMNOP"  # an access-key shape, synthetic
MOBILE = "+46 70 123 45 67"
CONSTRAINT = "The security lead gives a yes before the feed reader goes live."


class RecordCase(QuestionCase):
    def setUp(self):
        super().setUp()
        path = self.root / spec_rel(SLUG)
        path.write_text(path.read_text(encoding="utf-8").replace(
            "- The feed runs over the secure channel.\n",
            f"- The feed runs over the secure channel.\n- {CONSTRAINT}\n"), encoding="utf-8")
        made = self.q("approval", SLUG, "request", "security lead", "holds", "T2", "yes")
        self.approval = made["approval"]
        self.handle = ids.handle(self.approval)

    def record(self, *words):
        return self.q("approval", SLUG, self.handle, "role", "security lead", "who", "person B", *words)

    def count(self) -> int:
        return len(read_events(self.root))


class LineShape(RecordCase):
    def test_line_keeps_the_source_and_both_dates(self):
        done = self.record("source", "mail", "said-on", "2026-12-20", "quote", "Ship it once the scan is clean.",
                           "accepted-on", "2026-12-22", "yes")
        line = 'Approved: person B, 2026-12-20, mail, "Ship it once the scan is clean." (accepted by tester 2026-12-22)'
        self.assertEqual(done["line"], line)
        self.assertIn(f"Line: {line}", done["text"])
        yes = self.state()["approvals"][self.approval]["recorded"]
        self.assertEqual((yes["source"], yes["said_on"], yes["accepted_by"], yes["accepted_on"]),
                         ("mail", "2026-12-20", "tester", "2026-12-22"))
        listed = self.q("approval", SLUG)
        self.assertIn(line, listed["text"])
        record = listed["records"][0]
        self.assertEqual((record["recorded"]["said_on"], record["recorded"]["accepted_on"], record["recorded"]["source"]),
                         ("2026-12-20", "2026-12-22", "mail"))
        self.assertEqual(record["line"], line)

    def test_a_source_needs_its_date(self):
        before = self.count()
        with self.assertRaises(EngineError) as caught:
            self.record("source", "mail", "quote", "Fine.", "yes")
        self.assertIn("say source and said-on together", caught.exception.message)
        self.assertEqual(self.count(), before)


class Refusals(RecordCase):
    def test_bad_dates_and_a_double_quote_write_nothing(self):
        before = self.count()
        for words, needle in (
                (("source", "mail", "said-on", "20-12-2026", "quote", "Fine."), "said-on must be a date as YYYY-MM-DD"),
                (("source", "mail", "said-on", "2026-02-30", "quote", "Fine."), "is not a real date"),
                (("source", "mail", "said-on", "2026-12-20", "quote", "Fine.", "accepted-on", "tomorrow"),
                 "accepted-on must be a date as YYYY-MM-DD"),
                (("source", "mail", "said-on", "2026-12-20", "quote", 'He said "go".'), "holds a double quote")):
            with self.subTest(words=words):
                for yes in ((), ("yes",)):
                    with self.assertRaises(EngineError) as caught:
                        self.record(*words, *yes)
                    self.assertIn(needle, caught.exception.message)
                    self.assertIn("Wrote nothing", caught.exception.message)
        self.assertEqual(self.count(), before)
        self.assertIsNone(self.state()["approvals"][self.approval]["recorded"])


class Constraint(RecordCase):
    def test_the_constraint_that_names_the_role_is_shown_next_to_the_quote(self):
        preview = self.record("source", "meeting", "said-on", "2026-12-20", "quote", "Go ahead.")
        self.assertFalse(preview["wrote"])
        self.assertEqual(preview["constraints"], [CONSTRAINT])
        self.assertIn(f"Constraint (## Constraints): {CONSTRAINT}", preview["text"])
        self.assertIn("The quote does not satisfy the constraint until this yes is recorded.", preview["text"])
        # The quote alone satisfies nothing: the task is still held.
        self.assertIn("T2", evaluate(self.root, SLUG)["held"])

    def test_with_no_constraint_it_says_so_and_still_asks(self):
        other = self.q("approval", SLUG, "request", "product owner", "holds", "T1", "yes")["approval"]
        preview = self.q("approval", SLUG, ids.handle(other), "role", "product owner", "who", "person C", "quote",
                         "Fine by me.")
        self.assertEqual(preview["constraints"], [])
        self.assertIn("No constraint in ## Constraints names person C or product owner; the yes is still asked.",
                      preview["text"])
        self.assertIn("Say yes to record it", preview["ending"])
        done = self.q("approval", SLUG, ids.handle(other), "role", "product owner", "who", "person C", "quote",
                      "Fine by me.", "yes")
        self.assertTrue(done["wrote"])


class DataCheck(RecordCase):
    def test_a_secret_is_removed_and_never_a_choice(self):
        preview = self.record("quote", f"Use token {KEY} and ship.")
        self.assertNotIn(KEY, preview["text"])
        self.assertIn("Secrets removed from the quote (always, never a choice)", preview["text"])
        self.record("quote", f"Use token {KEY} and ship.", "yes")
        yes = self.state()["approvals"][self.approval]["recorded"]
        self.assertNotIn(KEY, yes["quote"])
        self.assertNotIn(KEY, (self.root / PROJECT_DIR / "events.jsonl").read_text(encoding="utf-8"))

    def test_personal_data_follows_the_data_policy(self):
        done = self.record("quote", f"Call my mobile {MOBILE} if it breaks. Ship it.", "yes")
        self.assertIn("Personal data removed from the quote under the data policy", done["text"])
        self.assertNotIn(MOBILE, self.state()["approvals"][self.approval]["recorded"]["quote"])


class Cleared(RecordCase):
    def test_cleared_voids_the_yes_and_a_new_one_in_the_same_words_counts(self):
        words = ("source", "mail", "said-on", "2026-12-20", "quote", "Ship it.")
        self.record(*words, "yes")
        self.assertEqual(evaluate(self.root, SLUG)["result"], "ready")
        preview = self.q("approval", SLUG, self.handle, "clear", "material-change", "the reader now writes too")
        self.assertFalse(preview["wrote"])
        self.assertEqual(self.state()["approvals"][self.approval]["recorded"]["quote"], "Ship it.")
        done = self.q("approval", SLUG, self.handle, "clear", "material-change", "the reader now writes too", "on",
                      "2026-12-23", "yes")
        self.assertEqual(done["mark"], "Cleared: 2026-12-23, material change: the reader now writes too")
        self.assertIn("T2", evaluate(self.root, SLUG)["held"])
        listed = self.q("approval", SLUG)["text"]
        self.assertIn("(no longer counts)", listed)
        self.assertLess(listed.index("Approved: person B"), listed.index("Cleared: 2026-12-23"))
        again = self.record(*words, "yes")
        self.assertTrue(again["wrote"])
        self.assertEqual(evaluate(self.root, SLUG)["result"], "ready")
        listed = self.q("approval", SLUG)["text"]
        self.assertGreater(listed.rindex("Approved: person B"), listed.index("Cleared: 2026-12-23"))

    def test_the_1x_reader_reads_cleared_as_voiding_the_lines_above_it(self):
        line = 'Approved: person B, 2026-12-20, mail, "Ship it." (accepted by person A 2026-12-21)'
        spec = ("## Approval needed\n\n- person B approves the reader.\n  - Person: person B\n  - Holds: T2\n"
                f"  - {line}\n")
        self.assertEqual(approval_holds(spec, ["T1", "T2"]), {})
        cleared = spec + "  - Cleared: 2026-12-22, material change: the reader writes too\n"
        self.assertEqual(set(approval_holds(cleared, ["T1", "T2"])), {"T2"})
        self.assertEqual(approval_holds(cleared + f"  - {line}\n", ["T1", "T2"]), {})


class Ending(RecordCase):
    def test_the_ending_names_the_line_the_tasks_and_build_task(self):
        done = self.record("source", "mail", "said-on", "2026-12-20", "quote", "Ship it.", "yes")
        self.assertIn("For: the yes of security lead", done["text"])
        self.assertIn("Unblocks: T2 Read the feed", done["text"])
        self.assertEqual(done["unblocks"], ["T2"])
        self.assertIn("that approval is on record and the task can start", done["ending"])
        self.assertIn(f"`{names.command('build')} build-task {SLUG} T2`", done["ending"])

    def test_the_uncommitted_line_names_finalize_commit(self):
        done = self.record("quote", "Ship it.", "yes")
        self.assertIn(f"Uncommitted: {PROJECT_DIR}/events.jsonl changed", done["text"])
        # The line itself points to /crav1-finalize-commit, as the 1.x line does.
        self.assertIn("Commit it with `/crav1-finalize-commit`.", done["uncommitted"])
        self.assertTrue(done["uncommitted"].startswith(f"Uncommitted: {PROJECT_DIR}/events.jsonl changed"))
        self.assertIn(done["uncommitted"], done["text"])
        # Once the log is committed, the line is gone.
        git(self.root, "add", "-A")
        git(self.root, "commit", "-q", "-m", "log")
        self.assertIsNone(uncommitted_line(self.root, [f"{PROJECT_DIR}/events.jsonl"]))


class LiveYes(RecordCase):
    def test_a_live_apply_still_needs_the_users_own_yes(self):
        live_word(self.root, [SLUG, "T2", "mark"], None, True)
        live = next(rec for rec in self.state()["approvals"].values() if rec.get("role") == "live")
        before = self.count()
        with self.assertRaises(EngineError) as caught:
            self.q("approval", SLUG, ids.handle(live["approval"]), "role", "live", "who", "person B", "yes")
        self.assertIn("is the live yes of T2", caught.exception.message)
        self.assertIn("An approval on record never replaces it", caught.exception.message)
        self.assertEqual(self.count(), before)
        done = self.record("quote", "Ship it.", "yes")
        self.assertIn("T2 runs live: the build still needs your own live yes in that build run", done["text"])
        self.assertIn("T2 stays unticked until then", done["text"])
        self.assertNotIn("build-task", done["ending"])
        found = next(row for row in evaluate(self.root, SLUG)["tasks"] if row["task"] == "T2")
        self.assertNotEqual(found["bucket"], "done")
        self.assertIn("T2", evaluate(self.root, SLUG)["held"])
        self.assertFalse(self.state()["tasks"][self.t2].get("done"))

    def test_a_live_apply_through_record_approval_is_refused_even_with_another_yes_on_record(self):
        # A host-setup task that runs live, with a faked apply script: if anything ran it, the marker would appear.
        t3 = ids.new_id("task")
        append_events(self.root, [event("task.created", {"task": t3, "slice": self.slice, "label": "Protect main",
                                                         "step": "S2", "checks": ["host-setup"]})])
        folder = f"{INFRA_DIRS['github']}/{SLUG}"
        marker = self.root / "live-change-applied"
        scripts = {f"{folder}/t3-apply.sh": f"#!/usr/bin/env bash\ntouch {marker}\n",
                   f"{folder}/t3-check.sh": "#!/usr/bin/env bash\ntest -f live-change-applied\n"}
        for rel, text in scripts.items():
            (self.root / rel).parent.mkdir(parents=True, exist_ok=True)
            (self.root / rel).write_text(text, encoding="utf-8")
        owner = self.q("approval", SLUG, "request", "network owner", "holds", "T3", "yes")["approval"]
        live_word(self.root, [SLUG, "T3", "mark"], None, True)
        live = next(rec for rec in self.state()["approvals"].values()
                    if rec.get("role") == "live" and t3 in rec.get("holds", []))
        # Another approval on the same task is already on record.
        self.q("approval", SLUG, ids.handle(owner), "role", "network owner", "who", "person B", "quote",
               "Apply it.", "yes")
        self.assertTrue(self.state()["approvals"][owner]["recorded"])
        before = self.count()
        ran: list = []
        real = subprocess.Popen

        def fake_popen(args, *rest, **kwargs):
            if "t3-apply" in " ".join(map(str, args if isinstance(args, (list, tuple)) else [args])):
                ran.append(args)
            return real(args, *rest, **kwargs)

        with mock.patch("subprocess.Popen", side_effect=fake_popen):
            for words in (("role", "live", "who", "person B", "quote", "Run it live.", "yes"), ("apply", "yes")):
                with self.subTest(words=words), self.assertRaises(EngineError) as caught:
                    self.q("approval", SLUG, ids.handle(live["approval"]), *words)
                self.assertIn("is the live yes of T3", caught.exception.message)
                self.assertIn("the build still needs your own live yes in that build run", caught.exception.message)
                self.assertIn("An approval on record never replaces it", caught.exception.message)
                self.assertIn("T3 stays unticked until then", caught.exception.message)
            with self.assertRaises(EngineError) as caught:
                build_word(self.root, ["host-setup", SLUG, "T3", "apply"])
            self.assertIn("apply runs only after the recorded live yes; T3's is not recorded", caught.exception.message)
        self.assertEqual(ran, [])
        self.assertFalse(marker.exists())
        self.assertEqual(self.count(), before)
        state = self.state()
        self.assertIsNone(state["approvals"][live["approval"]].get("recorded"))
        self.assertFalse(state["tasks"][t3].get("done"))
        self.assertIn("T3", evaluate(self.root, SLUG)["held"])
        for rel, text in scripts.items():
            self.assertEqual((self.root / rel).read_text(encoding="utf-8"), text)


class NotAnAnswer(RecordCase):
    def test_a_yes_for_an_approval_is_not_an_answer(self):
        spec = (self.root / spec_rel(SLUG)).read_text(encoding="utf-8")
        before = self.count()
        window = next(row["id"] for row in self.q("list", SLUG)["questions"])
        for payload in ({"question": self.handle, "answer": "Yes, ship it."},
                        {"question": ids.handle(window),
                         "answer": 'Approved: person B, 2026-12-20, mail, "Ship it." (accepted by tester 2026-12-21)'}):
            for yes in ((), ("yes",)):
                with self.subTest(payload=payload, yes=yes), self.assertRaises(EngineError) as caught:
                    self.q("settle", SLUG, "answer", *yes, payload=payload)
                self.assertIn("a yes for an approval is not an answer", caught.exception.message)
                self.assertIn(f"{names.command('walk')} record-approval", caught.exception.message)
        self.assertEqual(self.count(), before)
        self.assertEqual((self.root / spec_rel(SLUG)).read_text(encoding="utf-8"), spec)
        self.assertNotIn("Approved:", spec)
        self.assertEqual(self.state()["questions"][window]["status"], "open")
        self.assertIn(f"A yes for an approval is not an answer: record it with `{names.command('walk')} "
                      f"record-approval {SLUG}`", self.q("list", SLUG)["text"])


class GuideText(unittest.TestCase):
    def test_the_walk_guide_says_the_record_rules(self):
        text = (support.V2 / "skills" / f"{names.SKILL_PREFIX}walk" / "references" / "questions.md").read_text(
            encoding="utf-8")
        for needle in ('`Approved: <person>, <source date>, <source>, "<quote>" (accepted by <recorder> <date>)`',
                       "Both dates are kept.", "is not `YYYY-MM-DD`", "holds a double quote",
                       "a secret is always removed and is never a choice",
                       "The quote does not satisfy the constraint until the yes is recorded.",
                       "With none, it says so, and you still ask.",
                       "`Cleared: <date>, material change: <why>`", "A new yes recorded after it counts",
                       "still needs the user's own yes in that build run", "the task stays unticked until then",
                       "that approval is on record and the task can start", "`Uncommitted:` line",
                       "A yes for an approval is not an answer. Never pass it as `answer`, and never write an "
                       "`Approved:` line into the spec"):
            self.assertIn(needle, text)


if __name__ == "__main__":
    unittest.main()
