"""The ``plan`` engine word (2.0.0-alpha.36, Walk III): ``make-plan`` in the walk.

- ``plan check <slug>`` (C068) stops when the spec has no primary user, no v0, no non-goals, or is not an active
  2.0 spec (``spec_new.is_2_0_spec``, ``spec_lifecycle.is_active``), and names each thing that is missing. A held
  question that blocks planning (a ``blocks: plan`` finding, alpha.33 and alpha.35) stops it too. Writes nothing.
- ``plan missed <slug>`` is the what-have-I-missed check (A5 D7). It runs before tasks are cut, inside
  ``plan write`` too, and its points go to the user: acceptance items and spec steps no task covers, open
  questions, and the skill's own points. Writes nothing.
- ``plan write <slug> [yes]`` (C069 to C071) reads one JSON object on stdin::

      {"plan": {"constraints": ["..."], "approach": ["..."], "risks": ["..."]},
       "linter": "the repo's linter, one word",
       "missed": ["a point the worker found"],
       "tasks": [{"label": "...", "step": "S1", "covers": ["AC1"], "checks": ["lint", "unit"],
                  "files": ["src/feed/*.py"], "after": ["T1", "#1", "S1"], "steps": ["a guided step"]}]}

  Without ``yes`` it prints the one recap card (the missed points first, then plan.md, then the tasks grouped by
  spec step) and writes nothing. With ``yes`` it writes ``<specs>/<slug>/plan.md`` with build reasoning only (A5
  D8): constraints, approach, the built pieces it plans around (read from the slice's work branches on the log,
  never changed) and risks. No task, check box or acceptance line goes into plan.md: the tasks are cut as
  ``task.created`` events with ``step``, ``covers``, ``checks`` and ``files``.

The cut follows decision 44: tasks are grouped by spec step, each covers the spec (an acceptance id or a step id
the spec has), and a task waits only on what ``after`` names: an existing task (T1), an earlier task of this cut
(``#1``, its place in the list) or an earlier spec step (S1, all its tasks). No wait is inferred from order.
Each build task names the linter (``lint``) and at least one verify kind; a guided task has ``manual`` in its
checks (the kind is a checks value, owner decision 2026-12-21 point 7) and gets a steps file stub at
``<specs>/<slug>/manual/<task>.md``; a host-setup task has ``host-setup``.
"""

from __future__ import annotations

import re
from pathlib import Path

from crav1_2 import plan_checks as pc
from crav1_2 import view_model as vm
from crav1_2 import words as wt
from crav1_2.errors import EngineError
from crav1_2.event_types import CHECKS, COVER_ID, STEP_ID
from crav1_2.ids import handle

USAGE = ("plan check|missed [<slug>], plan write|review|lint <slug> [yes], "
         "plan patch <slug> <FN> <patch> ... [yes]")
# The verify kinds (C071, owner decision 2026-12-26): every checks word but lint and typecheck.
VERIFY_KINDS = tuple(word for word in CHECKS if word not in ("lint", "typecheck"))
MAX_TASKS = 40
MAX_LINES = 20
LINE_CAP = 300
PLAN_KEYS = ("constraints", "approach", "risks")
TASK_KEYS = {"label", "step", "covers", "checks", "files", "after", "steps",
             # The check reasoning of a task (C071): plan.md's Checks line, never an event field.
             "verify", "edge", "limit", "algorithm", "touches", "owner", "suggestions"}
TASK_TEXT_KEYS = ("verify", "edge", "limit", "algorithm", "touches", "owner")
PAYLOAD_KEYS = {"plan", "linter", "missed", "tasks", "pieces", "security"}
# make-plan writes no code and invents nothing (C068): a line that holds code, an endpoint or a performance number
# the spec does not state is refused.
_CODE = re.compile(r"```|^\s*(?:def|class|import|function|const|let|var|package|#include)\s|^\s*from\s+\S+\s+import\s"
                   r"|\(\)\s*;|=>\s*\{|\{\s*return\b")
_ENDPOINT = re.compile(r"\b(?:GET|POST|PUT|PATCH|DELETE)\s+/\S*|(?<![\w.])/api/\S+")
_PERFORMANCE = re.compile(r"\b\d+(?:\.\d+)?\s*(?:ms|milliseconds?|seconds?|rps|requests per second|req/s)\b"
                          r"|\bp9[059]\b", re.I)
# What plan check reads beside spec.md (C068): the spec's ADRs and its diagrams page. An id a page names that the
# spec does not have is a contradiction: the spec is the source of truth.
_PAGE_ID = re.compile(r"\bAC[1-9]\d*\b|\bstep (S[1-9]\d*)\b", re.I)
# What a plan does with each built piece (2.0.0-alpha.47, rollup 2.5): finish it, add a test for it, or leave it.
# finish and add-a-test cut one task each; leave cuts nothing. add-a-test takes unit (the default) or integration.
PIECE_CHOICES = ("finish", "add-a-test", "leave")
PIECE_TEST_CHECKS = ("unit", "integration")
# The plan.md sections, in order: build reasoning only (A5 D8). Files likely touched stays the code-check part's.
SECTIONS = ("Build constraints", "Approach", "Built pieces", "Risks")  # not "Constraints": the spec has that
FILES_SECTION = "Files likely touched"
_LEAD = re.compile(r"^(?:[-*](?:\s+|$)|\d+[.)](?:\s+|$))")
_LINTER = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._+-]{0,40}$")
_INDEX = re.compile(r"^#([1-9]\d*)$")


# Reading the spec ----------------------------------------------------------------------------------------------


def _filled(text: str) -> str:
    """A spec line without its list lead and its source links; empty for a template stub such as ``-``."""
    body = _LEAD.sub("", text.strip()).strip()
    return re.sub(r"\s*\(\[[^\]]*\]\([^)]*\)(?:,\s*\[[^\]]*\]\([^)]*\))*\)\s*$", "", body).strip()


