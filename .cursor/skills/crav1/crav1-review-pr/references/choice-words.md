# crav1-review-pr: choice words

Read only when the pointer in `SKILL.md` sends you here. Moved word for word from `SKILL.md` in 1.86.3; the rules are unchanged.

## Choice words

Exact words for bots and scripted runs. There are no `--flags`.

- No pull request: `branch` (1.80.0), see `references/branch.md`.
- Branches on disk older than the pull request: `fetch-pr-branches` / `use-disk` / `stop-pr-review`.
- The comment as posted (1.67.0): `comment-posted` (run only the record step, no review), `newest-comment` (several candidates: take the newest match by the signed-in user), `skip-comment-record` (do not record; the review goes on).
- Already reviewed (1.214.0): `full` (a fresh full review, even when the PR note has a reviewed SHA). With no word, a PR note that already holds a review by the same reviewer is a re-review (1.228.0).
- Threads waiting on you (1.216.0): `fix` (the author's side, and a reviewer who promised code). Read `references/fix.md`. With no pull request number, use the one open pull request on the current branch.

Read `references/azure-devops.md` ("Branches on disk: choice words") only when the branches-on-disk question comes up.

Read `references/comment-as-posted.md` ("Headless and bot runs") only when the record step runs headless or by a bot with no word.
