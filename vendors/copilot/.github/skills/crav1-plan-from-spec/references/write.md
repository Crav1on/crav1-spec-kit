# crav1-plan-from-spec: writing tasks.md, Blocks lines, Left as committed

Read only when the pointer in `SKILL.md` sends you here. Moved word for word from `SKILL.md` in 1.86.4; the rules are unchanged.

## Left as committed

In `plan.md`: **Left as committed** — only when the user left a piece. One line per piece: `Left as committed: <piece>.` Omit the heading when nothing was left. A left piece has no task.

## Blocks lines

The one exception to leaving `spec.md` alone. Once `tasks.md` exists, every kept-open question gets one decision. Follow skill `crav1-add-to-spec`, `references/open-questions.md`. Do not change the question or its other lines. At most one `Blocks:` line; a new one replaces it. On a re-plan that renumbers tasks, replace the `Blocks:` lines this plan wrote.

- It blocks some of the new tasks: write `- Blocks: T2, T4`. Pick the tasks from the plan. Do not ask. The risk entry is the question's first sentence, then `kept open; blocks T2, T4 until resolved.` Do not write "do not implement until resolved" on that entry. When the risk does not repeat that first sentence, add `(question: <first words>)` so the link stays.
- It blocks no current task: write `- Blocks: none`, or `- Blocks: none (later phase)` when the reason is that short. Do not ask. The risk entry is the question's words, then `kept open; does not block the current tasks.` Do not write "do not implement until resolved" on that entry.
- You cannot tell whether it is current work or later: ask once, in one short batch, for every such question together. Not one question at a time. Each option is `current` or `later`, with no recommendation. `later` writes `Blocks: none` and the risk wording above. `current` writes `Blocks: T#` when it blocks some tasks, with `kept open; blocks T2, T4 until resolved.`, or `- Blocks: whole slice` when it blocks the whole current slice, with `kept open; blocks the whole slice until resolved.` A `Blocks:` line wins over Risk wording. Only a question with no `Blocks:` line keeps "do not implement until resolved".

A kept-open question with no `Blocks:` line holds the `T#` ids named in its text for `/crav1-tasks-ready-to-build`, and holds the whole slice only when no task is named and resolve-open-questions has never been recorded (1.137.0). `Blocks: none` blocks no task. Any `Blocks:` line wins over Risk wording. List each `Blocks:` line in the recap.

## Approval needed (1.141.0)

A constraint that a named person gives a yes before something becomes an item under `## Approval needed`. The shape is:

```text
- The partner approves applying the CI build policy.
  - Person: the partner
  - Holds: T4
```

Read `## Constraints`. A line like `The partner gives a yes before the CI build policy script is applied.` is one item. The person is the name in that line. What they approve is the rest. `Holds:` is every new task that does that work: a task whose line shares those words, including a `(host setup)` task whose `apply` is that work. When no task matches, ask once which tasks, in one batch. Do not hold the whole slice. Do not write `Holds: none` for that case.

When Python runs, `scripts/approval_needed.py` (skill `crav1-record-approval`) prints `gates` with a suggested `holds` list. Use that list. Do not invent a second item for the same person and the same what. On a re-plan that renumbers tasks, replace the `Holds:` line this plan wrote.

Do not write `Approved:`. An earlier quote is not a yes. The constraint stays. The walk's plan step follows this file, so it writes the same item. The walk does not write it itself.

List each item in the recap: the person, what they approve, and the tasks.

## tasks.md

