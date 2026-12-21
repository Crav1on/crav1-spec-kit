"""Hand edits in generated views (2.0.0-alpha.12, events file Q7).

At the start of every engine command (once views are on), each generated
file is compared with the view of the log at the event its ``upto`` line
names. A difference there is a hand edit; a log that moved on since is not.

- Clear edits are recorded at once with ``by: hand``, each with a one-line
  notice and an undo command: a tick or untick on a task or todo line, and a
  new label on a line whose id still matches.
- Unclear edits go on one card: deleted lines, new lines without an id,
  moved or merged lines, and text that maps to nothing. The card records them
  (``hand-edits record``) or drops them (``hand-edits undo``). Until then the
  file is left as it is.

Undo is always a reverse event (``task.unticked`` for a tick, the earlier
label for a rename), never a rewrite of the log.

The gitignored views (claims, ready, build map) depend on the clock and are
rebuilt on every command; an edit there is not picked up, it is replaced.
"""

from __future__ import annotations

import re
from pathlib import Path

from crav1_2 import generated as gen
from crav1_2 import view_model as vm
from crav1_2.errors import EngineError
from crav1_2.ids import handle, kind_of
from crav1_2.paths import SPECS_DIR, view_rel
from crav1_2.spec_views import TASK_LINE, VERIFY_COLUMNS

BOX = re.compile(r"^- \[[ xX]\] ")
ID_COMMENT = re.compile(r"<!-- [a-z]+_[0-9A-HJKMNP-TV-Z]{26} -->")
EDITABLE = ("task", "todo")


def _items(body: str) -> tuple[list[dict], list[str], list[dict]]:
    """(item lines, other lines, odd lines) of a view body."""
    items, other, odd = [], [], []
    for line in body.replace("\r\n", "\n").split("\n"):
        if len(ID_COMMENT.findall(line)) > 1:
            odd.append({"kind": "merged", "line": line})
            continue
        match = TASK_LINE.match(line)
        if match:
            items.append({"id": match.group("id"), "checked": match.group("box") != " ", "rest": match.group("rest")})
            continue
        if BOX.match(line):
            odd.append({"kind": "new", "line": line, "checked": line[3] in "xX", "label": line[6:].strip()})
            continue
        other.append(line.rstrip())
    while other and not other[-1]:
        other.pop()
    return items, other, odd


def _split_label(rest: str, label: str) -> tuple[str, str] | None:
    at = rest.rfind(label)
    if at < 0 or not label:
        return None
    return rest[:at], rest[at + len(label):]


