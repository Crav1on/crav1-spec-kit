---
name: crav1-2-misc
description: >-
  Upkeep and todos. Use when the user runs /crav1-2-misc with update-kit,
  add-vendor, remove-vendor, list-flags, flag-on or flag-off for the kit
  itself, move-from-1x to move a 1.x repo to kit 2.0, or with add-todo, list-todos,
  show-reminders, close-todo, reopen-todo, set-reminder, move-todo,
  sweep-done, pickup-todos, or convert-todos, or answers a todo pickup card.
  The todo words append to the project folder's todos.jsonl or
  todos.local.jsonl and do not commit; move-from-1x commits once, after a yes.
---

# Misc: upkeep and todos

A todo is a reminder, not a task. Team todos are in `{{PROJECT_DIR}}/todos.jsonl` and are committed; git merges that file by union, so both sides of a merge stay. Personal todos are in `{{PROJECT_DIR}}/todos.local.jsonl`, which the project folder's `.gitignore` lists. The engine owns both files: one JSON line per change, the newest line wins. Personal is the default, and every auto-captured todo starts personal. The todo words do not commit.

## Words

Take a word that is already in the invocation. Do not ask which word it was.

| Word | What it does | Engine |
| --- | --- | --- |
| `add-todo` | add one personal todo; `add-todo team-list` adds it to the team list | `todo add` (`todo add team`) |
| `list-todos` | show open and done todos; `list-todos team-list` or `list-todos personal-list` for one list | `todo list` (`team`, `personal`) |
| `show-reminders` | show the todos that are due. Writes nothing | `todo reminders` |
| `close-todo <code>` | close one, for example `close-todo td-ab12cd` | `todo close <code>` |
| `reopen-todo <code>` | open a closed or moved one again | `todo reopen <code>` |
| `set-reminder <code> <date>` | set its reminder date, for example `set-reminder td-ab12cd 2026-12-02` | `todo remind <code> <date>` |
| `move-todo <code>` | offer to move it into the spec or the plan | `todo move <code>` |
| `pickup-todos` with `add-all`, `add-team`, `pick-some` and numbers, or `skip` | the answer to a pickup card | `todo pickup <answer>` |
| `sweep-done` | record a close line for every todo that is done | `todo sweep` |
| `update-kit [to-version <v>]` | update the kit at user level from a release tag and pin this project to it, after one yes | `update kit [to-version <v>]`, then `yes` |
| `add-vendor codex` | add Codex at user level, with `$`-prefixed commands | `update add-vendor codex`, then `yes` |
| `remove-vendor codex` | remove the kit's Codex files at user level | `update remove-vendor codex`, then `yes` |
| `list-flags` | the early-access flags you turned on here. Writes nothing | `update flags` |
| `flag-on <flag>` | turn one flag on for you (personal settings) | `update flag-on <flag>`, then `yes` |
| `flag-off <flag>` | turn one flag off for you | `update flag-off <flag>`, then `yes` |
| `move-from-1x` with `with-designs` | move this repo from kit 1.x: one preview, one yes, one commit | `import-1x [with-designs]`, then the same words and `yes` |
| `convert-todos` | once, after one yes: turn the Markdown todos of an earlier version (`.crav1/todos.md`, `.crav1/todos.local.md`) into the JSONL files | `todo convert`, then `todo convert yes` |

The option words `team-list` and `personal-list` pick one list; pass them to the engine as `team` and `personal`.

With no word, or a word that is not in this table, run `python -X utf8 -m crav1_2 words card misc plain`, print its text, and stop. Do not guess a word.

A todo may be named by its code (`td-ab12cd`) or by its readable form (`Ask partner B about the window (td-ab12cd)`).

## The kit itself

Read `references/update-kit.md` for these words.

`update-kit`, the vendor words and the flag words each print what they would do and write nothing; after the user's yes run the same words with `yes`. `update-kit` installs at user level from a release tag (never a branch or a pull request), keeps your vendors, and pins this project's `version_pin`; it never fetches into, commits or pushes the project. A pin that differs from the engine that runs is a warning here and in `/crav1-2-walk ready-check`. Codex gets the skills at user level with `$crav1-2-` commands until the swap-over.

## Move from 1.x

Read `references/move-from-1x.md` for this word.

`move-from-1x` runs `import-1x` (add `with-designs` when the user asked for the design topics). Show its `text`: one preview of every event, file, note, setting and removal. Ask once. After the user's yes run the same words with `yes`: the engine writes everything, removes the 1.x files and commits once, then makes the kit's record commit that names it. A second run finds nothing to do.

## Engine

Run `python -X utf8 -m crav1_2` and the engine words from the table, with `~/{{PROJECT_DIR}}/engine` on `PYTHONPATH` (`v2` in this kit repo). The project is the working directory. Do not pipe or redirect the engine output. Read it directly.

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

When a todo names a spec and reads like work, `list-todos` offers `move-todo <code>`. The move card has `to-spec`, `to-plan`, and `keep-todo`. A move closes the todo as moved and names the command for the spec or the plan. It does not run that command and does not edit the spec.

## Session start and endings

The kit cannot fire on its own. At the start of a session, the first kit 2.0 skill runs `todo reminders` and prints its `text` when it is not empty. Every engine ending of add-to-sot, `spec link-notes`, and `spec add-scenarios` carries the due reminders. When a run found todo candidates (a passage labelled `todo` or `open`, or an open question the run wrote), the ending ends with one pickup card. Nothing is added until the user answers it. Then run `todo pickup <word>` with the card's todos.