def spec_facts(spec_text: str | None) -> dict:
    """What a plan needs from the spec: the primary user, the v0, the non-goals, the item ids and the steps.

    The primary user is a ``Primary user:`` line, else the first filled line of Users and journeys. The v0 is a
    Goals line or a step outcome that starts with ``v0``. The non-goals are the filled lines of Non-goals.
    """
    from crav1_2.finder_input import spec_lines  # noqa: PLC0415
    from crav1_2.spec_steps import steps  # noqa: PLC0415

    rows = spec_lines(spec_text)
    by_section: dict[str, list[str]] = {}
    for row in rows:
        body = _filled(row["text"])
        if body and not body.startswith("<!--"):
            by_section.setdefault(row["section"].strip().casefold(), []).append(body)
    journeys = by_section.get("users and journeys", [])
    named = [line.split(":", 1)[1].strip() for line in journeys if line.casefold().startswith("primary user:")]
    primary = (named[0] if named and named[0] else None) or (journeys[0] if journeys else None)
    spec_steps = steps(spec_text)
    v0 = next((line for line in by_section.get("goals", []) if line.casefold().startswith("v0")), None)
    if v0 is None:
        v0 = next((f"{step['id']}: {step['outcome']}" for step in spec_steps
                   if step["outcome"].casefold().startswith("v0")), None)
    return {"primary_user": primary, "v0": v0, "non_goals": by_section.get("non-goals", []), "steps": spec_steps}


def _items(project: Path, slug: str) -> list[dict]:
    from crav1_2.verify import acceptance  # noqa: PLC0415

    return list((acceptance(project, slug) or {}).get("items", []))


def _spec_text(project: Path, slug: str) -> str:
    from crav1_2.paths import spec_rel  # noqa: PLC0415

    path = project / spec_rel(slug)
    return path.read_text(encoding="utf-8") if path.is_file() else ""


def _state(project: Path) -> dict:
    from crav1_2.fold import fold_events  # noqa: PLC0415
    from crav1_2.repo import read_events, require_init  # noqa: PLC0415

    require_init(project)
    return fold_events(read_events(project))


def _blocking_holds(state: dict, slug: str) -> list[dict]:
    """The live full holds on the spec: a held question holds planning."""
    from crav1_2 import holds as hl  # noqa: PLC0415

    slice_rec = vm.slices_by_slug(state).get(slug)
    if not slice_rec:
        return []
    return [hold for hold in hl.live_holds(state, slice_rec["slice"]) if hold["scope"] == "full"]


def check(project: Path, slug: str, state: dict | None = None) -> dict:
    """``plan check``: what is missing before a plan, as data. Refuses a spec that is not an active 2.0 spec."""
    from crav1_2.spec_lifecycle import inactive_problem  # noqa: PLC0415
    from crav1_2.spec_new import not_2_0_reason  # noqa: PLC0415

    state = _state(project) if state is None else state
    reason = not_2_0_reason(project, slug, state)
    if reason:
        raise EngineError(f"Refused: {reason}. make-plan plans only a 2.0 spec.")
    problem = inactive_problem(state, slug, "make-plan")
    if problem:
        raise EngineError(problem)
    facts = spec_facts(_spec_text(project, slug))
    missing = []
    if not facts["primary_user"]:
        missing.append("a primary user (a `Primary user:` line or a filled line under Users and journeys)")
    if not facts["v0"]:
        missing.append("a v0 (a Goals line or a step outcome that starts with v0)")
    if not facts["non_goals"]:
        missing.append("non-goals (at least one filled line under Non-goals)")
    for hold in _blocking_holds(state, slug):
        missing.append(f"an answer to question {handle(hold['question'])}, which holds planning: {hold['text']}")
    pages = related_pages(project, slug)
    ids = {item["id"] for item in _items(project, slug)} | {step["id"] for step in facts["steps"]}
    for rel, text in pages.items():
        for match in _PAGE_ID.finditer(text):
            ref = (match.group(1) or match.group(0)).upper()
            if ref not in ids:
                missing.append(f"agreement with {rel}: it names {ref}, which the spec does not have. The spec is the "
                               f"source of truth, so fix {rel} or tighten the spec")
                break
    return {"slug": slug, "facts": facts, "missing": missing, "read": sorted(pages)}


def related_pages(project: Path, slug: str) -> dict[str, str]:
    """What plan check reads beside spec.md: the spec's ``adr/`` records and the diagrams page named for the spec.
    A spec or plan export lives outside git (Folder Decision 3), so there is none to read here."""
    from crav1_2.names import SYSTEM_DIR  # noqa: PLC0415
    from crav1_2.paths import spec_rel  # noqa: PLC0415

    out = {}
    folder = project / spec_rel(slug, "adr")
    paths = sorted(folder.glob("*.md")) if folder.is_dir() else []
    diagram = project / SYSTEM_DIR / "diagrams" / f"{slug}.md"
    paths += [diagram] if diagram.is_file() else []
    for path in paths:
        out[path.relative_to(project).as_posix()] = path.read_text(encoding="utf-8")
    return out


def pick_slug(project: Path, args: list[str], word: str) -> tuple[str, str | None]:
    """The spec to plan: the slug named, else the latest edited active 2.0 spec (never ``_template``). Several specs
    edited last at the same time are not guessed: the run stops and asks which slug."""
    if args:
        return _one_slug(args, word), None
    from crav1_2.paths import spec_rel  # noqa: PLC0415
    from crav1_2.spec_lifecycle import inactive_problem  # noqa: PLC0415

    state = _state(project)
    found = []
    for slug in sorted(vm.slices_by_slug(state)):
        path = project / spec_rel(slug)
        if slug.startswith("_") or not path.is_file() or inactive_problem(state, slug, "make-plan"):
            continue
        found.append((path.stat().st_mtime_ns, slug))
    if not found:
        raise EngineError(f"Refused: no active 2.0 spec to plan. Words: `{USAGE}`.")
    found.sort(reverse=True)
    latest = sorted(slug for stamp, slug in found if stamp == found[0][0])
    if len(latest) > 1:
        raise EngineError(f"Refused: several specs could be planned ({', '.join(latest)}). Say which: "
                          f"`plan {word} <slug>`.")
    others = [slug for _stamp, slug in found[1:]]
    said = f"Using {found[0][1]}, the latest edited spec" + (f" (also: {', '.join(others)})" if others else "") + "."
    return found[0][1], said


