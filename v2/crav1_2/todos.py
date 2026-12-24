"""Team and personal todos with reminders.

Since 2.0.0-alpha.26 todos are script-owned JSONL in the project folder:
team todos in ``todos.jsonl`` (committed) and personal todos in
``todos.local.jsonl`` (the project folder's .gitignore lists it). An
auto-captured todo is personal unless the person picks the team list.

Both files are append-only. Each line is one JSON object, one change (add,
close, reopen, remind, move), with the same record fields the Markdown mark
carried up to alpha.25. The newest line for a todo wins. A line is written
with one append, so parallel sessions never overwrite each other, and
``todos.jsonl merge=union`` in the project folder's .gitattributes keeps both
sides of a git merge.

The Markdown files of earlier versions (``.crav1/todos.md`` and
``.crav1/todos.local.md``) are not read. ``todo convert`` previews them once;
``todo convert yes`` writes their lines as JSONL, folds both forms, and only
when they are identical keeps the JSONL and removes the Markdown. It never
commits.

A todo is not a task. When one names a spec and reads like work, the list
offers to move it into the spec or the plan; the move names the 1.x command
and does not run it.

A todo closes by itself when its task is ticked in tasks.md, its pull
request is merged (a merge commit ``Merge pull request #N``), or its
approval item has an ``Approved:`` line. That close is read from the
project each time, so a read-only run shows it without writing; the next
todo write records it as a close line.

The kit cannot fire on its own. Reminders show at session start (``todo
reminders``) and under every engine ending.

The team file never holds a person's or a customer's name: an e-mail
address, an @handle, or a name the project already knows (SoT speakers, git
authors, the git user) is refused there, and the reply says to keep it
personal or say it without the name.
"""

from __future__ import annotations

import json
import re
import secrets
import subprocess
from datetime import date
from pathlib import Path

from crav1_2 import words as wt  # the words table (2.0.0-alpha.27)
from crav1_2 import slice_parse as sp
from crav1_2.errors import EngineError
from crav1_2.intake import is_placeholder_name
from crav1_2.names import SKILL_PREFIX, SPECS_DIR
from crav1_2.paths import (
    ONE_X_TODOS,
    TODO_FILES,
    TODOS_PERSONAL,
    TODOS_TEAM,
    guarded_todo_append,
    guarded_todo_retire,
)
from crav1_2.refs import code_of, ref, short, task_names
from crav1_2.schema import SPEC_SLUG, now_iso, parse_at

TEAM = TODOS_TEAM
PERSONAL = TODOS_PERSONAL
SCOPES = {"team": TEAM, "personal": PERSONAL}
# The Markdown todo files of earlier versions, read only by `todo convert` (2.0.0-alpha.26).
MARKDOWN = ONE_X_TODOS
SUBCOMMANDS = ("add", "list", "reminders", "close", "reopen", "remind", "move", "pickup", "sweep", "convert")
TODO_STDIN = frozenset({"add", "close", "pickup"})
_WORDS = "Words: add, list, reminders, close, reopen, remind, move, pickup, sweep, convert."
_ID = re.compile(r"^td-[a-z0-9]{6}$")
_DATA = re.compile(r"<!-- crav1-todo (\{.*\}) -->\s*$")
_ALPHABET = "abcdefghijkmnpqrstuvwxyz23456789"
_WORK = re.compile(
    r"^(?:add|build|implement|fix|change|write|remove|support|create|update|migrate|refactor|rename|split)\b",
    re.IGNORECASE,
)
_EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
_HANDLE = re.compile(r"(?<![\w.])@[A-Za-z][\w.-]*")
# First names that are also ordinary words. A team todo such as "Mark the
# release" is not refused because an author is called Mark.
_COMMON_FIRST = frozenset({
    "april", "art", "bill", "build", "case", "chase", "dean", "faith", "frank", "grace", "grant",
    "hope", "joy", "june", "mark", "max", "may", "page", "ray", "release", "rich", "rose", "sky",
    "summer", "test", "will", "github", "dependabot", "renovate",
})
# The 1.x Approved line: person, source date, source, "quote" (accepted by recorder date).
_APPROVED = re.compile(
    r'^Approved:\s*(.*?),\s*\d{4}-\d{2}-\d{2},\s*.+?,\s*"[^"]*"\s*\(accepted by .+? \d{4}-\d{2}-\d{2}\)\s*$'
)
_REMINDER_CAP = 3
_FIELDS = {"text", "remind", "spec", "task", "pr", "approval", "at", "today", "why", "todos", "todo"}


# Reading ------------------------------------------------------------------


def read_records(repo: Path) -> list[dict]:
    """Every change line of the two JSONL files, team first, each with its scope and its place in the read."""
    records: list[dict] = []
    for scope, rel in SCOPES.items():
        records += parse_jsonl(_read(repo / rel) or "", scope, len(records))
    return records


def parse_jsonl(text: str, scope: str, start: int = 0) -> list[dict]:
    """The change records of one JSONL text. A line that is not a valid record is skipped, as before."""
    records = []
    for line in text.splitlines():
        if not line.strip():
            continue
        try:
            data = json.loads(line)
        except ValueError:
            continue
        if not _record_ok(data):
            continue
        records.append({**data, "scope": scope, "_order": start + len(records) + 1})
    return records


