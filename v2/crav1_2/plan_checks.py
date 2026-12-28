"""The checks each task needs (C071), run by ``plan write`` on the cut before the recap card.

A task names its verify kinds in ``checks`` (words from ``event_types.CHECKS``) and, when it needs them, its named
checks in ``verify_note``: one line, items split by ``;``, each item ``<kind>: <named check>``. A kind is one check
or many, never one test per kind, so a kind needs no item and may have several.

- Always available: ``unit``, ``system``, ``browser``, and ``integration`` only when an edge exists: a task with
  ``integration`` names the two parts that meet in ``edge``.
- Only when needed: ``contract`` (an item naming the shared API or message shape), ``load`` or ``speed`` (an item
  that quotes a limit the spec states, word for word), ``accessibility`` (with a ``browser`` check), ``ui`` (an item
  naming the screen's check in its own words), ``golden`` or ``property`` (a task with ``algorithm``).
- Smoke after deploy, chaos and fuzzing for its own sake stay out: they are no kind, and a label or an item that
  plans one is refused. A property check for an algorithm stays.
- An algorithm the spec states (``algorithm``) gets at least three named checks, corner cases of the stated
  behaviour among them. A spec line that names an algorithm while no task does is a point before the cut.
- Touching behaviour that already works (``touches``) gets a regression check: an item that names ``regression``.
  Two parts that meet (``edge``) get an integration check. Regression is a named check, never a kind.
- No linter: ``linter`` is ``none``. The cut stops before Build until ``no_linter`` holds the user's choice,
  ``add-one`` (the run stops; the user adds one) or ``go-on-without`` (no task names ``lint``, and plan.md says
  none). Nothing is installed, and no build command is named.
- Kept security checks (the open kept security findings on the log, which ``system/security.md`` shows, and the
  lines of a spec's ``## Security`` section) each map to a task in ``security``: ``#N`` (a task of this cut) or
  ``covered by T#`` (a task that already proves it). A finding mapped so is linked to that task (``task.changed``
  ``links``), the trace the close-check reads. A clash with a non-goal (``clash: <the non-goal>``) stops the cut
  and names tighten-spec; the yes is refused while a check has no task.
- A kept suggestion from suggest-tests that is already an acceptance line (its ``where`` names a spec item) maps
  to a task that covers that item and keeps the kind its words name. A dismissed suggestion, or a line under a
  spec's ``## Dismissed test suggestions``, is not planned.
"""

from __future__ import annotations

import re

from crav1_2.errors import EngineError
from crav1_2.event_types import CHECKS

# The verify kinds: what proves a task. lint and typecheck are the linter's; manual and host-setup make the kind.
ALWAYS = ("unit", "system", "browser", "integration")
WHEN_NEEDED = ("contract", "load", "speed", "accessibility", "ui", "golden", "property")
LIMIT_KINDS = ("load", "speed")
ALGORITHM_KINDS = ("golden", "property")
NAMED_KINDS = ("contract", "ui")
NOTE_CAP = 600
STAY_OUT = re.compile(r"\b(?:smoke|chaos|fuzz(?:es|ed|ing|er)?)\b", re.I)
_ITEM = re.compile(r"^(?P<kind>[a-z][a-z-]*)\s*(?::|—|–)\s*(?P<check>\S.*)$")
_QUOTE = re.compile(r'"([^"]+)"|`([^`]+)`|“([^”]+)”')
EXTRA_KEYS = ("edge", "algorithm", "touches")
# An algorithm gets several named checks, corner cases among them; touching what works gets a regression check.
ALGORITHM_CHECKS = 3
CORNER = re.compile(r"\bcorner\b", re.I)
REGRESSION = re.compile(r"\bregression\b", re.I)
ALGORITHM_WORD = re.compile(r"\balgorithms?\b", re.I)
# A kept security check maps to a task of the cut (#2) or is covered by one (covered by T1); a clash stops the cut.
_PLACE = re.compile(r"^#([1-9]\d*)$")
_COVERED = re.compile(r"^covered by (T[1-9]\d*)$", re.I)
_CLASH = re.compile(r"^clash:\s*(\S.*)$", re.I)
# A kept suggestion is an acceptance line when its where names a spec item.
_ITEM_REF = re.compile(r"^(?:AC|A)[1-9]\d*(?![\w])")
# No linter for the code the tasks touch: the user adds one or goes on without.
NO_LINTER = "none"
NO_LINTER_CHOICES = ("add-one", "go-on-without")
NO_LINTER_LINE = ("No linter or checker covers the code these tasks touch; the user chose to go on without one, "
                  "and none was installed.")


