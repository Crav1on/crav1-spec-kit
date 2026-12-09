# Changelog

Notable changes to **CRAV1 Spec Kit** (`crav1`). Version matches `plugins/crav1/.cursor-plugin/plugin.json`.

## 1.228.0 (2026-12-09)

`/crav1-review-pr` re-reviews only when the earlier review on the PR note was by the same reviewer. An earlier review by another reviewer, or one that does not say who reviewed, gets a fresh full review.

- **The reviewer is recorded.** The `- Reviewed:` line on the PR record can end with `| reviewer: <id>`, the stable host identity of the person who ran the review (the Azure DevOps sign-in name, the GitHub login, else git `user.email`). `re_review.py plan` and `record` take `--reviewer <id>`. Older lines without the field still read as before.
- **Same reviewer: re-review as before.** Another reviewer, or no recorded reviewer: a fresh full review of the whole pull request.
- **One line, no "Since last time".** That full review shows `Earlier review by another reviewer on <date>` once in the chat. Its postable block is a normal first-review block, with no `Re-review at <sha>` line and no `### Since last time` section.
- **Names and handles.** A person is named only as the host shows them. A handle is never added after a name unless it belongs to that same person; the other reviewer's case says `another reviewer`.
- **`full` is unchanged.** The word `full` still forces a fresh full review.
- **Author mode offers `fix` for agreed changes.** In author mode, `fix_review.py suggest` now counts a Point that is `agreed` and not yet `done` as waiting on you, on both the `--note` and the `--threads` path, the same as the mode table in `/crav1-pr-status`. When that agreed point is also a spec or decision candidate (`to spec` or `to decision`), `Run next:` names `/crav1-add-to-spec pr<n> candidates` first with `Take the <topic> decision into the spec and plan:`, then `/crav1-review-pr fix pr<n>` with `Then make the agreed change on the PR branch:`. Both are named, never run. Reviewer mode is unchanged. Callers pass `--role` from the mode they picked.
- **Design session steers less.** In `/crav1-design-architecture`, after a decision the session no longer recommends going on or stopping; it shows the session screen and waits. A `discuss` with no text asks "What do you want to talk through?" instead of showing a card of talking points.
- **Shorter session screen.** While a decision is open, `Other commands` lists only open questions (when there are any) and Park. Edit the proposal and Write stages are no longer printed there, but both words still work when typed. When every decision is settled, Write stages and Review go-ahead stay.

Tests: `scripts/tests/test_kit_1228.py`.

## 1.227.0 (2026-12-09)

Design-session screen rebuilt from one shared session-screen template: every session result starts with one bold session status line, Run next names the one next action, and each command and each decision is said once.

- **One session status line at the top.** Every design-session result (status screen, open and parked endings, park and end replies, questions and stages lists, the switch-branch card) starts with one bold line: `**Design session <open|parked|ended>: <topic>** · design/<topic>`. This is a shared rule for session output only; every other output keeps Run next first (`crav1-docs/reference/session-screen.md`, pointed to from `run-ending.md` and the glossary).
- **Each fact once.** Run next holds the one next action. The other commands follow under "Other commands", each once, Park included while the session is open. The `Where:`, `Needs doing:` and Run next reason lines that repeated the state or the next decision are gone. The next open decision is named once, in `Decisions: <n> open, next: <decision>`, or `Decisions: every decision is settled.`
- **Last worked on replaces Step.** The old `Step:` line showed the decision last opened, which could already be settled. `Last worked on: <decision> (<state>)` says its state, and is left out when it is the next open decision or when an ending's checkpoint already names it.
- **Waiting questions in full.** A Waiting line is no longer cut at 120 characters. Each party gets one heading with the date, and each question is a bullet in full.
- **Park and end replies use the same template.** `park` and `end` print the full session screen, starting with the status line. A parked screen's Run next is the plain command that opens the session again.
- **Skill-files marker bumped and checked.** The design skill's `Skill files:` marker and its script's version now say 1.227.0; they had stayed at 1.201.1 while the skill's files changed in later releases. The skill-docs check now fails when a skill with a marker changes its own files without bumping the marker, or when the marker and the script's version differ.

## 1.226.0 (2026-12-09)

Design-session and plan wording fixes: design stages are marked only on a real change, a renamed decision still answers, the design footer lists the real next steps, the plan points at spec lines instead of copying them, a linked note's build details reach the plan task, and guided manual steps get clear gates and owners.

