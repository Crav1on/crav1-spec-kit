"""1.226.0: design-session state and output, plan wording, linked notes, guided steps.

A. Stage marks compare, then mark: a stage is marked `needs another look` only
   when the end-state text or the chosen option really changed; a stage move
   keeps the marks of names already saved.
B. A rename rewrites questions.md and every stored title; former titles match.
C. The design-session footer: sections, own-line Park, the screen's commands.
D. Plan lines reference spec lines (lint), the sort's Where column, and the
   text-card fallback line.
E. A linked note's build details reach the plan task.
F. Guided manual steps: gate first, one owner per command, read-back output,
   a verify after a silent action, and the kit-lint check.

Synthetic fixtures only (contoso, orders-platform, person A).
"""
from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.dont_write_bytecode = True
os.environ["CRAV1_NO_HOST_LOOKUP"] = "1"

ROOT = Path(__file__).resolve().parents[2]
SK = ROOT / ".cursor/skills/crav1"
DESIGN = SK / "crav1-design-architecture/scripts/design_run.py"


def load(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


dr = load(DESIGN, "design_run_1226")

BASE = "orders-platform"
LINKED = "orders-target"
GOAL = {"ask": "split the orders platform", "end_goal": "Orders run as their own platform.",
        "drivers": ["One team runs orders."], "constraints": ["Orders stay in one SQL store."],
        "criteria": ["Checkout stays fast in prod", "Can be tried in test before prod"],
        "design": "platform-first", "decisions": ["Where orders live", "Who releases orders"]}
END = "Orders live in one SQL database. A pipeline releases them."
SQL = {"chosen": "One SQL database for orders",
       "options": [{"name": "One SQL database for orders"}, {"name": "Event log per service"}],
       "why": "the SQL store is already there", "deciders": "person A", "end_state": END}
STAGES = {"stages": [{"name": "Test first", "reason": "can ship in test without prod"},
                     {"name": "Prod", "reason": "needs the prod store"}]}
TGOAL = {"ask": "the target on top of the platform", "end_goal": "The target reads orders.",
         "criteria": ["Does not block the platform"], "design": "target-first",
         "decisions": ["How the target reads orders"]}


def run(root, *args, inp=None):
    argv = ["--root", str(root)] + list(args)
    if inp is not None:
        f = Path(root) / ".input.json"
        f.write_text(json.dumps(inp), encoding="utf-8")
        argv += ["--input", str(f)]
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = dr.main(argv)
    (Path(root) / ".input.json").unlink(missing_ok=True)
    return code, out.getvalue(), err.getvalue()


class DesignBase(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        (self.tmp / "docs/architecture").mkdir(parents=True)
        (self.tmp / "docs/environments").mkdir(parents=True)
        (self.tmp / "docs/environments/test.md").write_text("# test\n", encoding="utf-8")
        (self.tmp / "docs/architecture/spec.md").write_text("# Architecture\n\n## Confirmed\n\n- orders-api runs.\n",
                                                             encoding="utf-8")
        self.ok("create", "--topic", BASE, inp=GOAL)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def ok(self, *args, inp=None):
        code, out, err = run(self.tmp, *args, inp=inp)
        self.assertEqual(code, 0, err)
        return json.loads(out) if out.strip().startswith("{") else out

    def refused(self, *args, inp=None):
        code, out, err = run(self.tmp, *args, inp=inp)
        self.assertEqual(code, 2, out)
        return err

    def states(self, topic=BASE, name="platform-first"):
        return {s["name"]: s.get("state") for s in dr.Topic(self.tmp, topic).stages(name)}

    def staged(self, data=SQL):
        self.ok("settle", "--topic", BASE, "--decision", "where orders live", inp=data)
        self.ok("stage", "--topic", BASE, inp=STAGES)
        self.assertEqual(set(self.states().values()), {"open"})


class TestStageMarks(DesignBase):
    def test_same_text_and_option_marks_nothing(self):
        # The reported case: a context-only correction that kept the option.
        self.staged()
        self.ok("settle", "--topic", BASE, "--decision", "where orders live",
                inp=dict(SQL, why="the SQL store is already there and one team runs it"))
        self.assertEqual(set(self.states().values()), {"open"})

    def test_whitespace_only_end_state_change_marks_nothing(self):
        self.staged()
        self.ok("settle", "--topic", BASE, "--decision", "where orders live", inp=dict(SQL, end_state=END + "  \n"))
        self.assertEqual(set(self.states().values()), {"open"})

    def test_other_option_marks_every_stage(self):
        self.staged()
        self.ok("settle", "--topic", BASE, "--decision", "where orders live",
                inp=dict(SQL, chosen="Event log per service"))
        self.assertEqual(set(self.states().values()), {"needs another look"})

    def test_changed_end_state_marks_every_stage(self):
        self.staged()
        self.ok("settle", "--topic", BASE, "--decision", "where orders live",
                inp=dict(SQL, end_state=END + " A read copy serves reports."))
        self.assertEqual(set(self.states().values()), {"needs another look"})

    def test_first_settle_of_another_decision_without_end_state_marks_nothing(self):
        self.staged()
        self.ok("settle", "--topic", BASE, "--decision", "who releases", inp={
            "chosen": "A pipeline", "options": [{"name": "A pipeline"}, {"name": "By hand"}], "why": "repeatable"})
        self.assertEqual(set(self.states().values()), {"open"})

    def test_stage_move_keeps_marks_and_new_names_start_open(self):
        self.staged()
        self.ok("settle", "--topic", BASE, "--decision", "where orders live",
                inp=dict(SQL, chosen="Event log per service"))
        self.ok("stage", "--topic", BASE, inp={"stages": [
            {"name": "Prod", "reason": "needs the prod store"},
            {"name": "Test first", "reason": "can ship in test without prod"},
            {"name": "Reports", "reason": "a read copy later"}]})
        self.assertEqual(self.states(), {"Prod": "needs another look", "Test first": "needs another look",
                                         "Reports": "open"})
        names = [s["name"] for s in dr.Topic(self.tmp, BASE).stages("platform-first")]
        self.assertEqual(names, ["Prod", "Test first", "Reports"])

    def test_stage_move_given_state_clears_a_mark(self):
        self.staged()
        self.ok("settle", "--topic", BASE, "--decision", "where orders live",
                inp=dict(SQL, chosen="Event log per service"))
        self.ok("stage", "--topic", BASE, inp={"stages": [
            {"name": "Test first", "reason": "can ship in test without prod", "state": "open"},
            {"name": "Prod", "reason": "needs the prod store"}]})
        self.assertEqual(self.states(), {"Test first": "open", "Prod": "needs another look"})

    def test_merge_stages_helper(self):
        got = dr.merge_stages([{"name": "A", "state": "needs another look"}, {"name": "B", "state": "open"}],
                              [{"name": "a", "reason": "r"}, {"name": "C", "reason": "r"}])
        self.assertEqual([s["state"] for s in got], ["needs another look", "open"])

    def test_change_goal_reopen_marks_nothing_until_a_real_change(self):
        self.staged()
        self.ok("change-goal", "--topic", BASE, "--reason", "look again", "--yes",
                inp={"reopen": ["Where orders live"]})
        d = {x["title"]: x for x in dr.Topic(self.tmp, BASE).design("platform-first")["decisions"]}
        self.assertEqual(d["Where orders live"]["State"], "reopened")
        self.assertEqual(set(self.states().values()), {"open"})
        self.ok("settle", "--topic", BASE, "--decision", "where orders live", "--revisit-yes", inp=SQL)
        self.assertEqual(set(self.states().values()), {"open"})
        self.ok("change-goal", "--topic", BASE, "--reason", "look again", "--yes",
                inp={"reopen": ["Where orders live"], "drivers": ["One team runs orders.", "Reports matter."]})
        self.ok("settle", "--topic", BASE, "--decision", "where orders live", "--revisit-yes",
                inp=dict(SQL, chosen="Event log per service"))
        self.assertEqual(set(self.states().values()), {"needs another look"})

    def test_revisit_marks_nothing_until_a_real_change(self):
        self.staged()
        self.ok("create", "--topic", LINKED, "--builds-on", BASE, inp=TGOAL)
        self.ok("revisit", "--topic", LINKED, "--decision", "where orders live", "--reason", "the target needs a read copy")
        self.assertEqual(set(self.states().values()), {"open"})
        self.ok("settle", "--topic", BASE, "--decision", "where orders live", "--revisit-yes",
                inp=dict(SQL, end_state=END + " A read copy serves the target."))
        self.assertEqual(set(self.states().values()), {"needs another look"})

    def test_resume_with_a_changed_source_marks_nothing(self):
        self.staged(dict(SQL, sources=["docs/environments/test.md"]))
        (self.tmp / "docs/environments/test.md").write_text("# test\n\nNow with a queue.\n", encoding="utf-8")
        res = self.ok("resume", "--json", "--topic", BASE, "--skip-kit-check")
        self.assertEqual([r["decision"] for r in res["reopened"]], ["Where orders live"])
        self.assertEqual(res["stages_needing_work"], [])
        self.assertEqual(set(self.states().values()), {"open"})
        self.ok("settle", "--topic", BASE, "--decision", "where orders live", "--revisit-yes",
                inp=dict(SQL, chosen="Event log per service"))
        res = self.ok("resume", "--json", "--topic", BASE, "--skip-kit-check")
        self.assertEqual(sorted(res["stages_needing_work"]), ["Prod", "Test first"])


class TestRename(DesignBase):
    Q = "Can orders share the billing database? (person A decides)"

    def rename(self, old, new):
        self.ok("change-goal", "--topic", BASE, "--reason", "names", "--yes", inp={"renames": {old: new}})

    def ask(self, decision="Who releases orders"):
        self.ok("question", "--topic", BASE, "--text", self.Q, "--decision", decision)

    def qfile(self):
        return (dr.Topic(self.tmp, BASE).ddir("platform-first") / "questions.md").read_text(encoding="utf-8")

    def decs(self):
        return {x["title"]: x for x in dr.Topic(self.tmp, BASE).design("platform-first")["decisions"]}

    def test_rename_rewrites_questions_and_answer_works(self):
        self.ask()
        self.rename("Who releases orders", "Who ships orders")
        text = self.qfile()
        self.assertIn("  - Decision: Who ships orders", text)
        self.assertNotIn("Decision: Who releases orders", text)
        self.ok("answer", "--topic", BASE, "--question", "billing database", "--text", "no, its own store")
        self.assertEqual(self.decs()["Who ships orders"]["State"], "open")

    def test_new_and_old_title_both_find_the_decision(self):
        self.rename("Who releases orders", "Who ships orders")
        for words in ("Who ships orders", "Who releases orders", "releases"):
            d = dr.Topic(self.tmp, BASE).design("platform-first")
            self.assertEqual(dr.find_decision(d, words)["title"], "Who ships orders")
        self.ask("Who releases orders")
        self.assertIn("  - Decision: Who ships orders", self.qfile())
        self.ok("skip", "--topic", BASE, "--decision", "who releases orders")
        self.assertEqual(self.decs()["Who ships orders"]["State"], "skipped")

    def test_two_renames_keep_both_former_titles(self):
        self.ask()
        self.rename("Who releases orders", "Who ships orders")
        self.rename("Who ships orders", "Who deploys orders")
        dec = self.decs()["Who deploys orders"]
        self.assertEqual(dr.former_titles(dec), ["Who releases orders", "Who ships orders"])
        d = dr.Topic(self.tmp, BASE).design("platform-first")
        for words in ("Who releases orders", "Who ships orders", "Who deploys orders"):
            self.assertEqual(dr.find_decision(d, words)["title"], "Who deploys orders")
        self.assertIn("  - Decision: Who deploys orders", self.qfile())
        self.ok("answer", "--topic", BASE, "--question", "billing database", "--text", "no")

    def test_rename_moves_the_diagram_heading(self):
        self.ok("settle", "--topic", BASE, "--decision", "who releases",
                inp={"chosen": "A pipeline", "options": [{"name": "A pipeline"}, {"name": "By hand"}],
                     "why": "repeatable", "diagram": "flowchart LR\n  P[pipeline] --> O[orders]"})
        self.rename("Who releases orders", "Who ships orders")
        text = (dr.Topic(self.tmp, BASE).ddir("platform-first") / "diagrams.md").read_text(encoding="utf-8")
        self.assertIn("## Who ships orders", text)
        self.assertNotIn("## Who releases orders", text)

    def test_file_renamed_by_the_old_behaviour_still_answers(self):
        self.ask()
        t = dr.Topic(self.tmp, BASE)
        p = t.ddir("platform-first") / "design.md"
        # The old rename: only design.md changed, one `Renamed from`, questions.md kept the old title.
        old = p.read_text(encoding="utf-8").replace("- Who releases orders\n",
                                                     "- Who ships orders\n  - Renamed from: Who releases orders\n")
        p.write_text(old, encoding="utf-8")
        self.assertIn("Decision: Who releases orders", self.qfile())
        self.ok("answer", "--topic", BASE, "--question", "billing database", "--text", "no")
        self.assertIn("  - Decision: Who ships orders", self.qfile())
        self.assertEqual(self.decs()["Who ships orders"]["State"], "open")


class TestFooter(DesignBase):
    def ending(self, state):
        return self.ok("ending", "--topic", BASE, inp=state)

    @staticmethod
    def commands(text):
        lines = text.split("\n")
        start = lines.index("Run next:")
        return [lines[i + 1].strip("`") for i in range(start, len(lines) - 1)
                if lines[i].endswith(":") and lines[i + 1].startswith("`")]

    def test_only_a_reason(self):
        out = self.ending({"reason": "Settled where orders live."})
        # 1.227.0: the session status line first, then the checkpoint, then Run next.
        self.assertTrue(out.startswith("**Design session open: orders-platform** · `design/orders-platform`\n\n"
                                       "Checkpoint: Settled where orders live.\n\nRun next:\nNext decision:\n"))
        self.assertNotIn("Step:", out)
        self.assertEqual(out.count("Settled where orders live."), 1)
        self.assertIn("\nPark:\n`/crav1-design-architecture orders-platform park`", out)
        self.assertNotIn(". Park: `", out)
        self.assertNotIn("Open the orders platform session", out)
        self.assertEqual(self.commands(out), [c for _, c in dr.screen_facts(self.tmp, BASE)["commands"]])

    def test_run_next_has_no_reason_line(self):
        # 1.227.0: Run next is the one next action; the next decision sits in Decisions:.
        out = self.ending({"checkpoint": "Two decisions settled.", "reason": "Who releases orders is next.", "open": True})
        self.assertIn("Run next:\nNext decision:\n", out)
        self.assertNotIn("Who releases orders is next.", out)

    def test_commands_follow_the_screen_state(self):
        open_cmds = self.commands(self.ending({"reason": "x"}))
        self.assertEqual(open_cmds[0], "/crav1-design-architecture orders-platform next")
        self.assertNotIn("/crav1-design-architecture orders-platform questions", open_cmds)
        self.ok("question", "--topic", BASE, "--text", "Is prod data allowed in test? (person A decides)")
        with_q = self.commands(self.ending({"reason": "x"}))
        self.assertIn("/crav1-design-architecture orders-platform questions", with_q)
        for words in ("where orders live", "who releases"):
            self.ok("settle", "--topic", BASE, "--decision", words, inp=dict(SQL, end_state=""))
        settled = self.commands(self.ending({"reason": "x"}))
        self.assertIn("/crav1-design-architecture orders-platform go-ahead", settled)
        self.assertNotIn("/crav1-design-architecture orders-platform next", settled)
        self.assertEqual(settled[-1], "/crav1-design-architecture orders-platform park")
        screen = self.ok("screen", "--topic", BASE)
        for cmd in settled:
            self.assertIn(f"`{cmd}`", screen)

    def test_status_line_is_one_line(self):
        # 1.227.0: one bold line; Park lives under Other commands.
        self.assertEqual(dr.status_line("orders-platform", "open"),
                         "**Design session open: orders-platform** · `design/orders-platform`")

    def test_old_inline_park_literal_is_gone(self):
        session = (SK / "crav1-design-architecture/references/session.md").read_text(encoding="utf-8")
        self.assertNotIn("Design session open: <topic>. Park:", session)
        for state in ({"reason": "x"}, {"open": True, "step": "Who releases orders"}):
            self.assertNotRegex(self.ending(state), r"Design session open: [^\n]*Park:")


PLAN_CHECK = SK / "crav1-plan-from-spec/scripts/plan_check.py"
BATCH = SK / "crav1-tighten-plan/scripts/batch_offer.py"
FALLBACK = "Questions tool not available: reply yes, or type changes."

SPEC_D = """# Orders retry

## Constraints

- Retry limit: a failed payment is retried at most three times, with a growing wait between tries.
- Checkout never waits for a retry.

## Acceptance criteria

- [ ] AC1 A failed payment is retried.
"""
TASKS_D = "# Tasks\n\n- [ ] T4: Add the retry worker (verify: unit retry count)\n"


class TestPlanReferences(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        (self.tmp / "spec.md").write_text(SPEC_D, encoding="utf-8")
        (self.tmp / "tasks.md").write_text(TASKS_D, encoding="utf-8")
        self.pc = load(PLAN_CHECK, "plan_check_1226")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def lint(self, constraints, risks):
        plan = ("# Plan\n\n## Constraints\n\n" + "\n".join(f"- {x}" for x in constraints)
                + "\n\n## Approach\n\n1. Add the worker.\n\n## Risks\n\n" + "\n".join(f"- {x}" for x in risks) + "\n")
        (self.tmp / "plan.md").write_text(plan, encoding="utf-8")
        return [x for x in self.pc.lint_lines(self.tmp) if x.startswith("Restates the spec")]

    def test_copied_constraint_is_flagged(self):
        got = self.lint(["A failed payment is retried at most three times, with a growing wait between tries."], ["none"])
        self.assertEqual(len(got), 1)
        self.assertIn("Constraints line", got[0])
        self.assertIn("see 'Retry limit: a failed", got[0])

    def test_copied_risk_is_flagged(self):
        got = self.lint(["See 'retry limit'; T4 holds."],
                        ["Payments are retried at most three times with a growing wait; T4 may get it wrong."])
        self.assertEqual(len(got), 1)
        self.assertIn("Risks line", got[0])

    def test_referencing_lines_stay_quiet(self):
        self.assertEqual(self.lint(["See 'retry limit'; T4 holds.", "See 'checkout never waits'; T4 runs the worker apart."],
                                   ["(question: Can orders share) kept open; blocks T4 until resolved."]), [])

    def test_short_lines_and_short_quotes_stay_quiet(self):
        self.assertEqual(self.lint(["Retried three times.", "T4 holds 'retried at most three times' with a worker."],
                                   ["none"]), [])

    def test_threshold_is_a_named_constant(self):
        self.assertTrue(0 < self.pc.RESTATE_SHARE < 1)
        self.assertGreaterEqual(self.pc.RESTATE_MIN_WORDS, 4)

    def test_write_reference_says_reference_do_not_restate(self):
        text = (SK / "crav1-plan-from-spec/references/write.md").read_text(encoding="utf-8")
        self.assertIn("Reference, do not restate", text)
        self.assertNotIn("The risk entry is the question's first sentence", text)


class TestSortAndTextCards(unittest.TestCase):
    def setUp(self):
        self.bo = load(BATCH, "batch_offer_1226")

    def test_sort_table_prints_where_column(self):
        out = self.bo.offer("Dump sort", [
            {"id": "1", "issue": "retry limit three tries", "where": "constraint", "options": "keep, leave",
             "recommendation": "keep"},
            {"id": "2", "issue": "the worker design and its cost", "where": "Note", "options": "keep, leave",
             "recommendation": "keep"}])
        self.assertIn("| Id | Issue | Where | Options | Recommendation |", out)
        self.assertIn("| 1 | retry limit three tries | Constraint | keep as written, leave | keep as written |", out)
        self.assertIn("| 2 | the worker design and its cost | Note |", out)
        self.assertIn("On yes: Retry limit three tries (1): keep as written; The worker design and its cost (2): keep as written.", out)

    def test_where_must_be_constraint_note_or_plan(self):
        with self.assertRaises(self.bo.BatchOfferError):
            self.bo.render_table([{"id": "1", "issue": "x", "where": "Spec", "options": "keep", "recommendation": "keep"}])

    def test_no_where_keeps_four_columns(self):
        out = self.bo.offer("Tighten-plan batch", [{"id": "P1", "issue": "tasks miss the 400 path",
                                                    "options": "add a test, keep", "recommendation": "add a test"}])
        self.assertIn("| Id | Issue | Options | Recommendation |", out)

    def test_every_script_text_card_opens_with_the_fallback_line(self):
        found = 0
        for path in sorted(SK.glob("crav1-*/scripts/*.py")):
            lines = path.read_text(encoding="utf-8").splitlines()
            for i, line in enumerate(lines):
                if 'f"Card: ' in line or '"\\nCard: "' in line or "\"Card: \"" in line:
                    found += 1
                    window = "\n".join(lines[max(0, i - 2): i + 1])
                    self.assertTrue(FALLBACK in window or "TEXT_CARD_LINE" in window,
                                    f"{path.relative_to(SK)}:{i + 1} prints a card without the fallback line")
        self.assertGreaterEqual(found, 8)

    def test_printed_cards_have_the_line_right_before_card(self):
        out = self.bo.offer("Tighten-plan batch", [{"id": "P1", "issue": "x", "options": "a, b", "recommendation": "a"}])
        lines = out.splitlines()
        i = next(n for n, ln in enumerate(lines) if ln.startswith("Card: "))
        self.assertEqual(lines[i - 1], FALLBACK)
        sl = load(SK / "crav1-add-to-spec/scripts/spec_lines.py", "spec_lines_1226")
        text = sl.card_text("docs/specs/orders/spec.md", [("Trace", "- x")])
        self.assertTrue(text.startswith(FALLBACK + "\nCard: "))
        sp = load(SK / "crav1-update-specs-from-changes-and-prs/scripts/sweep_progress.py", "sweep_progress_1226")
        self.assertTrue(sp.restamp_card(["orders"]).startswith(FALLBACK + "\nCard: "))
        gs = load(SK / "crav1-record-approval/scripts/gate_skip.py", "gate_skip_1226")
        gate = next(iter(gs.WHAT))
        self.assertTrue(gs.wait_card(gate, [{"who": "person A"}]).startswith(FALLBACK + "\nCard: "))

    def test_dump_rules_say_constraints_hold_only_what_must_hold(self):
        text = (SK / "crav1-add-to-spec/branches/dump/references/write-new-bits.md").read_text(encoding="utf-8")
        self.assertIn("Constraints hold only what must hold", text)
        self.assertIn("`Where:", (SK / "crav1-add-to-spec/branches/dump/references/write-new-bits.md").read_text())


LINKED_NOTES = SK / "crav1-plan-from-spec/scripts/linked_notes.py"
NOTE = """# Retry fix

## Background

Payments failed twice last month.

## How it is built

A worker reads the retry queue and backs off between tries.

## Cost

Two days of work and one small queue in each environment.

## Rollout

Test first, then prod behind a flag.

## Rejected alternatives

A cron job that polls the table.
"""
SPEC_E = """# Orders retry

## Constraints

- Retry limit: a failed payment is retried at most three times.
  - Answered: 2026-11-20, person A, mail: "three tries, see the note" Source: docs/notes/2026-11/2026-11-20-retry-fix.md

## Open questions

- Who watches the dead letters? (person B knows)
  - Asked: person B, 2026-11-18
"""


class TestLinkedNotes(unittest.TestCase):
    def setUp(self):
        self.repo = Path(tempfile.mkdtemp())
        self.root = self.repo / "docs/specs/orders-retry"
        self.root.mkdir(parents=True)
        (self.repo / "docs/notes/2026-11").mkdir(parents=True)
        self.ln = load(LINKED_NOTES, "linked_notes_1226")

    def tearDown(self):
        shutil.rmtree(self.repo, ignore_errors=True)

    def write(self, spec, note=NOTE):
        (self.root / "spec.md").write_text(spec, encoding="utf-8")
        if note is not None:
            (self.repo / "docs/notes/2026-11/2026-11-20-retry-fix.md").write_text(note, encoding="utf-8")

    def test_answered_question_with_a_linked_note(self):
        self.write(SPEC_E)
        res = self.ln.find(self.root)
        self.assertEqual(len(res["notes"]), 1)
        row = res["notes"][0]
        self.assertEqual(row["note"], "docs/notes/2026-11/2026-11-20-retry-fix.md")
        self.assertEqual(row["section"], "Constraints")
        self.assertTrue(row["exists"])
        self.assertEqual(list(row["sections"]), ["How", "Cost", "Rollout"])
        self.assertNotIn("cron", json.dumps(row))  # only the sections the plan needs
        self.assertNotIn("failed twice", json.dumps(row))
        lines = row["task_lines"]
        self.assertEqual(lines[0], "  - From note: docs/notes/2026-11/2026-11-20-retry-fix.md (How, Cost, Rollout)")
        self.assertIn("  - How: A worker reads the retry queue and backs off between tries.", lines)
        self.assertIn("  - Cost: Two days of work and one small queue in each environment.", lines)
        self.assertIn("  - Rollout: Test first, then prod behind a flag.", lines)

    def test_task_carries_details_and_the_constraint_stays_one_line(self):
        self.write(SPEC_E)
        row = self.ln.find(self.root)["notes"][0]
        tasks = "# Tasks\n\n- [ ] T4: Add the retry worker (verify: unit retry count)\n" + "\n".join(row["task_lines"]) + "\n"
        (self.root / "tasks.md").write_text(tasks, encoding="utf-8")
        self.assertEqual(self.ln.check(self.root), ["Linked notes: 0 problems."])
        # Build detail copied under the spec line is flagged; the spec keeps one line.
        self.write(SPEC_E.replace("Source: docs/notes/2026-11/2026-11-20-retry-fix.md\n",
                                  "Source: docs/notes/2026-11/2026-11-20-retry-fix.md\n  - A worker backs off between tries.\n"))
        got = self.ln.check(self.root)
        self.assertEqual(len(got), 2)
        self.assertIn("keep it one line", got[0])

    def test_unnamed_note_is_flagged_by_check(self):
        self.write(SPEC_E)
        (self.root / "tasks.md").write_text("# Tasks\n\n- [ ] T4: Add the retry worker\n", encoding="utf-8")
        got = self.ln.check(self.root)
        self.assertIn("is not named by any task", got[0])

    def test_no_linked_note_reads_nothing(self):
        spec = SPEC_E.replace(' Source: docs/notes/2026-11/2026-11-20-retry-fix.md', ' Source: mail 2026-11-20')
        self.write(spec, note=None)
        res = self.ln.find(self.root)
        self.assertEqual(res, {"notes": [], "lines": []})

    def test_missing_note_is_one_plain_line(self):
        self.write(SPEC_E, note=None)
        res = self.ln.find(self.root)
        self.assertEqual(res["lines"], ["Linked note docs/notes/2026-11/2026-11-20-retry-fix.md is missing; "
                                        "the task keeps the spec line only."])
        self.assertFalse(res["notes"][0]["exists"])
        self.assertEqual(res["notes"][0]["task_lines"], [])
        self.assertEqual(self.ln.check(self.root), ["Linked notes: 0 problems."])

    def test_cli_find_prints_json(self):
        self.write(SPEC_E)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = self.ln.main(["find", "--root", str(self.root)])
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out.getvalue())["notes"][0]["section"], "Constraints")

    def test_load_path(self):
        # No SKILL.md text: a branch-reference pointer in write.md, and the lint names the reference.
        for skill in ("crav1-plan-from-spec", "crav1-tighten-plan"):
            self.assertNotIn("linked-notes", (SK / skill / "SKILL.md").read_text(encoding="utf-8"))
        write = (SK / "crav1-plan-from-spec/references/write.md").read_text(encoding="utf-8")
        self.assertIn("Only when an `Answered:` line in `spec.md` names a note", write)
        self.assertNotIn("From note:", write)  # the rule text lives in the reference
        ref = (SK / "crav1-plan-from-spec/references/linked-notes.md").read_text(encoding="utf-8")
        self.assertIn("linked_notes.py find", ref)

    def test_plan_lint_reports_an_unnamed_linked_note(self):
        self.write(SPEC_E)
        (self.root / "tasks.md").write_text("# Tasks\n\n- [ ] T4: Add the retry worker\n", encoding="utf-8")
        (self.root / "plan.md").write_text("# Plan\n\n## Risks\n\n- none\n", encoding="utf-8")
        pc = load(PLAN_CHECK, "plan_check_1226e")
        got = [x for x in pc.lint_lines(self.root) if x.startswith("Linked note")]
        self.assertEqual(len(got), 1)
        self.assertTrue(got[0].endswith("See skill `crav1-plan-from-spec` `references/linked-notes.md`."))
        tp = load(SK / "crav1-tighten-plan/scripts/plan_check.py", "plan_check_tp_1226")
        self.assertIsNotNone(tp)


MANUAL = SK / "crav1-build-walk/scripts/manual_step.py"
KIT_LINT = ROOT / "scripts/kit-lint.py"
TASKS_F = """# Tasks

- [ ] T1: Add the orders key reader (branch: feature/some-feature)
- [ ] T7 Store the orders key in the vault (manual) (branch: feature/some-feature)
"""


def step(kind, **kw):
    base = {"kind": kind, "what": f"{kind} step.", "why": "it is needed", "expected": "one line, ok"}
    if kind in ("setup", "action"):
        base["where"] = "Azure portal, contoso-test"
    if kind in ("pre-check", "verify", "gate"):
        base["otherwise"] = "anything else: stop and ask person A"
    base.update(kw)
    return base


GOOD_F = [
    step("gate", check="az keyvault show -n kv-contoso-test --query name -o tsv", check_owner="the kit"),
    step("setup", run="az login", owner="you"),
    step("action", run="az keyvault secret set --vault-name kv-contoso-test --name K --file k.txt", owner="you",
         expected="no output expected, success is no error"),
    step("verify", check="az keyvault secret list --vault-name kv-contoso-test --query \"[].name\" -o tsv",
         check_owner="the kit"),
    {"kind": "resume", "what": "Tell the walk.", "why": "it goes on",
     "run": "/crav1-build-walk orders-api feature/some-feature", "owner": "you"},
]


class TestGuidedStepRules(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        (self.root / "tasks.md").write_text(TASKS_F, encoding="utf-8")
        self.ms = load(MANUAL, "manual_step_1226")

    def tearDown(self):
        shutil.rmtree(self.root, ignore_errors=True)

    def draft(self, steps, yes=False):
        path = self.root / "steps.json"
        path.write_text(json.dumps(steps), encoding="utf-8")
        args = ["draft", "--root", str(self.root), "--task", "T7", "--steps", str(path)] + (["--yes"] if yes else [])
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.ms.main(args)
        return json.loads(out.getvalue())

    def test_gate_before_the_action_passes_and_is_written_first(self):
        res = self.draft(GOOD_F, yes=True)
        self.assertEqual(res["missing"], [], res.get("line"))
        self.assertTrue(res["wrote"])
        text = (self.root / "tasks.md").read_text(encoding="utf-8")
        self.assertLess(text.index("- Step gate:"), text.index("- Step setup:"))
        self.assertIn("    - Run: `az login` (by you)", text)
        self.assertIn("(by the kit)", text)
        parsed = self.ms.parse_steps(text, "T7")
        self.assertEqual([s["kind"] for s in parsed], ["gate", "setup", "action", "verify", "resume"])
        self.assertEqual(parsed[1]["run_owner"], ["you"])
        self.assertEqual(parsed[0]["check_owner"], "the kit")

    def test_gate_after_an_action_is_refused(self):
        late = [GOOD_F[1], GOOD_F[2], GOOD_F[0], GOOD_F[3], GOOD_F[4]]
        res = self.draft(late, yes=True)
        self.assertEqual(res["code"], "order")
        self.assertFalse(res["wrote"])
        self.assertIn("gate after setup", res["missing"][0])
        self.assertNotIn("Step gate", (self.root / "tasks.md").read_text(encoding="utf-8"))

    def test_command_without_an_owner_is_refused(self):
        no_owner = [dict(s) for s in GOOD_F]
        no_owner[1].pop("owner")
        res = self.draft(no_owner, yes=True)
        self.assertEqual(res["code"], "owner")
        self.assertFalse(res["wrote"])
        self.assertIn("setup: owner of `az login`", res["missing"][0])
        no_check_owner = [dict(s) for s in GOOD_F]
        no_check_owner[0].pop("check_owner")
        self.assertEqual(self.draft(no_check_owner)["code"], "owner")

    def test_read_back_strips_carriage_returns_one_item_per_line(self):
        self.draft(GOOD_F, yes=True)
        steps = self.ms.parse_steps((self.root / "tasks.md").read_text(encoding="utf-8"), "T7")
        bash = self.ms.script_text("T7", "Store the key", steps, "bash")
        self.assertIn("az keyvault secret list --vault-name kv-contoso-test --query \"[].name\" -o tsv | tr -d '\\r'",
                      bash)
        ps = self.ms.script_text("T7", "Store the key", steps, "powershell")
        self.assertIn("| ForEach-Object { \"$_\".TrimEnd([char]13) }", ps)
        self.assertEqual(self.ms.read_back("x | tr -d '\\r'", "bash"), "x | tr -d '\\r'")
        section = self.ms.section(steps[3], 4, 5, "bash")
        self.assertIn("| tr -d '\\r'", section)
        self.assertIn("read-only, the kit runs it", section)
        self.assertIn("You run this:", self.ms.section(steps[1], 2, 5, "bash"))

    def test_silent_action_gets_a_read_only_verify_step(self):
        steps = [GOOD_F[1], GOOD_F[2],
                 step("verify", what="Look at the portal.", expected="the key is listed", run="", owner="you"),
                 GOOD_F[4]]
        steps[2].pop("otherwise", None)
        res = self.draft(steps)
        kinds = [s["kind"] for s in res["steps"]]
        self.assertEqual(kinds.count("verify"), 2)
        added = [s for s in res["steps"] if s.get("added")]
        self.assertEqual(len(added), 1)
        self.assertTrue(added[0]["what"].startswith("Read back what this changed:"))
        self.assertTrue(any(m.startswith("verify: run or check") for m in res["missing"]))
        self.assertLess(kinds.index("action"), res["steps"].index(added[0]))
        # An action with a real expected result gets no extra step.
        loud = [GOOD_F[1], dict(GOOD_F[2], expected="a JSON block with the secret id"), GOOD_F[3], GOOD_F[4]]
        self.assertFalse(any(s.get("added") for s in self.draft(loud)["steps"]))

    def test_checklist_refuses_a_hand_placed_late_gate(self):
        self.draft(GOOD_F, yes=True)
        text = (self.root / "tasks.md").read_text(encoding="utf-8")
        lines = text.splitlines()
        start = next(i for i, ln in enumerate(lines) if "- Step gate:" in ln)
        end = next(i for i, ln in enumerate(lines) if "- Step setup:" in ln)
        gate = lines[start:end]
        rest = lines[:start] + lines[end:]
        at = next(i for i, ln in enumerate(rest) if "- Step verify:" in ln)
        (self.root / "tasks.md").write_text("\n".join(rest[:at] + gate + rest[at:]) + "\n", encoding="utf-8")
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.ms.main(["checklist", "--root", str(self.root), "--task", "T7"])
        res = json.loads(out.getvalue())
        self.assertFalse(res["ready"])
        self.assertTrue(any("gate after" in m for m in res["missing"]))

    def test_kit_lint_flags_late_gate_and_missing_owner(self):
        kl = load(KIT_LINT, "kit_lint_1226")
        bad = ("- [ ] T7 Store the key (manual)\n"
               "  - Step setup: Sign in.\n    - Run: `az login`\n    - Expected: ok\n"
               "  - Step gate: Check the yes.\n    - Check: `az x` (by the kit)\n    - Expected: ok\n")
        hits = [p for _, p in kl.guided_rule_hits(bad)]
        self.assertTrue(any("gate step after the setup step" in h for h in hits))
        self.assertTrue(any(h.startswith("Run: line names no owner") for h in hits))
        good = ("- [ ] T7 Store the key (manual)\n"
                "  - Step gate: Check the yes.\n    - Check: `az x` (by the kit)\n    - Expected: ok\n"
                "  - Step setup: Sign in.\n    - Run: `az login` (by you)\n    - Expected: ok\n")
        self.assertEqual(kl.guided_rule_hits(good), [])
        self.assertEqual([p for p in kl.guided_step_problems(str(ROOT)) if "1.226.0" in p], [])


if __name__ == "__main__":
    unittest.main()
