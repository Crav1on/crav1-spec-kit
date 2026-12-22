"""Named event-log fixtures for the ready check on the folded log (2.0.0-alpha.34).

Each fixture is the event log of one synthetic 2.0 spec: {"slug", "events": [(type, data, for), ...], "expect"}.
The old 1.x parity fixtures (``ready_fixtures.py``) pinned the Run next and the buckets of each rule the 2.0 check
keeps; the same facts are written here as events, so ``test_ready_events`` can check the same answer comes back
from the log alone. Ids are fresh per import; the logic never reads them. Every name is a sample.
"""

from __future__ import annotations

import json
from pathlib import Path

from support import temp_dir, ulid_n

from crav1_2.ids import new_id
from crav1_2.paths import PROJECT_DIR

A, B = "person A", "person B"
NOW = "2026-12-01T12:00:00Z"
UNTIL = "2999-12-10T12:00:00Z"


class Log:
    """A small writer for one spec's events: tasks by handle, branches and pull requests by name."""

    def __init__(self, slug: str, by: str = A):
        self.slug, self.by, self.events = slug, by, []
        self.slice = new_id("slice")
        self.tasks: dict[str, str] = {}
        self.branches: dict[str, str] = {}
        self.prs: dict[int, str] = {}
        self.add("slice.created", {"slice": self.slice, "slug": slug, "label": slug.replace("-", " ")})

    def add(self, kind: str, data: dict, by: str | None = None) -> "Log":
        self.events.append((kind, data, by or self.by))
        return self

    def task(self, handle: str, label: str, after: tuple[str, ...] = (), step: str | None = None) -> "Log":
        self.tasks[handle] = new_id("task")
        data = {"task": self.tasks[handle], "slice": self.slice, "label": label}
        if after:
            data["after_tasks"] = [self.tasks[item] for item in after]
        if step:
            data["step"] = step  # the spec step the task builds (2.0.0-alpha.35)
        return self.add("task.created", data)

    def question(self, text: str, who: str | None = None) -> str:
        """One open question on the spec (2.0.0-alpha.35); it holds nothing until ``hold``."""
        question = new_id("question")
        self.add("question.opened", {"question": question, "slice": self.slice, "text": text,
                                     **({"who": who} if who else {})})
        return question

    def hold(self, question: str, scope: str = "full", waits_for: str | None = None) -> "Log":
        return self.add("question.held", {"question": question, "scope": scope,
                                          **({"waits_for": waits_for} if waits_for else {})})

    def unhold(self, question: str, how: str = "lifted") -> "Log":
        return self.add("question.unheld", {"question": question, "how": how})

    def branch(self, name: str, handles: tuple[str, ...], base: str = "main", by: str | None = None) -> "Log":
        self.branches[name] = new_id("branch")
        return self.add("branch.created", {"branch": self.branches[name], "name": name, "base": base,
                                           "slice": self.slice, "tasks": [self.tasks[h] for h in handles]}, by)

    def pr(self, number: int, branch: str, into: str = "main", release: bool = False) -> "Log":
        self.prs[number] = new_id("pr")
        data = {"pr": self.prs[number], "number": number, "branch": self.branches[branch], "into": into}
        if release:
            data["release"] = True
        return self.add("pr.opened", data)

    def merged(self, number: int) -> "Log":
        return self.add("pr.merged", {"pr": self.prs[number], "commit": "a1b2c3d", "on": NOW, "seen": "host"})

    def tick(self, handle: str) -> "Log":
        return self.add("task.ticked", {"task": self.tasks[handle]})

    def verify(self, handle: str, result: str = "verified") -> "Log":
        return self.add("verify.recorded", {"task": self.tasks[handle], "result": result, "how": "unit tests"})

    def approval(self, role: str, handles: tuple[str, ...]) -> str:
        approval = new_id("approval")
        self.add("approval.requested", {"approval": approval, "role": role,
                                        "holds": [self.tasks[h] for h in handles], "slice": self.slice})
        return approval

    def cleared(self, approval: str, role: str) -> "Log":
        return self.add("approval.recorded", {"approval": approval, "role": role})

    def claim(self, branch: str, handles: tuple[str, ...], owner: str) -> "Log":
        return self.add("claim.taken", {"claim": new_id("claim"), "branch": self.branches[branch],
                                        "tasks": [self.tasks[h] for h in handles], "owner": owner, "until": UNTIL},
                        by=owner)

    def finding(self, text: str, blocks: bool = True, state: str = "kept") -> "Log":
        review = new_id("review")
        self.add("review.ran", {"review": review, "check": "architecture", "target": "spec", "ref": self.slug,
                                "agent": "architecture-reviewer"})
        data = {"finding": new_id("finding"), "review": review, "severity": "blocker", "text": text, "state": state}
        if blocks:
            data["blocks"] = "plan"
        return self.add("finding.recorded", data)


