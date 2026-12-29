# verify-tasks: check a built slice task by task

`/crav1-2-verify verify-tasks <slug>` (or `/crav1-2-verify <slug>`). One fresh worker per task.

## 1. Dependencies first

`verify deps <slug>` (read-only) finds what the tests need (compose files, `.env.example`, `pyproject.toml` `[tool.*]` tables, `pytest.ini`, `tox.ini`, `setup.cfg`, a test settings file the README names) and says whether each is `running`, `stopped`, `no-container` or `no-runtime`; it asks podman first, then docker. A `BLOCKER:` line comes first when one is down. Ask once per dependency that is down, with the choice words:

- **start**: start it as the engine's line shows, then run `verify deps <slug>` again.
- **skip**: the user's choice. A test skipped for that dependency goes under `Skipped tests` with today's date in your reply, never to verified.
- **stop**: stop here; nothing is recorded.

A `Live:` line names a health command: ask the user to run or confirm it. The engine starts, restarts and refreshes nothing, and neither do you.

## 2. What to check

`verify show <slug>` (read-only) lists each task with its status: verified, failed, claimed done, unverified, stopped, not built, waiting. Check the tasks that are claimed done, unverified (and, when the user asks, a failed one again). Not built and waiting tasks are not checked: they go to build.

## 3. One fresh worker per task

For each task to check, in the order `verify show` prints:

1. `build handover show <slug> <T>` (read-only) prints the handovers the task depends on.
2. Start one fresh worker through the host's sub-agent facility and give it only: the slug, the task handle, the branch, `repo <name>` when the code is beside the kit, and that handover text as it is. Never your chat.
3. The worker reads the spec, the plan, the tasks and the previous `verify.md` only as far as the task needs, runs the task's evidence (its tests, the command that proves it), writes nothing to the log, and returns a status (`verified`, `failed` or `unverified`) and the five-field handover, written to a temporary file outside the repo. `checked:` names the evidence and the result. Test output that shows a test skipped for a missing dependency is the worker's to notice: it reports `unverified`, never `verified`.
4. `build handover check <path>`; a handover that is not ok goes back to the worker once.
5. Keep one line: `T3 verified (python3 -m unittest tests.test_rows)`.

## 4. Record the batch

Show the lines, then one closing question for the whole batch. On yes, for each task: `verify record <slug> <T> <status> how "<evidence>" yes`. The how names the command or the file a stranger could rerun, at most 300 characters; on an unmerged branch it names the branch and the commit. A `Refused:` line stops that row: print it. When an approval with no recorded yes holds the task, a test-only, docs-only or chore-only change is an implied approval, recorded with the row (`Approval implied: <kind> change (T<n>)`); any other change stops the row with one card, **Wait for the approval (Recommended)** or **Skip it, with a reason**: a skip runs `/crav1-2-walk record-approval <slug> gate verify skip reason "<reason>"` with the user's typed reason and its yes. Never a silent skip.

**After a build** (2.0.0-alpha.38). A build verifies the tasks it just built itself: `/crav1-2-build build-branch`, `launch-result` and `build-task` run `verify after-build <slug> [branch <name>] [task <T>]` and record each row with `yes` and no card, because the build's yes covers it. Run here, `verify-tasks` keeps its one closing question. Either way a verified row ticks its task and the reply prints its proof line from `covers`.

## 5. Acceptance and the reply

1. `verify show <slug>` again.
2. `verify tick-acceptance <slug>`: it lists the boxes a passing row proves (only a passing row ticks a box), the scenarios proven and the items still open. When it would tick, ask one yes, then the same words with `yes`. It is a file edit of the spec, not an event.
3. `verify next <slug>` gives the reply: print the Result line, then its `Run next:` and `Waiting:` lines as they are.
