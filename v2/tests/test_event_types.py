"""The six event groups added in 2.0.0-alpha.11: schema and fold. Synthetic fixtures only."""

from __future__ import annotations

import unittest

import support  # noqa: F401  puts v2/ on sys.path before crav1_2 imports
from crav1_2 import names as kit_names  # noqa: E402
from crav1_2.errors import SchemaError
from crav1_2.event_types import TYPES
from crav1_2.fold import fold_events
from crav1_2.fold_types import active_claims
from crav1_2.lint import lint_events
from crav1_2.schema import validate_event
from crav1_2.ulid import encode

from support import SOT, SYSTEM, note_event, ulid_n


def iid(kind: str, n: int) -> str:
    return f"{kind}_{encode(1_800_000_000_000 + n, 7 * n + 3)}"


SLICE = iid("slice", 1)
TASK = iid("task", 1)
TASK2 = iid("task", 2)
BRANCH = iid("branch", 1)
PR = iid("pr", 1)
QUESTION = iid("question", 1)
APPROVAL = iid("approval", 1)
CLAIM = iid("claim", 1)
TODO = iid("todo", 1)
DESIGN = iid("design", 1)
STAGE = iid("stage", 1)
DECISION = iid("decision", 1)

SAMPLES = {
    "branch.created": {"branch": BRANCH, "name": "feature/some-feature", "base": "main", "slice": SLICE, "tasks": [TASK]},
    "pr.opened": {"pr": PR, "number": 87, "branch": BRANCH, "into": "main", "repo": "sample-org/code"},
    "pr.merged": {"pr": PR, "commit": "1a2b3c4d", "on": "2026-12-09T00:50:00Z", "seen": "git"},
    "pr.closed": {"pr": PR, "reason": "replaced by another pull request"},
    "branch.deleted": {"branch": BRANCH, "seen": "host"},
    # 2.0.0-alpha.24: a posted review.
    "review.posted": {"pr": PR, "number": 87, "head": "1a2b3c4d", "reviewer": "person A",
                      "verdict": "approve-with-comments", "kind": "review"},
    "task.created": {"task": TASK, "slice": SLICE, "label": "Write the runbook", "after_tasks": []},
    "task.changed": {"task": TASK, "after_tasks": [TASK2]},
    "task.ticked": {"task": TASK},
    "task.unticked": {"task": TASK},
    "task.removed": {"task": TASK2, "replaced_by": TASK},
    "verify.recorded": {"task": TASK, "result": "verified", "how": "unit tests pass"},
    "slice.created": {"slice": SLICE, "slug": "feed-intake", "label": "Feed intake"},
    # The spec lifecycle (2.0.0-alpha.32).
    "slice.parked": {"slice": SLICE, "why": "Waiting for person A's file format."},
    "slice.resumed": {"slice": SLICE},
    "slice.retired": {"slice": SLICE, "how": "merged", "into": iid("slice", 2), "why": "Same feature as feed-store."},
    "item.renamed": {"item": TASK, "label": "Write the feed runbook"},
    "question.opened": {"question": QUESTION, "slice": SLICE, "text": "Which format does person A send?"},
    "question.answered": {"question": QUESTION, "answer": "CSV", "refs": [DECISION]},
    # Holds (2.0.0-alpha.35): a scope (full or a spec step) and how a hold is lifted.
    "question.held": {"question": QUESTION, "scope": "S2", "waits_for": "the partner release"},
    "question.unheld": {"question": QUESTION, "how": "met"},
    "approval.requested": {"approval": APPROVAL, "role": "reviewer", "holds": [TASK]},
    "approval.recorded": {"approval": APPROVAL, "role": "reviewer"},
    # C046: a material change clears the yes; a gate that did not wait is implied or skipped with a reason.
    "approval.cleared": {"approval": APPROVAL, "on": "2026-12-10", "why": "the screen changed"},
    "approval.skipped": {"approval": APPROVAL, "how": "skipped", "gate": "merge", "reason": "signed off in the call",
                         "tasks": [TASK], "on": "2026-12-10"},
    "claim.taken": {"claim": CLAIM, "branch": BRANCH, "tasks": [TASK], "owner": "person A", "until": "2026-12-09T02:00:00Z"},
    "claim.released": {"claim": CLAIM, "why": "done for today"},
    "todo.added": {"todo": TODO, "slice": SLICE, "text": "Ask person A about the header", "remind": "2026-12-10"},
    "todo.closed": {"todo": TODO, "why": "asked"},
    "todo.reopened": {"todo": TODO},
    "design.opened": {"design": DESIGN, "slice": SLICE, "topic": "Feed storage"},
    "stage.defined": {"stage": STAGE, "design": DESIGN, "label": "Pick the store", "reads": [DECISION]},
    "stage.changed": {"stage": STAGE, "reads": [DECISION, "D-0001"]},
    "stage.settled": {"stage": STAGE},
    "decision.made": {"decision": iid("decision", 2), "design": DESIGN, "question": "Where the feed is stored",
                      "options": ["Object store", "Database"], "chosen": "Object store", "why": "Files arrive whole."},
    "note.captured": {"design": DESIGN, "kind": "idea", "text": "Keep the raw files for a week."},
    "design.parked": {"design": DESIGN, "where": "Store is picked; retention is next."},
    "design.went_ahead": {"design": DESIGN, "wrote": [f"{SYSTEM}/adr/0001-store.md", f"{SYSTEM}/architecture.md"],
                          "slice": "feed-intake", "accepted_findings": ["The retention question stays open."]},
    # A design topic's pull request (2.0.0-alpha.40), opened only on a branch.
    "design.pr": {"design": DESIGN, "pr": 41, "branch": "design/sample-topic", "login": "person-a"},
    "policy.set": {"types": "email, phone", "mode": "review", "hosted": "a private host the team runs"},
    # Source changes (2.0.0-alpha.15).
    "commit.created": {"commit": "4f2a9c1b7d3e", "branch": "feature/login", "tasks": [TASK, "login/T3"],
                       "content": "a" * 40},
    "repo.changed": {"repo": "app", "branches": ["feature/login"], "head": "7c0e2b8a1f00", "unnamed": 2},
    "scan.done": {"repo": "app", "covered": ["7c0e2b8a1f00" + "0" * 28, "9b1d3e7c2a11" + "1" * 28], "imported": 2},
    "change.imported": {"commit": "7c0e2b8a1f00", "note": "2026-12-11-manual-7c0e2b8a1f00", "branch": "feature/login",
                        "content": "b" * 40},
    "change.linked": {"commit": "7c0e2b8a1f00", "to": "spec:login", "note": "2026-12-11-manual-7c0e2b8a1f00",
                      "role": "main"},
    "source.included": {"path": "build/tools"},
    "copy.redacted": {"copy": f"{SOT}/2026-12-11-network/net.md", "note": "2026-12-11-network", "count": 1,
                      "why": "an address on the redact list"},
    # Capture (2.0.0-alpha.29): a question a captured source asks of the user.
    "asked.opened": {"asked": iid("asked", 1), "text": "Can you confirm the retry window?", "who": "person B",
                     "note": "2026-12-11-retry-window", "passage": "p-002"},
    "asked.closed": {"asked": iid("asked", 1), "how": "answered"},
    "note.marked": {"note": "2026-12-11-retry-window", "mark": "used_by", "value": "spec feed-intake"},
    # Environments (2.0.0-alpha.30): one mark a listing saw, and one promotion line from the pipeline YAML.
    "env.marked": {"env": "sample-app-prod", "host": "azure", "kind": "resource-group", "production": True,
                   "source": "az group list"},
    "promotion.lined": {"pipeline": "azure-pipelines.yml", "env": "sample-test", "branch": "develop", "order": 1},
    # C126: the Azure Boards task type and done-state lines of one project, once per project.
    "boards.lined": {"project": "sample-org/sample-project", "task_type": "User Story", "done_state": "Closed",
                     "source": "Azure DevOps work item type states"},
    # Reviews (2.0.0-alpha.33): one run and one finding of it, and the close-check's close (alpha.38).
    "review.ran": {"review": iid("review", 1), "check": "security", "target": "spec", "ref": "feed-intake",
                   "agent": f"{kit_names.SKILL_PREFIX}security-review-agent"},
    "finding.recorded": {"finding": iid("finding", 1), "review": iid("review", 1), "severity": "major",
                         "text": "The feed endpoint takes uploads with no size limit.", "where": "spec.md Goals",
                         "state": "kept", "blocks": "plan"},
    "finding.closed": {"finding": iid("finding", 1), "how": "verified and merged"},
    # Nominations (2.0.0-alpha.37): one item for the fix queue, and its close (dismissed here; fixed is alpha.38's).
    "nomination.recorded": {"nomination": iid("nomination", 1), "kind": "bug", "text": "The import drops a row.",
                            "slice": SLICE, "ref": "note 2026-12-09-meeting", "fix": "full",
                            "cause": "The loop stops one row early.", "evidence": "tests/test_rows.py fails",
                            "test": "tests/test_rows.py::test_last_row"},
    "nomination.closed": {"nomination": iid("nomination", 1), "how": "dismissed"},
    # Suggestions (2.0.0-alpha.38): one test suggestion, kept or dismissed; the latest record wins.
    "suggestion.recorded": {"suggestion": iid("suggestion", 1), "text": "Test an empty nightly file.",
                            "state": "kept", "slice": SLICE, "where": "AC4"},
    # Pull request threads (2.0.0-alpha.39): the status is set by script, the login is the signed-in host user.
    "thread.recorded": {"pr": PR, "thread": "PRRT_sample0001", "status": "answered", "login": "person-a",
                        "reply": "I named the timeout in the fix commit."},
    # Work items (2.0.0-alpha.45): one item on the board for a spec (feature) or a task (child); the latest wins.
    "workitem.linked": {"slice": SLICE, "workitem": 52, "host": "azure", "kind": "feature",
                        "login": "person-a@example.com"},
}


