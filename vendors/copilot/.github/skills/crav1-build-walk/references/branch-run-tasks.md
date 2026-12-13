# Whole-branch run: each task (1.155.0)

Read this after the start yes of a whole-branch run ([branch-run.md](branch-run.md)). Pick the interpreter as `crav1-docs/reference/running-scripts.md` says.

First step: before each task, the sync status and the guard below; a guard `stop: true` stops the run.

## Each task

Before each task:

1. `<interpreter> -X utf8 scripts/repo_sync.py status --repo <repo> --vendor copilot`. Behind or diverged: run `merge-upstream --yes` (merge, never rebase). A conflict is a stop: name the files.
2. `<interpreter> -X utf8 scripts/branch_run.py guard --root <spec-folder> --branch <branch> --user "<name>" --repo <repo>`. `stop: true` means someone else claimed or changed one of this run's tasks. Say its `line`, which names who and what, and stop.

Then build the task, as [steps.md](steps.md) step 1 says, for that one task. Run its tests and lint. Commit it with the persisted commit style. This run's start yes is the commit yes.

After the task, fill a JSON file and run `<interpreter> -X utf8 scripts/branch_run.py after --json <file>` with `task`, `next`, `next_stop` (the next task's `stop` from `plan`), `tests` (`green`, `red`, or `none`), `attempts`, `out_of_scope`, `done_in_session`, `hint_every`, and `command` (this run's command).

- `action: fix`: fix and test again. A fair try is three attempts unless the JSON says `fair_try`.
- `action: continue`: run `<interpreter> -X utf8 scripts/branch_run.py record --root <spec-folder> --branch <branch> --task <T#> --commit <sha> --tests <result> --code-repo <code repo> --push`. The specs repo is the git top level of `--root` (or `--specs-repo <path>`); the code repo is `--code-repo`, the same path as in `guard` (1.176.0). It checks both paths before it writes anything. It writes the task to the run section, updates this branch's status line in `walk-progress.md` (for example `running, T9 done, next T10`, or `stopped before merge` after the last task; a line already stopped before the merge with its pull request open, or merged, stays as it is, 1.224.0), commits only what it wrote (1.224.0: the progress file with every walk step kept, this branch's status line in `walk-progress.md`, and this task's verify row; any other uncommitted edit stays out and unstaged) in one specs-repo commit that ends with the work-item mention, pushes the work branch in the code repo and pushes the specs repo. Record the verify row before this command, so it is in the same commit: a task whose checks passed on this unmerged branch is `Implemented, verified, tick pending` (1.182.0; the old `Implemented, verified on branch` is the same state), with the branch, the commit and the PR in the evidence (`verify_rows.py set --file <spec-folder>/verify.md --task <T#> --status "Implemented, verified, tick pending" --evidence "<checks> at <sha> on <branch>, PR <n> open"`), never `Not implemented`. A check that can only pass after the merge is pending, not failed (1.176.0). When specs and code are one repo, pass that repo as `--code-repo` or leave it out. Then print the single `line`, for example `T9 done, tests green, starting T10`, and go on. Do not ask.
- `action: manual`: [manual-step.md](manual-step.md).
- `stop: true`: record the task if it was built, then end as [branch-run.md](branch-run.md) says.

The hint about a fresh session is part of the progress line after every `hint_every` tasks (default 3, or `Fresh session hint: every N tasks` in the run section). It is never a stop.

When every task is built: [branch-run-merge.md](branch-run-merge.md).

## One place to look (1.155.0)

`walk-progress.md` stays the one file every skill reads. A branch run owns one line there, and changes only that line:

```text
- Branch run: feat/orders-cicd: running, T9 done, next T10 (2026-11-14T09:40:00+01:00). Log: build-progress/feat--orders-cicd.md
```

The detailed log stays in the `## Run` section of the build-progress file. A stop partway writes `stopped at T4: <why>`, and the merge writes `merged`, with `<interpreter> -X utf8 scripts/branch_run.py status --root <spec-folder> --branch <branch> --state "<state>"`. The ready check and tighten-and-plan print every line that is not `merged`. When another session changed the file too, a merge conflict that is only these lines, or only hash lines, is settled with `<interpreter> -X utf8 scripts/walk_progress.py resolve-stamps --root <spec-folder> --yes --vendor copilot` (skill `crav1-tighten-and-plan-ready-to-build`): each branch keeps its newest line.