- **Design stages are marked only on a real change.** `settle` marks the stages "needs another look" only when the end-state text or the chosen option really differs from the saved one. A context-only correction that keeps the option marks nothing, and a goal change, a revisit or a changed source only reopens the decision. A stage move keeps the marks of stages already saved; only a new stage starts open.
- **A renamed decision still answers.** A rename writes the new title into `questions.md`, the diagram heading and the session in the same write. Every former title is kept as a list, so answering, asking or settling by the old title still finds the decision, and a topic renamed before this release is repaired on the next answer.
- **The design footer has sections and real next steps.** The open status is its own section, with the step and Park on their own lines. Run next lists the same commands the session screen shows, Park included, instead of "Open the session", and the reason line is left out when it only repeats the checkpoint.
- **The plan points at spec lines instead of copying them.** Plan Constraints and Risks name the spec line by its label or first words and say only what the plan does about it, for example `See 'retry limit'; T4 holds.` The plan lint flags a plan line that copies most of a spec constraint.
- **Constraints hold only what must hold.** In the dump sort, each kept fact says where it lands (Constraint, Note or Plan) in a new Where column, and a fix's design, cost and turned-down alternatives go to the full note or the plan's Approach, not under Constraints.
- **A text card no longer looks like a failed card.** When the questions tool is not available, every card a script prints opens with `Questions tool not available: reply yes, or type changes.` No new question.
- **A linked note's build details reach the plan task.** When an answered open question links a note, the plan reads only that note's How, Cost and Rollout sections and puts them under the matching task, which names the note. The spec keeps its one-line constraint, and a missing note is one plain line. The plan lint names a linked note that no task carries.
- **Guided manual steps get gates and owners.** A gate check comes before any setup or action, every command names who runs it (you, the kit or the host tool), a check whose output is read back strips carriage returns, and an action whose success is "no output" is followed by a read-only verify step. The step drafter refuses a gate after an action and a command with no owner, and the kit's own lint flags the same.

Tests: `scripts/tests/test_kit_1226.py`.

## 1.225.0 (2026-12-08)

Stale-state fixes for the plan review and merge marks: the plan review no longer reopens on its own edits or recommends Redo in a circle, a task-changing fix is checked for branch loops before its card, the ready check names a command that can clear it, and recording a merge writes the merge mark where readers look for it.

- **The plan review keeps its own edits.** When `/crav1-tighten-plan` patched `plan.md` or `tasks.md`, every way out of the run, a stop part-way included, refreshes both the plan and the tasks fingerprint of the walk's plan review step. The run's own approved fixes no longer reopen it. No new question.
- **Merge marks in the Branches paragraph are not a change.** A `(PR 87, merged)` or `merged` mark in the `Branches` paragraph of `tasks.md` is ignored by the fingerprint, as on task lines and Match `Branch:` lines. A fingerprint taken with such a mark already there still matches.
- **No circular Redo.** A reopened step's card recommends Redo only when something besides the reopen keeps the slice from being ready, or when the walk saw something stale. Otherwise it recommends keeping the step.
- **Branch loops are checked before the card.** For a plan fix that adds, removes or reorders tasks, each choice is tried on a copy of `tasks.md` first. A choice that would make branches wait for each other is left out, the next best is recommended, and one `Branch loop:` line says why. A card still has at least two options. Other fixes are not checked, and the check at save is unchanged.
- **The ready check names the full walk.** When the plan review reopens, Run next names `/crav1-tighten-and-plan-ready-to-build <slug>`, the walk that records that step and clears the ready check, never standalone `/crav1-tighten-plan`.
- **Recording a merge writes the merge marks.** The step that records a merge in the walk also writes `(PR 87, merged)` on the spec's Match `Branch:` line for that branch and on that branch's task lines, from the record alone, so a merge made in another repo needs no git evidence. A task line with `(PR 87)` becomes `(PR 87, merged)`. Nothing is written in the `Branches` paragraph, no line is added, a second run writes nothing, and nothing reopens. The ending names the marked files, left uncommitted for the walk's commit step, or says there was no line to mark.

Tests: `scripts/tests/test_kit_1225.py`.

## 1.224.0 (2026-12-04)

Build walk fixes from a real run: recording a task keeps the walk's steps and commits only what it wrote, a run stopped before the merge stays stopped, and the ending's Written and Uncommitted lines say what git says, once and per repo. The merge step now waits for a required build that is still running.

- **Recording a task keeps the walk steps.** `/crav1-build-walk` `record` refreshes the `## Run` section in place. Every `- Step:` block after it, and the header, stays; before, the next record dropped every step.
- **Recording a task commits only what it wrote.** The record commit holds the progress file, this branch's status line in `walk-progress.md`, and this task's verify row. Other uncommitted edits in `walk-progress.md`, `claims.md` or `verify.md`, and anything already staged, stay out of the commit and are not staged.
- **A stopped run stays stopped.** A late record no longer turns a branch line that says `stopped before merge, PR open` (or a pull request in the record), or `merged`, back into `running, T# done, next T#`. The branch's line goes in the same commit as the progress update, never left uncommitted.
- **Written and Uncommitted come from git.** The walk ending reads each repo when it runs: the run's commits, pushed or local by comparing HEAD with its upstream, and `git status` for an `Uncommitted:` block. A new `--code-repo` adds the code repo. A `--written` flag counts only for what git cannot see, such as a pull request comment. After a later write, run the ending again; the body never needs a correction line.
- **The pull request's state is said once.** A walk stopped before the merge says `Merge pull request 87 into develop, after your yes:` and no longer repeats that the pull request is open on the `Built on` line.
- **One group per repo.** `Written:` and `Uncommitted:` list one short group per repo, the repo named first, for example `- contoso-specs: ... on origin/feature/some-feature (pushed, the team sees it).` Files from two repos are never one list, and a run in one repo still names it first.
- **The merge step waits for a running build.** When the pull request's required build is still queued or running (the Build policy run on Azure DevOps, required checks on GitHub), `/crav1-build-walk` no longer stops with "run the same command again". A new script, `policy_wait.py`, checks the host every 30 to 60 seconds for up to 20 minutes (`--limit` changes that) and says one result, naming the pipeline first: `contoso-ci (pipeline 6, run 4512) for pull request 87 passed.` Passed goes on to the merge card. Failed stops before the merge, with the run's link. Still running at the limit, or a host it cannot read, ends with the same command again, as before. One call waits at most 9 minutes, so it stays under the tool's time limit; the next call waits on to the same deadline. The assistant never checks the host itself while it waits.

