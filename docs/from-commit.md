# From commit to merge

Kit not in this project yet? [Install first](install.md) (Cursor and Claude Code; the slash commands match, the files do not). After a Cursor plugin install, the short command loop is [plugins/crav1/README.md](../plugins/crav1/README.md). Claude Code has no plugin.

Use this when the change is built and verified and you want it committed, in a pull request, and merged. Each step is its own command. A kit script this command runs uses the interpreter in [Running a kit script](reference/running-scripts.md). None of them runs the next one. Push and merge happen only after you say so in that turn.

## First prompt

```text
/crav1-finalize-commit
```

It drafts first, then offers commit, copy, change, or stop (1.83.0: there is no opening question).

Only want the message to paste into your own git client:

```text
/crav1-finalize-commit message-only
```

`message-only` drafts and shows the Summary and Description, then stops, the same as picking copy. A headless or bot run with no choice word ends the same way.

Commit in one go, with no questions (1.73.0):

```text
/crav1-finalize-commit commit-now crav1
```

`commit-now`, or just `commit` (1.76.1), drafts, shows the Summary and Description, then commits without the choice question. Since 1.193.0 `/crav1-finalize-commit commit-now` may still ask one question: which work item to mention, when `work-item.md` has several Feature lines and none clearly matches the slice. It is one card, at most 4 options plus a typed Other, and the mention is never copied from `git log` or the previous commit. It never pushes. When `agent-tools/` or build output is in the file set, it warns and offers the normal choices instead. `crav1` (CRAV1 style) or `git-log` (match the repo's log) answers the style question for this commit; a saved style rule still works as before.

Pull and check only, with no commit (1.81.0):

```text
/crav1-finalize-commit pull
```

## Steps

| Step | You | Agent |
| --- | --- | --- |
| Commit style (first time) | Pick CRAV1 style or the style of this repo's git log, once or onward | Asked in the same question as the commit choice, with the message drafted in the recommended style; never before the draft (1.89.0). Asked at most once per run (1.90.5). Onward writes a commit-style rule so you are not asked again. Delete the rule to choose again |
| Draft | — | Reads the diff, recent `git log`, the commit-style rule, and `docs/specs/<slug>/work-item.md` when it exists. Drafts a Summary and Description. A work item id becomes the last description line: `#<id>` on Azure Repos, `AB#<id>` on GitHub |
| Commit | Pick commit, copy, change, or stop | `/crav1-finalize-commit` offers commit first. After the commit, it checks the message, and when a host or tool added any trailer or line to that unpushed commit (Cursor, Claude Code, Copilot, Aider, Codex and other listed tools), strips those known tool trailers once, keeps `Signed-off-by` and a real person's `Co-authored-by` (1.94.0) and keeps the work item line. `/crav1-finalize-commit` commits only when you also asked for that in the same turn |
| Pull request | `/crav1-open-pr`, then pick push and open, open only, or stop | Shows the title and the body (since 1.176.0 a short fixed shape: a 2–3 sentence summary, one line per task with its full name and what it does, 1–2 lines on how it was verified, and the work-item mention; no links at all) before asking. Pushes only after an explicit yes. Opens one pull request against the default branch. Does not merge |
| Review (optional, later turn) | `/crav1-review-pr <pull request>` | Reads the diff against the spec, plan, and `verify.md`, and says whether it can ship. Writes nothing. See [From a pull request review](from-review-pr.md) |
| Merge (later turn) | `/crav1-merge-pr <pull request>` and say merge | Merges only when that turn asks. Always a merge commit: no squash, no rebase, no policy bypass. Stops when a required host check is red. Confirms two parents, then fast-forwards the local default branch when the tree is clean. Deletes the source branch with the merge (1.217.0), except a branch another open pull request uses as its base, a base branch, or `keep-branch`; the ending says which branch was deleted or why it was kept. Does not run the review |

A review is not a merge ask. Opening a pull request is not a merge ask either.

## What gets written

- The commit-style rule, when you pick onward.
- `.githooks/commit-msg` and the trailer-hook answer, when you pick strip trailers (1.90.0).
- The git commit, when you pick commit.
- A push of the change branch and one pull request, after a yes.
- A merge commit on the host, when you ask to merge, and the deletion of its source branch unless another open pull request uses that branch as its base (1.217.0).

Not written: any other branch deletion, work item links, squash or rebase merges.

Kit 2.0 merges never use squash. `/crav1-finalize-commit` and `/crav1-merge-pr` use a merge commit.

## On a base branch (1.99.0)

When you are on `main`, `develop`, the `Merges into` branch or a `release/*` branch and anything staged is code (outside `docs/` and the root Markdown files), `/crav1-finalize-commit` never commits there, even with `commit-now`. Its one prompt becomes `Commit on a work branch?`: **Create feat/<slug> from <into> and commit (Recommended)**, **Use an existing branch**, or **stop**. A typed branch name is that card's free-text answer, hint `Type a branch name` (1.130.0). Create moves your staged changes onto the new branch and commits there. `new-branch` answers it in one line. Spec and doc commits on a base branch are unchanged, and so is the specs repo.

## Trailer hook (1.90.0)

The first time `/crav1-finalize-commit` runs in a repo without the hook, its one prompt also asks: Strip tool trailers on every commit for this repo? `strip-trailers` adds `.githooks/commit-msg`, runs `git config core.hooksPath .githooks`, and saves the answer, so it never asks again. When you pick commit, the hook and the saved answer go into that same commit, so teammates get the hook when they pull (1.90.6); with copy or stop they are left ready to commit. The hook removes only the known tool trailers (Cursor, Claude Code, GitHub Copilot, Aider, OpenAI Codex, Gemini, Jules, Devin, Windsurf, Amazon Q, Cline, Amp and JetBrains AI; 1.94.0), even from tools that ignore their own attribution setting. A co-author line for a real person, such as `Co-authored-by: Ada Example <ada@example.com>`, and any `Signed-off-by` line stay. When a teammate's repo has the hook but not the config line, their first run sets it without asking. `keep-trailers` saves no and adds nothing.

Where `/crav1-finalize-commit` has no questions tool, it asks in plain text: numbered lists, one per question, ending with `Reply with choice words in one line, e.g. commit once strip trailers.` (1.90.3).

## Behind, conflicts, or a rejected push (1.66.0)

The kit's advice is always to merge the base branch into your branch, never to rebase it:

- `/crav1-merge-pr` stops when the branch is behind the base or has conflicts, and says: `Merge develop into feat/orders-retry (resolve any conflicts there), push, then ask to merge again.` A `walk-progress.md` conflict that is only version lines is settled by the same stamp rule as `/crav1-finalize-commit` (1.139.0). Pristine kit copies use `kit_merge.py settle`, and that merge commit is `kit_merge.py commit` (1.208.0). On GitHub, **Update branch** with **Update with merge commit** does the same for a branch that is only behind.
- When a pull request is already open for the branch (since 1.114.0), `/crav1-open-pr` pushes after your yes, then shows the commits added since the description was written and asks: **update description**, **add as comment**, **push only** or **stop**. On someone else's pull request, **add as comment** comes first. Either text is shown in full before anything is posted. The card is `yes (Recommended)` to post it as shown, or typed changes on that card's free-text answer, for example `drop the second bullet` (1.130.0). Nothing is posted until you say yes. The comment reads as a normal reviewer comment: what was pushed and why.
- `/crav1-open-pr` shows the error when a push is rejected because the remote branch moved, and says to pull with `git pull --no-rebase`, resolve any conflicts, and push again. A `walk-progress.md` conflict that is only version lines uses the same stamp rule (1.139.0). Pristine kit copies use `kit_merge.py settle`, and that merge commit is `kit_merge.py commit` (1.208.0). It never force-pushes.

The steps, when you want them:

```text
git switch develop
git pull --ff-only
git switch feat/orders-retry
git merge develop
git push
```

## Shared pull-request steps (1.158.0)

`/crav1-open-pr`, `/crav1-merge-pr`, `/crav1-pr-status` and `/crav1-review-pr` share one page for the steps they have in common: which pull request a number or URL names, the host order (GitHub, then Azure DevOps, then printed steps), Windows quoting, the open state, claims, catching up by merging the base in (never a rebase), signing in (since 1.177.0 the CLI advice names only the host the pull request is on), and the run ending. It is [Shared pull-request steps](reference/pr-common.md). Each skill keeps its own judgement and its own rules win. One read-only script, `scripts/pr_common.py`, does the lookups: `parse` (which host and number), `resolve` (since 1.177.0, a bare number is looked up in the kit's records first: build-progress, the merge list, PR notes and `repos.md`, before this checkout's remote; several candidates means it asks), `find` (the open pull requests for one branch, never picking the newest), `checks` (passing, failing and pending), `claim` (the `In progress:` lines for a branch) and `behind` (how far behind the base, with the merge-in advice). It never pushes, posts, merges or writes `claims.md`. Nothing changes in what you see: `/crav1-merge-pr` still merges only on your explicit ask, always with a merge commit, and `/crav1-build-walk` still clears its own claim after the merge.

## Someone else pushed first (1.81.0)

After the commit, `/crav1-finalize-commit` fetches. It never pushes. It makes at most two commits: the one you just drafted, and one merge commit when the branch was behind.

- **Behind:** it runs `git pull --no-rebase --no-commit`, never a rebase and never an automatic merge commit. Conflicts in specs, system files and notes are resolved by the kit's rules: both sides' new lines are kept (yours first), each repo and branch keeps its newest `Synced at` line, an `Approved:` line under `## Approval needed` is never dropped (1.141.0), and the note indexes are rebuilt rather than merged. The rebuild is part of the merge commit, noted in that commit's message. It runs the nothing-lost check and says nothing was lost only when that check passes. If a line is missing, it does not commit. Then one merge commit. No third commit for the index.
- **Kit copies (1.208.0):** conflicts in installed kit copies (`.cursor/`, `.claude/`, `.agents/`) are not code conflicts when both sides are pristine published releases. `kit_merge.py settle` writes the newer release, including a file that release adds or deletes, checks the tree matches, runs the nothing-lost check, and stages those paths. One line reports it. A kit file that was edited by hand is named and left. The same command runs when `/crav1-open-pr` or `/crav1-merge-pr` says to merge the base in.
- **Merge message (1.208.0):** that merge commit is `kit_merge.py commit`, which is `git commit --no-edit --cleanup=strip`. Git's `# Conflicts:` list does not stay in the message.
- **Walk progress (1.139.0):** a conflict in `walk-progress.md` that is only version lines (`Tasks version` and the other hashes) is settled in that same merge. The script takes the upstream text and writes the merged file's hash when the recorded hash matched that side and the only difference is progress (a checkbox, a `(PR n)`, a line ending). A real sentence change keeps the upstream hash, so the walk reopens the steps that change affects. `Done` and `Result` stay. If a conflict also touches `Done` or `Result`, it stops and names the stamp-only hunks. Say `settle stamps` to resolve those lines and leave the rest. It does not push.
- **Build progress (1.142.0):** a `build-progress` file is settled the same way when the conflict is only hash lines. A `(live yes: …)` note counts as progress. `/crav1-finalize-commit` runs that settle and does not push.
- **Unfinished walk:** the next line is `/crav1-tighten-and-plan-ready-to-build`, because the walk paused. An unfinished build walk comes next. Since 1.157.0 that is a Run next entry with the command that resumes it, such as `/crav1-build-walk orders-api feat/orders-cicd` for a whole-branch run, or `/crav1-build-walk orders-api T3` for one task, not a `Next:` line. That comes before `/crav1-open-pr`.
- **Base branch:** it says to push `main` or `master`, because a pull request cannot open from that branch into itself. On a feature branch the next line names `/crav1-open-pr`.
- **A real disagreement:** when both sides changed the same line in different ways, you get one question: keep both (theirs becomes a `**Conflict:**` line under yours), mine, theirs, or stop.
- **Code files:** conflicts there stay with you, as before.
- **Not behind:** it checks any merge you have not pushed yet, including one you resolved by hand. A merge that kept your `**New:** Retries stop after 3 attempts` line but silently dropped the other side's `**New:** Retries back off for 30 seconds` line is listed, with restore / show me / stop. After `restore` the restored lines go into this run's commit, with the one confirm at the end (1.91.0).

`/crav1-finalize-commit pull` does the same without committing first. With uncommitted changes it stops and names `commit` instead.

## PR note (1.65.0)

`/crav1-open-pr` does not save the body it drafts: that is its own summary. Since 1.176.0 the body is the short shape described below, with no links. When an infra, pipeline or PROD change states no rollback, the chat says `No rollback stated` (the body does not). `/crav1-pr-status` takes the merge order from the ready check and `build-progress/`, and the questions from the spec's open questions, not from the body. After a confirmed merge, `/crav1-merge-pr` writes or updates the pull request's PR note in the specs repo (`docs/notes/YYYY-MM/YYYY-MM-DD-pr-<repo>-<n>.md`, its title and description, `kind: pull request`), with any edits made to the description since, and sets its PR record's `State` and `Ready` lines to merged (1.97.0). Before merging it reads the `Ready` line and stops on `no` unless you say `anyway`. It is not committed. A review with `/crav1-review-pr` writes the same note. From the specs repo, a pull request in another repo is reviewed with `/crav1-review-pr <repo> <n>`.

Since 1.149.0, `/crav1-finalize-commit` shows the draft and the choices from the skill file. The commit steps are read only after `commit` or `commit-now`. The trailer-hook file is read only when that question is asked, or when a teammate has the hook and the config line is missing.

## After

After an outside pull request merges, `/crav1-review-pr` names `/crav1-refresh-system-notes` to catch the picture up: [Keep the picture current](from-refresh-system-notes.md).

Reference pages: [finalize-commit](reference/skills/crav1-finalize-commit.md) · [finalize-commit](reference/skills/crav1-finalize-commit.md) · [open-pr](reference/skills/crav1-open-pr.md) · [merge-pr](reference/skills/crav1-merge-pr.md)

The run ends as [How a run ends](reference/run-ending.md) says: Run next, never a `Next:` line (1.171.0). After the commit it is `Push the specs repo:` with `git push`, `Push and open the pull request:` with `/crav1-open-pr`, or `Push to PR <n> and comment:` with `/crav1-open-pr pr<n>`; `/crav1-open-pr` ends with `Review PR <n>:` and `/crav1-review-pr <repo> <n>`, after a `git push` catch-up when the specs repo is ahead; `/crav1-fix-build-gaps` ends with commit and push catch-ups before verify. `Waiting:` only when a step is blocked, and `Uncommitted:` when files changed and are not committed.

Since 1.173.0 every finalize-commit ending is Run next or nothing: `commit`, `copy`, `stop`, and a failed commit never print a `Next:` line. A suggestion to throw an edit away is a plain sentence, for example: To throw the edit away, run `git checkout -- docs/specs/orders-api/build-map.md`. A typed `commit` still asks, with `stop` recommended, when the only changed files are kit-rewritten files (`build-map.md`, `walk-progress.md`, `build-progress/*`) whose values disagree with `verify.md`, such as a done commit on the build map.

Since 1.176.0 a pull request description from `/crav1-open-pr`, on GitHub and on Azure DevOps, is a short fixed shape: a 2–3 sentence summary of what the branch delivers, one line per task with its full name and what it does, one or two lines on how it was verified, and the work-item mention. It has no links at all, not to the spec and not to code, and no per-file detail or walk recap; that detail lives in the commit messages. On Azure DevOps `pr_common.py fit --body <file> --text` is only a guard for the 4,000-character limit: when a body is still too long it shortens the task lines and adds the plain line `Task lines were shortened to fit.`

Since 1.182.0 a teammate whose repo already has `.githooks/commit-msg` but whose git config does not point at it is asked in the same choices prompt, `turn-on-hook` or `skip-hook`, before `git config core.hooksPath .githooks` runs. The config is never changed silently.

Since 1.195.0 every Run next example starts with its reason line, for example `The commit is only local.` above `Push the specs repo:` and `git push`.

Since 1.207.0 an unfinished spec walk comes first: `Resume the spec walk:` and `/crav1-tighten-and-plan-ready-to-build orders-api`. The build walk uses the working branch, and it does not name main or master unless that branch is checked out.

## 1.199.0 changes

`/crav1-finalize-commit commit-push` commits and then pushes once the fetch check says nothing was lost: one yes for both, never a force push. An `Uncommitted:` line names the command in a code span.

## 1.200.0 changes

`scripts/ending.py` prints the ending from the shared helper, Run next first. A failed commit has no Run next. When a `design/<topic>` branch is checked out or owns the change, the helper shows a stay card and never offers the default branch.

Since 1.212.0 the pull request body has a `### Risks / before merge` part, from plan.md's Risks and the walk's notes.

## 1.218.0 changes

- `scripts/ending.py --pushed` says the branch is in step with origin and has no push entry.
- The work-item mention follows Task, then Feature, then Spec: the Feature on every commit, plus the task's own work item when it has one. It asks only when that is ambiguous, and the run keeps the answer (`Work item answer:`).
- After a merge, `/crav1-merge-pr` checks that the pipeline started a run for the merge commit. A run that has not started yet is not a failed check. Before an approval card it says plainly when you are not on the stage's approver list.
- The pull request body lists only risks that touch its tasks, and the rest as one counted line.

## 1.219.0 changes

- After a commit on a work branch of one slice, one card: **Add these N lines to the spec?** (**Yes, write them**, **Change something**, **Not now**). `scripts/spec_lines.py` in `crav1-add-to-spec` collects the lines from what the commit touched: In the code paths the spec does not name yet, the `Synced at` stamp, the Match `Branch:` line and one Trace line. The kit only words them, and writes them on yes. With nothing new, nothing is asked. See [Write at the source](reference/write-at-source.md).
- `/crav1-open-pr` adds the Match `Branch: <head> (PR <n>)` line for any work branch, `fix/...` included, not only `feat/` and `spec/`, with `scripts/pr_common.py match-line`.
- After a merge, `/crav1-merge-pr` offers the same spec-lines card, and one card for review threads that have no Point in the PR record yet.
- Before the merge, `/crav1-merge-pr` runs the [approval gate](reference/gate-skip.md) for a spec Constraint that names an approver or an Approval needed item on the pull request's tasks. An empty reviewer list is not a pass. A test-only, docs-only or chore-only change is an implied approval; any other change waits or is skipped with a typed reason, and the note goes on the `Ready: merged` line, for example `88c478c; Approval implied: test-only change (T69)`.
- The pull request body's Risks part holds only plan risks that name a task on this branch and the walk's before-merge notes. The other risks are said in the chat (`chat_line`), not in the body, not even as a count. `pr_common.py fit` never shortens a `- T5 …` line under the Risks part as if it were a task line, and `pr_common.py checks` reads Azure DevOps text safely when it comes as cp1252 (an ellipsis no longer crashes it).

## 1.221.0 changes

The ending says what the commit wrote and where, as the last line: `Written: a local commit on feature/some-feature (not pushed, only you).`, or `origin/feature/some-feature (pushed, the team sees it)` after `commit-push`. The verify reply, the ready check and the build walk end with the same `Written:` line when they wrote something.

When the merged branch has a build walk, `/crav1-merge-pr` records the merge in the walk itself, with no second card, and Run next leads with the walk on that branch to tick the verified tasks. A merge made outside the walk needs no separate record step.

A pipeline is named by its name first, with its numbers in parentheses, for example `contoso-api-cd (pipeline 7, run 359)`, never a bare run number. When only the id is known, the kit reads the name from the host.

A commit in the specs repo takes its work-item mention style from `work-item.md` and from the specs repo: `AB#52` as written, a bare id with the prefix the specs repo's own remotes give, and otherwise no mention. It never guesses a bare `#52`.
