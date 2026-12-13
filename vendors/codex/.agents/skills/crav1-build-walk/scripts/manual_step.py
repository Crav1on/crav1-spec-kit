#!/usr/bin/env python3
"""Guided manual steps for the build walk (kit 1.221.0).

A manual, secret, host-setup or live task pauses the walk instead of ending it
with a bare "do this yourself". The task carries its own step block in
tasks.md, written by the kit when it creates the task:

    - [ ] T7 Store the orders key in the vault (manual) (branch: feat/orders-keys)
      - Step setup: Sign in to the contoso subscription.
        - Why: the later commands run as you.
        - Where: Azure portal, subscription contoso-test (plan.md, Environments).
        - Run: `az login`
        - Check: `az account show --query name -o tsv`
        - Expected: one line, contoso-test. Any other name is fine to fix, not to go on with.
        - Otherwise: another name means another subscription; run `az account set --subscription contoso-test`, then check again.
        - Mistake: signing in to the wrong tenant.
        - Docs: https://learn.microsoft.com/cli/azure/authenticate-azure-cli
      - Step action: ...
      - Step verify: ...
      - Step resume: ...

Steps run in this order: setup, pre-check, action, wait, verify, resume. A
step with no `Check:` is confirmed by eye. Every step but resume says its exact
`Expected:` result (for a query: which rows and which values pass; for an
action: what success looks like, or "no output expected, success is no
error"), and a step with a check says what a different result means and what
to do instead (`Otherwise:`). draft refuses a step without them (1.222.0).

Usage (JSON on stdout; nothing is written without --yes):
  manual_step.py draft     --root <spec> --task T7 [--steps <json>] [--yes]
  manual_step.py checklist --root <spec> --task T7 [--mode steps|whole] [--shell powershell|bash] [--branch <b>]
  manual_step.py how       --root <spec> --task T7 --step <n|kind>
  manual_step.py script    --root <spec> --task T7 --shell powershell|bash [--out <file>] [--yes]
  manual_step.py step-result --root <spec> --task T7 --step <n|kind> --outcome pass|fail|by-eye [--seen "<text>"]
  manual_step.py park      --root <spec> --branch <b> --task T7 --reason "<why>" [--yes]
  manual_step.py resume    --root <spec> --branch <b> [--task T7]
  manual_step.py done      --root <spec> --branch <b> --task T7 --checks pass|later|fail [--check "<what>"] [--seen "<text>"] [--yes]

The script never runs a step's command. The agent runs a read-only `Check:`
command, then reports the outcome with `step-result`. Standard library only.
"""
from __future__ import annotations

import argparse
import datetime as _dt
import json
import re
import sys
from pathlib import Path

sys.dont_write_bytecode = True

# 1.226.0: a gate check (is the yes recorded, is the base merged) comes before any setup or action.
KINDS = ("gate", "setup", "pre-check", "action", "wait", "verify", "resume")
KIND_TITLE = {"gate": "Gate check", "setup": "Setup", "pre-check": "Pre-check", "action": "Action",
              "wait": "Wait", "verify": "Verify", "resume": "Resume"}
# 1.226.0: one owner per command, named on its Run: or Check: line as `(by <owner>)`.
OWNERS = ("you", "the kit", "the host tool")
OWNER_TAIL = re.compile(r"\s*\(by (you|the kit|the host tool)\)\s*$", re.I)
OWNER_SAYS = {"you": "You run this", "the kit": "The kit runs this", "the host tool": "The host tool runs this"}
REQUIRED_KINDS = ("action", "verify", "resume")
FIELDS = ("Why", "Where", "Open", "Dir", "Run", "Check", "Expected", "Otherwise", "Mistake", "Docs")
TASK_LINE = re.compile(r"^(\s*)- \[( |x|X)\][ \t]+T(\d+)\b(.*)$")
STEP_LINE = re.compile(r"^\s+- Step ([a-z-]+):\s*(.*)$", re.I)
FIELD_LINE = re.compile(r"^\s+- (Why|Where|Open|Dir|Run|Check|Expected|Expect|Otherwise|Mistake|Docs):\s*(.*)$", re.I)
# A guided step's exact result (1.222.0). "Expect:" is the 1.221.0 spelling, read the same way.
NO_OUTPUT = "no output expected, success is no error"
MANUAL_MARK = re.compile(r"\((?:[^)]*\b(?:manual|secret)\b[^)]*|host setup|Runs live)\)", re.I)
SECTION = "## Manual"
PARKED = re.compile(r"^- Parked: (T\d+), waiting on you: (.*?)(?: \((\d{4}-\d{2}-\d{2})\))?$")
WAIT_CHECK = re.compile(r"^- Done waiting on check: (T\d+): (.*?)(?: \((\d{4}-\d{2}-\d{2})\))?$")
DONE = re.compile(r"^- Manual done: (T\d+), checks passed(?: \((\d{4}-\d{2}-\d{2})\))?$")
TEXT_MAX = 120


def _utf8_stdout() -> None:
    reconfigure = getattr(sys.stdout, "reconfigure", None)
    if callable(reconfigure):
        try:
            reconfigure(encoding="utf-8")
        except (OSError, ValueError):
            pass


def emit(payload: dict, status: int = 0) -> int:
    json.dump(payload, sys.stdout, indent=2, ensure_ascii=False)
    sys.stdout.write("\n")
    return status


def today() -> str:
    return _dt.date.today().isoformat()


def tid(value) -> str:
    text = str(value or "").strip()
    match = re.fullmatch(r"[Tt]?(\d+)", text)
    if not match:
        raise ValueError(f"not a task id: {value}")
    return f"T{int(match.group(1))}"


def cut(text: str, limit: int = TEXT_MAX) -> str:
    """At most `limit` characters, cut at a word with an ellipsis (the walk's 120 cut)."""
    one = " ".join(str(text or "").split())
    if len(one) <= limit:
        return one
    window = one[:limit].rsplit(" ", 1)[0].rstrip(",;:-— ")
    return (window or one[:limit]) + "…"


