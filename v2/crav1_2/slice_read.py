"""Read-only readers for a 1.x slice folder (docs/specs/<slug>/).

Each reader takes the text 1.x writes and returns plain data. Nothing here
writes a file, calls git, or asks a host. The rules mirror the 1.x ready
check (walk_progress.py readiness and the scripts it loads); the parity
table in docs/ready-check-parity.md names the 1.x function for each one.
"""

from __future__ import annotations

import hashlib
import re
from datetime import datetime, timezone
from pathlib import Path

from crav1_2.errors import EngineError

# ---------------------------------------------------------------- files


def read(root: Path, name: str) -> str | None:
    path = root / name
    if not path.is_file():
        return None
    try:
        return path.read_text(encoding="utf-8")
    except UnicodeDecodeError as exc:
        raise EngineError(f"Refused: {name} is not UTF-8 (byte {exc.start}), so the ready check stops, as 1.x does.") from exc


def section(text: str | None, heading: str) -> list[str]:
    """Lines under one `## Heading`, up to the next `## `."""
    lines = (text or "").splitlines()
    want = heading.strip().lower()
    for index, line in enumerate(lines):
        if line.strip().lower() == want:
            out = []
            for rest in lines[index + 1:]:
                if rest.startswith("## "):
                    break
                out.append(rest)
            return out
    return []


# ---------------------------------------------------------------- tasks.md

TASK = re.compile(r"^\s*- \[( |x|X)\] T(\d+)\b[:.]?\s*(.*)$")
AFTER = re.compile(r"\(after:\s*([^)]*)\)")
_AFTER_PR = re.compile(r"\bPR\s*(\d+)\b", re.I)
_AFTER_PR_PROSE = re.compile(r"\bafter\s+PR\s+(\d+)\s+merges\b", re.I)
MAP_MARK = re.compile(r"\(map:\s*([^)]*)\)", re.I)
BRANCH_MARK = re.compile(r"\(branch:\s*([^)]*)\)", re.I)
ANY_BRANCH_MARK = re.compile(r"\((?:branch|map):\s*([^)]+)\)", re.I)
TASK_BRANCH_LINE = re.compile(r"^\s*[-*]\s*\[[ xX]\]\s*\**\s*(T\d+)\b.*?\(branch:\s*([^)]*)\)", re.M)
PR_MERGED = re.compile(r"\(PR\s+\d+\s*,\s*merged\b|\(PR\s+\d+\)\s*merged\b", re.I)
TASK_PR = re.compile(r"(?<![\w/])PR\s*#?(\d+)\b|/(?:pull|pullrequest)/(\d+)", re.I)
PR_NOTE = re.compile(r"\(PR\s+#?(\d+)\b", re.I)


def branch_token(value: str | None) -> str:
    """The branch in a mark: a repo prefix is the first word, the branch the last."""
    parts = (value or "").strip().split()
    return parts[-1].strip("`.,;:") if parts else ""


def pr_merged(text: str | None) -> bool:
    """The kit merge mark only: `(PR 78, merged)` or `(PR 78) merged`."""
    return bool(PR_MERGED.search(text or ""))


def task_pr_numbers(rest: str | None) -> list[int]:
    numbers: list[int] = []
    for match in TASK_PR.finditer(rest or ""):
        number = int(match.group(1) or match.group(2))
        if number not in numbers:
            numbers.append(number)
    return numbers


def after_pr_numbers(rest: str | None) -> list[int]:
    text = rest or ""
    found: list[int] = []
    mark = AFTER.search(text)
    if mark:
        for raw in _AFTER_PR.findall(mark.group(1)):
            if int(raw) not in found:
                found.append(int(raw))
    for raw in _AFTER_PR_PROSE.findall(text):
        if int(raw) not in found:
            found.append(int(raw))
    return found


def parse_tasks(text: str | None) -> list[dict]:
    """Task lines in file order.

    `deps` is the `(after: ...)` list, else the task just before (the first
    task waits on nothing); `recorded` says which.
    """
    tasks: list[dict] = []
    prev = None
    for line in (text or "").splitlines():
        match = TASK.match(line)
        if not match:
            continue
        number, rest = int(match.group(2)), match.group(3)
        after = AFTER.search(rest)
        if after:
            deps = [int(n) for n in re.findall(r"T(\d+)", after.group(1))]
            recorded = True
        else:
            deps = [prev] if prev is not None else []
            recorded = False
        mapped = MAP_MARK.search(rest)
        marked = BRANCH_MARK.search(rest)
        tasks.append({
            "id": number,
            "ticked": match.group(1) != " ",
            "rest": rest,
            "name": task_name(rest),
            "deps": deps,
            "recorded": recorded,
            "after_prs": after_pr_numbers(rest),
            "map": branch_token(mapped.group(1)) if mapped else None,
            "branch": branch_token(marked.group(1)) if marked else None,
        })
        prev = number
    return tasks


def task_branch_marks(text: str | None) -> dict[str, str]:
    """{"T5": branch} from each task line's `(branch: ...)`, as written."""
    return {f"T{int(m.group(1)[1:])}": m.group(2).strip().strip("`")
            for m in TASK_BRANCH_LINE.finditer(text or "")}


def merged_branch_names(spec_text: str | None) -> set[str]:
    """Match `Branch:` lines in spec.md whose pull request carries the merge mark."""
    names: set[str] = set()
    for line in (spec_text or "").splitlines():
        stripped = line.strip()
        if stripped.startswith("- "):
            stripped = stripped[2:].strip()
        if not stripped.lower().startswith("branch:") or not pr_merged(stripped):
            continue
        body = re.sub(r"\([^)]*\)", " ", stripped.split(":", 1)[1])
        body = re.sub(r"\bmerged\b", " ", body, flags=re.I)
        token = branch_token(body)
        if token:
            names.add(token)
    return names


def task_merged(rest: str | None, branches: set[str]) -> bool:
    if pr_merged(rest):
        return True
    for mark in ANY_BRANCH_MARK.finditer(rest or ""):
        token = branch_token(mark.group(1))
        if token and token in branches:
            return True
    return False


