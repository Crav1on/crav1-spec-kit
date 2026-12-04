# crav1-review-pr: fix

Read when the invocation contains the word `fix` (1.216.0). This file replaces the review sections in `SKILL.md` for this run. Do not read them. A review, with no `fix` word, still follows those sections.

Command: `$crav1-review-pr fix` or `$crav1-review-pr fix <pr>`.

This is the author's side, and the case where you promised code in a thread. It does not judge whether the pull request can ship.

## Which pull request

The one named in the turn. With no number, use the one open pull request on the current branch (`scripts/pr_common.py find --branch <current>`). Several, or none: ask which one and stop. It must be open. A draft counts. Anything else: stop and say the state. Do not reopen it.

## Read

Read the PR note on disk and the open review threads waiting on the signed-in user. Also read a thread where you promised code, even when the last message was not aimed at you. Read threads the same way `$crav1-pr-status` does, read-only. Skip system and bot threads.

Write that read to a threads file in the shape `scripts/fix_review.py` describes. Then run the plan. Pick the interpreter as `crav1-docs/reference/running-scripts.md` says. Read the JSON directly. Do not pipe it.

```text
<interpreter> -X utf8 scripts/fix_review.py plan --threads <file> --note <PR note> --you <name> --role <author|reviewer> --pr <n>
```

Do not classify the threads yourself. The script's rows are the plan. `pr_common.py` `candidate_state` is how a decision row becomes `$crav1-add-to-spec` rather than an open question. The script already calls it.

## The plan

Show one row per thread from `table`: the thread, the action (`fix`, `skip`, `pushback` or `decision`), and the one-line why. Then stop. Nothing is committed, posted, or written until a yes.

Show the script's `card` (1.221.0). Its question names what the reviewers asked or what you promised, and each label says the outcome:

Card: The reviewers on pull request 71 asked for 2 changes. Make them and draft the replies?
- **Make the 2 changes and draft the replies (Recommended)**: one local commit per change on the pull request's branch (not pushed, only you); the replies are shown before anything is posted.
- **Leave it, the threads stay open**: nothing is committed or posted.
- **Stop, nothing changes**: nothing is committed, written or posted.

When a reply you already posted promised a change that a closed or quiet thread would skip, the row is a `fix` with `contradiction: true`, and the card leads with it: **Make the change and draft the reply (Recommended)**, **Leave it, the thread stays open with an unkept promise**, **Stop, nothing changes**. There is no option to follow the skip.

A `decision` row is not a code change. When `handoff` is set, name that command (`$crav1-add-to-spec pr<n> candidates`) and do not run it. When `open_question` is true, say to record it as an open question and do not change the code. Do not edit `spec.md`. Do not write the question in this run.

A `pushback` row is a comment that is wrong or out of scope. Do not change the code for it.

## On yes

Each `fix` row is its own commit on the pull request's head branch. The subject is the row's `commit_subject`. When `needs_test` is true, that commit adds the test the comment asked for. Then run the project's tests. Do not push.

If the head is a base branch (`main`, `master`, `develop`, `release/*`, or the repo's `Merges into` branch), stop as `crav1-create-feature-branch` `references/code-branch.md` says. Do not commit on it.

A `skip`, a `pushback`, and a `decision` do not change the code.

When the branch needs the target's commits, say merge develop into the branch. Never say rebase. Never suggest a force-push.

## Replies

After the commits, draft one reply for each `fix` and `pushback` row:

```text
<interpreter> -X utf8 scripts/fix_review.py reply --threads <file> --note <PR note> --thread <id> --sha <sha> --pr <n>
```

Show the exact `text` in a fenced block. A `fix` reply names the fixing commit. A `pushback` reply is the disagreement, and it names no commit. The text is kit-neutral: no skill, spec, plan, task, note, or tool name. It never says rebase. Since 1.221.0 the script also drops kit bookkeeping (task ids, verify rows, ticks, specs commits, walk state) with skill `crav1-pr-status` `scripts/plain_reply.py` before the card shows the text, and lists what it dropped in `kit_words_dropped`; the facts about the work stay.

Then one card per thread, the same confirm pattern as `$crav1-open-pr` comments (`crav1-open-pr` `references/existing-pr.md`, "Edit before posting"). The script's `card` is that card.

Card: Post this reply in thread 104?
- **Post the reply in thread 104 (Recommended)**: Post the text exactly as shown in thread 104 on the pull request (the team sees it). Nothing is posted until that yes.
- **Leave it unposted, keep the draft**: Post nothing and keep the draft.

Hint: `Type your changes, e.g. drop the second line`.

A typed answer is a redraft. Run the same reply command with `--edit "<their words>"`, show the whole text again, and offer the same card. `drop the second line` removes the second paragraph. A yes from before the redraft does not count. Post only on a yes to the latest text.

Post inside the existing thread. Pass `--yes` only after that yes. Never edit anyone else's comment. Never open a new thread for this reply. A decision or a skip has no reply.

```text
<interpreter> -X utf8 scripts/gh_threads.py reply --repo <owner/name> --pr <n> --thread <id> --file <reply file>
<interpreter> -X utf8 scripts/ado_threads.py reply --pr <n> --thread <id> --file <reply file>
```

The script's `lands` line is the chat line for the post. It names what is posted, the thread, and that reviewers on the pull request see it.

## The PR note

After the plan's yes, and again when a reply is posted, record the rows:

```text
<interpreter> -X utf8 scripts/fix_review.py note --note <PR note> --threads <file> --date <YYYY-MM-DD> --sha <id>=<sha> --replied <id> --yes
```

`--yes` writes `## Fix record, <date>` and one `- Fix:` line per thread. A fix that has a commit sets the matching Point to `done <short sha>`. A decision or a pushback does not change the Point. Without `--yes` the script only previews. The script's `line` names the file, that you and the next `$crav1-review-pr` see it, and that reviewers on the pull request do not.

Do not commit the note here. The ending names `$crav1-finalize-commit`.

## Push

Nothing is pushed without a yes in this turn. After the commits, ask once: push the branch, or not yet. A yes runs `git push`. Never `--force`. A rejected push is fixed by merging the remote branch in. Say merge develop into the branch. Never say rebase.

## Ending

The plan turn stops at the card. It has no Run next.

After the replies, end as `crav1-docs/reference/run-ending.md` says. When the PR note is uncommitted, Run next is `Commit the PR note:` with `$crav1-finalize-commit`, then `Then push the specs repo:` with `git push`, each command alone in its code span. The code branch's push stays the separate yes above. No `Next:` line.

## When other runs should name this command

A review, `$crav1-pr-status`, and `$crav1-help` name this command when threads wait on the author, or you promised code. They run `scripts/fix_review.py suggest` and, when `suggest` is true, use its `label` and `command` as the first Run next. When `suggest` is false, they do not name `fix`. They do not run this file.