Tests: `scripts/tests/test_branch_run_1224.py`, `scripts/tests/test_policy_wait_1224.py`.

## 1.223.0 (2026-12-04)

Loose fixes from a live session and a dry run: the after-PR mark check leaves done tasks alone, the build map follows changed waits, the plan review and batch cards read more plainly, and the ready check says each wait once.

- **Done tasks are not missing a mark.** The check for a task line that says `after PR 87 merges` without `(after: PR 87)` skips a ticked task and a task whose own pull request is recorded merged, on its line or its branch's Match line. Writing the marks leaves those lines alone.
- **The mark card names merged pull requests.** Under a line that needs the mark, one line says which done tasks were skipped and which pull requests already merged, for example `Done, so not checked: T1 (ticked), T2 (PR 91 is merged).`
- **The build map follows the waits.** When `build-map.md` exists, writing an `(after: PR N)` mark rebuilds it, and so do the plan-from-spec recap and the end of tighten-plan when a plan edit changed any `(after: …)` mark. The map no longer shows a branch as ready with no wait on an open pull request.
- **One next step after a plan review.** The plan reviewer's reply ends with its findings, with no `Next:` line or next step of its own; the review's Run next is the only one.
- **Batch cards name the finding.** The tighten-plan batch card's question names the findings, `apply both recommendations (P4 and P7)?`, or the name and code for one. Its options are printed with capitalised labels, **Yes, apply both (Recommended)** first, then **Not now**. The meeting and tighten-spec batch cards, built by the same script, read the same way.
- **Held lists only branches with nothing to run.** A branch with a block in Run next is not listed again under Held; its waiting tasks show their reason in Run next, including an open question and who has it.
- **Each Waiting line once.** An ending never prints the same `Waiting:` line twice, in the ready checks and the build walk.
- **Test fix.** The claims test no longer depends on the machine's time zone; it passes under UTC and Europe/Stockholm.

Tests: `scripts/tests/test_kit_1223.py`.

## 1.222.0 (2026-12-04)

Fixes from real build walks, ready checks and verify runs: the ready check and the walk agree on what holds a task, one yes ticks a task everywhere, endings state what really happened and give one ordered list of next steps, nothing waits minutes on the host, guided manual steps say exactly what passes, and a run loads only the rules it needs. Plus a set of small fixes to cards, verify and open questions.

