# launch-result: a launched run

`/crav1-2-build result <slug> [branch <name>]`.

## Steps

1. `build status <slug> [branch <name>]` (read-only): how the run is doing. While it is still active, say so in one line and stop; the finish notice comes later.
2. `build result <slug> [branch <name>]` without yes: it prints what it would record (the pull request, the result and the checks in the claim's release). Show it.
3. One closing question: **Yes, record it (Recommended)**, **Change**, **Stop**. On yes, the same words with `yes` at the end.
4. Report in two lines: the pull request (its link or number), then the checks (green, failing, or still running).

## A stopped run

When the run ended without a pull request (failed, timed out, cancelled, lost, a limit reached), show its summary line and offer `build launch <slug> branch <name>` again: the new run resumes from the branch's commits and the handovers in the log.

## After the merge

A task ticks when its verify row says verified. After the merge, `/crav1-2-ship merge-pr` ticks what is still unticked as the safety net (`build tick <slug>`), releases the finished claim and runs the shared close-check. Never open, edit or merge the pull request from here; merging is `/crav1-2-ship merge-pr`, with its own yes.
