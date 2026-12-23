# Build: the build walk (2.0.0-alpha.23)

`/crav1-2-build` builds the tasks of a slice. The engine decides what can be built, in which order, and records every step in the log. A fresh worker, the `crav1-2-build-task-agent`, builds each task. The walk (the skill in your session) runs the engine words, starts the workers, and keeps one line per task. It never runs `git`, `gh`, `az` or the launcher itself and never edits a file the engine writes.

## Four ways in (2.0.0-alpha.37)

Building starts from tasks (`build-task`, `build-branch`), from `fix-bug`, from `build-change` (a change under an existing spec, or under a new one-sentence spec written first through `spec new-spec`), or from nominated items (`fix-item`). Every fix goes through one shared root-cause page, `build cause`: the bug is reproduced or its evidence cited, its cause named in one line and recorded, and only then does one card offer full (with a regression test), now (a stopgap; the cause stays nominated) or in steps (tasks). Nominations are `nomination.recorded` events, listed and dismissed with `nominate`; a fixed one closes only through the shared close-check of 2.0.0-alpha.38, once verified and merged. `build handover show` prints one task card per task before the handovers.

## Preview, then yes

Every write word below, given without `yes`, prints a short plain preview of exactly what it would do and writes nothing: no file, no event, no launcher call that starts a run. The same words with `yes` at the end do it. Your one closing yes per write is the approval, so no `approval.*` event is written for it. The one exception is the live yes (below): there the approval event is the recorded stamp. A refusal starts with `Refused:` and says what to do next. Every result ends with the engine's `Run next:`; `build next` adds `Waiting:` lines. Read-only words never take `yes`. Results are short JSON; `plain` prints text.

## The default walk

The walk runs on your own computer, in the session you already have.

1. `build next <slug>` says which branch to build and which of its tasks are ready, in order.
2. `claim take <slug> branch <name>` records that you are building them; one yes.
3. One start yes for the whole branch (`/crav1-2-build build-branch`), or one task with `/crav1-2-build build-task`. From 2.0.0-alpha.28 the skill words are `build-task`, `build-branch`, `launch-build`, `launch-result`, and `fix-item` and `fix-bug`, which route over the verify fix and bug reads (`fix-bug` takes `seen-in-ci`, `seen-in-verify`, `seen-in-report`, `seen-in-production`).
4. For each task: `build handover show <slug> <T>` prints only the handovers that task depends on; the walk starts one fresh worker with the slug, the task, the branch, the repo name, that text and a resume word. Nothing else: never the walk's chat, never the spec text. The worker builds, checks, commits with `ship commit ... handover-file <path> yes`, and returns one status block. The walk keeps one line (`T3 built (abc1234)`, `T4 stopped: needs_fix`) and runs `build next` again, so the order and the waits stay the engine's.
5. After the last task: push and pull request through `/crav1-2-ship`, each with its own yes, then `build result <slug> branch <name> no-run`. After the merge, `build tick <slug>`.

The walk never builds a task in its own chat. On a host with no sub-agents it builds nothing and offers `launch-build`. A finished branch is pushed with `/crav1-2-commit and-push`, the one push path, which catches up first, then the pull request opens with `/crav1-2-ship open-pr`: a task that failed stays out of its body, and the pull request still opens as a normal one, never a draft, with the user told.

## The handover

A worker ends with a fixed five-field block, at most about 12 lines (at most 200 characters a line, 1500 bytes, no tabs, no code fences, no empty lines):

```text
done: added `claim take|release` in claims.py; new word in cli.py
checked: tests/test_claims.py 14 passed
decided: refuse 2nd claim on same task (plan C094) rather than warn
watch: claims read the log via view_model.task_state, not ready_check
left: none
```

`left:` is `none`, or up to four lines below it, each `- <item>:` followed by one narrow command in a code span to look closer. Any field may say `none`; a worker never invents an observation. The worker writes the block to a file outside the repository and checks it with `build handover check <path>`. The engine stores it as the optional `handover` field on the event the unit writes: the task's final `commit.created`, or the `verify.recorded` of `build stop`. `build handover show` prints at most 6000 bytes and says how many older handovers it left out.

## Units