def compare(rel: str, base_body: str, file_body: str, base_state: dict) -> dict:
    """{"clear": [...], "unclear": [...]} for one file. Empty lists when the file is the base view."""
    if base_body.rstrip("\n") == file_body.rstrip("\n"):
        return {"clear": [], "unclear": []}
    base_items, base_other, _ = _items(base_body)
    file_items, file_other, odd = _items(file_body)
    clear: list[dict] = []
    unclear: list[dict] = list(odd)
    base_by_id = {row["id"]: row for row in base_items}
    seen: dict[str, int] = {}
    for row in file_items:
        seen[row["id"]] = seen.get(row["id"], 0) + 1
    for item, count in seen.items():
        if count > 1:
            unclear.append({"kind": "merged", "line": f"{handle(item)} shows {count} times"})
    for row in file_items:
        base = base_by_id.get(row["id"])
        if base is None:
            if seen[row["id"]] == 1:
                unclear.append({"kind": "text", "line": f"- {row['rest']}"})
            continue
        kind = kind_of(row["id"])
        if kind not in EDITABLE:
            if row != base:
                unclear.append({"kind": "text", "line": f"- {row['rest']}"})
            continue
        if row["checked"] != base["checked"]:
            clear.append({"kind": "ticked" if row["checked"] else "unticked", "item": row["id"]})
        if row["rest"] != base["rest"]:
            label = vm.label(base_state, row["id"])
            parts = _split_label(base["rest"], label)
            prefix, suffix = parts if parts else ("", "")
            if parts and row["rest"].startswith(prefix) and row["rest"].endswith(suffix) \
                    and len(row["rest"]) > len(prefix) + len(suffix):
                new = row["rest"][len(prefix):len(row["rest"]) - len(suffix)].strip() if suffix else \
                    row["rest"][len(prefix):].strip()
                if new and new != label:
                    clear.append({"kind": "renamed", "item": row["id"], "label": new, "was": label})
            else:
                unclear.append({"kind": "text", "line": f"- {row['rest']}"})
    for base in base_items:
        if base["id"] not in seen:
            unclear.append({"kind": "deleted", "item": base["id"], "line": f"- {base['rest']}"})
    order_file = [row["id"] for row in file_items if row["id"] in base_by_id]
    order_base = [row["id"] for row in base_items if row["id"] in seen]
    if order_file != order_base and sorted(order_file) == sorted(order_base):
        unclear.append({"kind": "moved", "line": "the order of the lines"})
    if file_other != base_other:
        base_set = set(base_other)
        for line in file_other:
            if line not in base_set and line.strip():
                unclear.append({"kind": "text", "line": line})
        file_set = set(file_other)
        for line in base_other:
            if line not in file_set and line.strip():
                unclear.append({"kind": "text", "line": f"(removed) {line}"})
    for row in unclear:
        row["file"] = rel
    for row in clear:
        row["file"] = rel
    return {"clear": clear, "unclear": unclear}


def base_state(repo: Path, upto: str | None, current: dict) -> dict:
    """The state the file was built from: the log folded up to ``upto`` in true order."""
    from crav1_2.fold import _dedup, fold_events
    from crav1_2.order import true_order
    from crav1_2.repo import read_all_events

    if upto is None:
        return current
    unique, _dropped, _clashes = _dedup(read_all_events(repo))
    ordered = true_order(unique)
    ids = [event["id"] for event in ordered]
    if upto not in ids:
        return current
    state = fold_events(ordered[: ids.index(upto) + 1])
    state["personal_items"] = current.get("personal_items", [])
    # verify.md shows unit statuses, which read the log itself (2.0.0-alpha.24).
    state["log_events"] = ordered[: ids.index(upto) + 1]
    # spec.md is authored, not in the log: the base reads the same acceptance items as the rebuild.
    state["acceptance"] = current.get("acceptance") or {}
    # The repos page reads repos.json, not the log (2.0.0-alpha.26): the base reads the same record as the rebuild.
    state["repos_record"] = current.get("repos_record")
    return state


def _without_no_task(body: str) -> str:
    from crav1_2.verify import NO_TASK  # noqa: PLC0415

    return "\n".join(line for line in body.split("\n") if not line.startswith(NO_TASK))


def scan(repo: Path) -> dict:
    """Compare every generated file with the view of the log it was built from."""
    from crav1_2.view_run import bodies, view_state

    current = view_state(repo)
    now_bodies = bodies(current)
    found = {"clear": [], "unclear": [], "files": []}
    bases: dict[str | None, dict] = {}
    for rel in sorted(now_bodies):
        if rel in gen.FAST_CHURN:
            continue
        path = repo / rel
        if not path.is_file():
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeError):
            continue
        if not gen.is_generated(text) or gen.has_conflict(text):
            continue
        upto, body = gen.split(text)
        if rel.endswith("/verify.md") and VERIFY_COLUMNS not in body:
            continue  # built by an older engine: the rebuild replaces it (2.0.0-alpha.24)
        if upto not in bases:
            bases[upto] = base_state(repo, upto, current)
        base = bases[upto]
        base_body = bodies(base).get(rel, "")
        if rel.endswith("/verify.md"):
            # The acceptance line comes from spec.md, not the log: a spec.md edit is rebuilt, never a hand edit.
            body, base_body = _without_no_task(body), _without_no_task(base_body)
        result = compare(rel, base_body, body, base)
        if result["clear"] or result["unclear"]:
            found["files"].append(rel)
        found["clear"] += result["clear"]
        found["unclear"] += result["unclear"]
    found["state"] = current
    return found


