# Approval holds

Read this when a spec has `## Approval needed`, or when a task is waiting on a person.

An item under `## Approval needed` names the person (`Person:`), what they approve, and the tasks it holds (`Holds: T2, T4`). It is not an open question. `Blocks:` does not apply.

- No matching `Approved:` line: those tasks are **Waiting**, `approval "<item>" Waiting for <who>`. Who is `Person:`. When that line is missing, nobody is named: the line says `approval "<item>" Nobody is named to give it yet.` (1.170.0), and the task still counts.
- `Holds: none` holds no task.
- No `Holds:` line: hold the `T#` ids in the item text that exist in `tasks.md`. The reason stays recorded when `Holds:` is written.
- A `Holds:` line that is neither tasks nor `none` holds nothing. Do not hold the whole slice.
- A matching `Approved:` line (same person) clears the hold. The item stays. The line stays.
- A task that waits on a held task is held too, `held, waits on T#`. Who is the person on the item.

- An `Approval implied:` or `Approval skipped:` gate note under `## Trace` that names the task releases its hold (1.219.0). The item and its lines stay.

**Gate (1.219.0).** When a held task is the one the user asked to build, read `crav1-docs/reference/gate-skip.md` and run its check with `--gate ready --task T<n>`: a test-only, docs-only or chore-only change is an implied approval, and any other change gets one card, **Wait for the approval** or **Skip it, with a reason**. A skip is always recorded with its reason in the spec Trace; never a silent skip.

Other tasks still start. The result is `ready-partial` when some can start and some are held, and `not-ready` only when nothing can start. The ready check does not tick the task. A live `apply` still needs the user's own yes in that build run.

When Python runs, `scripts/approval_needed.py <spec.md-or-spec-folder>` (skill `crav1-record-approval`) prints the items. A folder uses `<folder>/spec.md`. A missing file is a one-line error and a nonzero exit. `walk_progress.py readiness --root <spec-folder> --vendor copilot` applies them. `task_order.py` lists the same tasks under Waiting on approval.