def read_markdown_records(repo: Path, markdown: tuple[str, str] | None = None) -> list[dict]:
    """The change records of the Markdown todo files of earlier versions (read by `todo convert` only)."""
    records: list[dict] = []
    markdown = markdown or MARKDOWN
    for scope, rel in (("team", markdown[0]), ("personal", markdown[1])):
        for line in (_read(repo / rel) or "").splitlines():
            match = _DATA.search(line)
            if not match:
                continue
            try:
                data = json.loads(match.group(1))
            except ValueError:
                continue
            if _record_ok(data):
                records.append({**data, "scope": scope, "_order": len(records) + 1})
    return records


def _record_ok(data: object) -> bool:
    """A line a teammate wrote by hand, or an older engine, is skipped when a field has the wrong type."""
    if not isinstance(data, dict) or not isinstance(data.get("id"), str) or not _ID.fullmatch(data["id"]):
        return False
    if data.get("op") not in {"add", "close", "reopen", "remind", "move"}:
        return False
    try:
        parse_at(str(data.get("at")))
    except EngineError:
        return False
    for key in ("text", "why", "approval", "to"):
        if data.get(key) is not None and not isinstance(data[key], str):
            return False
    if data.get("op") == "add" and not (isinstance(data.get("text"), str) and data["text"].strip()):
        return False
    if data.get("remind") is not None:
        try:
            date.fromisoformat(str(data["remind"]) if isinstance(data["remind"], str) else "")
        except ValueError:
            return False
    if data.get("spec") is not None and not (isinstance(data["spec"], str) and SPEC_SLUG.fullmatch(data["spec"])):
        return False
    if data.get("task") is not None and not (isinstance(data["task"], str) and re.fullmatch(r"T\d+", data["task"])):
        return False
    pr = data.get("pr")
    if pr is not None and (isinstance(pr, bool) or not isinstance(pr, int) or pr < 1):
        return False
    return True


def fold(records: list[dict]) -> dict[str, dict]:
    """Adds first, then every other change in time order.

    A close stamped before its add (clock skew between teammates) still
    counts, because it is applied after all adds.
    """
    todos: dict[str, dict] = {}

    def key(row: dict):
        stamp = parse_at(str(row.get("at"))).timestamp()
        return (0 if row.get("op") == "add" else 1, stamp, row["_order"])

    for row in sorted(records, key=key):
        ident = row["id"]
        op = row.get("op")
        if op == "add":
            if ident in todos:
                continue
            todos[ident] = {
                "id": ident,
                "scope": row["scope"],
                "text": str(row.get("text") or ""),
                "status": "open",
                "remind": row.get("remind"),
                "spec": row.get("spec"),
                "task": row.get("task"),
                "pr": row.get("pr"),
                "approval": row.get("approval"),
                "auto": bool(row.get("auto")),
                "added": str(row.get("at") or "")[:10],
                "why": None,
                "to": None,
            }
            continue
        todo = todos.get(ident)
        if todo is None:
            continue
        if op == "close":
            todo["status"] = "closed"
            todo["why"] = row.get("why")
        elif op == "reopen":
            todo["status"] = "open"
            todo["why"] = None
        elif op == "remind":
            todo["remind"] = row.get("remind")
        elif op == "move":
            todo["status"] = "moved"
            todo["to"] = row.get("to")
            if row.get("spec"):
                todo["spec"] = row.get("spec")
    return todos


def load(repo: Path) -> dict[str, dict]:
    todos = fold(read_records(repo))
    for todo in todos.values():
        if todo["status"] == "open":
            reason = done_reason(repo, todo)
            if reason:
                todo["status"] = "done"
                todo["why"] = reason
    return todos


# Auto-close ----------------------------------------------------------------


def done_reason(repo: Path, todo: dict) -> str | None:
    """Why the todo is done, read from the project. None while it is still open."""
    spec = todo.get("spec")
    task = todo.get("task")
    if task and spec:
        tasks = _read(repo / SPECS_DIR / spec / "tasks.md")
        if tasks and any(row.id == task and row.ticked for row in sp.task_rows(tasks)):
            return f"task {short(task_names(tasks).get(task), task)} is ticked"
    if todo.get("pr"):
        if _pr_merged(repo, int(todo["pr"])):
            return f"pull request #{todo['pr']} is merged"
    approval = todo.get("approval")
    if approval and spec:
        spec_text = _read(repo / SPECS_DIR / spec / "spec.md")
        item = _approval_item(spec_text or "", approval)
        if item and item["approved"]:
            return f"approval {short(item['name'], item['code']) if item['code'] else item['name']} is recorded"
    return None


def _read(path: Path) -> str | None:
    if not path.is_file():
        return None
    try:
        return path.read_text(encoding="utf-8")
    except (OSError, UnicodeError):
        return None


def _pr_merged(repo: Path, number: int) -> bool:
    try:
        proc = subprocess.run(
            ["git", "-C", str(repo), "log", "--merges", "--format=%s", "-n", "2000"],
            capture_output=True, text=True, timeout=20,
        )
    except (OSError, subprocess.SubprocessError):
        return False
    if proc.returncode != 0:
        return False
    return re.search(rf"(?m)^Merge pull request #{number}\b", proc.stdout) is not None