# Task names: the text before the verify items, kit marks dropped.
BRANCH_NAME = re.compile(r"\b((?:feature|feat|hotfix|bugfix|fix|spec|chore|bug)/[A-Za-z0-9][A-Za-z0-9._/-]*)")
_BRANCH_FROM = re.compile(
    r"^\s*`?(?:feature|feat|hotfix|bugfix|fix|spec|chore|bug)/[A-Za-z0-9][A-Za-z0-9._/-]*`?"
    r"\s+from\s+`?[A-Za-z0-9][A-Za-z0-9._/-]*`?",
    re.I,
)
_MARK_PAREN = re.compile(r"\((?:[^()]*)\b(?:secret|after person|TEST)\b[^()]*\)", re.I)
_NOTE_OPEN = re.compile(r"\s*\((?:verify|spec|after|branch|step|map):", re.I)
_VERIFY_KINDS = (
    r"(?:unit|integration|contract|system|e2e|end-to-end|regression|smoke|"
    r"manual|live|ui|api|performance|load|security|acceptance)"
)
_VERIFY_START = re.compile(
    r"\s*(?:\((?:verify|checks?|tests?)\s*:"
    rf"|[;(]\s*{_VERIFY_KINDS}(?:\s+tests?)?\s*(?:[—–:]|\s-\s|--)"
    r"|\(\s*regression\b)",
    re.I,
)


def _drop_notes(text: str) -> str:
    out, pos = [], 0
    while True:
        found = _NOTE_OPEN.search(text, pos)
        if not found:
            out.append(text[pos:])
            break
        out.append(text[pos:found.start()])
        depth, index = 1, found.end()
        while index < len(text) and depth:
            if text[index] == "(":
                depth += 1
            elif text[index] == ")":
                depth -= 1
            index += 1
        out.append(" ")
        pos = index
    return "".join(out)


def _tidy(text: str) -> str:
    text = re.sub(r"\s+", " ", text or "")
    text = re.sub(r"\s+([,;:.)])", r"\1", text)
    text = re.sub(r"\(\s+", "(", text)
    text = re.sub(r"\(\)", "", text)
    text = re.sub(r",\s*,", ",", text)
    return re.sub(r"\s+", " ", text).strip(" ,;.:")


def _balance(text: str) -> str:
    out: list[str] = []
    opened: list[int] = []
    for ch in text or "":
        if ch == "(":
            opened.append(len(out))
            out.append(ch)
        elif ch == ")":
            if opened:
                opened.pop()
                out.append(ch)
        else:
            out.append(ch)
    for index in reversed(opened):
        del out[index]
    return "".join(out)


def task_name(rest: str | None) -> str:
    text = rest or ""
    if _BRANCH_FROM.match(text):
        _head, sep, tail = text.partition(":")
        if sep and tail.strip():
            text = tail.strip()
    previous = None
    while text != previous:
        previous = text
        text = _MARK_PAREN.sub(" ", text)
    found = _VERIFY_START.search(text)
    if found:
        text = text[:found.start()]
    text = _drop_notes(text)
    text = re.sub(r"\s*\(PR\s+\d+[^)]*\)", " ", text, flags=re.I)
    text = BRANCH_NAME.sub(" ", text)
    text = re.sub(r"`+", " ", text)
    text = _tidy(_balance(text))
    if text:
        return text
    fallback = _drop_notes(rest or "")
    fallback = re.sub(r"\s*\(PR\s+\d+[^)]*\)", " ", fallback, flags=re.I)
    fallback = BRANCH_NAME.sub(" ", fallback)
    return _tidy(re.sub(r"`+", "", fallback)) or "work"


# ---------------------------------------------------------------- verify.md

PASSED = ("implemented, verified", "implemented, verified, tick pending", "implemented, verified on branch")
WAITING_STATUSES = ("implemented, verified on branch", "implemented, verified, tick pending")
VERIFY_ROW = re.compile(r"^\|\s*T(\d+)\s*\|[^|]*\|\s*([^|]+?)\s*\|", re.M)


def _cells(line: str) -> list[str]:
    return [cell.strip() for cell in line.strip().strip("|").split("|")]


def verify_statuses(text: str | None) -> dict[str, str]:
    """{"T5": status} from every table row that leads with a task id."""
    return {f"T{int(n)}": status for n, status in VERIFY_ROW.findall(text or "")}


def verify_passed(status: str | None) -> bool:
    return str(status or "").strip().lower() in PASSED


def is_waiting_status(status: str | None) -> bool:
    return str(status or "").strip().lower() in WAITING_STATUSES


def overview_status(text: str | None, tid: str) -> str | None:
    """The Status cell on the `## Tasks` table, or None when that row is absent."""
    if not text:
        return None
    inside = False
    for line in text.splitlines():
        if line.startswith("## Tasks"):
            inside = True
            continue
        if inside and line.startswith("## "):
            break
        if not inside or not line.startswith("|"):
            continue
        cells = _cells(line)
        if cells and cells[0] == tid and len(cells) >= 3 and cells[2] not in ("Status", "---"):
            return cells[2]
    return None


def listed_not_implemented(text: str | None, tid: str) -> bool:
    status = overview_status(text, tid)
    if status is not None:
        return "not implemented" in status.lower()
    for line in (text or "").splitlines():
        if not line.startswith("|"):
            continue
        cells = _cells(line)
        if cells and cells[0].lower() == "not implemented" and re.search(rf"\b{re.escape(tid)}\b", " ".join(cells[1:])):
            return True
    return False


