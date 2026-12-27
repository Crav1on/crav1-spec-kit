# review-pr

1. `review pick <pr>`: the pull request, its state and head. A merged or closed one stops; it is never reopened. When it prints a re-review plan, say so and follow `re-review` instead.
2. `review read <pr>`: the checks, the threads, the commits, the changed files, the capped diff, the slice files and the verify rows of the branch's tasks. When a ref is missing it names the fetch; say it and stop until the user fetches. A secret line (`Finding (blocker): a secret ...`) is a blocker; never repeat its value.
3. `review threads <pr> as-reviewer`: where the pull request stands, and the threads waiting on you.
4. `review areas <pr>`: the areas and the check list every review walks (spec and tasks, tests, secrets, merge order).

## Review each area

For each area, read its files in the diff and the spec, task and verify lines the engine printed for it. Check:

- **Spec and tasks.** Does the change do what the tasks and the acceptance checks say, and nothing they do not? When the engine says "no plan exists yet", say so in your opening line: the review checks against the tasks and the change.
- **Tests.** Is each changed behaviour covered by a test? Name the test to add.
- **Secrets.** Any secret the engine found is a blocker.
- **Merge order.** Other open branches of the slice the engine named.

Keep only real findings. No praise, no table, first person.

## Draft and post

Write the findings to a temporary file outside the repository, one per line, at most 120 lines:

```text
opening: I read the change against T1 and T2.
blocker: src/app/store.py:42 The password is written to the log.
bug: src/app/feed.py:10 The retry count ignores the setting.
test: tests/test_feed.py:1 Add a test for the late file.
question: Should the default stay at thirty seconds?
```

Write the findings in plain words: the review is read outside the kit, so it says "feature" and names no kit word, task handle or kit path; `review post` refuses a block that does. Run `review draft <pr> findings-file <path>`.

`review draft` and `review post` run the personal-data and secrets check on the block, and `review post` runs it on the posted text the host returns, before the review is recorded. A secret is always removed, never a choice, and named by kind only. Personal data follows the data policy. Show the `Secrets removed` and `Personal data removed` lines; when the posted text on the host still holds one, tell the user to edit the comment there.

**Never repeat a point.** The draft reads the comments and reviews already on the pull request and drops every point already raised. Tell the user each `Skipped point N` line: which point, who raised it and where. A `Point N may repeat` line is yours to judge: when it does repeat, drop it from the findings file and draft again. When the draft says there is nothing new to post, say so and stop: nothing is posted.

**The security line** (`Security (shown here only, never posted)`) is for the user, in chat only. Show it under the verdict. Never put it, or any handle it names, in the block.

Show the verdict and the block. Save the block to a temporary file outside the repository. Then ask one question, nothing posted yet:

- **post (Recommended)**: posts exactly this block and the vote.
- **I'll post it myself**: you paste it; say "posted" when it is up.
- **do not post**: nothing is posted or recorded.

Where the host has no cards, the choice words are `post`, `myself`, `stop`.

- On **post**: `review findings <pr> findings-file <path> yes` (the findings as events, each with its `FN` handle), then `review post <pr> body-file <path> head <sha> yes` with the head the draft printed. It prints what it compared with the posted text. When it says the head moved since the read, follow `re-review`.
- On **myself**: wait for "posted", then `review findings <pr> findings-file <path> yes` and `review posted <pr> verdict <verdict> head <sha> yes`.
- On **do not post**: stop. Nothing is recorded.