def _stop(found: dict) -> None:
    if found["missing"]:
        raise EngineError(f"Refused: plan check stops for {found['slug']}. Missing: " + "; ".join(found["missing"])
                          + f". Tighten the spec first: `{wt.command('walk', None, found['slug'])}`.")


def check_word(project: Path, args: list[str]) -> dict:
    slug, said = pick_slug(project, args, "check")
    found = check(project, slug)
    _stop(found)
    facts = found["facts"]
    read = f"- Also read: {', '.join(found['read'])}\n" if found["read"] else ""
    text = ((f"{said}\n" if said else "")
            + f"Plan check for {slug}: ready to plan.\n- Primary user: {facts['primary_user']}\n- v0: {facts['v0']}\n"
            f"- Non-goals: {len(facts['non_goals'])}\n- Steps: {len(facts['steps'])}\n{read}Wrote nothing.\n")
    return {"wrote": False, "slug": slug, "ready": True, "facts": facts, "read": found["read"], "text": text,
            "ending": wt.run_next("Next, see what the plan may miss before the cut:", "walk", "make-plan", slug)}


# What have I missed (A5 D7) --------------------------------------------------------------------------------------


def missed(project: Path, slug: str, state: dict, proposed: list[dict] | None = None,
           points: list[str] | None = None) -> list[str]:
    """The points the user sees before tasks are cut. ``proposed`` are the tasks this cut would add."""
    from crav1_2.questions import open_questions  # noqa: PLC0415
    from crav1_2.verify import named_items  # noqa: PLC0415

    slice_rec = vm.slices_by_slug(state).get(slug) or {}
    tasks = [task for task in vm.slice_tasks(state, slice_rec.get("slice", "")) if not task.get("removed")]
    covered: set[str] = set()
    for task in tasks:
        covered |= set(task.get("covers") or []) or named_items(vm.label(state, task["task"]))
    for task in proposed or []:
        covered |= set(task.get("covers") or [])
        if task.get("step"):
            covered.add(task["step"])
    by_step = {task.get("step") for task in tasks} | {task.get("step") for task in proposed or []}
    out = []
    for item in _items(project, slug):
        if item["id"] not in covered:
            out.append(f"{item['id']} has no task that covers it: {item['text']}")
    for step in spec_facts(_spec_text(project, slug))["steps"]:
        if step["id"] not in covered and step["id"] not in by_step:
            out.append(f"Step {step['id']} has no task: {step['outcome']}")
    for row in open_questions(state=state, slug=slug):
        out.append(f"Question {handle(row['id'])} is still open: {row['question']}")
    # The kept test suggestions (2.0.0-alpha.38, C049): the same engine as suggest-tests and add-scenarios.
    from crav1_2.tests_suggest import points as suggested  # noqa: PLC0415

    out += suggested(state, slug)
    out += [point for point in points or [] if point not in out]
    return out


def missed_word(project: Path, args: list[str]) -> dict:
    slug, _said = pick_slug(project, args, "missed")
    state = _state(project)
    _stop(check(project, slug, state))
    points = missed(project, slug, state)
    body = "".join(f"- {point}\n" for point in points) or "- nothing the spec and the log show\n"
    return {"wrote": False, "slug": slug, "missed": points,
            "text": f"What may the plan miss for {slug}? Before any task is cut:\n{body}Wrote nothing.\n",
            "ending": wt.run_next("Show these points to the user, then write the plan and cut the tasks:", "walk",
                                  "make-plan", slug)}


# The plan and the cut --------------------------------------------------------------------------------------------


def _lines(value: object, what: str, *, need: bool) -> list[str]:
    if value is None:
        value = []
    if not isinstance(value, list) or len(value) > MAX_LINES:
        raise EngineError(f"Refused: {what} is a list of at most {MAX_LINES} one-line texts.")
    out = []
    for item in value:
        if not isinstance(item, str) or not item.strip() or "\n" in item or "\r" in item or len(item) > LINE_CAP:
            raise EngineError(f"Refused: each line of {what} is one line of at most {LINE_CAP} characters.")
        from crav1_2.lines import line_has_mark  # noqa: PLC0415

        text = " ".join(item.split())
        if line_has_mark(text) or text.startswith("#") or "<!--" in text:
            raise EngineError(f"Refused: a line of {what} would write a mark, a comment or a heading.")
        out.append(text)
    if need and not out:
        raise EngineError(f"Refused: {what} needs at least one line.")
    return out


def _invented(what: str, line: str, spec_text: str) -> None:
    """make-plan writes no application code and invents no endpoint or performance goal the spec does not state."""
    if _CODE.search(line):
        raise EngineError(f"Refused: {what} holds application code. make-plan writes the plan, never code: no "
                          "feature files, refactors or scaffolds. To build, start a new chat with the plan and run "
                          "the build skill there.")
    said = " ".join(spec_text.split()).casefold()
    for pattern, kind in ((_ENDPOINT, "an endpoint"), (_PERFORMANCE, "a performance goal")):
        for match in pattern.finditer(line):
            if " ".join(match.group(0).split()).casefold() not in said:
                raise EngineError(f"Refused: {what} names {kind}, {match.group(0)}, which the spec does not state. "
                                  "The plan invents no endpoint, entity, screen or performance goal; add it to the "
                                  "spec first.")


def security_lines(project: Path, slug: str, state: dict) -> dict[str, str]:
    """The kept security checks a plan maps (C071): each open kept security finding of a review of this spec, by its
    handle, and each filled line of the spec's Security section, as ``Security <n>``."""
    from crav1_2.critique import security_findings  # noqa: PLC0415
    from crav1_2.finder_input import spec_lines  # noqa: PLC0415

    reviews = state.get("reviews") or {}
    out = {}
    for rec in security_findings(state):
        run = reviews.get(rec.get("review")) or {}
        if not rec.get("closed") and run.get("target") == "spec" and run.get("ref") == slug:
            out[handle(rec["finding"])] = rec.get("text") or ""
    lines = [_filled(row["text"]) for row in spec_lines(_spec_text(project, slug))
             if row["section"].strip().casefold() == "security"]
    for number, line in enumerate((line for line in lines if line and not line.startswith("<!--")), 1):
        out[f"Security {number}"] = line
    return out