def verify_for(text: str | None, tid: str) -> tuple[str, str | None]:
    """("done", None) or ("needs-verify", why) for a ticked task."""
    if not text:
        return "needs-verify", "no verify.md row"
    for line in text.splitlines():
        if not line.startswith("|"):
            continue
        cells = _cells(line)
        if not cells or cells[0] != tid or len(cells) < 3:
            continue
        status = cells[2].lower()
        if "verified on branch" in status:
            return "needs-verify", "verified on a branch that is not merged"
        if "unverified" in status or "claimed" in status:
            return "needs-verify", "claimed done, unverified"
        if "failed" in status:
            return "needs-verify", "verify failed"
        if "verified" in status:
            return "done", None
        return "needs-verify", "no verify.md row"
    for line in text.splitlines():
        if not re.search(rf"\b{re.escape(tid)}\b", line):
            continue
        low = line.lower()
        if "unverified" in low or "claimed done" in low:
            return "needs-verify", "claimed done, unverified"
        if "verify failed" in low:
            return "needs-verify", "verify failed"
        if "implemented, verified" in low:
            return "done", None
    return "needs-verify", "no verify.md row"


# ---------------------------------------------------------------- plan.md

REVIEWED = re.compile(r"^Reviewed:\s*.*?P# open:\s*(\d+)", re.M)


def reviewed_warning(plan_text: str) -> str | None:
    match = REVIEWED.search(plan_text or "") if (plan_text or "").strip() else None
    if not match:
        return "plan review unknown (inferred), run /crav1-review-plan"
    count = int(match.group(1))
    if count > 0:
        return f"plan review has {count} open P# (recorded), see /crav1-tighten-plan"
    return None


# ---------------------------------------------------------------- spec.md open questions

_Q_TASKS = re.compile(r"^T\d+(, T\d+)*$")
_TASK_ID = re.compile(r"\bT\d+\b")
_NONE = re.compile(r"^none(?: \(([^)]+)\))?$")
_WHOLE = re.compile(r"^(?:the\s+)?whole\s+slice$", re.I)
_RISK_PHRASE = "do not implement until resolved"
_QUESTION_TAG = re.compile(r"\(question:\s*([^)]+)\)", re.I)
_NAMED_BLOCKS = re.compile(r"\bblocks:?\s*((?:T\d+\s*(?:,\s*)?)+)", re.I)
_ASKED_WHO = re.compile(r"\bto\s+([^.,;]+)")
_PENDING_WHO = re.compile(r"\bfor\s+([^.,;]+)")
_Q_FIELD = re.compile(r"^(?:q|question)\s*:\s*(.+)$", re.I)
_OWNER_FIELD = re.compile(r"^owner\s*:\s*(.+)$", re.I)
_ASK_FIELD = re.compile(r"^ask\s*:\s*(.+)$", re.I)
_WAITING_FOR = re.compile(r"\bwaiting for\s+(.+?)(?=\s+(?:to|on|before|until|about)\b|[,.;?!]|$)", re.I)
_VOLATILE = re.compile(
    r"\b[0-9a-fA-F]{7,40}\b|\bPR\s*#?\d+\b|\(\s*PR\s+\d+(?:,\s*merged)?\s*\)|\bcommits?\b|\b\d{4}-\d{2}-\d{2}\b",
    re.I,
)


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", text or "").strip().lower()


def question_key(text: str) -> str:
    return hashlib.sha256(_norm(text).encode("utf-8")).hexdigest()[:12]


def question_stable_key(text: str) -> str:
    return hashlib.sha256(_norm(_VOLATILE.sub(" ", text or "")).encode("utf-8")).hexdigest()[:12]


def _field(pattern: re.Pattern, marks: list[str]) -> str | None:
    found = None
    for mark in marks or []:
        match = pattern.match(str(mark).strip())
        if match and match.group(1).strip():
            found = match.group(1).strip().strip("\"'")
    return found


def _first_sentence(text: str) -> str:
    return re.split(r"(?<=[.!?])\s+", (text or "").strip(), maxsplit=1)[0].strip()


def _said_asked(text: str, marks: list[str]) -> bool:
    for piece in [text or "", *(marks or [])]:
        for found in re.finditer(r"\b(raised with|waiting for|sent to|asked)\s+(?:the\s+)?(\S+)", piece, re.I):
            if found.group(2)[:1].isupper():
                return True
    return False


def open_questions(spec_text: str | None, task_ids: list[str] | None, resolve_recorded: bool) -> list[dict]:
    """Kept-open questions (no `Answered:` line) under `## Open questions`, in order.

    mark is tasks, none, whole, inferred, missing, or unparsed.
    """
    raw: list[dict] = []
    current = None
    for line in section(spec_text, "## Open questions"):
        if line.startswith("- ") and not line.startswith("  "):
            body = line[2:].strip()
            current = {"text": body, "marks": []} if body else None
            if current:
                raw.append(current)
            continue
        if current is not None and line.startswith("  - "):
            current["marks"].append(line[4:].strip())
            continue
        quoted = re.match(r"^\s{2,}>\s?(.*)$", line)
        if current is not None and quoted and not current["marks"]:
            current.setdefault("quote", []).append(quoted.group(1).strip())
    known = set(task_ids) if task_ids is not None else None
    out = []
    for item in raw:
        marks = item["marks"]
        if any(mark.startswith("Answered:") for mark in marks):
            continue
        blocks = [mark.split(":", 1)[1].strip() for mark in marks if mark.lower().startswith("blocks:")]
        line = blocks[-1] if blocks else None
        reason = None
        whole = False
        if line is None:
            named = [] if known is None else list(dict.fromkeys(t for t in _TASK_ID.findall(item["text"]) if t in known))
            if named:
                mark, tasks = "inferred", named
            else:
                mark, tasks = "missing", []
                whole = not resolve_recorded
        elif _NONE.fullmatch(line):
            mark, tasks, reason = "none", [], _NONE.fullmatch(line).group(1)
        elif _WHOLE.fullmatch(line):
            mark, tasks, whole = "whole", [], True
        elif _Q_TASKS.fullmatch(line):
            mark, tasks = "tasks", [part.strip() for part in line.split(",")]
        else:
            mark, tasks, whole = "unparsed", [], True
        mark_who = None
        asked = False
        for mark_line in marks:
            if mark_line.startswith("Asked:"):
                asked = True
                found = _ASKED_WHO.search(mark_line)
                if found:
                    mark_who = found.group(1).strip()
            elif mark_line.startswith("Pending:"):
                found = _PENDING_WHO.search(mark_line)
                if found:
                    mark_who = found.group(1).strip()
        asked = asked or _said_asked(item["text"], marks)
        owner = _field(_OWNER_FIELD, marks) or _field(_ASK_FIELD, marks)
        waiting = _WAITING_FOR.search(item["text"])
        who = owner or ((waiting.group(1).strip() or None) if waiting else None) or mark_who
        prompt = _field(_Q_FIELD, marks)
        if not prompt:
            bullet = _Q_FIELD.match(item["text"].strip())
            prompt = bullet.group(1).strip().strip("\"'") if bullet and bullet.group(1).strip() else ""
        out.append({
            "text": item["text"],
            "prompt": prompt,
            "key": question_key(item["text"]),
            "stable_key": question_stable_key(item["text"]),
            "mark": mark,
            "tasks": tasks,
            "reason": reason,
            "who": who,
            "owner_recorded": bool(owner),
            "asked": asked,
            "blocks_slice": whole,
            "recorded": mark in ("tasks", "none", "whole"),
        })
    return out


