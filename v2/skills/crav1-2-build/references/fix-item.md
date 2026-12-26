# fix-item: take the fix queue one item at a time

`/crav1-2-build fix-item <slug> [<T>|<NM-xxxx>]`. One fix word for verify gaps and nominated items. One item, one fresh worker. It runs the `verify fix` read.

## 1. The queue

`verify fix <slug> [<T>|<NM-xxxx>]` (read-only) prints the fix queue in this order: failed tasks, then tasks claimed done but unverified, then stopped tasks, then the open nominations, oldest first (a bug, a change, a finding, a thread or a small fix; `nominate list <slug>` lists them). A not built task goes to build and acceptance with no task goes to the plan; neither is in the queue. With nothing named it takes the next item `F1` and lists the rest as `F2`, `F3`. A named task outside the queue gets the line saying where it belongs: print it and stop.

The engine refuses a base branch. Print the refusal; the fix starts on a work branch: `build start-branch <slug> fix` offers `fix/<slug>` (on `release/<x>` it is made from, and goes into, `release/<x>`).

**A nominated bug with no confirmed cause** is not fixed yet: its `Run next:` names `build cause`. Read `references/root-cause.md` only then, and follow it. A nomination fixed in steps is built as its tasks: `build-branch`.

## 2. One fresh worker per item

Start one fresh worker through the host's sub-agent facility. Give it only: the slug, the item handle, the branch, `repo <name>` when the code is beside the kit, the item block `verify fix` printed, and, for a task, the text `build handover show <slug> <T>` prints. The worker:

- confirms the before-state: reruns the evidence once and quotes the failure (for a nomination, reads the cited thread, finding or note and quotes it);
- makes the smallest change that removes the confirmed cause: never edits `spec.md`, never weakens the failing check, no unrelated refactor; a full fix adds the regression test the item names;
- reruns the same evidence and the repository tests in the same turn;
- commits only the files it changed with `commit <slug> files <path>... message "<text>" tasks <T> handover-file <path> yes` (never on a base branch, never a push);
- returns a status and the five-field handover; `checked:` names the evidence and the result before and after.

One item per worker and per turn, unless one cause covers several rows: then say which rows, and the worker fixes them together.

## 3. Record and end

1. `build handover check <path>`.
2. A task: show one line (`T3 fixed: verified`, or `T3 still failing`), then the preview of `verify record <slug> <T> verified|failed how "<the same evidence>"` and one yes.
3. A nomination: show one line (`NM-1JA6 fixed (abc1234)`). Never close it yourself: it closes only through the shared close-check (2.0.0-alpha.38), once every task that links it (`/crav1-2-walk edit-task <slug>` with `links NM-1JA6`) is both verified and merged.
4. The tick comes with the verify row: `verify record ... verified` ticks the task (2.0.0-alpha.38). Never run `build tick` here; it is the merge safety net.
5. End with `/crav1-2-build fix-item <slug>` when the queue has more, else `verify next <slug>`; print its `Run next:` as it is.