def _approval_item(spec_text: str, wanted: str) -> dict | None:
    """The ``## Approval needed`` item that matches a code (C2) or its first words.

    It counts as approved when an ``Approved:`` line sits below its last
    ``Cleared:`` line, as the 1.x record-approval skill writes it.
    """
    code = code_of(wanted)
    words = re.sub(r"\s+", " ", re.sub(rf"\s*\({re.escape(code)}\)\s*$", "", wanted) if code else wanted).strip().casefold()
    inside = False
    items: list[dict] = []
    current = None
    for line in spec_text.splitlines():
        if line.startswith("## "):
            inside = line.strip().lower() == "## approval needed"
            current = None
            continue
        if not inside:
            continue
        if line.startswith("- ") and not line.startswith("  "):
            body = line[2:].strip()
            match = re.search(r"\(([A-Z]{1,2}\d+)\)", body)
            current = {
                "name": re.sub(r"\s*\([A-Z]{1,2}\d+\)", "", body).strip(),
                "code": match.group(1) if match else None,
                "person": None,
                "approved_by": [],
            }
            items.append(current)
            continue
        # Marks are the "  - " lines under an item, as in the 1.x approval script.
        if current is None or not line.startswith("  - "):
            continue
        mark = line[4:].strip()
        if mark.lower().startswith("person:"):
            current["person"] = mark.split(":", 1)[1].strip()
        elif mark.startswith("Cleared:"):
            current["approved_by"] = []
        elif mark.startswith("Approved:"):
            parsed = _APPROVED.match(mark)
            if parsed:
                current["approved_by"].append(parsed.group(1).strip())
    for item in items:
        who = (item["person"] or "").casefold()
        found = item["approved_by"]
        item["approved"] = any(name.casefold() == who for name in found) if who else len(found) == 1
    for item in items:
        if code and item["code"] == code:
            return item
        if words and item["name"].casefold().startswith(words):
            return item
    return None


# Names ---------------------------------------------------------------------


def known_names(repo: Path) -> list[str]:
    """People names the project already holds. Placeholders such as person A are left out."""
    found: list[str] = []
    try:
        from crav1_2.fold import fold_events
        from crav1_2.repo import read_events

        state = fold_events(read_events(repo))
    except EngineError:
        state = {"notes": {}}
    for note in (state.get("notes") or {}).values():
        found.append(str(note.get("added_by") or ""))
        for passage in note.get("passage_list") or []:
            found.append(str(passage.get("who") or ""))
    for args in (["config", "user.name"], ["log", "--format=%an%n%cn", "-n", "500"]):
        try:
            proc = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, timeout=20)
        except (OSError, subprocess.SubprocessError):
            continue
        if proc.returncode == 0:
            found.extend(proc.stdout.splitlines())
    names = []
    for name in found:
        name = re.sub(r"\s+", " ", name).strip()
        if len(name) < 3 or is_placeholder_name(name) or name.lower() in {"engine", "user", "assistant"}:
            continue
        if name.startswith(SKILL_PREFIX) or "[bot]" in name or re.search(r"\b(?:bot|actions?)\b", name, re.IGNORECASE):
            continue
        if name not in names:
            names.append(name)
    return names


def name_problem(repo: Path, text: str) -> str | None:
    """The name a team todo must not carry, or None."""
    email = _EMAIL.search(text)
    if email:
        return email.group(0)
    handle = _HANDLE.search(text)
    if handle:
        return handle.group(0)
    for name in known_names(repo):
        if re.search(rf"(?<!\w){re.escape(name)}(?!\w)", text, re.IGNORECASE):
            return name
        first = name.split(" ")[0]
        if " " in name and len(first) >= 3 and first[:1].isupper() and first.isalpha() and first.casefold() not in _COMMON_FIRST:
            if re.search(rf"(?<!\w){re.escape(first)}(?!\w)", text):
                return first
    return None


# Writing -------------------------------------------------------------------


def _dump(data: dict) -> str:
    """One JSONL line body: sorted keys, no spaces, UTF-8 as it is."""
    return json.dumps(data, ensure_ascii=False, separators=(",", ":"), sort_keys=True)


def jsonl_line(record: dict) -> str:
    """The stored line of one change record: its fields without the reader's scope and order."""
    return _dump({key: value for key, value in record.items() if key not in ("scope", "_order")}) + "\n"


def _append(repo: Path, todo: dict, op: str, data: dict, at: str) -> None:
    scope = todo["scope"]
    record = {"id": todo["id"], "op": op, "at": at}
    record.update({key: value for key, value in data.items() if value not in (None, "", [])})
    line = jsonl_line(record)
    if "\n" in line[:-1]:
        raise EngineError("Refused: a todo must be one line.")
    _ensure_rules(repo)
    guarded_todo_append(repo, SCOPES[scope], line.encode("utf-8"))


