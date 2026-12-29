# build-task: build one task

`/crav1-2-build build-task <slug> <T>`. One task, one fresh worker.

## 1. Is it ready?

`build next <slug> task <T>` (read-only). It refuses a task that is not ready and says what it waits on; print that and stop.

- **Context line.** When it prints `Context: ... below the floor`, say in one line that tasks must be smaller for this setup, and offer `build split <slug> <T> into "<label>" "<label>"` before building.
- **Too big.** A task listed under Waiting as "too big for this setup" or "too big for the last worker" is not built here; offer `build split`.
- **Held for approval.** When the change implies the approval (tests, docs or chores only), `build next` records it itself, once, and says `Approval implied: <kind> change (T<n>)`; that releases the hold, and there is nothing else to run. Any other change stays held and shows one card, **Wait for the approval (Recommended)** or **Skip it, with a reason**; a skip is `record-approval <slug> gate walk skip reason "<reason>"` with the user's typed reason, through `/crav1-2-walk record-approval`. Never a silent skip.
- **New branch.** When the branch is marked `new`, make it first with `ship branch <slug>` (preview, its own yes). When the name `build next` gives is not `feat/<slug>`, say so and stop: offer `launch-build`, which records it.

## 2. Claim it

`claim take <slug> branch <name> tasks <T>`: preview, one yes, then the same words with `yes`. Another person's claim is refused with their name and until: print it and stop.

## 3. A live task

A task that runs a live step (a script against a real system) is marked with `build live <slug> <T> mark` and waits under `build next` as "needs the live yes". Then:

1. Run the script's dry run and show what it would do.
2. Ask the live yes: **Yes, run it live (Recommended)**, **Change**, **Stop**.
3. Only after that yes: `build live <slug> <T> approve yes`. The event is the recorded stamp.
4. Start the worker; it does the live step.

No dry run, no live yes. Never approve before the dry run was shown.

## 4. One fresh worker

`build handover show <slug> <T>` (read-only) prints the task card (covers, checks, files, waits, the spec lines it covers, and the root-cause line for a task cut from a bug), then the handovers this task depends on. A card that says `Not built here` (a guided task) is not given to a worker: print that line and follow `references/guided.md`. A card with `checks: host-setup` goes to the worker as any task, then follows `references/host-setup.md` for the live yes and the check. Otherwise start one `crav1-2-build-task-agent` worker and give it only:

- the slug, the task id and handle, the branch, and `repo <name>` when the code is beside the kit;
- the text `build handover show` printed, as it is;
- the resume word: `start` for a new task, `fix` after needs_fix, `ready` after needs_ready, `stop` to wrap up.

The claim yes covers the worker's commits for this task (`commit ... yes`, never on a base branch, never a push). Do not build in this chat, and do not start a second worker while this one runs.

## 5. Report

Keep one line from the worker's status block: `T3 built (abc1234)` for `done`, else `T3 stopped: <status>`. Print the line, nothing more of its output.

- `done`: the task verifies itself, with no card (2.0.0-alpha.38, owner decision point 10). `verify after-build <slug> task <T>` (read-only) prints its proof line from `covers`; verify it in one fresh worker as `/crav1-2-verify verify-tasks` does, then record the row at once with `verify record <slug> <T> verified|failed how "<evidence>" yes`. A verified row ticks the task. A failed row prints the engine's `Told:` line with `/crav1-2-build fix-item <slug> <T>`. Then offer the push through `/crav1-2-commit and-push`, then the pull request through `/crav1-2-ship open-pr`, each with its own preview and its own yes.
- `needs_yes`: a named person's yes is not on record. The task is waiting, not blocked. Run `build stop <slug> <T> reason needs_yes handover-file <path> role "<role>"` and show its Approval needed item card: **Write the item (Recommended)** (`item write`) or **Leave it** (`item leave`). Then run the same words with the choice and `yes`. Never record the yes here and never write `Approved:`. Print its Waiting line and its Run next: record-approval, or the request draft when the item is left.
- `needs_fix`, `needs_ready`, `needs_dependency`, `blocked`, `failed`: show the first `left` line (`build next <slug>` prints it as the resume line) and ask the user what to do.
- `permission_refused`: show the exact command the worker names; the user runs it or allows it.
- `overrun`: offer `build split <slug> <T> into "<label>" "<label>"` and say that nothing is compacted.

## 6. After the merge

The task ticked when its verify row said verified. `/crav1-2-ship merge-pr` ticks what is still unticked as the safety net, releases the finished claim and runs the shared close-check. Never run `build tick` before the merge.
