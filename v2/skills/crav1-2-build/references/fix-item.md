# fix-item: close verify gaps one at a time

`/crav1-2-build fix-item <slug> [<T>]`. One gap, one fresh worker. It runs the `verify fix` read; the rest of the fix is the same as before.

## 1. The queue

`verify fix <slug> [<T>]` (read-only) prints the fix queue in inner-loop order: verify failed, then claimed done, unverified, then stopped. A not built task goes to build and acceptance with no task goes to the plan; neither is in the queue. With no task it takes the next item `F1` and lists the rest as `F2`, `F3`. A named task outside the queue gets the line saying where it belongs: print it and stop.

The engine refuses a base branch. Print the refusal; the fix starts on a work branch (`ship branch <slug>`, through `/crav1-2-ship`).

## 2. One fresh worker per gap

Start one fresh worker through the host's sub-agent facility. Give it only: the slug, the task handle, the branch, `repo <name>` when the code is beside the kit, the item block `verify fix` printed, and the text `build handover show <slug> <T>` prints. The worker:

- confirms the before-state: reruns the row's evidence once and quotes the failure;
- makes the smallest fix only: never edits `spec.md`, never weakens the failing check, no unrelated refactor;
- reruns the same evidence and the repository tests in the same turn;
- commits only the files it changed with `ship commit <slug> files <path>... message "<text>" tasks <T> handover-file <path> yes` (never on a base branch, never a push);
- returns a status and the five-field handover; `checked:` names the evidence and the result before and after.

One item per worker and per turn, unless one cause covers several rows: then say which rows, and the worker fixes them together.

## 3. Record and end

1. `build handover check <path>`.
2. Show one line (`T3 fixed: verified`, or `T3 still failing`), then the preview of `verify record <slug> <T> verified|failed how "<the same evidence>"` and one yes.
3. Never tick here: a task is ticked only after its pull request merges (`build tick <slug>`).
4. End with `/crav1-2-build fix-item <slug>` when the queue has more, else `verify next <slug>`; print its `Run next:` as it is.
