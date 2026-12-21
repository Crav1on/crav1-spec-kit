---
name: crav1-2-verify
description: >-
  Verifies a built slice task by task against its spec, each task in a fresh
  worker, records each result as a verify row, ticks acceptance boxes only
  from passing rows, fixes gaps one at a time, and names the lane of a bug
  the user names. Use when the user runs /crav1-2-verify with verify (or a
  bare slug), fix or bug. The engine decides and records; workers check.
---

# Verify

Usage: `/crav1-2-verify <word> <slug> [<T>]`, or `/crav1-2-verify <slug>` for `verify`.

The engine reads the log, says each task's status, and records every verify row. A fresh worker checks each task or fixes each gap. You run the engine words, start the workers, and keep one line per task. Never run `git`, `gh`, `az`, `podman` or `docker` yourself. Never edit a file the engine writes: the events log, `tasks.md`, `status.md`, `verify.md`, the `crav1/views/` dashboards.

Engine: `python -X utf8 -m crav1_2` with `~/{{PROJECT_DIR}}/engine` on `PYTHONPATH` (in this kit repo, `v2`). Print its text as it is, with at most one lead sentence. Do not pipe or redirect the engine output.

## First word

Read exactly one reference for the first word, then follow it. Read nothing else.

| First word | Read |
| --- | --- |
| `verify` | `references/verify.md` |
| `fix` | `references/fix.md` |
| `bug` | `references/bug.md` |

A bare slug means `verify`. Any other first word, or none: run `python -X utf8 -m crav1_2 words card verify plain` (it lists `verify`, `fix` and `bug`), print its text, and read nothing yet.

## Every word

- **One fresh worker per task.** Verify and fix never run a task's checks in this chat. Start one fresh worker per task (or per gap) through the host's sub-agent facility, and keep one line per task: `T3 verified`, `T4 failed`. The worker returns a status and the five-field handover (`done`, `checked`, `decided`, `watch`, `left`; about 12 lines; never invented). Check each handover with `build handover check <path>` before you record it.
- **No sub-agents here.** On a host with no way to start a sub-agent, say so in plain words and verify only one task in the chat.
- **Slice.** The slug follows the word. With no slug, take it from the branch name (`feat/<slug>`); otherwise ask for it once.
- **Two setups.** When the code lives in a repo beside the kit, add `repo <name>` (a name `repos list` prints) to every engine call and pass it to the worker. Specs and the log stay where the kit lives, in the path the engine prints.
- **Preview, then one yes.** A write word without `yes` writes nothing and prints what it would do. Show that, then ask one closing question: **Yes, do it (Recommended)**, **Change**, **Stop**. Where the host has no cards, the choice words are `yes`, `change`, `stop`. On yes, run the same words with `yes` at the end. Read-only words (`verify show`, `verify next`, `verify deps`, `verify fix`, `verify bug`) take no yes.
- **Never tick, never edit the spec.** Verify never ticks a task (`build tick` does, after the merge) and never edits `spec.md` by hand; only `verify tick-acceptance` changes its boxes, after the yes.
- **Refused.** A line that starts with `Refused:` stops the step. Print it and do what it names next. Never work around it.
- **Ending.** The engine ends with `Run next:` and, for `verify next`, `Waiting:` lines. Print them as they are. Do not run the command it names.
