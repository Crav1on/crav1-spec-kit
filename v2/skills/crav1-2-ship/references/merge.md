# merge-pr, tidy-up

## merge-pr

`ship merge <slug>` merges the slice's open pull request with a merge commit, and only when every check is green. There is no squash and no rebase; never offer either.

1. Preview with `ship merge <slug>`. The engine reads the pull request and its checks on the host. It is refused when any check is pending, failing or cancelled (it lists them), when the checks cannot be read (never assumed green), and when the pull request is a draft, closed or already merged.
2. On a refusal, print the list. Do not retry on your own; run the preview again when the owner says the checks have finished.
3. When all are green, the preview names the pull request, the head commit it checked, and the checks. Ask for the one yes, then run the same words with `yes`.

The engine pins the head commit it checked. When the head moved in between, or the host refuses (branch protection, a required review, a policy), nothing is merged and nothing is recorded. Print the host's reason as the engine gives it.

After a merge the engine records `pr.merged` and, when the host deleted the source branch, `branch.deleted`.

## tidy-up

`ship tidy <slug>` runs after a merge the log shows. It switches to the base branch, fast-forwards it from the remote, and deletes the merged local branch only when git confirms it is in the base branch. It never deletes a branch that is not merged, and never touches a branch the log does not show as merged.

Preview with `ship tidy <slug>`, ask for the one yes, then run the same words with `yes`.

When the kit lives in the same repo, the log's newest lines (the pull request and the merge) come along to the base branch uncommitted. Name that once: they go in with the next commit of the kit's files. Do not commit them unasked.
