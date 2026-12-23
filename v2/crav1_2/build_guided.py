"""Guided and host-setup tasks (2.0.0-alpha.38; C150, C131, C097, A6 D5, A7 D7, A11 D10).

Both kinds are ``checks`` values (owner decision 2026-12-21 point 7); there is no kind field.

**A guided task** (``checks: manual``) is steps a person follows, never a build worker's. Its steps file is
``<specs>/<slug>/manual/<T>.md``: one ``## Step <n>: <what>`` heading per step, each with a ``Check:`` line whose
code span is a read-only command that shows the step is done. A build reaches it and stops there without counting
it as a failure (it waits in ``build next``; it is not a stop row and not in the fix queue).

- ``build guided <slug> <T>`` (read-only): each step with its read-only check; a step with no check, or a check
  that writes, is named.
- ``build guided <slug> <T> done how "<evidence>" [yes]``: done is a verified row ticked by the user, with no pull
  request: ``verify.recorded`` (verified) and ``task.ticked`` (``seen: user``). Then the shared close-check runs.

**A host-setup task** (``checks: host-setup``) is built by a worker, who drafts an idempotent ``apply`` and a
read-only ``check`` in the code repo under ``infra/ado/<slug>/`` or ``infra/github/<slug>/``, named
``<t>-apply.<ext>`` and ``<t>-check.<ext>`` (``sh``, ``py`` or ``ps1``). Secrets stay manual: a script that sets a
secret, or holds one, is refused, and the secret goes in a guided step.

- ``build host-setup <slug> <T>`` (read-only): the two scripts, the live yes, and any problem.
- ``build host-setup <slug> <T> apply`` (read-only): refused until the live yes is recorded (``build live ...
  approve``, C097); then it names the ``apply`` command. The engine never runs it; the worker does.
- ``build host-setup <slug> <T> check`` (read-only): the ``check`` command, the only script verify runs.
"""

from __future__ import annotations

import re
from pathlib import Path

from crav1_2 import ship_git as sg
from crav1_2 import view_model as vm
from crav1_2.claims import run_next
from crav1_2.errors import EngineError
from crav1_2.names import INFRA_DIRS, MANUAL_DIR
from crav1_2.paths import spec_rel

GUIDED, HOST_SETUP = "manual", "host-setup"
# A step is a numbered line (the stub make-plan writes, ``plan.manual_stub``) or a ``## Step <n>: <what>`` heading.
STEP = re.compile(r"^(?:##\s+Step\s+(\d+):|(\d+)\.)\s+(.+?)\s*$")
CHECK = re.compile(r"^Check:\s*`([^`]+)`")
PLACEHOLDER = re.compile(r"<[^>]+>")
# A check only reads: none of these words may be in its command.
WRITES = re.compile(r"\b(create|delete|remove|set|update|apply|add|put|post|patch|rm|mv|push|merge|deploy|install|"
                    r"enable|disable|grant|revoke|assign|restart|start|stop|write)\b", re.I)
EXTS = ("sh", "py", "ps1")
RUNNERS = {"sh": "bash", "py": "python3", "ps1": "pwsh -File"}
# Setting a secret is never scripted (A11 D10): these forms, or a secret value the redactor finds.
SECRET_SET = re.compile(r"\bgh\s+secret\s+set\b|\bgh\s+variable\s+set\b[^\n]*--secret|\baz\s+keyvault\s+secret\s+set\b|"
                        r"\bvariable-group\s+variable\s+(?:create|update)\b[^\n]*--secret|"
                        r"\bservice-endpoint\b[^\n]*\bcreate\b|"
                        r"\b(?:password|passwd|token|secret|api[_-]?key)\s*[:=]\s*['\"]?(?!\$)[^\s'\"]{4,}", re.I)


def _task(project: Path, slug: str, ref: str, kind: str) -> tuple[dict, dict, str, str]:
    state, slice_rec = sg.slice_of(project, slug)
    if not slice_rec:
        raise EngineError(f"Refused: {slug} has no tasks yet.")
    task = sg.task_refs(state, slice_rec, [ref], slug)[0]
    rec = (state.get("tasks") or {}).get(task) or {}
    handle = vm.task_handles(state).get(task, ref)
    if rec.get("removed"):
        raise EngineError(f"Refused: {handle} is removed from {slug}.")
    if kind not in (rec.get("checks") or []):
        word = "a guided task (checks manual)" if kind == GUIDED else "a host-setup task (checks host-setup)"
        raise EngineError(f"Refused: {handle} is not {word}. Set it with `task-add {slug} {handle} checks {kind}`.")
    return state, rec, task, handle


# Guided -----------------------------------------------------------------------------------------------------------