def _ensure_rules(repo: Path) -> None:
    """The project folder keeps the personal file out of git and merges the team file by union (2.0.0-alpha.26)."""
    from crav1_2 import snapshot  # noqa: PLC0415
    from crav1_2.paths import EVENT_ATTRIBUTES, GITATTRIBUTES, guarded_write, has_union_line, union_line_added  # noqa: PLC0415

    snapshot.ensure_ignore(repo)
    old = repo / EVENT_ATTRIBUTES
    if not old.is_file():
        guarded_write(repo, EVENT_ATTRIBUTES, GITATTRIBUTES)
    elif not has_union_line(old.read_bytes()):
        guarded_write(repo, EVENT_ATTRIBUTES, union_line_added(old.read_bytes()))


def _new_id(taken: set[str]) -> str:
    while True:
        ident = "td-" + "".join(secrets.choice(_ALPHABET) for _ in range(6))
        if ident not in taken:
            return ident


def _line_text(value: object, what: str, limit: int = 240) -> str:
    if not isinstance(value, str):
        raise EngineError(f"Refused: {what} must be text on one line.")
    text = re.sub(r"[ \t]+", " ", value).strip()
    # splitlines also breaks on U+2028, U+0085, and form feeds, which would split a todo line.
    if not text or text.splitlines() != [text]:
        raise EngineError(f"Refused: {what} must be text on one line.")
    if len(text) > limit:
        raise EngineError(f"Refused: {what} is longer than {limit} characters.")
    if "<!--" in text or "-->" in text:
        raise EngineError(f"Refused: {what} cannot hold an HTML comment.")
    return text


def _date(value: object, what: str) -> str:
    try:
        return date.fromisoformat(str(value)).isoformat()
    except ValueError as exc:
        raise EngineError(f"Refused: {what} is a date such as 2026-12-01.") from exc


def _fields(repo: Path, raw: dict, scope: str) -> dict:
    text = _line_text(raw.get("text"), "the todo")
    if scope == "team":
        problem = name_problem(repo, text)
        if problem:
            raise EngineError(
                f"Refused: the team list is committed and cannot name a person or a customer ({problem}). "
                "Say it without the name, or keep it personal."
            )
    out = {"text": text}
    if raw.get("remind") not in (None, ""):
        out["remind"] = _date(raw["remind"], "remind")
    spec = raw.get("spec")
    if spec not in (None, ""):
        if not isinstance(spec, str) or not SPEC_SLUG.fullmatch(spec):
            raise EngineError("Refused: spec is a spec slug.")
        out["spec"] = spec
    task = raw.get("task")
    if task in (None, ""):
        found = code_of(text)
        task = found if found and re.fullmatch(r"T\d+", found) else None
        if task is None:
            match = re.search(r"\((T\d+)\)", text)
            task = match.group(1) if match else None
    else:
        task = code_of(task)
        if not task or not re.fullmatch(r"T\d+", task):
            raise EngineError("Refused: task is a task id such as T3.")
    if task:
        out["task"] = task
        if "spec" not in out:
            only = _only_spec(repo)
            if only:
                out["spec"] = only
    pr = raw.get("pr")
    if pr in (None, ""):
        # The todo's own text is its record; one field value (shared parser).
        named = sp.named_prs(text)
        pr = named[0] if named else None
    elif isinstance(pr, bool) or not re.fullmatch(r"#?\d+", str(pr)):
        raise EngineError("Refused: pr is a pull request number.")
    if pr is not None:
        out["pr"] = int(str(pr).lstrip("#"))
    approval = raw.get("approval")
    if approval not in (None, ""):
        out["approval"] = _line_text(approval, "approval", 120)
        if scope == "team" and name_problem(repo, out["approval"]):
            raise EngineError("Refused: the team list cannot name a person or a customer. Keep it personal.")
    return out


def _only_spec(repo: Path) -> str | None:
    root = repo / SPECS_DIR
    if not root.is_dir():
        return None
    slugs = [path.parent.name for path in root.glob("*/spec.md") if SPEC_SLUG.fullmatch(path.parent.name)]
    return slugs[0] if len(slugs) == 1 else None


def add_todo(repo: Path, raw: dict, *, scope: str = "personal", auto: bool = False, at: str | None = None) -> dict:
    if scope not in SCOPES:
        raise EngineError("Refused: a todo is team or personal.")
    fields = _fields(repo, raw, scope)
    todos = fold(read_records(repo))
    for todo in todos.values():
        if todo["status"] == "open" and todo["text"].casefold() == fields["text"].casefold():
            return dict(todo, existed=True)
    todo = {"id": _new_id(set(todos)), "scope": scope, **fields}
    data = dict(fields)
    if auto:
        data["auto"] = True
    _append(repo, todo, "add", data, at or now_iso())
    return dict(todo, status="open", existed=False)


# Showing -------------------------------------------------------------------


def _today(payload: dict) -> date:
    if payload.get("today"):
        return date.fromisoformat(_date(payload["today"], "today"))
    return date.today()


def due(todos: dict[str, dict], today: date) -> list[dict]:
    rows = []
    for todo in todos.values():
        if todo["status"] != "open" or not todo.get("remind"):
            continue
        try:
            when = date.fromisoformat(todo["remind"])
        except ValueError:
            continue
        if when <= today:
            rows.append(todo)
    rows.sort(key=lambda todo: (todo["remind"], todo["text"].casefold()))
    return rows