def parse_security(value: object, wanted: dict[str, str], tasks: list[dict], existing: set[str], slug: str,
                   *, need: bool) -> dict[str, str]:
    """``{"<check>": "#2" | "T3" | "clash"}``: each kept security check maps to a task of the cut or ``covered by``
    an existing task. A clash with a non-goal goes to the spec first."""
    from crav1_2 import words as wt  # noqa: PLC0415

    value = {} if value is None else value
    if not isinstance(value, dict) or any(not isinstance(item, str) for item in value.values()):
        raise EngineError('Refused: security is one object, each kept security check to a task: {"Security 1": '
                          '"#2"} or {"F-1A2B": "T3"}.')
    out = {}
    for key, target in value.items():
        if key not in wanted:
            raise EngineError(f"Refused: security names {key}, which is not a kept security check of {slug}. "
                              f"Checks: {', '.join(wanted) or 'none'}.")
        if target == "clash":
            raise EngineError(f"Refused: the security check {key} clashes with a non-goal of {slug}. Settle it in "
                              f"the spec first: `{wt.command('walk', None, slug)}`.")
        index = _INDEX.fullmatch(target)
        if not ((index and int(index.group(1)) <= len(tasks)) or target in existing):
            raise EngineError(f"Refused: security maps {key} to {target}, which is neither a task of this cut "
                              "(#1, #2...) nor an existing task.")
        out[key] = target
    missing = [key for key in wanted if key not in out]
    if need and missing:
        raise EngineError(f"Refused: the kept security check {missing[0]} ({wanted[missing[0]]}) maps to no task. "
                          "Map it in security to a task of this cut or to the task that covers it. Nothing was "
                          "written.")
    return out


def parse_payload(payload: dict | None, facts: dict, ids: set[str], spec_text: str = "",
                  kept: dict | None = None, dismissed: dict | None = None) -> dict:
    """The checked plan and tasks. Refuses a field the shape does not have, a task with no covers, a covers id the
    spec does not have, a build task with no lint or verify kind, and an after that names a later task. The checks
    of each task follow ``plan_checks.task_problem`` (C071); no line holds code or an invented goal (C068)."""
    from crav1_2.task_add import check_fields  # noqa: PLC0415

    if not isinstance(payload, dict) or not set(payload) <= PAYLOAD_KEYS or "plan" not in payload \
            or "tasks" not in payload:
        raise EngineError('Refused: plan write reads one JSON object: {"plan": {"constraints", "approach", '
                          '"risks"}, "linter"?, "missed"?, "tasks": [...], "pieces"?}.')
    plan = payload["plan"]
    if not isinstance(plan, dict) or not set(plan) <= set(PLAN_KEYS):
        raise EngineError(f"Refused: plan holds only {', '.join(PLAN_KEYS)}: build reasoning, no tasks.")
    out_plan = {key: _lines(plan.get(key), f"plan {key}", need=key == "approach") for key in PLAN_KEYS}
    linter = payload.get("linter")
    if linter is not None and not (isinstance(linter, str) and _LINTER.fullmatch(linter)):
        raise EngineError("Refused: linter is one word, the repo's linter, as in ruff.")
    rows = payload["tasks"]
    if not isinstance(rows, list) or not rows or len(rows) > MAX_TASKS:
        raise EngineError(f"Refused: tasks is a list of 1 to {MAX_TASKS} tasks; split a big spec into steps.")
    step_ids = [step["id"] for step in facts["steps"]]
    tasks = []
    labels: set[str] = set()
    for number, row in enumerate(rows, 1):
        if not isinstance(row, dict) or not set(row) <= TASK_KEYS or "label" not in row:
            raise EngineError(f"Refused: task #{number} is an object with label, and step, covers, checks, files, "
                              "after or steps.")
        label = _lines([row["label"]], f"the label of task #{number}", need=True)[0]
        if label.casefold() in labels:
            raise EngineError(f"Refused: two tasks are called {label}.")
        labels.add(label.casefold())
        name = f"task #{number} ({label})"
        pc.out_of_plan(name, row.get("checks"))
        fields = {key: row[key] for key in ("step", "covers", "checks", "files") if key in row}
        fields = check_fields(fields)
        if step_ids and "step" not in fields:
            raise EngineError(f"Refused: {name} names no step; the spec has steps {', '.join(step_ids)}.")
        if "step" in fields and fields["step"] not in step_ids:
            raise EngineError(f"Refused: {name} names step {fields['step']}, which the spec does not have.")
        if not fields.get("covers"):
            raise EngineError(f"Refused: {name} covers nothing; each task names the spec items or steps it proves.")
        unknown = [ref for ref in fields["covers"] if ref not in ids and ref not in step_ids]
        if unknown:
            raise EngineError(f"Refused: {name} covers {', '.join(unknown)}, which the spec does not have.")
        checks = fields.get("checks") or []
        if not set(checks) & set(VERIFY_KINDS):
            raise EngineError(f"Refused: {name} names no verify kind ({', '.join(VERIFY_KINDS)}).")
        if not set(checks) & {"manual", "host-setup", "prod-write"} and "lint" not in checks \
                and linter != pc.NO_LINTER:
            raise EngineError(f"Refused: {name} is a build task with no lint check; each build task names the "
                              "linter and its verify kinds.")
        text = {key: _lines([row[key]], f"the {key} of {name}", need=True)[0]
                for key in TASK_TEXT_KEYS if row.get(key) is not None}
        refs = row.get("suggestions") or []
        if not isinstance(refs, list) or any(not isinstance(ref, str) for ref in refs):
            raise EngineError(f"Refused: suggestions of {name} is a list of kept test suggestions such as SG-1A2B.")
        pc.task_problem(name, {**row, **text}, checks, spec_text)
        if kept is not None:
            pc.suggestion_problem(name, row, checks, kept, dismissed or {})
        after = row.get("after") or []
        if not isinstance(after, list) or any(not isinstance(ref, str) for ref in after):
            raise EngineError(f"Refused: after of {name} is a list such as [\"T1\", \"#1\", \"S1\"].")
        for ref in after:
            index = _INDEX.fullmatch(ref)
            if index and int(index.group(1)) >= number:
                raise EngineError(f"Refused: {name} waits on {ref}, which is not an earlier task of this cut.")
        guided = "manual" in checks
        steps = _lines(row.get("steps"), f"the guided steps of {name}", need=False)
        if steps and not guided:
            raise EngineError(f"Refused: {name} has guided steps but no manual check.")
        tasks.append({"label": label, **fields, "after": list(after), "steps": steps, "number": number, **text,
                      "suggestions": [ref.upper() for ref in refs]})
    if linter is None and any(not set(task.get("checks") or []) & {"manual", "host-setup", "prod-write"}
                              for task in tasks):
        raise EngineError("Refused: the plan names no linter for the code these tasks touch, so the build does not "
                          "start. Add a linter to the repo and name it in linter, or go on without one: give linter "
                          f"{pc.NO_LINTER}. Nothing is installed.")
    for key in PLAN_KEYS:
        for line in out_plan[key]:
            _invented(f"plan {key}", line, spec_text)
    for task in tasks:
        for line in [task["label"], *task["steps"], task.get("verify") or ""]:
            _invented(f"the task {task['label']}", line, spec_text)
    points = _lines(payload.get("missed"), "missed", need=False)
    return {"plan": out_plan, "linter": linter, "tasks": tasks, "missed": points}


