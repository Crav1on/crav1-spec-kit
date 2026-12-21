---
name: crav1-2-review-pr
description: >-
  Reviews a pull request: picks it, reads its state, checks, threads and
  diff, reviews each area against the spec, the tasks and the verify report,
  drafts the review block, and posts it only after one yes. Re-reviews only
  what changed since your last review, says where a pull request stands, and
  works the threads waiting on the author. Use when the user runs
  /crav1-2-review-pr with review-pr (or a bare pull request), re-review,
  pr-status or answer-threads. The engine reads and records; you judge.
---

# Review a pull request

Usage: `/crav1-2-review-pr <word> <pr>`, or `/crav1-2-review-pr <pr>` for `review-pr`. A pull request is `123`, `pr82`, `PR 82`, `#82`, its URL, or `<repo> <n>`.

The engine reads the host and git, prints what it found, and records what was posted. You review and draft the words. Never run `git`, `gh` or `az` yourself, never check out, commit or push in a review, and never edit code, `spec.md`, `plan.md`, `tasks.md` or `verify.md` while reviewing. Never edit a file the engine writes: the events log and the views.

Engine: `python -X utf8 -m crav1_2` with `~/{{PROJECT_DIR}}/engine` on `PYTHONPATH` (in this kit repo, `v2`). Print its text as it is, with at most one lead sentence. Do not pipe or redirect the engine output.

## Words

Take the word that is already in the invocation. Do not ask which word it was. Read exactly one reference for the word, then follow it. Read nothing else.

| Word | Read |
| --- | --- |
| `review-pr` | `references/review-pr.md` |
| `re-review` | `references/re-review.md` |
| `pr-status` | `references/pr-status.md` |
| `answer-threads` | `references/answer-threads.md` |

A bare pull request means `review-pr`. `re-review` takes `full-review` for a full review. Any other word, or none: run `python -X utf8 -m crav1_2 words card review-pr plain`, print its text, ask which pull request, and read nothing yet. Never pick the newest pull request yourself.

## Every word

- **Nothing is posted without a yes.** The review block, a vote and a reply reach the host only after the user's one yes, through `review post ... yes`. Thread replies are drafts the user posts.
- **Two setups.** When the code lives in a repo beside the kit, add `repo <name>` (a name `repos list` prints) to every engine call. Specs and the log stay where the kit lives, in the path the engine prints.
- **Read-only words.** `review pick`, `read`, `areas`, `threads`, `fix-plan`, `draft` and `record` take no yes and write nothing.
- **Areas.** `review areas` lists the review areas by folder. Review them one at a time here. A later rework hands one area to one fresh reviewer worker with a handover, then a final pass; that is not built yet.
- **Refused.** A line that starts with `Refused:` stops the step. Print it and do what it names next. Never work around it, and never try the other host.
- **Ending.** The engine ends with `Run next:`. Print it as it is. Do not run the command it names.
