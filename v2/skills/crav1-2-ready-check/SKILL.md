---
name: crav1-2-ready-check
description: >-
  Read-only kit 2.0 ready check for one 1.x slice. Use when the user runs
  /crav1-2-ready-check with a spec slug, optionally compare-1x. Says which
  tasks are ready, which wait and on what, and which open questions block.
  Writes nothing.
---

# Ready check (kit 2.0, read-only)

Read-only. This skill writes nothing, commits nothing, and runs no other skill. It does not write `build-map.md`, `tasks.md`, `plan.md`, or `verify.md`. `/crav1-tasks-ready-to-build` (1.x) still writes the build map and names the branches. The same words apply in Cursor, Claude Code, and Codex.

The engine reads `crav1/specs/<slug>/`, laid out as 1.x writes it (`spec.md`, `plan.md`, `tasks.md`, `verify.md`, `claims.md`, `build-progress/`, `walk-progress.md`) and the project's event log (the engine prints its path on the `Source:` line). It applies the 1.x ready rules in the 1.x order. An answer the SoT already matched to a blocking question is shown on that question; the question stays open.

## Words

Take a word that is already in the invocation. Do not ask which word it was.

| Word | Meaning |
| --- | --- |
| `<slug>` | the slice folder under `crav1/specs/`, required |
| `compare-1x` | also run the installed 1.x ready check on a temporary copy of the slice, host lookups off, and list every difference |
| `user <name>` | whose claims count as yours; the default is `git config user.name` |

With no slug, stop and list the folders under `crav1/specs/` that have a `tasks.md`. Do not guess one.

## Run

Run `python -X utf8 -m crav1_2 ready-check <slug> plain`, adding `compare-1x` or `user <name>` when the invocation has them. `PYTHONPATH` is `~/{{PROJECT_DIR}}/engine`, or `v2` in this kit repo. The project is the working directory. Add `repo <path>` only when it is somewhere else.

Do not pipe or redirect the engine output (`| head`, `| python -c`, `>`). Read it directly.

## Reply

Print the engine text once, as it is. At most one short lead sentence may come before it. Do not re-sort a list, re-derive a rule, or rewrite a line. The text ends with its own `Run next:` block. Do not add a `Next:` line, and do not run the command it names.

A refusal starts with `Refused:`. Print it and stop. A broken `walk-progress.md` is refused, as 1.x refuses it. A broken event log is listed under Problem, and the result still comes from the 1.x files.

With `compare-1x`, the text shows the 2.0 result, the 1.x result, and the differences in plain words, the task's plain name first and its id in parentheses. When they differ, the 1.x result stands, and the ending says so.
