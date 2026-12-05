# From a spec to a plan

Kit not in this project yet? [Install first](install.md) (Cursor and Claude Code; the slash commands match, the files do not). After a Cursor plugin install, the short command loop is [plugins/crav1/README.md](../plugins/crav1/README.md). Claude Code has no plugin.

Use this when `spec.md` is accepted. The plan is two files in the spec folder, `plan.md` (how: constraints, approach, files, linter, risks, trace) and `tasks.md` (small tasks you can test one at a time). They are in git so teammates and later chats see them. The host plan UI is not a substitute.

## First prompt

New chat. Strong reasoning model.

```text
/crav1-plan-from-spec
@docs/specs/<slug>/

The spec is accepted. Write plan.md and tasks.md. Do not write code.
```

## Steps

| Step | You | Agent |
| --- | --- | --- |
| Built pieces (partial slices) | For each built piece: finish the gap, add a verify test, or leave it | When the spec is partial or `## In the code` names paths, reads that repo and branch first. A piece that already matches v0 is marked already there and is not a choice. A piece you leave gets one line under `## Left as committed` and no task |
| Plan | When a leftover might be current work or later, answer `current` or `later` in one batch | Writes `plan.md` and `tasks.md`. Each task row names its check before any code: `(verify: <kind> — <named check>) (spec: …)`. Each question you kept open becomes its own entry under Risks. One that blocks some current tasks says `kept open; blocks T2, T4 until resolved.` One that blocks no current task gets `Blocks: none` and does not say "do not implement until resolved". Only a question with no `Blocks:` line keeps that phrase. Stale research findings are listed under Risks and do not block |
| Linter | When the plan says there is no linter for the code the tasks touch: add one, or go on without | `## Linter` names the repo's linter or checker. When there is none, the plan stops before Build until you choose. It does not install one |
| Review (optional) | `/crav1-review-plan` | Starts the `crav1-plan-reviewer-agent` subagent. Numbered findings `P#` in chat. Writes nothing |
| Tighten (optional) | `/crav1-tighten-plan`, then one card: `yes (Recommended)`, or type changes on that card, for example `Retry path (P1) keep` | Patches only the picked issue in `plan.md` or `tasks.md`. Since 1.145.0 the reply prints a findings table (id, issue, options, recommendation) immediately before that card. The card names each item, for example `Tasks miss the 400 path (P4): add a test`. It does not say `table above` unless that table is in the reply. The card is not asked without the table. An item you do not mention keeps its recommendation. There is no Edits choice (1.130.0). A finding about the spec goes back to `/crav1-tighten-spec` |
| Accept | Read `plan.md` and `tasks.md`. Edit them if needed. Say they are accepted | — |

Treat the plan as a design review. Wrong files, missing constraints, and oversized tasks are cheaper to fix here than after a large diff. A task that cannot be verified is not ready to build.

On a `spec/<slug>` branch, do not build. Merge that branch first, then `/crav1-create-feature-branch` to `feat/<slug>`.

## What gets written

- `docs/specs/<slug>/plan.md` and `tasks.md`. `/crav1-plan-from-spec` ends a task line with `(after: T1)` when the task needs an earlier one done first. Optional `(step: 1)` links a task to an Approach step, and optional `(map: feat/cancel-refund)` puts that task on another branch (1.128.0). Leave both off for one branch per step.
- On `spec.md`, `Blocks: T#` under a kept-open question that blocks some of the new tasks, and `Blocks: none` under one that blocks no current task, written by `/crav1-plan-from-spec`. The risk line for `Blocks: T2, T4` is `kept open; blocks T2, T4 until resolved.` When current work blocks the whole slice, the plan writes `- Blocks: whole slice` and the risk line `kept open; blocks the whole slice until resolved.` A `Blocks:` line wins over that Risk wording. Only a question with no line keeps "do not implement until resolved". Since 1.137.0 a missing line holds `T#` ids named in the question, and holds the whole slice only when no task is named and resolve-open-questions has never been recorded.
- `/crav1-review-plan`: one `Reviewed: <date>, P# open: <n>` line under the plan title. Since 1.202.0 `<n>` is the `open` value from `plan_check.py open-count --review <file>`. `/crav1-tighten-plan` lowers `<n>` with `reviewed --items`, which counts the items file.
- Since 1.159.0 `/crav1-plan-from-spec` and `/crav1-tighten-plan` print computed output from one script, `scripts/plan_check.py`: the dependency waves (`order`), the plan-from-spec recap and its one Next line (`recap`), the tighten-plan index, counts and empty-queue Next line (`queue`), the findings table with its card (`batch`), and the Reviewed line (`reviewed`). The wording is the same as before. The assistant still picks the findings and their options. Since 1.223.0 the batch card's question names the findings (`Tighten-plan batch: apply both recommendations (P4 and P7)?`, or the name and code for one), and the card's options are printed with capitalised labels, **Yes, apply both (Recommended)** first, then **Not now**.
- Since 1.176.0 `/crav1-plan-from-spec`, `/crav1-review-plan` and `/crav1-tighten-plan` end with Run next: a plain label on its own line, then the command alone in its code span, such as `Review the plan, which is written and not reviewed yet:` above `/crav1-review-plan <slug>`. There is no `Next:` line. Since 1.223.0 the plan reviewer's own reply ends with its issues list too, with no `Next:` line or next-step sentence of its own, so the review shows one Run next. A spec finding that is already patched, dropped or kept no longer sends you back to `/crav1-tighten-spec`. A `## Linter` section that names a tool, or records going on without one, counts as named even when another line says there is no linter for part of the code.
- Matching OpenSpec export files, only when those already exist.
- Tighten-plan: only the picked issue.

