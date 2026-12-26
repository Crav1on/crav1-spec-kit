"""The review-plan part (2.0.0-alpha.36, A5 D6, C075, C076, C079): the plan review's findings, one at a time.

The part runs the review skill's ``check-plan <slug>`` through ``critique packet`` and ``critique record``. Then:

- ``plan review <slug>`` (read-only) shows the first open finding of the latest plan reviews on the spec, with its
  place (``1 of 3``) and its card. A finding is open while it is kept, not closed, and not yet handled: no task
  links it (a patch below), and no ``part.reopened`` names it. One card per finding; never a batch.
- ``plan patch <slug> <FN> <patch> ... [yes]`` fixes one finding from the fixed plan patch catalog (C076), and
  nothing else:

  - ``split-task <T> into "<label>" "<label>"...``: new tasks in place of one; they keep its step, covers, checks
    and files, the first takes its waits, each next waits on the one before, and every task that waited on it
    waits on the last new one; the old task is removed with ``replaced_by``;
  - ``add-verify <T> <check>``: one more checks word (``event_types.CHECKS``);
  - ``add-wait <T> on <T>``: a wait on a real dependency; a cycle is refused;
  - ``fix-covers <T> <ids>``: the spec item or step ids the task proves, which the spec must have.

  Each patch writes ``task.created``/``task.changed``/``task.removed`` and one ``task.changed`` whose ``links``
  name the finding, so the walk moves on. A struck finding (``critique strike <FN> why "<why>"``) is handled too.
- A finding whose ``where`` starts with ``spec.md`` or ``spec:`` (then, maybe, a spec section) is tagged to the
  spec (C079):
  it is never patched in the plan. Its card names the ``part-reopen`` of the spec part that writes that section
  (``tighten`` when none is named), and the walk then continues from that part.
- A blocking finding (``blocks: plan``) holds planning through the ``question.held`` that ``critique record``
  wrote (2.0.0-alpha.35): ``plan check`` stops until the question is answered.
"""

from __future__ import annotations

from pathlib import Path

from crav1_2 import view_model as vm
from crav1_2 import words as wt
from crav1_2.errors import EngineError
from crav1_2.event_types import CHECKS
from crav1_2.ids import handle

FLOW = "tighten-and-plan"
# A finding is tagged to the spec when its where starts with one of these; a plan finding names a task or plan.md.
SPEC_TAGS = ("spec.md", "spec:", "spec ")
PATCHES = ("split-task", "add-verify", "add-wait", "fix-covers")
PATCH_HELP = {
    "split-task": 'split-task <T> into "<label>" "<label>"',
    "add-verify": "add-verify <T> <check>",
    "add-wait": "add-wait <T> on <T>",
    "fix-covers": "fix-covers <T> <ids>",
}
USAGE = "plan review <slug> | plan patch <slug> <FN> " + " | ".join(PATCH_HELP.values()) + " [yes]"


def _event(kind: str, data: dict, at_ms: int | None = None) -> dict:
    from crav1_2.schema import now_utc  # noqa: PLC0415
    from crav1_2.ulid import ulid  # noqa: PLC0415

    return {"v": 1, "id": ulid(at_ms), "at": now_utc(), "by": "engine", "type": kind, "data": data}


def plan_findings(state: dict, slug: str, events: list[dict]) -> list[dict]:
    """Every finding of a plan review of this spec that is not closed, in the order the reviews recorded them
    (the log position of each finding's first record: one run's findings share a time)."""
    first: dict[str, int] = {}
    for index, event in enumerate(events):
        if event.get("type") == "finding.recorded":
            first.setdefault((event.get("data") or {}).get("finding"), index)
    reviews = state.get("reviews") or {}
    out = []
    for rec in (state.get("findings") or {}).values():
        run = reviews.get(rec.get("review")) or {}
        if run.get("check") == "plan" and run.get("ref") == slug and not rec.get("missing") and not rec.get("closed"):
            out.append(rec)
    return sorted(out, key=lambda rec: (first.get(rec["finding"], len(events)), rec["finding"]))


def handled(state: dict, events: list[dict], rec: dict) -> str | None:
    """struck, fixed (a task links it) or reopened (a part.reopened names it), or None while it is open."""
    if rec.get("state") == "struck":
        return "struck"
    if any(rec["finding"] in (task.get("links") or []) for task in (state.get("tasks") or {}).values()):
        return "fixed"
    name = handle(rec["finding"])
    for event in events:
        if event.get("type") == "part.reopened" and name in str((event.get("data") or {}).get("reason", "")):
            return "reopened"
    return None


