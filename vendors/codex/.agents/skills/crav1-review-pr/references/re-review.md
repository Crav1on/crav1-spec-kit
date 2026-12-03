# crav1-review-pr: re review

Read only when the pointer in `SKILL.md` sends you here. The scoped read is 1.214.0. The line-number rule from 1.114.1 is unchanged.

## Re-review

Plain `$crav1-review-pr <pr>` is a re-review when the PR note already holds an earlier review: a `## Comment as drafted` or `## Comment as posted` section, a `## Kit record`, or a Point tagged `from review-pr`. No extra word is needed. The word `full` forces a fresh full review of the whole pull request. `$crav1-pr-status` is the thread-only check. It does not re-review the code.

Run the script before reading the diff. Pick the interpreter as `crav1-docs/reference/running-scripts.md` says. Read the JSON directly. Do not pipe it.

```text
<interpreter> -X utf8 scripts/re_review.py plan --note <PR note> --repo <code checkout> --to <head sha> --base <target branch> [--full] --date <YYYY-MM-DD> --yes
```

`--yes` writes the PR note and nothing else. `lands.line` is the chat line for that write. It names the file and who sees it: you and the next `$crav1-review-pr`. Reviewers on the pull request do not.

`mode` decides the read:

- `first`: the note has no earlier review. Do the full review.
- `re-review`: read `files` in full. Those are the new commits since the recorded SHA. Also read `touched_old`, the old files a search found using the changed names (callers, tests, config). Then a short pass over the whole pull request diff, from the target branch to the head, looking only for clashes between the old code and the new: duplicated logic, contradicting settings, tests that no longer cover. Do not re-read the rest of the pull request line by line.
- `full`: do the full review and say `reason` in the kit record. The note had no full SHA, the old SHA is not in the checkout or is not an ancestor of the head, the touched area is half the pull request's files or more, or the word `full` was given.

`excluded_files` and `excluded_merges` came in by merging the target branch, or `develop`, into the pull request branch. Leave them out. Do not flag that code.

`coverage` is copied into the kit record as the script printed it. On a re-review it is `re-reviewed from <old sha> to <new sha>, plus N touched old files`.

`points` marks earlier Points from those new commits, by the same rule as `$crav1-pr-status`: `done <sha>` only when an own commit touched the anchor. Otherwise the point stays `open`, or the status it already had. No commit, no `done`. A file that changed while the anchored lines did not stays open, and the note says `changed in <sha>, check it`. A general point stays unchanged. Read the threads with `scripts/ado_threads.py list --pr <n>` on Azure DevOps, or the GitHub reads in skill `crav1-add-to-spec`, `references/pr-threads.md`. A thread the host shows resolved whose point is not `done` is `resolved but still open`.

The PR record line the script writes is `- Reviewed: <full sha> | <YYYY-MM-DD> | <coverage>`. The next run starts at that SHA. A note with no full SHA falls back to a full review.

**Lines from the current head (1.114.1).** Before any status, fetch the pull request's two branches again (the same fetch-only rule as a first review) and take the head commit the host reports now. Read every file and compute every line number from that commit, never from the PR record, the kit record, an earlier draft or the comment as posted: those keep the old lines. For each earlier point, find its code at the new head (the same line text, else the same function or block) and link the lines it is on now. When the code moved, link the new lines. When it cannot be found, the point is fixed or no longer relevant, not linked to its old lines. Name the head commit the links were read at in the chat.

Go through each earlier finding, one line each, before the new findings. The script's mark wins over a guess:

- **Fixed:** the mark is `done <sha>`. Name that commit. The Point becomes `done <short sha>`.
- **Partly fixed:** the script says `check it`. Say what is left.
- **Still open:** the anchor was not touched, or the problem is still there.
- **No longer relevant:** the script's note is `removed`, or the code was rewritten so the finding no longer applies.

Do not mark a point `done` when the script did not. When the diff does not settle a `check it` point, say so.

Status lines and thread replies follow [Comment style](../SKILL.md#comment-style): first person, friendly, varied, for example "Thanks, this looks sorted now in `abc1234`" or "I think there is still a little bit left here: …". A still-open finding is said softly, with the same information.

**Nothing new: no comment (1.221.0).** Run `scripts/re_review.py post-plan --pr <n> --sha <head sha>` with the counts: `--new-findings <n> --questions <n> --nits <n> --still-open <n>`, plus `--author-reply <thread>:<comment>` when the author replied and `--host github` on GitHub. With no new finding and no question it answers `quiet: true`: post no comment. Its card sets the vote only, **Approve, no comment (Recommended)** (or **Approve with suggestions, no comment** when only nits remain) or **Leave the vote as it is**; on yes run its `command` (`ado_threads.py vote --pr <n> --vote <vote> --yes` or `gh_threads.py approve --repo <owner>/<repo> --pr <n> --yes`) and print its `line`. A still-open earlier finding leaves the vote as it is. `like` is optional: like the author's reply only where the host allows it, and say nothing when it cannot. A comment is posted only for a new finding or a question, as below.

The reply starts with `Re-review at <sha>`, the head SHA the script reviewed. Earlier points go under `### Since last time` and new points under the normal sections (`references/comment-layout.md` **Re-review**). `### Since last time` lists only points the reviewers saw. A new finding that matches a Point tagged `not posted` is shown in the chat with its mark and kept out of the comment unless the user says to include it (1.67.0). The ship-or-not rule counts still-open, partly-fixed, and new first-section findings. Where the reply is posted is `references/posting.md`. The old review comment is never edited.
