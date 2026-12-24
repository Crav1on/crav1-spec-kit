# edit-task

`/crav1-2-walk edit-task <slug>` adds the tasks you say in chat to a slice, or changes a task it already has. Tasks can be said in chat ("add a task to write the runbook after the import", "T3 waits on T1 and T2": `after T1 T2`, since a new `after` replaces the task's waits, so name every one). Turn each one into an engine call; never edit `tasks.md` by hand. A hand edit to that view goes through the hand-edit rules.

1. For a new task, keep the owner's own words as a short one-line label. For a change, name the task by its handle (`T1`) or id instead of a label.
2. Order: when a task waits on another of the slice, add `after <T>` with the task's handle (`T1`) or id. Only tasks that already exist in the slice can be named. A task of a later spec step may wait on a whole earlier step: `after S1` waits on every task of S1. Add a wait only when the work really needs the other task first; never infer one from the order.
3. Fields, only when the chat says them:
   - `step <S#>`: the spec step the task builds.
   - `covers <ids>`: the spec item ids or step ids it proves, as in `covers AC1,AC2`.
   - `checks <words>`: how it is checked, from `unit`, `integration`, `e2e`, `lint`, `typecheck`, `manual` and `host-setup`. `manual` makes it a guided task (steps a person follows), `host-setup` a host-setup task. There is no other kind word.
   - `files <globs>`: where in the code repo it builds, as in `files src/feed/*.py`.
   - `links <handles>`: the security finding (`FN-1JA6`) or bug nomination (`NM-1JA6`) the task fixes. The shared close-check closes it once every linked task is verified and merged.
4. Preview each one:

   - Add: `task-add <slug> "<label>" [after <T|S#>...] [step <S#>] [covers <ids>] [checks <words>] [files <globs>] [links <handles>]`
   - Change: `task-add <slug> <T#> [after <T|S#>...] [step <S#>] [covers <ids>] [checks <words>] [files <globs>] [links <handles>]`

5. Show the previews together and ask one closing yes for all of them. On yes, run the same words with `yes` added at the end, in the order shown.

Adding appends `task.created` (and `slice.created` first, when the slice has no record yet). Changing appends `task.changed` with only the options said; every field not said stays as it is, and a new `after` replaces the task's waits. Either way the engine rebuilds `crav1/specs/<slug>/tasks.md` from the log. It refuses a label the slice already has (naming the task), a handle or id that is not an active task of the slice, a change with no option, a task in `after` that does not exist, and an order with a cycle. A label is not renamed here. No branch is made here: the branch comes from `ship branch` or `ship pr`.
