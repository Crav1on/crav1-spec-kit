# commit, new-branch, push, catch-up

## Work branch first

Implementation code is never committed on a base branch (the default branch, `main`, `master`, `develop`, `release/*`). On a base branch the engine refuses `ship commit`. Then offer the work branch:

- `ship branch <slug>` makes `feat/<slug>` from the base branch, switches to it and records `branch.created`.
- While the work is still being specified, offer `ship branch <slug> spec` as well: `spec/<slug>`, specify only.
- With `from-branch <name>`, `ship branch <slug> from-branch <name>` starts from that branch instead, and records it as the base the pull request goes into.
- With no spec yet, the branch is still named after the slice slug. Say so in one plain line.

Preview, one yes, then the same words with `yes`.

## commit

1. Name the files. List each file that belongs to this change, one by one; never a folder, never "all". When it is unclear whether a changed file belongs, ask once, listing the candidates. Files the owner did not name are left as they are, staged or not.
2. Draft the message in the house style: a subject of at most 72 characters in the imperative ("Add the nightly import"), a blank line, then a few short lines on what changed and why. No trailers: no `Co-authored-by` for a tool, no "Generated with" line. The engine strips any it finds and keeps a real person's lines.
3. Work item: when `crav1/specs/<slug>/work-item.md` has a `Work item: <id>` line, pass `item <id>`. The engine adds the mention as the last line in the repo's form: `AB#<id>` on GitHub, `#<id>` on Azure DevOps. No file, no mention; never invent one.
4. Tasks: when the commit clearly does one or more of the slice's tasks, pass `tasks T1 T2`.
5. Preview:

   `ship commit <slug> files <path> <path> message "<subject>

   <body>" [item <id>] [tasks <T>...]`

   The preview lists the files, the branch and the final message. Show it, ask for the one yes, then run the same words with `yes`.

The engine commits with the repo's own identity and records `commit.created`, so a later import of source changes skips this commit. When the kit lives in the same repo, it also commits that one log line in a record commit of its own.

## push

`ship push <slug>` pushes the current work branch and sets its upstream on the first push. It is never forced. Refused on a base branch, and when the remote branch has commits this one lacks: then the step is catch-up, never force.

The kit's own spec files and log are not pushed by this word. Pushing them is the owner's choice: ask, never push them unasked.

## catch-up

`ship catch-up <slug>` brings the base branch (and the remote's copy of this branch) in by merging. Never rebase, never squash. It is refused while the work tree has changes that are not committed: commit them first.

On a conflict the engine stops and lists the files. Nothing is settled for the owner. Show the list; when asked, help settle each file by hand, then commit the settled files with `ship commit`, naming them.

Keep both repos caught up when the kit lives beside the code: `ship catch-up <slug>` for the kit's own repo, and `ship catch-up <slug> repo <name>` for the code repo.