def _name(state: dict, item: str) -> str:
    if kind_of(item) == "task":
        return f"{vm.task_handles(state).get(item, handle(item))} {vm.label(state, item)}"
    return vm.label(state, item)


def record_clear(repo: Path, found: dict) -> list[str]:
    """Append the clear edits by hand; one notice line each, with its undo command."""
    from crav1_2.repo import append_typed

    state = found["state"]
    notices = []
    for edit in found["clear"]:
        item = edit["item"]
        rec = (state.get("tasks") if kind_of(item) == "task" else state.get("todos") or {}).get(item) or {}
        event = None
        if edit["kind"] == "renamed":
            if vm.label(state, item) != edit["label"]:
                event = ("item.renamed", {"item": item, "label": edit["label"]}, f"renamed to \"{edit['label']}\"")
        elif kind_of(item) == "task":
            if edit["kind"] == "ticked" and not rec.get("done"):
                event = ("task.ticked", {"task": item, "seen": "user"}, "ticked")
            elif edit["kind"] == "unticked" and rec.get("done"):
                event = ("task.unticked", {"task": item, "seen": "user"}, "unticked")
        else:
            if edit["kind"] == "ticked" and not rec.get("closed"):
                event = ("todo.closed", {"todo": item, "why": "ticked by hand"}, "ticked")
            elif edit["kind"] == "unticked" and rec.get("closed"):
                event = ("todo.reopened", {"todo": item}, "unticked")
        if event is None:
            continue
        kind, data, word = event
        out = append_typed(repo, kind, data, "hand")
        notices.append(f"Recorded your edit in `{edit['file']}`: {_name(state, item)} {word} (by hand). "
                       f"Undo: `python -m crav1_2 undo {out['id']}`")
    return notices


_WHAT = {
    "deleted": "deleted line",
    "new": "new line without an id",
    "moved": "moved lines",
    "merged": "merged lines",
    "text": "text that maps to nothing",
}


def card(found: dict) -> dict | None:
    """One card for every unclear edit: record it, or put the files back as the log says."""
    if not found["unclear"]:
        return None
    rows = [f"- `{row['file']}`: {_WHAT[row['kind']]}: {row.get('line', '')}".rstrip() for row in found["unclear"]]
    question = "Some edits in generated files cannot be read on their own. What should happen to them?"
    options = [
        {"label": "Keep the edits: write what the log can hold, then rebuild the files (Recommended)",
         "command": "python -m crav1_2 hand-edits record"},
        {"label": "Drop the edits: rebuild the files as the log says",
         "command": "python -m crav1_2 hand-edits undo"},
    ]
    text = "\n".join([question, *rows, "",
                      *(f"{index}. {option['label']}: `{option['command']}`" for index, option in enumerate(options, 1))])
    return {"question": question, "edits": rows, "options": options, "text": text + "\n"}


def files_with_unclear(found: dict) -> set[str]:
    return {row["file"] for row in found["unclear"]}


