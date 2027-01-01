"""The ``plan`` engine word (2.0.0-alpha.36, Walk III): ``make-plan`` in the walk.

- ``plan check <slug>`` (C068) stops when the spec has no primary user, no v0, no non-goals, or is not an active
  2.0 spec (``spec_new.is_2_0_spec``, ``spec_lifecycle.is_active``), and names each thing that is missing. A held
  question that blocks planning (a ``blocks: plan`` finding, alpha.33 and alpha.35) stops it too. It reads
  ``diagrams.md``, ``adr/`` and ``export/`` beside ``spec.md``; the spec is the source of truth, so a diagram, an
  ADR or a text export that clearly contradicts it (``side_clashes``) stops it with tighten-spec and export-spec,
  and a fuzzy mismatch is a warning that ``plan write`` adds as a Risks line. Writes nothing.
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
  never changed) and risks, with each kept-open question (open, not holding planning) as its own Risks line. No
  task, check box or acceptance line goes into plan.md: the tasks are cut as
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

from crav1_2 import view_model as vm
from crav1_2 import words as wt
from crav1_2.errors import EngineError
from crav1_2.event_types import CHECKS, COVER_ID, STEP_ID
from crav1_2.ids import handle

USAGE = "plan check|missed|write|lint|review <slug> [yes], plan patch <slug> <FN> <patch> ... [yes]"
# C071: every verify kind proves a task; lint and typecheck are the linter's and prove nothing on their own.
VERIFY_KINDS = ("unit", "integration", "e2e", "manual", "host-setup", "system", "browser", "contract", "load", "speed",
                "accessibility", "ui", "golden", "property")
MAX_TASKS = 40
MAX_LINES = 20
LINE_CAP = 300
PLAN_KEYS = ("constraints", "approach", "risks")
# verify_note (the named checks), edge, algorithm and touches (C071, crav1_2.plan_checks).
TASK_KEYS = {"label", "step", "covers", "checks", "files", "after", "steps", "verify_note", "edge", "algorithm",
             "touches", "owner"}
PAYLOAD_KEYS = {"plan", "linter", "missed", "tasks", "pieces", "no_linter", "security", "approvals"}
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
# The folders the plan check reads beside spec.md and diagrams.md (C068): the spec stays the source of truth.
SIDE_FOLDERS = ("adr", "export")
SIDE_TEXT = (".md", ".txt", ".yaml", ".yml", ".json", ".feature")
_SIDE_ID = re.compile(r"\b(AC\d+|REQ-\d{3}|S\d+)\b")
_NUMBER = re.compile(r"(?<![\w.,])\d+(?:[.,]\d+)?(?![\w])")
# A number written as a word: beside a digit it is only a fuzzy mismatch, never a clear contradiction.
_NUMBER_WORD = re.compile(r"\b(once|twice|thrice|zero|one|two|three|four|five|six|seven|eight|nine|ten|eleven|"
                          r"twelve|thirteen|fourteen|fifteen|sixteen|seventeen|eighteen|nineteen|twenty|thirty|"
                          r"forty|fifty|sixty|seventy|eighty|ninety|hundred|thousand|million|dozen)\b", re.I)
# Where an id is used as an item id: the key a line starts with (after a list lead, a heading or a label such as
# ``Requirement:`` or ``id:``), or a diagram node with a label, as in ``S3[Mail the partner]``.
_KEY_LEAD = re.compile(r"^[\s>#*+\[{,-]*(?:\d+[.)]\s+)?(?:[\"'`]?(?:id|key|requirement|scenario|step|item|"
                       r"acceptance(?:\s+check)?)[\"'`]?\s*[:=]?\s*)?[\"'`]?", re.I)
_SOURCE_LINKS = re.compile(r"\(\[[^\]]*\]\([^)]*\)(?:,\s*\[[^\]]*\]\([^)]*\))*\)")
_KEY_END =r"(?![\w-])[\"'`]?\s*(?:$|[:.,;)\]=|]|[-–—]\s)"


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


def side_files(project: Path, slug: str) -> list[str]:
    """The files the plan check reads beside spec.md, as project paths: ``diagrams.md``, each file under ``adr/``
    and each file under ``export/``, when they are there."""
    from crav1_2.paths import spec_rel  # noqa: PLC0415

    out = []
    if (project / spec_rel(slug, "diagrams.md")).is_file():
        out.append(spec_rel(slug, "diagrams.md"))
    for folder in SIDE_FOLDERS:
        root = project / spec_rel(slug, folder)
        if root.is_dir():
            out += sorted(spec_rel(slug, path.relative_to(project / spec_rel(slug, "")).as_posix())
                          for path in root.rglob("*") if path.is_file())
    return out


def _spec_id_texts(spec_text: str, spec_steps: list[dict]) -> dict[str, str]:
    """Each id the spec has (an acceptance id, a REQ id or a step id) with the words of its line."""
    from crav1_2.export import requirement_lines  # noqa: PLC0415  the one reader of the requirement lines

    out = {}
    for row in requirement_lines(spec_text):
        words = [row.get("text") or row.get("name") or ""]
        for key in ("given", "when", "then"):
            words += row.get(key) or []
        examples = row.get("examples") or {}
        for line in [examples.get("header") or [], *(examples.get("rows") or [])]:
            words += list(line)
        # Without its source links, whose dates and note ids are not numbers the spec gives.
        out[row["id"]] = _SOURCE_LINKS.sub(" ", " ".join(words))
    for step in spec_steps:
        out.setdefault(step["id"], step["outcome"])
    return out


def _id_format(known: dict[str, str]) -> re.Pattern | None:
    """The spec's own id format: the prefix pattern of the ids it has, as in ``AC\\d+``, ``REQ-\\d{3}`` or ``S\\d+``."""
    parts = set()
    for ident in known:
        found = re.fullmatch(r"([A-Za-z]+)(-?)(\d+)", ident)
        if found:
            prefix, dash, digits = found.groups()
            parts.add(re.escape(prefix + dash) + (rf"\d{{{len(digits)}}}" if dash else r"\d+"))
    return re.compile("|".join(sorted(parts))) if parts else None


