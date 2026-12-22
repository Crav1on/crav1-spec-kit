# check-plan

`/crav1-2-review check-plan <slug>` runs the independent plan reviewer on a 2.0 spec's plan and tasks against the spec. Follow `references/run.md` with the word `check-plan`. Engine: `critique packet|record check-plan <slug>`.

The target is a spec; a design topic, a change or the system notes is refused. When the spec has no `plan.md`, the packet step says "no plan exists yet", builds nothing and writes nothing; print its `text` and `ending` and stop. Do not invent a plan.

The reviewer is the agent `crav1-2-plan-review-agent`. It reads only its packet (the spec's lines, the plan's lines and the tasks from the log) and:

- traces every acceptance check to a task and every task to the spec;
- calls a task the spec does not ask for scope drift;
- names a defect in the spec with `where` naming `spec.md`, and does not fix it in the plan;
- marks a finding that must be settled before planning goes on with `blocks: plan`.

A finding with `blocks: plan` opens one question on the spec that names the finding's handle, and holds the whole spec through its hold, so the plan waits until the question is answered. The tasks in the packet carry their `step`, `covers`, `checks` and `files` (since 2.0.0-alpha.36). The ending names the spec's walk; the walk's `review-plan` takes the findings one at a time.

Options: `strike` (`references/run.md`), `bring-back` and `keep-review`.