def spec_part(project: Path, rec: dict) -> str | None:
    """The spec part a spec-tagged finding goes back to, or None when the finding is about the plan."""
    from crav1_2.flows import load_clean  # noqa: PLC0415
    from crav1_2.flows import slug as slugify  # noqa: PLC0415

    where =" ".join(str(rec.get("where") or "").casefold().split())
    if not where.startswith(SPEC_TAGS):
        return None
    flow = load_clean(FLOW, project)
    parts = [part for part in flow["parts"] if any(item["kind"] == "spec" for item in part["writes"])]
    said = slugify(where)
    for part in parts:
        for item in part["writes"]:
            if item["kind"] == "spec" and slugify(item["target"]) in said:
                return part["id"]
    return parts[0]["id"] if parts else None


def _read(project: Path, slug: str) -> tuple[dict, list[dict]]:
    from crav1_2.fold import fold_events  # noqa: PLC0415
    from crav1_2.repo import read_events, require_init  # noqa: PLC0415
    from crav1_2.spec_lifecycle import inactive_problem  # noqa: PLC0415
    from crav1_2.spec_new import not_2_0_reason  # noqa: PLC0415

    require_init(project)
    events = read_events(project)
    state = fold_events(events)
    reason = not_2_0_reason(project, slug, state)
    if reason:
        raise EngineError(f"Refused: {reason}. review-plan reads only a 2.0 spec.")
    problem = inactive_problem(state, slug, "review-plan")
    if problem:
        raise EngineError(problem)
    return state, events


def open_findings(project: Path, slug: str) -> tuple[dict, list[dict], list[dict]]:
    state, events = _read(project, slug)
    every = plan_findings(state, slug, events)
    return state, every, [rec for rec in every if handled(state, events, rec) is None]


def _question_of(state: dict, rec: dict) -> dict | None:
    name = handle(rec["finding"])
    for question in (state.get("questions") or {}).values():
        if str(question.get("text", "")).startswith(f"Finding {name} blocks planning"):
            return question
    return None


def card(project: Path, slug: str, state: dict, rec: dict, place: int, count: int) -> dict:
    """The card of one finding: the catalog patches or the spec part, and strike, with the engine call of each."""
    name = handle(rec["finding"])
    where = f" ({rec['where']})" if rec.get("where") else ""
    head = f"Finding {place} of {count}: {name} [{rec['severity']}] {rec['text']}{where}"
    part = spec_part(project, rec)
    options = []
    if part:
        options.append({"word": "reopen-spec", "call": f"part-reopen {FLOW} {slug} {part} because finding {name}",
                        "says": f"Send it back to the spec part {part}; the walk continues from there "
                                "(Recommended)"})
    else:
        for patch in PATCHES:
            options.append({"word": patch, "call": f"plan patch {slug} {name} {PATCH_HELP[patch]}",
                            "says": {"split-task": "Split a task in two or more",
                                     "add-verify": "Add a verify kind to a task",
                                     "add-wait": "Add a wait on a real dependency",
                                     "fix-covers": "Fix what a task covers"}[patch]})
    options.append({"word": "strike", "call": f'critique strike {name} why "<why>"',
                    "says": "Strike it with a why; it stays on the log and can come back"})
    lines = [head]
    if part:
        lines.append(f"It names the spec, so it is fixed in the spec, not in the plan: part {part}.")
    question = _question_of(state, rec) if rec.get("blocks") == "plan" else None
    if question:
        lines.append(f"It blocks planning: question {handle(question['question'])} holds the plan until it is "
                     "answered.")
    lines += [f"- {option['word']}: {option['says']}. `{option['call']}`" for option in options]
    return {"finding": rec["finding"], "handle": name, "place": place, "count": count, "spec_part": part,
            "options": options, "text": "\n".join(lines) + "\n"}


def review_word(project: Path, args: list[str]) -> dict:
    """``plan review <slug>``: the first open finding and its card. Writes nothing."""
    if len(args) != 1:
        raise EngineError(f"Refused: plan review takes one spec slug. Words: `{USAGE}`.")
    slug = args[0]
    state, every, still = open_findings(project, slug)
    ran = any(run.get("check") == "plan" and run.get("ref") == slug for run in (state.get("reviews") or {}).values())
    if not ran:
        return {"wrote": False, "slug": slug, "next": None,
                "text": f"No plan review has run on {slug} yet. Wrote nothing.\n",
                "ending": wt.run_next("Review the plan with one fresh agent first:", "review", "check-plan", slug)}
    if not still:
        return {"wrote": False, "slug": slug, "next": None, "count": len(every),
                "text": f"Every plan finding on {slug} is fixed, struck or sent back to the spec "
                        f"({len(every)} in all). Wrote nothing.\n",
                "ending": wt.run_next("The plan review is walked. Finish the part and walk on:", "walk", None, slug)}
    place = len(every) - len(still) + 1
    shown = card(project, slug, state, still[0], place, len(every))
    return {"wrote": False, "slug": slug, "next": shown, "left": len(still),
            "text": shown["text"] + "One finding at a time: take this one, then run review-plan again. Wrote "
                                    "nothing.\n",
            "ending": wt.run_next("Fix this finding from the catalog, send it to the spec, or strike it:", "walk",
                                  "review-plan", slug)}


