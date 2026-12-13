# Steps on one branch

Read this when a branch is chosen and the other route files do not apply. Open each file from this skill's folder. Follow it. Do not start the slash command. Before the first card that writes, read [yes-cards.md](yes-cards.md); to record a step, [state.md](state.md).

First step: the step `next` names (its `phase`), from the list below.

Own mode, in order. A step with nothing to do says so, records `nothing-to-do`, and moves on.

1. Build the tasks on this branch. First check the code branch against origin (1.182.0): `<interpreter> -X utf8 scripts/repo_sync.py code-behind --repo <code repo> --branch <work branch> --task <T#> --vendor copilot`. Behind: show its `card` (`fast-forward` or `stop`), which says the update is local and nothing is pushed (1.197.0), with each option's `result` line, and fast-forward only on `fast-forward`, with `--yes`; never fast-forward or pull silently. Diverged: stop and print its `ending`. In step, ahead, no upstream or offline: go on. Then open `../crav1-build-tasks/SKILL.md`. One worker per `T#`. A `(Runs live)` task follows the live file first; do not open that file from here when `SKILL.md` already sent you there.
2. Verify. Open `../crav1-verify-build-against-spec/SKILL.md`.
3. Commit. Show the commit card, then on `yes` open `../crav1-finalize-commit/SKILL.md`. Its spec-lines card (**Add these N lines to the spec?**, 1.219.0) is the hand-off to add-to-spec: the walk asks it in the same step, and the kit writes the lines on yes, so the sweep is not the first place they land. The same card follows the merge in step 6.
4. Open the pull request. A branch behind its base merges the base in first (1.221.0), as step 5 says, so the pull request's diff does not move after it opens: `next` gives phase `merge-base` before `open-pr` when its real behind check finds commits. On `yes`, open `../crav1-open-pr/SKILL.md`. That one yes is its push-and-open choice (1.198.0): show the draft, then push when the head is not on the remote yet and open the pull request, with no second card. An edit they ask for still gets the draft again first. Each before-merge note this walk named (a Waiting line, a live gate, the user's `do not deploy to PROD before X`) goes to the body's Risks / before merge part as one `--note` (1.212.0).
5. Merge the base into the branch, before the pull request opens and again before its merge when the base moved. Follow [merge-base.md](merge-base.md) (1.218.0): its script shows the incoming commits, and one `yes` merges with a merge commit, runs the plan's checks, and pushes only when they pass. Never rebase. A branch that is not behind records `nothing-to-do`.
6. Merge the pull request. Before its card, wait for the required build as [policy-wait.md](policy-wait.md) says (1.224.0); never stop with "run again" while it is only queued or running. The `yes` card names the number. Then open `../crav1-merge-pr/SKILL.md`. If checks are red, or the PR record says not ready, wait. Do not invent a merge. The merge is a merge commit and deletes the work branch, except a branch another open pull request uses as its base (1.217.0); the ending says which branch was deleted or why it was kept.
7. Tick a recorded-merged row that is still `[ ]`. On `yes`, follow the tick-only path in `../crav1-build-tasks/SKILL.md`. Do not re-implement. The walk offers a tick only when the tick-only check would take it (1.212.0). A merged task whose verify checks are still open, such as a deploy-time check, is phase `wait-verify`: it is only in the Waiting line, which names the checks, and not a Run next entry. Run verify once those checks ran.
   Merged outside the walk (1.212.0): when the progress file ends before merge-pr and names a pull request, `next` reads that pull request's state from its host, read-only (`gh` or `az`). When it is merged, `next` returns phase `record-merge` and one `card` (`record-merge` or `stop`). On `record-merge`, run its `record_merge.command` as written, then go on to the tick. A merge made with `/crav1-merge-pr` is already recorded (1.221.0): that skill records it in this branch's progress file after a confirmed merge (its `references/walk-merge.md`), so the walk goes straight to the tick.
8. The next task. Each branch whose tasks can start is its own Run next entry. None left, the one entry is verify (1.157.0):

```text
Run next:

`/crav1-verify-build-against-spec orders-capacity`
```

Other-owner mode skips steps 4, 5, and 6. After the commit, a push that already has a pull request gets one comment, posted after `yes`. The description stays unless this run said `edit-description`. The tick waits until that pull request is merged.

After you follow a step skill, do not print its Next line. Print `ending` from `build_walk.py next --json <file> --vendor copilot` for the new phase. Pass `root` as the spec folder so another branch that can start is its own Run next entry.

Record the step in this branch's progress file after `yes`, with `Content stamp: normalized`. Commit that file in the same turn. When this step already commits other files, include `build-progress/<branch>.md` in that commit. Otherwise commit the progress file on its own after the yes. Use the persisted commit style. Nothing is pushed on that commit. The end-of-walk push is [sync.md](sync.md), after the last step or `stop`. A whole-branch run follows [branch-run.md](branch-run.md) for its commits and pushes instead.