def _ordered(tasks: list[dict], step_ids: list[str]) -> list[dict]:
    """The cut grouped by spec step, in step order; inside a step, the order said. A task waits only on what
    comes before it, so a group never moves a task ahead of what it waits on."""
    rank = {step: index for index, step in enumerate(step_ids)}
    order = sorted(tasks, key=lambda task: (rank.get(task.get("step"), -1), task["number"]))
    place = {task["number"]: index for index, task in enumerate(order)}
    for task in order:
        for ref in task["after"]:
            index = _INDEX.fullmatch(ref)
            if index and place[int(index.group(1))] > place[task["number"]]:
                raise EngineError(f"Refused: {task['label']} waits on {ref}, a task of a later step. A task waits "
                                  "only on its own step or an earlier one.")
    return order


def built_piece_rows(state: dict, slug: str) -> list[dict]:
    """The slice's work branches on the log, each a built piece: its name (the branch) and its plan.md line."""
    slice_rec = vm.slices_by_slug(state).get(slug)
    if not slice_rec:
        return []
    handles = vm.task_handles(state)
    prs = vm.branch_prs(state)
    out = []
    for bid, rec in sorted((state.get("branches") or {}).items(), key=lambda item: (item[1].get("at", ""), item[0])):
        if rec.get("slice") != slice_rec["slice"] or rec.get("deleted") or rec.get("missing"):
            continue
        held = ", ".join(f"{handles.get(task, task)} {vm.label(state, task)}" for task in rec.get("tasks") or [])
        pr = next(iter(prs.get(bid) or []), None)
        where = f"; pull request {pr.get('number')} {vm.pr_state(pr)}" if pr else "; no pull request yet"
        out.append({"name": rec.get("name"), "line": f"{rec.get('name')}: {held or 'no task yet'}{where}"})
    return out


def built_pieces(state: dict, slug: str) -> list[str]:
    """The slice's work branches on the log and what they hold: the built pieces a plan plans around. Read only."""
    return [row["line"] for row in built_piece_rows(state, slug)]


def parse_pieces(value: object, pieces: list[dict], slug: str, *, need: bool) -> dict[str, dict]:
    """The choice for each built piece (2.0.0-alpha.47): ``{"<piece>": "finish" | "add-a-test" | "leave"}``, or
    ``{"choice": "add-a-test", "checks": "integration"}``. With ``need`` a piece with no choice is refused by name."""
    names = [row["name"] for row in pieces]
    if value is None:
        value = {}
    if not isinstance(value, dict):
        raise EngineError('Refused: pieces is one object, a choice per built piece: {"<piece>": "finish"}, '
                          f"with {', '.join(PIECE_CHOICES)}.")
    unknown = [name for name in value if name not in names]
    if unknown:
        raise EngineError(f"Refused: pieces names {', '.join(map(str, unknown))}, which is not a built piece of "
                          f"{slug}. Built pieces: {', '.join(names) or 'none'}.")
    out = {}
    for name, raw in value.items():
        choice, checks = raw, None
        if isinstance(raw, dict):
            if not set(raw) <= {"choice", "checks"}:
                raise EngineError(f"Refused: the choice for {name} holds only choice and checks.")
            choice, checks = raw.get("choice"), raw.get("checks")
        if choice not in PIECE_CHOICES:
            raise EngineError(f"Refused: the choice for {name} is one of {', '.join(PIECE_CHOICES)}.")
        if checks is not None and (choice != "add-a-test" or checks not in PIECE_TEST_CHECKS):
            raise EngineError(f"Refused: only add-a-test takes checks, {' or '.join(PIECE_TEST_CHECKS)}.")
        out[name] = {"choice": choice, "checks": checks or "unit"}
    missing = [name for name in names if name not in out]
    if need and missing:
        raise EngineError(f"Refused: the built piece {missing[0]} has no choice; give it one of "
                          f"{', '.join(PIECE_CHOICES)} in pieces. Nothing was written.")
    return out


def piece_tasks(pieces: list[dict], choices: dict[str, dict], first: int) -> list[dict]:
    """One task per piece to finish or to test, numbered after the cut: finish is a build task, add-a-test a test."""
    out = []
    for row in pieces:
        picked = choices.get(row["name"])
        if not picked or picked["choice"] == "leave":
            continue
        if picked["choice"] == "finish":
            label, checks = f"Finish the built piece {row['name']}", ["lint", "unit"]
        else:
            label, checks = f"Add a test for the built piece {row['name']}", [picked["checks"]]
        out.append({"label": label, "checks": checks, "covers": [], "after": [], "steps": [],
                    "number": first + len(out), "piece": row["name"]})
    return out


