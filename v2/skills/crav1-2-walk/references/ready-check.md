# ready-check

`/crav1-2-walk ready-check <slug>` is the read-only kit 2.0 ready check for one 2.0 spec. It says which tasks are ready, which wait and on what, and which are held or blocked. It writes nothing.

Read-only. This word writes nothing, commits nothing, and runs no other skill. It does not write `build-map.md`, `tasks.md` or `plan.md`. The same words apply in Cursor, Claude Code, and Codex.

The engine reads **only** the project's event log (the engine prints its path on the `Source:` line). It reads no spec, plan, tasks, verify, claims or walk-progress file. Every task's state comes from the one task-state function the walk, the ready view (`crav1/views/ready.md`) and `build next` share, so all three give the same Run next (since 2.0.0-alpha.34).

What holds a task, in order:

- done: ticked, or its branch's pull request merged; a done task whose verify failed needs verify;
- built or verified on a branch whose pull request is still open: it waits for that merge;
- another user's claim: claimed (your own claim never holds you);
- a kept review finding that blocks the plan: every open task is blocked;
- an approval with no recorded yes: held, and waiting for that role; a recorded yes clears it, and so does a gate that was passed (`Approval implied: <kind> change (T<n>)`, or `Approval skipped:` with the user's reason). When the change implies the approval (tests, docs or chores only), the check records it itself, once (the one thing it writes), and says `Approval implied: <kind> change (T<n>)`; any other change stays held and shows one card, wait for it, or skip it with a typed reason (`record-approval <slug> gate ready skip reason "<reason>"`);
- tasks whose `after` waits loop, branches whose bases point at each other, and a merge deadlock (the task's branch must merge before the branch that finishes what it waits on) are blocked;
- a recorded `after` task that is not done: waits in order, or waits for that task's branch to merge;
- a release gate (an approval with the role `release`): waits for the first release and a prod yes.

A task with no `after` waits on nothing. The check never infers a wait from order or position.

## Option words

Take a word that is already in the invocation. Do not ask which word it was.

| Option | Meaning |
| --- | --- |
| `<slug>` | the spec; with no slug, the `@`-mentioned spec, else the latest edited one |
| `user <name>` | whose claims count as yours; the default is `git config user.name`. Claims are matched to the events written for that user. |

With no slug, pass the spec the user `@`-mentions as it is (`@crav1/specs/<slug>/`); the engine checks that one. With no mention either, run the words without a slug: the engine checks the latest edited spec under `crav1/specs/` (never `_template/`; only the file times are looked at) and says so on its first line. When several specs were edited last at the same time, it stops with `Refused:` and asks which slug; ask the user, then run it with that slug. Do not guess one.

## Run

Run `python -X utf8 -m crav1_2 ready-check <slug> plain`, adding `user <name>` when the invocation has it. `python` is the interpreter the run rules pick. On Windows try `python`, then `py -3`, then `python3`. On Windows, the Store alias message `Python was not found` means not found, so try the next one. Elsewhere try `python3`, then `python`, then `py -3`. Set `PYTHONUTF8=1` as well as `-X utf8`, and use that same interpreter for every kit script in the run (`docs/running-scripts.md`). `PYTHONPATH` is `~/{{PROJECT_DIR}}/engine`, or `v2` in this kit repo. The project is the working directory. Add `repo <path>` only when it is somewhere else.

Do not pipe or redirect the engine output (`| head`, `| python -c`, `>`). Read it directly.

## Reply

Print the engine text once, as it is. At most one short lead sentence may come before it. Do not re-sort a list, re-derive a rule, or rewrite a line. The text ends with its own `Run next:` block. Do not add a `Next:` line, and do not run the command it names.

A refusal starts with `Refused:`. Print it and stop. A broken event log is listed under Problem.