def note_items(note: str | None) -> list[str]:
    """The ``;`` items of a verify note, each trimmed, empty ones dropped."""
    return [" ".join(item.split()) for item in (note or "").split(";") if item.strip()]


def item_kind(item: str) -> str | None:
    """The kind an item names first (``unit: ...``), when it is a checks word."""
    found = _ITEM.match(item)
    return found.group("kind") if found and found.group("kind") in CHECKS else None


def kind_items(items: list[str], kind: str) -> list[str]:
    return [item for item in items if item_kind(item) == kind]


def quotes(text: str) -> list[str]:
    return [" ".join(next(part for part in found.groups() if part).split()) for found in _QUOTE.finditer(text)]


def check_note(value: object, name: str) -> str | None:
    """A verify note: one line of at most ``NOTE_CAP`` characters, or nothing."""
    if value is None:
        return None
    if not isinstance(value, str) or not value.strip() or "\n" in value or "\r" in value or len(value) > NOTE_CAP \
            or "<!--" in value:
        raise EngineError(f"Refused: verify_note of {name} is one line of at most {NOTE_CAP} characters, its "
                          "named checks split by ;.")
    return " ".join(value.split())


def check_extra(row: dict, key: str, name: str) -> str | None:
    value = row.get(key)
    if value is None:
        return None
    if not isinstance(value, str) or not value.strip() or "\n" in value or "\r" in value or len(value) > 300:
        raise EngineError(f"Refused: {key} of {name} is one line of at most 300 characters.")
    return " ".join(value.split())


def check_task(name: str, label: str, checks: list[str], note: str | None, extras: dict, spec_text: str) -> None:
    """The kind rules for one task of the cut. Refuses the first rule it breaks, by name."""
    items = note_items(note)
    for text in [label, *items]:
        if STAY_OUT.search(text):
            raise EngineError(f"Refused: {name} plans a smoke, chaos or fuzz check ({text}). Smoke after deploy, "
                              "chaos and fuzzing for its own sake stay out of a plan; a property check for an "
                              "algorithm stays (checks property, with algorithm).")
    for item in items:
        kind = item_kind(item)
        if kind and kind not in checks:
            raise EngineError(f"Refused: {name} names a {kind} check in verify_note ({item}) but has no {kind} in "
                              "checks.")
    if "integration" in checks and not extras.get("edge"):
        raise EngineError(f"Refused: {name} has an integration check but no edge. An integration check is only for "
                          "the boundary where two parts meet: name them in edge, or use unit or system.")
    flat = " ".join((spec_text or "").split())
    for kind in LIMIT_KINDS:
        if kind not in checks:
            continue
        quoted = [quote for item in kind_items(items, kind) for quote in quotes(item)]
        if not any(quote and quote in flat for quote in quoted):
            raise EngineError(f"Refused: {name} has a {kind} check with no limit the spec states. A {kind} check "
                              f"quotes the spec's own limit in its item, as in {kind}: \"<the spec's words>\"; the "
                              "plan never invents a performance goal.")
    if "accessibility" in checks and "browser" not in checks:
        raise EngineError(f"Refused: {name} has an accessibility check with no browser check; accessibility is "
                          "named with the browser check of someone using the screen.")
    for kind in ALGORITHM_KINDS:
        if kind in checks and not extras.get("algorithm"):
            raise EngineError(f"Refused: {name} has a {kind} check but no algorithm. golden and property are for an "
                              "algorithm the spec states: name it in algorithm.")
    for kind in NAMED_KINDS:
        if kind in checks and not kind_items(items, kind):
            what = "the published API or message shape the two parts share" if kind == "contract" else \
                "the screen's check in its own words"
            raise EngineError(f"Refused: {name} has a {kind} check with no {kind} item in verify_note; name {what}, "
                              f"as in {kind}: <the check>.")
    if extras.get("algorithm"):
        corners = [item for item in items if CORNER.search(item)]
        if len(items) < ALGORITHM_CHECKS or not corners:
            raise EngineError(f"Refused: {name} builds the algorithm the spec states ({extras['algorithm']}) with "
                              f"{len(items)} named checks and {len(corners)} corner cases. An algorithm gets at "
                              f"least {ALGORITHM_CHECKS} named checks in verify_note, including corner cases of the "
                              "behaviour the spec states, as in unit: corner case <the case>; never a new rule.")
    if extras.get("touches") and not any(REGRESSION.search(item) for item in items):
        raise EngineError(f"Refused: {name} touches behaviour that already works ({extras['touches']}) but names no "
                          "regression check. Name one in verify_note that fails if that behaviour broke, as in "
                          "unit: regression <what still works>.")
    if extras.get("edge") and "integration" not in checks:
        raise EngineError(f"Refused: {name} has two parts that meet ({extras['edge']}) but no integration check; "
                          "the edge gets an integration check.")


