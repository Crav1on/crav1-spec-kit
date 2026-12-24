# Review: read a pull request, review it, post after a yes (2.0.0-alpha.24)

`/crav1-2-review-pr` reviews a pull request against the spec, the tasks and the verify report. The engine reads the host and git and records what was posted; the model reviews and drafts the words. Nothing reaches the host without your one yes.

From 2.0.0-alpha.28 the skill words are `review-pr`, `re-review` (with `full-review`), `pr-status` and `answer-threads`; the engine words below stay. Everything posted is plain: `review post` runs the shared check, `review plain` (text on stdin), which refuses kit words, task handles such as `T3`, ids such as `task_...` and kit paths. Drafted replies go through `review plain` before you see them. A changes-needed review now blocks `ship merge` until `merge-anyway`.

## The words

Every word takes the pull request as `123`, `pr82`, `PR 82`, `#82`, a GitHub or Azure DevOps pull request URL, or `<repo> <n>`, and `repo <name>` from `.crav1-2/repos.json` as the ship words do. JSON by default, `plain` for text.

| Word | What it does | Writes |
| --- | --- | --- |
| `review pick <pr> [full]` | Finds the pull request and says its state and head; prints the re-review plan (below). | nothing |
| `review read <pr>` | State, checks (`ci-status`), threads (`pr-threads`), commits, changed files, the capped diff, the slice files and the verify rows of the branch's tasks; secrets by path and kind. | nothing |
| `review areas <pr>` | The change split into review areas by top folder, with the spec, task and verify lines for each, and the fixed check list. | nothing |
| `review threads <pr> [as-reviewer\|as-author] [since-last]` | Each thread's status, the verdict and `Ready:` lines, reply drafts. | nothing |
| `review fix-plan <pr>` | One fix, skip, pushback or decision row per thread waiting on the author; asks "Apply this fix plan?". | nothing |
| `review draft <pr> findings-file <path> [kind re-review]` | The paste-ready review block and its verdict. | nothing |
| `review record <pr>` | The reviews recorded for the pull request, newest last. | nothing |
| `review post <pr> body-file <path> [verdict <v>] [kind review\|re-review] [head <sha>] [yes]` | Without `yes`: the exact text and the vote. With `yes`: one comment on the host, then `review.posted`. | the host comment, `review.posted` |
| `review posted <pr> verdict <v> [kind review\|re-review] [head <sha>] [yes]` | Records a review you posted yourself. Nothing is sent to the host. | `review.posted` |
| `review findings <pr> findings-file <path> [yes]` | The review's findings as events, each with its `FN` handle; one already recorded on the pull request is not recorded again (2.0.0-alpha.39). | `review.ran` (target `pr`), `finding.recorded` (kind `pr`) |
| `review thread <pr> <thread> [reply "<text>"] [yes]` | One thread as the script read it: its status, the signed-in login, and the reply you posted (2.0.0-alpha.39). | `thread.recorded` |
| `review nominate <pr> [yes]` | Each fix row of the fix plan in the fix queue for `fix-item`; a thread already nominated and open is not nominated again (2.0.0-alpha.39). | `nomination.recorded` (kind `thread`) |

## Pick and read

`review pick` never picks the newest pull request: with no reference it asks which one. A branch name is not a pull request. A URL or `<repo> <n>` must match this remote or a `.crav1-2/repos.json` entry; otherwise it stops and names both. The pull request must be open (a draft counts); a merged or closed one stops and is never reopened. When the host CLI is not signed in, it says which one and stops; it never tries the other host.

`review read` reads the diff with git from the refs already on disk (`git diff <base>...<head>`); the engine never fetches. When a ref is missing it names the fetch that brings it. The patch is capped at 400 lines, then `N more lines: git diff <base>...<head> -- <path>`. The slice comes from the head branch's `branch.created` record; with no `plan.md` it says **no plan exists yet: the review checks against the tasks and the change**. A secret in an added line is a blocker finding that names the path and the kind, never the value.

## Areas (decision N)