def piece_lines(pieces: list[dict], choices: dict[str, dict]) -> list[str]:
    """The plan.md Built pieces lines, each with the choice made for it."""
    return [row["line"] + (f"; choice: {choices[row['name']]['choice']}" if row["name"] in choices else "")
            for row in pieces]


def kept_files(old: str | None) -> list[str]:
    """The Files likely touched lines an earlier plan.md holds: the code-check part writes them, a cut keeps them."""
    out, inside = [], False
    for line in (old or "").splitlines():
        if line.startswith("## "):
            inside = line[3:].strip() == FILES_SECTION
            continue
        if inside and line.strip() and not line.lstrip().startswith("<!--"):
            out.append(line)
    return out


def _with_check_reasoning(state: dict, slug: str, plan: dict, rows: list[dict], security: dict[str, str]) -> dict:
    """The plan's reasoning with what the engine adds (C068, C071): a Risks entry for each question kept open (a
    question that held planning has stopped the check already, so none is asked about parking or answering it), a
    Risks line naming each task that writes to production, and the Checks lines of the tasks and security checks."""
    from crav1_2.questions import open_questions  # noqa: PLC0415

    risks = list(plan["risks"])
    for row in open_questions(state=state, slug=slug):
        line = (f"Question {handle(row['id'])} is kept open and does not block a first demo: "
                f"{' '.join(str(row['question']).split())}")
        if line not in risks:
            risks.append(line)
    fresh = [row for row in rows if not row.get("kept")]
    risks += [pc.risk_line(row) for row in fresh if pc.writes_prod(row)]
    checks = [line for line in (pc.check_line(row) for row in fresh) if line]
    by_number = {row["number"]: row["handle"] for row in rows if row.get("number")}
    for key, target in security.items():
        index = _INDEX.fullmatch(target)
        checks.append(f"- {key}: " + (f"mapped to {by_number[int(index.group(1))]}" if index
                                      else f"covered by {target}"))
    return {**plan, "risks": risks, "checks": checks}


def render_plan(title: str, plan: dict, built: list[str], linter: str | None, old: str | None = None) -> str:
    """plan.md: build reasoning only. No task, check box or acceptance line. The Checks section, when the cut says
    more than each task's checks words, holds one line per task (its handle and kinds, then its ``;`` verify items)
    for ``plan lint``."""
    from crav1_2.plan_checks import NO_LINTER  # noqa: PLC0415

    lint = [] if not linter else (["No linter: the user chose to go on without one; nothing is installed."]
                                  if linter == NO_LINTER else [f"Lint with {linter}."])
    constraints = list(plan["constraints"]) + lint
    body = {"Build constraints": constraints, "Approach": plan["approach"],
            "Built pieces": built or ["Nothing is built yet for this spec."], "Risks": plan["risks"]}
    lines = [f"# Plan: {title}", "",
             "<!-- Build reasoning only. The tasks live on the events log; tasks.md shows them. -->", ""]
    files = kept_files(old)
    for section in SECTIONS:
        lines += [f"## {section}", ""]
        lines += [f"- {line}" for line in body[section]] or ["- None named."]
        lines.append("")
        if section == "Approach" and files:
            lines += [f"## {FILES_SECTION}", "", *files, ""]
        if section == "Approach" and plan.get("checks"):
            lines += ["## Checks", "", *plan["checks"], ""]
    return "\n".join(lines).rstrip("\n") + "\n"


def _cut(state: dict, slug: str, slice_id: str, order: list[dict]) -> tuple[list[dict], list[dict]]:
    """The task.created events and the rows of the recap, with each task's handle and waits resolved."""
    from crav1_2.ids import new_id  # noqa: PLC0415
    from crav1_2.schema import now_utc  # noqa: PLC0415
    from crav1_2.task_add import resolve_after, step_tasks  # noqa: PLC0415
    from crav1_2.ulid import ulid  # noqa: PLC0415
    import time  # noqa: PLC0415

    existing = [task for task in vm.slice_tasks(state, slice_id) if not task.get("removed")]
    handles = vm.task_handles(state)
    count = len(vm.slice_tasks(state, slice_id))
    base = int(time.time() * 1000)
    at = now_utc()
    events, rows = [], []
    made: dict[int, dict] = {}
    by_label = {vm.label(state, rec["task"]).strip().casefold(): rec for rec in existing}
    fresh = 0
    for offset, task in enumerate(order):
        kept = by_label.get(task["label"].casefold())
        if kept:
            # A rerun of the cut keeps a task the spec already has: no second task.created, the same handle.
            made[task["number"]] = {"task": kept["task"], "handle": handles[kept["task"]], "step": kept.get("step"),
                                    "covers": kept.get("covers") or []}
            rows.append({**task, "task": kept["task"], "handle": handles[kept["task"]], "kept": True,
                         "waits": [handles.get(item, item) for item in kept.get("after_tasks") or []]})
            continue
        tid = new_id("task", base + offset)  # ids rise with the cut, so handles follow the grouped order
        fresh += 1
        name = f"T{count + fresh}"
        waits: list[str] = []
        for ref in task["after"]:
            index = _INDEX.fullmatch(ref)
            if index:
                found = [made[int(index.group(1))]["task"]]
            elif STEP_ID.fullmatch(ref):
                own = task.get("step")
                if own and int(ref[1:]) >= int(own[1:]):
                    raise EngineError(f"Refused: {task['label']} of {own} waits only on an earlier step, not {ref}.")
                found = [rec["task"] for rec in step_tasks(existing, ref)]
                found += [rec["task"] for rec in made.values() if rec.get("step") == ref or ref in rec["covers"]]
                if not found:
                    raise EngineError(f"Refused: step {ref} has no tasks, so {task['label']} has nothing to wait on.")
            else:
                found = resolve_after(state, slug, existing, [ref], task.get("step"))
            waits += [item for item in found if item not in waits]
        data = {"task": tid, "slice": slice_id, "label": task["label"]}
        if waits:
            data["after_tasks"] = waits
        data.update({key: task[key] for key in ("step", "covers", "checks", "files") if task.get(key)})
        events.append({"v": 1, "id": ulid(base + offset), "at": at, "by": "engine", "type": "task.created",
                       "data": data})
        handle_of = {**handles, **{rec["task"]: rec["handle"] for rec in made.values()}}
        made[task["number"]] = {"task": tid, "handle": name, "step": task.get("step"), "covers": task["covers"]}
        rows.append({**task, "task": tid, "handle": name, "waits": [handle_of.get(item, item) for item in waits]})
    return events, rows