def algorithm_points(spec_text: str, tasks: list[dict]) -> list[str]:
    """A spec line that states an algorithm, while no task of the cut names one: a point before the cut."""
    from crav1_2.finder_input import spec_lines  # noqa: PLC0415
    from crav1_2.plan import _filled  # noqa: PLC0415  the spec line without its list lead and source links

    if any(task.get("algorithm") for task in tasks):
        return []
    lines = [_filled(row["text"]) for row in spec_lines(spec_text)]
    return [f"The spec states an algorithm ({line}); name it in algorithm on the task that builds it, with several "
            "named checks and its corner cases." for line in lines if ALGORITHM_WORD.search(line)]


def linter_choice(linter: str | None, choice: object) -> bool:
    """No linter: ``linter`` is ``none`` when the repo has no linter or checker for the code the tasks touch. The
    plan stops before Build until the user picks ``add-one`` (they add one; this run stops) or ``go-on-without``
    (the cut goes on and plan.md says none). Nothing is installed and no build command is named. True when the cut
    goes on without a linter."""
    if choice is not None and linter != NO_LINTER:
        raise EngineError("Refused: no_linter goes only with linter none, when the repo has no linter.")
    if linter != NO_LINTER:
        return False
    if choice is None:
        raise EngineError("Refused: this repo has no linter or checker for the code these tasks touch, so the plan "
                          "stops before Build. Ask the user: add-one (they add a linter to the repo themselves; "
                          "nothing is installed here) or go-on-without (the plan says there is none). Put the "
                          "answer in no_linter. Nothing was written.")
    if choice not in NO_LINTER_CHOICES:
        raise EngineError(f"Refused: no_linter is one of {', '.join(NO_LINTER_CHOICES)}.")
    if choice == "add-one":
        raise EngineError("Refused: the user adds a linter to the repo first; nothing is installed here. Once it is "
                          "in, run make-plan again with its name in linter. Nothing was written.")
    return True


def security_checks(state: dict, slug: str, spec_text: str) -> list[dict]:
    """The kept security checks a plan maps: the open kept security findings of this spec, and of the system when no
    task links them yet (``crav1/sot/system/security.md`` shows them), then each filled line of the spec's own
    ``## Security`` section (``SEC1``, ``SEC2``, by place). Each: key, finding id or None, text, linked handles."""
    from crav1_2 import view_model as vm  # noqa: PLC0415
    from crav1_2.close_check import candidates, linked_tasks  # noqa: PLC0415
    from crav1_2.finder_input import spec_lines  # noqa: PLC0415
    from crav1_2.ids import handle  # noqa: PLC0415
    from crav1_2.plan import _filled  # noqa: PLC0415

    slice_id = (vm.slices_by_slug(state).get(slug) or {}).get("slice")
    reviews = state.get("reviews") or {}
    handles = vm.task_handles(state)
    out = []
    for rec in candidates(state)[0]:
        run = reviews.get(rec.get("review")) or {}
        linked = linked_tasks(state, rec["finding"])
        mine = (rec.get("slice") or run.get("slice")) == slice_id or (run.get("target") == "spec"
                                                                       and run.get("ref") == slug)
        if mine or (run.get("target") == "system" and not linked):
            out.append({"key": handle(rec["finding"]), "item": rec["finding"], "text": rec.get("text") or "",
                        "linked": [handles.get(task, task) for task in linked]})
    lines = [_filled(row["text"]) for row in spec_lines(spec_text) if row["section"].strip().casefold() == "security"]
    for number, line in enumerate([line for line in lines if line], 1):
        out.append({"key": f"SEC{number}", "item": None, "text": line, "linked": []})
    return out


