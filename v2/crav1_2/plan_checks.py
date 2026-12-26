"""The checks each task needs, and the prod-write lint (2.0.0-alpha.49 builds, C071; owner decision 2026-12-26).

``plan write`` (``crav1_2.plan``) runs ``task_problem`` on every task it cuts. The rules:

- **Kinds.** ``event_types.CHECKS`` holds the 1.x verify kinds next to the 2.0 ones. Always available: ``unit``,
  ``system``, ``browser`` and ``integration``. Only when needed: ``contract``, ``load`` and ``speed`` (only with a
  limit the spec states, quoted in ``limit``), ``accessibility`` (only beside a ``browser`` check), ``ui``,
  ``golden`` and ``property``. A kind is one check or many: nothing counts one test per kind.
- **Integration only where two parts meet.** ``integration`` needs an ``edge`` (the two parts that meet), and a task
  that names an edge has an ``integration`` check.
- **Regression.** A task that ``touches`` behaviour that already works has a ``regression`` check.
- **An algorithm** (``algorithm``: its name in the spec) gets several named checks in ``verify``, at least
  ``ALGORITHM_CHECKS``, and at least one of them is a ``corner case:`` of the stated behaviour.
- **Out of a plan.** Smoke after deploy, chaos and fuzzing for its own sake are refused by name; ``property`` stays.
- **Prod verify.** A prod check only reads (health, version, config, existence). A verify item that targets prod and
  writes is refused on any task but one marked ``prod-write``, which is its own task (no build checks) with an
  ``owner``. A guided (``manual``) task whose steps write to prod needs an ``owner`` too. The engine adds the Risks
  line that names the task's handle, and the recap card says the yes on it is the user's yes for that write.

``plan lint <slug>`` reads plan.md (its ``## Checks`` and ``## Risks`` lines), the tasks on the log and each guided
task's steps file. It reads each ``;`` item and flags only a prod target that writes: a prod verify with a write, a
prod-write task with no owner or no Risks line naming it, and a manual prod task that drops or changes data without
both. File names such as ``main.prod.bicepparam``, ``PROD-like`` data, and ``unit``, ``contract``, ``integration`` and
local compile items are never flagged. It ends with ``Lint: N problems.`` and writes nothing.
"""

from __future__ import annotations

import re
from pathlib import Path

from crav1_2.errors import EngineError

ALWAYS = ("unit", "system", "browser", "integration")
WHEN_NEEDED = ("contract", "load", "speed", "accessibility", "ui", "golden", "property")
LIMITED = ("load", "speed")
# What stays out of a plan, by name (1.x checks.md): smoke after deploy, chaos and fuzzing for its own sake.
OUT_OF_PLAN = ("smoke", "smoke-after-deploy", "chaos", "fuzz", "fuzzing")
NO_LINTER = "none"
ALGORITHM_CHECKS = 3
CORNER = "corner case:"
PROD_WRITE_KIND = "prod-write"

# The 1.x prod verify rule (1.196.0), judged per item and target since 1.197.0.
PROD_WRITE = re.compile(r"\b(?:write|writes|create|creates|post|put|delete|deletes|insert|update|send|sends|publish|"
                        r"trigger|run the job|load|import|submit|change|changes|migrate|seed|drop|drops|alter|"
                        r"truncate|purge)\b", re.I)
FILE_NAME = re.compile(r"\S+\.(?:bicepparam|bicep|json|ya?ml|tf|tfvars|env|ps1|sh|py|sql|md)\b", re.I)
PROD_LIKE = re.compile(r"\b(?:prod|production|prd)-(?:like|style|shaped|sized)\b", re.I)
PROD_TARGET = re.compile(
    r"\b(?:on|in|against|to|into)\s+(?:the\s+)?(?:prod|production|prd)\b"
    r"|\b(?:prod|production|prd)\s+(?:stage|environment|env|slot|subscription|resource group|database|db|tables?)\b"
    r"|\b[\w-]+-(?:prod|prd)\b|^\s*(?:prod|production|prd)\s*:", re.I)
EXEMPT_ITEM = re.compile(r"^\s*(?:unit|contract|integration)\b|\b(?:compiles?|build-params|bicep build|lint|"
                         r"what-if|dry-run|unit tests?)\b", re.I)
OWNER = re.compile(r"\bowner:\s*\S", re.I)
CHECK_LINE = re.compile(r"^- (T\d+) \(([^)]*)\): (.*)$")


def _clean(text: str) -> str:
    return PROD_LIKE.sub(" ", FILE_NAME.sub(" ", text))


def prod_write_items(note: str) -> list[str]:
    """The ``;`` items of a verify note that write to prod: a prod target, not exempt, with a write verb."""
    hits = []
    for item in _clean(note or "").split(";"):
        text = item.strip()
        if not text or EXEMPT_ITEM.search(text):
            continue
        if PROD_TARGET.search(text) and PROD_WRITE.search(text):
            hits.append(" ".join(text.split()))
    return hits


