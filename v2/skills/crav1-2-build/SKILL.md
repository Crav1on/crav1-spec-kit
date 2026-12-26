---
name: crav1-2-build
description: >-
  Builds the tasks of a slice: one task, or every open task of a branch,
  each in a fresh crav1-2-build-task-agent worker, with one status line per
  task. Optional: the same walk on the build machine through the launcher,
  and its result. Fixes verify gaps one at a time and names the lane of a
  bug. Use when the user runs /crav1-2-build with build-task, build-branch,
  launch-build, launch-result, fix-item, fix-bug or build-change; every fix goes
  through one shared root-cause page. The engine decides the
  order; the worker builds.
---

# Build

Usage: `/crav1-2-build <word> <slug> [branch|task|range]`.

The engine decides what can be built, in which order, and records every step. A fresh worker builds each task. You, the walk, run the engine words, start the workers, and keep one line per task. Never run `git`, `gh`, `az` or the launcher yourself. Never edit a file the engine writes: the events log, `tasks.md`, `status.md`, `verify.md`, the `crav1/views/` dashboards.

Engine: `python -X utf8 -m crav1_2` with `~/{{PROJECT_DIR}}/engine` on `PYTHONPATH` (in this kit repo, `v2`). Print its text as it is, with at most one lead sentence. Do not pipe or redirect the engine output.

## Words

Take the word that is already in the invocation. Do not ask which word it was. Read exactly one reference for the word, then follow it. Read nothing else.

| Word | Read |
| --- | --- |
| `build-task` | `references/build-task.md` |
| `build-branch` | `references/build-branch.md` |
| `launch-build` | `references/launch-build.md` |
| `launch-result` | `references/launch-result.md` |
| `fix-item` | `references/fix-item.md` |
| `fix-bug` | `references/fix-bug.md` |
| `build-change` | `references/build-change.md` |

`fix-item` and `fix-bug` run the verify fix and bug reads; `fix-bug` takes `seen-in-ci`, `seen-in-verify`, `seen-in-report` or `seen-in-production`. Every fix goes through one root cause: read the shared page `references/root-cause.md` only when the word's reference sends you there. A guided task (`checks: manual`) and a host-setup task (`checks: host-setup`) each have one shared page: read `references/guided.md` or `references/host-setup.md` only when `build next` or the task card names one. Any other word, or none: run `python -X utf8 -m crav1_2 words card build plain`, print its text, and read nothing yet. Do not guess a word.

## Every word

- **The walk never builds a task in its own chat.** It starts the `crav1-2-build-task-agent` worker through the host's sub-agent facility, one fresh worker per task, and keeps one line per task: `T3 built (abc1234)`, `T4 stopped: needs_fix`. Pass the worker only: the slug, the task id and handle, the branch, the repo name, the text `build handover show <slug> <T>` printed, and the resume word. Never your chat, never the spec text. Do not read the worker's own file.
- **No sub-agents here.** On a host with no way to start a sub-agent, say so in plain words, build nothing, and offer `launch-build`.
- **Branch first.** Before the first worker, run `build start-branch <slug>` (add `fix` for a fix). Implementation code is never written or committed on a base branch; spec and doc writes and the specs repo are exempt. On a spec branch it stops and no worker starts. Show its card as it prints, take the answer as its word (`new-branch`, `pick <name>`, `stay`, `stop`), and never stash.
- **Slice.** The slug follows the word. With no slug, take it from the branch name (`feat/<slug>`); otherwise ask for it once.
- **Two setups.** When the code lives in a repo beside the kit, add `repo <name>` (a name `repos list` prints) to every engine call and pass it to the worker. Specs and the log stay where the kit lives, in the path the engine prints.
- **Preview, then one yes.** A write word without `yes` writes nothing and prints what it would do. Show that, then ask one closing question: **Yes, do it (Recommended)**, **Change**, **Stop**. Where the host has no cards, the choice words are `yes`, `change`, `stop`. On yes, run the same words with `yes` at the end. Read-only words (`build next`, `build map`, `build status`, `claim list`, `build handover show`, `verify fix`, `verify bug`, `nominate list`) take no yes.
- **Refused.** A line that starts with `Refused:` stops the step. Print it and do what it names next. Never work around it.
- **Never compact.** A worker that runs out of room stops with `overrun`; the fix is `build split`, never a shorter context.
- **Ending.** The engine ends with `Run next:` and, for `build next`, `Waiting:` lines. Print them as they are. Do not run the command it names.