def steps_rel(slug: str, handle: str) -> str:
    """The steps file make-plan writes for a guided task (``plan.manual_rel``)."""
    return spec_rel(slug, f"{MANUAL_DIR}/{handle}.md")


def read_steps(text: str) -> tuple[list[dict], list[str]]:
    """The steps of a steps file and the problems: a step with no check, or a check that writes."""
    steps: list[dict] = []
    for line in text.splitlines():
        head = STEP.match(line)
        if head:
            steps.append({"n": int(head.group(1) or head.group(2)), "what": head.group(3), "check": None})
            continue
        found = CHECK.match(line.strip())
        if found and steps and steps[-1]["check"] is None and not PLACEHOLDER.search(found.group(1)):
            steps[-1]["check"] = found.group(1).strip()
    problems = []
    if not steps:
        problems.append("it has no numbered step (`1. <what>`)")
    for step in steps:
        if not step["check"]:
            problems.append(f"step {step['n']} has no `Check:` line with its read-only command in a code span")
        elif WRITES.search(step["check"]):
            problems.append(f"step {step['n']}'s check `{step['check']}` writes; a check only reads")
    return steps, problems


def guided_word(project: Path, rest: list[str], name: str | None, yes: bool) -> dict:
    from crav1_2.verify import _evidence_problem, cut  # noqa: PLC0415

    if len(rest) not in (2, 5) or (len(rest) == 5 and (rest[2] != "done" or rest[3] != "how")):
        raise EngineError('Refused: build guided <slug> <T> [done how "<evidence>"].')
    slug, ref = rest[0], rest[1]
    if name:
        sg.code_root(project, name)
    state, rec, task, handle = _task(project, slug, ref, GUIDED)
    rel = steps_rel(slug, handle)
    path = Path(project) / rel
    if not path.is_file():
        raise EngineError(f"Refused: {handle} has no steps file yet. Write {rel}: one numbered step per line "
                          "(`1. <what>`), each followed by a `Check:` line naming its read-only command in a code span.")
    steps, problems = read_steps(path.read_text(encoding="utf-8"))
    lines = [f"Guided steps for {handle} {cut(vm.label(state, task), 60)} ({rel}):"]
    lines += [f"{step['n']}. {cut(step['what'], 80)}. Check (read-only): `{step['check']}`" if step["check"] else
              f"{step['n']}. {cut(step['what'], 80)}. Check: none" for step in steps]
    if len(rest) == 2:
        lines += [f"Problem: {problem}." for problem in problems]
        lines.append("A guided task has no pull request. It is not a failure when the build stops here.")
        after = ("When every check shows the step done, record it with the check you ran:",
                 f"build guided {slug} {handle} done how \"<the check and what it showed>\"")
        return {"wrote": False, "task": task, "steps": steps, "problems": problems, "path": rel,
                "text": "\n".join(lines) + "\n", "ending": run_next([after])}
    if problems:
        raise EngineError(f"Refused: {rel}: " + "; ".join(problems) + ". Each step shows its read-only check.")
    if rec.get("done"):
        raise EngineError(f"Refused: {handle} is already done.")
    how = " ".join(rest[4].split())
    problem = _evidence_problem(how)
    if problem:
        raise EngineError(f"Refused: {problem}")
    events = [sg.event("verify.recorded", {"task": task, "result": "verified", "how": how}),
              sg.event("task.ticked", {"task": task, "seen": "user"})]
    what = f"record {handle} as done by your steps (verified: {how}) and tick it; no pull request"
    if not yes:
        return {"wrote": False, "task": task, "text": "\n".join(lines) + f"\nWould {what}. Appends verify.recorded "
                "and task.ticked (seen user). Wrote nothing.\n",
                "ending": run_next([("Say yes to do exactly this; the skill adds yes to the same words:",
                                     f"build guided {slug} {handle} done how \"...\"")])}
    from crav1_2 import close_check  # noqa: PLC0415
    from crav1_2.repo import append_events  # noqa: PLC0415
    from crav1_2.verify import view  # noqa: PLC0415

    append_events(project, events)
    closed = close_check.run(project)
    view(project, slug)
    out = {"wrote": True, "task": task, "appended": ["verify.recorded", "task.ticked"], "ticked": [task],
           "text": f"Did {what}. Appended verify.recorded and task.ticked.\n",
           "ending": run_next([("See what can be built now:", f"build next {slug}")])}
    return close_check.fold_into(out, closed)


# Host setup -------------------------------------------------------------------------------------------------------