def _norm(text: str) -> str:
    return " ".join(str(text or "").split()).casefold()


def out_of_plan(name: str, checks: object) -> None:
    """Refuse smoke, chaos and fuzz by name, before the shape check gives its general refusal."""
    for word in checks if isinstance(checks, list) else []:
        if isinstance(word, str) and word.casefold() in OUT_OF_PLAN:
            raise EngineError(f"Refused: {name} names {word}. Smoke after deploy, chaos and fuzzing for its own sake "
                              "stay out of a plan; a property check for an algorithm stays.")


def items(row: dict) -> list[str]:
    return [part.strip() for part in str(row.get("verify") or "").split(";") if part.strip()]


def task_problem(name: str, row: dict, checks: list[str], spec_text: str) -> None:
    """Refuse a task whose checks break the C071 rules. ``row`` is the task as given, ``checks`` its checked list."""
    has = set(checks)
    verify = items(row)
    if "integration" in has and not row.get("edge"):
        raise EngineError(f"Refused: {name} has an integration check but names no edge. An integration check is "
                          "only for two parts that meet: say which in edge.")
    if row.get("edge") and "integration" not in has:
        raise EngineError(f"Refused: {name} names an edge where two parts meet ({row['edge']}) but has no "
                          "integration check.")
    for kind in LIMITED:
        if kind in has:
            limit = row.get("limit")
            if not limit or not re.search(r"\d", limit) or _norm(limit) not in _norm(spec_text):
                raise EngineError(f"Refused: {name} has a {kind} check but quotes no limit the spec states. A load "
                                  "or speed check needs the spec's own limit, quoted in limit; the plan never "
                                  "invents a performance goal.")
    if "accessibility" in has and "browser" not in has:
        raise EngineError(f"Refused: {name} has an accessibility check with no browser check; accessibility is "
                          "checked in the browser.")
    if row.get("algorithm"):
        corners = [item for item in verify if item.casefold().startswith(CORNER)]
        if len(verify) < ALGORITHM_CHECKS or not corners:
            raise EngineError(f"Refused: {name} builds the algorithm {row['algorithm']}, which gets several named "
                              f"checks in verify (at least {ALGORITHM_CHECKS}, separated by ;), with at least one "
                              f"`{CORNER}` of the behaviour the spec states.")
    if row.get("touches") and "regression" not in has:
        raise EngineError(f"Refused: {name} touches behaviour that already works ({row['touches']}) and needs a "
                          "regression check.")
    if "regression" in has and not row.get("touches"):
        raise EngineError(f"Refused: {name} has a regression check but names no working behaviour in touches.")
    writes = prod_write_items(row.get("verify") or "")
    if PROD_WRITE_KIND in has:
        if not row.get("owner"):
            raise EngineError(f"Refused: {name} writes to production and names no owner. A prod write is its own "
                              "task marked prod-write, with an owner, the user's yes and a Risks line.")
        if has & {"lint", "typecheck", *ALWAYS, *WHEN_NEEDED}:
            raise EngineError(f"Refused: {name} is a prod write and also a build task. A prod write is its own "
                              "task: give it prod-write (and manual for steps a person follows) only.")
    elif writes:
        raise EngineError(f"Refused: {name} verifies on prod with more than a read ({'; '.join(writes)}). A prod "
                          "check only reads (health, version, config, existence); verify on dev or test, and make "
                          "the prod write its own task marked prod-write with an owner.")
    if "manual" in has and PROD_WRITE_KIND not in has and manual_prod_write(row) and not row.get("owner"):
        raise EngineError(f"Refused: {name} is a manual task that changes production data and names no owner. It "
                          "needs an owner, the user's yes and a Risks line.")


def manual_prod_write(row: dict) -> list[str]:
    """The steps (and label) of a guided task that write to prod."""
    return prod_write_items("; ".join([str(row.get("label") or ""), *[str(s) for s in row.get("steps") or []]]))


def writes_prod(row: dict) -> bool:
    checks = row.get("checks") or []
    return PROD_WRITE_KIND in checks or ("manual" in checks and bool(row.get("owner")) and bool(manual_prod_write(row)))


def check_line(row: dict) -> str | None:
    """The plan.md ``## Checks`` line of one cut task, or None when it says nothing past its checks."""
    parts = items(row)
    for key in ("algorithm", "edge", "touches", "owner"):
        if row.get(key):
            parts.append(f"{key}: {row[key]}")
    if row.get("limit"):
        parts.append(f'limit: "{row["limit"]}"')
    if row.get("suggestions"):
        parts.append("suggestions: " + ", ".join(row["suggestions"]))
    if not parts:
        return None
    return f"- {row['handle']} ({', '.join(row['checks'])}): " + "; ".join(parts)


def risk_line(row: dict) -> str:
    return (f"{row['handle']} {row['label']} writes to production (owner: {row['owner']}); it runs only after the "
            "user's own yes.")