def _match_question(line: str, questions: list[dict]) -> dict | None:
    tag = _QUESTION_TAG.search(line)
    if tag:
        want = _norm(tag.group(1))
        hits = [q for q in questions
                if want and (_norm(_first_sentence(q["text"])).startswith(want) or _norm(q["text"]).startswith(want))]
        if hits:
            hits.sort(key=lambda q: len(_norm(_first_sentence(q["text"]))))
            return hits[0]
    low = _norm(line)
    for question in questions:
        sentence = _norm(_first_sentence(question["text"]))
        if sentence and sentence in low:
            return question
    named: list[str] = []
    for match in _NAMED_BLOCKS.finditer(line):
        for task in re.findall(r"T\d+", match.group(1)):
            if task not in named:
                named.append(task)
    if not named:
        return None
    wanted = set(named)
    exact = [q for q in questions if q["mark"] == "tasks" and set(q["tasks"]) == wanted]
    if len(exact) == 1:
        return exact[0]
    holding = [q for q in questions if q["mark"] == "tasks" and wanted <= set(q["tasks"])]
    return holding[0] if len(holding) == 1 else None


def risk_blocks(plan_text: str | None, questions: list[dict]) -> list[dict]:
    """`## Risks` lines in plan.md that say do not implement until resolved."""
    rows = []
    for line in section(plan_text, "## Risks"):
        if _RISK_PHRASE not in line.lower():
            continue
        matched = _match_question(line, questions)
        if matched is None:
            blocks = True  # no matching question
        elif matched["mark"] != "missing":
            blocks = False  # the question has a Blocks line, or the text names its tasks
        else:
            blocks = bool(matched["blocks_slice"])  # false once resolve-open-questions is recorded
        rows.append({"text": line.strip(), "blocks_slice": blocks, "question": matched["text"] if matched else None})
    return rows


# ---------------------------------------------------------------- spec.md approval needed

_HOLDS_TASKS = re.compile(r"^T\d+(?:,\s*T\d+)*$")
_HOLDS_NONE = re.compile(r"^none(?:\s*\([^)]*\))?$", re.I)
_WHO_TEXT = re.compile(r"^(?:person\s+)?(?P<who>.+?)\s+(?:approves|gives a yes)\b", re.I)
_ACCEPTED = re.compile(r'"\s*\(accepted by (?P<recorder>.+?) (?P<accepted>\d{4}-\d{2}-\d{2})\)\s*$')


def _approval_person(value: str | None) -> str:
    return re.sub(r"^person\s+", "", re.sub(r"\s+", " ", (value or "").strip().lower()))


def _parse_approved(line: str) -> str | None:
    """The approver on a well-formed `Approved:` line, else None."""
    body = (line or "").strip()
    if body.startswith("- "):
        body = body[2:].strip()
    head = re.match(r"^Approved:\s*(.*?),\s*(\d{4}-\d{2}-\d{2}),\s*(.*)$", body)
    if not head:
        return None
    tail = _ACCEPTED.search(head.group(3))
    if not tail:
        return None
    before = head.group(3)[: tail.start()]
    split = before.rfind(', "')
    if split < 0:
        return None
    if not before[:split].strip().rstrip(",") or '"' in before[split + 3:]:
        return None
    return head.group(1).strip()


def approval_holds(spec_text: str | None, task_ids: list[str]) -> dict[str, dict]:
    """{"T4": item} for the first unapproved `## Approval needed` item that holds each task."""
    raw: list[dict] = []
    current = None
    for line in section(spec_text, "## Approval needed"):
        if line.startswith("- ") and not line.startswith("  "):
            body = line[2:].strip()
            current = {"text": body, "marks": []} if body else None
            if current:
                raw.append(current)
            continue
        if current is not None and line.startswith("  - "):
            current["marks"].append(line[4:].strip())
    known = set(task_ids)
    found: dict[str, dict] = {}
    for item in raw:
        person = None
        holds_lines: list[str] = []
        approved: list[str] = []
        asked = False
        for mark in item["marks"]:
            low = mark.lower()
            if low.startswith("person:"):
                person = mark.split(":", 1)[1].strip()
            elif low.startswith("holds:"):
                holds_lines.append(mark.split(":", 1)[1].strip())
            elif mark.startswith("Approved:"):
                who = _parse_approved(mark)
                if who:
                    approved.append(who)
            elif mark.startswith("Cleared:"):
                approved = []
            elif mark.startswith("Asked:"):
                asked = True
        text_who = _WHO_TEXT.match(item["text"].strip())
        who = person or ((text_who.group("who").strip() or None) if text_who else None)
        hold = holds_lines[-1] if holds_lines else None
        if hold is None:
            tasks = list(dict.fromkeys(t for t in _TASK_ID.findall(item["text"]) if t in known))
        elif _HOLDS_NONE.fullmatch(hold):
            tasks = []
        elif _HOLDS_TASKS.fullmatch(hold):
            tasks = [part.strip() for part in hold.split(",")]
        else:
            tasks = []
        match = next((a for a in approved if who and _approval_person(a) and _approval_person(a) == _approval_person(who)), None)
        if match is None and not who and len(approved) == 1:
            match = approved[0]
        if match is not None or not tasks:
            continue
        for tid in tasks:
            found.setdefault(tid, {"text": item["text"], "who": who, "asked": asked})
    return found