Read this skill’s [references/checks.md](references/checks.md) before writing tasks (this skill's `references/checks.md`). Name the checks there. Do not write test code.

Independently testable slices. Bad: “add authentication.” Good: “POST `/register` rejects invalid email (verify: unit — empty email is rejected; unit — malformed email is rejected) (spec: invalid email).”

```markdown
# Tasks

- [ ] T1: <what> (verify: <kind> — <named check>) (spec: <REQ or acceptance>)
```

Rules:

- Each task maps to at least one spec acceptance line, REQ, or kept security check
- Every v0 acceptance line maps to at least one task (or an explicit “covered by T#”), or the trace says `already there` or `left as committed`
- Every kept security check (`docs/system/security.md` or a Security section on the spec) maps to a task, or the trace says which task already covers it
- Each verify note names the kind and the checks, per `references/checks.md`
- Order so each task can be verified before the next depends on it
- When a task needs an earlier task to be done first, end its line with `(after: T1)` or `(after: T1, T3)`. Name only real needs. A task with no `(after: …)` has no recorded dependency, and `/crav1-tasks-ready-to-build` then treats the task just before it as blocking it (inferred). Build, status and verify follow the `(after: …)` graph (dependency order, 1.103.0), not task number, so when the order is not simply T1, T2, T3…, give every task after T1 its `(after: …)`
- A task that waits for another pull request, with no task of its own, also ends its line with `(after: PR 87)`. Prose such as `after PR 87 merges` is that same wait. `plan_check.py order --vendor copilot` names a line that has the prose and not the mark. On yes, `<interpreter> -X utf8 scripts/plan_check.py after-pr --root <spec-folder> --yes --vendor copilot` writes the mark on the line.
- A task that finishes or tests a built piece found only on one work branch ends its line with `(branch: <name>)`, after `(verify:)`, `(spec:)` and `(after:)`. When the spec spans repos, name the repo too: `(branch: orders-api feat/orders-retry)`. New work with no home gets no branch part, and there is no new question. With one branch or none, write no branch part. A task without one uses `feat/<slug>` as today
- Build map (1.128.0), optional. Leave these off unless the plan is overriding the default of one branch per Approach step. End a task line with `(step: 1)` when that step's text does not already name the task. End it with `(map: feat/cancel-refund)` when that task is built on a different branch from its step. Tasks that share a `(map:)` branch share the branch. Do not invent either mark for the default.
- No task is “and also the rest of the app”

## Host setup tasks (1.115.0)

A requirement that is a host setting with no file in the repo (a branch policy or required build, required reviewers, an environment approval, a variable group, a service connection) gets its own task marked `(host setup)`. Its verify is the script's `check` part reading the live setting, for example `infra/ado/develop-build-policy.sh check prints ok`. Pipeline YAML, templates and infrastructure as code stay ordinary code tasks. Read skill `crav1-host-setup`, `references/host-setup.md` for the split. A secret is a manual task: the plan names what to create and where, never a value.

## Manual tasks get guided steps (1.221.0)

When this plan writes a `(manual …)` or `(… secret)` task, or a `(host setup)` task with a hands-on step, the kit writes its step block under the task line in the same yes, so the walk can guide it later. Fill each step from the spec, plan and task text: setup (where to connect), pre-check, action, wait (what to wait for, only when there is one), verify and resume (the exact `/crav1-build-walk <slug> <branch>`), each with a short why, the exact command or query, a read-only `Check:` where one exists, the exact `Expected:` result of every step (for a query, which rows and values pass; for an action, what success looks like, or `no output expected, success is no error`), an `Otherwise:` that says what a different result means and what to do instead, and a common mistake and docs link where you know one. Run skill `crav1-build-walk` `scripts/manual_step.py draft --root <spec-folder> --task T# --steps <steps.json>` until `missing` is empty, then with `--yes`. A place the spec and plan do not name is said plainly as where to find it. Never a secret value.

## plan.md (moved from SKILL.md in 1.159.0)

Use the template in this skill’s `assets/plan.md`. Fill:

- **Constraints** — from spec constraints + accepted ADRs only
- **Approach** — ordered steps for v0; reference diagrams
- **Files likely touched** — real paths if a repo exists; otherwise proposed paths consistent with the spec, marked `(proposed)`
- **Linter** — whether this repo has a linter or checker for the code those files will hold. See **Linter, before Build** in `references/checks.md`. Specify does not name the linter
- **Checks** (1.218.0) — one line, `Checks: <test command>; in: <folder>; setup: <what must run first, or none>`, from the repo's `AGENTS.md`, README, package or build files. `/crav1-build-walk` runs it after it merges the base into the branch, before the push, and verify runs it first. No test command found: `Checks: none` and say so in one line
- **Requirements trace** — table: acceptance / REQ id → task ids
- **Risks** — one entry per kept-open question, as **Blocks lines** in `references/write.md` says, and each stale research finding. One line per mark: the stale line, and the note path when there is one. Stale research does not block the plan. Do not clear the mark.
- **Out of scope** — spec non-goals; do not plan them
- **Left as committed** — only when the user left a piece; see `references/write.md` ("Left as committed").

Stay inside v0. File-level, not class-by-class essays. No new product behavior. A piece marked already there is named in the trace as `already there` and has no rebuild task. A left piece has no task.

## Housekeeping with no card (1.197.0)

On a rerun, refresh edits are housekeeping and get no card: Risks wording that still says a merged pull request is open, Trace evidence shas, the plan header's code-read lines, a stale Linter line and the build-map refresh. Apply them and say one line, such as `Applying with no card (housekeeping): Risks wording for PR 82; Trace evidence sha for the retry constraint.` Cards are only for intent changes: adding, removing or reordering tasks, changing a verify check, a new risk or constraint, and anything that touches prod. The same rule is in `crav1-tighten-plan` `references/issues.md`.