Each task is one unit, with a status read from the log: **done** (ticked, or its branch's pull request merged), **built** (its latest handover is on a commit with `left: none`), **stopped: <reason>** (its latest handover is a stop, or a commit whose `left` is not `none`), else **not started**.

- `build stop <slug> <T> reason <word> handover-file <path>`: a task that ends without a good commit. Reasons: `blocked`, `needs_yes`, `needs_fix`, `needs_ready`, `needs_dependency`, `permission_refused`, `failed`, `overrun`.
- `build split <slug> <T> into "<label>" "<label>"...`: the fix for an overrun. The old task is removed and replaced by the new ones, in a row; tasks that waited on it wait on the last new one.

Never compact mid-task: a worker that runs out of room stops with `overrun`, and the task is split.

## Claims

`claim take|release|prune|list <slug>` record who builds which tasks of a branch, as `claim.taken` and `claim.released`. A claim lasts 24 hours by default (at most 168); taking your own again renews it. Another person's active claim on a task is refused with their name and until. The person is git `user.name` of the project repo; with none set the word refuses and names the fix. The log merges by union, so two claims from two branches both load. A branch another person started, or claimed, waits in `build next`; the walk names who, offers to switch to it or make your own, and never opens, merges or edits their pull request.

## The words

| Word | What it does | Appends |
| --- | --- | --- |
| `build next <slug> [branch <name> \| task <T> \| range <T1>-<T3>]` | Ready tasks by branch, built tasks, and a Waiting line per task that cannot be built. | nothing |
| `build map <slug>` | The build map with claims, unit statuses and the last run line. | nothing |
| `build handover check <path>` / `show <slug> <T>...\|branch <name>` | Checks a block; prints the handovers a task depends on, or one line per task of a branch. | nothing |
| `build stop` | Records a stopped task with its handover. | `verify.recorded` (unverified) |
| `build split` | Replaces a task with smaller ones. | `task.created`, `task.changed`, `task.removed` |
| `build brief` | The lean brief the launcher would get: slug, branch, task ids and labels, never spec text. | nothing |
| `build launch` | Optional: the same walk on the build machine. | `branch.created` (tasks with no record), `claim.taken` |
| `build status <slug> [branch <name>]` | How a launched run is doing. | nothing |
| `build result <slug> [branch <name>] [no-run]` | Records the pull request and releases your claim with the result and the checks in its why. | `branch.created`, `pr.opened`, `claim.released` (only what the log lacks) |
| `build tick <slug> [<T>...]` | Ticks tasks whose pull request is recorded merged; clears finished claims. | `task.ticked`, `claim.released` |
| `build live <slug> <T> mark` | Marks a task that runs live: it is held until its live yes is recorded. | `approval.requested` (role `live`) |
| `build live <slug> <T> approve` | Records the live yes, after the dry run was shown. | `approval.recorded` (role `live`) |
| `commit ... handover-file <path>` (was `ship commit`) | A task's final commit with its handover (one task); refused on a base branch and on `spec/<slug>`. | `commit.created` with `handover` |

No build word writes to a host.

## The live yes

A task that runs a script against a real system is marked with `build live <slug> <T> mark`. While its approval is open, the task is held: `build next` lists it under Waiting as "needs the live yes", and `build launch` refuses it, because a run on another machine cannot ask for a yes. When the task comes up, the walk runs the script's dry run, shows it, and asks the live yes; only then `build live <slug> <T> approve yes` appends `approval.recorded`, which is the stamp, and the worker does the live step. Approve is refused when the task is not marked or its yes is already recorded. The engine never runs the dry run or the live step.

## The context floor

`CRAV1_CONTEXT_TOKENS` is the number of tokens one worker can use: the runner sets it from its setup profile, and you set it for your own setup. It is not a committed file. Unset means no check.

- Set: `build next` prints `Context: <n> tokens usable.`
- Below the floor of 32000 (about 32K): the line says tasks must be smaller and names `build split`.
- A value that is not a whole number of at least 1000 is treated as unset, with one note.
- A task whose starting input (its label, the brief template and its handovers; bytes divided by 4) is more than a quarter of the usable context waits as "too big for this setup": split it. A task whose last stop was `overrun` waits as too big for the last worker.

Workers keep tool output quiet: small reads, failures-only test output, the handover's narrow command instead of a whole file.

## The optional launch

`build launch` runs the same walk on another machine, for a long or unattended run. The launcher is found through configuration: `CRAV1_RUN_LAUNCHER` (a command line), default `crav1-run`. The engine writes the brief to a temporary file outside every repo, runs `<launcher> launch --brief <file> --timeout-min 120` (always 120 minutes) as an argument list with a timeout, and records the branch and your claim only after a good answer. The walk says the build is running in the background and that the next item can start; it does not poll. `build status` and `build result` read the run afterwards; a stopped run is launched again to resume.

## Resume

Run `build next` again. It shows the built and stopped tasks from the log and a stopped task's first `left` line as its resume line. The next worker starts from the branch's commits and the handovers.

## Builds verify themselves (2.0.0-alpha.38)

- After the last task a range or spec build runs `verify after-build <slug> branch <name>` and records each row with no card, then pushes and opens a normal pull request under the one start yes. A single-task build verifies its task the same way; its push and pull request keep their own yes. A failed task informs and suggests `fix-item`; the pull request is never a draft.
- A verified row ticks the task (`task.ticked seen: verify`). `build tick` is the merge safety net that `ship merge` calls.
- After the merge and after each verify row, the shared close-check closes each kept security finding and full-fix bug nomination whose linked tasks are all verified and merged.
- A guided task (`checks: manual`) is the user's steps: `build guided <slug> <T>` shows each step with its read-only check, and `build guided <slug> <T> done how "<evidence>"` records it done with no pull request. The build stops there without counting a failure.
- A host-setup task (`checks: host-setup`) is a worker's: an idempotent apply and a read-only check under `infra/github/<slug>/` or `infra/ado/<slug>/`. `build host-setup <slug> <T> apply` is refused until the live yes is recorded; verify runs `check` only; a scripted secret is refused.

## Two setups

The kit inside the source repo, or the kit in its own repo beside it. Every `build` and `claim` word takes `repo <name>` from `.crav1-2/repos.json`, as the ship words do. The specs and the log live where the kit lives; a branch or pull request in the code repo is recorded in the kit's log with its `repo` field.