def _as_item_id(line: str, ident: str, mermaid: bool) -> bool:
    """Whether a side-file line uses ``ident`` as an item id: as the key the line starts with, or, in a diagram,
    as a node with a label. An id in running text, as in ``the files are kept in S3``, is only a name."""
    if mermaid and re.search(rf"(?<![\w-]){re.escape(ident)}\s*[\[({{]", line):
        return True
    return re.match(re.escape(ident) + _KEY_END, _KEY_LEAD.sub("", line, count=1)) is not None


def _numbers(text: str) -> tuple[set[str], set[str]]:
    """The numbers a line gives, without its ids: those written as digits, and those written as words."""
    body = _SIDE_ID.sub(" ", _LEAD.sub("", text.strip()))
    return set(_NUMBER.findall(body)), {word.casefold() for word in _NUMBER_WORD.findall(body)}


def side_clashes(project: Path, slug: str, spec_text: str, spec_steps: list[dict],
                 reads: list[str]) -> tuple[list[str], list[dict]]:
    """Where a diagram, an ADR or a text export differs from the spec, the source of truth, in two levels.

    Clear (stops): a line that uses an id in the spec's own id format, as an item id, that the spec does not have;
    or a line about one spec id that gives a number in digits the spec's line for that id does not give, where that
    spec line writes its numbers in digits too. Fuzzy (warns): anything else that differs, such as a number in words
    against one in digits, or an id-like name (``S3``) in running text. A binary file is listed, never compared."""
    known = _spec_id_texts(spec_text, spec_steps)
    spec_format = _id_format(known)
    clear: list[str] = []
    fuzzy: list[dict] = []
    for rel in reads:
        if not rel.endswith(SIDE_TEXT):
            continue  # a binary file is listed on the Read beside line but never compared
        text = (project / rel).read_text(encoding="utf-8", errors="replace")
        current = None  # the one id a heading or a line named; the lines under it, with no id, are about it
        mermaid = fenced = False
        for number, line in enumerate(text.splitlines(), 1):
            if line.lstrip().startswith("```"):
                fenced = not fenced
                mermaid = fenced and "mermaid" in line
            ids = list(dict.fromkeys(_SIDE_ID.findall(line)))
            unknown = [ident for ident in ids if ident not in known]
            items = [ident for ident in unknown if spec_format and spec_format.fullmatch(ident)
                     and _as_item_id(line, ident, mermaid)]
            if items:
                clear.append(f"{rel} line {number} names {', '.join(items)}, which the spec does not have")
                current = None
                continue
            if unknown:
                fuzzy.append({"file": rel, "line": number,
                              "said": f"names {', '.join(unknown)}, which the spec does not have as an item id; "
                                      "it is read as a name, not as an item"})
            ids = [ident for ident in ids if ident in known]
            if len(ids) > 1 or (not ids and not unknown and line.lstrip().startswith(("#", "```"))):
                current = None
                continue
            current = ids[0] if ids else current
            if current is None:
                continue
            digits, words = _numbers(line)
            spec_digits, spec_words = _numbers(known[current])
            extra = sorted(digits - spec_digits)
            if extra and spec_digits and spec_words <= words:
                clear.append(f"{rel} line {number} says {', '.join(extra)} for {current}, which the spec's "
                             f"{current} does not say")
            elif extra or words - spec_words:
                said = ", ".join(extra + sorted(words - spec_words))
                spec_said = ", ".join(sorted(spec_digits) + sorted(spec_words)) or "no number"
                fuzzy.append({"file": rel, "line": number,
                              "said": f"says {said} for {current}, where the spec's {current} says {spec_said}"})
    return clear, fuzzy


