"""Per-spec generated views in each spec folder, ``<content root>/specs/<slug>/`` (2.0.0-alpha.12, placements 1
and 2; content root 2.0.0-alpha.25).

- ``tasks.md``: one checkbox line per task, with its id in a comment, then
  each task's waits and branch. A tick or a new label on a task line is picked
  up as a hand edit (``crav1_2.hand_edits``).
- ``verify.md``: each task's last verify result.
- ``status.md``: branches and pull requests, open questions with answers,
  approvals, and claims for the spec. It is the branch-state report, and its first line under the title is
  the feature-and-spec reminder (2.0.0-alpha.31).
- ``work-item.md`` (2.0.0-alpha.45, C107): the spec's feature on Azure Boards and its tasks' child items, from
  ``workitem.linked``; the latest link wins. Written only once the spec has a linked feature. Its first body line
  is ``Work item: <id>``, which the commit mention reads. A hand-written one is replaced on the next view run.

``spec.md`` is authored only: problem, goals, acceptance checks, constraints.
It links to status.md and never holds state, so its fingerprint
(``spec_fingerprint``) moves only when intent changes, never on a merge, a
tick, or a claim. Inside a spec's own views the short form (``T3 Write the
runbook``) is enough; breadcrumbs are for cross-spec lists.
"""

from __future__ import annotations

import hashlib
import re

from crav1_2 import view_model as vm
from crav1_2.ids import handle
from crav1_2.names import SPECS_DIR
from crav1_2.words import REMINDER

STATUS_LINK = "Status: [status.md](status.md) (generated: branches, pull requests, open questions, approvals, claims)"
TASK_LINE = re.compile(r"^- \[(?P<box>[ xX])\] (?P<rest>.*?)\s*<!-- (?P<id>[a-z]+_[0-9A-HJKMNP-TV-Z]{26}) -->\s*$")
# Sections and lines of a 1.x spec.md that are state, not intent. They are views in 2.0.
_STATE_SECTIONS = ("open questions", "approval needed", "branches")
_STATE_LINE = re.compile(r"^\s*(?:[-*]\s*)?(?:Status:|Branches?:|Match Branch:|Approved:|Merged:|PR:)", re.I)


def _cell(text: object) -> str:
    return str(text or "").replace("|", "\\|")


def task_line(handle_text: str, task: dict, label: str) -> str:
    box = "x" if task.get("done") else " "
    return f"- [{box}] {handle_text} {label} <!-- {task['task']} -->"


def render_tasks(state: dict, slice_rec: dict) -> str:
    handles = vm.task_handles(state)
    branches = vm.task_branch(state)
    tasks = [task for task in vm.slice_tasks(state, slice_rec["slice"]) if not task.get("removed")]
    lines = [f"# Tasks: {vm.label(state, slice_rec['slice'])}", ""]
    if not tasks:
        lines.append("(none)")
        return "\n".join(lines) + "\n"
    for task in tasks:
        lines.append(task_line(handles[task["task"]], task, vm.label(state, task["task"])))
    lines += ["", "## Order and branches", "", "| Task | Waits on | Branch |", "| --- | --- | --- |"]
    for task in tasks:
        waits = ", ".join(handles.get(dep, handle(dep)) for dep in task.get("after_tasks") or []) or "none"
        branch = branches.get(task["task"])
        lines.append(f"| {handles[task['task']]} | {waits} | {_cell(branch['name']) if branch else '(no branch)'} |")
    return "\n".join(lines) + "\n"


# The verify.md columns since 2.0.0-alpha.24. A verify.md without them was built by an older engine: the
# hand-edit scan leaves it to the rebuild instead of reading the new columns as a hand edit.
VERIFY_COLUMNS = "| Task | Result | How | Date | Status | Unit |"