def record_unclear(repo: Path, found: dict) -> list[str]:
    """`hand-edits record`: write what the log can hold. Deleted lines remove the item; new lines create one."""
    from crav1_2.repo import append_typed

    state = found["state"]
    lines = []
    slices = vm.slices_by_slug(state)
    for row in found["unclear"]:
        if row["kind"] == "deleted" and kind_of(row["item"]) == "task":
            out = append_typed(repo, "task.removed", {"task": row["item"], "replaced_by": None}, "hand")
            lines.append(f"Removed {_name(state, row['item'])} (by hand). Event {out['id']}.")
        elif row["kind"] == "deleted" and kind_of(row["item"]) == "todo":
            if not ((state.get("todos") or {}).get(row["item"]) or {}).get("closed"):
                append_typed(repo, "todo.closed", {"todo": row["item"], "why": "line deleted by hand"}, "hand")
                lines.append(f"Closed the todo {_name(state, row['item'])} (by hand).")
        elif row["kind"] == "new" and row.get("label"):
            label = re.sub(r"^T\d+\s+", "", row["label"]).strip()
            match = re.fullmatch(rf"{re.escape(SPECS_DIR)}/([a-z0-9-]+)/tasks\.md", row["file"])
            if match and match.group(1) in slices:
                out = append_typed(repo, "task.created", {"slice": slices[match.group(1)]["slice"], "label": label},
                                   "hand")
                if row.get("checked"):
                    append_typed(repo, "task.ticked", {"task": out["item"], "seen": "user"}, "hand")
                lines.append(f"Added the task \"{label}\" (by hand).")
            elif row["file"] == view_rel("todos.md"):
                append_typed(repo, "todo.added", {"text": label}, "hand")
                lines.append(f"Added the todo \"{label}\" (by hand).")
        else:
            lines.append(f"Nothing to keep for {_WHAT[row['kind']]} in `{row['file']}`; the log holds no line order "
                         "or free text there.")
    return lines


def undo_event(repo: Path, event_id: str) -> dict:
    """`undo <event id>`: append the reverse event. The log is never rewritten."""
    from crav1_2.fold import _dedup, fold_events
    from crav1_2.order import true_order
    from crav1_2.repo import append_typed, read_all_events, require_init

    require_init(repo)
    unique, _dropped, _clashes = _dedup(read_all_events(repo))
    ordered = true_order(unique)
    index = next((at for at, event in enumerate(ordered) if event["id"] == event_id), None)
    if index is None:
        raise EngineError(f"Refused: no event {event_id} in the log.")
    event = ordered[index]
    kind, data = event["type"], event["data"]
    if kind == "task.ticked":
        reverse = ("task.unticked", {"task": data["task"], "seen": "user"})
    elif kind == "task.unticked":
        reverse = ("task.ticked", {"task": data["task"], "seen": "user"})
    elif kind == "todo.closed":
        reverse = ("todo.reopened", {"todo": data["todo"]})
    elif kind == "todo.reopened":
        reverse = ("todo.closed", {"todo": data["todo"], "why": "undo of a reopen"})
    elif kind == "task.created":
        reverse = ("task.removed", {"task": data["task"], "replaced_by": None})
    elif kind == "item.renamed":
        before = fold_events(ordered[:index])
        reverse = ("item.renamed", {"item": data["item"], "label": vm.label(before, data["item"])})
    else:
        raise EngineError(f"Refused: {kind} has no reverse event. Undo works on ticks, todo closes, renames and "
                          "created tasks.")
    out = append_typed(repo, reverse[0], reverse[1], "hand")
    out["text"] = f"Undid {kind}: appended {reverse[0]} (by hand). The log keeps both lines.\n"
    return out


def hand_edits_word(repo: Path, words: list[str]) -> dict:
    """`hand-edits record` or `hand-edits undo`: answer the hand-edit card."""
    from crav1_2.repo import require_init
    from crav1_2.view_run import log_tip, view_state, write_views

    require_init(repo)
    if words not in (["record"], ["undo"]):
        raise EngineError("Refused: hand-edits takes record or undo.")
    found = scan(repo)
    notices = record_clear(repo, found)
    files = files_with_unclear(found) | set(found["files"])
    if words == ["record"]:
        notices += record_unclear(repo, found)
    elif found["unclear"]:
        notices.append("Dropped the edits the log cannot hold; the files show the log again.")
    if not found["clear"] and not found["unclear"]:
        notices.append("No hand edits to answer.")
    result = write_views(repo, view_state(repo), upto=log_tip(repo), force=files)
    return {"wrote": result["wrote"], "text": "\n".join(notices) + "\n"}