def scripts(root: Path, slug: str, handle: str) -> dict:
    """The apply and check scripts of a host-setup task in the code repo, by host."""
    found: dict = {"apply": None, "check": None, "host": None}
    for host, folder in INFRA_DIRS.items():
        for role in ("apply", "check"):
            for ext in EXTS:
                rel = f"{folder}/{slug}/{handle.lower()}-{role}.{ext}"
                if (Path(root) / rel).is_file() and found[role] is None:
                    found[role] = rel
                    found["host"] = found["host"] or host
    return found


def secret_problems(root: Path, rels: list[str]) -> list[str]:
    """A script that sets a secret, or holds one, is refused: secrets stay manual (a guided step)."""
    from crav1_2.redact import redact_text  # noqa: PLC0415

    out = []
    for rel in rels:
        text = (Path(root) / rel).read_text(encoding="utf-8", errors="replace")
        if SECRET_SET.search(text) or redact_text(text)[1]:
            out.append(f"{rel} sets or holds a secret; secrets stay manual: put that step in a guided task "
                       "(checks manual)")
    return out


def _command(rel: str) -> str:
    return f"{RUNNERS[rel.rsplit('.', 1)[1]]} {rel}"


def host_setup_word(project: Path, rest: list[str], name: str | None, yes: bool) -> dict:
    from crav1_2.build_live import live_approvals  # noqa: PLC0415

    if yes:
        raise EngineError("Refused: build host-setup only reads; it takes no yes. The engine never runs a script.")
    if len(rest) not in (2, 3) or (len(rest) == 3 and rest[2] not in ("apply", "check")):
        raise EngineError("Refused: build host-setup <slug> <T> [apply|check].")
    slug, ref = rest[0], rest[1]
    root = sg.code_root(project, name)[0]
    state, rec, task, handle = _task(project, slug, ref, HOST_SETUP)
    found = scripts(root, slug, handle)
    where = " or ".join(f"{folder}/{slug}/{handle.lower()}-<apply|check>.<{'|'.join(EXTS)}>"
                        for folder in INFRA_DIRS.values())
    missing = [role for role in ("apply", "check") if not found[role]]
    secrets = secret_problems(root, [found[role] for role in ("apply", "check") if found[role]])
    approvals = live_approvals(state, task)
    live = any(item.get("recorded") for item in approvals)
    word = rest[2] if len(rest) == 3 else None
    if word in ("apply", "check") and (found[word] is None):
        raise EngineError(f"Refused: {handle} has no {word} script yet. The worker drafts it in the code repo: "
                          f"{where}.")
    if word and secrets:
        raise EngineError("Refused: " + "; ".join(secrets) + ".")
    if word == "check":
        return {"wrote": False, "task": task, "run": _command(found["check"]), "apply": None,
                "text": f"Verify {handle} by its read-only check only: `{_command(found['check'])}`. Never run apply "
                        "to verify.\n",
                "ending": run_next([("Run the check, then record the row with what it showed:",
                                     f"verify record {slug} {handle} verified|failed how \"`{_command(found['check'])}`"
                                     " ...\"")])}
    if word == "apply":
        if not approvals:
            raise EngineError(f"Refused: apply runs only after the recorded live yes. Mark {handle} first: "
                              f"`build live {slug} {handle} mark`, run its check and dry run, show them, then "
                              f"`build live {slug} {handle} approve`.")
        if not live:
            raise EngineError(f"Refused: apply runs only after the recorded live yes; {handle}'s is not recorded. Run "
                              f"its check and dry run, show them, ask the live yes, then "
                              f"`build live {slug} {handle} approve`.")
        return {"wrote": False, "task": task, "run": _command(found["apply"]),
                "text": f"The live yes for {handle} is recorded. The worker runs `{_command(found['apply'])}` (it is "
                        "idempotent), then the check. The engine runs nothing itself.\n",
                "ending": run_next([("Then verify it by its read-only check only:",
                                     f"build host-setup {slug} {handle} check")])}
    lines = [f"Host setup for {handle} ({found['host'] or 'no host yet'}):",
             f"apply: {found['apply'] or 'not drafted yet'}", f"check: {found['check'] or 'not drafted yet'}",
             f"live yes: {'recorded' if live else 'requested, not recorded' if approvals else 'not requested yet'}"]
    lines += [f"Problem: {line}." for line in secrets]
    if missing:
        lines.append(f"The worker drafts the missing script in the code repo: {where}.")
    return {"wrote": False, "task": task, "scripts": found, "live": live, "problems": secrets,
            "text": "\n".join(lines) + "\n",
            "ending": run_next([("Apply it only after the recorded live yes:", f"build host-setup {slug} {handle} apply")])}


__all__ = ["guided_word", "host_setup_word", "read_steps", "scripts", "secret_problems", "steps_rel"]
