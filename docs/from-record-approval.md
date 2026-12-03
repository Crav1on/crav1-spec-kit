# Record a person's yes

Kit not in this project yet? [Install first](install.md) (Cursor and Claude Code; the slash commands match, the files do not).

Use this when a named person has already said yes to something an Approval needed item is holding, and you want that yes written down. Since 1.144.0 a named spec is resolved with `--root docs/specs`, and `show` and `write` pass every flag those commands require. The interpreter is [Running a kit script](reference/running-scripts.md). The command shows the line, the constraint, and the tasks it unblocks. It writes only after you accept in this run. An earlier quote does not count by itself.

## First prompt

```text
/crav1-record-approval

Person: the partner
Source: https://github.com/example/widgets/pull/12#discussion_r9 2026-10-02
Quote: "Yes, apply the policy."
```

Name the spec when more than one is open (`@docs/specs/<slug>/`). Name the item by its first words when the person has more than one.

## Steps

| Step | You | Agent |
| --- | --- | --- |
| Quote | Give the person, the source, its date, and their words | Shows the `Approved:` line, the constraint that still asks for the yes, and the tasks it unblocks |
| Accept | `accept`, or stop | `accept` writes the line. Stop writes nothing. A quote that already says yes is not acceptance |

The source date stays the date on the quote. The accepted date is today. Both stay on the line.

## What gets written

One line under that item in `docs/specs/<slug>/spec.md`:

```text
- The partner approves applying the CI build policy.
  - Person: the partner
  - Holds: T4
  - Approved: the partner, 2026-10-02, https://github.com/example/widgets/pull/12#discussion_r9, "Yes, apply the policy." (accepted by Alex 2026-11-12)
```

## A UI screen (1.211.0)

[`/crav1-design-ui`](from-design-ui.md) writes one item per screen, such as `UI screen Orders list (S1): the product owner approves ...`. When the person signs off more than one screen, name the item by its first words, `UI screen Orders list (S1)`. A screen whose item carries `Cleared: <date>, material change: <why>` needs a new yes: the old `Approved:` line stays and no longer counts, and the new line goes below the `Cleared:` mark. After a screen's yes, Run next is `/crav1-plan-from-spec <slug>`, since the plan can now cover that screen.

The item, the constraint, and any `Asked:` or `Pending:` line stay. Nothing is sent. The task is not ticked. A live `apply` still needs your own yes in the build run.

## After

Run next, with the reason "that approval is on record and the task can start" and the command `/crav1-build-tasks T4` alone in its code span (1.200.0). When a mark was written: `Uncommitted: 1 file; commit with /crav1-finalize-commit when ready.`

Reference page: [record-approval](reference/skills/crav1-record-approval.md)

## 1.219.0 changes

Every place the kit stops your work for an approval uses one gate: the merge (including a spec Constraint that names an approver), verify, the ready check and the build walk. `scripts/gate_skip.py` in this skill classifies the change from its changed paths. A test-only, docs-only or chore-only change is an implied approval, said as `Approval implied: test-only change (T69)`. Any other change gets one card: **Wait for the approval** or **Skip it, with a reason**. A skip takes a short typed reason and is recorded in the spec Trace and on the merge line, never silently. An empty reviewer list is not a pass when a spec Constraint names an approver, and the run says so. A recorded skip releases the hold on its tasks; it is not an `Approved:` line, so a later real yes is still recorded here. See [Approval gates](reference/gate-skip.md).

A hold must name a real task (1.219.0). Adding an Approval needed item refuses a hold on T9 when `tasks.md` has no T9, with `T9 is not a task in tasks.md. A hold must name a real task: T4, T5.`, and writes nothing. A `Holds:` line already in the spec that names a missing task holds nothing, and the report lists it under `problems`.
