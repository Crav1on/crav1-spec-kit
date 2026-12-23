"""``verify after-build``: the automatic verify after a build (2.0.0-alpha.38; C099, C100, C101, A7 D6, D8).

A build verifies the tasks it just built itself, with **no card**:

- a **range or spec build** (``build-branch``, ``launch-result``) verifies every task it built on the branch, then
  goes on to the commit word ``and-push`` and the ship word ``open-pr`` under the one start yes (owner decision
  2026-12-21; log 12-19 01:04);
- a **single-task build** (``build-task``, point 10) verifies its task the same way and ticks it when verified;
  the push and the pull request each keep their own yes.

``verify after-build <slug> [branch <name>] [task <T>]`` (read-only) says which tasks are still to verify (built,
no verify row since), each with its **proof line** from its ``covers`` (the spec items it proves), and, once every
row is recorded, what comes next. A failed task informs and suggests the build word ``fix-item``; it does not stop
the build, and the pull request still opens as a normal one, never a draft (decision 52). A guided task
(``checks: manual``) is the user's to tick, so it is left out; a host-setup task is verified by its read-only
``check`` only.

The rows themselves are ``verify record <slug> <T> verified|failed how "<evidence>" yes``: the build's start yes
(or, for a single task, the build's own yes) covers them, so no card is asked.
"""

from __future__ import annotations

from pathlib import Path

from crav1_2 import ship_git as sg
from crav1_2 import words as wt
from crav1_2.errors import EngineError

USAGE = "verify after-build <slug> [branch <name>] [task <T>]"
GUIDED = "manual"
HOST_SETUP = "host-setup"


def proof_line(project: Path, state: dict, slug: str, task_id: str) -> str:
    """What the task proves, from its ``covers`` (A7 D6): ``Proof: AC1 The rows are counted; S2 ...``."""
    from crav1_2.handover import _spec_lines  # noqa: PLC0415

    covers = list(((state.get("tasks") or {}).get(task_id) or {}).get("covers") or [])
    if not covers:
        return "Proof: no covers named; it proves the items its label names."
    lines = [line[2:] for line in _spec_lines(project, slug, covers)]
    return "Proof: " + "; ".join(line.replace(": ", " ", 1) for line in lines) + "."


def _words(rest: list[str]) -> tuple[str, str | None, str | None]:
    if not rest:
        raise EngineError(f"Refused: {USAGE}.")
    slug, words, branch, task = rest[0], list(rest[1:]), None, None
    while words:
        key = words.pop(0)
        if key == "branch" and words and branch is None:
            branch = words.pop(0)
        elif key == "task" and words and task is None:
            task = words.pop(0)
        else:
            raise EngineError(f"Refused: {USAGE}. Got {key}.")
    return slug, branch, task


def plan(project: Path, rest: list[str], name: str | None) -> dict:
    """The automatic verify of one build, as data."""
    from crav1_2 import verify as vf  # noqa: PLC0415

    slug, branch, ref = _words(rest)
    found = vf.read(project, slug, name)
    state, rows = found["state"], found["rows"]
    every = state.get("tasks") or {}
    if ref is not None:
        task = sg.task_refs(state, {"slice": found["slice"]}, [ref], slug)[0]
        rows = [row for row in rows if row["task"] == task]
    elif branch is not None:
        rows = [row for row in rows if row["branch"] == branch]
        if not rows:
            raise EngineError(f"Refused: no task of {slug} is on branch {branch}.")
    built = [row for row in rows if row["status"] in (vf.CLAIMED, vf.VERIFIED, vf.FAILED)
             and GUIDED not in ((every.get(row["task"]) or {}).get("checks") or [])]
    if not built:
        raise EngineError(f"Refused: nothing of {slug} is built yet, so there is nothing to verify. Build it first: "
                          f"`{wt.command('build', 'build-branch', slug)}`.")
    return {"slug": slug, "mode": "single" if ref is not None else "range", "branch": branch, "rows": built,
            "state": state,
            "todo": [row for row in built if row["status"] == vf.CLAIMED],
            "verified": [row for row in built if row["status"] == vf.VERIFIED],
            "failed": [row for row in built if row["status"] == vf.FAILED]}


def after_build_word(project: Path, rest: list[str], name: str | None) -> dict:
    found = plan(project, rest, name)
    slug, mode, state = found["slug"], found["mode"], found["state"]
    every = state.get("tasks") or {}
    lines = [f"Verify after the build of {slug} ({'one task' if mode == 'single' else 'the range'}), no card:"]
    proof = {}
    for row in found["rows"]:
        proof[row["handle"]] = proof_line(project, state, slug, row["task"])
        check = " (verify runs its read-only check only)" if HOST_SETUP in (
            (every.get(row["task"]) or {}).get("checks") or []) else ""
        lines.append(f"- {row['handle']} {vf_cut(row['label'])}: {row['text']}{check}. {proof[row['handle']]}")
    told = [f"{row['handle']} failed: it stays in the fix queue; fix it later with "
            f"`{wt.command('build', 'fix-item', slug, row['handle'])}`. The build goes on." for row in found["failed"]]
    if found["todo"]:
        first = found["todo"][0]["handle"]
        steps = [("Verify each task in a fresh worker and record its row with yes (no card; the build's yes covers "
                  "it):", f"verify record {slug} {first} verified|failed how \"<evidence>\" yes")]
    elif mode == "range":
        steps = [("Push, under the one start yes:", wt.command("commit", "and-push", slug)),
                 ("Then open the pull request, a normal one, under the same yes:", sg.command_for("pr", slug))]
    else:
        steps = [("Push it, with its own yes:", wt.command("commit", "and-push", slug)),
                 ("Then the pull request, with its own yes:", sg.command_for("pr", slug))]
    from crav1_2.claims import run_next  # noqa: PLC0415

    text = "\n".join(lines) + "\n" + "".join(f"Told: {line}\n" for line in told)
    return {"wrote": False, "slug": slug, "mode": mode, "card": False, "start_yes": mode == "range",
            "own_yes": mode == "single", "draft": False,
            "verify": [row["handle"] for row in found["todo"]],
            "verified": [row["handle"] for row in found["verified"]],
            "failed": [row["handle"] for row in found["failed"]], "proof": proof, "told": told,
            "text": text, "ending": run_next(steps)}


def vf_cut(text: str) -> str:
    from crav1_2.verify import cut  # noqa: PLC0415

    return cut(text, 60)


__all__ = ["after_build_word", "proof_line", "plan"]
