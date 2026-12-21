---
name: crav1-2-commit
description: >-
  Commits the files the user names, in the commit style from the settings,
  with or without a spec, and pushes with and-push. Refused on main, master
  and develop. Use when the user runs /crav1-2-commit, with no word or with
  and-push. The engine does the exact work; you draft only the message.
---

# Commit

Usage: `/crav1-2-commit [<slug>]`, or `/crav1-2-commit and-push [<slug>]`.

The engine does every exact step: git and the log. You draft only the commit message. Never run `git`, `gh` or `az` yourself. Never edit a file the engine writes: the events log, `tasks.md`, `status.md`, `verify.md`.

Engine: `python -X utf8 -m crav1_2` with `~/{{PROJECT_DIR}}/engine` on `PYTHONPATH` (in this kit repo, `v2`). Print its text as it is, with at most one lead sentence. Do not pipe or redirect the engine output.

## Words

Take the word that is already in the invocation. Do not ask which word it was. Read exactly one reference, then follow it. Read nothing else.

| Word | Read |
| --- | --- |
| none, or a slug | `references/commit.md` |
| `and-push` | `references/commit.md` |

Any other word: run `python -X utf8 -m crav1_2 words card commit plain`, print its text, and stop. Do not guess a word.

## Every word

- **Two setups.** When the code lives in a repo beside the kit, add `repo <name>` (a name `repos list` prints) to every engine call. The specs and the log stay where the kit lives, in the path the engine prints.
- **Preview, then one yes.** Run the engine word without `yes` first. It writes nothing and prints exactly what it would do. Show that, then ask one closing question: **Yes, do it (Recommended)**, **Change**, **Stop**. Where the host has no cards, the choice words are `yes`, `change`, `stop`. On yes, run the same words with `yes` added at the end.
- **Refused.** A line that starts with `Refused:` stops the step. Print it and do what it names next. Never work around it.
- **Ending.** The engine ends with `Run next:`. Print it as it is. Do not run the command it names.