def _warning(row: dict) -> str:
    return f"{row['file']} line {row['line']} {row['said']}"


def _side_risk(row: dict) -> str:
    """The plan.md Risks line of one fuzzy mismatch: the side file and what differs; the plan follows the spec."""
    return (f"The side file {row['file']} differs from the spec at line {row['line']}: it {row['said']}. The spec "
            "is the source of truth, so the plan follows the spec.")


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
    spec_text = _spec_text(project, slug)
    facts = spec_facts(spec_text)
    reads = side_files(project, slug)
    clashes, fuzzy = side_clashes(project, slug, spec_text, facts["steps"], reads)
    missing = []
    if not facts["primary_user"]:
        missing.append("a primary user (a `Primary user:` line or a filled line under Users and journeys)")
    if not facts["v0"]:
        missing.append("a v0 (a Goals line or a step outcome that starts with v0)")
    if not facts["non_goals"]:
        missing.append("non-goals (at least one filled line under Non-goals)")
    blocking = _blocking_holds(state, slug)
    for hold in blocking:
        missing.append(f"an answer to question {handle(hold['question'])}, which holds planning: {hold['text']}")
    return {"slug": slug, "facts": facts, "missing": missing, "reads": reads, "clashes": clashes,
            "warnings": [_warning(row) for row in fuzzy], "side_risks": [_side_risk(row) for row in fuzzy],
            "kept_open": kept_open_risks(state, slug, {hold["question"] for hold in blocking})}


def kept_open_risks(state: dict, slug: str, blocking: set[str]) -> list[str]:
    """Ready with leftovers: each open question on the spec that does not hold planning is kept open, and becomes
    its own Risks line of plan.md. Nobody is asked to park, keep or answer it here; answering is settle-questions."""
    from crav1_2.questions import open_questions  # noqa: PLC0415

    return [f"Question {handle(row['id'])} is kept open and the plan goes around it until it is answered: "
            + " ".join(row["question"].split())
            for row in open_questions(state=state, slug=slug) if row["id"] not in blocking]


def _stop(found: dict) -> None:
    slug = found["slug"]
    if found.get("clashes"):
        raise EngineError(f"Refused: plan check stops for {slug}. The spec is the source of truth, and an export, "
                          "a diagram or an ADR beside it contradicts it: " + "; ".join(found["clashes"])
                          + f". Change the spec with tighten-spec, `{wt.one_x('crav1-tighten-spec', slug)}`, or "
                          f"write the export again from the spec with export-spec, "
                          f"`{wt.one_x('crav1-export-spec', slug)}`. Nothing was written.")
    if found["missing"]:
        raise EngineError(f"Refused: plan check stops for {found['slug']}. Missing: " + "; ".join(found["missing"])
                          + f". Tighten the spec first: `{wt.command('walk', None, found['slug'])}`.")


