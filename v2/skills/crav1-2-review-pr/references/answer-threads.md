# answer-threads

You are the pull request's author, working the threads waiting on you.

1. `review fix-plan <pr>`: one row per thread waiting on the author, each **fix**, **skip**, **pushback** or **decision**, with a why. Show the rows and ask "Apply this fix plan?" The user may change any row; nothing is applied before the answer.
2. Then one thread at a time, in the plan's order:
   - **fix**: the smallest change that answers the thread, and a test when the thread asked for one. Commit it on the pull request's head branch, one commit per thread, with `commit <slug> files <path>... message "<text>"` (preview, then the yes). Never on a base branch. Draft the reply in first person, naming the commit.
   - **pushback**: no code change. Draft a reply in first person saying why, naming no commit.
   - **decision**: name it as an open question for the user; edit no spec.
   - **skip**: nothing.
3. Push once at the end with `commit <slug> and-push` after one yes.
4. Check each drafted reply with `review plain` (the reply on stdin): replies are read outside the kit, so they say "feature" and name no kit word, task handle or kit path. Reword any reply it refuses. Show the drafted replies. The user posts them inside the threads (thread replies are not posted by the engine). A reply is never a review: never record it with `review posted`, which takes kind `review` or `re-review` only.

Never resolve a thread for the user, and never post a reply yourself.