# ---------------------------------------------------------------- claims.md

_CLAIM_STRICT = re.compile(
    r"^In progress:\s*(?P<branch>\S+),\s*(?P<tasks>T?\d+(?:\s*,\s*T?\d+)*),\s*"
    r"(?P<user>.+),\s*since\s+(?P<since>\S.*?)\s*$",
    re.I,
)
_CLAIM_LOOSE = re.compile(
    r"^\s*In progress:\s*(?P<branch>\S+),\s*(?P<tasks>T?\d+(?:\s*,\s*T?\d+)*),\s*(?P<user>.+?),\s*since\s+(?P<since>\S+)\s*$",
    re.I | re.M,
)
_NAME_PREFIXES = ("admin", "administrator", "ext", "external", "guest", "contractor")
_TRAILING_TAG = re.compile(r"\s*[\(\[][^()\[\]]*[\)\]]\s*$")


def clean_name(name: str | None) -> str:
    """`Admin Person A` -> `Person A`; `Person B (Tag)` -> `Person B`."""
    text = " ".join(str(name or "").split())
    previous = None
    while text and text != previous:
        previous = text
        text = _TRAILING_TAG.sub("", text).strip()
        parts = text.split(" ", 1)
        if len(parts) == 2 and parts[0].lower().rstrip(":") in _NAME_PREFIXES:
            text = parts[1].strip()
    return text


def same_person_clean(left: str | None, right: str | None) -> bool:
    key = clean_name(left).casefold()
    return bool(key) and key == clean_name(right).casefold()


def same_person_plain(left: str | None, right: str | None) -> bool:
    return (left or "").strip().casefold() == (right or "").strip().casefold()


def _parse_when(value: str) -> datetime:
    text = (value or "").strip()
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    when = datetime.fromisoformat(text)
    return when if when.tzinfo else when.replace(tzinfo=timezone.utc)


def claims_held(text: str | None) -> list[dict]:
    """Claims that hold rows: lines whose time parses (the claims-file rule)."""
    out = []
    for raw in (text or "").splitlines():
        match = _CLAIM_STRICT.match(raw.strip())
        if not match:
            continue
        try:
            tasks = []
            for part in [p.strip() for p in match.group("tasks").replace(";", ",").split(",") if p.strip()]:
                number = re.match(r"^T?(\d+)$", part, re.I)
                if not number:
                    raise ValueError(part)
                if f"T{int(number.group(1))}" not in tasks:
                    tasks.append(f"T{int(number.group(1))}")
            when = _parse_when(match.group("since"))
        except ValueError:
            continue
        out.append({
            "branch": match.group("branch").strip(),
            "tasks": tasks,
            "user": match.group("user").strip(),
            "since_date": when.date().isoformat(),
        })
    return out


def claims_listed(text: str | None) -> list[dict]:
    """Claims the walk start reads: any `In progress:` line of the right shape."""
    out = []
    for match in _CLAIM_LOOSE.finditer(text or ""):
        out.append({
            "branch": match.group("branch"),
            "tasks": [f"T{int(n)}" for n in re.findall(r"\d+", match.group("tasks"))],
            "user": clean_name(match.group("user")),
            "since": match.group("since")[:10],
        })
    return out


# ---------------------------------------------------------------- build-progress/<branch>.md

_BUILD_STEP = re.compile(r"^-\s*Step:\s*build\b(?P<rest>[^\n]*)$(?P<body>(?:\n[ \t]+.*)*)", re.M | re.I)
_RESULT_TASK = re.compile(r"^(?:done|merged)\b\s*\(\s*T(\d+)\s*:", re.I)
_BUILT_ROW = re.compile(r"^-\s*Built:\s*([^,\n]*)", re.M | re.I)
_STEP_ROW = re.compile(r"^-\s*Step:\s*(?P<step>[^\n]*?)\s*$(?P<body>(?:\n[ \t]+.*)*)", re.M | re.I)
_PUSH_STEPS = ("open-pr", "comment", "merge-base", "wait-merge")
_PUSHED_RESULT = re.compile(r"^(done|opened|merged|pushed|commented|waits?|nothing[- ]to[- ]do|skipped|not needed)\b", re.I)
_DONE_RESULT = re.compile(r"^(done|merged|nothing[- ]to[- ]do|skipped|not needed)\b", re.I)
_PROGRESS_STEP = re.compile(r"^- Step:\s*(\S+)", re.M)
_PROGRESS_PR = re.compile(r"\b(?:PR|pull request)\s+#?(\d+)", re.I)
_PR_HEADER = re.compile(r"^PR:\s*#?(\d+)\s*$", re.M | re.I)
MERGE_WAIT_STEPS = ("comment", "wait-merge")


def progress_tasks(text: str | None) -> dict:
    """{"listed", "built", "all"} task ids a build-progress file is about."""
    text = text or ""
    head = text.split("\n- Step:", 1)[0]
    line = re.search(r"^Tasks:\s*(.*)$", head, re.M)
    listed = [f"T{int(n)}" for n in re.findall(r"\bT(\d+)\b", line.group(1))] if line else []
    named: list[str] = []
    built: list[str] = []
    for match in _BUILD_STEP.finditer(text):
        ids = [f"T{int(n)}" for n in re.findall(r"\bT(\d+)\b", match.group("rest"), re.I)]
        result = re.search(r"^[ \t]+Result:\s*(.*)$", match.group("body") or "", re.M)
        done = bool(result and re.match(r"(done|merged)\b", result.group(1).strip(), re.I))
        if not ids and result:
            lead = _RESULT_TASK.match(result.group(1).strip())
            if lead:
                ids = [f"T{int(lead.group(1))}"]
        for task in ids:
            if task not in named:
                named.append(task)
            if done and task not in built:
                built.append(task)
    for match in _BUILT_ROW.finditer(text):
        for n in re.findall(r"\bT(\d+)\b", match.group(1)):
            if f"T{int(n)}" not in built:
                built.append(f"T{int(n)}")
    everything = list(listed)
    for task in named + built:
        if task not in everything:
            everything.append(task)
    return {"listed": listed, "built": built, "all": everything}


