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


if __name__ == "__main__":
    unittest.main()