- **A walk record's pull request is its own.** A walk record's pull request comes only from its own fields: a `PR:` line, or the result of its open, merge, comment or wait-for-merge step. A task title such as "carries PR 87's merge" is never read as the record's pull request, so a record with no pull request holds nothing. Asking the walk about one task holds it on an open pull request exactly as the ready check does, and when the two ever disagree the reply names the record behind the hold.
- **Merged means merged in git.** Merged state comes from git (a merge commit on the base branch, or the branch already in the base) or the host, never from the word "merged" in the spec. When git shows a merge the spec's Match line does not say, the same run offers a yes card that marks that line merged.
- **One yes ticks a verified task everywhere.** The tick writes the box in `tasks.md`, the task's verify row, the counts, the tick-pending text and the gap line, and the tick step in the branch's walk record, and its card names every file. A guided manual task's **Done?** yes records the steps it never ran together with its tick, in one commit, so the walk does not offer it again.
- **The kit's own writes do not reopen the plan review.** A guided-steps block, tick boxes and claim markers in `tasks.md` no longer reopen tighten-plan. A real edit to a task's text, its order or its size still does, and the reason names the tasks that changed.
- **Ending facts come from git and the walk record.** The walk's `Written:` line says from git whether the run's commits are pushed or local and which files are still uncommitted. The ending lists every task the run ticked, manual tasks too.
- **One ordered Run next.** The verify reply and the walk endings give one numbered Run next in the order to run it, each step with its one-line reason: a blocking step first, then a step that frees held tasks, the work, plan housekeeping, and commit and push. "Catch up first" marks only a step that blocks the others. A reply never offers verify again; the walk offers verify only when `verify.md` is behind. The ready check lists a branch only when it has a task that can start; your own built branch with an open pull request is a Waiting line with its number.
- **Nothing waits minutes on the host.** Every host lookup stops at its timeout, 10 seconds for Azure CLI and 8 for GitHub CLI, even when the host keeps its output open. After one lookup gets no answer, the rest of the run uses the recorded state and the ending says `Host not reached, used the recorded state.` Asking about several tasks at once answers them all from one pass.
- **Guided steps say exactly what passes.** Every guided manual step but the last states its expected result: for a query, which rows and values pass; for an action, what success looks like. A check also says what a different result means and what to do instead. A step without them is refused, and `kit-lint` flags one in the kit's own text.
- **How-to text for beginners.** `how` for a guided step says how to open each tool it names, the folder to change into, the commands in order, and what success and anything else look like, with the next action for each. It no longer repeats the what and why.
- **A run loads only the rules it needs.** A build walk starts with one command that reads only the spec folder and lists the reference files this run needs now, each with its first step, and the rest with when they are read. Verify does the same for its references. Long script output is capped and says how to see more. `kit-lint` flags a reference over 6 KB and a skill whose first reads are over 15 KB; files already over the limit may not grow.
- **No recommendation on what only you saw.** A card that asks what you saw, such as what a guided step's check showed, has no recommended option. `kit-lint` fails a "What did" card with one.
- **Verify reruns without a helper script.** Every `verify_rows.py` command takes `--get line`. For a full rerun, verify puts its results in a small file and `verify_rows.py plan --from-state` builds the rows, so the run never writes its own plan script.
- **Verify says what changed.** When the spec, plan or tasks changed since the last verify, the reply groups the changed lines (branch lines, task lines, acceptance, other text) with counts and the rows each group touches. A change only to branch or task lines recommends checking just those rows again.
- **No stale warning for a branch waiting on its merge.** A claim older than three days whose branch walk waits for its merge, or was stopped before merge with its pull request open, is not called stale; the ready check says it waits for that pull request instead.
- **Plain verify results.** The result line puts verified first and words the rest plainly, for example `45 verified, 7 verified and waiting for their tick, 16 not implemented`.
- **Plain tables in chat.** A table in chat never has HTML line breaks in a cell; a cell with several parts joins them with `; `, and a long row moves to a list under the table. `kit-lint` fails one in the kit's text and printed endings.
- **Open questions added by add-to-spec say what they hold.** When `/crav1-add-to-spec` adds an open question, it settles in the same run which tasks wait for the answer, with `none` as a valid answer. When the same input says the work goes ahead without waiting, the question gets `Blocks: none`, so a branch run no longer stops on it.

Tests: `scripts/tests/test_kit_1222.py`.

## 1.221.0 (2026-12-03)

Fixes from real build walks and kit updates: a manual step is guided instead of left to you, endings follow what really happened, replies to people leave out the kit's own bookkeeping, a re-review with nothing new just votes, and verify no longer reruns everything after a tick. Walk branches merge through the walk, catch up with their base before the pull request opens, and call a task done only once it is ticked. Plus a first maintainer tool for reviewing kit sessions.

- **Guided manual steps.** When a build walk reaches a manual, secret, host-setup or live task, it pauses with a checklist instead of saying "do this yourself". Each step (setup, pre-check, action, wait, verify, resume) has a short what-and-why line and its own copy-ready block, and the kit runs a read-only check after each step and moves on only when it passes; a step with no check is confirmed by eye. Say `how 1` for where to find it, a common mistake and a docs link. The walk can write a step-by-step script that asks before every step, show the whole thing at once, or park the task as waiting on you and go on with the tasks that can start. The plan writes these steps when it creates a manual task. On the next run the walk asks **Done?** first, runs the checks, records verify and ticks the task, or records it as done and waiting on a check that can only pass later.
- **Walk endings follow the live run.** The ending names where the run stands now, never an earlier task or old stop text, and after a pull request merged it names the tick, not the merge. Long task text is cut at 120 characters, each task is listed once, and branch descriptions say words two task names share only once. When the walk wrote files it did not commit (its progress files, the `Synced at` line, the pull request note), one card offers to commit them.
- **Replies in plain words.** A reply or message the kit drafts for other people drops task ids, verify rows, ticks, specs commits and other kit bookkeeping, and keeps what was checked, run results, what changed and links. The check runs before the card shows the draft, and `kit-lint` checks the kit's own reply drafts.
- **A re-review with nothing new.** When `/crav1-review-pr` finds no new problem and has no question, it posts no comment and only sets your vote: Approve, or Approve with suggestions when only small nits remain. Liking the author's reply is optional where the host allows it. A still-open earlier finding leaves the vote as it is.
- **Verify after a tick.** Ticking a task, the kit's `(PR 71)` or `merged` note, and a new `Synced at` line no longer make verify check every row again. When a real change does, the reply names the line that moved it, and one card offers to verify all rows or only the rows whose code moved.
- **Cards say outcomes.** The review-pr fix card, the fix-bug **Add as work?** card and the update-kit card say what each answer does and where it lands, for example **Make the 2 changes and draft the replies**, never a script word. When a reply you posted promised a change that a closed thread would skip, the card leads with keeping the promise. `kit-lint` checks those cards.
- **Every ending says what it wrote.** The commit, verify, ready-check, build-walk and update-kit endings end with the `Written:` line, for example `Written: a local commit on develop (not pushed, only you).` An `(after: <branch>)` wait counts as merged without `--code-repo`; the repo is found on its own, and you are asked only when no repo has that branch.
- **Kit update fixes.** The plan and apply answers give counts, and more than 40 changed paths go to a file, so the answer is never hidden as too large. After the update the kit 2.0 line says `Now X; was Y`, and the ending says updated, not installed, when kit 2.0 was already there. The heads-up no longer shows a line meant for the assistant. `update_kit.py fetch --help --vendor copilot` shows that command's own help.
- **Maintainer session review (opt-in).** For the people who maintain the kit: a script turns a Claude Code session into a small anonymised digest of its kit-relevant parts, and a checklist skill reviews the digest against a list of known issues and writes a short report. A plain install never installs it.
- **Walk branches merge through the walk.** On a branch with a build walk, every ending names `/crav1-build-walk` for the merge step, never `/crav1-merge-pr`, so the walk records the merge and ticks the verified tasks in one step. The ready check's **Merge your PR 71 first** entry now runs the walk on that branch.
- **A merge outside the walk is still recorded.** When someone merges a walk branch with `/crav1-merge-pr`, that skill records the merge in the walk itself, with no second question, and points at the walk to tick the verified tasks. No separate record step is needed.
- **Done means ticked.** An ending calls a task done only when it is ticked. A task that is built and merged but still waits on its tick, for example on a deploy-time check that has not run yet, is named as waiting, with the check it waits on.
- **Pipelines by name.** Endings, cards and Waiting lines name a build pipeline by its name first, with its numbers in parentheses, for example `contoso-api-cd (pipeline 7, run 359)`, never a bare run number. When only the number is known, the kit reads the name from Azure DevOps first, read-only.
- **Work-item mentions in the specs repo.** Commits in the specs repo mention the work item in the style `work-item.md` and the specs repo use, for example `AB#52`, never a guessed `#52`. With a bare id and no clear host, the commit gets no mention.
- **The base is merged in before the pull request opens.** A walk branch that is behind its base merges the base in, never a rebase, before the walk opens its pull request, so the pull request's changes do not shift after it opens. The walk checks again before the merge when the base moved since.

