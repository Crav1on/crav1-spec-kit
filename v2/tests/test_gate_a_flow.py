"""Gate A, replayed end to end (2.0.0-alpha.36): one sentence to a merged pull request on 2.0 alone.

The trial-slice shape on synthetic data, in both setups (the kit inside the code repo, and the kit beside it):

1. the spec skill's ``new-spec`` from one sentence (then ``split-steps``);
2. the walk skill: the gates, the parts, ``make-plan``, ``review-plan`` and ``ready-check``;
3. ``build-task`` (``ship branch``, ``build next``, one commit per task with its handover);
4. ``verify-tasks`` (one ``verify record`` per task);
5. the commit skill's ``and-push``, the pull request, ``review-pr`` (one review posted);
6. the ship skill's ``merge-pr``.

Every host call is answered from ``host_fixtures/`` through ``host_replay.replay_many``; git runs for real on
temporary repos with a local bare remote. No 1.x skill or script runs, and no real host tool or launcher starts.
"""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from plan_fixtures import spec_payload
from support import CONTENT, SPECS, remove, temp_dir

from crav1_2 import repos as repos_record
from crav1_2 import review, ship_git
from crav1_2 import view_model as vm
from crav1_2.build_plan import build_word
from crav1_2.critique import critique_word
from crav1_2.events import load_jsonl
from crav1_2.fold import fold_events
from crav1_2.parts import part_finish, part_start
from crav1_2.paths import PROJECT_DIR, REPOS_JSON
from crav1_2.plan import plan_word
from crav1_2.repo import read_events
from crav1_2.ship_git import commit_command
from crav1_2.spec_new import new_spec
from crav1_2.spec_steps import split_steps_word
from crav1_2.verify import verify_word
from crav1_2.walk_runner import flow_next
from host_replay import replay_many, with_head
from ship_support import CODE, SLUG, bare, commit_all, git, new_repo, write
from test_add_show import run

FLOW = "tighten-and-plan"
HANDOVER = """done: {what}
checked: the engine refused nothing
decided: none
watch: none
left: none
"""
PLAN = {
    "plan": {"constraints": ["Standard library only."],
             "approach": ["One reader module, then one retry around it."],
             "risks": ["The partner may change the feed columns."]},
    "linter": "ruff",
    "missed": ["The partner's test feed is not named yet."],
    "tasks": [
        {"label": "Read the partner feed", "step": "S1", "covers": ["AC1"], "checks": ["lint", "unit"],
         "files": ["src/feed.py"]},
        {"label": "Retry a failed import once", "step": "S2", "covers": ["AC2", "S2"], "checks": ["lint", "unit"],
         "files": ["src/retry.py"], "after": ["S1"]},
    ],
}
# Each host write reads the signed-in login (2.0.0-alpha.47: Gate A checks it on every host event).
GH_OPEN = [("github-pr-list", "none"), ("github-pr-create", "created"), ("github-viewer", "person-a")]
GH_REVIEW = [("github-pr-view", "open-mergeable"), ("github-viewer", "person-b"), ("github-pr-review", "posted")]
GH_GREEN = [("github-pr-view", "open-mergeable"), ("github-pr-checks-cases", "all-green"),
            ("github-pr-view", "open-mergeable"), ("github-pr-merge", "merge-commit"), ("github-pr-view", "merged"),
            ("github-pr-list-base", "none"), ("github-viewer", "person-a")]


