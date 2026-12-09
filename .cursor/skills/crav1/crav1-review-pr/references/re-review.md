# crav1-review-pr: re review

Read only when the pointer in `SKILL.md` sends you here (scoped read 1.214.0).

## Re-review

Plain `/crav1-review-pr <pr>` is a re-review when the PR note already holds an earlier review by the same reviewer (a `## Comment as drafted`, `## Comment as posted` or `## Kit record` section, or a Point tagged `from review-pr`). The script compares the `reviewer:` field on the `- Reviewed:` line with the current reviewer. Another reviewer, or no recorded reviewer, is a fresh full review (1.228.0). The word `full` forces a fresh full review. `/crav1-pr-status` is the thread-only check; it does not re-review the code.

Run the script before reading the diff, with the interpreter `crav1-docs/reference/running-scripts.md` picks. Read its JSON unpiped.

```text
<interpreter> -X utf8 scripts/re_review.py plan --note <PR note> --repo <code checkout> --to <head sha> --base <target branch> [--full] [--reviewer <id>] --date <YYYY-MM-DD> --yes
```

`<id>` is your stable host identity, never a display name: read it as skill `crav1-add-to-spec`, `references/pr-threads.md` **Who is signed in** says, else git `user.email` in the specs repo; leave it out when none can be read. `--yes` writes the PR note only. `lands.line` is the chat line: the file, seen by you and the next `/crav1-review-pr`, not by reviewers on the pull request.

`mode` decides the read:

- `first`: no earlier review. Do the full review.
- `re-review`: read `files` (the new commits since the recorded SHA) in full, and `touched_old` (old callers, tests and config a search found using the changed names). Then one short pass over the whole pull request diff for clashes between old and new code only: duplicated logic, contradicting settings, tests that no longer cover.
- `full`: do the full review; the kit record says `reason`. No full SHA, an old SHA not in the checkout or not an ancestor of the head, a touched area of half the pull request's files or more, the word `full`, or an earlier review by another reviewer or one that does not say who reviewed.

**Another reviewer's earlier review (1.228.0).** `reviewer_check` `other` or `unknown`: the chat shows `earlier_review_line` once, after the verdict. The postable block is a normal first-review block: no `Re-review at <sha>` line, no `### Since last time`. Name a person only as the host shows them. Never add a handle or alias in parentheses after a name unless the host shows that handle for that same person. When the earlier reviewer is not the current user, say `another reviewer`.

`excluded_files` and `excluded_merges` came in by merging the target branch, or `develop`, into the pull request branch. Do not flag that code. `coverage` goes into the kit record as printed; on a re-review it is `re-reviewed from <old sha> to <new sha>, plus N touched old files`.

`points` marks earlier Points by the `/crav1-pr-status` rule: `done <sha>` only when an own commit touched the anchor; no commit, no `done`. A file that changed while the anchored lines did not stays open with `changed in <sha>, check it`. A general point stays unchanged. Read threads with `scripts/ado_threads.py list --pr <n>`, or the GitHub reads in skill `crav1-add-to-spec`, `references/pr-threads.md`. A resolved thread whose point is not `done` is `resolved but still open`.

The script writes `- Reviewed: <full sha> | <YYYY-MM-DD> | <coverage> | reviewer: <id>` (kept when `--reviewer` is left out). The same reviewer's next run starts at that SHA.

**Lines from the current head (1.114.1).** Before any status, fetch the pull request's two branches again (fetch only) and take the head commit the host reports now. Read every file and compute every line number from that commit, never from the PR record, the kit record, an earlier draft or the comment as posted. For each earlier point, find its code at the new head (same line text, else same function or block). When the code moved, link the new lines. When it cannot be found, the point is fixed or no longer relevant. Name the head commit the links were read at.

Each earlier finding gets one line before the new findings; the script's mark wins over a guess:

- **Fixed:** `done <sha>`. Name that commit; the Point becomes `done <short sha>`.
- **Partly fixed:** `check it`. Say what is left.
- **Still open:** the anchor was not touched, or the problem is still there.
- **No longer relevant:** note `removed`, or the code was rewritten so it no longer applies.

Never mark `done` when the script did not. When the diff does not settle a `check it` point, say so. Status lines and replies follow [Comment style](../SKILL.md#comment-style): first person, friendly, varied ("Thanks, this looks sorted now in `abc1234`", "I think there is still a little bit left here: …"); a still-open finding is said softly.

**Nothing new: no comment (1.221.0).** Run `scripts/re_review.py post-plan --pr <n> --sha <head sha>` with `--new-findings <n> --questions <n> --nits <n> --still-open <n>`, plus `--author-reply <thread>:<comment>` when the author replied and `--host github` on GitHub. No new finding and no question answers `quiet: true`: post no comment. Its card sets the vote only, **Approve, no comment (Recommended)** (or **Approve with suggestions, no comment** when only nits remain) or **Leave the vote as it is**; on yes run its `command` (`ado_threads.py vote --pr <n> --vote <vote> --yes` or `gh_threads.py approve --repo <owner>/<repo> --pr <n> --yes`) and print its `line`. A still-open earlier finding leaves the vote as it is. `like` only where the host allows it.

Otherwise the reply starts with `Re-review at <sha>` (the head SHA reviewed). Earlier points go under `### Since last time`, new points under the normal sections (`references/comment-layout.md` **Re-review**). `### Since last time` lists only points the reviewers saw. A new finding matching a Point tagged `not posted` stays in the chat with its mark unless the user says to include it (1.67.0). The ship-or-not rule counts still-open, partly-fixed and new first-section findings. Where it is posted: `references/posting.md`. The old review comment is never edited.