Tests: `scripts/tests/test_kit_1221.py`.

## 1.220.1 (2026-12-03)

A fix for Windows. A kit update that touched several hundred files could not commit: `/crav1-update-kit` failed with `FileNotFoundError` (WinError 206) because every path went to git in one command line, over the Windows limit of 32,767 characters.

- **Path lists go to git in batches.** `update_kit.py --vendor copilot` gives git at most 80 paths, or about 6,000 characters, per call. This covers the ignore check, the normal and forced stage, and the unstage of a project file in the kit commit. `kit_merge.py` in `crav1-finalize-commit` stages and removes settled kit copies in the same batches. The other kit scripts give git only a few fixed folder names.
- **A failed commit says so plainly.** When the kit commit still fails, the run refuses with git's reason and says `Nothing was committed. The updated kit files are written and left uncommitted.` It unstages what it staged, so the index is as it was, and ends with the `Uncommitted:` line that names `/crav1-finalize-commit`. It does not tell you to stage the kit folders by hand.

Tests: `scripts/tests/test_kit_12201.py`.

## 1.220.0 (2026-12-03)

Part 2 of 2 after 1.219.0: clear write destinations, no skipped one-choice cards, questions aimed at you, and pull request follow-ups that reach the spec and plan. Plus fixes from a real build walk and its ready check. Built on main, because the 1.219.0 branch was not on origin when this release started. 1.219.0 was merged into this branch afterwards.

