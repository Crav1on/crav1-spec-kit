# A task-changing fix's own card

Read this only when the next card is for a `P#` with `changes_tasks` (a fix that adds, removes or reorders tasks). Every other finding skips it, so the common case costs nothing.

**Loop check before the card (1.225.0).** Give the row `choices` in the items file, best first. Each choice has `label`, `text`, and its edits: `task_lines` (whole task lines, a new `T#` or one replacing the same `T#`) and `drop_tasks` (ids to remove). Then run:

`<interpreter> -X utf8 scripts/plan_check.py loop-card --root <spec-folder> --items <file> --id <P#> --vendor copilot`

Pick the interpreter as `crav1-docs/reference/running-scripts.md` says. It applies each choice to a copy of `tasks.md` in memory and runs the same branch-loop check the build map uses. It writes nothing.

- Ask the card from its `options`, in that order. The first is the recommended one; its label already ends in ` (Recommended)`.
- When `branch_loop` is set, print that one line under the card's background, as it is. The choice that would make branches wait for each other is left out, and the next best is recommended.
- A card keeps at least two options. When only one choice is left, the script adds `Keep the tasks as they are`.
- When `checked` is false (the row has no `changes_tasks`, or no `choices`), ask the card as before.

The check at save (`plan_check.py order --vendor copilot`) stays as it is. To see the order a choice would give, `plan_check.py order --root <spec-folder> --tasks <candidate> --vendor copilot` reads a candidate file instead of `tasks.md`.
