# Build walk: how the ending is laid out

Read this only when an ending needs explaining. The script builds every ending; never write one by hand. The shared rule is [common.md](common.md).

First step: print `ending` from `scripts/build_walk.py next --root <spec folder> --branch <branch> --vendor copilot` as is; this file only explains it.

Print `ending` from `scripts/build_walk.py next --root <spec folder> --branch <branch> --vendor copilot` (1.172.0; `--json <file>` since 1.150.0). `Run next:` is first. Each command is alone in a code span. The next line names the branch and the short task name. Then `Waiting:` when a step is blocked or waits on a yes, then `Uncommitted:` when files are uncommitted. The JSON `next` list keeps one sentence per Run next entry, as data; do not print it.

Each Run next label follows the step the branch is on (1.198.0): `Merge PR 71 for T5:`, `Check PR 71's merge for T5:`, `Tick T5, now that PR 71 is merged:`, `Verify T5 Retry on feat/orders-retry:`. Only the build step says `Build`. Task names are short: the first sentence, at most 120 characters, cut at a word.

**Kit update (1.198.0).** When a newer kit release is out, `next` adds `kit_update` (`Kit update available: <installed> -> <latest>`) and one Run next entry, `/crav1-update-kit`. Say that line once at the walk's start. The check is read-only (one `git ls-remote`, 5 second timeout, cached 12 hours) and says nothing when offline, when the installed version is unknown, or in the kit repo itself.

A new session has no earlier reply. The command is `/crav1-build-walk` plus each `T#` on that branch. When `docs/specs` has more than one slice, the slug is on that same line. One slice needs no slug.

In `wait-merge` the current branch is not a Run next entry when the Waiting line says why (1.171.0); running the walk again would only reprint the wait. Two or more tasks on one entry use the branch form, `/crav1-build-walk <slug> <branch>`, never a comma list of T#s, with one task per line under it. The `next` output has `lead`: one sentence from phase and owner, such as `T5 is pushed to PR 71 and waits for its merge.`, that agrees with the Uncommitted line. Print only that before `Run next:`.

Another branch whose tasks can start is its own Run next block, laid out as `crav1-docs/reference/run-ending.md` says (1.164.0). Since 1.155.0 that is the next task, `/crav1-build-walk <slug> T#`, and, when the branch has two or more open tasks (`open_tasks`), a second entry for the whole branch, `/crav1-build-walk <slug> <branch>`, with `branch <branch>, every open task: …` underneath. The script groups readiness `can_start` by build-map branch when `root` is the spec folder, or reads `ready_branches` when that list is already in the JSON. It does not bury those branches in the because text.

On a walk branch, every ending names `/crav1-build-walk <slug> <branch>` for the merge, never `/crav1-merge-pr` (1.221.0), so the walk records the merge and ticks the verified tasks in one step. `build_walk.py next --vendor copilot` lists a step skill's `/crav1-merge-pr` line in `suppressed` for the open-pr, merge-base, merge-pr and tick steps; do not print it.
