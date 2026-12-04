# Verify and fix

Kit not in this project yet? [Install first](install.md) (Cursor and Claude Code; the slash commands match, the files do not). After a Cursor plugin install, the short command loop is [plugins/crav1/README.md](../plugins/crav1/README.md). Claude Code has no plugin.

Use this after tasks are built. Verify maps every v0 acceptance line in `spec.md` to a test or a browser check and reports pass, fail, or missing. A kit script this command runs uses the interpreter in [Running a kit script](reference/running-scripts.md). Since 1.144.0 that is `python` on Windows and `python3` elsewhere, with `PYTHONUTF8=1` and `-X utf8`. The spec folder command includes `--root docs/specs`. Fix takes the inner-loop gaps one at a time and proves each again. A bug in work that is already shipping is not this page: that is [`/crav1-fix-bug`](from-fix-bug.md).

## First prompt

```text
/crav1-verify-build-against-spec
@docs/specs/<slug>/
```

A verify rerun checks again only the tasks whose branch or tip moved since the last verify (1.172.0), and says which rows it kept, for example `Kept from the last verify: T1, T3 (branch and tip unchanged).` When spec.md, plan.md or tasks.md changed, every row is checked again. Rows are written by `scripts/verify_rows.py set --file docs/specs/orders-api/verify.md --task T6 --status "Implemented, verified" --evidence "tests pass" --yes`.

## Steps

| Step | You | Agent |
| --- | --- | --- |
| Verify | — | Reads `spec.md`, `tasks.md`, `plan.md`, and the running tree. The spec folder is the one you @-mention, or the one folder the resolver prints (`orders 1.0` matches `orders-1-0`, then one unique playbook, title, or work-item name, then one unique ordered token subsequence such as `cc 1.0` for `cc-process-1-0`). Several matches are listed and the run stops. No match lists the nearest slugs. It does not pick the most recently edited tree. Leads with a TL;DR: which tasks are implemented and verified, which are tick pending, which are not, and acceptance lines with no task. Then the details in `verify.md`. Ends by naming the next command |
| Read the result | Decide: fix, build more, tick, or ship | Each task is implemented and verified, implemented and verified with the tick still open, implemented but verify failed, not implemented, or claimed done but unverified. Wiring gaps are numbered `G#`. A task that is not implemented goes back to [Build tasks](from-plan-to-build.md), not to fix. A tick-pending gap is not that path |
| Fix | `/crav1-fix-build-gaps`, or name a gap `G#` | Takes one gap in order: failed, then unverified, then `G#`. Omit the gap to take the next. Makes the smallest fix inside the spec, appends to `fix-log.md`, and updates that one `verify.md` row |
| Live wiring | `/crav1-fix-build-gaps` when the gap is a live path (ports, proxy, SQL, an unpublished URL) | Same queue and same writes as fix-build-gaps, preferring live or untested wiring rows. When the fix changes how the parts connect, asks once whether to run `/crav1-refresh-system-notes` and does not run it |
| Prove again | `/crav1-verify-build-against-spec` | Re-runs the matrix |

On a base branch (`main`, `develop`, the `Merges into` branch, `release/*`) `/crav1-fix-build-gaps` edits no code: it first offers **Create fix/<slug> from <into> (Recommended)**, an existing branch, or stop (1.99.0). A typed branch name is that card's free-text answer, hint `Type a branch name` (1.130.0). A headless run stops unless it has `new-branch`.

Since 1.222.0 verify starts with `verify_rows.py refs --root <spec folder>`, which reads only the spec folder and lists the reference files this spec needs (for example the work-branch rules only when tasks name a work branch, the UI checks only for a `verify: ui` task) and the ones it skips, so the run does not load rules it will not use. With a previous `verify.md`, `scope` repeats the same list.

When `/crav1-build-walk` opened `/crav1-verify-build-against-spec`, the case line is not the Next line. The walk prints its one Next (1.142.0).

## Local test dependencies

Before any test runs, in build, verify, and fix, the kit checks the local dependencies the tests need: Azurite for Azure Storage, a database container, an emulator, whatever the repo's tests, config, compose files, or README name. For each one that is not running it asks:

- **Start it.** The kit starts it with the repo's documented command, or a sensible default such as `azurite` or `docker compose up -d <service>`, and checks it answers.
- **Skip the tests that need it.** The rest run. `verify.md` lists the skipped tests under **Skipped tests**, with the dependency and why.
- **Stop.** No tests run.