- **Where every write lands.** Every write or post line says what changes, where it lands and who sees it, for example `Writes to docs/specs/orders-api/plan.md (specs repo, only you until you push)` or `Posts a comment on pull request 71 (the team sees it)`. Text shown only in chat says `Shown here only, nothing is written`. A local commit says `not pushed`, apart from a push to origin. One page holds the wording (`crav1-docs/reference/write-destinations.md`) and one helper prints it (`scripts/destinations.py` in `crav1-finalize-commit`), including the ending's `Written:` line that lists every place a run wrote. Card options name the destination, such as **Yes, write to tasks.md**.
- **Exact text before a post.** Every command that posts shows the exact text first, as `/crav1-open-pr` already did: pull request status replies, work item comments in `/crav1-ado-sync`, and the pull request the build walk opens inside a run.
- **Two options on every confirm card.** A confirm card, the closing yes included, always has a second option such as **Change something** or **Not now**. It is never skipped because the card tool cannot show one option. `kit-lint` fails a card with one option, and a write or post card that does not say where it lands. The cards it found now name their destination.
- **Asked of you.** `/crav1-add-to-spec` finds questions in the source addressed to you and lists them under `Asked of you:` in its ending. Each gets a card: draft a reply from the specs and notes, with their sources, in the source's language, shown only and never sent; or skip it. When the specs cannot answer, it says what is missing and offers an ask draft.
- **Pull request follow-ups reach the spec.** When `/crav1-pr-status` marks a follow-up whose fix changes code, the same yes also tags it `to spec`, and the ending names `/crav1-add-to-spec pr<n> candidates` first and `/crav1-ado-sync` second. `/crav1-tighten-spec` warns when the spec's pull request notes hold follow-ups not yet in the spec, and names the add-to-spec command.
- **Waiting lines name the real thing.** A waiting line names the task's own pull request, or its branch with `(no pull request yet)`, and never a pull request already recorded as merged. Only an `(after: …)` mark or `after PR <n> merges` is a wait; a pull request named in a task's description is not.
- **Merged waits are met.** A wait whose pull request or branch already merged does not hold the task, and the ready check offers, on a yes card, to clear the stale wait from `tasks.md` (`walk_progress.py clear-wait --vendor copilot`).
- **Quieter claims, shorter lists, plural verbs.** A claim that is verified and only waits for its merge gets one short line instead of the over-3-days warning. Held entries show the task id and a short title; the full text stays in `tasks.md`. `T23, T24 and T25 have been in progress`, never `has`.
- **Build walk fixes.** `next` offers the merge only when every task on the branch is built and a pull request exists. A rejected push from other slices' commits merges origin in (never a rebase) and pushes again. `code-behind --branch` compares the named branch. `--get <field>` works on `branch_run.py`, `repo_sync.py --vendor copilot` and `pr_common.py`. The lead line puts the verb with the task list (`PR 5 is open for T21 and T19`). `readiness --branch` gives what can start on that branch and a lead line about it alone.
- **Small things.** `tick_only.py` answers `not-tick-only` with exit 0, as documented. `work_item_pick.py --remember` with `--task` saves your pick and uses it in the same call, so the next task is not asked again.

Tests: `scripts/tests/test_kit_1220.py`.

## 1.219.0 (2026-12-03)

The kit writes to the spec where the work happens, not later in a sweep. Every stop for an approval can be implied or skipped, always with a recorded reason. A bug's cause is confirmed before any fix is offered. Plus small script fixes. This is part 1 of 2; part 2 (1.220.0) covers where writes land, single-choice cards, questions aimed at the user, and the pull request follow-up path.

- **Spec lines where the work happens.** After a work commit (`/crav1-finalize-commit`) and after a merge (`/crav1-merge-pr`), one card asks **Add these N lines to the spec?** (**Yes, write them**, **Change something**, **Not now**). `scripts/spec_lines.py` in `crav1-add-to-spec` collects the lines from what the work touched: In the code paths the spec does not name yet, the `Synced at` stamp, the Match `Branch:` line and one Trace line. The kit only words them and writes them on yes. When there are none, nothing is asked. The build walk's commit and merge steps get the same card. See `crav1-docs/reference/write-at-source.md`.
- **Match line for any work branch.** `/crav1-open-pr` adds `- Branch: <head> (PR <n>)` for any work branch of the slice, `fix/...` included, not only `feat/` and `spec/` (`scripts/pr_common.py match-line`).
- **Review threads as Points, in the same run.** `/crav1-merge-pr` and `/crav1-pr-status` offer a review thread that has no Point yet on one card, **Add these N review threads to the PR record?**, so the sweep is not the first place it appears.
- **To spec points get a card.** `/crav1-pr-status` offers the points marked `to spec` with **Add these N points to the spec?** instead of only naming `/crav1-add-to-spec`. On yes the kit writes them and tags each Point `in spec <slug> <date>`.
- **Approval gates: implied, wait, or skip with a reason.** One helper (`scripts/gate_skip.py` in `crav1-record-approval`) and one page (`crav1-docs/reference/gate-skip.md`) for every stop for an approval: the merge (including a spec Constraint that names an approver), verify, the ready check and the build walk. A test-only, docs-only or chore-only change is an implied approval, said as `Approval implied: test-only change (T69)`. Any other change gets one card: **Wait for the approval** or **Skip it, with a reason**. The typed reason is recorded in the spec Trace and on the merge line (`Ready: merged | 88c478c; Approval skipped: …`). There is never a silent skip, and a recorded skip releases the hold on its tasks. An empty reviewer list is not a pass when a spec Constraint names an approver, and the run says so plainly.
- **Root cause first.** When `/crav1-fix-bug` only infers a cause, it runs a read-only investigation first: host and command-line reads, file checks, run history, and the pipeline trigger against the changed paths. `scripts/root_cause.py` reports what the evidence confirms and rules out. Only a confirmed cause gets fix options and a recommendation. An unconfirmed cause names the missing evidence, proposes no fix, and never hands off to a fix skill.
- **Run history is never the first row.** `scripts/pipeline_run.py history` in `crav1-merge-pr` filters a run list by the commit and/or the queue time around the event, sorts it by queue time and lists every match, for Azure Pipelines and GitHub Actions. Verify, fix-bug and the Promotion `pipeline-runs` check use it; the `--top 1` read is gone.
- **Small script fixes.** Tighten-plan refreshes the walk's tasks fingerprint when it finishes (`walk_progress.py tasks-stamp --vendor copilot`): ticks and live-yes notes leave it, a real task change moves it. The pull request body lists only the risks that name a task on its branch, plus the walk's before-merge notes; the other risks are said in the chat. `pr_common.py fit` never treats a Risks line as a task line. `pr_common.py checks` reads Azure DevOps text safely when it comes as cp1252 (an ellipsis crashed it). A task line with two spaces after the checkbox is a task line. A hold on a task that does not exist is refused with a plain message.
- **Always-on rule for the terminal app.** `/crav1-update-kit` also writes the kit's always-on rule into one marked block of the project's `AGENTS.md` (or `.grok/rules/crav1.md` when the project has a `.grok/` folder), so the terminal app and the editor both load it. `crav1.mdc` stays for the editor. Text outside the block is never changed.