def looks_like_work(todo: dict) -> bool:
    return bool(todo.get("spec")) and _WORK.match(todo["text"]) is not None


def reminder_lines(todos: dict[str, dict], today: date) -> list[str]:
    rows = due(todos, today)
    if not rows:
        return []
    lines = ["Reminders:"]
    for todo in rows[:_REMINDER_CAP]:
        when = date.fromisoformat(todo["remind"])
        late = (today - when).days
        note = "due today" if late == 0 else f"due {todo['remind']}, {late} days ago" if late > 1 else f"due {todo['remind']}, 1 day ago"
        lines.append(f"- {short(todo['text'], todo['id'], 10)} · {note} · {todo['scope']}")
    if len(rows) > _REMINDER_CAP:
        lines.append(f"- {len(rows) - _REMINDER_CAP} more: `{wt.command('misc', 'list-todos')}`")
    return lines


def list_text(repo: Path, todos: dict[str, dict], scope: str | None, today: date) -> str:
    lines = []
    for name in ("team", "personal"):
        if scope and name != scope:
            continue
        rows = [todo for todo in todos.values() if todo["scope"] == name]
        open_rows = [todo for todo in rows if todo["status"] == "open"]
        done_rows = [todo for todo in rows if todo["status"] == "done"]
        lines.append(f"{name.capitalize()} todos ({'committed' if name == 'team' else 'only you'}):")
        if not open_rows and not done_rows:
            lines.append("- (none)")
        for todo in sorted(open_rows, key=lambda row: (row.get("remind") or "9999", row["text"].casefold())):
            bits = [f"- {ref(todo['text'], todo['id'])}"]
            if todo.get("remind"):
                bits.append(f"remind {todo['remind']}")
            if todo.get("spec"):
                bits.append(f"spec {todo['spec']}")
            lines.append(" · ".join(bits))
            if looks_like_work(todo):
                lines.append(f"  This reads like real work. Make it spec or plan work: `{wt.command('misc', 'move-todo', todo['id'])}`")
        for todo in done_rows:
            lines.append(f"- {ref(todo['text'], todo['id'])} · done: {todo['why']}")
    reminders = reminder_lines(todos, today)
    if reminders:
        lines.append("")
        lines.extend(reminders)
    return "\n".join(lines) + "\n"


# Endings -------------------------------------------------------------------


def attach(repo: Path, payload: dict, candidates: list[dict] | None = None, *, today: date | None = None) -> dict:
    """Add reminders and one batched pickup question under an engine ending. Writes nothing."""
    ending = payload.get("ending")
    if not isinstance(ending, str) or not ending.strip():
        return payload
    todos = load(repo)
    parts = [ending.rstrip("\n")]
    reminders = reminder_lines(todos, today or date.today())
    if reminders:
        parts.append("\n".join(reminders))
    pickup = pickup_offer(todos, candidates or [])
    if pickup:
        parts.append(pickup["card_text"].rstrip("\n"))
        payload["todo_pickup"] = {"card": pickup["card"], "todos": pickup["todos"]}
    payload["ending"] = "\n\n".join(parts) + "\n"
    return payload


def pickup_offer(todos: dict[str, dict], candidates: list[dict]) -> dict | None:
    known = {todo["text"].casefold() for todo in todos.values() if todo["status"] == "open"}
    rows = []
    for row in candidates:
        text = re.sub(r"\s+", " ", str(row.get("text") or "")).strip()
        if not text or "<!--" in text or text.casefold() in known:
            continue
        if len(text) > 240:
            text = text[:239].rstrip() + "…"
        known.add(text.casefold())
        entry = {"text": text}
        if row.get("spec"):
            entry["spec"] = row["spec"]
        rows.append(entry)
    if not rows:
        return None
    count = len(rows)
    noun = "todo" if count == 1 else "todos"
    card = {
        "question": f"Add {count} {noun} from this run to your personal list?",
        "options": [
            {"word": "add-all", "impact": "Add every listed todo to your personal list, which only you see.", "undo": f"Close one with {wt.command('misc', 'close-todo')}."},
            {"word": "add-team", "impact": "Add them to the team list, which is committed. A person's or customer's name is refused.", "undo": f"Close one with {wt.command('misc', 'close-todo')}."},
            {"word": "pick-some", "impact": "Add only the numbered todos to your personal list.", "undo": "Run the pickup again for one you left out."},
            {"word": "skip", "impact": "Add nothing.", "undo": f"Add one later with {wt.command('misc', 'add-todo')}."},
        ],
        "recommended": "add-all",
        "why": "an auto-captured todo is personal until you choose the team list",
    }
    lines = [f"Card: {card['question']}"]
    for number, row in enumerate(rows, 1):
        lines.append(f"{number}. {row['text']}")
    for option in card["options"]:
        label = " ".join(part.capitalize() for part in option["word"].split("-"))
        if option["word"] == card["recommended"]:
            lines.append(f"- **{label} (Recommended)** (`{option['word']}`): {option['impact']} Undo: {option['undo']} Why: {card['why']}.")
        elif option["word"] == "pick-some":
            lines.append(f"- **{label}** (`{option['word']}`): {option['impact']} Type the numbers, e.g. 1 3. Undo: {option['undo']}")
        else:
            lines.append(f"- **{label}** (`{option['word']}`): {option['impact']} Undo: {option['undo']}")
    return {"card": card, "card_text": "\n".join(lines) + "\n", "todos": rows}