Not written: other `spec.md` lines, application code, any linter install. These marks feed [Tasks ready to build](from-tasks-ready-to-build.md); see [Readiness marks](concepts/data-layout.md#readiness-marks).

## One spec, several branches (1.64.0)

When the spec's work sits on several branches (its `Synced at` lines, its Match `Branch:` list, or task `(branch: …)` parts), `/crav1-plan-from-spec` reads every one of them in the Built pieces step without checking any out, and labels a piece that only exists on an unmerged branch `only on feat/orders-retry, not merged`. A task that finishes or tests such a piece ends with `(branch: feat/orders-retry)`; with the repo too when the spec spans repos (`(branch: orders-api feat/orders-retry)`). Code in another repo is read from `../<repo>`.

`/crav1-tighten-spec` reads the same branches. A yes on "write the branch onto the spec?" adds a `Branch:` line in sorted place (1.86.0) instead of replacing the list. A listed branch that is gone and was never merged is offered `(dropped)`; a deleted branch whose work is already in the base is reported as `merged, branch deleted` and isn't offered.

## A yes before something is applied (1.141.0)

A constraint such as `The partner gives a yes before the CI build policy script is applied.` becomes an item under `## Approval needed`, with `Person:` and `Holds:` for the tasks that do that work. `/crav1-plan-from-spec` writes the item. It does not write `Approved:`. An earlier quote is not a yes. Record that later with [Record a person's yes](from-record-approval.md).

## A slice with a user-facing UI (1.211.0)

Before any file, `/crav1-plan-from-spec` runs the UI gate. A slice with screens is designed first with [`/crav1-design-ui`](from-design-ui.md), and each screen is signed off with `/crav1-record-approval`. When no screen has its yes, the plan stops before writing `plan.md` or `tasks.md`, and Run next names `/crav1-design-ui` and `/crav1-record-approval`. When some screens have it, the plan covers only those and names the others as waiting. It reads `ui/design.md` and `ui/experience.md`, never the mock under `ui/mock/`. Each UI check becomes a task with `(verify: ui — <named check>) (spec: ui/experience.md S1-C1)`. A slice with a `UI: none (<reason>)` line, or with no screen in the spec, has no UI step. `/crav1-review-plan` files a finding when the plan ignores the approved UI files: a check with no task, a task for a screen with no yes, or the mock used as a plan input.

## A wait on another pull request (1.201.1)

A task that should start only after another pull request merges, and that pull request has no task of its own, carries `(after: PR 87)`. When the task text says `after PR 87 merges` and the mark is missing, `plan_check.py order` names the line. On yes, `plan_check.py after-pr --root <spec-folder> --yes` writes the mark. Since 1.223.0 a done task is never named: a ticked task, or a task whose own pull request is recorded merged (`(PR n, merged)` on the task line or on its branch's Match line), waits for nothing. Under a named line, one line says which done tasks were skipped and which pull requests already merged, for example `Done, so not checked: T1 (ticked), T2 (PR 91 is merged).`, so the card that offers the mark says it too. When `build-map.md` exists, writing the mark rebuilds it in the same run, and so does the recap (and the tighten-plan empty queue) when a plan edit changed any `(after: …)` mark against the committed `tasks.md`, with the line `Rebuilt build-map.md: the (after:) marks in tasks.md changed.` The map never shows a branch as ready with no wait after its waits moved (1.223.0).

## Host setup tasks (1.115.0)

A requirement that is a host setting with no file in the repo (a branch policy, required build, reviewers, an approval, a variable group) becomes its own task marked `(host setup)`, verified by reading the live setting back. Pipeline YAML and infrastructure as code stay ordinary tasks. See [Set up a host setting](from-host-setup.md).

Since 1.221.0 a manual or secret task, or a host setup task with a hands-on step, gets its guided steps written under the task line in the same yes: setup (where to connect), a pre-check, the action, what to wait for, how to verify, and the command that resumes the walk, each with a short why and a read-only check where one exists. The [build walk](from-build-walk.md) shows them one step at a time.

## After

See which tasks are ready, any time: `/crav1-tasks-ready-to-build`. Then build one task, or several: [Build tasks](from-plan-to-build.md).

Reference pages: [plan-from-spec](reference/skills/crav1-plan-from-spec.md) · [review-plan](reference/skills/crav1-review-plan.md) · [tighten-plan](reference/skills/crav1-tighten-plan.md)

The run ends as [How a run ends](reference/run-ending.md) says: Run next, never a `Next:` line (1.176.0, 1.177.0), `Waiting:` only when a step is blocked, and `Uncommitted:` when files changed and are not committed.


## Claimed tasks (1.151.0)

A task listed in `docs/specs/<slug>/claims.md` as `In progress:` is left unchanged: no renumber, reorder, rewrite, or removal. Other tasks may change. After writing `tasks.md`, the plan step preserves those lines and says once which claimed tasks were kept.

Since 1.212.0 an edit approved on a card stays (`--approved <T#>`).

## 1.218.0 changes

The plan gets a `Checks:` line: the test command, the folder it runs in, and what must run first, for example `Checks: npm test; in: services/orders; setup: docker compose up -d db`. The build walk runs it after merging the base into a branch, and verify runs it first.