Tests: `scripts/tests/test_kit_1219.py`.

## 1.218.0 (2026-12-03)

Fixes from a review of a real session on 1.217.0, and one clear path for a gap or bug found in the middle of other work.

- **Gap and fix path.** One shared flow (`crav1-docs/reference/gap-path.md`, `scripts/gap_path.py` in `crav1-fix-bug`) for the build walk and its branch runs, add-to-spec, verify, fix-bug, review-pr and the ready check. First a read-only check: is it a real gap, already covered by a task, working as designed, or not a kit or project issue? Only a real gap gets the **Add as work?** card, with a recommended size: a small fix (one or two task rows) or a spec change (one acceptance line, then plan). On yes the kit writes the rows or the line itself and gives one ready-to-copy Run next. Skills read the page only when a gap turns up.
- **Fix a bug looks at the tasks first.** `/crav1-fix-bug` looks once at `tasks.md`: a row that covers the fix goes to `/crav1-build-tasks <slug> T<n>`, and a missing row gets small-fix rows, never "go run plan-from-spec". After add-to-spec adds a spec line, its ending says plainly whether that creates work.
- **A live yes does not reopen the plan.** The tasks stamp ignores a `(live yes: …)` note, as it already ignored a checkbox and `(PR n)`. One function owns what the stamp ignores.
- **Verify counts tick pending once.** The Result line no longer prints it twice, and the total counts each task once.
- **Pipeline run after a merge.** `scripts/pipeline_run.py` in `crav1-merge-pr` checks that the pipeline started a run for the merge commit, matching by commit and queue time. A run that has not started yet, or a host that cannot be read, is never a failed check. `watch` stops on a stage's display name, and `approvals` says plainly, before any approval card, when you are not on the stage's approver list, which is fixed when the stage is created. It is read-only by design, uses your existing `az` login, and never approves.
- **Pull other slices' commits.** When the specs repo is behind only with commits to other slices, the walk and the ready check pull them (`git pull --no-rebase`) and say one line of what came in. They stop only for changes to this slice, and a stopped ready check no longer prints a counts row of zeros.
- **Plan review packet.** Each spec section is capped to the lines around the match, and the packet stays under 64 KB, with a section index instead of the text when it would be larger.
- **Work item on commits.** The mention follows Task, then Feature, then Spec: the Feature on every commit, plus the task's own work item when it has one. It asks only when that is ambiguous, and the run remembers the answer (`Work item answer:` in the progress file).
- **Verify rows in one write.** `verify_rows.py rerun --plan <file> --yes` writes a batch of rows at once and skips a header row; `rerun-unchanged` re-dates only rows whose inputs did not change.
- **One field, no pipes.** `--get <field>` on `build_walk.py next --vendor copilot`, `repo_sync.py status --vendor copilot`, `verify_rows.py set` and `walk_progress.py readiness --vendor copilot`.
- **Pull request risks.** The body lists only the risks that touch its own tasks, and the rest as one line with a count.
- **Pushed ending.** `finalize-commit` `scripts/ending.py --pushed --vendor copilot` says the branch is in step with origin and has no push entry.
- **Merge the base into the branch.** `/crav1-build-walk merge-base <branch>` shows the incoming commits, and one yes merges the base in with a merge commit, runs the plan's new `Checks:` line (on by default, `skip-checks` to leave it out), stops before the push when a check fails and says what broke, pushes, records the step, and offers to switch the checkout back. Never a rebase.
- **Small things.** A script that only needs your yes exits 0 and says so in its JSON. `running-scripts.md` says to set `MSYS_NO_PATHCONV=1` for a `rev:path` argument on Git Bash. `/crav1-help` quotes the readiness script's counts, never its own. A build-map rewrite that changed only generated text is put back, so there is nothing to commit.
- **Commits in text.** Endings describe a commit by what it did, with the short hash in parentheses at the end, for example `Merged base into the branch (88c478c).`

Tests: `scripts/tests/test_kit_1218.py`.

## 1.217.0 (2026-12-01)

`/crav1-merge-pr` deletes the source branch after it merges a pull request, unless another open pull request uses that branch as its base.