# Command -------------------------------------------------------------------


def todo_command(repo: Path, words: list[str], payload: dict | None) -> dict:
    payload = dict(payload or {})
    extra = set(payload) - _FIELDS
    if extra:
        raise EngineError(f"Refused: unknown field {sorted(extra)[0]}.")
    if not words or words[0] not in SUBCOMMANDS:
        raise EngineError(f"Refused: todo needs a word. {_WORDS}")
    sub, rest = words[0], words[1:]
    at = payload.get("at") or now_iso()
    if payload.get("at"):
        parse_at(at)
    today = _today(payload)
    if sub in {"reminders", "list"}:
        # A date word shows what is due on that day, for example `reminders 2026-12-02`.
        dated = [word for word in rest if re.fullmatch(r"\d{4}-\d{2}-\d{2}", word)]
        if len(dated) > 1:
            raise EngineError("Refused: one date at most.")
        if dated:
            today = date.fromisoformat(_date(dated[0], "the date"))
            rest = [word for word in rest if word not in dated]
    if sub == "reminders":
        if rest:
            raise EngineError("Refused: reminders takes a date word at most.")
        todos = load(repo)
        lines = reminder_lines(todos, today)
        return {"wrote": False, "text": "\n".join(lines) + "\n" if lines else "", "due": [row["id"] for row in due(todos, today)]}
    if sub == "list":
        scope = _scope_word(rest, default=None)
        todos = load(repo)
        return {"wrote": False, "text": list_text(repo, todos, scope, today), "todos": _public(todos)}
    if sub == "sweep":
        if rest:
            raise EngineError("Refused: sweep takes no other words.")
        closed = _record_done(repo, at)
        shown = ", ".join(short(todo["text"], todo["id"]) for todo in closed)
        ending = _end(f"closed {shown}" if closed else None)
        return {"wrote": bool(closed), "closed": [todo["id"] for todo in closed], "ending": ending}
    if sub == "add":
        scope = _scope_word(rest, default="personal")
        _record_done(repo, at)
        todo = add_todo(repo, payload, scope=scope, at=at)
        place = "the team list" if scope == "team" else "your personal list"
        if todo["existed"]:
            return {"wrote": False, "todo": todo, "ending": f"Run next: nothing needed now. {ref(todo['text'], todo['id'])} is already open.\n"}
        return {"wrote": True, "todo": todo, "ending": _end(f"todo {ref(todo['text'], todo['id'])} in {place}")}
    if sub == "pickup":
        return _pickup(repo, rest, payload, at)
    if sub == "convert":
        if rest not in ([], ["yes"]):
            raise EngineError("Refused: convert takes yes at most.")
        return convert(repo, rest == ["yes"])
    todos = load(repo)
    ident, rest = _target(rest, todos)
    todo = todos[ident]
    if sub == "close":
        if rest:
            raise EngineError("Refused: close takes the todo only.")
        if todo["status"] in {"closed", "moved"}:
            raise EngineError(f"Refused: {ref(todo['text'], ident)} is already {todo['status']}.")
        why = _line_text(payload["why"], "why", 120) if payload.get("why") else (todo.get("why") or "done")
        _append(repo, todo, "close", {"why": why}, at)
        return {"wrote": True, "todo": _public({ident: todo})[0], "ending": _end(f"closed {ref(todo['text'], ident)}")}
    if sub == "reopen":
        if rest:
            raise EngineError("Refused: reopen takes the todo only.")
        _append(repo, todo, "reopen", {}, at)
        return {"wrote": True, "todo": _public({ident: todo})[0], "ending": _end(f"reopened {ref(todo['text'], ident)}")}
    if sub == "remind":
        if len(rest) != 1:
            raise EngineError("Refused: remind takes the todo and a date such as 2026-12-01.")
        when = _date(rest[0], "remind")
        _append(repo, todo, "remind", {"remind": when}, at)
        return {"wrote": True, "todo": _public({ident: todo})[0], "ending": _end(f"reminder for {ref(todo['text'], ident)} on {when}")}
    return _move(repo, todo, rest, at)


def _scope_word(rest: list[str], default: str | None) -> str | None:
    if not rest:
        return default
    if len(rest) == 1 and rest[0] in SCOPES:
        return rest[0]
    raise EngineError("Refused: the scope word is team or personal.")


def _target(rest: list[str], todos: dict[str, dict]) -> tuple[str, list[str]]:
    for index, word in enumerate(rest):
        if _ID.fullmatch(word):
            if word not in todos:
                raise EngineError(f"Refused: no todo has the code {word}. Run `{wt.command('misc', 'list-todos')}`.")
            return word, rest[:index] + rest[index + 1:]
    found = code_of(" ".join(rest))
    if found and found in todos:
        return found, []
    raise EngineError(f"Refused: name the todo by its code, for example td-ab12cd. Run `{wt.command('misc', 'list-todos')}`.")


