# crav1-plan-from-spec: build details from a linked note (1.226.0)

Read only when an `Answered:` line in `spec.md` names a note (`docs/notes/…` or `docs/research/…`), or when `plan_check.py lint --vendor copilot` prints a `Linked note` or `Spec line` line that points here (as it does in `/crav1-tighten-plan`, where each such line is one **plan** finding).

The spec keeps its one-line constraint. The fix's build details, how it is built, what it costs and how it rolls out, go in the matching plan task, and that task names the note. They are never copied under the spec line, and the spec is not edited for them.

1. Run `<interpreter> -X utf8 scripts/linked_notes.py find --root <spec-folder>` (interpreter as `crav1-docs/reference/running-scripts.md` says). From `/crav1-tighten-plan`, run skill `crav1-plan-from-spec` `scripts/linked_notes.py`. It reads only the notes that an answered question links, and only their How, Cost and Rollout sections. Do not open the note yourself.
2. For each entry in `notes`, pick the task that does the work the question or constraint names, and put its `task_lines` under that task line in `tasks.md`, as they are: a `From note:` line, then `How:`, `Cost:` and `Rollout:` lines for the sections the note has. Shorten a line only to keep it to the build detail. Add nothing the note does not say. When no task does that work, say so in one line and leave the details out; do not add a task for it.
3. A note that is missing is one plain line from the script, `Linked note <path> is missing; the task keeps the spec line only.` Say that line and go on.
4. After writing, run `scripts/linked_notes.py check --root <spec-folder>`. It names a linked note no task names, and a spec line that has build detail under it. Fix the plan task; never move detail into the spec.
