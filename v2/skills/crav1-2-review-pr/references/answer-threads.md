# answer-threads

You are the pull request's author, working the threads waiting on you.

1. `review fix-plan <pr>`: one row per thread waiting on the author, each **fix**, **skip**, **pushback** or **decision**, with a why. Show the rows and ask "Apply this fix plan?" with the engine's `card_text`; when a reply you posted promised a change, that row comes first and the card leads with keeping the promise. The user may change any row; nothing is applied before the answer.
2. `review nominate <pr>`: each **fix** row goes into the fix queue for `fix-item` (one nomination per thread, kind thread). Show what it would nominate; it writes after the same yes.
3. Then one thread at a time, in the plan's order:
   - **fix**: the smallest change that answers the thread, and a test when the thread asked for one, one commit per thread on the pull request's head branch. Never on a base branch. `fix-item` builds it from the queue. When the user asks to fix it here and now, commit it with `commit <slug> files <path>... message "<text>"` (preview, then the yes). Draft the reply in first person, naming the commit.
   - **pushback**: no code change. Draft a reply in first person saying why, naming no commit.
   - **decision**: name it as an open question for the user; edit no spec.
   - **skip**: nothing.
4. Push the fixes made here once at the end with `commit <slug> and-push` after one yes.
5. Check each drafted reply with `review plain` (the reply on stdin): replies are read outside the kit, so they say "feature" and name no kit word, task handle or kit path. Reword any reply it refuses. Show the drafted replies. The user posts them inside the threads (thread replies are not posted by the engine). A reply is never a review: never record it with `review posted`. Once the user says a reply is posted, record it on its thread with `review thread <pr> <thread> reply "<text>" yes`: the status is set by script and the login is the signed-in host user.

Never resolve a thread for the user, and never post a reply yourself.
