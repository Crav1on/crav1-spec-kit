# Build walk: starting a named task (1.186.0)

Read this when the invocation names a `T#`, or when you ask about several tasks at once.

First step: `build_walk.py next --root <spec> --task <T#> --vendor copilot`; `start` starts the task, `cannot-start` asks its `card` and prints its `ending`.

`next --root <spec> --task <T#>` asks `task_state.walk_start`, the same answer the ready check uses before it offers a task. The ready check offers `/crav1-build-walk <slug> <T#>` only when that answer is startable (invariant I8). That answer reads the branch's `build-progress/<branch>.md` first (1.212.0): a task that file shows built and pushed, with plain `build` and `open-pr` steps too, is `wait-merge`, so `next --task` gives the same route as `next --branch` and never says it starts as new work. A task pushed and verified on the same branch counts as done for a later task's `(after:)` on that branch; a task on another branch still waits for the merge. Wait-merge applies only once every task on the branch is pushed: an open, unclaimed task whose dependencies are done starts as new work, and `next --branch` picks it too. The JSON then has `start` (`task`, `claim_needed`, `header_needed`, `take_in`, and the `command`). After the start yes, run that one command:

- `build_walk.py progress start-task --root <spec> --branch <branch> --task <T#> --user "<name>" --yes --vendor copilot` writes the `In progress:` line in `claims.md`, adds the task to the header's `Tasks:` line, and records `- Step: start <T#>`. A second call writes nothing new. The steps that follow are that task's.

A named task that cannot start (`phase: cannot-start`: held by an open dependency, claimed by someone else, or not in `tasks.md`) gets the script's `card` (`check-ready` recommended, or `stop`) and an `ending` with Run next first and the Waiting line. Print those as they are. The walk passes `approvals: already-done` to the one-task build, which then does not open `tool-approvals.md`.

At `wait-merge`: print `lead` and `ending`, and stop.

**Several tasks (1.222.0).** To ask about more than one task, run `next --root <spec> --tasks T5,T6` (or `--all`) once, never `--task` in a loop: one readiness pass answers each task (`tasks`: `phase`, `startable`, `reason`, `command` when it can start), and `readiness_passes` says how many passes ran. Each host lookup in `next` and the ready check stops at its timeout (10 s for `az`, 8 s for `gh`); after one gets no answer the rest of the run uses the recorded state and the ending ends with `Host not reached, used the recorded state.`