def security_trace(checks: list[dict], mapping: object, rows: list[dict], existing: dict[str, dict],
                   non_goals: list[str], slug: str, *, need: bool) -> tuple[list[str], list[tuple[str, str]]]:
    """Each kept security check maps to a task: ``#N`` (a task of this cut) or ``covered by T#`` (a task that already
    proves it). A clash with a non-goal stops the cut for tighten-spec. Returns the card's trace lines and the
    (task id, finding id) links to write; with ``need`` a check with no task is refused."""
    from crav1_2 import words as wt  # noqa: PLC0415

    mapping = {} if mapping is None else mapping
    keys = [row["key"] for row in checks]
    if not isinstance(mapping, dict) or any(not isinstance(value, str) for value in mapping.values()):
        raise EngineError('Refused: security is one object, a task per kept security check: {"FN-1JA6": "#2"} or '
                          '{"SEC1": "covered by T1"}.')
    unknown = [key for key in mapping if key not in keys]
    if unknown:
        raise EngineError(f"Refused: security names {', '.join(unknown)}, which is not a kept security check of "
                          f"{slug}. Kept security checks: {', '.join(keys) or 'none'}.")
    by_number = {row["number"]: row for row in rows if row.get("number")}
    by_handle = {**existing, **{row["handle"]: row for row in rows}}
    lines, links = [], []
    for row in checks:
        said = " ".join(mapping.get(row["key"], "").split())
        name = f"{row['key']} ({row['text']})"
        clash = _CLASH.match(said)
        if clash:
            words = clash.group(1).casefold()
            hit = next((goal for goal in non_goals if words in goal.casefold() or goal.casefold() in words), None)
            if not hit:
                raise EngineError(f"Refused: the clash for {name} names no non-goal of {slug}. Non-goals: "
                                  + "; ".join(non_goals) + ".")
            raise EngineError(f"Refused: the kept security check {name} clashes with the non-goal \"{hit}\". It is "
                              "not encoded as a task: send it to tighten-spec, "
                              f"`{wt.one_x('crav1-tighten-spec', slug)}`. Nothing was written.")
        place, covered = _PLACE.match(said), _COVERED.match(said)
        target = by_number.get(int(place.group(1))) if place else by_handle.get(covered.group(1).upper()) \
            if covered else None
        if said and target is None:
            raise EngineError(f"Refused: security maps {row['key']} to {said}, which is not a task of this cut "
                              "(#N) or covered by a task of the spec (covered by T#).")
        if target is not None:
            handle_text = target.get("handle") or covered.group(1).upper()
            lines.append(f"- {name}: {handle_text}" if place else f"- {name}: covered by {handle_text}")
            if row["item"]:
                links.append((target["task"], row["item"]))
        elif row["linked"]:
            lines.append(f"- {name}: covered by {', '.join(row['linked'])}")
        elif need:
            raise EngineError(f"Refused: the kept security check {name} has no task. Map it to a task of this cut "
                              "(#N) or to the task that already proves it (covered by T#) in security. Nothing was "
                              "written.")
        else:
            lines.append(f"- {name}: no task yet; map it to #N or covered by T#")
    return lines, links


def link_events(state: dict, links: list[tuple[str, str]], after: int) -> list[dict]:
    """One ``task.changed`` per task a kept security finding maps to, its ``links`` naming the finding beside the
    links it has, so the close-check closes the finding once that task is verified and merged. ``after`` is the
    number of task.created the cut made, whose ids come first."""
    import time  # noqa: PLC0415

    from crav1_2.schema import now_utc  # noqa: PLC0415
    from crav1_2.ulid import ulid  # noqa: PLC0415

    by_task: dict[str, list[str]] = {}
    for task, finding in links:
        have = by_task.setdefault(task, list(((state.get("tasks") or {}).get(task) or {}).get("links") or []))
        if finding not in have:
            have.append(finding)
    base = int(time.time() * 1000) + after + 1  # after the cut's own task.created ids
    return [{"v": 1, "id": ulid(base + offset), "at": now_utc(), "by": "engine", "type": "task.changed",
             "data": {"task": task, "links": found}} for offset, (task, found) in enumerate(by_task.items())]