class GateAInside(unittest.TestCase):
    beside = False

    def setUp(self):
        self.tmp = temp_dir()
        self.addCleanup(lambda: remove(self.tmp))
        self.outside = Path(tempfile.mkdtemp())
        self.addCleanup(lambda: remove(self.outside))
        self.remote = bare(self.tmp / "remote.git")
        if self.beside:
            self.project, self.code = self.tmp / "kit", self.tmp / "code"
            new_repo(self.project)
            new_repo(self.code)
            self.cli_in(self.project, "init")
            (self.project / REPOS_JSON).parent.mkdir(parents=True, exist_ok=True)
            (self.project / REPOS_JSON).write_bytes(repos_record.to_bytes([{"repo": CODE, "location": "../code"}]))
            commit_all(self.project, "kit")
            self.where = ["repo", CODE]
        else:
            self.project = self.code = self.tmp / "work"
            new_repo(self.project)
            self.cli_in(self.project, "init")
            self.where = []
        write(self.code, {"README.md": "Sample\n"})
        commit_all(self.code, "base")
        git(self.code, "remote", "add", "origin", str(self.remote))
        git(self.code, "push", "-q", "-u", "origin", "main")

    # Helpers ---------------------------------------------------------------------------------------------------

    def cli_in(self, cwd: Path, *args: str) -> dict:
        out = run(cwd, *args)
        self.assertEqual(out.returncode, 0, out.stderr + out.stdout)
        return json.loads(out.stdout)

    def call(self, func, *words: str) -> dict:
        return func(self.project, [*words, *self.where])

    def events(self) -> list[dict]:
        return load_jsonl((self.project / PROJECT_DIR / "events.jsonl").read_text(encoding="utf-8"), strict=True)

    def handover(self, name: str, what: str) -> str:
        path = self.outside / f"{name}.md"
        path.write_text(HANDOVER.format(what=what), encoding="utf-8")
        return str(path)

    def hosts(self, pairs, func, *words: str) -> dict:
        with replay_many(pairs) as fake:
            out = func(self.project, [*words, *self.where])
        self.assertTrue(all(not kwargs.get("shell") for _cmd, kwargs in fake.calls))
        return out

    # The walk --------------------------------------------------------------------------------------------------

    def gate(self, check: str) -> None:
        name = {"check-architecture": "architecture", "carte-blanche": "carte-blanche"}[check]
        critique_word(self.project, ["record", check, SLUG, "yes"],
                      {"check": name, "target": "spec", "ref": SLUG, "findings": []})

    def run_part(self, part: str) -> None:
        part_start(self.project, FLOW, SLUG, part)
        if part == "plan-approach":
            # make-plan: the check, what-have-I-missed before the cut, then one recap card and one yes.
            self.assertTrue(plan_word(self.project, ["check", SLUG], None)["ready"])
            missed = plan_word(self.project, ["missed", SLUG], None)["missed"]
            self.assertTrue(any(point.startswith("AC1 has no task") for point in missed))
            preview = plan_word(self.project, ["write", SLUG], PLAN)
            self.assertFalse(preview["wrote"])
            self.assertTrue(plan_word(self.project, ["write", SLUG, "yes"], PLAN)["wrote"])
        elif part == "cut-tasks":
            # The cut is checked: nothing of the spec is left without a task.
            missed = plan_word(self.project, ["missed", SLUG], None)["missed"]
            self.assertFalse([point for point in missed if "has no task" in point], missed)
        elif part == "review-plan":
            out = critique_word(self.project, ["record", "check-plan", SLUG, "yes"],
                                {"check": "plan", "target": "spec", "ref": SLUG,
                                 "findings": [{"severity": "minor", "text": "T2 has no integration check.",
                                               "where": "T2"}]})
            card = plan_word(self.project, ["review", SLUG], None)["next"]
            self.assertEqual(card["handle"], out["handles"][0])
            plan_word(self.project, ["patch", SLUG, card["handle"], "add-verify", "T2", "integration", "yes"], None)
            self.assertIsNone(plan_word(self.project, ["review", SLUG], None)["next"])
        handover = HANDOVER.format(what=f"ran {part}")
        part_finish(self.project, FLOW, SLUG, part, handover)

    def walk(self) -> dict:
        ran, gates = [], []
        for _guard in range(30):
            out = flow_next(self.project, FLOW, SLUG)
            due = [gate["check"] for gate in out["gates"] if gate["runs"] and gate["check"] not in gates]
            if due:
                for check in due:
                    self.gate(check)
                    gates.append(check)
                continue
            if out["next"] is None:
                return {"ran": ran, "gates": gates, "end": out}
            ran.append(out["next"]["part"])
            self.run_part(out["next"]["part"])
        self.fail("the walk did not end")

    # Gate A ----------------------------------------------------------------------------------------------------

    def gate_a(self) -> dict:
        # 1. One sentence to a 2.0 spec, then its steps.
        spec = new_spec(self.project, [SLUG, "yes"], spec_payload())
        self.assertTrue(spec["wrote"])
        split_steps_word(self.project, [SLUG, "yes"], {"steps": [{"outcome": "v0: the import reads the feed"},
                                                                 {"outcome": "The import retries"}]})
        # 2. The walk: gates first, every part in one pass, then the ready check.
        walked = self.walk()
        self.assertIn("ready-check", walked["end"]["run_next"])
        ready = self.cli_in(self.project, "ready-check", SLUG)
        self.assertIn("T1", json.dumps(ready))
        if self.beside:
            commit_all(self.project, "Spec, plan and tasks for the feed intake")
        # 3. build-task: the work branch, then one commit per task with its handover.
        self.call(ship_git.ship_word, "branch", SLUG, "yes")
        branch = f"feat/{SLUG}"
        heads = {}
        for handle, path in (("T1", "src/feed.py"), ("T2", "src/retry.py")):
            nxt = self.call(build_word, "next", SLUG)
            self.assertIn(handle, json.dumps(nxt))
            write(self.code, {path: f"# {handle}\n", f"tests/test_{handle.lower()}.py": "assert True\n"})
            files = [path, f"tests/test_{handle.lower()}.py"]
            if not self.beside and handle == "T1":
                status = git(self.code, "status", "--porcelain", "--untracked-files=all", "--", CONTENT)
                files += sorted(line[3:] for line in status.splitlines() if line[3:])
            self.call(commit_command, SLUG, "files", *files, "message", f"Build {handle}", "tasks", handle,
                      "handover-file", self.handover(handle, f"built {handle}"), "yes")
            heads[handle] = [e for e in self.events() if e["type"] == "commit.created"][-1]["data"]["commit"][:7]
        # 4. verify-tasks: one row per task.
        for handle in ("T1", "T2"):
            self.call(verify_word, "record", SLUG, handle, "verified", "how",
                      f"`python3 -m unittest tests.test_{handle.lower()}` passed on {branch} {heads[handle]}", "yes")
        # 5. commit and-push, the pull request, then review-pr posts one review.
        write(self.code, {"CHANGES.md": "The feed intake feature.\n"})
        self.call(commit_command, SLUG, "files", "CHANGES.md", "message", "Note the feed intake", "and-push", "yes")
        body = self.outside / "body.md"
        body.write_text("The change adds the nightly feed intake feature.\n", encoding="utf-8")
        opened = self.hosts(GH_OPEN, ship_git.ship_word, "pr", SLUG, "title", "Feed intake", "body-file", str(body),
                            "yes")
        self.assertEqual(opened["number"], 41)
        notes = self.outside / "review.md"
        notes.write_text("I read the change.\n\nVerdict: Approve\n", encoding="utf-8")
        # The recorded head is the head read (2.0.0-alpha.39): the host reports the pushed head that is on disk.
        pushed = git(self.code, "rev-parse", "HEAD").strip()
        self.hosts([(*GH_REVIEW[0], with_head(pushed)), *GH_REVIEW[1:]], review.review_word, "post", "41",
                   "body-file", str(notes), "yes")
        # 6. merge-pr: a merge commit once every check is green.
        merged = self.hosts(GH_GREEN, ship_git.ship_word, "merge", SLUG, "yes")
        self.assertIn("pr.merged", merged["appended"])
        return walked

    # Tests -----------------------------------------------------------------------------------------------------

    def test_one_sentence_to_merged_pr_on_2_0_alone_inside(self):
        walked = self.gate_a()
        self.assertEqual(walked["gates"], ["check-architecture", "carte-blanche"])
        self.assertEqual(walked["ran"], ["tighten", "tighten-scope", "tighten-checks", "tighten-constraints",
                                         "code-check", "patch-catalog", "settle-questions", "plan-approach",
                                         "cut-tasks", "review-plan"])
        types = [event["type"] for event in self.events()]
        for kind in ("note.added", "slice.created", "review.ran", "part.finished", "task.created", "branch.created",
                     "commit.created", "verify.recorded", "pr.opened", "review.posted", "pr.merged"):
            self.assertIn(kind, types)
        created = [event["data"] for event in self.events() if event["type"] == "task.created"]
        self.assertTrue(all(data.get("covers") and data.get("checks") for data in created))
        state = fold_events(read_events(self.project))
        pr = next(iter(state["prs"].values()))
        self.assertEqual(pr["state"], "merged")
        self.assertTrue((self.project / SPECS / SLUG / "plan.md").is_file())
        # 2.0 alone: every file is the code, the 2.0 content root or the project folder; no 1.x folder is written.
        tops = {path.relative_to(self.project).parts[0] for path in self.project.rglob("*")
                if ".git" not in path.relative_to(self.project).parts}
        self.assertEqual(tops - {CONTENT.split("/")[0], PROJECT_DIR.split("/")[0], "src", "tests", "README.md", "CHANGES.md"}, set())

    def test_every_event_has_for(self):
        self.gate_a()
        events = self.events()
        self.assertGreater(len(events), 30)
        for event in events:
            self.assertTrue(str(event.get("for") or "").strip(), event["type"])
        # 2.0.0-alpha.47 (rollup 3.6): a host event names the signed-in host login itself; for alone is not enough.
        host_events = [event for event in events if event["type"] in ("pr.opened", "pr.merged", "review.posted",
                                                                      "thread.recorded")]
        self.assertTrue(host_events)
        for event in host_events:
            field = "reviewer" if event["type"] == "review.posted" else "login"  # review.posted names it as reviewer
            self.assertIn(event["data"].get(field), ("person-a", "person-b"), event["type"])

    def test_untouched_parts_not_rerun(self):
        walked = self.gate_a()
        self.assertEqual(len(walked["ran"]), len(set(walked["ran"])), "each part ran once")
        after = flow_next(self.project, FLOW, SLUG)
        self.assertIsNone(after["next"], after["text"])
        self.assertEqual(after["rerun"], [])
        # One spec section changes: only its readers and what reads their output rerun.
        path = self.project / SPECS / SLUG / "spec.md"
        text = path.read_text(encoding="utf-8")
        path.write_text(text.replace("- The feed stays on the secure channel.",
                                     "- The feed stays on the secure channel, encrypted at rest."), encoding="utf-8")
        again = flow_next(self.project, FLOW, SLUG)
        self.assertEqual(again["rerun"], ["tighten-constraints", "code-check", "plan-approach", "cut-tasks",
                                          "review-plan"])
        self.assertEqual(again["skipped"], ["tighten", "tighten-scope", "tighten-checks", "patch-catalog",
                                            "settle-questions"])
        handles = vm.task_handles(fold_events(read_events(self.project)))
        self.assertEqual(sorted(handles.values()), ["T1", "T2"])


class GateABeside(GateAInside):
    beside = True

    def test_same_beside(self):
        walked = self.gate_a()
        self.assertEqual(walked["ran"][-3:], ["plan-approach", "cut-tasks", "review-plan"])
        opened = [event["data"] for event in self.events() if event["type"] == "pr.opened"]
        self.assertEqual(opened[0].get("repo"), CODE)
        self.assertFalse((self.code / CONTENT).exists(), "the specs and the log stay where the kit lives")
        self.assertTrue((self.code / "src" / "retry.py").is_file())

    def test_one_sentence_to_merged_pr_on_2_0_alone_inside(self):
        self.skipTest("the inside setup only; test_same_beside runs the beside one")


if __name__ == "__main__":
    unittest.main()