def _read(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except OSError:
        return ""


def _code(value: str) -> str:
    value = value.strip()
    if len(value) >= 2 and value.startswith("`") and value.endswith("`"):
        return value[1:-1]
    return value


# ---------- the step block in tasks.md ----------

def task_title(line: str) -> str:
    match = TASK_LINE.match(line)
    rest = match.group(4) if match else line
    rest = re.sub(r"\s*\((?:branch|map|after|into):[^)]*\)", "", rest, flags=re.I)
    rest = MANUAL_MARK.sub("", rest)
    return " ".join(rest.strip(" :.").split())


def find_task(tasks_text: str, task: str) -> tuple[int, int, str] | None:
    """(line index of the task, index after its block, the task line), or None."""
    lines = tasks_text.splitlines()
    number = int(task[1:])
    for i, line in enumerate(lines):
        match = TASK_LINE.match(line)
        if match and int(match.group(3)) == number:
            indent = len(match.group(1))
            end = i + 1
            while end < len(lines):
                nxt = lines[end]
                if not nxt.strip():
                    break
                if TASK_LINE.match(nxt) or len(nxt) - len(nxt.lstrip()) <= indent:
                    break
                end += 1
            return i, end, line
    return None


def _owner(value: str) -> tuple[str, str]:
    """(command text, owner or "") from a Run: or Check: value."""
    match = OWNER_TAIL.search(value)
    if not match:
        return value, ""
    return value[: match.start()], match.group(1).lower()


def parse_steps(tasks_text: str, task: str, keep_order: bool = False) -> list[dict]:
    found = find_task(tasks_text, task)
    if not found:
        return []
    start, end, _line = found
    steps: list[dict] = []
    for line in tasks_text.splitlines()[start + 1:end]:
        step = STEP_LINE.match(line)
        if step and step.group(1).lower() in KINDS:
            steps.append({"kind": step.group(1).lower(), "what": step.group(2).strip(), "run": [], "run_owner": []})
            continue
        field = FIELD_LINE.match(line)
        if field and steps:
            name = field.group(1).capitalize()
            value = field.group(2).strip()
            if name == "Run":
                command, owner = _owner(value)
                steps[-1]["run"].append(_code(command))
                steps[-1]["run_owner"].append(owner)
            elif name == "Check":
                command, owner = _owner(value)
                steps[-1]["check"] = _code(command)
                if owner:
                    steps[-1]["check_owner"] = owner
            elif name == "Dir":
                steps[-1]["dir"] = _code(value)
            elif name in ("Expect", "Expected"):
                steps[-1]["expect"] = value
            else:
                steps[-1][name.lower()] = value
    if not keep_order:
        order = {kind: i for i, kind in enumerate(KINDS)}
        steps.sort(key=lambda s: order[s["kind"]])
    return steps


def order_problems(steps: list[dict]) -> list[str]:
    """1.226.0: steps in the order given. A gate check placed after a setup or an action is refused."""
    seen_work = ""
    out = []
    for step in steps:
        if step["kind"] == "gate" and seen_work:
            out.append(f"gate after {seen_work}: a gate check comes before any setup or action step")
        elif step["kind"] in ("setup", "pre-check", "action", "wait") and not seen_work:
            seen_work = step["kind"]
    return out


def owner_problems(steps: list[dict]) -> list[str]:
    """1.226.0: one owner per command, you, the kit or the host tool."""
    out = []
    for step in steps:
        owners = list(step.get("run_owner") or [])
        for i, command in enumerate(step.get("run") or []):
            if (owners[i] if i < len(owners) else "") not in OWNERS:
                out.append(f"{step['kind']}: owner of `{cut(command, 60)}` ({', '.join(OWNERS[:-1])} or {OWNERS[-1]})")
        if step.get("check") and step.get("check_owner") not in OWNERS:
            out.append(f"{step['kind']}: owner of the check `{cut(step['check'], 60)}` "
                       f"({', '.join(OWNERS[:-1])} or {OWNERS[-1]})")
    return out


def _no_output(step: dict) -> bool:
    return "no output" in (step.get("expect") or "").lower()


def add_verify_after_silent_actions(steps: list[dict]) -> list[dict]:
    """1.226.0: an action whose success is "no output" gets a read-only verify step after it.

    Each such action needs its own verify step with a check later in the list; a
    missing one is added with what and why filled, and draft then asks for its
    check, owner, expected result and otherwise."""
    out = list(steps)
    silent = [s for s in out if s["kind"] == "action" and _no_output(s)]
    checked = [s for s in out if s["kind"] == "verify" and s.get("check")]
    for action in silent[len(checked):]:
        what = cut(action.get("what", "the action"), 80).rstrip(".")
        out.append({"kind": "verify", "what": f"Read back what this changed: {what}.",
                    "why": "the action prints nothing when it works, so a read-only check shows it took effect",
                    "run": [], "run_owner": [], "added": True})
    order = {kind: i for i, kind in enumerate(KINDS)}
    out.sort(key=lambda s: order[s["kind"]])
    return out


def read_back(command: str, shell: str) -> str:
    """1.226.0: a command whose output is read back strips carriage returns and prints one item per line."""
    if shell == "powershell":
        if "TrimEnd" in command:
            return command
        return f"{command} | ForEach-Object {{ \"$_\".TrimEnd([char]13) }}"
    if "tr -d '\\r'" in command:
        return command
    return f"{command} | tr -d '\\r'"


def missing_fields(steps: list[dict]) -> list[str]:
    """What a complete checklist still lacks: no bare "do it yourself" step."""
    out = []
    kinds = {step["kind"] for step in steps}
    for kind in REQUIRED_KINDS:
        if kind not in kinds:
            out.append(f"step {kind}")
    for step in steps:
        kind = step["kind"]
        if not step.get("what"):
            out.append(f"{kind}: what")
        if not step.get("why"):
            out.append(f"{kind}: why")
        if kind in ("setup", "action") and not step.get("where"):
            out.append(f"{kind}: where")
        if kind == "gate" and not step.get("check"):
            out.append("gate: check (a read-only check that must pass before anything starts)")
        if kind in ("setup", "pre-check", "action", "verify", "resume") and not step.get("run") and not step.get("check"):
            out.append(f"{kind}: run or check")
        if kind == "resume" and not step.get("run"):
            out.append("resume: run (the exact resume command)")
        if kind != "resume" and not step.get("expect"):
            out.append(f"{kind}: expected (the exact result that passes; for a query, which rows and values, "
                       f"for example \"0 or 1 is fine\"; or \"{NO_OUTPUT}\")")
        if (step.get("check") or kind in ("pre-check", "verify")) and not step.get("otherwise"):
            out.append(f"{kind}: otherwise (what a different result means and what to do instead)")
    return out


def render_block(steps: list[dict], indent: str = "  ") -> list[str]:
    lines = []
    for step in steps:
        lines.append(f"{indent}- Step {step['kind']}: {step.get('what', '').strip()}")
        sub = indent + "  "
        if step.get("why"):
            lines.append(f"{sub}- Why: {step['why']}")
        if step.get("where"):
            lines.append(f"{sub}- Where: {step['where']}")
        if step.get("open"):
            lines.append(f"{sub}- Open: {step['open']}")
        if step.get("dir"):
            lines.append(f"{sub}- Dir: `{step['dir']}`")
        owners = list(step.get("run_owner") or [])
        for i, command in enumerate(step.get("run") or []):
            owner = owners[i] if i < len(owners) else ""
            lines.append(f"{sub}- Run: `{command}`" + (f" (by {owner})" if owner else ""))
        if step.get("check"):
            owner = step.get("check_owner") or ""
            lines.append(f"{sub}- Check: `{step['check']}`" + (f" (by {owner})" if owner else ""))
        for name, label in (("expect", "Expected"), ("otherwise", "Otherwise"), ("mistake", "Mistake"),
                            ("docs", "Docs")):
            if step.get(name):
                lines.append(f"{sub}- {label}: {step[name]}")
    return lines


def where_hint(root: Path) -> str:
    """Where to connect, from the spec or plan; else where to find it, plainly."""
    for name in ("plan.md", "spec.md"):
        text = _read(root / name)
        for line in text.splitlines():
            if re.search(r"(?i)\b(connect|subscription|portal|resource group|key vault|environment|server|host)\b", line) \
                    and re.search(r"(?i)\b(where|connect|use|in|on)\b", line):
                return f"{cut(line.strip(' -*#'))} ({name})"
    return ("Not in the spec or plan yet: ask the owner of this environment, "
            "then the kit adds it to this step")


def skeleton(root: Path, task: str, line: str, slug: str | None, branch: str | None) -> list[dict]:
    """A step block from what the task already says. The agent fills the gaps."""
    commands = re.findall(r"`([^`]+)`", line)
    resume = f"/crav1-build-walk {slug + ' ' if slug else ''}{branch or task}"
    where = where_hint(root)
    return [
        {"kind": "setup", "what": "Open the place where this step is done.", "why": "", "where": where, "run": []},
        {"kind": "pre-check", "what": "Check the starting state before you change anything.", "why": "", "run": []},
        {"kind": "action", "what": task_title(line), "why": "", "where": where, "run": commands[:1],
         "run_owner": ["you"] * len(commands[:1])},
        {"kind": "verify", "what": "Check that the change is in place.", "why": "", "run": []},
        {"kind": "resume", "what": "Tell the walk the task is done.",
         "why": "the walk asks Done? and runs the checks, then goes on", "run": [resume], "run_owner": ["you"],
         "expect": "the walk asks Done? for this task"},
    ]


def cmd_draft(args) -> dict:
    root = Path(args.root)
    task = tid(args.task)
    path = root / "tasks.md"
    text = _read(path)
    found = find_task(text, task)
    if not found:
        return {"ok": False, "code": "task", "line": f"{task} is not in tasks.md."}
    start, end, line = found
    if args.steps:
        data = json.loads(Path(args.steps).read_text(encoding="utf-8"))
        steps = []
        for item in data.get("steps", data) if isinstance(data, dict) else data:
            kind = str(item.get("kind", "")).lower()
            if kind not in KINDS:
                return {"ok": False, "code": "kind", "line": f"A step kind is one of {', '.join(KINDS)}, not {kind or 'empty'}."}
            run = item.get("run") or []
            fields = {k: str(v) for k, v in item.items() if k not in ("run", "kind", "owner") and v}
            if "expected" in fields:
                fields["expect"] = fields.pop("expected")
            # 1.226.0: a run item is a command, or {"command", "owner"}; "owner" names the owner of the rest.
            commands, owners = [], []
            for entry in [run] if isinstance(run, (str, dict)) else list(run):
                if isinstance(entry, dict):
                    commands.append(str(entry.get("command", "")))
                    owners.append(str(entry.get("owner") or item.get("owner") or "").lower())
                else:
                    command, owner = _owner(str(entry))
                    commands.append(_code(command))
                    owners.append(owner or str(item.get("owner") or "").lower())
            if fields.get("check_owner"):
                fields["check_owner"] = fields["check_owner"].lower()
            steps.append({**fields, "kind": kind, "run": commands, "run_owner": owners})
        steps = [s for s in steps if s.get("what") or s.get("run") or s.get("check")]
        wrong_order = order_problems(steps)
        if wrong_order:
            return {"ok": True, "wrote": False, "task": task, "steps": steps, "missing": wrong_order, "code": "order",
                    "line": f"{task}'s steps are refused: {'; '.join(wrong_order)}. Put the gate check first, "
                            "then run draft again."}
        order = {kind: i for i, kind in enumerate(KINDS)}
        steps.sort(key=lambda s: order[s["kind"]])
    else:
        steps = parse_steps(text, task) or skeleton(root, task, line, args.slug, args.branch)
    steps = add_verify_after_silent_actions(steps)
    missing = missing_fields(steps)
    no_owner = owner_problems(steps)
    if no_owner and not missing:
        return {"ok": True, "wrote": False, "task": task, "steps": steps, "missing": no_owner, "code": "owner",
                "line": f"{task}'s steps are refused: every command names who runs it, you, the kit or the host "
                        f"tool ({', '.join(no_owner)}). Add the owner, then run draft again."}
    missing += no_owner
    indent = (len(line) - len(line.lstrip())) * " " + "  "
    block = render_block(steps, indent)
    if missing:
        no_expected = [m.split(":")[0] for m in missing if ": expected" in m]
        why = (f" A step with no Expected: line is refused ({', '.join(no_expected)}): say the exact result "
               f"that passes, or \"{NO_OUTPUT}\"." if no_expected else "")
        return {"ok": True, "wrote": False, "task": task, "steps": steps, "missing": missing,
                "code": "expected" if no_expected else "missing",
                "line": f"{task} needs these before the kit writes its steps: {', '.join(missing)}.{why} "
                        "Fill them from the spec, plan and task text, then run draft with --steps."}
    lines = text.splitlines()
    keep = [row for row in lines[start + 1:end] if not (STEP_LINE.match(row) or FIELD_LINE.match(row))]
    new_lines = lines[:start + 1] + block + keep + lines[end:]
    new = "\n".join(new_lines) + ("\n" if text.endswith("\n") else "")
    wrote = bool(args.yes and new != text)
    if wrote:
        path.write_text(new, encoding="utf-8")
    where = f"`{path.as_posix()}` (specs repo, only you until you push)"
    return {"ok": True, "wrote": wrote, "task": task, "steps": steps, "missing": [], "block": "\n".join(block),
            "line": (f"Wrote {len(steps)} guided steps for {task} to {where}." if wrote
                     else f"Preview: {len(steps)} guided steps for {task}. Add --yes to write them to {where}.")}


# ---------- the checklist the user sees ----------

def _pick(steps: list[dict], step: str) -> tuple[int, dict] | None:
    token = str(step or "").strip().lower()
    for i, item in enumerate(steps, 1):
        if token == str(i) or token == item["kind"]:
            return i, item
    return None


# How to open a tool a step names (1.222.0). Longest names first, so "Git Bash" wins over "Bash".
TOOLS = (
    ("SQL Server Management Studio", "press the Windows key, type SQL Server Management Studio, press Enter, "
                                     "then connect to the server named under Where"),
    ("Azure Data Studio", "press the Windows key, type Azure Data Studio, press Enter, "
                          "then connect to the server named under Where"),
    ("Visual Studio Code", "press the Windows key (on a Mac, Cmd+Space), type Visual Studio Code, press Enter"),
    ("Azure portal", "open https://portal.azure.com in your browser and sign in with your work account"),
    ("Azure DevOps", "open your Azure DevOps project in your browser and sign in"),
    ("Git Bash", "press the Windows key, type Git Bash, press Enter"),
    ("PowerShell", "press the Windows key, type PowerShell, press Enter"),
    ("Command Prompt", "press the Windows key, type cmd, press Enter"),
    ("Terminal", "on a Mac press Cmd+Space, type Terminal, press Enter; on Linux press Ctrl+Alt+T"),
)
TERMINAL = ("a terminal: on Windows press the Windows key, type PowerShell, press Enter; "
            "on a Mac press Cmd+Space, type Terminal, press Enter")
SQL_WORDS = re.compile(r"(?i)^\s*(?:select|insert|update|delete|alter|create|drop|exec|merge|with|grant)\b")
REPO_SYNCED = re.compile(r"^Synced at:\s*(\S+)", re.M)
# A command that runs inside the checkout, so the how-to gives the cd first.
REPO_COMMAND = re.compile(r"^\s*(?:git|\.{1,2}[/\\]|npm|npx|yarn|pnpm|dotnet|make|python3?|py|pip|bash|sh|pwsh|"
                          r"terraform|mvn|gradle|go|scripts?[/\\])", re.I)


def _tools(step: dict) -> list[tuple[str, str]]:
    text = " ".join(str(step.get(k) or "") for k in ("where", "what", "open"))
    found: list[tuple[str, str]] = []
    for name, how in TOOLS:
        if re.search(rf"(?i)\b{re.escape(name)}\b", text) and not any(name.lower() in f[0].lower() for f in found):
            found.append((name, how))
    return found


def _repo(root: Path | None) -> str | None:
    if root is None:
        return None
    match = REPO_SYNCED.search(_read(root / "spec.md"))
    return match.group(1) if match else None


def how_text(step: dict, number: int, total: int, root: Path | None = None) -> str:
    """Beginner-proof how-to (1.222.0): open the tool, go to the folder, the commands in order,
    what success and failure look like and what to do next. Not the what and why again."""
    kind = step["kind"]
    commands = [c for c in step.get("run") or [] if not c.startswith("/crav1-")]
    chat = [c for c in step.get("run") or [] if c.startswith("/crav1-")]
    shell = [c for c in commands if not SQL_WORDS.match(c)]
    if step.get("check") and not SQL_WORDS.match(step["check"]):
        shell.append(step["check"])
    lines = [f"How to do step {number} of {total} ({KIND_TITLE[kind]}), one line at a time:"]
    n = 0

    def add(text: str) -> None:
        nonlocal n
        n += 1
        lines.append(f"{n}. {text}")

    tools = _tools(step)
    if step.get("open"):
        add(f"Open it: {step['open'].rstrip('.')}.")
    for name, how in tools:
        if not step.get("open") or name.lower() not in step["open"].lower():
            add(f"Open {name}: {how}.")
    sql = [c for c in commands + [step.get("check") or ""] if c and SQL_WORDS.match(c)]
    if shell and not any(name in ("Git Bash", "PowerShell", "Command Prompt", "Terminal") for name, _ in tools) \
            and not step.get("open"):
        add(f"Open {TERMINAL}.")
    if sql and not any(name in ("SQL Server Management Studio", "Azure Data Studio") for name, _ in tools) \
            and not step.get("open"):
        add("Open a query window on " + (f"{step['where'].rstrip('.')}" if step.get("where")
                                         else "the database the plan names")
            + ", for example in SQL Server Management Studio: press the Windows key, type SQL Server Management "
              "Studio, press Enter, connect to that server, then File, New, Query.")
    where = (step.get("where") or "").rstrip(".")
    if where and where.lower() not in {name.lower() for name, _ in tools}:
        add(f"Where this happens: {where}.")
    if step.get("dir") or any(REPO_COMMAND.match(c) for c in shell):
        if step.get("dir"):
            add(f"Go to the folder: `cd \"{step['dir']}\"`.")
        elif _repo(root):
            repo = _repo(root)
            add(f"Go to your checkout of {repo}: `cd <the folder where you cloned {repo}>`. "
                "Inside it, `git rev-parse --show-toplevel` prints that folder.")
    def how_run(command: str) -> str:
        return ("Paste it in the query window, then press F5 (Execute)" if SQL_WORDS.match(command)
                else "Type or paste it, then press Enter")

    for command in commands:
        add(f"{how_run(command)}: `{command}`")
    if step.get("check"):
        add(f"{'Then check' if commands else 'Check'} (read-only). {how_run(step['check'])}: `{step['check']}`")
    for command in chat:
        add(f"Type this in the chat with the kit: `{command}`")
    if kind == "wait" and not commands:
        add(f"Wait: {step.get('what', '').rstrip('.')}.")
    if kind == "resume":
        expect = (step.get("expect") or "the walk asks Done? for this task").rstrip(".")
        lines.append(f"- It worked when you see: {expect}. Answer it; the kit runs the task checks.")
    else:
        expect = (step.get("expect") or NO_OUTPUT).rstrip(".")
        lines.append(f"- It worked when you see: {expect}. Then say done; the kit "
                     + ("runs the check and goes to the next step." if step.get("check") else "goes to the next step."))
    otherwise = (step.get("otherwise") or step.get("mistake") or "").rstrip(".")
    lines.append(f"- If you see something else: {otherwise}." if otherwise else
                 "- If you see an error or anything else: copy the exact message into the chat; the kit says what to do.")
    if step.get("mistake") and step.get("otherwise"):
        lines.append(f"- A common mistake: {step['mistake'].rstrip('.')}.")
    if step.get("docs"):
        lines.append(f"- Docs: {step['docs']}")
    return "\n".join(lines)


def section(step: dict, number: int, total: int, fence: str) -> str:
    kind = step["kind"]
    lines = [f"**Step {number} of {total}: {KIND_TITLE[kind]}**"]
    why = (step.get("why") or "").rstrip(".")
    what = cut(step.get("what", ""), 200).rstrip(".")
    lines.append(f"What and why: {what}" + (f", because {why[:1].lower() + why[1:]}." if why else "."))
    if step.get("where"):
        lines.append(f"Where: {step['where']}")
    if kind == "wait" and not step.get("run"):
        lines.append("Wait for: " + (step.get("what") or step.get("expect") or "the change to settle").rstrip(".") + ".")
    owners = list(step.get("run_owner") or [])
    for i, command in enumerate(step.get("run") or []):
        owner = owners[i] if i < len(owners) and owners[i] else ""
        lead = [f"{OWNER_SAYS[owner]}:"] if owner in OWNER_SAYS else []
        lines += [""] + lead + [f"```{fence}", command, "```"]
    expect = (step.get("expect") or "").rstrip(".")
    otherwise = (step.get("otherwise") or "").rstrip(".")
    if step.get("check"):
        who = step.get("check_owner") or "the kit"
        check = read_back(step["check"], fence) if fence in ("bash", "powershell") else step["check"]
        lines += ["", f"Check after this step (read-only, {who} runs it and the walk moves on only when it passes):",
                  f"```{fence}", check, "```"]
        if expect:
            lines.append(f"Expected: {expect}.")
        if otherwise:
            lines.append(f"Anything else: {otherwise}.")
    elif kind != "resume":
        lines.append(f"Check: confirm by eye that you see this: {expect or NO_OUTPUT}.")
        if otherwise:
            lines.append(f"Anything else: {otherwise}.")
        lines.append("Then say done.")
    lines.append(f"How do I do this? Say `how {number}`.")
    return "\n".join(lines)


def cmd_checklist(args) -> dict:
    root = Path(args.root)
    task = tid(args.task)
    text = _read(root / "tasks.md")
    found = find_task(text, task)
    if not found:
        return {"ok": False, "code": "task", "line": f"{task} is not in tasks.md."}
    steps = parse_steps(text, task)
    missing = missing_fields(steps) + order_problems(parse_steps(text, task, keep_order=True)) if steps \
        else ["the step block"]
    title = cut(task_title(found[2]))
    if missing:
        return {"ok": True, "ready": False, "task": task, "missing": missing,
                "line": f"{task} {title} has no complete step list yet ({', '.join(missing)}). "
                        "Write it first with draft; never show a bare do-this-yourself line."}
    fence = {"powershell": "powershell", "bash": "bash"}.get(args.shell or "", "text")
    total = len(steps)
    sections = [section(step, i, total, fence) for i, step in enumerate(steps, 1)]
    head = f"{task} {title} is a manual step. The walk pauses here; nothing below runs until you do it."
    card = {
        "question": f"How do you want to do {task} {title}?",
        "options": [
            {"label": "Walk me through it, one step at a time (Recommended)", "word": "steps",
             "result": "shows one step, runs its check after you do it, then the next"},
            {"label": "I'll do the whole thing, then say done", "word": "whole",
             "result": "shows every step now; the checks run once you say the whole task is done"},
            {"label": "I can't do it now: park it and go on with the other tasks", "word": "park",
             "result": f"records {task} as waiting on you in the build-progress file and goes on"},
        ],
    }
    if args.mode == "whole":
        body = "\n\n".join(sections) + "\n\nWhen the whole task is done, say done. Then the kit runs every check."
    else:
        body = sections[0]
    return {"ok": True, "ready": True, "task": task, "title": title, "mode": args.mode, "count": total,
            "head": head, "text": head + "\n\n" + body, "sections": sections, "card": card,
            "checks": [{"step": i, "kind": s["kind"], "check": s.get("check"), "by_eye": not s.get("check")}
                       for i, s in enumerate(steps, 1)]}


def cmd_how(args) -> dict:
    steps = parse_steps(_read(Path(args.root) / "tasks.md"), tid(args.task))
    picked = _pick(steps, args.step)
    if not picked:
        return {"ok": False, "code": "step", "line": f"No step {args.step} on {tid(args.task)}."}
    number, step = picked
    return {"ok": True, "step": number, "text": how_text(step, number, len(steps), Path(args.root))}


def cmd_step_result(args) -> dict:
    task = tid(args.task)
    steps = parse_steps(_read(Path(args.root) / "tasks.md"), task)
    picked = _pick(steps, args.step)
    if not picked:
        return {"ok": False, "code": "step", "line": f"No step {args.step} on {task}."}
    number, step = picked
    outcome = args.outcome
    nxt = steps[number] if number < len(steps) else None
    if outcome == "fail":
        seen = cut(args.seen or "the check did not show the expected result", 200)
        fix = step.get("otherwise") or step.get("mistake") or "do the step again exactly as shown"
        expect = f" Expected: {step['expect'].rstrip('.')}." if step.get("expect") else ""
        mistake = (f" A common mistake: {step['mistake'].rstrip('.')}."
                   if step.get("otherwise") and step.get("mistake") else "")
        return {"ok": True, "move_on": False, "step": number,
                "line": f"Step {number} ({KIND_TITLE[step['kind']]}) did not pass. Seen: {seen}.{expect} "
                        f"What to do: {fix.rstrip('.')}.{mistake} Then do the step again; the kit runs the check again."}
    word = "passed its check" if outcome == "pass" else "is confirmed by eye"
    line = f"Step {number} ({KIND_TITLE[step['kind']]}) {word}."
    if nxt:
        line += f" Next: step {number + 1}, {KIND_TITLE[nxt['kind']]}."
    else:
        line += f" Every step of {task} is done; the kit runs the task checks next."
    return {"ok": True, "move_on": True, "step": number, "next_step": number + 1 if nxt else None, "line": line}


def script_text(task: str, title: str, steps: list[dict], shell: str) -> str:
    total = len(steps)
    if shell == "powershell":
        out = [f"# {task} {title}: step by step. Written by the kit. Nothing runs in bulk.",
               "# Each step asks first. Answer y to run it, s to skip it, q to stop.",
               "$ErrorActionPreference = 'Stop'",
               "function Confirm-Step([string]$Text) {",
               "    $answer = Read-Host \"$Text [y = run it, s = skip, q = stop]\"",
               "    if ($answer -eq 'q') { Write-Host 'Stopped. Nothing else runs.'; exit 1 }",
               "    return ($answer -eq 'y')",
               "}", ""]
        for i, step in enumerate(steps, 1):
            say = lambda s: s.replace('"', "'")  # noqa: E731
            out.append(f"# ---- Step {i} of {total}: {KIND_TITLE[step['kind']]} ----")
            out.append(f"Write-Host \"Step {i} of {total}: {KIND_TITLE[step['kind']]}. {say(step.get('what', ''))}\"")
            if step.get("why"):
                out.append(f"Write-Host \"Why: {say(step['why'])}\"")
            for command in step.get("run") or []:
                if command.startswith("/crav1-"):
                    out.append(f"Write-Host \"Then type this in the chat: {say(command)}\"")
                    continue
                out.append(f"if (Confirm-Step \"Run: {say(command)}\") {{")
                out.append(f"    {command}")
                out.append("}")
            if step["kind"] == "wait" and not step.get("run"):
                out.append(f"Read-Host \"Wait for: {say(step.get('expect') or step.get('what') or 'the change')}. Press Enter when it is there\"")
            if step.get("check"):
                out.append(f"if (Confirm-Step \"Check (read-only): {say(step['check'])}\") {{")
                out.append(f"    {read_back(step['check'], 'powershell')}")
                out.append("}")
                expect = f" Expected: {say(step['expect'])}." if step.get("expect") else ""
                out.append(f"Read-Host \"Did the check pass?{expect} Press Enter to go on, or Ctrl+C to stop\"")
            elif step["kind"] != "resume":
                out.append(f"Read-Host \"Confirm by eye. Expected: {say(step.get('expect') or NO_OUTPUT)}. "
                           "Press Enter to go on, or Ctrl+C to stop\"")
            out.append("")
        return "\n".join(out)
    out = ["#!/usr/bin/env bash", f"# {task} {title}: step by step. Written by the kit. Nothing runs in bulk.",
           "# Each step asks first. Answer y to run it, s to skip it, q to stop.", "set -u",
           "confirm_step() {", "  read -r -p \"$1 [y = run it, s = skip, q = stop] \" answer",
           "  if [ \"$answer\" = q ]; then echo 'Stopped. Nothing else runs.'; exit 1; fi",
           "  [ \"$answer\" = y ]", "}", ""]
    for i, step in enumerate(steps, 1):
        say = lambda s: s.replace('"', "'")  # noqa: E731
        out.append(f"# ---- Step {i} of {total}: {KIND_TITLE[step['kind']]} ----")
        out.append(f"echo \"Step {i} of {total}: {KIND_TITLE[step['kind']]}. {say(step.get('what', ''))}\"")
        if step.get("why"):
            out.append(f"echo \"Why: {say(step['why'])}\"")
        for command in step.get("run") or []:
            if command.startswith("/crav1-"):
                out.append(f"echo \"Then type this in the chat: {say(command)}\"")
                continue
            out.append(f"if confirm_step \"Run: {say(command)}\"; then")
            out.append(f"  {command}")
            out.append("fi")
        if step["kind"] == "wait" and not step.get("run"):
            out.append(f"read -r -p \"Wait for: {say(step.get('expect') or step.get('what') or 'the change')}. Press Enter when it is there \" _")
        if step.get("check"):
            out.append(f"if confirm_step \"Check (read-only): {say(step['check'])}\"; then")
            out.append(f"  {read_back(step['check'], 'bash')}")
            out.append("fi")
            expect = f" Expected: {say(step['expect'])}." if step.get("expect") else ""
            out.append(f"read -r -p \"Did the check pass?{expect} Press Enter to go on, or Ctrl+C to stop \" _")
        elif step["kind"] != "resume":
            out.append(f"read -r -p \"Confirm by eye. Expected: {say(step.get('expect') or NO_OUTPUT)}. "
                       "Press Enter to go on, or Ctrl+C to stop \" _")
        out.append("")
    return "\n".join(out)


def cmd_script(args) -> dict:
    root = Path(args.root)
    task = tid(args.task)
    text = _read(root / "tasks.md")
    found = find_task(text, task)
    steps = parse_steps(text, task)
    if not found or not steps:
        return {"ok": False, "code": "steps", "line": f"{task} has no step list to turn into a script."}
    shell = args.shell
    body = script_text(task, cut(task_title(found[2])), steps, shell)
    ext = ".ps1" if shell == "powershell" else ".sh"
    out = Path(args.out) if args.out else root / "manual" / f"{task}-steps{ext}"
    run = f"pwsh -File {out.as_posix()}" if shell == "powershell" else f"bash {out.as_posix()}"
    where = f"`{out.as_posix()}` (specs repo, only you until you push)"
    if args.yes:
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(body, encoding="utf-8")
    return {"ok": True, "wrote": bool(args.yes), "path": out.as_posix(), "run": run, "steps": len(steps),
            "text": body if not args.yes else None,
            "line": (f"Wrote the step-by-step script to {where}. Run it with `{run}`; it asks before every step."
                     if args.yes else f"Preview of the step-by-step script. Add --yes to write it to {where}.")}


# ---------- park, Done?, done ----------

def progress_file(root: Path, branch: str) -> Path:
    return Path(root) / "build-progress" / (branch.replace("/", "--") + ".md")


def manual_state(text: str) -> dict:
    """{"parked": {T#: reason}, "waiting_check": {T#: check}, "done": [T#]} from `## Manual`."""
    state = {"parked": {}, "waiting_check": {}, "done": []}
    if SECTION not in (text or ""):
        return state
    body = text.split(SECTION, 1)[1]
    for line in body.splitlines()[1:]:
        if line.startswith("## "):
            break
        line = line.strip()
        for regex, key in ((PARKED, "parked"), (WAIT_CHECK, "waiting_check")):
            match = regex.match(line)
            if match:
                state[key][match.group(1)] = match.group(2)
        match = DONE.match(line)
        if match and match.group(1) not in state["done"]:
            state["done"].append(match.group(1))
    for task in state["done"]:
        state["parked"].pop(task, None)
    for task in state["waiting_check"]:
        state["parked"].pop(task, None)
    return state


def write_state(text: str, state: dict, when: str) -> str:
    lines = [SECTION, ""]
    for task, reason in state["parked"].items():
        lines.append(f"- Parked: {task}, waiting on you: {reason} ({when})")
    for task, check in state["waiting_check"].items():
        lines.append(f"- Done waiting on check: {task}: {check} ({when})")
    for task in state["done"]:
        lines.append(f"- Manual done: {task}, checks passed ({when})")
    block = "\n".join(lines) + "\n"
    text = text or ""
    if SECTION in text:
        before, rest = text.split(SECTION, 1)
        after = rest.split("\n## ", 1)
        tail = ("\n## " + after[1]) if len(after) > 1 else ""
        return before.rstrip() + "\n\n" + block + tail
    return text.rstrip() + ("\n\n" if text.strip() else "") + block


def _plan(root: Path, branch: str) -> dict:
    import importlib.util

    path = Path(__file__).resolve().parent / "branch_run.py"
    spec = importlib.util.spec_from_file_location("branch_run_ms", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.branch_plan(Path(root), branch)


def startable_after(root: Path, branch: str, skip: set[str]) -> list[str]:
    """Open tasks on the branch with no stop, other than `skip`."""
    try:
        plan = _plan(root, branch)
    except Exception:  # noqa: BLE001 - park still records the task
        return []
    built = set(re.findall(r"(?m)^- Built: (T\d+),", _read(progress_file(root, branch))))
    return [row["id"] for row in plan.get("tasks") or []
            if not row["done"] and row["id"] not in skip and row["id"] not in built and not row.get("stop")]


def cmd_park(args) -> dict:
    root = Path(args.root)
    task = tid(args.task)
    path = progress_file(root, args.branch)
    text = _read(path)
    state = manual_state(text)
    reason = cut(args.reason or "the step needs a deploy or another person first", 160)
    state["parked"][task] = reason
    new = write_state(text, state, args.date or today())
    if args.yes:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(new, encoding="utf-8")
    go_on = startable_after(root, args.branch, set(state["parked"]) | set(state["waiting_check"]))
    waiting = f"Waiting: you, to do {task} ({reason}); then say done and the walk runs its checks."
    line = (f"Parked {task} as waiting on you in `{path.as_posix()}` (specs repo, only you until you push)."
            if args.yes else f"Preview: parks {task} in `{path.as_posix()}`. Add --yes to write it.")
    line += (f" The walk goes on with {', '.join(go_on)}." if go_on
             else " No other task on this branch can start now; the walk ends with the Waiting line.")
    return {"ok": True, "wrote": bool(args.yes), "task": task, "continue_with": go_on, "waiting": waiting, "line": line}


def done_card(task: str, title: str) -> dict:
    return {
        "question": f"Is {task} {title} done?",
        "options": [
            {"label": "Yes, it is done: run its checks and go on (Recommended)", "word": "yes",
             "result": ("runs the task checks; when they pass, records verify, the tick and the walk steps "
                        "in tasks.md, verify.md and build-progress in one commit, then goes on")},
            {"label": "Not yet: keep it waiting on me and go on with other tasks", "word": "not-yet",
             "result": "nothing changes for this task; the walk goes on with tasks that can start"},
            {"label": "Stop here, nothing changes", "word": "stop", "result": "writes nothing and pauses the walk"},
        ],
    }


def cmd_resume(args) -> dict:
    root = Path(args.root)
    text = _read(progress_file(root, args.branch))
    state = manual_state(text)
    tasks_text = _read(root / "tasks.md")
    asks = []
    wanted = tid(args.task) if args.task else None
    candidates = list(state["parked"])
    if wanted and wanted not in candidates:
        candidates.append(wanted)
    for task in candidates:
        found = find_task(tasks_text, task)
        if not found:
            continue
        match = TASK_LINE.match(found[2])
        if match and match.group(2) != " ":
            continue
        title = cut(task_title(found[2]))
        asks.append({"task": task, "title": title, "card": done_card(task, title)})
    if not asks:
        return {"ok": True, "ask_done": [], "line": "No manual task is waiting on you."}
    return {"ok": True, "ask_done": [a["task"] for a in asks], "asks": asks,
            "line": f"Ask Done? first for {', '.join(a['task'] for a in asks)}; do not stop on the same task again."}


def cmd_done(args) -> dict:
    root = Path(args.root)
    task = tid(args.task)
    path = progress_file(root, args.branch)
    text = _read(path)
    state = manual_state(text)
    when = args.date or today()
    if args.checks == "fail":
        seen = cut(args.seen or "a check did not pass", 200)
        return {"ok": True, "wrote": False, "task": task, "move_on": False,
                "line": f"{task} is not done yet: {seen}. Fix it, say done again, and the checks run again."}
    written = []
    tasks_path = root / "tasks.md"
    verify_path = root / "verify.md"
    status, evidence = None, None
    if args.checks == "pass":
        state["parked"].pop(task, None)
        state["waiting_check"].pop(task, None)
        if task not in state["done"]:
            state["done"].append(task)
        status, evidence = "Implemented, verified", f"Manual steps done by you; checks passed on {when}"
    else:
        check = cut(args.check or "a check that can only pass later", 160)
        state["parked"].pop(task, None)
        state["waiting_check"][task] = check
        status, evidence = "Claimed done, unverified", f"Manual steps done by you on {when}; waiting on check: {check}"
    new_progress = write_state(text, state, when)
    verify_note = None
    new_verify = None
    verify_text = _read(verify_path)
    if verify_text and re.search(rf"(?m)^\|\s*{task}\s*\|", verify_text):
        import importlib.util

        vr_path = Path(__file__).resolve().parents[2] / "crav1-verify-build-against-spec" / "scripts" / "verify_rows.py"
        spec = importlib.util.spec_from_file_location("verify_rows_ms", vr_path)
        vr = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(vr)
        try:
            new_verify = vr.set_row(verify_text, task, status, evidence)
        except KeyError:
            verify_note = f"verify.md has no {task} row; run verify to add it"
    else:
        verify_note = f"verify.md has no {task} row; run verify to add it"
    tasks_text = _read(tasks_path)
    new_tasks = None
    if args.checks == "pass":
        new_tasks = re.sub(rf"(?m)^(\s*- )\[ \](\s+{task}\b)", r"\1[x]\2", tasks_text, count=1)
        if new_tasks == tasks_text:
            new_tasks = None
    committed = None
    if args.yes:
        if new_tasks is not None:
            tasks_path.write_text(new_tasks, encoding="utf-8")
            written.append(tasks_path.as_posix())
        if new_verify is not None:
            verify_path.write_text(new_verify, encoding="utf-8")
            written.append(verify_path.as_posix())
        if args.checks == "pass":
            # 1.222.0: the tick records every walk step the task never ran
            # (nothing-to-do) and its tick, in the same write, so `next`
            # does not offer it again.
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(new_progress, encoding="utf-8")
            _path, stepped = _walk().tick_steps(root, args.branch, task, no_code=True, when=None)
            if stepped is not None:
                new_progress = stepped
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(new_progress, encoding="utf-8", newline="\n")
        written.append(path.as_posix())
        if args.checks == "pass":
            committed = commit_files(root, written, f"Tick {task} and record its walk steps")
    if args.checks == "pass":
        line = f"{task} is done: checks passed" + (", ticked." if verify_note else ", verify recorded and ticked.")
    else:
        # 1.221.0: not ticked, so named as waiting, never as done.
        line = (f"{task} waits on its check ({state['waiting_check'][task]}) and is not ticked yet; "
                "the walk goes on.")
    if verify_note:
        line += f" Note: {verify_note}."
    go_on = startable_after(root, args.branch, set(state["parked"]) | set(state["waiting_check"]) | {task})
    if not args.yes:
        line = "Preview: " + line + " Add --yes to write it."
    elif committed:
        line += f" Committed with its walk steps ({committed}); push when you are ready."
    return {"ok": True, "wrote": bool(args.yes), "task": task, "move_on": True, "status": status,
            "written": written, "committed": committed, "continue_with": go_on, "line": line}


def _walk():
    import importlib.util

    path = Path(__file__).resolve().parent / "build_walk.py"
    spec = importlib.util.spec_from_file_location("build_walk_ms", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def commit_files(root: Path, files: list[str], subject: str) -> str | None:
    """Commit exactly these files in the specs repo (1.222.0); the short hash, or None.

    The tick and its walk steps go in one commit. Nothing is pushed.
    """
    import subprocess

    def git(*argv):
        try:
            done = subprocess.run(["git", "-C", str(root), *argv], capture_output=True, text=True, timeout=30)
        except (OSError, subprocess.SubprocessError):
            return None
        return done.stdout if done.returncode == 0 else None

    if not files or git("rev-parse", "--show-toplevel") is None:
        return None
    import os
    import tempfile

    # The list goes to git in a file, never on the command line (1.220.1).
    fd, listed = tempfile.mkstemp(suffix=".txt")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write("\n".join(str(Path(name).resolve()) for name in files) + "\n")
        if git("add", f"--pathspec-from-file={listed}") is None:
            return None
        if git("commit", "-q", "-m", subject, f"--pathspec-from-file={listed}") is None:
            return None
    finally:
        try:
            os.unlink(listed)
        except OSError:
            pass
    head = git("rev-parse", "--short", "HEAD")
    return head.strip() if head else None


def main(argv: list[str] | None = None) -> int:
    _utf8_stdout()
    parser = argparse.ArgumentParser(description="Guided manual steps for the build walk (1.221.0)")
    sub = parser.add_subparsers(dest="cmd", required=True, metavar="command")
    p = sub.add_parser("draft", help="write a manual task's guided step block in tasks.md")
    p.add_argument("--root", required=True)
    p.add_argument("--task", required=True)
    p.add_argument("--steps", help="JSON list of steps {kind, what, why, where, run, check, expected, otherwise, mistake, docs}")
    p.add_argument("--slug")
    p.add_argument("--branch")
    p.add_argument("--yes", action="store_true")
    p = sub.add_parser("checklist", help="the sectioned checklist and the how-to-do-it card")
    p.add_argument("--root", required=True)
    p.add_argument("--task", required=True)
    p.add_argument("--mode", choices=("steps", "whole"), default="steps")
    p.add_argument("--shell", choices=("powershell", "bash", "text"))
    p.add_argument("--branch")
    p = sub.add_parser("how", help="the optional How do I do this? for one step")
    p.add_argument("--root", required=True)
    p.add_argument("--task", required=True)
    p.add_argument("--step", required=True)
    p = sub.add_parser("script", help="a step-by-step script that asks before each step")
    p.add_argument("--root", required=True)
    p.add_argument("--task", required=True)
    p.add_argument("--shell", choices=("powershell", "bash"), required=True)
    p.add_argument("--out")
    p.add_argument("--yes", action="store_true")
    p = sub.add_parser("step-result", help="what to say after one step's check")
    p.add_argument("--root", required=True)
    p.add_argument("--task", required=True)
    p.add_argument("--step", required=True)
    p.add_argument("--outcome", choices=("pass", "fail", "by-eye"), required=True)
    p.add_argument("--seen")
    p = sub.add_parser("park", help="park the task as waiting on you and go on")
    p.add_argument("--root", required=True)
    p.add_argument("--branch", required=True)
    p.add_argument("--task", required=True)
    p.add_argument("--reason", default="")
    p.add_argument("--date")
    p.add_argument("--yes", action="store_true")
    p = sub.add_parser("resume", help="the Done? card for a parked or stopped manual task")
    p.add_argument("--root", required=True)
    p.add_argument("--branch", required=True)
    p.add_argument("--task")
    p = sub.add_parser("done", help="after Done? yes: record verify, tick, or wait on a later check")
    p.add_argument("--root", required=True)
    p.add_argument("--branch", required=True)
    p.add_argument("--task", required=True)
    p.add_argument("--checks", choices=("pass", "later", "fail"), required=True)
    p.add_argument("--check")
    p.add_argument("--seen")
    p.add_argument("--date")
    p.add_argument("--yes", action="store_true")
    args = parser.parse_args(argv)
    handlers = {"draft": cmd_draft, "checklist": cmd_checklist, "how": cmd_how, "script": cmd_script,
                "step-result": cmd_step_result, "park": cmd_park, "resume": cmd_resume, "done": cmd_done}
    try:
        out = handlers[args.cmd](args)
    except (ValueError, OSError, json.JSONDecodeError) as exc:
        return emit({"ok": False, "code": "input", "line": f"input is not usable: {exc}"}, 2)
    return emit(out, 0 if out.get("ok") else 2)


if __name__ == "__main__":
    sys.exit(main())
