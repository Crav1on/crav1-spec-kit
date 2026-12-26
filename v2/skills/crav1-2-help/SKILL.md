---
name: crav1-2-help
description: >-
  Kit 2.0 help. Use when someone asks about the kit itself: a question about
  it (ask-kit), what to do next (next-step), the skills and their words
  (list-skills), the name table from 1.x (name-table), or what is new
  (whats-new). Answers from the words table, the kit docs and the event log,
  and names the file and line. Writes nothing.
---

# crav1-2 help (alpha)

This install is an alpha. It is not a release. This skill writes nothing, commits nothing and runs no other skill.

## Words

Take a word that is already in the invocation. Do not ask which word it was.

| Word | What it does | Engine |
| --- | --- | --- |
| `ask-kit <question>` | answer from the words table, the README, the kit docs and the skill files, in that order, each line with its file and line | `guide ask <question>` |
| `next-step` with `only-mine`, `with-designs` | rank what to do next by rule from the log, with where the walk stands | `guide next [only-mine] [with-designs]` |
| `list-skills` | every skill and its words, and the starters | `guide skills` |
| `name-table` | every 1.x command and earlier 2.0 skill, and what it is now | `guide names` |
| `whats-new [<version>]` with `since` | what is new in this build, in one version, or with `since <version>` in every newer version | `guide news [<version>]`, `guide news since <version>` |

Read `references/ask-kit.md` for `ask-kit`, `list-skills`, `name-table` and `whats-new`, and `references/next-step.md` for `next-step`. Every skill asks the user by `references/question-cards.md` and follows the standing rules in `references/standing-rules.md`, whose short form is the always-on rule `rules/always-on.md`.

With no word, or a word that is not in this table, run `python -X utf8 -m crav1_2 words card help plain`, print its text, and stop. Do not guess a word. Print the engine `text` as it is, then the `ending` when there is one; quote the cited file and line, never an answer from memory. Every help answer ends with the reminder: A feature is the capability the product gains, and a spec is the document that describes it.

The skills of this build, from the words table (`python -X utf8 -m crav1_2 words list plain` prints the same list):

<!-- words list: start -->
- `/crav1-2-add-to-sot`: Capture one source as one note in the Source of Truth, or import a repo and its changes. Words: `from-mail <file.eml>`, `from-chat`, `from-meeting`, `from-session`, `from-document`, `add-fact`, `this-session`, `from-pr <pr>`, `import-file <file>`, `pick-word [<source>]`, `system-picture`, `import-repo [<paths>]`, `import-changes`, `read-environment`, `map-cicd`.
- `/crav1-2-spec`: Work on 2.0 specs: start one from a sentence or from captured notes, link notes into them, turn old checks into scenarios, split them into steps, and park, resume, retire, merge or convert them. Words: `new-spec <slug>`, `from-notes [<notes>] [repos <name>...]`, `link-notes [<slug>]`, `add-scenarios <slug>`, `park-spec <slug>`, `resume-spec <slug>`, `retire-spec <slug>`, `merge-specs <from> into <to>`, `convert-spec <slug>`, `split-steps <slug>`, `export-spec <slug>`.
- `/crav1-2-walk`: Walk one spec toward a build: which tasks are ready, what would rerun, and its task list. Words: `ready-check <slug>`, `look-ahead <slug>`, `make-plan <slug>`, `review-plan <slug>`, `edit-task <slug>`, `list-questions [<slug>]`, `settle-questions [<slug>]`, `hold-tasks <question> scope <full|S#>`, `record-approval <slug>`, `draft-questions [<slug>]`, `draft-reply`, `research-request <question>`.
- `/crav1-2-design`: A talk-first design session on one topic that saves only what you confirm. Words: `decide-question`, `current-status`, `park-topic`, `end-session`, `go-ahead`, `ui-design <slug>`, `export-proposal <topic>`.
- `/crav1-2-build`: Build the tasks of a spec or a change, each in a fresh worker; fix its verify gaps and nominated items, and a bug through its root cause. Words: `build-task <slug> <T>`, `build-branch <slug> [<branch>]`, `launch-build <slug>`, `launch-result <slug>`, `fix-item <slug> [<T>|<NM>]`, `fix-bug <slug> "<bug>"`, `build-change <slug> "<change>"`.
- `/crav1-2-verify`: Verify a built spec task by task and record each row. Words: `verify-tasks <slug>`, `suggest-tests <slug>`, `explore-test <slug>`.
- `/crav1-2-ship`: Make the work branch, catch it up, open and merge the pull request, open the release pull request, and sync the specs to Azure Boards. Words: `new-branch <slug>`, `catch-up <slug>`, `open-pr <slug>`, `release-pr [<source>] [into <target>]`, `merge-pr <slug>`, `tidy-up <slug>`, `show-promotion <branch>`, `sync-boards [<slug>]`.
- `/crav1-2-commit`: Commit the files you name in the house style, with or without a spec; refused on main, master and develop. Words: `and-push [<slug>]`.
- `/crav1-2-review`: Review kit work with one fresh agent: the architecture, the security or a plan, or an open look; the findings you keep are recorded. Words: `check-architecture [<target>]`, `check-security [<target>]`, `carte-blanche [<target>]`, `check-plan <slug>`.
- `/crav1-2-review-pr`: Review a pull request against the spec, the tasks and the verify report. Words: `review-pr <pr>`, `re-review <pr>`, `pr-status <pr>`, `answer-threads <pr>`.
- `/crav1-2-what-do-we-know`: Answer what we know from the notes, specs, system notes, glossary, code and the event log; a word is a starting lens that widens. Writes only a kept AI note, the glossary and recheck findings, after a yes, and the glossary's working copy when asked. Words: `show-sot`, `show-facts`, `show-decisions`, `show-assumptions`, `known-about <topic>`, `where-we-stand <slug>`, `explain-system [<question>]`, `explain-tech <technology>`, `explain-code <file|function|diff>`, `look-up [<term>]`, `research-terms [<terms>]`, `recheck-repos [<repo>] [changed-since <ref>]`, `report-feature-short <slug>`, `report-feature-full <slug>`, `report-change-short <change>`, `report-change-full <change>`, `report-build-short <slug>`, `report-build-full <slug>`.
- `/crav1-2-help`: Find your way in the kit: ask about it, see the next step, list the skills and the name table, and what is new. Writes nothing. Words: `ask-kit <question>`, `next-step`, `list-skills`, `name-table`, `whats-new [<version>]`.
- `/crav1-2-misc`: Upkeep: update the kit, its vendors and flags, move a repo from kit 1.x, and team and personal todos with reminders. Words: `move-from-1x`, `update-kit [to-version <v>]`, `add-vendor codex`, `remove-vendor codex`, `list-flags`, `flag-on <flag>`, `flag-off <flag>`, `add-todo`, `list-todos`, `show-reminders [<date>]`, `close-todo <code>`, `reopen-todo <code>`, `set-reminder <code> <date>`, `move-todo <code>`, `sweep-done`, `pickup-todos`, `convert-todos`.
<!-- words list: end -->

