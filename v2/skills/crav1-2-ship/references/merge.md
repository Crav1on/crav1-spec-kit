# merge-pr, tidy-up

## merge-pr

`ship merge <slug>` merges one pull request of the spec with a merge commit, and only when every check is green. There is no squash and no rebase; never offer either.

1. **Which one.** With one open pull request the engine names it. With two or more it lists them and asks: ask the user that one question, then run `ship merge <slug> pr <n>`. Never pick the newest yourself.
2. **Preview** with `ship merge <slug> [pr <n>]`. The engine reads the pull request and its checks on the host. It is refused when any check is pending, failing or cancelled (it lists them), when the checks cannot be read (never assumed green), and when it is a draft. A failing check that is a bug: the refusal names `/crav1-2-build fix-bug <slug> "<what fails>" seen-in-ci`; name it, never run it.
3. **Approval gate.** When an approval with no recorded yes holds the pull request's tasks, a test-only, docs-only or chore-only change is an implied approval: the merge records it and its merge line says `Approval implied: <kind> change (T<n>)`. Any other change is refused with one card: **Wait for the approval (Recommended)** or **Skip it, with a reason**. On a skip, run `/crav1-2-walk record-approval <slug> gate merge skip reason "<reason>"` with the user's typed reason and its yes, then merge again; the merge line carries the reason. Never a silent skip.
4. **Reviews.** When a reviewer's latest review says changes needed, the merge is refused and names the reviewer. Only when the user asks: `merge-anyway`, then its own yes.
4. **The branch.** The host deletes the source branch, unless `keep-branch` is said or another open pull request still goes into that branch; the preview says which and why.
5. When all is green, the preview names the pull request, the head commit it checked, the checks and the branch. Ask for the one yes, then run the same words with `yes`. `on-branch` and `for-release` are accepted and passed on as they are.

A pull request merged or closed on the host itself is not refused: the preview says so, and the yes records `pr.merged` or `pr.closed`.

The engine pins the head commit it checked. When the head moved in between, or the host refuses (branch protection, a required review, a policy), nothing is merged and nothing is recorded. Print the host's reason as the engine gives it; never retry on your own.

After a merge the engine records `pr.merged` and, when the host deleted the source branch, `branch.deleted`, then ticks the merged branch's tasks and any finished task still unticked.

Then it reads the runs on the base branch for the pipelines mapped to it (`/crav1-2-add-to-sot map-cicd` maps them), read only. The ending gets one line per pipeline: pass, fail, pending, or no run seen yet. When a run failed, the ending names `/crav1-2-build fix-bug <slug> "<what fails>" seen-in-ci`; name it, never run it. Nothing about the runs is posted anywhere.

## tidy-up

`ship tidy <slug>` runs after a merge the log shows. It switches to the base branch, fast-forwards it from the remote, and deletes the merged local branch only when git confirms it is in the base branch. It never deletes a branch that is not merged, and never touches a branch the log does not show as merged.

Preview with `ship tidy <slug>`, ask for the one yes, then run the same words with `yes`.

When the kit lives in the same repo, the log's newest lines (the pull request and the merge) come along to the base branch uncommitted. Name that once: they go in with the next commit of the kit's files. Do not commit them unasked.
