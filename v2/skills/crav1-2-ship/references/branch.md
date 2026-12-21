# new-branch, catch-up

## new-branch

Implementation code is never committed on a base branch (the default branch, `main`, `master`, `develop`, `release/*`). Make the work branch first:

- `ship branch <slug>` makes `feat/<slug>` from the base branch, switches to it and records `branch.created`.
- While the work is still being specified, offer `ship branch <slug> spec` as well: `spec/<slug>`, specify only. A spec branch carries spec work, never a task's commit.
- With `from-branch <name>`, `ship branch <slug> from-branch <name>` starts from that branch instead, and records it as the base the pull request goes into.
- With no spec yet, the branch is still named after the slice slug. Say so in one plain line.

Preview, one yes, then the same words with `yes`. Commits on the branch go through `/crav1-2-commit`.

## catch-up

`ship catch-up <slug>` brings the base branch (and the remote's copy of this branch) in by merging. Never rebase, never squash. It is refused while the work tree has changes that are not committed: commit them first.

On a conflict the engine stops and lists the files. Nothing is settled for the user. Show the list; when asked, help settle each file by hand, then commit the settled files with `/crav1-2-commit`, naming them.

Keep both repos caught up when the kit lives beside the code: `ship catch-up <slug>` for the kit's own repo, and `ship catch-up <slug> repo <name>` for the code repo.
