# crav1-review-pr: posting

Read only when the pointer in `SKILL.md` sends you here. Moved word for word from `SKILL.md` in 1.71.0; the rules are unchanged.

## Post it

After the paste-ready block, offer to post. One question. Use the questions tool when it is available. Say it posts under the user's own account as one comment, and name the vote it will set. Options: **post**, **I'll post it myself**, or **do not post** (1.67.0). Nothing posts without that yes. **I'll post it myself** ends the run with `When it's posted, say "posted" here, or run /crav1-review-pr <repo> <n> comment-posted.`

On yes (1.66.0):

1. A first review posts the block as **one comment**. No inline threads. GitHub: one review whose body is the block, submitted with the vote (`gh api repos/<owner>/<repo>/pulls/<n>/reviews` with `body` and `event`). Azure DevOps: one pull request thread whose comment is the block, then the vote. Post with `scripts/ado_threads.py post --pr <n> --file <block file> --yes` (1.172.0): it always opens a new top-level thread and reads az output safely on Windows.
2. The vote follows the verdict: Changes needed is **Request changes** (GitHub) or **Wait for author** (Azure DevOps); Approve with comments is **Comment** or **Approve with suggestions**; Approve is **Approve**. Never Reject.
3. A re-review that found nothing new posts no comment and only sets the vote (1.221.0, `references/re-review.md`). On a re-review (1.214.0), never edit the old review comment. Pick the interpreter as `crav1-docs/reference/running-scripts.md` says. Run `scripts/re_review.py post-plan --pr <n> --sha <head sha> --thread <id> --thread-status <status> --link <old url> --finding <path:line>` and follow its JSON. The reply starts with `Re-review at <sha>`. When the old thread is open, post that reply inside it: Azure DevOps `scripts/ado_threads.py reply --pr <n> --thread <id> --file <file> --yes`; GitHub `scripts/gh_threads.py reply --repo <owner>/<repo> --pr <n> --thread <id> --file <file> --yes`. When that thread is closed or resolved, or the comment is missing, post a new top-level thread (Azure DevOps: `pullRequestThreads` POST with `parentCommentId` 0, the same as the open-pr comment, `scripts/ado_threads.py post`) or a new review (GitHub), and link the old comment. A new finding tied to a line gets its own thread on that line: `scripts/ado_threads.py inline --pr <n> --path <path> --line <n> --file <file> --yes`, or `scripts/gh_threads.py inline --repo <owner>/<repo> --pr <n> --commit <sha> --path <path> --line <n> --file <file> --yes`. Show every text in a fenced block, then one card, as `/crav1-open-pr` does in `references/existing-pr.md` (**Edit before posting**). The card asks to post those texts on PR `<n>`. Options: **Post it (Recommended)** and **Do not post**. A typed change is applied and shown again. Post only on a yes given after the latest text was shown. After the yes, print each `lands` line: the PR number, the thread or the path and line, and who sees it (reviewers on the pull request).
4. Follow-ups are never posted. Only the review block is posted: never the kit record, the read-only context section or the context file (1.113.0).
5. Check the post with `scripts/ado_threads.py compare --pr <n> --draft <block file>` on Azure DevOps (1.172.0); `same: true` means the posted text matches. Save the posted text at once (1.67.0): the body the host returns, its URL and date, under `## Comment as posted, <YYYY-MM-DD> (by <name>)` with the source line `Posted from this review on the user's yes: <comment URL>. …` (`references/comment-as-posted.md`). A failed post saves nothing.
6. On GitHub, when the signed-in user is the pull request's author, the host does not allow Approve or Request changes: post with event `COMMENT` and say `GitHub doesn't allow a vote on your own PR; posted as a comment.`
7. Never resolve a thread. On a re-review, after posting, offer to resolve existing threads whose points are now fixed. Resolve only on that yes.

When a post fails, say what failed and what already posted. Do not retry by another route.

## Azure DevOps threads (1.172.0)

`scripts/ado_threads.py` is the one way to read and post threads, and since 1.193.0 also to read votes, pushes and the description and to set a thread's status. Do not hand-roll `az devops invoke` with a redirect to a file, `az rest`, or a token request: on Windows that writes the console code page and the JSON fails to load. Its output is always UTF-8 JSON with accented characters intact.

- `ado_threads.py pr --pr <n>`: title, state, description, created date and reviewer votes.
- `ado_threads.py iterations --pr <n>`: pushes with their dates and head commits.
- `ado_threads.py set-status --pr <n> --thread <id> --status <status> --yes`: one thread, after the user's yes, read back from the host.

- `ado_threads.py list --pr <n>` prints every thread with its status, file and comments.
- `ado_threads.py compare --pr <n> --draft <file>` says whether a posted comment matches the draft (line endings and trailing spaces ignored).
- `ado_threads.py post --pr <n> --file <file> --yes` posts a new top-level thread. Without `--yes` it only previews.
- `ado_threads.py reply --pr <n> --thread <id> --file <file> --yes` posts a re-review reply in an open thread (1.214.0). It does not edit the old comment.
- `ado_threads.py inline --pr <n> --path <path> --line <n> --file <file> --yes` posts one thread on that line. Without `--yes` it only previews.
- Organization, project and repository come from the code repo's git remote (`--code-repo <path>`, default the current folder) since 1.182.0, so a post no longer returns 404 without them. `--org`, `--project` and `--repo` still override.

Add `--project`, `--repo` and `--org` when az has no defaults. It reads az's stdout as bytes and decodes UTF-8, then UTF-8 with a BOM, then cp1252.