`import-repo` asks nothing first, scans, shows one preview, and after one yes writes notes, events, one decision per imported decision you confirm, and the copies judged worth storing (text only, flat in each note's folder under `crav1/sot/`). It cites code and files in place, at the commit read, unless judged worth storing; `repos list` shows the repos it read. `import-changes` records each committed change made outside the kit as an SoT entry that points at its commit. Neither commits.

## Engine words under the skills

`/crav1-2-build` starts each task in a fresh `crav1-2-build-task-agent` worker that returns one status line and a short handover; the walk never builds a task in its own chat. `claim take|release|prune|list <slug>` records who builds which tasks of a branch. `build next|map|handover|stop|split|brief|launch|status|result|tick|live|guided|host-setup <slug>` plans, records and finishes the build walk; `build live <slug> <T> mark|approve` holds a live task until its yes is recorded; `build guided` walks a guided task's steps and records it done with no pull request; `build host-setup` names a host-setup task's apply (only after the live yes) and its read-only check.

`verify show|record|next|deps|tick-acceptance|fix|bug|after-build|suggest|explore <slug>`: `show`, `next`, `deps`, `fix`, `bug` and `after-build` only read; `record` appends `verify.recorded`, and a verified row ticks its task; `tick-acceptance` ticks a spec's box from a passing row (a file edit, no event); `suggest` keeps, dismisses or brings back a test suggestion (`suggestion.recorded`); `explore` nominates each real bug an exploratory pass finds (`nomination.recorded`, kind bug).

`review pick|read|areas|threads|fix-plan|draft|record|post|posted <pr>`: all but `post` and `posted` only read; `post` posts one review comment and `posted` records one you posted, each appending `review.posted` after `yes`. `review plain` checks text on stdin before it goes outside the kit: plain words, no kit word, task handle, kit id or kit path; every pull request, release body, review and reply passes it.

`critique target|packet|record|strike|bring-back|keep-review` runs `/crav1-2-review`: `target` and `packet` only read; `record` checks one agent's answer and, after `yes`, appends `review.ran` and one `finding.recorded` per finding; `strike` and `bring-back` record a finding again, struck or kept; `keep-review` writes the review text to one file under the topic's `reviews/` folder, only when asked. It is not the pull request review.

`task-add <slug> "<label>" [after <task>...]` adds one task to a slice (and the slice itself when it is new) and rebuilds its `tasks.md`. `ship branch|catch-up|pr|merge|tidy <slug>` does one ship step, and `ship release [<source>] [into <target>]` the release pull request. `commit [<slug>] files <path>... message "<text>" [and-push]` commits the named files (no spec needed; `main`, `master`, `develop` and `release/*` refused) and pushes with `and-push`. Each write word prints what it would do and writes nothing; the same words with `yes` at the end do it. `repo <name>` picks a code repo from `repos list`.

## Every skill

Every card and ending names a coded item by its plain name first and its code after it, for example `Add login page (T3) waits on Approval from person A (C2)`. Type the code, or the whole readable form, as input.

The engine is `python -m crav1_2` with `~/{{PROJECT_DIR}}/engine` on `PYTHONPATH`. A project records the engine version in its engine stamp after `init`. When this engine is newer than that stamp, a word that writes also brings the stamp up (one line) and its ending says so; a word that writes nothing prints one `Engine stamp:` line with the command, `python -m crav1_2 stamp yes`. Plain `stamp` shows the change and writes nothing. An older engine never changes the stamp. This install does not commit.

At the start of a session, run `todo reminders` and print its `text` when it is not empty. It writes nothing.

Do not pipe or redirect the engine output (`| head`, `| python -c`, `>`). Read it directly. `plain` prints text. `verbose` on add-to-sot keeps the full JSON.

Kit 2.0 merges never use squash. `/crav1-2-ship merge-pr` and the build walk use a merge commit.
