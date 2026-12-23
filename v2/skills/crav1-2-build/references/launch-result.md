# launch-result: a launched run

`/crav1-2-build result <slug> [branch <name>]`.

## Steps

1. `build status <slug> [branch <name>]` (read-only): how the run is doing. While it is still active, say so in one line and stop; the finish notice comes later.
2. `build result <slug> [branch <name>]` without yes: it prints what it would record (the pull request, the result and the checks in the claim's release). Show it.
3. One closing question: **Yes, record it (Recommended)**, **Change**, **Stop**. On yes, the same words with `yes` at the end.
4. Report in two lines: the pull request (its link or number), then the checks (green, failing, or still running).
5. The run verifies itself, with no card (2.0.0-alpha.38): `verify after-build <slug> branch <name>` (read-only) lists the tasks the run built with no verify row yet, each with its proof line from `covers`. Verify each in a fresh worker as `/crav1-2-verify verify-tasks` does and record its row at once with `verify record <slug> <T> verified|failed how "<evidence>" yes`; the launch's start yes covers it. A failed task prints the engine's `Told:` line with `/crav1-2-build fix-item <slug> <T>` and does not stop. When the run did not open the pull request, `/crav1-2-commit and-push` and `/crav1-2-ship open-pr` follow under the same start yes, as a normal pull request, never a draft.

## A stopped run

When the run ended without a pull request (failed, timed out, cancelled, lost, a limit reached), show its summary line and offer `build launch <slug> branch <name>` again: the new run resumes from the branch's commits and the handovers in the log.

## After the merge

A task ticks when its verify row says verified. After the merge, `/crav1-2-ship merge-pr` ticks what is still unticked as the safety net (`build tick <slug>`), releases the finished claim and runs the shared close-check. Never open, edit or merge the pull request from here; merging is `/crav1-2-ship merge-pr`, with its own yes.
