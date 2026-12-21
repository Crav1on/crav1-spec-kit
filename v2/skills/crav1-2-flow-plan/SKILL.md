---
name: crav1-2-flow-plan
description: >-
  Read-only kit 2.0 rerun plan for one slice. Use when the user runs
  /crav1-2-flow-plan with a spec slug (optionally finding <part> <what> or
  changed <input> ...), or with show, check, or parts. Says which parts of the
  tighten-and-plan flow must rerun and which are skipped, each with a reason.
  Writes nothing.
---

# Flow plan (kit 2.0, read-only)

Read-only. This skill writes nothing, commits nothing, and runs no other skill. It does not write `spec.md`, `plan.md`, or `tasks.md`. The same words apply in Cursor, Claude Code, and Codex.

## Pick the branch

Take the first word of the invocation. Do not ask which word it was. Load only the reference for that branch. Do not load the others.

- `show` → read `references/show.md`.
- `check` → read `references/check.md`.
- `parts` → read `references/parts.md`.
- a spec slug → read `references/plan.md`.
- no word → stop and list the folders under `crav1/specs/` that have a `spec.md`, and the words `show`, `check`, and `parts`. Do not guess a slug.

## Every branch

`PYTHONPATH` is `~/{{PROJECT_DIR}}/engine`, or `v2` in this kit repo. The project is the working directory. Add `repo <path>` last only when it is somewhere else. The flow is `tighten-and-plan` unless the invocation names another.

Do not pipe or redirect the engine output (`| head`, `| python -c`, `>`). Read it directly.

Print the engine text once, as it is. At most one short lead sentence may come before it. Do not re-sort a list, re-derive a rule, or rewrite a line. The text ends with its own `Run next:` block. Do not add a `Next:` line, and do not run the command it names.

A refusal starts with `Refused:`. Print it and stop.

Never run `part-finish` or `part-reopen` from this skill. Those engine words write the event log, and a later kit skill uses them.