def _plain(text: str) -> str:
    return " ".join(text.split()).rstrip(".").casefold()


def named_kinds(text: str) -> list[str]:
    """The verify kinds a suggestion's own words name, in vocabulary order."""
    return [kind for kind in (*ALWAYS, "e2e", *WHEN_NEEDED) if re.search(rf"\b{re.escape(kind)}\b", text, re.I)]


def suggestion_trace(state: dict, slug: str, spec_text: str, ids: set[str], rows: list[dict],
                     existing: list[dict], *, need: bool) -> list[str]:
    """A kept suggestion from suggest-tests that is already an acceptance line (its ``where`` names a spec item)
    maps to a task that covers that item, and keeps the kind it names: a covering task has that kind in checks. A
    dismissed suggestion, or a line under a spec's ``## Dismissed test suggestions``, is not planned: a task or a
    named check that plans it is refused. Returns the card's lines, each part under its own heading; with ``need``
    a kept one with no task is refused."""
    from crav1_2.finder_input import spec_lines  # noqa: PLC0415
    from crav1_2.ids import handle  # noqa: PLC0415
    from crav1_2.plan import _filled  # noqa: PLC0415
    from crav1_2.tests_suggest import dismissed, kept  # noqa: PLC0415

    gone = [(handle(rec["suggestion"]), rec["text"]) for rec in dismissed(state, slug)]
    gone += [("spec", _filled(row["text"])) for row in spec_lines(spec_text)
             if row["section"].strip().casefold() == "dismissed test suggestions" and _filled(row["text"])]
    planned = {_plain(row["label"]): row for row in rows}
    for row in rows:
        for item in note_items(row.get("verify_note")):
            found = _ITEM.match(item)
            planned.setdefault(_plain(found.group("check") if found else item), row)
    for who, text in gone:
        row = planned.get(_plain(text))
        if row is not None and not row.get("kept"):
            raise EngineError(f"Refused: {row['label']} plans the dismissed test suggestion {text} ({who}). A "
                              "dismissed suggestion is not planned; bring it back with suggest-tests first.")
    tasks = [*rows, *existing]
    lines = []
    for rec in kept(state, slug):
        ref = _ITEM_REF.match(rec.get("where") or "")
        if not ref or ref.group(0) not in ids:
            continue
        item, kinds = ref.group(0), named_kinds(rec["text"])
        name = f"{handle(rec['suggestion'])} {rec['text']} ({item}" + (f", {', '.join(kinds)}" if kinds else "") + ")"
        covering = [task for task in tasks if item in (task.get("covers") or [])]
        keeping = [task for task in covering if set(kinds) <= set(task.get("checks") or [])]
        if covering and not keeping:
            raise EngineError(f"Refused: the kept suggestion {name} names {', '.join(kinds)}, but no task that "
                              f"covers {item} has it in checks. A kept suggestion keeps its named kind; never "
                              "replace it with another.")
        if keeping:
            shown = list(dict.fromkeys(task["handle"] for task in keeping if task.get("handle")))
            lines.append(f"- {name}: {', '.join(shown)}")
        elif need:
            raise EngineError(f"Refused: the kept suggestion {name} is an acceptance line with no task. Map it to a "
                              f"task that covers {item}" + (f" with {', '.join(kinds)} in checks" if kinds else "")
                              + ". Nothing was written.")
        else:
            lines.append(f"- {name}: no task yet; a task that covers {item} maps it")
    out = ["", "Kept test suggestions that are acceptance lines, each with its task and kind:", *lines] if lines else []
    if gone:
        out += ["", "Dismissed test suggestions, not planned:"] + [f"- {text} ({who})" for who, text in gone]
    return out


__all__ = ["ALWAYS", "WHEN_NEEDED", "algorithm_points", "check_note", "check_task", "item_kind", "link_events",
           "linter_choice", "note_items", "quotes", "security_checks", "security_trace", "suggestion_trace"]