A test skipped for a missing dependency is not a pass. The task is not marked verified, and its box is not ticked, unless you chose skip. A run with no window writes the question to the two-pass questions file in the system temp folder and puts the missing dependency at the top of the summary as a `BLOCKER:` line, not a footnote. When tests skip anyway for a dependency the check missed, for example "5 skipped because Azurite wasn't running", the kit treats it the same way. A worker returns `STATUS: needs_dependency` and the orchestrator asks.

## Tick pending (1.136.0)

When the evidence passed, the `tasks.md` row is still `[ ]`, and the pull request is recorded merged, the status is **Implemented, verified, tick pending**. That is not Not implemented. The reply's Run next skips every task the ready check already counts as done and names the first task that can start. Since 1.169.0 `verify.md` has no `Next:` line. The open checkbox stays a Gap. The report may also offer the tick on its own line. Say yes and it ticks that one row. It does not re-implement. That offer is an alternative exit. It does not replace the Next line for tasks that can start.

## UI checks (1.211.0)

A task with `(verify: ui — <named check>) (spec: ui/experience.md S1-C1)` comes from a signed-off screen designed with [`/crav1-design-ui`](from-design-ui.md). `/crav1-verify-build-against-spec` checks the written line `(S1-C1)` in `ui/experience.md` on the running screen and records pass or fail. There is no screenshot or pixel comparison against the mock or a Salt block, and the mock under `ui/mock/` is not evidence.

## What gets written

- `docs/specs/<slug>/verify.md`: the acceptance matrix, plus **Skipped tests** when you chose skip for a missing dependency. Since 1.136.0 the TL;DR includes **Implemented, verified, tick pending**. Since 1.167.0 the Tasks overview has one row per T# in `tasks.md`; a row for a T# that `tasks.md` does not have is dropped and the reply names it, so the ready check's `**Catch up first**` block needs only this command for both a behind task and a stray row.
- One `[x]` on a tick-pending row in `tasks.md`, only after you say yes.

## The reply (1.168.0)

The chat reply is brief: `Verify — <slug>`, the counts on one `Result:` line, one line per task whose state changed since the last verify (for example `T6 failed: 4 cursor tests fail at the PR's tip` or `T44 row dropped: not in tasks.md`), then `Run next:`, Waiting and `Report: docs/specs/<slug>/verify.md`. Run next opens with **Catch up first** when something can be settled now: a plan note goes to `/crav1-tighten-plan`, and an uncommitted `verify.md` gets `/crav1-finalize-commit` and then `git push`. The next step follows: the reason once, a label, and the command alone. Say `full` to see the TL;DR and the Tasks overview in chat; they are always in `verify.md`.
- `docs/specs/<slug>/fix-log.md`: one entry per gap, with the fix and the re-proof.
- The smallest code fix for that gap.

Not written: `spec.md`, unimplemented tasks. Verify does not run `/crav1-fix-bug` or `/crav1-review-pr`. Nothing is committed.

## Merged across branches (1.64.0)

When the spec's work sits on several branches, `/crav1-verify-build-against-spec` adds a Branches line to the TL;DR, for example `Branches: 1 of 3 merged into develop. Not merged: feat/orders-retry (2 commits), feature/orders-export (3 commits).` The base is the repo's `Merges into` branch, else the default branch.

- **Merged** means the branch is in its base, its commits are there as the same change, or a merged PR shows on GitHub or Azure DevOps (only when `gh` or `az` is already signed in). A deleted branch whose work is in the base is `merged, branch deleted`.
- **Rewritten** branches say `branch rewritten since last read`; nothing errors.
- A branch two specs share is listed under each with `(also in <slug>)`.
- "Demoable" needs every branch merged. Otherwise: `built and verified, not merged yet`, next `/crav1-open-pr` or `/crav1-merge-pr`; a branch that already has a pull request is named, for example `/crav1-open-pr` to push to PR 77 and update its description or comment (1.114.0). `/crav1-open-pr` proposes the base `develop` here (into, then Merges into, then default), and `/crav1-review-pr` finds the spec the same way. After a merge, `/crav1-merge-pr` says `2 of 3 branches of orders now merged into develop`. `/crav1-help status orders` shows the same line, and `/crav1-ado-sync` suggest-features counts unmerged branches as open work.
- Nothing writes `Status:`. It is report only. Refs on disk; nothing fetches.

## Host setup tasks (1.115.0)

