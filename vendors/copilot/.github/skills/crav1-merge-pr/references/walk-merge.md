# crav1-merge-pr: walk merge

Read only when `references/after-merge.md` sends you here: after a confirmed merge, when the merged source branch has a walk, that is, some spec in the specs repo has `build-progress/<branch>.md` for it (1.221.0). `/crav1-build-walk` opening this skill after its own merge card is not this case; the walk records its own merge step.

A merge made outside the walk is recorded in the walk itself, so the walk needs no separate record step. Run `<interpreter> -X utf8 scripts/build_walk.py merge-pr-record --specs-repo <specs repo> --branch <source> --pr <n> --sha <merge commit> --date <YYYY-MM-DD> --yes --vendor copilot` in `crav1-build-walk`, as `crav1-docs/reference/running-scripts.md` says.

The merge's yes covers this write; ask no second card. It writes the same `- Step: merge-pr` result as the walk's own merge step into each matching progress file, and sets that branch's `- Branch run:` line in `walk-progress.md` to `merged`. A walk that already recorded the merge is left as it is. Since 1.225.0 the same step writes `(PR <n>, merged)` on the spec's Match `Branch:` line for that branch and on each task line in `tasks.md` whose `(branch:)` or `(map:)` names it, from the record alone, so a merge in another repo needs no git evidence. A task line that already has `(PR <n>)` becomes `(PR <n>, merged)`. It never writes in the `Branches` paragraph and never adds a line; a second run writes nothing. Nothing is committed or pushed; the change rides on the next specs commit, like the PR note.

Say its `line` as it is. Put each `run_next` entry in Run next, above the other entries, so the walk ticks the verified tasks next. A task whose verify checks are still open is not ticked; the walk names it as waiting.
