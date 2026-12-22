# fix-bug: name the lane of one bug, then its root cause

`/crav1-2-build fix-bug <slug> "<bug>"`. One bug the user named; never go hunting for bugs. It runs the `verify bug` read, then, for a bug in the build lane, the shared root-cause page.

## 1. Ask only what is missing

The words are `verify bug <slug> "<bug>" [seen verify|report|production|ci] [shipping yes|no] [breaks "<text>"]`. The option words `seen-in-verify`, `seen-in-ci`, `seen-in-report` and `seen-in-production` say the same as `seen <word>`: pass them on as they are. Take the bug in the user's own words. Fill `seen`, `shipping` and `breaks` only from what the user already said.

With no `seen`, the engine asks one options-only question: where was it seen? Ask it as a card with four options (verify, a report, production, a failing check on the pull request), or with the choice words `verify`, `report`, `production`, `ci`. Then run the same words with `seen <word>`.

With no bug text, the engine refuses: print it and ask the user what goes wrong.

A bug seen in a meeting or a captured note comes here too: take its words from the note, and say `seen report`.

## 2. Print the block

`verify bug` (read-only) prints five lines: `Bug`, `Seen`, `Breaks`, `Lane`, `Why`, then the `Run next:` line. Print them as they are, with at most one lead sentence.

- **Specify**: a spec miss, or an outside defect with no spec.
- **Plan**: a plan miss: the plan never named the file or the check.
- **Build**: a verify miss or a broken implementation against a right spec and plan: the root-cause page.
- **CI check**: a failing check on the pull request (`seen-in-ci`): the root-cause page, then the fix on the pull request's own branch.
- **fix queue**: a verify failure on work not shipping yet: `fix-item`.
- **host setup**: a missing or wrong host setting: named, never run from here.
- **not a real bug**: a design gap before build, an unfinished task, or a one-off flaky check.

## 3. Then the root cause

For **Build** and **CI check**, the `Run next:` line names `build cause`. Read `references/root-cause.md` only then, and follow it: the cause is confirmed before any fix, and the fix is now, full or in steps.

For every other lane, name the lane and stop. Do not start the lane, and write nothing: no code, spec, plan, tasks, verify row, commit or push. Do not run the command the `Run next:` line names.
