# Approval gates: implied, wait, or skip with a reason (1.219.0)

One rule for every place the kit stops your work for an approval: the merge (a spec Constraint that names an approver, or an Approval needed item on the pull request's tasks), verify, the ready check, and the build walk's stops. Read this page only when such a gate triggers, never up front. The script is `scripts/gate_skip.py` in skill `crav1-record-approval`; run it as [running-scripts.md](running-scripts.md) says.

## 1. Check

```text
<interpreter> -X utf8 <skill crav1-record-approval>/scripts/gate_skip.py check --root docs/specs/<slug> --gate <merge | verify | ready | walk> --task T<n> --code-repo <code checkout> --from <base> --to <head>
```

Pass each task the step covers as `--task` (repeatable), `--pr <n>` at the merge, and `--path <file>` instead of the git range when the paths are already known. At the merge, add `--reviewers <a,b>` (or `-` for none) and `--approved-by <name>` for each person who approved on the host. It reads only.

- `result: none`: no approval holds this step. Say nothing and go on.
- `empty_reviewers`: say that line plainly. An empty reviewer list is never a pass when a spec Constraint names an approver.
- `result: implied`: every changed path is tests, docs or chores (`test-only`, `docs-only`, `chore-only`, or a mix of those). That counts as the approval. Say its `line`, for example `Approval implied: test-only change (T69)`, and run its `record` command with today's date. No card.
- `result: ask`: any other change. Ask its one card.

## 2. The card

**Wait for <person>'s approval before <the step>?**

- **Wait for the approval (Recommended)**: nothing changes. The step stops as it always did, with its own Waiting line and `/crav1-record-approval` when the yes can be recorded.
- **Skip it, with a reason**: the user types a short reason. Run the `record` command with that reason and the user's name as `--who`, then go on.

Never skip silently. A skip without a typed reason is not a skip: ask for the reason.

## 3. Record

```text
<interpreter> -X utf8 <skill crav1-record-approval>/scripts/gate_skip.py record --root docs/specs/<slug> --gate <gate> --kind <implied | skipped> --reason "<short reason>" --task T<n> --who "<name>" --date <YYYY-MM-DD> --yes
```

It writes one line under the spec's `## Trace`, for example `- Trace: approval gate, merge — Approval skipped: partner A signed off in the call (T12), by person A, 2026-12-03.` That line releases the hold on the tasks it names: the ready check and the build walk no longer list them as waiting. The Approval needed item and its lines stay. Say its `line`.

## 4. The merge line

At the merge, `/crav1-merge-pr` reads every gate note for the pull request's tasks:

```text
<interpreter> -X utf8 <skill crav1-record-approval>/scripts/gate_skip.py merge-line --root docs/specs/<slug> --task T<n> --pr <n>
```

Its `why` goes on the PR record's merge line after the merge short sha, for example `- Ready: merged | 88c478c; Approval implied: test-only change (T69) | 2026-12-03 by merge-pr`, and in the run's merge report. A note recorded at an earlier gate (verify, the ready check, the walk) is carried to the merge line the same way.

A host's own required reviewers and branch policies are not this gate. The kit never bypasses them.