def progress_pushed(text: str | None) -> dict:
    """{"pushed", "verified"}: tasks a push step, and a verify step, came after."""
    text = text or ""
    head = text.split("\n- Step:", 1)[0]
    line = re.search(r"^Tasks:\s*(.*)$", head, re.M)
    joined: dict[str, int] = {}
    if line:
        for n in re.findall(r"\bT(\d+)\b", line.group(1)):
            joined.setdefault(f"T{int(n)}", -1)
    pushed: list[str] = []
    verified: list[str] = []
    for index, match in enumerate(_STEP_ROW.finditer(text)):
        step = " ".join(match.group("step").split()).lower()
        result = re.search(r"^[ \t]+Result:\s*(.*)$", match.group("body") or "", re.M)
        result_text = result.group(1).strip() if result else ""
        named = [f"T{int(n)}" for n in re.findall(r"\bt(\d+)\b", step)]
        if step.startswith("start ") and named:
            for task in named:
                joined[task] = index
            continue
        if step.startswith("build") and named:
            for task in named:
                joined.setdefault(task, index)
            continue
        base = step.split(" ", 1)[0]
        if base in _PUSH_STEPS and (base == "wait-merge" or _PUSHED_RESULT.match(result_text)):
            for task, at in joined.items():
                if at < index and task not in pushed:
                    pushed.append(task)
        elif base == "verify" and _DONE_RESULT.match(result_text):
            for task, at in joined.items():
                if at < index and task not in verified:
                    verified.append(task)
    return {"pushed": pushed, "verified": verified}


def file_pr(text: str | None) -> int | None:
    """The pull request a build-progress file is about."""
    head = (text or "").partition("\n- Step:")[0]
    match = _PR_HEADER.search(head)
    if match:
        return int(match.group(1))
    blocks = re.split(r"(?m)^- Step:", text or "")[1:]
    steps = [(block.split(None, 1)[0].strip().lower() if block.split() else "", block) for block in blocks]
    for name, block in reversed(steps):
        if name == "open-pr":
            prs = _PROGRESS_PR.findall(block)
            if prs:
                return int(prs[0])
    for name, block in reversed(steps):
        if name in MERGE_WAIT_STEPS:
            prs = _PROGRESS_PR.findall(block)
            if prs:
                return int(prs[-1])
    prs = _PROGRESS_PR.findall(text or "")
    return int(prs[-1]) if prs else None


def unreadable_progress(root: Path) -> list[str]:
    """build-progress files that are not UTF-8. progress_files() skips them."""
    folder = root / "build-progress"
    bad = []
    for path in sorted(folder.glob("*.md")) if folder.is_dir() else []:
        try:
            path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            bad.append(path.name)
    return bad


def progress_files(root: Path) -> list[tuple[Path, str]]:
    folder = root / "build-progress"
    if not folder.is_dir():
        return []
    out = []
    for path in sorted(folder.glob("*.md")):
        try:
            out.append((path, path.read_text(encoding="utf-8")))
        except (OSError, UnicodeDecodeError):
            continue
    return out


def walk_state(path: Path, text: str) -> tuple[str, dict]:
    """(branch, state) for one build-progress file."""
    branch = None
    built: set[int] = set()
    merged = False
    step = ""
    listed: set[int] = set()
    failed: dict[str, str] = {}
    for line in text.splitlines():
        stripped = line.strip()
        lower = stripped.lower()
        if lower.startswith("tasks:") and not step and not listed:
            listed = {int(n) for n in re.findall(r"\bT(\d+)\b", stripped)}
        elif lower.startswith("branch:") and branch is None:
            branch = stripped.split(":", 1)[1].strip()
        elif lower.startswith("- step:"):
            step = stripped.split(":", 1)[1].strip().lower()
        elif lower.startswith("- built:"):
            built.update(int(n) for n in re.findall(r"\bT(\d+)\b", stripped.split(",", 1)[0]))
        elif re.match(r"result:\s*(failed|fail|reopened)\b", stripped, re.I):
            failed[step] = "failed"
        elif re.match(r"result:\s*(done|merged)\b", stripped, re.I):
            failed[step] = "done"
            if step.startswith("build "):
                built.update(int(n) for n in re.findall(r"\bt(\d+)\b", step))
            elif step.startswith("merge-pr"):
                merged = True
    named = progress_tasks(text)
    built.update(int(task[1:]) for task in named["built"])
    listed.update(int(task[1:]) for task in named["all"])
    prs = _PROGRESS_PR.findall(text)
    shown = progress_pushed(text)
    return branch or path.stem.replace("--", "/"), {
        "built": built,
        "pr": int(prs[-1]) if prs else None,
        "merged": merged,
        "tasks": listed,
        "wait_merge": step in MERGE_WAIT_STEPS and not merged,
        "pushed": {int(task[1:]) for task in shown["pushed"]},
        "verified": {int(task[1:]) for task in shown["verified"]},
        "path": path,
        "text": text,
    }


def walks(root: Path) -> dict[str, dict]:
    """{branch: state} for every build-progress file; a later file with the same branch wins."""
    out: dict[str, dict] = {}
    for path, text in progress_files(root):
        branch, state = walk_state(path, text)
        out[branch] = state
    return out