# The plan patch catalog (C076) ---------------------------------------------------------------------------------


def _task(state: dict, slug: str, ref: str) -> dict:
    slice_rec = vm.slices_by_slug(state).get(slug) or {}
    handles = vm.task_handles(state)
    for task in vm.slice_tasks(state, slice_rec.get("slice", "")):
        if ref in (task["task"], handles.get(task["task"])) and not task.get("removed"):
            return task
    raise EngineError(f"Refused: {ref} is not an open task of {slug}.")


def _link(task: dict, finding: str, data: dict | None = None) -> dict:
    links = list(task.get("links") or [])
    if finding not in links:
        links.append(finding)
    return {"task": task["task"], **(data or {}), "links": links}


def _split(state: dict, slug: str, task: dict, words: list[str], finding: str) -> tuple[list[dict], str]:
    import time  # noqa: PLC0415

    from crav1_2.ids import new_id  # noqa: PLC0415

    if not words or words[0] != "into" or len(words) < 3:
        raise EngineError('Refused: split-task <T> into "<label>" "<label>"....')
    labels = [" ".join(label.split()) for label in words[1:]]
    if any(not label or len(label) > 300 for label in labels) or len({lb.casefold() for lb in labels}) != len(labels):
        raise EngineError("Refused: each new task has its own one-line label.")
    slice_id = task["slice"]
    tasks = [rec for rec in vm.slice_tasks(state, slice_id) if not rec.get("removed")]
    taken = {vm.label(state, rec["task"]).strip().casefold() for rec in tasks if rec["task"] != task["task"]}
    for label in labels:
        if label.casefold() in taken:
            raise EngineError(f"Refused: {slug} already has a task \"{label}\".")
    base = int(time.time() * 1000)
    made, events, waits = [], [], list(task.get("after_tasks") or [])
    for offset, label in enumerate(labels):
        new = new_id("task", base + offset)
        data = {"task": new, "slice": slice_id, "label": label}
        if waits:
            data["after_tasks"] = waits
        data.update({key: task[key] for key in ("step", "covers", "checks", "files") if task.get(key)})
        events.append(_event("task.created", data, base + offset))
        made.append(new)
        waits = [new]
    for rec in tasks:
        if task["task"] in (rec.get("after_tasks") or []):
            after = []
            for dep in rec["after_tasks"]:
                dep = made[-1] if dep == task["task"] else dep
                if dep not in after:
                    after.append(dep)
            events.append(_event("task.changed", {"task": rec["task"], "after_tasks": after}))
    events.append(_event("task.removed", {"task": task["task"], "replaced_by": made[0]}))
    events.append(_event("task.changed", _link({"task": made[0]}, finding)))
    count = len(vm.slice_tasks(state, slice_id))
    names = [f"T{count + number}" for number in range(1, len(labels) + 1)]
    return events, f"split {vm.task_handles(state)[task['task']]} into " + ", ".join(
        f"{name} {label}" for name, label in zip(names, labels))