def check_word(project: Path, args: list[str]) -> dict:
    slug = _one_slug(args, "check")
    found = check(project, slug)
    _stop(found)
    facts = found["facts"]
    text = (f"Plan check for {slug}: ready to plan.\n- Primary user: {facts['primary_user']}\n- v0: {facts['v0']}\n"
            f"- Non-goals: {len(facts['non_goals'])}\n- Steps: {len(facts['steps'])}\n"
            f"- Read beside spec.md: {', '.join(found['reads']) or 'nothing else'}\n"
            f"- Kept-open questions, each its own Risks entry in plan.md: {len(found['kept_open'])}\n"
            + "".join(f"  - {line}\n" for line in found["kept_open"])
            + f"- Warnings, side files that differ from the spec without contradicting it, each its own Risks "
              f"entry in plan.md: {len(found['warnings'])}\n"
            + "".join(f"  - Warning: {line}\n" for line in found["warnings"]) + "Wrote nothing.\n")
    return {"wrote": False, "slug": slug, "ready": True, "facts": facts, "reads": found["reads"],
            "kept_open": found["kept_open"], "warnings": found["warnings"], "text": text,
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
    slug = _one_slug(args, "missed")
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


def parse_payload(payload: dict | None, facts: dict, ids: set[str], spec_text: str = "") -> dict:
    """The checked plan and tasks. Refuses a field the shape does not have, a task with no covers, a covers id the
    spec does not have, a build task with no lint or verify kind, and an after that names a later task."""
    from crav1_2 import plan_checks as pc  # noqa: PLC0415
    from crav1_2.task_add import check_fields  # noqa: PLC0415

    if not isinstance(payload, dict) or not set(payload) <= PAYLOAD_KEYS or "plan" not in payload \
            or "tasks" not in payload:
        raise EngineError('Refused: plan write reads one JSON object: {"plan": {"constraints", "approach", '
                          '"risks"}, "linter"?, "no_linter"?, "missed"?, "tasks": [...], "pieces"?, "security"?}.')
    plan = payload["plan"]
    if not isinstance(plan, dict) or not set(plan) <= set(PLAN_KEYS):
        raise EngineError(f"Refused: plan holds only {', '.join(PLAN_KEYS)}: build reasoning, no tasks.")
    out_plan = {key: _lines(plan.get(key), f"plan {key}", need=key == "approach") for key in PLAN_KEYS}
    linter = payload.get("linter")
    if linter is not None and not (isinstance(linter, str) and _LINTER.fullmatch(linter)):
        raise EngineError("Refused: linter is one word, the repo's linter, as in ruff.")
    # No linter (C071): stop before Build until the user adds one or goes on without; nothing is installed.
    without = pc.linter_choice(linter, payload.get("no_linter"))
    rows = payload["tasks"]
    if not isinstance(rows, list) or not rows or len(rows) > MAX_TASKS:
        raise EngineError(f"Refused: tasks is a list of 1 to {MAX_TASKS} tasks; split a big spec into steps.")
    step_ids = [step["id"] for step in facts["steps"]]
    tasks = []
    labels: set[str] = set()
    for number, row in enumerate(rows, 1):
        if not isinstance(row, dict) or not set(row) <= TASK_KEYS or "label" not in row:
            raise EngineError(f"Refused: task #{number} is an object with label, and step, covers, checks, files, "
                              "after, steps, verify_note, edge, algorithm, touches or owner.")
        label = _lines([row["label"]], f"the label of task #{number}", need=True)[0]
        if label.casefold() in labels:
            raise EngineError(f"Refused: two tasks are called {label}.")
        labels.add(label.casefold())
        fields = {key: row[key] for key in ("step", "covers", "checks", "files", "owner") if key in row}
        fields = check_fields(fields)
        name = f"task #{number} ({label})"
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
        if without and "lint" in checks:
            raise EngineError(f"Refused: {name} has a lint check, but the repo has no linter for this code and the "
                              "user chose to go on without one.")
        if not without and "manual" not in checks and "host-setup" not in checks and "lint" not in checks:
            raise EngineError(f"Refused: {name} is a build task with no lint check; each build task names the "
                              "linter and its verify kinds.")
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
        # The checks this task needs (C071): its kinds, its named checks and what they are for.
        note = pc.check_note(row.get("verify_note"), name)
        extras = {key: pc.check_extra(row, key, name) for key in pc.EXTRA_KEYS}
        pc.check_task(name, label, checks, note, extras, spec_text)
        if note:
            fields["verify_note"] = note
        tasks.append({"label": label, **fields, "after": list(after), "steps": steps, "number": number,
                      **{key: value for key, value in extras.items() if value}})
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


def render_plan(title: str, plan: dict, built: list[str], linter: str | None, old: str | None = None) -> str:
    """plan.md: build reasoning only. No task, check box or acceptance line."""
    from crav1_2.plan_checks import NO_LINTER, NO_LINTER_LINE  # noqa: PLC0415

    said = NO_LINTER_LINE if linter == NO_LINTER else f"Lint with {linter}."
    constraints = list(plan["constraints"]) + ([said] if linter else [])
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
        data.update({key: task[key] for key in ("step", "covers", "checks", "files", "verify_note", "owner")
                     if task.get(key)})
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
          pieces: list[dict] | None = None, choices: dict[str, dict] | None = None,
          extra: list[str] | None = None) -> str:
    """The one plain recap card: the missed points first, then plan.md, the built pieces with their three choices,
    then the tasks by spec step, then the ``extra`` lines of the checks each task needs (C071)."""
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
        for key, said in (("edge", "edge"), ("algorithm", "algorithm"), ("touches", "touches what already works"),
                          ("verify_note", "named checks")):
            if row.get(key):
                lines.append(f"  {said}: {row[key]}")
        if kind(row) == "guided":
            lines.append(f"  steps file: {manual_rel(slug, row['handle'])}")
    new = len([row for row in rows if not row.get("kept")])
    lines += list(extra or [])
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
    spec_text = _spec_text(project, slug)
    parsed = parse_payload(payload, facts, ids, spec_text)
    step_ids = [step["id"] for step in facts["steps"]]
    order = _ordered(parsed["tasks"], step_ids)
    # What have I missed runs before the cut (A5 D7); its points go to the user on the card.
    from crav1_2.plan_checks import algorithm_points  # noqa: PLC0415

    points = missed(project, slug, state, order, parsed["missed"] + algorithm_points(spec_text, order))
    # Each built piece gets finish, add-a-test or leave (2.0.0-alpha.47); the yes refuses a piece with no choice.
    pieces = built_piece_rows(state, slug)
    choices = parse_pieces(payload.get("pieces"), pieces, slug, need=yes)
    order = order + piece_tasks(pieces, choices, len(order) + 1)
    slice_rec = vm.slices_by_slug(state)[slug]
    events, rows = _cut(state, slug, slice_rec["slice"], order)
    # The checks each task needs (C071): the kept security checks, each mapped to a task, as the card's trace.
    from crav1_2 import plan_checks as pc  # noqa: PLC0415

    handles = vm.task_handles(state)
    existing = {handles[task["task"]]: {"task": task["task"], "handle": handles[task["task"]]}
                for task in vm.slice_tasks(state, slice_rec["slice"]) if not task.get("removed")}
    trace, links = pc.security_trace(pc.security_checks(state, slug, spec_text), payload.get("security"), rows,
                                     existing, facts["non_goals"], slug, need=yes)
    extra = ["", "Kept security checks, each mapped to a task (the trace):", *trace] if trace else []
    # The kept test suggestions that are acceptance lines map to a task and keep their kind; dismissed ones stay out.
    active = [{**task, "handle": handles[task["task"]]} for task in vm.slice_tasks(state, slice_rec["slice"])
              if not task.get("removed")]
    extra += pc.suggestion_trace(state, slug, spec_text, ids, rows, active, need=yes)
    # The prod verify rule and its lint: a Risks line's task #N names that task's handle in plan.md.
    parsed["plan"]["risks"] = pc.resolve_places(parsed["plan"]["risks"], rows)
    problems = pc.prod_problems(rows, parsed["plan"]["risks"])
    # Ready with leftovers (C068): each kept-open question is its own Risks line; the user is not asked about it.
    parsed["plan"]["risks"] += [line for line in found["kept_open"] if line not in parsed["plan"]["risks"]]
    # A fuzzy side-file mismatch warns: one Risks line each, naming the side file and what differs; nobody is asked.
    for line in found["side_risks"]:
        if line not in parsed["plan"]["risks"]:
            parsed["plan"]["risks"].append(line)
    extra += pc.prod_lines(rows) + ["", "Prod lint before the cut:", *(f"- {line}" for line in problems),
                                    pc.lint_line(problems)]
    if yes and problems:
        raise EngineError(f"Refused: the plan lint found {len(problems)} problem{'s' if len(problems) != 1 else ''}: "
                          + " ".join(problems) + f" {pc.lint_line(problems)} Nothing was written.")
    # C046: a constraint where a named person gives a yes before something becomes one approval holding its tasks.
    from crav1_2 import approval_items  # noqa: PLC0415

    approval_lines, approvals = approval_items.plan_approvals(state, slice_rec["slice"], spec_text, rows,
                                                              payload.get("approvals"), need=yes)
    extra += approval_lines
    created = len(events)
    events += pc.link_events(state, links, len(order))
    linked = len(events) - created
    title = vm.label(state, slice_rec["slice"])
    old_plan = project / spec_rel(slug, "plan.md")
    text = render_plan(title, parsed["plan"], piece_lines(pieces, choices), parsed["linter"],
                       old_plan.read_text(encoding="utf-8") if old_plan.is_file() else None)
    card = recap(slug, points, text, rows, facts["steps"], pieces, choices, extra)
    guided = [row for row in rows if "manual" in row["checks"] and not row.get("kept")]
    manual = [manual_rel(slug, row["handle"]) for row in guided]
    out = {"slug": slug, "missed": points, "plan": spec_rel(slug, "plan.md"), "plan_text": text,
           "warnings": found["warnings"],
           "tasks": [{key: row.get(key) for key in ("handle", "label", "step", "covers", "checks", "files", "waits",
                                                    "kept")} for row in rows], "manual": manual, "card_text": card,
           "pieces": [{"name": row["name"], "choice": (choices.get(row["name"]) or {}).get("choice")}
                      for row in pieces]}
    if not yes:
        return {**out, "wrote": False,
                "text": card + f"Would write {spec_rel(slug, 'plan.md')} and append {created} task.created"
                               + (f" and {linked} task.changed (security links)" if linked else "")
                               + (f" and {len(approvals)} approval.requested" if approvals else "")
                               + ". Wrote nothing.\n",
                "ending": wt.run_next("Say yes to write the plan and cut the tasks; the skill adds yes to the same "
                                      "words:", "walk", "make-plan", slug)}
    for rel in manual:
        if (project / rel).exists():
            raise EngineError(f"Refused: {rel} already exists; a cut never writes over a steps file.")
    from crav1_2.ship_git import event as new_event  # noqa: PLC0415

    events += [new_event("approval.requested", data) for data in approvals]
    if events:
        append_events(project, events)
    guarded_plan_write(project, slug, text)
    for rel, row in zip(manual, guided):
        guarded_write(project, rel, manual_stub(row).encode("utf-8"))
    views = _views(project, slug)
    return {**out, "wrote": True, "appended": [event["type"] for event in events], "views": views,
            "text": f"Wrote {spec_rel(slug, 'plan.md')} (build reasoning only) and cut {created} tasks as "
                    "task.created events" + (f", with {len(manual)} guided steps files" if manual else "")
                    + (f", and linked {linked} tasks to the kept security findings they prove" if linked else "")
                    + (f", and requested {len(approvals)} approval{'s' if len(approvals) != 1 else ''} the "
                       "constraints ask for (approval.requested; no yes is recorded)" if approvals else "") + ".\n",
            "ending": wt.run_next("Review the plan with one fresh agent, then walk its findings one at a time:",
                                  "walk", "review-plan", slug)}