def _record_done(repo: Path, at: str) -> list[dict]:
    closed = []
    for todo in load(repo).values():
        if todo["status"] == "done":
            _append(repo, todo, "close", {"why": todo["why"]}, at)
            closed.append(todo)
    return closed


def _pickup(repo: Path, rest: list[str], payload: dict, at: str) -> dict:
    word = rest[0] if rest else None
    if word not in {"add-all", "add-team", "pick-some", "skip"}:
        raise EngineError("Refused: pickup takes add-all, add-team, pick-some, or skip.")
    rows = payload.get("todos")
    if not isinstance(rows, list) or not rows or any(not isinstance(row, dict) for row in rows):
        raise EngineError("Refused: pickup reads the todos the card listed.")
    picks = rest[1:]
    if word == "skip":
        return {"wrote": False, "added": [], "ending": "Run next: nothing needed now.\n"}
    if word == "pick-some":
        if not picks or any(not re.fullmatch(r"\d+", pick) for pick in picks):
            raise EngineError("Refused: pick-some takes numbers, for example 1 3.")
        numbers = [int(pick) for pick in picks]
        for number in numbers:
            if number < 1 or number > len(rows):
                raise EngineError(f"Refused: {number} is not one of the todos.")
        rows = [rows[number - 1] for number in sorted(set(numbers))]
    elif picks:
        raise EngineError("Refused: a number needs pick-some.")
    scope = "team" if word == "add-team" else "personal"
    cleaned = []
    for row in rows:
        allowed = {key: row[key] for key in ("text", "spec", "remind") if key in row}
        cleaned.append(allowed)
        _fields(repo, allowed, scope)
    _record_done(repo, at)
    added = [add_todo(repo, row, scope=scope, auto=True, at=at) for row in cleaned]
    shown = ", ".join(short(todo["text"], todo["id"]) for todo in added)
    place = "the team list" if scope == "team" else "your personal list"
    return {
        "wrote": any(not todo["existed"] for todo in added),
        "added": [todo["id"] for todo in added],
        "ending": _end(f"todos {shown} in {place}"),
    }


def _move(repo: Path, todo: dict, rest: list[str], at: str) -> dict:
    ident = todo["id"]
    word = None
    slug = todo.get("spec")
    for item in rest:
        if item in {"to-spec", "to-plan", "keep-todo"}:
            word = item
        elif SPEC_SLUG.fullmatch(item):
            slug = item
        else:
            raise EngineError("Refused: move takes to-spec, to-plan, or keep-todo, and a spec slug.")
    shown = ref(todo["text"], ident)
    if todo["status"] != "open":
        raise EngineError(f"Refused: {shown} is {todo['status']}, not open.")
    if word is None:
        card = {
            "question": f"Make {shown} real work?",
            "options": [
                {"word": "to-spec", "impact": "Close the todo as moved and name the command that captures its text for the spec.", "undo": wt.command("misc", "reopen-todo", ident)},
                {"word": "to-plan", "impact": "Close the todo as moved and name the plan command for its spec.", "undo": wt.command("misc", "reopen-todo", ident)},
                {"word": "keep-todo", "impact": "Keep it as a todo and write nothing.", "undo": "Nothing to undo."},
            ],
            "recommended": None,
            "missing_fact": "Whether this is a product need (the spec) or only build work (the plan). The spec owner can say.",
        }
        lines = [f"Card: {card['question']}"]
        for option in card["options"]:
            label = " ".join(part.capitalize() for part in option["word"].split("-"))
            lines.append(f"- **{label}** (`{option['word']}`): {option['impact']} Undo: `{option['undo']}`")
        lines.append("Missing fact: " + card["missing_fact"])
        return {"wrote": False, "card": card, "card_text": "\n".join(lines) + "\n", "ending": None}
    if word == "keep-todo":
        return {"wrote": False, "card_text": "", "ending": "Run next: nothing needed now.\n"}
    if not slug:
        raise EngineError("Refused: name the spec slug the todo moves into.")
    if not (repo / SPECS_DIR / slug / "spec.md").is_file():
        raise EngineError(f"Refused: {SPECS_DIR}/{slug}/spec.md does not exist.")
    target = "spec" if word == "to-spec" else "plan"
    _append(repo, todo, "move", {"to": target, "spec": slug}, at)
    safe = todo["text"].replace('"', "'")
    if target == "spec":
        lead = f"Put it into the spec as new information: capture it as a fact, then link it with `{wt.one_x('crav1-add-to-spec', slug)}`:"
        command = f'`{wt.command("add-to-sot", "add-fact")} "{safe}"`'
    else:
        lead, command = "Plan it as work on that spec:", f"`{wt.one_x('crav1-plan-from-spec', slug)}`"
    ending = "\n".join(["Run next:", lead, command, "", f"Also recorded: {shown} moved to the {target} of {slug}."]) + "\n"
    return {"wrote": True, "card_text": "", "ending": ending}


def _end(recorded: str | None) -> str:
    lines = ["Run next: nothing needed now."]
    if recorded:
        lines.extend(["", f"Also recorded: {recorded}."])
    return "\n".join(lines) + "\n"


