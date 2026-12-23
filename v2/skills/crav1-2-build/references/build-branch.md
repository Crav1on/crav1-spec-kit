# branch: build every open task of a branch

`/crav1-2-build build-branch <slug> [<branch>]`. Every open task of one branch, one after another, each in a fresh worker. Never merges.

## 1. The plan

`build next <slug> [branch <name>]` (read-only). Print it as it is: the ready tasks in order, the built ones, and the `Waiting:` lines.

- **Context line.** Below the floor, say in one line that tasks must be smaller for this setup and offer `build split` for the big ones first.
- **Too big.** A task under Waiting as "too big" is not built; offer `build split <slug> <T> into "<label>" "<label>"`.
- **New branch.** When the branch is marked `new`, make it first with `ship branch <slug>` (preview, its own yes). When the name is not `feat/<slug>`, say so and stop: offer `launch-build`, which records it.
- **Someone else's branch.** A task that waits "started by <person> on <branch>", or "claimed by <person>", is theirs. Name who, and offer two ways: switch to their branch and work with them, or make your own branch for other tasks. Do not open, merge or edit their pull request. Another branch's tasks are never built here.

## 2. Claim and start

1. `claim take <slug> branch <name>`: preview, one yes, then with `yes`.
2. One start yes: "Build every open task on <branch>, in this order?" with the handles in order. **Yes, build them (Recommended)**, **Change**, **Stop**. This yes covers each worker's commits on this branch; it never covers a push, a pull request or a merge.

A live task waits under `build next` as "needs the live yes": run its dry run, show it, ask the live yes, and only after it `build live <slug> <T> approve yes` (the event is the recorded stamp).

## 3. One task at a time

For each task, in the order the engine gives:

1. `build handover show <slug> <T>` (read-only): the task card, then only the handovers this task depends on.
2. Start one fresh `crav1-2-build-task-agent` worker with only: the slug, the task id and handle, the branch, `repo <name>` when the code is beside the kit, that handover text, and the resume word (`start`, or `fix`, `ready`, `stop` on a resume).
3. Keep one line: `T3 built (abc1234)` or `T4 stopped: needs_fix`. Nothing else of its output stays in this chat.
4. `build next <slug> branch <name>` again, so the order and the waits stay the engine's.

Never build a task in this chat. Never run two tasks in one worker. Never pass a worker this chat.

## 4. Stops

Stop the walk only at a real stop and show the task's line and its first `left` line:

- `needs_yes`, `needs_fix`: ask the user (a fix, a yes, or stop).
- `needs_ready`, `needs_dependency`, `blocked`, `failed`: say what it waits on; the walk ends here.
- `permission_refused`: show the exact command; the user runs it or allows it.
- `overrun`: offer `build split <slug> <T> into "<label>" "<label>"` and say that nothing is compacted.

**Resume.** Run `build next <slug> branch <name>` again. It shows the built and stopped tasks from the log and a stopped task's first `left` line as its resume line. The next worker starts from the branch's commits and the handovers, with the resume word.

## 5. After the last task

1. Push through `/crav1-2-commit and-push`, then the pull request through `/crav1-2-ship open-pr`, each with its own preview and yes.
2. `build result <slug> branch <name> no-run`: preview, one yes, then with `yes`. It records the pull request and releases the claim.
3. Print the walk's lines, one per task, then the engine's `Run next:` and `Waiting:` lines as printed.

Each task ticked when its verify row said verified. After the merge, `/crav1-2-ship merge-pr` ticks what is still unticked as the safety net and runs the shared close-check.
