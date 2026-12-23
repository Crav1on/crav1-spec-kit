# guided: a guided task (checks manual)

Read this only when `build next` or the task card names `build guided` for a task. A guided task is steps a person follows. No build worker builds it, and it has no pull request. The build stops at it, and that is not a failure: say so in one line.

## 1. The steps file

The steps file is `crav1/specs/<slug>/manual/<T>.md`, the path the engine prints (`/crav1-2-walk make-plan` writes a stub). It has one numbered step per line, each followed by `Check:` and a read-only command in a code span that shows the step is done, as in:

```
1. Turn on the nightly schedule in the scheduler settings
   Check: `<the read-only command that lists the schedule>`
```

Replace each placeholder with the real read-only command; a placeholder counts as no check.

Write or fix the steps with the host's file edit tool; it is a spec file. A check never changes anything. Setting a secret is a step here, never a script.

## 2. Walk the person through it

1. `build guided <slug> <T>` (read-only) prints each step with its read-only check, and names any step with no check or with a check that writes. Fix those first.
2. Show one step at a time. The person does it and runs its check, then says what the check showed. Keep one line per step: `Step 2 done: the run is queued`.

## 3. Done

When every check shows its step done: `build guided <slug> <T> done how "<the check and what it showed>"` (preview), then one yes, then the same words with `yes`. It appends one verified row and ticks the task (`seen: user`). There is no pull request. The shared close-check runs after it.

Then print the engine's `Run next:` as it is. The build goes on with the tasks that waited on this one.
