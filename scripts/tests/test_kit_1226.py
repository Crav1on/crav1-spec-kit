"""1.226.0: design-session state and output, plan wording, linked notes, guided steps.

A. Stage marks compare, then mark: a stage is marked `needs another look` only
   when the end-state text or the chosen option really changed; a stage move
   keeps the marks of names already saved.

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
        self.assertTrue(out.startswith("Checkpoint: Settled where orders live.\n\nDesign session open: orders-platform\n"))
        self.assertIn("\nStep: Where orders live.\n\nRun next:\n", out)
        # The reason equals the checkpoint, so it is not repeated under Run next.
        self.assertEqual(out.count("Settled where orders live."), 1)
        self.assertIn("\nPark:\n`/crav1-design-architecture orders-platform park`", out)
        self.assertNotIn(". Park: `", out)
        self.assertNotIn("Open the orders platform session", out)
        self.assertEqual(self.commands(out), [c for _, c in dr.screen_facts(self.tmp, BASE)["commands"]])

    def test_reason_kept_when_it_differs_from_the_checkpoint(self):
        out = self.ending({"checkpoint": "Two decisions settled.", "reason": "Who releases orders is next.", "open": True})
        self.assertIn("Run next:\nWho releases orders is next.\n", out)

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

    def test_status_line_sections(self):
        text = dr.status_line("orders-platform", "open", "Where orders live")
        self.assertEqual(text.split("\n"), ["Design session open: orders-platform", "Step: Where orders live.",
                                            "Park: `/crav1-design-architecture orders-platform park`"])
        self.assertNotIn("Park:", dr.status_line("orders-platform", "open", "", park=False))

    def test_old_inline_park_literal_is_gone(self):
        session = (SK / "crav1-design-architecture/references/session.md").read_text(encoding="utf-8")
        self.assertNotIn("Design session open: <topic>. Park:", session)
        for state in ({"reason": "x"}, {"open": True, "step": "Who releases orders"}):
            self.assertNotRegex(self.ending(state), r"Design session open: [^\n]*Park:")


if __name__ == "__main__":
    unittest.main()
