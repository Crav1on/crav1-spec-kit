# new-branch, catch-up

## new-branch

Implementation code is never committed on a base branch (the default branch, `main`, `master`, `develop`, `release/*`). Make the work branch first:

- `ship branch <slug>` makes `feat/<slug>` from the base branch, switches to it and records `branch.created`.
- While the work is still being specified, offer `ship branch <slug> spec` as well: `spec/<slug>`, specify only. A spec branch carries spec work, never a task's commit.
- With `from-branch <name>`, `ship branch <slug> from-branch <name>` starts from that branch instead, and records it as the base the pull request goes into.
- With no spec yet, the branch is still named after the slice slug. Say so in one plain line.

Preview, one yes, then the same words with `yes`. Commits on the branch go through `/crav1-2-commit`.

## catch-up

`ship catch-up <slug>` brings the remote's copy of this branch and its base in by merging: the base recorded when the branch was made, else the default branch. Never rebase, never squash. Every push through `/crav1-2-commit and-push` runs the same catch-up first, so this word is only needed to catch up without pushing. It is refused while the work tree has changes that are not committed: commit them first.

The event log merges by its union rule, and a conflict only in generated views is rebuilt from the merged log and committed. On any other conflict the engine stops, lists the files and leaves the merge as it is. Nothing is settled for the user. Show the list; when asked, help settle each file by hand, then commit the settled files with `/crav1-2-commit`, naming them.

Keep both repos caught up when the kit lives beside the code: `ship catch-up <slug>` for the kit's own repo, and `ship catch-up <slug> repo <name>` for the code repo.