def _patch_events(project: Path, state: dict, slug: str, patch: str, words: list[str],
                  finding: str) -> tuple[list[dict], str]:
    from crav1_2.task_add import _cycle  # noqa: PLC0415

    if not words:
        raise EngineError(f"Refused: {patch} names a task first: `{PATCH_HELP[patch]}`.")
    task = _task(state, slug, words[0])
    name = vm.task_handles(state)[task["task"]]
    rest = words[1:]
    if patch == "split-task":
        return _split(state, slug, task, rest, finding)
    if patch == "add-verify":
        if len(rest) != 1 or rest[0] not in CHECKS:
            raise EngineError(f"Refused: add-verify takes one check from: {', '.join(CHECKS)}.")
        checks = list(task.get("checks") or [])
        if rest[0] in checks:
            raise EngineError(f"Refused: {name} already names {rest[0]}.")
        return [_event("task.changed", _link(task, finding, {"checks": checks + [rest[0]]}))], \
            f"add {rest[0]} to the checks of {name}"
    if patch == "add-wait":
        if len(rest) != 2 or rest[0] != "on":
            raise EngineError("Refused: add-wait <T> on <T>.")
        other = _task(state, slug, rest[1])
        after = list(task.get("after_tasks") or [])
        if other["task"] == task["task"] or other["task"] in after:
            raise EngineError(f"Refused: {name} already waits on {rest[1]}, or names itself.")
        trial = {**state, "tasks": {**state["tasks"], task["task"]: {**task, "after_tasks": after + [other["task"]]}}}
        if _cycle(trial, [task["task"]]):
            raise EngineError(f"Refused: {name} waiting on {rest[1]} would make a cycle.")
        return [_event("task.changed", _link(task, finding, {"after_tasks": after + [other["task"]]}))], \
            f"make {name} wait on {rest[1]}"
    if patch == "fix-covers":
        from crav1_2.plan import _items, _spec_text, spec_facts  # noqa: PLC0415
        from crav1_2.task_add import check_fields  # noqa: PLC0415
        from crav1_2.task_fields import split_words  # noqa: PLC0415

        covers = [item for word in rest for item in split_words(word)]
        check_fields({"covers": covers} if covers else {"covers": []})
        known = {item["id"] for item in _items(project, slug)}
        known |= {step["id"] for step in spec_facts(_spec_text(project, slug))["steps"]}
        unknown = [ref for ref in covers if ref not in known]
        if unknown:
            raise EngineError(f"Refused: the spec has no {', '.join(unknown)}.")
        return [_event("task.changed", _link(task, finding, {"covers": covers}))], \
            f"make {name} cover {', '.join(covers)}"
    raise EngineError(f"Refused: the plan patch catalog has {', '.join(PATCHES)}, and nothing else.")


def patch_word(project: Path, args: list[str]) -> dict:
    """``plan patch <slug> <FN> <patch> ... [yes]``: fix one finding from the catalog, after one yes."""
    from crav1_2.critique import _find  # noqa: PLC0415
    from crav1_2.plan import _views  # noqa: PLC0415
    from crav1_2.repo import append_events  # noqa: PLC0415

    words = list(args)
    yes = bool(words) and words[-1] == "yes"
    if yes:
        words.pop()
    if len(words) < 3:
        raise EngineError(f"Refused: plan patch takes a slug, a finding and a patch. Words: `{USAGE}`.")
    slug, ref, patch = words[0], words[1], words[2]
    state, events = _read(project, slug)
    rec = _find(state, ref)
    name = handle(rec["finding"])
    if rec["finding"] not in {item["finding"] for item in plan_findings(state, slug, events)}:
        raise EngineError(f"Refused: {name} is not a plan finding of {slug}.")
    done = handled(state, events, rec)
    if done:
        raise EngineError(f"Refused: {name} is already {done}.")
    part = spec_part(project, rec)
    if part:
        raise EngineError(f"Refused: {name} names the spec, so the plan is not patched for it. Send it back: "
                          f"`part-reopen {FLOW} {slug} {part} because finding {name}`.")
    if patch not in PATCHES:
        raise EngineError(f"Refused: the plan patch catalog has {', '.join(PATCHES)}, and nothing else.")
    found, what = _patch_events(project, state, slug, patch, words[3:], rec["finding"])
    # C095: a task someone else claimed is left unchanged by a plan rewrite (no renumber, reorder, rewrite or
    # removal). Your own claim does not stop it: the patch is the one edit you saw on its card.
    from crav1_2 import claims as cl  # noqa: PLC0415
    from crav1_2.repo import git_user  # noqa: PLC0415

    touched = [event["data"]["task"] for event in found if event["type"] in ("task.changed", "task.removed")
               and event["data"]["task"] in (state.get("tasks") or {})]
    claimed = cl.claimed_tasks(state, touched, git_user(project))
    if claimed:
        handles = vm.task_handles(state)
        kept = ", ".join(sorted({f"{handles.get(task, task)} (claimed by {item.get('owner')} until "
                                 f"{item.get('until')})" for task, item in claimed}))
        raise EngineError(f"Refused: the patch would change a claimed task, which is kept as it is: {kept}. Nothing "
                          f"was written. Ask them to release it (`claim release {slug} branch <name>`), or wait for "
                          "its claim to end.")
    if not yes:
        return {"wrote": False, "slug": slug, "finding": rec["finding"], "patch": patch,
                "text": f"Would {what} for finding {name}, and link the finding to the task. Would append "
                        + ", ".join(event["type"] for event in found) + ". Wrote nothing.\n",
                "ending": wt.run_next("Say yes to make exactly this patch; the skill adds yes to the same words:",
                                      "walk", "review-plan", slug)}
    append_events(project, found)
    views = _views(project, slug)
    return {"wrote": True, "slug": slug, "finding": rec["finding"], "patch": patch, "views": views,
            "appended": [event["type"] for event in found],
            "text": f"Did: {what} for finding {name}.\n",
            "ending": wt.run_next("Take the next finding, one at a time:", "walk", "review-plan", slug)}
