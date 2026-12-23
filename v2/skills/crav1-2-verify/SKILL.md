---
name: crav1-2-verify
description: >-
  Verifies a built slice task by task against its spec, each task in a fresh
  worker, records each result as a verify row, and ticks acceptance boxes only
  from passing rows. Use when the user runs /crav1-2-verify with verify-tasks
  (or a bare slug), suggest-tests (keep or dismiss test suggestions) or
  explore-test (an exploratory pass whose real bugs become nominations).
  Fixing gaps and naming a bug's lane are
  /crav1-2-build fix-item and fix-bug. The engine decides and records;
  workers check.
---

# Verify

Usage: `/crav1-2-verify verify-tasks <slug>`, or `/crav1-2-verify <slug>`; `/crav1-2-verify suggest-tests <slug>`; `/crav1-2-verify explore-test <slug>`.

The engine reads the log, says each task's status, and records every verify row. A fresh worker checks each task. You run the engine words, start the workers, and keep one line per task. Never run `git`, `gh`, `az`, `podman` or `docker` yourself. Never edit a file the engine writes: the events log, `tasks.md`, `status.md`, `verify.md`, the `crav1/views/` dashboards.

Engine: `python -X utf8 -m crav1_2` with `~/{{PROJECT_DIR}}/engine` on `PYTHONPATH` (in this kit repo, `v2`). Print its text as it is, with at most one lead sentence. Do not pipe or redirect the engine output.

## Words

Take the word that is already in the invocation. Do not ask which word it was. Read exactly one reference for the word, then follow it. Read nothing else.

| Word | Read |
| --- | --- |
| `verify-tasks` | `references/verify-tasks.md` |
| `suggest-tests` | `references/suggest-tests.md` |
| `explore-test` | `references/explore-test.md` |

A bare slug means `verify-tasks`. A fix or a bug goes to `/crav1-2-build fix-item <slug>` or `/crav1-2-build fix-bug <slug> "<bug>"`: name it, do not run it. Any other word, or none: run `python -X utf8 -m crav1_2 words card verify plain`, print its text, and read nothing yet. Do not guess a word.

## Every word

- **One fresh worker per task.** Verify never runs a task's checks in this chat. Start one fresh worker per task through the host's sub-agent facility, and keep one line per task: `T3 verified`, `T4 failed`. The worker returns a status and the five-field handover (`done`, `checked`, `decided`, `watch`, `left`; about 12 lines; never invented). Check each handover with `build handover check <path>` before you record it.
- **No sub-agents here.** On a host with no way to start a sub-agent, say so in plain words and verify only one task in the chat.
- **Slice.** The slug follows the word. With no slug, take it from the branch name (`feat/<slug>`); otherwise ask for it once.
- **Two setups.** When the code lives in a repo beside the kit, add `repo <name>` (a name `repos list` prints) to every engine call and pass it to the worker. Specs and the log stay where the kit lives, in the path the engine prints.
- **Preview, then one yes.** A write word without `yes` writes nothing and prints what it would do. Show that, then ask one closing question: **Yes, do it (Recommended)**, **Change**, **Stop**. Where the host has no cards, the choice words are `yes`, `change`, `stop`. On yes, run the same words with `yes` at the end. Read-only words (`verify show`, `verify next`, `verify deps`) take no yes.
- **A verified row ticks; never edit the spec.** `verify record ... verified` ticks the task done in the same yes (`seen: verify`), and the shared close-check runs after it; `build tick` after the merge stays the safety net. Never tick any other way, and never edit `spec.md` by hand; only `verify tick-acceptance` changes its boxes, after the yes, from passing rows.
- **Refused.** A line that starts with `Refused:` stops the step. Print it and do what it names next. Never work around it.
- **Ending.** The engine ends with `Run next:` and, for `verify next`, `Waiting:` lines. Print them as they are. Do not run the command it names.