class Builder:
    def __init__(self):
        self.n = 100
        self.last = None
        self.events = []

    def add(self, kind: str, data: dict) -> dict:
        self.n += 1
        event = {
            "v": 1, "id": ulid_n(self.n), "after": self.last, "at": f"2026-12-09T{(self.n - 100) // 60:02d}:{(self.n - 100) % 60:02d}:00Z",
            "by": "engine", "for": "person A", "type": kind, "data": data,
        }
        event = validate_event(event)
        self.last = event["id"]
        self.events.append(event)
        return event

    def state(self) -> dict:
        return fold_events(self.events)


class Schema(unittest.TestCase):
    def test_every_new_type_has_a_valid_sample(self):
        self.assertEqual(set(SAMPLES), set(TYPES))
        built = Builder()
        for kind, data in SAMPLES.items():
            built.add(kind, dict(data))

    def test_missing_and_misshaped_fields_are_refused(self):
        built = Builder()
        for kind, data in SAMPLES.items():
            first = next(iter(data))
            broken = {key: value for key, value in data.items() if key != first}
            with self.assertRaises(SchemaError, msg=kind):
                built.add(kind, broken)
        for kind, data in (
            ("task.ticked", {"task": "T3"}),
            ("pr.merged", {**SAMPLES["pr.merged"], "seen": "evidence"}),
            ("pr.merged", {**SAMPLES["pr.merged"], "on": "2026-12-09T01:50:00+01:00"}),
            ("claim.taken", {**SAMPLES["claim.taken"], "tasks": [TASK, TASK]}),
            ("verify.recorded", {**SAMPLES["verify.recorded"], "result": "ok"}),
            ("task.changed", {"task": TASK}),
            ("task.created", {**SAMPLES["task.created"], "slice": "feed-intake"}),
            ("commit.created", {**SAMPLES["commit.created"], "tasks": ["task-3"]}),
            ("scan.done", {**SAMPLES["scan.done"], "covered": []}),
            ("scan.done", {**SAMPLES["scan.done"], "imported": -1}),
            ("change.imported", {**SAMPLES["change.imported"], "note": "manual-7c0e2b8"}),
            ("change.linked", {"to": "spec:login"}),
            ("change.linked", {"commit": "7c0e2b8a1f00", "to": "none"}),
            ("change.linked", {"branch": "wip/x", "to": "spec:Login"}),
            ("change.linked", {**SAMPLES["change.linked"], "role": "side"}),
            ("source.included", {"path": "../outside"}),
            ("source.included", {"path": "/abs"}),
            ("repo.changed", {**SAMPLES["repo.changed"], "branches": []}),
            # Nominations (2.0.0-alpha.37): a fix needs a confirmed cause, a full fix its regression test, and
            # merged-into names where it went.
            ("nomination.recorded", {**SAMPLES["nomination.recorded"], "kind": "idea"}),
            ("nomination.recorded", {key: value for key, value in SAMPLES["nomination.recorded"].items()
                                     if key != "cause"}),
            ("nomination.recorded", {key: value for key, value in SAMPLES["nomination.recorded"].items()
                                     if key != "test"}),
            ("nomination.closed", {**SAMPLES["nomination.closed"], "how": "merged-into"}),
            ("nomination.closed", {**SAMPLES["nomination.closed"], "into": iid("nomination", 2)}),
            ("nomination.closed", {**SAMPLES["nomination.closed"], "how": "done"}),
            # 2.0.0-alpha.39: a thread status is one of the script's five words; a login is required.
            ("thread.recorded", {**SAMPLES["thread.recorded"], "status": "fine"}),
            ("workitem.linked", {**SAMPLES["workitem.linked"], "kind": "child"}),
            ("workitem.linked", {**SAMPLES["workitem.linked"], "task": TASK}),
            ("workitem.linked", {**SAMPLES["workitem.linked"], "host": "github"}),
            ("workitem.linked", {**SAMPLES["workitem.linked"], "workitem": "52"}),
            ("thread.recorded", {key: value for key, value in SAMPLES["thread.recorded"].items() if key != "login"}),
            # recheck is a finding kind since 2.0.0-alpha.42; a kind the table does not have is still refused.
            ("finding.recorded", {**SAMPLES["finding.recorded"], "kind": "audit"}),
            ("review.posted", {"pr": PR, "number": 41, "head": "a" * 40, "reviewer": "person-a",
                               "verdict": "approve", "kind": "reply"}),
        ):
            with self.assertRaises(SchemaError, msg=kind):
                built.add(kind, data)


