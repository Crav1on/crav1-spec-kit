# review-plan

`/crav1-2-walk review-plan <slug>` walks the plan review's findings, **one at a time** (since 2.0.0-alpha.36). In the walk it is the last part, **Review the plan, one finding at a time** (`review-plan`), after the cut.

## 1. The review

When no plan review has run on the spec yet, run `/crav1-2-review check-plan <slug>` with one fresh agent: it goes through `critique packet` and `critique record`, and every finding is recorded kept. A finding with `blocks: plan` opens one question and holds the whole spec through its hold, so `make-plan` stops until the question is answered (`settle-questions`).

## 2. One finding at a time

Run `python -X utf8 -m crav1_2 plan review <slug> plain`. It writes nothing. It shows the first open finding (`Finding 2 of 5`), its card and the engine call of each option. A finding is open until it is fixed, struck, or sent back to the spec. Show that one card, never a batch, and ask the one question it holds (`yes`, `change`, `stop` where the host has no cards). Then run `plan review` again for the next one.

For a finding about the plan, the options are the **plan patch catalog**, and nothing else:

| Patch | Engine call | What it does |
| --- | --- | --- |
| `split-task` | `plan patch <slug> <FN> split-task <T> into "<label>" "<label>"` | Two or more tasks in place of one; they keep its step, covers, checks and files, and the waits move with them. |
| `add-verify` | `plan patch <slug> <FN> add-verify <T> <check>` | One more verify kind on the task. |
| `add-wait` | `plan patch <slug> <FN> add-wait <T> on <T>` | A wait on a real dependency; a cycle is refused. |
| `fix-covers` | `plan patch <slug> <FN> fix-covers <T> <ids>` | What the task proves: spec item or step ids the spec has. |

Or **strike** it with a why: `critique strike <FN> why "<why>"`, then the same words with `yes` after the user's yes. A struck finding stays on the log and can come back with `bring-back`.

Each patch previews first; on yes run the same words with `yes`. It links the finding to the task, so the walk moves on.

## 3. A finding about the spec

A finding whose `where` starts with `spec.md` is fixed in the spec, never patched in the plan. Its card names one call: `part-reopen tighten-and-plan <slug> <part> because finding <FN>`, with the spec part that writes the section it names. Run it as printed, then go back to the walk: `flow next` runs that spec part next, and the parts after it that read what it changes.

## 4. The end

When every finding is fixed, struck or sent back, `plan review` says so. Finish the part (`part-finish ... review-plan handover-file <path>`); `flow next` then names no part and ends with the ready check, `/crav1-2-walk ready-check <slug>`.

## Every step

`PYTHONPATH` is `~/{{PROJECT_DIR}}/engine`, or `v2` in this kit repo. The project is the working directory. Do not pipe the output. A line that starts with `Refused:` stops the step: print it. Print the `Run next:` ending as it is and add no `Next:` line.