def suggestion_problem(name: str, row: dict, checks: list[str], kept: dict, dismissed: dict) -> None:
    """A kept suggestion a task maps keeps its named kind; a dismissed one is never planned."""
    from crav1_2.event_types import CHECKS  # noqa: PLC0415

    for ref in row.get("suggestions") or []:
        key = str(ref).upper()
        if key in dismissed:
            raise EngineError(f"Refused: {name} plans {key}, a dismissed test suggestion. A dismissed suggestion is "
                              "not planned unless it is brought back.")
        if key not in kept:
            raise EngineError(f"Refused: {name} maps {key}, which is not a kept test suggestion of this spec.")
        named = [word for word in re.findall(r"[a-z][a-z-]*", kept[key].casefold()) if word in CHECKS]
        if named and named[0] not in checks:
            raise EngineError(f"Refused: {name} maps {key}, a {named[0]} suggestion, but has no {named[0]} check; "
                              "a kept suggestion keeps its named kind.")


# The lint ------------------------------------------------------------------------------------------------------


def _section(text: str, heading: str) -> list[str]:
    out, inside = [], False
    for line in (text or "").splitlines():
        if line.startswith("## "):
            inside = line[3:].strip() == heading
            continue
        if inside and line.strip():
            out.append(line.strip())
    return out


def lint_lines(plan_text: str, tasks: list[dict], steps_text: dict[str, str]) -> list[str]:
    """One line per problem, then ``Lint: N problems.`` ``tasks`` rows: handle, label, checks."""
    notes = {}
    for line in _section(plan_text, "Checks"):
        match = CHECK_LINE.match(line)
        if match:
            notes[match.group(1)] = match.group(3)
    risks = " ".join(_section(plan_text, "Risks"))
    out = []
    for task in tasks:
        handle, checks = task["handle"], task.get("checks") or []
        note = notes.get(handle, "")
        named = re.search(rf"\b{handle}\b", risks) is not None
        if PROD_WRITE_KIND in checks:
            missing = [what for what, ok in (("an owner:", OWNER.search(note)), ("a Risks line", named)) if not ok]
            if missing:
                out.append(f"Prod write: {handle} is a prod-write task without " + " and ".join(missing)
                           + ". It needs an owner, the user's yes and a Risks line.")
            continue
        hits = prod_write_items(note)
        if hits:
            out.append(f"Prod verify: {handle} verifies on prod with more than a read ({'; '.join(hits)}). Verify on "
                       "dev or test, keep only a read-only prod check (health, version, config, existence), and make "
                       "any prod write its own prod-write task with an owner, a yes and a Risks line.")
        if "manual" in checks:
            steps = [line for line in steps_text.get(handle, "").splitlines()
                     if not line.strip().startswith(("Check:", "#", "<!--"))]
            if prod_write_items("; ".join([task.get("label") or "", *steps])):
                missing = [what for what, ok in (("an owner:", OWNER.search(note)), ("a Risks line", named)) if not ok]
                if missing:
                    out.append(f"Prod write: {handle} is a manual prod task that changes data without "
                               + " and ".join(missing) + ". It needs an owner, the user's yes and a Risks line.")
    out.append(f"Lint: {len(out)} problem{'s' if len(out) != 1 else ''}.")
    return out


def lint_word(project: Path, slug: str) -> dict:
    """``plan lint <slug>``: the prod verify lint on plan.md, the tasks and the guided steps files. Read-only."""
    from crav1_2 import view_model as vm  # noqa: PLC0415
    from crav1_2 import words as wt  # noqa: PLC0415
    from crav1_2.plan import _state, manual_rel  # noqa: PLC0415
    from crav1_2.paths import spec_rel  # noqa: PLC0415

    state = _state(project)
    rec = vm.slices_by_slug(state).get(slug)
    if not rec:
        raise EngineError(f"Refused: {slug} is not a spec on the log.")
    plan = project / spec_rel(slug, "plan.md")
    plan_text = plan.read_text(encoding="utf-8") if plan.is_file() else ""
    handles = vm.task_handles(state)
    tasks, steps = [], {}
    for task in vm.slice_tasks(state, rec["slice"]):
        if task.get("removed"):
            continue
        handle = handles[task["task"]]
        tasks.append({"handle": handle, "label": vm.label(state, task["task"]), "checks": task.get("checks") or []})
        path = project / manual_rel(slug, handle)
        if path.is_file():
            steps[handle] = path.read_text(encoding="utf-8")
    lines = lint_lines(plan_text, tasks, steps)
    problems = lines[:-1]
    ending = (wt.run_next("Fix each line in the plan, then lint again:", "walk", "edit-task", slug) if problems
              else wt.run_next("Review the plan with one fresh agent:", "walk", "review-plan", slug))
    return {"wrote": False, "slug": slug, "problems": problems, "text": "\n".join(lines) + "\n", "ending": ending}


__all__ = ["ALWAYS", "NO_LINTER", "OUT_OF_PLAN", "WHEN_NEEDED", "check_line", "lint_lines", "lint_word",
           "prod_write_items", "risk_line", "task_problem"]