def manual_rel(slug: str, task_handle: str) -> str:
    from crav1_2.paths import spec_rel  # noqa: PLC0415

    return spec_rel(slug, f"manual/{task_handle}.md")


def manual_stub(row: dict) -> str:
    """The steps file of a guided task: a stub ``build guided`` (2.0.0-alpha.38) walks a person through. Each step
    gets a ``Check:`` line to fill with its read-only command; the placeholder counts as no check."""
    steps = row.get("steps") or ["Write the first step a person follows here."]
    lines = [f"# Guided steps: {row['label']}", "",
             "<!-- One step per line, each with the read-only command that shows it done. build guided shows each "
             "step with its check; done is one verified row the user ticks, with no pull request. -->",
             ""]
    for number, step in enumerate(steps, 1):
        lines += [f"{number}. {step}", "   Check: `<a read-only command that shows this step done>`"]
    return "\n".join(lines) + "\n"


def recap(slug: str, points: list[str], plan_text: str, rows: list[dict], steps: list[dict],
          pieces: list[dict] | None = None, choices: dict[str, dict] | None = None) -> str:
    """The one plain recap card: the missed points first, then plan.md, the built pieces with their three choices,
    then the tasks by spec step."""
    from crav1_2.task_fields import kind  # noqa: PLC0415

    outcome = {step["id"]: step["outcome"] for step in steps}
    lines = ["What may this plan miss? (checked before the cut)"]
    lines += [f"- {point}" for point in points] or ["- nothing the spec and the log show"]
    sections = [line[3:] for line in plan_text.splitlines() if line.startswith("## ")]
    lines += ["", f"plan.md, build reasoning only: {', '.join(sections)}."]
    if pieces:
        lines += ["", "Built pieces, each finish (one task), add-a-test (one test task) or leave (nothing):"]
        for row in pieces:
            picked = (choices or {}).get(row["name"])
            said = f"chosen: {picked['choice']}" if picked else "no choice yet"
            lines.append(f"- {row['name']}: {' | '.join(PIECE_CHOICES)} ({said})")
    lines += ["", f"Tasks for {slug}, by step:"]
    group = object()
    for row in rows:
        if row.get("step") != group:
            group = row.get("step")
            lines.append(f"{group}: {outcome.get(group, '')}".rstrip(": ") if group else "No step:")
        waits = f"; after {', '.join(row['waits'])}" if row["waits"] else ""
        files = f"; files {', '.join(row['files'])}" if row.get("files") else ""
        if row.get("kept"):
            lines.append(f"- {row['handle']} {row['label']} (already cut; kept as it is, change it with edit-task)")
            continue
        covers = f"covers {', '.join(row['covers'])}" if row["covers"] else f"for the built piece {row.get('piece')}"
        lines.append(f"- {row['handle']} {row['label']} ({kind(row)}; {covers}; checks "
                     f"{', '.join(row['checks'])}{files}{waits})")
        if kind(row) == "guided":
            lines.append(f"  steps file: {manual_rel(slug, row['handle'])}")
    new = len([row for row in rows if not row.get("kept")])
    lines += ["", f"Card: Write plan.md and cut these {new} tasks for {slug}?",
              "- Yes, do it (Recommended): writes plan.md, appends one task.created per task, writes the guided "
              "steps files, and rebuilds tasks.md.",
              "- Change: say what to change; nothing is written.",
              "- Stop: nothing is written."]
    return "\n".join(lines) + "\n"