A `(host setup)` task passes only when its script's `check` part, run now against the live host, prints `ok` for every setting. Verify never applies the script. See [Set up a host setting](from-host-setup.md).

Since 1.149.0, `/crav1-verify-build-against-spec` reads the branch line, a sub-branch, promotion, a tick-pending row, a host-setup task, and the one next line only when that case applies. The pass, fail, and missing meanings stay in the skill file.

## After

When the matrix is green: [From commit to merge](from-commit.md). When the spec itself was wrong, fix the spec first ([From a draft spec to an accepted spec](from-draft-spec.md)), then the plan, then build again.

Reference pages: [verify-build-against-spec](reference/skills/crav1-verify-build-against-spec.md) · [fix-build-gaps](reference/skills/crav1-fix-build-gaps.md) · [fix-build-gaps](reference/skills/crav1-fix-build-gaps.md)

The run ends as [How a run ends](reference/run-ending.md) says: Run next, never a `Next:` line. Since 1.171.0 the branch blocks for what can start come from the ready check, the same as the build walk, so a task that waits on a merge is not offered. `Waiting:` only when a step is blocked.

Since 1.176.0 a task whose checks passed on a work branch that is not merged yet is **Implemented, verified on branch**, with the branch, the commit and the pull request in the evidence, not **Not implemented**. A check that can only pass after the merge is pending. The ready check says `verified on feat/orders-readme, waits for PR 71 to merge`, and the row becomes **Implemented, verified, tick pending** once the merge is recorded. `/crav1-verify-build-against-spec` writes it.

Since 1.182.0 there is one wording for evidence that passed while the row is still `[ ]`: `Implemented, verified, tick pending`, whether the branch is still waiting for its merge or the merge is recorded. The older `Implemented, verified on branch` is still read and is rewritten once when the row script next writes the file. Writing one row no longer moves the whole-file `Spec stamp:`, so rows that were not checked again still rerun after a spec change; the last row of a full verify passes `--all-rows` to move it.

## 1.198.0 changes

When a test dependency is down, `/crav1-verify-build-against-spec` runs `scripts/dep_check.py containers --service <name>` first: a stopped docker or podman container, or a stopped podman machine, gets its start commands (`podman machine start`, `podman start <name>`), and an install is offered only when no runtime or container exists. The worker runs only the tests that do not need the dependency, then reports the blocker.

## 1.218.0 changes

The Result line counts tick pending once. `verify_rows.py rerun --file docs/specs/orders-api/verify.md --plan <file> --yes` writes several rows in one write, and `rerun-unchanged` re-dates only rows whose inputs did not change. The plan's `Checks:` line is the first test command. An acceptance line with no task offers the [gap and fix path](reference/gap-path.md) card.

## 1.219.0 changes

Verifying a UI screen that has no yes is an [approval gate](reference/gate-skip.md): implied, or skipped with a typed reason recorded in the spec Trace, runs the check; waiting keeps the row missing.
A run list verify reads is never read from its first row: `scripts/pipeline_run.py history` filters runs by the commit and by queue time around the event, sorts them by queue time and lists every match. The Promotion check's `pipeline-runs` read lists the runs the same way instead of `--top 1`.

## 1.221.0 changes

Ticking a task, the kit's `(PR 71)` or `merged` note on a task line, and a new `Synced at:` line in `spec.md` no longer make the next verify check every row again. When a real change does, the reply names it, for example `Since the last verify, plan.md changed (`- Orders time out after 30 seconds.`), so every row is verified again.`, and one card lets you verify all rows again or only the rows whose code moved.

## 1.222.0 changes

When spec.md, plan.md or tasks.md changed, the reply now says what changed, grouped with counts and the rows each group touches, for example `Since the last verify: 1 Branch line (touches T1).` A change only to Branch lines or task lines recommends checking just those rows again; any other change recommends checking every row.

The `Result:` line reads in plain words, verified first: `Result: 45 verified, 7 verified and waiting for their tick, 16 not implemented.`

A full rerun needs no plan script: verify puts its results (status and evidence per task) in a small file and `verify_rows.py plan --file docs/specs/orders-api/verify.md --from-state results.json` turns them into the rows `rerun` writes in one write. Every `verify_rows.py` subcommand takes `--get line`.

The reply's Run next is one numbered list in the order to run it, each step with its one-line reason: the work, then a plan note (`/crav1-tighten-plan`), then commit and push. The push step says the commit exists only on this machine until you push. `Catch up first:` marks only a step that blocks the others, and the reply never offers verify again.
