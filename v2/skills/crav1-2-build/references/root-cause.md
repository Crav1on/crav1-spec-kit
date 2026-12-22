# root-cause: the one shared root-cause page

Every fix goes through one root cause. `fix-bug`, `fix-item` (a nominated bug), the pull request review (2.0.0-alpha.39) and a review finding that is a bug all come here. A bug with no confirmed cause never reaches the fix options: the engine refuses them.

## 1. Confirm the bug

`build cause <slug> "<bug>"`, or `build cause <slug> <NM-xxxx>` for a nominated item, with no evidence and no cause, prints the three steps and `Fix options: none yet`. Writes nothing.

1. **Reproduce it, or cite the evidence.** Rerun the failing test or check once and quote the failure, or cite the log line, the verify row or the note passage that shows it. Never guess.
2. **Name the cause in one line.** What in the code makes it go wrong, not the symptom.
3. **Record it.** `build cause <slug> "<bug>" evidence "<how it was reproduced or cited>" cause "<the cause in one line>"`: preview, one yes, then the same words with `yes`. It records the nomination with its cause.

When it cannot be reproduced and there is no evidence, say so in one line and stop. Offer `nominate add bug "<bug>" spec <slug>` to keep it tracked; it waits here until the evidence comes.

## 2. The fix card

After the record, the engine prints one card. Ask it as a card with three options, or with the choice words `full`, `now`, `steps`:

- **Full (Recommended)**: remove the cause and add a regression test that fails before the fix and passes after. `build cause <slug> <NM-xxxx> full test "<the regression test>"`; a full fix without a named test is refused.
- **Now**: a stopgap. `build cause <slug> <NM-xxxx> now` records the nomination with `fix now`; it stays open and tracks the leftover cause.
- **In steps**: `build cause <slug> <NM-xxxx> steps "<label>" "<label>"` cuts one task per label, in order, each linked to the nomination.

Each pick: preview, one yes, then the same words with `yes`.

## 3. The fix

- **Full** and **now**: `/crav1-2-build fix-item <slug> <NM-xxxx>`. One fresh worker makes the smallest change that removes the confirmed cause (for now, the smallest stopgap), with the regression test for full.
- **In steps**: each task is built as any task, `/crav1-2-build build-task <slug> <T>`. Its task card carries the root-cause line.

## 4. Closing

Nothing here closes a nomination. A full fix closes only through the shared close-check (2.0.0-alpha.38), once it is both verified and merged. Never record it as fixed yourself. `nominate dismiss <NM-xxxx>` is for an item that turns out not to be a bug, after one yes.

## Where a bug comes from

- `fix-bug`, when it names the **Build** or **CI check** lane.
- A meeting or a captured note: take the bug in the note's own words and cite the note passage as the evidence, or reproduce it.
- `fix-item`, when the next item is a nominated bug with no confirmed cause.
- A review finding that is a bug: nominate it first (`nominate add finding "<text>" spec <slug> ref "<FN-xxxx>"`), then `build cause <slug> <NM-xxxx>`.
