# commit, and-push

## Where it commits

A commit needs no spec. On any work branch it commits the files you name. On `main`, `master`, `develop`, the default branch and `release/*` the engine refuses and names the branch: then offer a work branch through `/crav1-2-ship new-branch <slug>`, with its own preview and yes.

On a spec branch (`spec/<slug>`) it commits spec work only: a commit that names tasks is refused there. Task commits go on the work branch.

## The spec context

The slug is optional. Said, or given by the branch name (`feat/<slug>`, `spec/<slug>`, `fix/<slug>`) of a spec the log knows, the commit takes that spec's context:

- the work item: the engine reads the `Work item: <id>` line of the spec's `work-item.md` and adds the mention as the last line, in the repo's form (`AB#<id>` on GitHub, `#<id>` on Azure DevOps). Pass `item <id>` only when the user names another one. No line, no mention; never invent one;
- the tasks: when the commit clearly does one or more of the spec's tasks, pass `tasks T1 T2`.

With no spec, the preview says `Spec: none; a plain commit.` Say nothing more about it.

## commit

1. Name the files. List each file that belongs to this change, one by one; never a folder, never "all". When it is unclear whether a changed file belongs, ask once, listing the candidates. Files the user did not name are left as they are, staged or not.
2. Draft the message in the commit style the preview names (`Style:`, from the settings). The `house` style: a subject of at most 72 characters in the imperative ("Add the nightly import"), a blank line, then a few short lines on what changed and why. Another style word: follow what that style says in the project's settings notes. No trailers in any style: no `Co-authored-by` for a tool, no "Generated with" line. The engine strips any it finds and keeps a real person's lines.
3. Preview:

   `commit [<slug>] files <path> <path> message "<subject>

   <body>" [item <id>] [tasks <T>...]`

   The preview lists the branch, the spec, the style, the files and the final message. Show it, ask for the one yes, then run the same words with `yes`.

The engine commits with the repo's own identity and records `commit.created`, so a later import of source changes skips this commit. When the kit lives in the same repo, it also commits that one log line in a record commit of its own.

## and-push

`and-push` added to the same words commits, then pushes the current work branch, the upstream set on the first push. Alone (`commit [<slug>] and-push`, no files) it only pushes. It is never forced. Every push catches up first, by merging: the remote's copy of the branch, then the base the branch was made from (the default branch when the log has no record of it). The event log merges by its union rule. A conflict only in generated views is rebuilt from the merged log and committed. Any other conflict stops the push with the files listed and the merge left as it is: show the list; when asked, help settle each file by hand, then commit the settled files, naming them, and run `and-push` again. A work tree with other uncommitted changes is refused: commit them first.

The kit's own spec files and log are not pushed unasked. Pushing them is the user's choice: ask once.