def merge_waits(root: Path) -> dict[str, dict]:
    """{"T5": {branch, pr, owner}} for files whose last step is comment or wait-merge."""
    out: dict[str, dict] = {}
    for path, text in progress_files(root):
        steps = _PROGRESS_STEP.findall(text)
        if not steps or steps[-1].strip().lower() not in MERGE_WAIT_STEPS:
            continue
        head = text.split("\n- Step:", 1)[0]
        tasks_line = re.search(r"^Tasks:\s*(.*)$", head, re.M)
        branch_line = re.search(r"^Branch:\s*(\S+)", head, re.M)
        owner_line = re.search(r"^Owner:\s*(\S+)", head, re.M)
        ids = re.findall(r"\bT(\d+)\b", tasks_line.group(1)) if tasks_line else []
        for task in progress_tasks(text)["all"]:
            if task[1:] not in ids and str(int(task[1:])) not in ids:
                ids.append(task[1:])
        pr = file_pr(text)
        for number in ids:
            out[f"T{int(number)}"] = {
                "branch": branch_line.group(1) if branch_line else path.stem.replace("--", "/"),
                "pr": pr,
                "owner": owner_line.group(1) if owner_line else "self",
            }
    return out


def open_prs(root: Path) -> dict[str, int]:
    """{"T30": 85}: tasks on a file with a done open-pr step and no done merge-pr step."""
    out: dict[str, int] = {}
    for _path, text in progress_files(root):
        blocks = re.split(r"(?m)^- Step:", text)[1:]
        done = [block.split(None, 1)[0].lower() for block in blocks
                if block.split() and re.search(r"Result:\s*(done|merged)\b", block, re.I)]
        if "open-pr" not in done or "merge-pr" in done:
            continue
        pr = file_pr(text)
        if not pr:
            continue
        head = text.split("\n- Step:", 1)[0]
        tasks_line = re.search(r"^Tasks:\s*(.*)$", head, re.M)
        ids = {f"T{int(n)}" for n in re.findall(r"\bT(\d+)\b", tasks_line.group(1))} if tasks_line else set()
        ids |= set(progress_tasks(text)["all"])
        for task in ids:
            out[task] = pr
    return out


def merged_walk_tasks(root: Path, states: dict[str, dict]) -> set[str]:
    """Tasks named by a build-progress file that has a merge-pr result."""
    out: set[str] = set()
    for path, text in progress_files(root):
        head = text.split("\n- Step:", 1)[0]
        match = re.search(r"^Branch:\s*(\S+)", head, re.M)
        key = match.group(1) if match else path.stem.replace("--", "/")
        if not (states.get(key) or {}).get("merged"):
            continue
        line = re.search(r"^Tasks:\s*(.*)$", head, re.M)
        if line:
            out |= {f"T{int(n)}" for n in re.findall(r"\bT(\d+)\b", line.group(1))}
        out |= set(progress_tasks(text)["all"])
    return out


def progress_header(root: Path, branch: str | None) -> dict:
    """Owner, PR, and listed tasks from `build-progress/<branch>.md`."""
    empty = {"exists": False, "owner": None, "pr": None, "listed": []}
    if not branch:
        return empty
    path = root / "build-progress" / f"{branch.replace('/', '--')}.md"
    if not path.is_file():
        return empty
    text = path.read_text(encoding="utf-8", errors="replace")
    head = text.split("\n- Step:", 1)[0]
    owner = re.search(r"^Owner:\s*(.*)$", head, re.M)
    prs = _PROGRESS_PR.findall(text)
    return {
        "exists": True,
        "owner": ((owner.group(1).strip() if owner else None) or "self").lower(),
        "pr": int(prs[-1]) if prs else None,
        "listed": progress_tasks(text)["listed"],
    }


# ---------------------------------------------------------------- walk-progress.md

_STEPS = (
    "playbook", "review-architecture", "tighten-spec", "resolve-open-questions",
    "plan-from-spec", "review-and-tighten-plan", "tasks-ready-to-build",
)
_EXTRAS = ("review-security", "research", "model-data", "show-or-ask-open-questions", "suggest-tests-for-code", "design-ui")
_RESULTS = ("done", "nothing-to-do", "skipped", "applied", "reapplied", "ready", "ready-partial", "not-ready")
_COVERS = {
    "playbook": ("playbook",),
    "review-architecture": ("spec",),
    "tighten-spec": ("spec",),
    "resolve-open-questions": ("spec",),
    "plan-from-spec": ("spec", "plan", "tasks"),
    "review-and-tighten-plan": ("spec", "plan", "tasks"),
    "tasks-ready-to-build": ("spec", "plan", "tasks", "verify"),
    **{extra: ("spec", "plan", "tasks") for extra in _EXTRAS},
}
_LABEL = {"spec": "Spec version", "plan": "Plan version", "tasks": "Tasks version", "verify": "Verify version"}
_JUMP_HEADS = ("- Jump-back: ", "- Open point: ", "- Patched: ")
_JUMP_RESULTS = ("jumped", "open-point", "already-fixed", "patched")
_JUMP_OPEN = ("../crav1-tighten-spec/SKILL.md", "../crav1-add-to-spec/SKILL.md")
_FINDING_ID = re.compile(r"^P[1-9][0-9]*$")
_HEX12 = re.compile(r"^[0-9a-fA-F]{12}$")
_SECTION_VALUE = re.compile(r"^(?:none|[a-z0-9-]+@[0-9a-f]{12}(?: [a-z0-9-]+@[0-9a-f]{12})*)$")
_QUESTION_ID_VALUE = re.compile(
    r"^(?:none|[A-Za-z0-9._-]+@[0-9a-f]{12}(?:=a)?(?: [A-Za-z0-9._-]+@[0-9a-f]{12}(?:=a)?)*)$"
)
_BRANCH_RUN = re.compile(
    r"^- Branch run: (?P<branch>\S+): (?P<state>.+?) \((?P<when>\d{4}-\d{2}-\d{2}T[^)\s]+)\)\. "
    r"Log: (?P<log>build-progress/\S+\.md)$"
)
_ACK = re.compile(r"^Acknowledged stamp: (\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}[+-]\d{2}:\d{2}) \(([^)]+)\)$")


