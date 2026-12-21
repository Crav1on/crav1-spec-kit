# re-review

With the option `full-review`, run `review pick <pr> full` and follow `review-pr` instead: the whole change, not only what changed.

1. `review pick <pr>`. When your last recorded review was yours, it prints the commits and the files since that review's head and says "Re-review reads only these". Otherwise it says why it is a full review (no recorded review, another reviewer's review, the old head is not an ancestor, half the files or more changed, or `full` was given); then follow `review-pr` instead.
2. `review threads <pr> as-reviewer since-last`: only what changed since your last review. "Nothing new since your last review" ends the re-review: say so and stop.
3. Read only the listed commits and files in `review read <pr>`. Do not re-review what did not change.
4. Check the threads you opened: is each one done by a listed commit? Say which are and which are not.

## Draft and post

Write the findings to a temporary file outside the repository, as `review-pr` does, then run `review draft <pr> findings-file <path> kind re-review`. The block starts `Re-review at <sha>` with `Since last time`.

Show the verdict and the block, save the block outside the repository, and ask the same one question as `review-pr`, nothing posted yet: **post (Recommended)**, **I'll post it myself**, **do not post**.

- On **post**: `review post <pr> body-file <path> kind re-review yes`.
- On **myself**: wait for "posted", then `review posted <pr> verdict <verdict> kind re-review yes`.
- On **do not post**: stop.