`review areas` groups the changed files by top folder (root files form one area; at most 8, the rest in `other`) and lists, per area, the spec, task and verify lines that name its files or the branch's tasks. Every review also walks the fixed checks: spec and tasks, tests, secrets, and merge order (other open branches of the slice, else "the kit has none"). Each area is a unit a later rework can hand to one fresh reviewer worker that returns a handover, followed by a final pass over the handovers. That rework is not built in this alpha: the model reviews the areas one at a time.

## Threads

Each thread gets one status: **open**, **waiting on <name>**, **needs <name>** (a question), **agreed** (resolved, no commit proves it), **done <sha>**, **declined** (won't fix or by design on Azure DevOps). `done` is never guessed: it needs a commit after the last recorded review that changed the lines around the thread's anchor (`git log -L` on its file). With no anchor a resolved thread stays agreed with "changed, check it". Flags: `resolved, code unchanged` and `done, thread still active`. The `Ready:` line is `yes`, `no` with its reasons (open threads, agreed not done, draft, conflicts, failing check) or `merged`. Reply drafts are first person and are never posted. The mode is `as-reviewer` or `as-author` when you say it; otherwise it is guessed from whether the head branch is checked out, and said so. `since-last` shows only what changed since the last recorded review's head, or "Nothing new since your last review". A host that cannot be read shows the recorded state only, with its date.

## Draft and verdicts

The findings file sits outside the repository, at most 120 lines, one finding per line: `blocker:`, `bug:`, `test:` or `question:`, then an optional `<path>:<line>` and the text; `opening:` sets the opening line. The block: the opening line, `Verdict:`, then Blockers, Bugs, Tests to add and Questions, each item two lines with a link to the file and line on the head commit (GitHub and Azure DevOps link forms). Any blocker or bug is **Changes needed**; only tests or a question is **Approve with comments**; nothing is **Approve** with one plain line. First person, no praise, no table, and the block never names the kit or a lane. A re-review starts `Re-review at <sha>` with `Since last time`.

## Never repeat a point (2.0.0-alpha.39)

When a pull request already has comments or reviews, the review reads them first and never posts a point already raised. `review draft` reads, read-only, everything already said (`pr-feedback`): on GitHub every comment of every thread (not only the first), the conversation comments and the review bodies (`gh pr view --json comments,reviews` and the threads read); on Azure DevOps every comment of every thread. The script matches first: a point on the same file within two lines of a thread, or the same claim in plain words (most of the point's words in one earlier comment or one sentence of it), is already raised. It is dropped from the block, and the draft says which: `Skipped point 2 (...): already raised by <who> in <where> (...)`. A weaker likeness (the same file, or some of the same words) is shown as `Point N may repeat ...` for the model to judge; drop it from the findings file and draft again if it does. The verdict still counts the skipped points, and the block says once that it does not repeat them. When every point was already raised the draft has no block and nothing is posted. `review post` reads the same and refuses a block that repeats a point. When the earlier comments cannot be read, the draft says so and skips nothing.

## Posting after a yes

The skill asks one question before anything is posted: **post**, **I'll post it myself**, **do not post**. `review post ... yes` posts one comment: on GitHub `gh pr review` with the vote that follows the verdict (request changes, comment, approve; never reject), or `gh pr comment` on your own pull request, which it says; on Azure DevOps one new thread (`az devops invoke`, POST to pull request threads only), with the vote left to you on the host. No inline threads. When the host returns the posted text, it is compared with the draft and the counts are printed (as drafted, changed, not in posted, added). A failed post appends nothing and is not retried by another route. Only the review block is posted, never the kit record.

## The `review.posted` event

`review.posted`: `pr`, `number`, `head` (the head commit reviewed), `reviewer` (the signed-in host login, as on `thread.recorded`; since 2.0.0-alpha.47 with none, `review post` and `review posted` refuse with the sign-in line and post and record nothing, with no fallback to git `user.name`), `verdict` (`approve`, `approve-with-comments`, `changes-needed`), `kind` (`review` or `re-review`; from 2.0.0-alpha.39 a thread reply is not a review and `reply` is refused), optional `repo`. Only `review post` and `review posted` write it. The fold, `review record`, the re-review base and the merge gate count only `review` and `re-review`. The fold keeps a list per pull request.

The recorded head is the head read (2.0.0-alpha.39): the head on disk the draft was made from, never the host's. `review draft` prints it, and its `Run next:` line passes it as `head <sha>`. When the host's head moved since the read (the host's head is not the one on disk, or `head <sha>` is not the head on disk now), `review post` and `review posted` refuse in one line that names `re-review`, and nothing is posted or recorded. An alpha.23 engine skips the type with its one warning and reads the rest. No pull request note file is written: the log is the record.

Compatibility on Azure DevOps (2.0.0-alpha.49): `signed_in` reads the Azure account, so `review.posted.reviewer` there is the account name, not the git name an earlier record may hold. An older record under the git name stops counting as yours, so your next re-review is a full review. An older changes-needed under the git name is not cleared by a newer approve under the account name: the merge gate keeps each reviewer's latest review apart.

## Threads and findings as events (2.0.0-alpha.39)

`thread.recorded`: `pr`, `thread` (the host's thread id), `status`, `login`, optional `reply`. The status is set by script, never typed: `open` (nobody named), `answered` (a reply you recorded on a thread that is not resolved), `resolved` (resolved on the host), `waiting-on-author` or `waiting-on-reviewer`. The login is the signed-in host user (GitHub: the viewer login; Azure DevOps: `az account show --query user.name`); with none, `review thread` refuses. The latest record of a thread wins. A reply is outside text, so it passes `review plain` first.

`review findings` records the review's findings: one `review.ran` (check `carte-blanche`, target `pr`, ref `pull request <n>`, agent `review-pr`) and one `finding.recorded` per finding with `kind: pr` (blocker is blocker, bug is major, a test or a question is minor). Each has its `FN` handle, and the kit review's `strike` and `bring-back` work on it (`bring-back pr<n>`); the kind stays `pr`.

`review nominate` turns each **fix** row of the fix plan into `nomination.recorded` with kind `thread`, the slice of the head branch and the ref `pull request <n> thread <id>`, so `fix-item` takes it.

`review threads` (pr-status) reads the signed-in host user: the mode is guessed from whether that user is the pull request's author (then from the checked-out branch when no user is read), it says `Signed in as <login>.`, and as a reviewer only your own threads wait on you. Each row carries the script's status, and a `States (set by script):` line counts them.

## Re-review

`review pick` prints the re-review plan from your own latest `review` or `re-review` (2.0.0-alpha.39: written for you, `repo.by_user`, and by your host login; never the newest review of anyone, and a thread reply never moves it): the commits since that head and the files they touched, and "Re-review reads only these". It is a full review, with the reason, when there is no recorded review, the recorded head is not an ancestor of the current head, half the files or more changed, or `full` was given (the skill word `re-review full-review`). With no review of yours, another reviewer's review gives a full review and "Earlier review by another reviewer on <date>". `review threads` takes its request point (`done`, `since-last`) from your own latest review the same way.

## The merge gate per reviewer (2.0.0-alpha.39, decision 33)

`ship merge` is refused while any reviewer's latest review or re-review says changes needed. Each reviewer is read on their own: per user (`repo.by_user`), then per host login within that user's lines. A review by person B never clears person A's changes needed, and a thread reply is never a review.

## The security line (2.0.0-alpha.39, A4 D9)

`review draft` and the `review post` preview show one line in chat: `Security (shown here only, never posted): ...`, the open security findings of the system, the pull request (or its head branch) and its slice, by handle. It is kit bookkeeping and is never posted: it is not in the block, and the posted-text check refuses it (as it refuses any kit handle such as `FN-1JA6`).

## The fix plan

`review fix-plan` proposes from the thread status: open or agreed and not done is **fix**, declined is **skip**, a question is **decision**; you can change any row (for example to **pushback**). The fixes are ordinary commits on the pull request's head branch through `ship commit`, one per fixed thread, with a test when one was asked, never on a base branch; then one `ship push`. Reply drafts name the fixing commit (fix) or none (pushback). A decision row stays an open question and edits no spec.

## Not built in this release

- Replying inside a thread and setting a thread's status: the fix plan drafts the replies and you post them. A reply is never recorded as a review.
- The vote as a separate call on Azure DevOps, inline review threads, a branch review without a pull request, pipeline test results for a pull request outside the kit, and the after-merge system-notes refresh.
- One reviewer worker per area (the later rework above).

## Two setups

With the kit inside the source repo, every word works in that repo. With the kit in its own repo beside the code, add `repo <name>`: git and the host calls run in the code repo, while the specs and the log stay where the kit lives, and `review.posted` carries `repo`.

## Kit review, not pull request review (2.0.0-alpha.33)

`/crav1-2-review` is a different skill with a different engine word. It reviews kit work, not a pull request: the system notes, a 2.0 spec, a design topic, or a change. Its engine word is `critique`, because `review` above is the pull request review; its events are `review.ran`, `finding.recorded` and `finding.closed`, apart from `review.posted`. Nothing it does posts to a host, and nothing it writes leaves the kit.

| Skill word | Check (`review.ran`) | Agent | Engine |
| --- | --- | --- | --- |
| `check-architecture [<target>]` | `architecture` | `crav1-2-architecture-critic-agent` | `critique target`, `packet`, `record` |
| `check-security [<target>]` | `security` | `crav1-2-security-review-agent` | the same |
| `carte-blanche [<target>]` | `carte-blanche` | `crav1-2-architecture-critic-agent`, no checklist | the same |
| `check-plan <slug>` | `plan` | `crav1-2-plan-review-agent` | `critique packet`, `record` |

Options: `strike` (`critique strike FN-xxxx why "<why>"`), `bring-back` (`critique bring-back [<target>] [FN-xxxx...]`) and `keep-review` (`critique keep-review <topic> <check>`). Every write shows a preview and takes `yes` at the end.

- **Target** (A4 D2). `critique target [<words>]`: no word is the system notes; a 2.0 spec slug is a spec, refused when it is not a 2.0 spec or is parked or retired; a design topic is a design; a branch, a pull request the log knows, or a commit range is a change (`repo <name>` for a code repo beside the kit). Only pull requests the log knows are taken: a number with no recorded pull request is no change target, so name its branch or its commit range instead. One word that names more than one target shows one card; `spec <word>`, `design <word>` or `change <word>` settles it.
- **Packet.** `critique packet <check> [<target>]` prints, and never writes, the short input of one fresh agent: the check, the target, its checklist (none for carte blanche), what the target holds (system pages, the spec's lines, the plan's lines and the tasks for `check-plan`, a topic's status, a change's commits, stat and diff, capped), the findings this check already recorded on the target, and the answer shape. `check-plan` with no `plan.md` says no plan exists yet and builds nothing.
- **Checked answer.** `critique record <check> [<target>]` reads the agent's JSON (`check`, `target`, `ref`, `findings` of `severity`, `text`, optional `where` and `blocks`, and an optional `review` text) and checks every field by script. A missing, extra or bad field refuses the whole answer and writes nothing. With `yes` it appends `review.ran` and one `finding.recorded` per finding, all `kept`, numbered and each with an `FN` handle. A finding with `blocks: plan` also opens one `question.opened` that names its handle; the hold itself comes in 2.0.0-alpha.35 (A4 D10).
- **Strike and bring back.** A strike records the finding again as `struck` with its why; `bring-back` lists the struck findings on a target and records the picked ones `kept` again. The latest record of a finding wins; the log keeps every one.
- **Security page.** `crav1/sot/system/security.md` is generated from the fold: the kept security findings, open first, then closed, each with its handle, severity, target and day. It is rebuilt after every record, strike or bring-back of a security finding. A kept security finding closes only through the shared close-check (2.0.0-alpha.38) once it is both verified and merged (owner decision 2026-12-21, point 6): `finding.closed` is defined now, `append` refuses it, and no word writes it.
- **Review text** (A4 D4, D7). It stays in chat. Nothing is written under `crav1/design/` unless you ask with `keep-review <topic>`, which writes the text, secret-redacted, to `crav1/design/<topic>/reviews/<YYYY-MM-DD>-<check>.md` and nothing else.
- **Endings** (decision 11). The architecture ending names where its kept findings go (the spec's walk, the design session, or the pull request review) and never names the security review. Every ending names words from the words table.

Carte blanche becomes the default review at the start of a walk in 2.0.0-alpha.34, and at a design topic's first run in 2.0.0-alpha.40.