class WalkProgressError(EngineError):
    """walk-progress.md has a line its format does not allow. 1.x refuses the same file."""


def _bad(message: str) -> None:
    raise WalkProgressError(f"Refused: walk-progress.md cannot be read, so the ready check stops: {message}")


def parse_walk_progress(text: str) -> dict:
    """Steps recorded in walk-progress.md, with the line checks 1.x makes.

    Only `resolve-open-questions` and its kept question keys feed the ready
    check. The other lines are checked so a file 1.x refuses is refused here.
    """
    steps: dict[str, dict] = {}
    jumps: list[dict] = []
    current: dict | None = None
    kind = None
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or line == "Walk: tighten-and-plan-ready-to-build":
            continue
        if line.startswith("- Branch run: "):
            if not _BRANCH_RUN.fullmatch(line):
                _bad(f"branch run line is not branch: state (time). Log: file: {line}")
            current, kind = None, None
            continue
        if line.startswith("Slice: "):
            continue
        if line.startswith("Acknowledged stamp: "):
            match = _ACK.fullmatch(line)
            if not match:
                _bad(f"ack line is not a shared stamp: {line}")
            names = [part.strip() for part in match.group(2).split(",") if part.strip()]
            if len(names) < 2 or any(name not in _COVERS for name in names):
                _bad(f"ack line needs the steps that share the stamp: {line}")
            continue
        if line.startswith(_JUMP_HEADS):
            label, _, fid = line.partition(": ")
            if not _FINDING_ID.fullmatch(fid):
                _bad(f"jump id is not a P#: {line}")
            current = {"kind": {"- Jump-back": "jump-back", "- Patched": "patched"}.get(label, "open-point"), "id": fid}
            jumps.append(current)
            kind = "jump"
            continue
        if line.startswith("- Step: ") or line.startswith("- Extra: "):
            extra = line.startswith("- Extra: ")
            step = line[len("- Extra: "):] if extra else line[len("- Step: "):]
            if step not in (_EXTRAS if extra else _STEPS):
                _bad(f"unknown {'extra' if extra else 'step'} {step}")
            current = {"step": step}
            steps[step] = current
            kind = "step"
            continue
        if current is None:
            _bad(f"line outside a step: {line}")
        key, _, value = line.partition(": ")
        if not value:
            _bad(f"line has no value: {line}")
        if kind == "jump":
            _jump_line(current, key, value, line)
            continue
        if key == "Done":
            current["when"] = value
        elif key == "Result":
            if value not in _RESULTS:
                _bad(f"unknown result {value}")
            current["result"] = value
        elif key == "Playbook":
            path, sep, _hashed = value.rpartition("@")
            if not sep or not path:
                _bad(f"playbook line is not path@hash: {line}")
            current["playbook"] = path
        elif key in _LABEL.values():
            current[next(name for name, label in _LABEL.items() if label == key)] = value
        elif key in ("Spec body", "Questions version", "Content stamp"):
            if key == "Content stamp" and value != "normalized":
                _bad(f"unknown content stamp: {line}")
        elif key == "Kept questions":
            current["kept_questions"] = value
        elif key == "Section stamps":
            if not _SECTION_VALUE.fullmatch(value):
                _bad(f"section stamps are not slug@hash: {line}")
        elif key == "Question ids":
            if not _QUESTION_ID_VALUE.fullmatch(value):
                _bad(f"question ids are not id@hash: {line}")
        elif key == "Question":
            parts = value.split(" ", 2)
            if len(parts) < 3 or not _HEX12.fullmatch(parts[0]) or not _HEX12.fullmatch(parts[1]):
                _bad(f"question line is not two keys and text: {line}")
            current.setdefault("question_rows", []).append({"key": parts[0], "stable": parts[1], "text": parts[2]})
        else:
            _bad(f"unknown line: {line}")
    for step, body in steps.items():
        for need in ("when", "result"):
            if need not in body:
                _bad(f"step {step} has no {need}")
        for token in _COVERS[step]:
            if token not in body:
                _bad(f"step {step} has no {'playbook line' if token == 'playbook' else _LABEL[token]}")
    for jump in jumps:
        for need in ("when", "finding", "result", "continue", "key"):
            if need not in jump:
                _bad(f"{jump['kind']} {jump['id']} has no {need}")
        if jump["kind"] == "jump-back":
            if jump["result"] != "jumped":
                _bad(f"jump-back {jump['id']} result is not jumped")
            if jump.get("open") not in _JUMP_OPEN:
                _bad(f"jump-back {jump['id']} does not name {_JUMP_OPEN[0]} or {_JUMP_OPEN[1]}")
        elif jump["kind"] == "patched":
            if jump["result"] != "patched":
                _bad(f"patched {jump['id']} result is not patched")
        elif jump["result"] not in ("open-point", "already-fixed"):
            _bad(f"open point {jump['id']} result is not open-point")
    return {"steps": steps}


def _jump_line(current: dict, key: str, value: str, line: str) -> None:
    if key == "Result":
        if value not in _JUMP_RESULTS:
            _bad(f"unknown jump result {value}")
        current["result"] = value
        return
    fields = {"Done": "when", "Finding": "finding", "Open": "open", "Continue": "continue", "Key": "key", "Topic": "topic"}
    if key in fields:
        current[fields[key]] = value
        return
    if key == "Alias":
        parts = value.split()
        if not parts or any(not _HEX12.fullmatch(part) for part in parts):
            _bad(f"alias is not 12 hex: {line}")
        return
    _bad(f"unknown line: {line}")


def kept_keys(step: dict | None) -> set[str]:
    """Question keys the resolve-open-questions record keeps waiting."""
    body = step or {}
    keys = {part for part in str(body.get("kept_questions") or "").split() if part and part != "none"}
    for row in body.get("question_rows") or []:
        keys.update(value for value in (row.get("key"), row.get("stable")) if value)
    return keys
