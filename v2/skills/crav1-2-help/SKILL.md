---
name: crav1-2-help
description: >-
  Alpha help for kit 2.0. Use when someone asks what this crav1-2 install
  can do. Names add-to-sot, show-sot, link-to-spec, scenarios, todo,
  ready-check, flow-plan, design, starter, import-source-changes, ship,
  build, and verify. Writes nothing.
---

# crav1-2 help (alpha)

This install is an alpha. It is not a release. It writes nothing from this skill.

- `/crav1-2-add-to-sot` captures one source as one note under `crav1/sot/`. `this-session` captures the current chat.
- `/crav1-2-show-sot` reads that folder and writes nothing.
- `/crav1-2-link-to-spec <slug>` reads notes that have not been read against that 1.x spec, shows cards, and writes `crav1-2:item` lines. `dry-run` writes nothing. `park` and `resume` use the session file.
- `/crav1-2-scenarios <slug>` lists a spec's Given/When/Then scenarios, runs the scenario lint, and offers one card that turns old acceptance checks into scenarios.
- `/crav1-2-todo` keeps team todos (`{{PROJECT_DIR}}/todos.jsonl`, committed) and personal todos (`{{PROJECT_DIR}}/todos.local.jsonl`, gitignored), with reminders. `convert-todos` moves the Markdown todos of an earlier version into those files once, after one yes.
- `/crav1-2-ready-check <slug>` says which tasks of that 1.x slice are ready, which wait and on what, and which open questions block. It writes nothing. `compare-1x` also runs the 1.x ready check and lists every difference.
- `/crav1-2-flow-plan <slug>` says which parts of the tighten-and-plan flow must rerun on that slice, and which are skipped, each with a reason. `show`, `check`, and `parts <slug>` show the flow, check it, and list each part's state. It writes nothing.
- `/crav1-2-design <topic>` is a talk about one design topic that saves only what you confirm: decisions (question, options, pick, why), your concerns and ideas, and open questions. `current-status` shows where you are; `park` saves where you were. `crav1/views/designs.md` is the record. Stages you name and `go-ahead` (copy the design into the architecture spec and decision records after one review) run only when you ask.
- `/crav1-2-starter` starts kit 2.0 in a repo that already has code and documents. It asks nothing first, scans, shows one preview, and after one yes writes notes, events, one decision per imported decision you confirm, and the copies judged worth storing (text only, flat in each note's folder under `crav1/sot/`). It cites code and files in place, at the commit read, unless judged worth storing; `repos list` shows the repos it read. It does not commit.
- `/crav1-2-import-source-changes` imports committed changes made in the source outside the kit (commits the log does not name as kit work) and records each one as an SoT entry that points at its commit, with the author, date, branch and files changed. It links each entry to the specs it belongs to and flags disagreements as open questions. One preview, one yes. It never edits a spec and does not commit.
- `/crav1-2-ship` takes a change from edited files to a merged pull request. `commit` commits only the files you name (`push` and `catch-up` go with it), `pr` opens or updates the pull request, `release` opens or updates the release pull request (for example `develop` into `main`, from the promotion lines, with a body from the record), `merge` merges it with a merge commit once every check is green (`tidy` goes with it), and `tasks` adds tasks you say in chat. You draft only the words; the engine does the exact work. Each write shows a preview and waits for your one yes.

- `/crav1-2-build` builds the tasks of a slice. `task` builds one task and `branch` builds every open task of a branch, one after another, each in a fresh `crav1-2-build-task-agent` worker that returns one status line and a short handover; the walk never builds a task in its own chat. `launch` (optional) runs the same walk on the build machine and `result` records what it made. Each write shows a preview and waits for your one yes.

Two engine words sit under it. `claim take|release|prune|list <slug>` records who builds which tasks of a branch. `build next|map|handover|stop|split|brief|launch|status|result|tick|live <slug>` plans, records and finishes the walk; `build live <slug> <T> mark|approve` holds a live task until its yes is recorded. Each write word prints what it would do and writes nothing until `yes` is the last word.

- `/crav1-2-verify` checks a built slice task by task against its spec. `verify` (or a bare slug) checks the test dependencies first, then each task in a fresh worker, records each result as a verify row, ticks acceptance boxes only from passing rows, and ends with one next step. `fix` takes the fix queue one gap at a time, each in a fresh worker with the smallest fix. `bug` names the lane of one bug you name and starts nothing. Each write shows a preview and waits for your one yes.

One engine word sits under it. `verify show|record|next|deps|tick-acceptance|fix|bug <slug>`: `show`, `next`, `deps`, `fix` and `bug` only read; `record` appends `verify.recorded`; `tick-acceptance` ticks a spec's box from a passing row (a file edit, no event).

- `/crav1-2-review-pr` reviews a pull request. `review` (or a bare pull request) picks it, reads its state, checks, threads and diff, reviews each area against the spec, the tasks and the verify report, drafts the review block, and posts it only after your one yes (or records it when you post it yourself). `rereview` reads only what changed since your last review. `fix` works the threads waiting on you as the author, one commit per thread; you post the drafted replies.

One engine word sits under it. `review pick|read|areas|threads|fix-plan|draft|record|post|posted <pr>`: all but `post` and `posted` only read; `post` posts one review comment and `posted` records one you posted, each appending `review.posted` after `yes`.

Two engine words sit under `/crav1-2-ship`. `task-add <slug> "<label>" [after <task>...]` adds one task to a slice (and the slice itself when it is new) and rebuilds its `tasks.md`. `ship branch|commit|push|catch-up|pr|merge|tidy <slug>` does one ship step, and `ship release [<source>] [into <target>]` the release pull request. Each prints what it would do and writes nothing; the same words with `yes` at the end do it. `repo <name>` picks a code repo from `repos list`.

Every card and ending names a coded item by its plain name first and its code after it, for example `Add login page (T3) waits on Approval from person A (C2)`. Type the code, or the whole readable form, as input.

The engine is `python -m crav1_2` with `~/{{PROJECT_DIR}}/engine` on `PYTHONPATH`. A project records the engine version in its engine stamp after `init`. When this engine is newer than that stamp, a word that writes also brings the stamp up (one line) and its ending says so; a word that writes nothing prints one `Engine stamp:` line with the command, `python -m crav1_2 stamp yes`. Plain `stamp` shows the change and writes nothing. An older engine never changes the stamp. This install does not commit.

At the start of a session, run `todo reminders` and print its `text` when it is not empty. It writes nothing.

Do not pipe or redirect the engine output (`| head`, `| python -c`, `>`). Read it directly. `plain` prints text. `verbose` on add-to-sot keeps the full JSON.

Kit 2.0 merges never use squash. `/crav1-finalize-commit`, the build walk, and `/crav1-merge-pr` use a merge commit.