def _public(todos: dict[str, dict]) -> list[dict]:
    return [dict(todo) for todo in sorted(todos.values(), key=lambda row: row["id"])]


def todo_files() -> dict[str, str]:
    return dict(TODO_FILES)


# The one-time conversion (2.0.0-alpha.26, owner decision point 3) -------------------------------------------------


def _folded(records: list[dict]) -> dict[str, dict]:
    return fold([dict(row) for row in records])


def _differences(want: dict[str, dict], got: dict[str, dict]) -> list[str]:
    out = []
    for ident in sorted(set(want) | set(got)):
        if ident not in got:
            out.append(f"{ident} is missing from the JSONL")
        elif ident not in want:
            out.append(f"{ident} is only in the JSONL")
        elif want[ident] != got[ident]:
            keys = sorted(key for key in set(want[ident]) | set(got[ident]) if want[ident].get(key) != got[ident].get(key))
            out.append(f"{ident} differs in {', '.join(keys)}")
    return out


def convert(repo: Path, yes: bool, markdown: tuple[str, str] | None = None) -> dict:
    """``todo convert [yes]``: the Markdown todos of earlier versions become JSONL once.

    The preview counts the items in each Markdown file. With yes the JSONL lines are written to a temporary file
    outside the project and both forms are folded; only when they are identical are the full new JSONL files written
    to staged files beside the targets (2.0.0-alpha.48), read back and folded again, then moved into place with
    ``os.replace``, and the Markdown removed. A mismatch or a failed read-back changes nothing (no partial write)
    and says what differed. Nothing is committed. ``markdown`` (2.0.0-alpha.48) is the swap-over's: the same two files in the
    parked 1.x folder.
    """
    import tempfile  # noqa: PLC0415

    markdown = markdown or MARKDOWN
    present = [rel for rel in markdown if (repo / rel).is_file()]
    if not present:
        return {"wrote": False, "converted": 0, "text": "Nothing to convert: there are no Markdown todo files.\n",
                "ending": "Run next: nothing needed now.\n"}
    files = markdown
    markdown = read_markdown_records(repo, files)
    counts = {scope: len({row["id"] for row in markdown if row["scope"] == scope}) for scope in SCOPES}
    where = ", ".join(f"{counts[scope]} in {rel}" for scope, rel in zip(SCOPES, files))
    if not yes:
        return {"wrote": False, "converted": 0, "items": counts,
                "text": f"Would convert the Markdown todos ({where}) to {TEAM} and {PERSONAL}, check both read "
                        "the same, then remove the Markdown files. Nothing is committed. Wrote nothing.\n",
                "ending": "Run next:\nSay yes to do exactly this; the skill adds yes to the same words:\n"
                          "`todo convert`\n"}
    existing = read_records(repo)
    lines = {scope: "".join(jsonl_line(row) for row in markdown if row["scope"] == scope) for scope in SCOPES}
    # Both forms in the order the JSONL will be read: per file, the lines already there, then the converted ones.
    want = _folded([row for scope in SCOPES for row in existing + markdown if row["scope"] == scope])
    if not existing and _folded(markdown) != want:
        raise EngineError("Refused: the Markdown todos do not fold the same in file order; nothing changed.")
    with tempfile.TemporaryDirectory(prefix="crav1-todo-convert-") as scratch:
        staged = []
        for scope, rel in SCOPES.items():
            temp = Path(scratch) / Path(rel).name
            temp.write_text((_read(repo / rel) or "") + lines[scope], encoding="utf-8")
            staged += parse_jsonl(temp.read_text(encoding="utf-8"), scope, len(staged))
    problems = _differences(want, _folded(staged))
    if problems:
        raise EngineError("Refused: the JSONL would not read the same as the Markdown todos, so nothing changed: "
                          + "; ".join(problems[:10]) + ".")
    from crav1_2.paths import guarded_todo_replace, guarded_todo_stage  # noqa: PLC0415

    staged: dict[str, Path] = {}
    try:
        for scope, rel in SCOPES.items():
            if lines[scope]:
                old = _read(repo / rel) or ""
                staged[rel] = guarded_todo_stage(repo, rel, (old + lines[scope]).encode("utf-8"))
        back: list[dict] = []
        for scope, rel in SCOPES.items():
            text = staged[rel].read_text(encoding="utf-8") if rel in staged else (_read(repo / rel) or "")
            back += parse_jsonl(text, scope, len(back))
        problems = _differences(want, _folded(back))
        if problems:
            raise EngineError("Refused: the JSONL did not read back the same as the Markdown todos, so nothing was "
                              "written and the Markdown files stay: " + "; ".join(problems[:10]) + ".")
        if staged:
            _ensure_rules(repo)
        for rel, path in staged.items():
            guarded_todo_replace(repo, rel, path)
    finally:
        for path in staged.values():
            if path.exists():
                path.unlink()
    for rel in present:
        guarded_todo_retire(repo, rel)
    return {"wrote": [rel for scope, rel in SCOPES.items() if lines[scope]] + present, "converted": len(markdown),
            "items": counts,
            "text": f"Converted the Markdown todos ({where}) to JSONL and removed {', '.join(present)}. "
                    "Not committed.\n",
            "ending": "Run next: nothing needed now.\n"}
