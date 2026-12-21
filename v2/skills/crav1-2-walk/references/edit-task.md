# edit-task

`/crav1-2-walk edit-task <slug>` adds the tasks you say in chat to a slice. Tasks can be said in chat ("add a task to write the runbook after the import"). Turn each one into an engine call; never edit `tasks.md` by hand. A hand edit to that view goes through the hand-edit rules.

1. For each task, keep the owner's own words as a short one-line label.
2. Order: when a task waits on another of the slice, add `after <T>` with the task's handle (`T1`) or id. Only tasks that already exist in the slice can be named.
3. Preview each one:

   `task-add <slug> "<label>" [after <T>...]`

4. Show the previews together and ask one closing yes for all of them. On yes, run the same words with `yes` added at the end, in the order shown.

The engine appends `task.created` (and `slice.created` first, when the slice has no record yet) and rebuilds `crav1/specs/<slug>/tasks.md` from the log. It refuses a label the slice already has (naming the task), a task in `after` that does not exist, and an order with a cycle. No branch is made here: the branch comes from `ship branch` or `ship pr`.