def render_verify(state: dict, slice_rec: dict) -> str:
    """Each task's last verify result, and since 2.0.0-alpha.24 its status word, dependency note and unit status.

    The status words come from the log the view was built from (``state["log_events"]``, which ``view_state``
    and the hand-edit base attach). The acceptance items no open task names come from the slice's spec.md
    (``state["acceptance"]``, which ``view_state`` reads and the hand-edit base reuses) and are listed after the
    TL;DR as ``verify show`` lists them; a slice with no spec.md gets no such line. The same log and the same
    spec.md give the same bytes on every machine.
    """
    from crav1_2.verify import counts_line, no_task, no_task_line, task_rows  # noqa: PLC0415

    lines = [f"# Verify: {vm.label(state, slice_rec['slice'])}", ""]
    rows = task_rows(state, slice_rec["slice"], state.get("log_events") or [])
    missing = no_task((state.get("acceptance") or {}).get(slice_rec.get("slug")), state, rows)
    if not rows:
        lines.append("(none)")
        if missing:
            lines += ["", no_task_line(missing)]
        return "\n".join(lines) + "\n"
    lines.append(counts_line(rows))
    if missing:
        lines += ["", no_task_line(missing)]
    lines += ["", VERIFY_COLUMNS, "| --- | --- | --- | --- | --- | --- |"]
    for row in rows:
        verify = (state.get("tasks") or {}).get(row["task"], {}).get("verify") or {}
        name = f"{row['handle']} {row['label']}"
        status = "; ".join([row["text"], *row["notes"]])
        lines.append(
            f"| {_cell(name)} | {verify.get('result', 'not yet')} | {_cell(verify.get('how', ''))} | "
            f"{vm.day(verify.get('at'))} | {_cell(status)} | {_cell(row['unit']['text'])} |"
        )
    return "\n".join(lines) + "\n"


def render_status(state: dict, slice_rec: dict) -> str:
    sid = slice_rec["slice"]
    handles = vm.task_handles(state)
    ours = {task["task"] for task in vm.slice_tasks(state, sid)}
    # The status page is the branch-state report (C036). The reminder is its first line under the title
    # (2.0.0-alpha.31); it never goes into the spec, the plan or any outside text.
    lines = [f"# Status: {vm.label(state, sid)}", "", REMINDER, ""]
    # A parked or retired spec says so at the top, and a spec others were merged into lists them
    # (2.0.0-alpha.32). An active spec with nothing merged into it shows neither line.
    from crav1_2 import spec_lifecycle  # noqa: PLC0415  the fold imports this module's neighbours

    for line in (spec_lifecycle.state_line(state, slice_rec.get("slug") or ""),
                 spec_lifecycle.merged_line(state, sid)):
        if line:
            lines += [line, ""]
    lines += ["## Branches and pull requests", ""]
    branches = [rec for rec in (state.get("branches") or {}).values() if rec.get("slice") == sid]
    branches.sort(key=lambda rec: (rec.get("at", ""), rec["branch"]))
    prs = vm.branch_prs(state)
    if branches:
        lines += ["| Branch | Tasks | Pull request | State |", "| --- | --- | --- | --- |"]
        for rec in branches:
            tasks = ", ".join(handles.get(task, handle(task)) for task in rec.get("tasks") or []) or "none"
            mine = prs.get(rec["branch"], [])
            if not mine:
                pr_text, pr_state = "none", "deleted" if rec.get("deleted") else "no pull request yet"
            else:
                last = mine[-1]
                pr_text = f"{last.get('number')} into {_cell(last.get('into'))}"
                pr_state = vm.pr_state(last)
            lines.append(f"| {_cell(rec.get('name'))} | {tasks} | {pr_text} | {_cell(pr_state)} |")
    else:
        lines.append("(none)")
    questions = [rec for rec in (state.get("questions") or {}).values() if rec.get("slice") == sid]
    questions.sort(key=lambda rec: (rec.get("at", ""), rec["question"]))
    lines += ["", "## Open questions", ""]
    still = [rec for rec in questions if rec.get("status") != "answered"]
    for rec in still:
        lines.append(f"- {handle(rec['question'])} {vm.label(state, rec['question'], rec.get('text'))}")
        for match in rec.get("matches") or []:
            lines.append(f"  - A passage may answer it: {match.get('note')}#{match.get('passage')}")
    if not still:
        lines.append("(none)")
    lines += ["", "## Answered questions", ""]
    answered = [rec for rec in questions if rec.get("status") == "answered"]
    for rec in answered:
        lines.append(f"- {handle(rec['question'])} {vm.label(state, rec['question'], rec.get('text'))}")
        lines.append(f"  - Answer: {rec.get('answer')}")
    if not answered:
        lines.append("(none)")
    lines += ["", "## Approvals", ""]
    approvals = [rec for rec in (state.get("approvals") or {}).values()
                 if rec.get("slice") == sid or set(rec.get("holds") or []) & ours]
    approvals.sort(key=lambda rec: (rec.get("at", ""), rec["approval"]))
    for rec in approvals:
        holds = ", ".join(handles.get(task, handle(task)) for task in rec.get("holds") or []) or "nothing"
        done = rec.get("recorded")
        word = f"approved {vm.day(done.get('at'))}" if done else "waiting"
        lines.append(f"- {handle(rec['approval'])} {rec.get('role', '')}: {word} · holds {holds}")
    if not approvals:
        lines.append("(none)")
    lines += ["", "## Claims", ""]
    claims = [rec for rec in (state.get("claims") or {}).values()
              if not rec.get("released") and set(rec.get("tasks") or []) & ours]
    claims.sort(key=lambda rec: (rec.get("at", ""), rec["claim"]))
    names = state.get("branches") or {}
    for rec in claims:
        tasks = ", ".join(handles.get(task, handle(task)) for task in rec.get("tasks") or [])
        branch = (names.get(rec.get("branch")) or {}).get("name") or handle(rec.get("branch", ""))
        lines.append(f"- {branch}: {tasks} · {rec.get('owner')} · until {rec.get('until')}")
    if not claims:
        lines.append("(none)")
    return "\n".join(lines) + "\n"