def lint_word(project: Path, args: list[str]) -> dict:
    """``plan lint <slug>`` (C071): the prod lint of the spec as it is now, its tasks on the log and the Risks of
    plan.md. One line per problem, then ``Lint: N problems.`` Writes nothing."""
    from crav1_2.plan_checks import lint_line, slice_lint  # noqa: PLC0415

    slug = _one_slug(args, "lint")
    state = _state(project)
    if slug not in vm.slices_by_slug(state):
        raise EngineError(f"Refused: {slug} has no record yet, so it has no plan to lint.")
    problems = slice_lint(project, state, slug)
    text = "".join(f"{line}\n" for line in problems) + lint_line(problems) + "\n"
    ending = wt.run_next("Fix each problem in the plan, then cut again:", "walk", "make-plan", slug) if problems \
        else wt.run_next("Review the plan with one fresh agent:", "walk", "review-plan", slug)
    return {"wrote": False, "slug": slug, "ok": not problems, "problems": problems, "text": text, "ending": ending}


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
        return lint_word(project, args[1:])
    if args and args[0] in ("review", "patch"):
        from crav1_2.plan_review import patch_word, review_word  # noqa: PLC0415  the review-plan part

        return (review_word if args[0] == "review" else patch_word)(project, args[1:])
    raise EngineError(f"Refused: plan takes check, missed, write, lint, review or patch. Words: `{USAGE}`.")


__all__ = ["CHECKS", "COVER_ID", "SECTIONS", "built_pieces", "check", "missed", "plan_word", "render_plan",
           "spec_facts"]