class Groups(unittest.TestCase):
    def test_branches_and_pull_requests(self):
        b = Builder()
        b.add("branch.created", SAMPLES["branch.created"])
        b.add("pr.opened", SAMPLES["pr.opened"])
        b.add("pr.merged", SAMPLES["pr.merged"])
        b.add("pr.merged", {**SAMPLES["pr.merged"], "seen": "host"})
        b.add("pr.closed", SAMPLES["pr.closed"])
        b.add("branch.deleted", SAMPLES["branch.deleted"])
        state = b.state()
        pr = state["prs"][PR]
        self.assertEqual(pr["state"], "merged")
        self.assertEqual(pr["merged"]["seen"], ["git", "host"])
        self.assertEqual(pr["merged"]["commit"], "1a2b3c4d")
        self.assertEqual(state["branches"][BRANCH]["deleted"]["seen"], ["host"])

    def test_tasks_and_verify(self):
        b = Builder()
        b.add("task.created", SAMPLES["task.created"])
        b.add("task.created", {"task": TASK2, "slice": SLICE, "label": "Old step"})
        b.add("task.ticked", {"task": TASK, "seen": "walk"})
        b.add("task.unticked", {"task": TASK})
        b.add("task.ticked", {"task": TASK})
        b.add("verify.recorded", SAMPLES["verify.recorded"])
        b.add("task.removed", SAMPLES["task.removed"])
        b.add("task.changed", {"task": TASK, "links": [DECISION]})
        tasks = b.state()["tasks"]
        self.assertTrue(tasks[TASK]["done"])
        self.assertEqual(tasks[TASK]["verify"]["result"], "verified")
        self.assertEqual(tasks[TASK]["links"], [DECISION])
        self.assertEqual(tasks[TASK2]["removed"]["replaced_by"], TASK)

    def test_identity_renames_keep_the_id(self):
        b = Builder()
        b.add("slice.created", SAMPLES["slice.created"])
        b.add("task.created", SAMPLES["task.created"])
        b.add("item.renamed", {"item": SLICE, "label": "Feed intake v2"})
        b.add("item.renamed", SAMPLES["item.renamed"])
        state = b.state()
        self.assertEqual(state["slices"][SLICE]["label"], "Feed intake v2")
        self.assertEqual(state["tasks"][TASK]["label"], "Write the feed runbook")
        self.assertEqual(state["labels"][TASK], "Write the feed runbook")

    def test_questions_link_by_id_and_old_answers_still_load(self):
        b = Builder()
        b.add("note.added", note_event(1)["data"])
        b.add("question.opened", SAMPLES["question.opened"])
        b.add("answer.matched", {"note": "2026-11-25-outbound-channel", "passage": "p-001", "question": QUESTION})
        state = b.state()
        self.assertEqual(state["questions"][QUESTION]["status"], "open")
        self.assertEqual(len(state["questions"][QUESTION]["matches"]), 1)
        self.assertEqual(state["answers"], [])
        b.add("question.answered", SAMPLES["question.answered"])
        b.add("answer.matched", {"note": "2026-11-25-outbound-channel", "passage": "p-001",
                                 "spec": "feed-intake", "question": "Which header does person A send?"})
        state = b.state()
        self.assertEqual(state["questions"][QUESTION]["status"], "answered")
        self.assertEqual(state["questions"][QUESTION]["answer"], "CSV")
        self.assertEqual(state["answers"][0]["spec"], "feed-intake")

    def test_approvals(self):
        b = Builder()
        b.add("approval.requested", SAMPLES["approval.requested"])
        self.assertIsNone(b.state()["approvals"][APPROVAL]["recorded"])
        b.add("approval.recorded", SAMPLES["approval.recorded"])
        self.assertEqual(b.state()["approvals"][APPROVAL]["recorded"]["role"], "reviewer")

    def test_claims_expire_without_a_clean_up_event_and_renew(self):
        b = Builder()
        b.add("claim.taken", SAMPLES["claim.taken"])
        state = b.state()
        self.assertIn(CLAIM, active_claims(state, "2026-12-09T01:00:00Z"))
        self.assertNotIn(CLAIM, active_claims(state, "2026-12-09T02:00:01Z"))
        b.add("claim.taken", {**SAMPLES["claim.taken"], "until": "2026-12-09T04:00:00Z"})
        state = b.state()
        self.assertIn(CLAIM, active_claims(state, "2026-12-09T03:00:00Z"))
        self.assertNotIn("id-clash", [row["code"] for row in lint_events(b.events)])
        b.add("claim.released", SAMPLES["claim.released"])
        self.assertEqual(active_claims(b.state(), "2026-12-09T03:00:00Z"), {})

    def test_todos(self):
        b = Builder()
        b.add("todo.added", SAMPLES["todo.added"])
        b.add("todo.closed", SAMPLES["todo.closed"])
        self.assertEqual(b.state()["todos"][TODO]["closed"]["why"], "asked")

    def test_stage_needs_another_look_names_the_decision_that_moved(self):
        b = Builder()
        b.add("design.opened", SAMPLES["design.opened"])
        b.add("stage.defined", {**SAMPLES["stage.defined"], "reads": [DECISION, "D-0001"]})
        self.assertEqual(b.state()["stages"][STAGE]["state"], "open")
        b.add("stage.settled", SAMPLES["stage.settled"])
        self.assertEqual(b.state()["stages"][STAGE]["state"], "settled")
        b.add("decision.superseded", {"decision": "D-0001", "by": "D-0002"})
        stage = b.state()["stages"][STAGE]
        self.assertEqual(stage["state"], "needs-look")
        self.assertEqual(stage["needs_look"], ["D-0001"])
        b.add("stage.settled", SAMPLES["stage.settled"])
        # A rename changes the label only; it no longer reopens a stage (2.0.0-alpha.16).
        b.add("item.renamed", {"item": DECISION, "label": "Retention choice"})
        stage = b.state()["stages"][STAGE]
        self.assertEqual((stage["state"], stage["needs_look"]), ("settled", []))
        # Derived only: no event type writes a stage state.
        self.assertNotIn("stage.moved", TYPES)


class Lint(unittest.TestCase):
    def test_an_item_created_twice_is_a_clash(self):
        b = Builder()
        b.add("task.created", SAMPLES["task.created"])
        b.add("task.created", {**SAMPLES["task.created"], "label": "Other branch"})
        self.assertIn("id-clash", [row["code"] for row in lint_events(b.events)])


if __name__ == "__main__":
    unittest.main()