def write_log(project: Path, *logs: Log) -> None:
    path = project / PROJECT_DIR / "events.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    start = len(path.read_text(encoding="utf-8").splitlines()) if path.is_file() else 0
    lines = []
    for log in logs:
        for kind, data, by in log.events:
            n = start + len(lines) + 1
            lines.append(json.dumps({"v": 1, "id": ulid_n(n), "at": f"2026-11-26T10:{n // 60:02d}:{n % 60:02d}Z",
                                     "by": "engine", "for": by, "run": "s-0001", "type": kind, "data": data}))
    with path.open("a", encoding="utf-8") as handle:
        handle.write("".join(line + "\n" for line in lines))


def make_project(fixture: dict) -> Path:
    project = temp_dir()
    write_log(project, fixture["log"])
    return project


def _fixture(log: Log, expect: dict, user: str = A) -> dict:
    return {"slug": log.slug, "log": log, "user": user, "expect": expect}


def build_all() -> dict[str, dict]:
    """Fresh fixtures (new ids each call). Run next starts are the old parity fixtures' answers."""
    out = {}

    # All ready: one task done, two can start, one waits in order (old ALL_READY).
    log = Log("sample-all-ready")
    log.task("T1", "Store the orders").task("T2", "Read the feed").task("T3", "Send the receipt")
    log.task("T4", "Report the import", after=("T3",)).tick("T1").verify("T1")
    out["all_ready"] = _fixture(log, {"result": "ready", "run_next": "Run next:\n2 tasks can start.",
                                      "buckets": {"T1": "done", "T2": "ready", "T3": "ready",
                                                  "T4": "waits-in-order"},
                                      "reasons": {"T4": "waits on T3 (recorded)"}})

    # A task with no after waits on nothing, even when it comes last (A5 P17).
    log = Log("sample-no-after")
    log.task("T1", "Store the orders").task("T2", "Read the feed").task("T3", "Report the import")
    out["no_after"] = _fixture(log, {"result": "ready", "run_next": "Run next:\n3 tasks can start.",
                                     "buckets": {"T1": "ready", "T2": "ready", "T3": "ready"}})

    # Merge wait: T1 built with PR 41 open, T2 after it is held, T3 starts (old MERGE_WAIT).
    log = Log("sample-merge-wait")
    log.task("T1", "Store the orders").task("T2", "Read the feed", after=("T1",)).task("T3", "Send the receipt")
    log.branch("feat/sample-store", ("T1",)).pr(41, "feat/sample-store")
    out["merge_wait"] = _fixture(log, {"result": "ready-partial", "run_next": "Run next:\n1 task can start.",
                                       "buckets": {"T1": "waiting", "T2": "waiting", "T3": "ready"},
                                       "reasons": {"T1": "waits for PR 41 to merge",
                                                   "T2": "held, waits on PR 41 to merge (T1, recorded)"}})

    # Approvals: T2 waits on a security yes, T3 after it is held too, T1 starts (old APPROVAL).
    log = Log("sample-approval")
    log.task("T1", "Store the orders").task("T2", "Open the firewall").task("T3", "Read the feed", after=("T2",))
    log.approval("security", ("T2",))
    out["approval"] = _fixture(log, {"result": "ready-partial", "run_next": "Run next:\n1 task can start.",
                                     "buckets": {"T1": "ready", "T2": "waiting", "T3": "waiting"},
                                     "reasons": {"T2": "approval needed by security (recorded)",
                                                 "T3": "held, waits on T2 (recorded)"},
                                     "who": {"T2": "security", "T3": "security"}})

    # Cleared: the same approval with its recorded yes holds nothing (1.x `Cleared:`).
    log = Log("sample-cleared")
    log.task("T1", "Store the orders").task("T2", "Open the firewall").task("T3", "Read the feed", after=("T2",))
    log.cleared(log.approval("security", ("T2",)), "security")
    out["cleared"] = _fixture(log, {"result": "ready", "run_next": "Run next:\n2 tasks can start.",
                                    "buckets": {"T1": "ready", "T2": "ready", "T3": "waits-in-order"}})

    # Release gate: T2 waits for the first release and a prod yes; T1 starts.
    log = Log("sample-release-gate")
    log.task("T1", "Store the orders").task("T2", "Switch the production feed")
    log.approval("release", ("T2",))
    out["release_gate"] = _fixture(log, {"result": "ready-partial", "run_next": "Run next:\n1 task can start.",
                                         "buckets": {"T1": "ready", "T2": "waiting"},
                                         "reasons": {"T2": "waits for the first release and a prod yes"}})

    # Claims: person B's claim holds T1; person A's own claim on T2 does not (old OWN_CLAIM and claims).
    log = Log("sample-claims")
    log.task("T1", "Store the orders").task("T2", "Read the feed").task("T3", "Send the receipt")
    log.branch("feat/sample-theirs", ("T1",), by=B).branch("feat/sample-mine", ("T2",))
    log.claim("feat/sample-theirs", ("T1",), B).claim("feat/sample-mine", ("T2",), A)
    out["claims"] = _fixture(log, {"result": "ready-partial", "run_next": "Run next:\n2 tasks can start.",
                                   "buckets": {"T1": "waiting", "T2": "ready", "T3": "ready"},
                                   "reasons": {"T1": f"claimed by {B} until {UNTIL}"}})

    # Same branch: T5 verified on feat/sample-feed with PR 41 open; T7 on the same branch counts it settled.
    log = Log("sample-same-branch")
    log.task("T1", "Store the orders").task("T2", "Read the feed", after=("T1",))
    log.branch("feat/sample-feed", ("T1", "T2")).verify("T1").pr(41, "feat/sample-feed")
    out["same_branch"] = _fixture(log, {"result": "not-ready",
                                        "run_next": "Run next:\nNothing can start yet.",
                                        "buckets": {"T1": "waiting", "T2": "waiting"},
                                        "reasons": {"T1": "verified on feat/sample-feed, waits for PR 41 to merge"}})

    # Merged outside the walk: PR 41 merged, so its task is done and the one after it starts (old MERGED_OUTSIDE).
    log = Log("sample-merged")
    log.task("T1", "Store the orders").task("T2", "Read the feed", after=("T1",))
    log.branch("feat/sample-store", ("T1",)).pr(41, "feat/sample-store").merged(41)
    out["merged"] = _fixture(log, {"result": "ready", "run_next": "Run next:\n1 task can start.",
                                   "buckets": {"T1": "done", "T2": "ready"}})

    # Merge deadlock: T2 on feat/sample-base waits on T1, whose branch is stacked on feat/sample-base.
    log = Log("sample-deadlock")
    log.task("T1", "Read the feed").task("T2", "Store the orders", after=("T1",)).task("T3", "Send the receipt")
    log.branch("feat/sample-base", ("T2",)).branch("feat/sample-top", ("T1",), base="feat/sample-base")
    log.pr(42, "feat/sample-top", into="feat/sample-base")
    out["deadlock"] = _fixture(log, {"result": "not-ready", "run_next": "Run next:\n1 task can start.",
                                     "buckets": {"T1": "waiting", "T2": "blocked", "T3": "ready"}})

    # Branches in a loop: their bases point at each other, so their tasks are blocked; T3 starts (old BRANCH_LOOP).
    log = Log("sample-loop")
    log.task("T1", "Store the orders").task("T2", "Read the feed").task("T3", "Send the receipt")
    log.branch("feat/sample-one", ("T1",), base="feat/sample-two")
    log.branch("feat/sample-two", ("T2",), base="feat/sample-one")
    out["loop"] = _fixture(log, {"result": "ready-partial", "run_next": "Run next:\n1 task can start.",
                                 "buckets": {"T1": "blocked", "T2": "blocked", "T3": "ready"}})

    # Tasks whose after waits loop are blocked; the others start (old ORDER_PROBLEMS, cycle part).
    log = Log("sample-cycle")
    log.task("T1", "Store the orders").task("T2", "Read the feed", after=("T1",)).task("T3", "Send the receipt")
    log.add("task.changed", {"task": log.tasks["T1"], "after_tasks": [log.tasks["T2"]]})
    out["cycle"] = _fixture(log, {"result": "not-ready", "run_next": "Run next:\n1 task can start.",
                                  "buckets": {"T1": "blocked", "T2": "blocked", "T3": "ready"},
                                  "reasons": {"T1": "cycle T1 → T2 → T1 (recorded)"}})

    # A done task whose verify failed needs verify and is not offered (old NO_PLAN / BROKEN_SIDE_FILES verify part).
    log = Log("sample-needs-verify")
    log.task("T1", "Store the orders").task("T2", "Read the feed").tick("T1").verify("T1", "failed")
    out["needs_verify"] = _fixture(log, {"result": "ready-partial", "run_next": "Run next:\n1 task can start.",
                                         "buckets": {"T1": "needs-verify", "T2": "ready"}})

    # A dependency verified on the same branch counts as done for its sibling (old SAME_BRANCH, settled part).
    log = Log("sample-settled")
    log.task("T1", "Store the orders").task("T2", "Read the feed", after=("T1",))
    log.branch("feat/sample-feed", ("T1", "T2")).verify("T1")
    out["settled"] = _fixture(log, {"result": "ready-partial", "run_next": "Run next:\n1 task can start.",
                                    "buckets": {"T1": "waiting", "T2": "ready"},
                                    "reasons": {"T1": "verified on feat/sample-feed, waits for its pull request "
                                                      "to merge"}})

    # A kept architecture finding that blocks the plan holds every open task.
    log = Log("sample-finding")
    log.task("T1", "Store the orders").task("T2", "Read the feed").tick("T2")
    log.finding("The store has no owner for retries.")
    out["finding"] = _fixture(log, {"result": "not-ready",
                                    "run_next": "Run next:\nA kept review finding blocks the plan.",
                                    "buckets": {"T1": "blocked", "T2": "done"}})

    # An open question with no hold blocks nothing (2.0.0-alpha.35, decision 42).
    log = Log("sample-question-open")
    log.task("T1", "Store the orders").task("T2", "Read the feed")
    log.question("Which window does partner B use?", who=B)
    out["question_no_hold"] = _fixture(log, {"result": "ready", "run_next": "Run next:\n2 tasks can start.",
                                             "buckets": {"T1": "ready", "T2": "ready"}})

    # A hold scoped to step S2 holds only the tasks of S2; it waits for its answer (1.x: a question hold waits).
    log = Log("sample-question-step")
    log.task("T1", "Store the orders", step="S1").task("T2", "Read the feed", step="S2")
    log.task("T3", "Report the import", after=("T2",), step="S1")
    held = log.question("Which window does partner B use?", who=B)
    log.hold(held, "S2")
    out["question_step"] = _fixture(log, {"result": "ready-partial", "run_next": "Run next:\n1 task can start.",
                                          "buckets": {"T1": "ready", "T2": "waiting", "T3": "waiting"},
                                          "reasons": {"T3": "held, waits on T2 (recorded)"}})
    return out
