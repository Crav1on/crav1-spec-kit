---
name: crav1-2-todo
description: >-
  Team and personal todos with reminders. Use when the user runs
  /crav1-2-todo with add, list, reminders, close, reopen, remind, move,
  pickup, sweep, or convert-todos, or answers a todo pickup card. Appends to
  the project folder's todos.jsonl or todos.local.jsonl. Does not commit.
---

# Todos

A todo is a reminder, not a task. Team todos are in `{{PROJECT_DIR}}/todos.jsonl` and are committed; git merges that file by union, so both sides of a merge stay. Personal todos are in `{{PROJECT_DIR}}/todos.local.jsonl`, which the project folder's `.gitignore` lists. The engine owns both files: one JSON line per change, the newest line wins. Personal is the default, and every auto-captured todo starts personal. This skill does not commit.

## Words

Take a word that is already in the invocation. Do not ask which word it was.

| Word | What it does |
| --- | --- |
| `add` | add one personal todo; `add team` adds it to the team list |
| `list` | show open and done todos; `list team` or `list personal` for one list |
| `reminders` | show the todos that are due. Writes nothing |
| `close <code>` | close one, for example `close td-ab12cd` |
| `reopen <code>` | open a closed or moved one again |
| `remind <code> <date>` | set its reminder date, for example `remind td-ab12cd 2026-12-02` |
| `move <code>` | offer to move it into the spec or the plan |
| `pickup add-all`, `add-team`, `pick-some` and numbers, `skip` | the answer to a pickup card |
| `sweep` | record a close line for every todo that is done |
| `convert-todos` | once, after one yes: turn the Markdown todos of an earlier version (`.crav1/todos.md`, `.crav1/todos.local.md`) into the JSONL files. Runs `todo convert`, then `todo convert yes` |

A todo may be named by its code (`td-ab12cd`) or by its readable form (`Ask partner B about the window (td-ab12cd)`).

## Engine

Run `python -X utf8 -m crav1_2 todo` and the words, with `~/{{PROJECT_DIR}}/engine` on `PYTHONPATH` (`v2` in this kit repo). The project is the working directory. Do not pipe or redirect the engine output. Read it directly.

- `add` reads `{"text": "...", "remind": "2026-12-02", "spec": "<slug>", "task": "T3", "pr": 12, "approval": "<item words or code>"}` on stdin. Only `text` is needed. A task such as `(T3)` or a pull request such as `PR #12` in the text is picked up.
- `close` reads `{"why": "..."}`, or `{}` when there is no reason.
- `pickup` reads `{"todos": [...]}`: the `todo_pickup.todos` list from the ending that showed the card, unchanged.
- `convert-todos` runs `todo convert` first: it counts the items in each Markdown file and writes nothing. Show its `text`. After the user's yes run `todo convert yes`: the engine writes the JSONL, folds both forms, and removes the Markdown only when they are identical. A mismatch changes nothing and says what differed. A second run finds nothing to do.
- No other word reads stdin. `reminders` and `list` take an optional date word (`reminders 2026-12-02`) to show what is due on that day.

Print `text` when it is set, then the `ending`. The ending starts with `Run next:` and has at most one `Also recorded:` line. Do not add a `Next:` line. Do not tell the user to edit a todo file: the engine appends every change.

## Team list

The team list is committed, so it never holds a customer's or a person's name. The engine refuses an e-mail address, an @handle, and any name the project already knows (SoT speakers, git authors, the git user). Say the todo without the name, or keep it personal. Placeholders such as person A and partner B are fine.

## Closing by itself

A todo is done when its task is ticked in `tasks.md`, its pull request is merged (a merge commit `Merge pull request #N`), or its `## Approval needed` item has an `Approved:` line. `list` and `reminders` show that without writing. `sweep`, and every todo write, records the close line.

## Moving into real work

When a todo names a spec and reads like work, `list` offers `move <code>`. The move card has `to-spec`, `to-plan`, and `keep-todo`. A move closes the todo as moved and names the 1.x command for the spec or the plan. It does not run that command and does not edit the spec.

## Session start and endings

The kit cannot fire on its own. At the start of a session, the first kit 2.0 skill runs `todo reminders` and prints its `text` when it is not empty. Every engine ending of add-to-sot, link-to-spec, and scenarios carries the due reminders. When a run found todo candidates (a passage labelled `todo` or `open`, or an open question the run wrote), the ending ends with one pickup card. Nothing is added until the user answers it. Then run `todo pickup <word>` with the card's todos.