WORK_ITEM_LINE = "Work item: {id}"


def work_item_links(state: dict, slice_id: str) -> dict:
    """The spec's latest links on the board (2.0.0-alpha.45): {"feature": link or None, "tasks": {task: link}}."""
    rec = (state.get("workitems") or {}).get(slice_id) or {}
    return {"feature": rec.get("feature"), "tasks": dict(rec.get("tasks") or {})}


def render_work_item(state: dict, slice_rec: dict) -> str:
    """``work-item.md`` (2.0.0-alpha.45, C107): the spec's feature on the board, then its tasks' child items.

    Its first body line is ``Work item: <id>``, the line the commit mention reads. The latest link wins.
    """
    links = work_item_links(state, slice_rec["slice"])
    feature = links["feature"] or {}
    handles = vm.task_handles(state)
    lines = [WORK_ITEM_LINE.format(id=feature.get("workitem")), "",
             f"# Work items: {vm.label(state, slice_rec['slice'])}", "",
             f"The feature on Azure Boards, linked {vm.day(feature.get('at'))}.", "",
             "## Child items", ""]
    tasks = [(task, link) for task, link in links["tasks"].items()]
    tasks.sort(key=lambda pair: (handles.get(pair[0], handle(pair[0])), pair[0]))
    if tasks:
        lines += ["| Task | Work item | Linked |", "| --- | --- | --- |"]
        for task, link in tasks:
            lines.append(f"| {handles.get(task, handle(task))} {_cell(vm.label(state, task))} | {link['workitem']} | "
                         f"{vm.day(link.get('at'))} |")
    else:
        lines.append("(none)")
    return "\n".join(lines) + "\n"


RENDER = {"tasks.md": render_tasks, "verify.md": render_verify, "status.md": render_status,
          "work-item.md": render_work_item}
# A view written only when the spec has what it shows (2.0.0-alpha.45): work-item.md once a feature is linked.
_ONLY_WHEN = {"work-item.md": lambda state, rec: bool(work_item_links(state, rec["slice"])["feature"])}


def spec_bodies(state: dict) -> dict[str, str]:
    """<content root>/specs/<slug>/<view> -> body (no header) for every slice in the log."""
    out = {}
    for slug, rec in sorted(vm.slices_by_slug(state).items()):
        for name, render in RENDER.items():
            if name in _ONLY_WHEN and not _ONLY_WHEN[name](state, rec):
                continue
            out[f"{SPECS_DIR}/{slug}/{name}"] = render(state, rec)
    return out


def intent_text(spec_text: str) -> str:
    """spec.md without its state: the status link, Branches, Match Branch, Approved lines, and state sections."""
    kept = []
    skipping = False
    for line in spec_text.replace("\r\n", "\n").split("\n"):
        heading = re.match(r"^(#{2,6})\s+(.*?)\s*$", line)
        if heading:
            skipping = heading.group(2).strip().lower() in _STATE_SECTIONS
            if skipping:
                continue
        if skipping or _STATE_LINE.match(line):
            continue
        kept.append(line.rstrip())
    text = "\n".join(kept)
    return re.sub(r"\n{3,}", "\n\n", text).strip() + "\n"


def spec_fingerprint(spec_text: str) -> str:
    """16 hex of SHA-256 over the spec's intent. A merge, a tick, or a claim never moves it."""
    return hashlib.sha256(intent_text(spec_text).encode("utf-8")).hexdigest()[:16]