- **Still a merge commit.** The merge is a regular merge commit, never squash and never rebase. A branch that is behind still gets the same advice: merge develop into the branch (or the base into the branch), never a rebase.
- **Then the branch goes.** On GitHub the merge is `gh pr merge --merge --delete-branch`. On Azure DevOps the complete call is `az repos pr update ... --status completed --squash false --delete-source-branch true`. The old rule, no branch delete unless you asked, is gone.
- **A stacked base stays.** Before the merge, `scripts/pr_common.py branch-check` reads the open pull requests whose base is the source branch. When one exists, for example `feature/some-feature` is the base of another open pull request in the contoso repo, the branch is kept: no `--delete-branch` on GitHub, `--delete-source-branch false` on Azure DevOps. A base branch (main, master, develop, `release/*`, the `Merges into` branch) is kept too, and so is a branch when you say `keep-branch` or when the open pull requests could not be read.
- **The ending says what happened.** The run ends with one `Branch:` line: which branch was deleted, or why it was kept, for example `Branch: kept feature/some-feature, because PR 12 (feature/next-step) is still open and uses it as its base.` When the host did not delete a branch it should have, the line says so and gives the command to delete it by hand.
- **The build walk.** Its merge card says the merge also deletes the branch, and its ending repeats the `Branch:` line. `/crav1-open-pr` and `/crav1-review-pr` still never merge.
- **A deleted branch still counts as merged.** The claims prune and the merged-since-sync check after the merge take `--merged <branch>=<merge commit>`, so a claim on the deleted branch still clears and the take-in card still shows.

Tests: `scripts/tests/test_kit_1217.py`.

## 1.216.0 (2026-12-01)

`/crav1-review-pr fix` works the review threads that are waiting on the author, and a thread where the reviewer promised code.

- **The plan.** `/crav1-review-pr fix` or `fix <pr>` reads the PR note and the open threads waiting on you. `scripts/fix_review.py plan` prints one row per thread: `fix`, `skip`, `pushback` or `decision`, plus a one-line why. It stops for a yes. Nothing is committed, posted, or written before that yes.
- **On yes.** Each `fix` is its own commit on the pull request branch. When the comment asks for a test, the commit adds one, and the project's tests are run. Nothing is pushed without a yes. A `skip` changes nothing.
- **Replies.** One reply per `fix` or `pushback` thread names the fixing commit. The exact text is shown. A typed edit such as "drop the second line" redrafts it, and the same card is shown again. It is posted only on a yes to the latest text, inside the existing thread, the same confirm pattern as an `/crav1-open-pr` comment. Someone else's comment is not edited. The text is kit-neutral.
- **Decisions.** A decision is not a silent code change. It goes to `/crav1-add-to-spec` when the point is already a spec or decision candidate, or it is named as an open question.
- **Pushback.** A comment that is wrong or out of scope gets a reasoned disagreement instead of a code change, shown for a yes like the other replies. Catching the branch up says merge develop into the branch.
- **The note.** `## Fix record, <date>` on the PR note records what was fixed and replied. Every write or post line names what changes, where it lands, and who sees it.
- **Endings.** `/crav1-help`, `/crav1-pr-status`, and a review name `fix` when threads wait on the author. `scripts/fix_review.py suggest` prints that line. They do not run it.

Tests: `scripts/tests/test_kit_1216.py`.

## 1.215.0 (2026-11-30)

Six fixes to `/crav1-update-specs-from-changes-and-prs` (the sweep) and its walk check, from a manual-flow sweep. Behaviour fixes only; no new skill.

- **Lines before the write card.** The write card could say `Write P1, P3 and P4 as shown` when no lines were shown. `sweep_progress.py write-card --vendor copilot` now prints the exact planned spec lines (the In the code quote, the Match `Branch:` line, `Synced at`, the Trace line), each under its heading, and then the card, which says `the lines above`. With no lines it refuses, so the card is never asked without them.
- **Trace no longer reopens the walk.** A pure code sync reopened tighten-spec, plan-from-spec, review-and-tighten-plan and tasks-ready-to-build, because the Trace line it writes counted as a requirement. `## Trace` and a `## Synced at` section now join Match and In the code: the walk check says `restamp_only` and no step reopens.
- **The ending sees the walk.** The sweep said `Run next: nothing needed now.` right after the walk check reopened steps. The ending now runs the walk check on every slice the sweep wrote. A reopened walk is Run next, naming the steps, with `/crav1-tighten-and-plan-ready-to-build <slug>`; stamps that are only behind get the Restamp card first. It counts the uncommitted `docs/` files with `git status`, so `Uncommitted` names `/crav1-finalize-commit` even when no count was passed.
- **No open pull requests.** `note-fetch --open -` was refused. `-`, or an empty value, now records no open pull requests, and the sweep's rules say so.
- **Ending order.** A long summary came before the script's Run next block. `run-ending.md` now says it plainly under **A script's ending comes first**: the script's lines first, as-is, then at most a short summary. The sweep's skill, rules and walkthrough say the same.
- **No `--help` calls.** The sweep's `common.md` lists every `sweep_progress.py --vendor copilot` subcommand with its arguments, so nothing needs `--help` first.

Tests: `scripts/tests/test_kit_1215.py`.

The newest 15 releases are above. The full changelog is https://github.com/Crav1on/crav1-spec-kit/blob/main/CHANGELOG.md.
