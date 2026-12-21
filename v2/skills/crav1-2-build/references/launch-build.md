# launch-build: the same walk on the build machine (optional)

`/crav1-2-build launch <slug> [branch <name>] [task <T> | range <T1>-<T3>]`.

Say once, in one line: the default path is the walk here (`/crav1-2-build build-branch`); launch is for a long or unattended run on the build machine, with a fixed limit of 120 minutes.

## Steps

1. `build next <slug> [branch <name>]` (read-only). A task under Waiting (held, a live task waiting for its yes, claimed, too big) is not launched: a run on another machine cannot ask for a yes. Print the Waiting lines.
2. `claim list <slug>` (read-only). When another person holds a claim on the branch, name who and stop.
3. `build launch <slug> [branch <name>] [task <T> | range <T1>-<T3>]` without yes: it prints the lean brief and the exact launcher command, and starts nothing. Show both.
4. One closing question: **Yes, launch it (Recommended)**, **Change**, **Stop**.
5. On yes: the same words with `yes` at the end. The engine runs the launcher (found through its configuration), then records the branch and your claim.

## After the launch

Tell the user: the build is running in the background on the build machine, and the next item can start now. Do not poll and do not wait in this chat: the finish notice wakes the next step, which is `/crav1-2-build result <slug>`.

A refused launch records nothing. Print the `Refused:` line; it says what the launcher answered and what to do next. Never call the launcher yourself.
