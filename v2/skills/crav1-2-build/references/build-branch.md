# branch: build every open task of a branch

`/crav1-2-build build-branch <slug> [<branch>]`. Every open task of one branch, one after another, each in a fresh worker. Never merges.

## 1. The plan

`build next <slug> [branch <name>]` (read-only). Print it as it is: the ready tasks in order, the built ones, and the `Waiting:` lines.

- **Context line.** Below the floor, say in one line that tasks must be smaller for this setup and offer `build split` for the big ones first.
- **Too big.** A task under Waiting as "too big" is not built; offer `build split <slug> <T> into "<label>" "<label>"`.
- **New branch.** When the branch is marked `new`, make it first with `ship branch <slug>` (preview, its own yes). When the name is not `feat/<slug>`, say so and stop: offer `launch-build`, which records it.
- **Stacked branch.** A `Cut from:` line names the unmerged work branch a task needs and the merge order. Offer `ship branch <slug> from-branch <branch>` for it, and merge in that order.
- **Someone else's branch.** A task that waits "started by <person> on <branch>", or "claimed by <person>", is theirs. Name who, and offer two ways: switch to their branch and work with them, or make your own branch for other tasks. Do not open, merge or edit their pull request. Another branch's tasks are never built here.

## 2. Claim and start

1. `claim prune <slug>` (no card: it clears only finished claims and says `Cleared N finished claims`), then `claim take <slug> branch <name>`: preview, one yes, then with `yes`. The one claim holds every open task of the branch, and the event log records the run; commit and push it with the branch's first commit, so others see it.
2. One start yes: "Build every open task on <branch>, in this order?" with the handles in order. **Yes, build them (Recommended)**, **Change**, **Stop**. This yes covers each worker's commits on this branch, the automatic verify of the tasks built, then the push and the normal pull request (2.0.0-alpha.38). It never covers a merge.

A live task waits under `build next` as "needs the live yes": run its dry run, show it, ask the live yes, and only after it `build live <slug> <T> approve yes` (the event is the recorded stamp).

## 3. One task at a time

For each task, in the order the engine gives:

1. `build guard <slug> branch <name>`, then with `yes` under the start yes. It stops when someone else claimed or changed one of the run's tasks since the claim, and catches the branch up by merging origin in when it is behind, never a rebase; a conflict is a stop.
2. `build handover show <slug> <T>` (read-only): the task card, then only the handovers this task depends on.
3. Start one fresh `crav1-2-build-task-agent` worker with only: the slug, the task id and handle, the branch, `repo <name>` when the code is beside the kit, that handover text, and the resume word (`start`, or `fix`, `ready`, `stop` on a resume).
4. Keep one line: `T3 built (abc1234)` or `T4 stopped: needs_fix`. Nothing else of its output stays in this chat.
5. `build after <slug> <T> green|red|out-of-scope|push-rejected|conflict branch <name>` (read-only) decides fix, continue or stop. A red try is recorded first with `build stop <slug> <T> reason needs_fix`; a fair try is three attempts, then the run stops.
6. `build next <slug> branch <name>` again, so the order and the waits stay the engine's.

Never build a task in this chat. Never run two tasks in one worker. Never pass a worker this chat.

## 4. Stops

Stop the walk only at a real stop and show the task's line and its first `left` line:

- `needs_yes`, `needs_fix`: ask the user (a fix, a yes, or stop).
- `needs_ready`, `needs_dependency`, `blocked`, `failed`: say what it waits on; the walk ends here.
- `permission_refused`: show the exact command; the user runs it or allows it.
- `overrun`: offer `build split <slug> <T> into "<label>" "<label>"` and say that nothing is compacted.
- `build after` says stop: tests or lint red after a fair try, a change outside the task, a rejected push, or a sync conflict. `build guard` says stop: someone else claimed or changed a task, or the catch-up hit a conflict. A stop keeps your claim; release it only when you give the work up.

**Resume.** Run `build next <slug> branch <name>` again. It shows the built and stopped tasks from the log and a stopped task's first `left` line as its resume line. The next worker starts from the branch's commits and the handovers, with the resume word.

## 5. After the last task

The build verifies itself, with no card: the start yes covers it.

1. `verify after-build <slug> branch <name>` (read-only) lists the tasks just built that have no verify row yet, each with its proof line from `covers`.
2. Verify each one in a fresh worker as `/crav1-2-verify verify-tasks` does (its section 3), then record its row at once: `verify record <slug> <T> verified|failed how "<evidence>" yes`. A verified row ticks the task. Do not ask a card.
3. A failed task informs and does not stop: print the engine's `Told:` line, which suggests `/crav1-2-build fix-item <slug> <T>`. Never open a draft pull request for it.
4. `verify after-build <slug> branch <name>` again: once every row is recorded, it names `/crav1-2-commit and-push`, then `/crav1-2-ship open-pr`. Run both under the same start yes; show each preview in one line and go on. The pull request is a normal one.
5. `build result <slug> branch <name> no-run`, then the same words with `yes` under the start yes. It records the pull request and releases the claim.
6. Print the walk's lines, one per task, then the engine's `Run next:` and `Waiting:` lines as printed.

A guided task (`checks: manual`) waits in `build next` and is left out of the automatic verify: the build stops there without counting it as a failure, and the user ticks it (`references/guided.md`). A host-setup task is built by a worker; verify runs its read-only check only (`references/host-setup.md`).

Each task ticked when its verify row said verified. After the merge, `/crav1-2-ship merge-pr` ticks what is still unticked as the safety net and runs the shared close-check.