def write_word(project: Path, args: list[str], payload: dict | None) -> dict:
    """``plan write <slug> [yes]``: the check, what-have-I-missed, then one recap card and one yes."""
    from crav1_2.paths import guarded_plan_write, guarded_write, spec_rel  # noqa: PLC0415
    from crav1_2.repo import append_events  # noqa: PLC0415

    words = list(args)
    yes = bool(words) and words[-1] == "yes"
    if yes:
        words.pop()
    slug = _one_slug(words, "write")
    state = _state(project)
    found = check(project, slug, state)
    _stop(found)
    facts = found["facts"]
    ids = {item["id"] for item in _items(project, slug)}
    from crav1_2 import tests_suggest as ts  # noqa: PLC0415

    kept = {handle(rec["suggestion"]): rec.get("text") or "" for rec in ts.kept(state, slug)}
    dropped = {handle(rec["suggestion"]): rec.get("text") or "" for rec in ts.dismissed(state, slug)}
    parsed = parse_payload(payload, facts, ids, _spec_text(project, slug), kept, dropped)
    step_ids = [step["id"] for step in facts["steps"]]
    order = _ordered(parsed["tasks"], step_ids)
    slice_id = vm.slices_by_slug(state)[slug]["slice"]
    existing = {vm.task_handles(state)[rec["task"]] for rec in vm.slice_tasks(state, slice_id)
                if not rec.get("removed")}
    security = parse_security(payload.get("security"), security_lines(project, slug, state), parsed["tasks"],
                              existing, slug, need=yes)
    # What have I missed runs before the cut (A5 D7); its points go to the user on the card.
    points = missed(project, slug, state, order, parsed["missed"])
    # Each built piece gets finish, add-a-test or leave (2.0.0-alpha.47); the yes refuses a piece with no choice.
    pieces = built_piece_rows(state, slug)
    choices = parse_pieces(payload.get("pieces"), pieces, slug, need=yes)
    order = order + piece_tasks(pieces, choices, len(order) + 1)
    slice_rec = vm.slices_by_slug(state)[slug]
    events, rows = _cut(state, slug, slice_rec["slice"], order)
    claim_lines, pruned = _claim_lines(project, state, slice_rec["slice"])
    title = vm.label(state, slice_rec["slice"])
    old_plan = project / spec_rel(slug, "plan.md")
    reasoning = _with_check_reasoning(state, slug, parsed["plan"], rows, security)
    text = render_plan(title, reasoning, piece_lines(pieces, choices), parsed["linter"],
                       old_plan.read_text(encoding="utf-8") if old_plan.is_file() else None)
    card = recap(slug, points, text, rows, facts["steps"], pieces, choices)
    prod = [row for row in rows if not row.get("kept") and pc.writes_prod(row)]
    if prod:
        card = card.replace("\nCard: ", "\nWrites to production: " + "; ".join(
            f"{row['handle']} {row['label']} (owner: {row['owner']})" for row in prod)
            + ". The yes on this card is your own yes for that write, and plan.md's Risks name it.\n\nCard: ", 1)
    guided = [row for row in rows if "manual" in row["checks"] and not row.get("kept")]
    manual = [manual_rel(slug, row["handle"]) for row in guided]
    out = {"slug": slug, "missed": points, "plan": spec_rel(slug, "plan.md"), "plan_text": text,
           "tasks": [{key: row.get(key) for key in ("handle", "label", "step", "covers", "checks", "files", "waits",
                                                    "kept")} for row in rows], "manual": manual, "card_text": card,
           "pieces": [{"name": row["name"], "choice": (choices.get(row["name"]) or {}).get("choice")}
                      for row in pieces]}
    out["claims"] = claim_lines
    said = "".join(f"{line}\n" for line in claim_lines)
    if not yes:
        return {**out, "wrote": False,
                "text": card + said.replace("Cleared ", "Would clear ")
                        + f"Would write {spec_rel(slug, 'plan.md')} and append {len(events)} task.created. "
                          "Wrote nothing.\n",
                "ending": wt.run_next("Say yes to write the plan and cut the tasks; the skill adds yes to the same "
                                      "words:", "walk", "make-plan", slug)}
    for rel in manual:
        if (project / rel).exists():
            raise EngineError(f"Refused: {rel} already exists; a cut never writes over a steps file.")
    if events or pruned:
        # At the start of the write, the finished claims are cleared with no card, in the same batch (C095).
        append_events(project, pruned + events)
    guarded_plan_write(project, slug, text)
    for rel, row in zip(manual, guided):
        guarded_write(project, rel, manual_stub(row).encode("utf-8"))
    views = _views(project, slug)
    return {**out, "wrote": True, "appended": [event["type"] for event in pruned + events], "views": views,
            "text": said + f"Wrote {spec_rel(slug, 'plan.md')} (build reasoning only) and cut {len(events)} tasks as "
                    "task.created events" + (f", with {len(manual)} guided steps files" if manual else "") + ".\n",
            "ending": wt.run_next("Review the plan with one fresh agent, then walk its findings one at a time:",
                                  "walk", "review-plan", slug)}


def _claim_lines(project: Path, state: dict, slice_id: str) -> tuple[list[str], list[dict]]:
    """The claim lines a plan write says once, and the finished claims it clears (C095).

    A plan write never renumbers, reorders, rewrites or removes a task the log already has (``_cut`` keeps it), so
    a task someone else claimed is left unchanged; the write says once which claimed tasks were kept. At its start
    it clears the finished claims with no card (``claims.prune_events``), in one summary line."""
    from crav1_2 import claims as cl  # noqa: PLC0415
    from crav1_2.repo import git_user  # noqa: PLC0415

    handles = vm.task_handles(state)
    open_ids = [rec["task"] for rec in vm.slice_tasks(state, slice_id) if not rec.get("removed")]
    pruned, line = cl.prune_events(state, slice_id)
    gone = {event["data"]["claim"] for event in pruned}
    kept = [(task, rec) for task, rec in cl.claimed_tasks(state, open_ids, git_user(project)) if rec["claim"] not in gone]
    lines = [line] if pruned else []
    slug = (state.get("slices") or {}).get(slice_id, {}).get("slug") or ""
    # An old claim is named here too, and never cleared: only its owner releases it (claims.claim_notes).
    lines += [note["text"] for note in cl.claim_notes(state, slug, slice_id, cl.max_age(project))
              if note["kind"] != "fresh" and not any(event["data"]["claim"] == note.get("claim") for event in pruned)]
    if kept:
        lines.append("Kept claimed tasks as they are: " + ", ".join(
            f"{handles.get(task, task)} (claimed by {rec.get('owner')})" for task, rec in kept) + ".")
    return lines, pruned


def _views(project: Path, slug: str) -> list[str]:
    from crav1_2.paths import spec_rel  # noqa: PLC0415
    from crav1_2.view_run import log_tip, view_state, write_views  # noqa: PLC0415

    return write_views(project, view_state(project), upto=log_tip(project), only={spec_rel(slug, "tasks.md")})["wrote"]


def _one_slug(args: list[str], word: str) -> str:
    from crav1_2.schema import SPEC_SLUG  # noqa: PLC0415

    if len(args) != 1 or not SPEC_SLUG.fullmatch(args[0]):
        raise EngineError(f"Refused: plan {word} takes one spec slug. Words: `{USAGE}`.")
    return args[0]


def plan_word(project: Path, args: list[str], payload: dict | None) -> dict:
    """The ``plan`` engine word: ``check``, ``missed``, ``write``, and the review-plan part's ``review`` and
    ``patch`` (``crav1_2.plan_review``)."""
    if args and args[0] == "check":
        return check_word(project, args[1:])
    if args and args[0] == "missed":
        return missed_word(project, args[1:])
    if args and args[0] == "write":
        return write_word(project, args[1:], payload)
    if args and args[0] == "lint":
        return pc.lint_word(project, _one_slug(args[1:], "lint"))
    if args and args[0] in ("review", "patch"):
        from crav1_2.plan_review import patch_word, review_word  # noqa: PLC0415  the review-plan part

        return (review_word if args[0] == "review" else patch_word)(project, args[1:])
    raise EngineError(f"Refused: plan takes check, missed, write, lint, review or patch. Words: `{USAGE}`.")


__all__ = ["CHECKS", "COVER_ID", "SECTIONS", "built_pieces", "check", "missed", "plan_word", "render_plan",
           "spec_facts"]
