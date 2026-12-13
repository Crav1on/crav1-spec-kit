# Build walk: state from files (1.172.0)

Read this when a step is recorded in the progress file, or when `next` needs a fact the files do not hold. The script is `scripts/build_walk.py --vendor copilot` in this skill; the interpreter is `crav1-docs/reference/running-scripts.md`. The kit repo wrapper is `scripts/build-walk.py`. The script does not push, open, merge, or run a live change.

First step: `build_walk.py next --root docs/specs/<slug> --branch <branch> --vendor copilot` builds the state itself; never hand-write it.

`next` builds the next JSON itself: `phase` and `owner` from the last step in `build-progress/<branch>.md` (a `done` step moves to the next step in order; `comment` done is `wait-merge`), `pr` from that file, task names from `tasks.md`, `uncommitted` from `git status` of the spec folder, and `root`, so readiness fills the other branches. `--waiting`, `--who` and `--pr` add what the files do not hold. `--code-repo <checkout>` (or the progress header's `Code repo:` line) lets it check whether the branch is really behind its base before it says so (1.198.0): not behind skips to the merge, and an unknown count is phrased as a check, not a fact. Do not hand-write the JSON or rerun the script only to add `uncommitted`. Passing state as `--json <file>` instead: the fields are in [next-json.md](next-json.md).

`next` prints a capped object (1.222.0): long fields are cut and `more` says which ones; `--get <field>` prints one field in full, `--full` everything.

The progress file is written by the script, never by hand:

- `build_walk.py progress init --root <spec> --branch <branch> --owner self --tasks T3,T4 --cut-from develop --yes --vendor copilot` writes the header.
- `build_walk.py progress record --root <spec> --branch <branch> --step build --result done --yes --vendor copilot` adds one step with `Done`, `Result` and the normalized stamps. `--step build,verify,commit` records several steps with the same result in one call, and `--pr 71` adds `(PR 71)` to an `open-pr` result (1.198.0). A `nothing-to-do` (or `skipped`, `not needed`) result moves the walk on like `done`.

Without `--yes` each prints a preview and writes nothing. Never write the progress file or the next JSON by hand.

When the progress file's last step is `comment` or `wait-merge` and no task on that branch can start, the walk only waits on a merge: print `lead` and `ending` from `next --root --branch` and stop, with no other reference read.
