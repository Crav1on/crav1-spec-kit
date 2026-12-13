# Build progress

Read this when `docs/specs/<slug>/build-progress/<branch>.md` exists, and again when you record a step. `<branch>` is the branch name with each `/` written as `--`. The file stores the real name on `Branch:`.

First step: `scripts/build_walk.py next --root <spec> --branch <branch> --vendor copilot` reads the step back; resume reports the step and does not start it.

One file per work branch. It is not `walk-progress.md`. The two walks do not reopen each other.

```text
Walk: build-walk
Slice: docs/specs/orders-capacity/
Branch: feat/orders-host-setup-scripts
Owner: self
Tasks: T3 Apply the CI build policy
Cut from: develop
Merge list: none

- Step: build
  Done: 2026-11-12T13:00:00+00:00
  Result: done
  Tasks version: a1b2c3d4e5f6
  Content stamp: normalized
```

`Work item answer: <id or none>` (1.218.0) is the user's answer to the one work-item question of this run, written by `work_item_pick.py --file docs/specs/<slug>/work-item.md --remember <id or none> --progress <this file> --yes` in `crav1-finalize-commit`, so later commits in the run do not ask again. `Owner: other` is other-owner mode, only after `switch`. `Cut from:` is the branch this one was cut from. `Merge:` lines are the ordered merge list. `Merge list: none` means this branch was cut from the base.

## Run section (1.155.0)

A whole-branch run, as [branch-run.md](branch-run.md) says, adds a `## Run` section to the same file. `scripts/branch_run.py` writes it. Do not edit it by hand.

```text
## Run

Run: whole branch
Run yes: person A, 2026-11-14T09:00:00+01:00
Task stamps: T2 7888ebce45d1, T3 228042a732a4, T5 ce3a1895e974
Next task: T3
- Built: T2, commit a1b2c3d4e5f6, tests green
```

`Run yes:` is the start yes that covers each push. `Task stamps:` are the task lines at the start, ignoring the checkbox and progress notes, so a change by someone else is a stop. `Next task:` is where a resume picks up. A `- Built:` task is never built again. The run also keeps one `- Branch run:` status line for this branch in `walk-progress.md`, which links here, so that file stays the one place every skill reads (see [branch-run.md](branch-run.md)).

## Manual section (1.221.0)

`scripts/manual_step.py` keeps a `## Manual` section in the same file, one line per manual task that is not simply built: `- Parked: T7, waiting on you: <why> (<date>)`, `- Done waiting on check: T7: <check> (<date>)`, or `- Manual done: T7, checks passed (<date>)`. Do not edit it by hand. A parked or done-waiting task is never the run's stop; the walk goes on with the tasks that can start, as [manual-step.md](manual-step.md) says.

## Stamp

Each step records `Done`, `Result`, and the normalized hashes: `Spec version`, `Plan version`, `Tasks version`, `Verify version`, and `Content stamp: normalized`. The hash ignores line endings, a checkbox, a `(PR n)` or `(done)` note, and a `(live yes: …)` note. A sentence change still counts.

`scripts/build_walk.py --vendor copilot` settles a merge conflict in this file when every hunk is only those hash lines. It takes the upstream side and may write the merged file's normalized hash. `Done` and `Result` stay. A hunk that also changes those lines is not rewritten. `/crav1-finalize-commit` runs that settle on the pull path. Do not reimplement the hash. Nothing is pushed.

Write the file and each step with the script (1.172.0): `scripts/build_walk.py progress init --root <spec> --branch <branch> --yes --vendor copilot` once, then `scripts/build_walk.py progress record --root <spec> --branch <branch> --step <step> --result <result> --yes --vendor copilot`. The script writes `Done` and the stamps; never write them by hand. On resume, `next --root <spec> --branch <branch>` reads the step back.

Resume that matches the stored hash stays on the recorded step. It does not ask to clear. Record the next step only after `yes`, one step per call.

## Commit the progress file (1.150.0)

Writing this file is not the end of the step. After the yes that recorded the step, commit `build-progress/<branch>.md`. When that step already commits other files, such as a tick or a verify edit, include this file in that same commit. Otherwise commit this file on its own. Use the persisted commit style, the draft-commit rule already in the repo. The end-of-walk push, including this file, is [sync.md](sync.md).

Paused: `Paused at <step>.` Then print `ending`.

```text
Run next:

`/crav1-build-walk T3`
branch feat/orders-host-setup-scripts, T3 Apply the CI build policy
```

`- Step: start T4` (1.186.0) is written by `build_walk.py progress start-task --root <spec> --branch <branch> --task T4 --user "<name>" --yes --vendor copilot`. It starts an open task on a branch whose other tasks wait for their merge: that task is on the header's `Tasks:` line, and the steps after it are that task's.
