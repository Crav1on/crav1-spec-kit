# Whole-branch run (1.155.0)

Read this when the invocation names a branch, for example `/crav1-build-walk orders-api feat/orders-cicd`, and nothing else. A `T#` still builds that task the usual way. The script is `scripts/branch_run.py` in this skill. Pick the interpreter as `crav1-docs/reference/running-scripts.md` says. After the start yes, read [branch-run-tasks.md](branch-run-tasks.md); when every task is built, [branch-run-merge.md](branch-run-merge.md). Not before.

First step: `<interpreter> -X utf8 scripts/branch_run.py start --root <spec-folder> --branch <branch> --user "<name>"` (no `--yes`), after the fetch.

`<interpreter> -X utf8 scripts/branch_run.py parse --root docs/specs --args "<what followed the command>"` says `task`, `branch`, or `pick`. Any other answer is a stop: say its `line`.

## Start

1. Fetch first, as [sync.md](sync.md) says.
2. `<interpreter> -X utf8 scripts/branch_run.py plan --root <spec-folder> --branch <branch> --user "<git user.name>"` lists the open tasks on that branch in task order, each with the stop that holds it.
3. `<interpreter> -X utf8 scripts/branch_run.py start --root <spec-folder> --branch <branch> --user "<name>"` (no `--yes`) shows what the run will do. Show the tasks in order, the first stop if there is one, and the claim line. Then one card:

   Card: Build every open task on feat/orders-cicd, in this order?
   - **Build them all (Recommended)** (`yes`): claim the tasks, build them one by one and push, pausing only at a real stop. Why: one yes covers the whole run.
   - **Stop** (`stop`): claim nothing and build nothing.

   A headless run stops and names `yes` and `stop`.
4. On `yes`, rerun `start` with `--yes`. It writes one claim line that names every open task on the branch, the `## Run` section of `build-progress/<branch>.md`, and this branch's one status line in `walk-progress.md`. Commit `claims.md`, `walk-progress.md`, and the progress file with `start`'s `commit_message` plus the work-item mention from `work-item.md`, and push. Do not open finalize-commit for that commit, and do not read `stack.md` unless the branch's `Cut from:` is not the base (1.176.0). This yes covers every commit and push in the run. There is no other card until a stop.

`start` returns `claimed` when someone else holds one of those tasks. Say who and since when, and stop.

## Stops

Only these stop the run: an open question on the next task; a stakeholder yes that is not recorded; tests or lint still red after a fair try; a wanted change outside the task's scope (a gap: `crav1-docs/reference/gap-path.md`, 1.218.0); someone else's claim or change; a sync conflict or a rejected push; and, always, the pull request merge. Do not stop for anything else, and never show a continue card between tasks. A stop builds its ending as [branch-run-merge.md](branch-run-merge.md) says.

A `(manual …)`, `(… secret)`, `(host setup)` or `(Runs live)` step pauses the run instead (1.221.0): `after` answers `action: manual`, and [manual-step.md](manual-step.md) shows its guided checklist. A step that cannot be done now is parked as waiting on you, and the run goes on with the tasks that can start.

A stop before the merge keeps the claim. `release-claim` clears it, as [claims.md](claims.md) says.

## Resume

Rerun the same command. `start` reads the run section, reports `resume: true`, `claim: reuse`, and the next open task. It writes no new claim and asks no new card. Tasks already in `- Built:` lines are not built again. When `ask_done` names a task, ask Done? first, as [manual-step.md](manual-step.md) says.
