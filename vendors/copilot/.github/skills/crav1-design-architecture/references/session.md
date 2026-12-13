# Design session start (1.200.0)

One entry. Starting fresh and coming back print the same screen. The script builds it from `session.json` and the topic files: `design_run.py screen --vendor copilot` with or without `--topic`, and `design_run.py resume --topic <topic> --vendor copilot` with no `--json`. Those two texts match for the same files. `resume --json` is the old field payload for a caller that reads `next_decision`; the skill does not print it.

## Screen shape (1.227.0)

Every session result (the screen, the open or parked ending, `park`, `end`, `questions`, `stages-list`, the switch card) comes from one renderer and follows `crav1-docs/reference/session-screen.md`: the bold status line first, then the checkpoint on an ending, then Run next with the one next action, then `Other commands`, then the status lines. No topic, or a topic that does not exist, is no session: Run next comes first there.

- Run next: `next` while a decision is open; the open-questions command when every open decision is `to-question` or `to-research`; `stages` when every decision is settled; `reopen` when parked or ended (1.230.0; the plain command and `resume` leave a parked session parked, so they would print the same screen again).
- Waiting (1.230.0): one open question is shown in full; more than one is a count, ``Waiting: <n> open questions, see `questions`.``, plus `Next waiting:` with the first one on the status screen. Only `questions` lists them all; do not reprint the list.
- Ahead (1.230.0): after a park commit or any design `commit`, the branch may be ahead of its upstream. The screen and the ending then print one `Ahead:` line naming `git push` or `/crav1-finalize-commit commit-push` as an optional step; `commit` returns the same line as `ahead`. The skill never pushes.
- A topic whose `goal.md` is on `design/<topic>` while this checkout is another branch gets the switch card. `resume --json` leaves Status as it is, including parked. A source that changed still marks that one decision reopened.
- Proposal pages include dated files under `docs/architecture/proposals/` whose path or opening text names the topic.

## While it is open

The session stays open until the user parks or ends it. A decision, an ending or a commit does not close it. Free-form requests (edit the proposal, explain, compare, draft) stay inside the session: one question per card, nothing settled without a `choose-*` word, files only in the topic folder. Start every turn with the session status line (`status_line` in the `next` payload).

`next` is the guided card. A yes that adds or changes a decision starts that decision; do not add a stop-or-go card after it. After a decision, do not recommend going on or stopping. Show the session screen and wait for the user to say what comes next.

Stages and renames (1.226.0): `settle` marks the stages `needs another look` only when the end-state text or the chosen option really changed; a goal change, a revisit or a changed source only reopens the decision. A `stage` move keeps the state of a name already saved; a new name starts `open`. A rename in `change-goal` puts the new title in `questions.md`, the diagram heading and the session in the same write, and every move also matches the former titles.

Each decision has one draft ADR (1.230.0). Settling it again rewrites that file; when the ADR title changed, the file takes the new name and the old one is removed (`adr_replaced`), so go-ahead never copies an out-of-date draft as accepted. A re-settle also removes older draft ADRs of the same decision left from before 1.230.0 (`adr_duplicates_removed`); a draft it cannot tie to that decision stays. Two decisions never share one ADR file.

A decision that already waits on a named person is `to-question`, not a `choose-*`. A reopened decision needs `--revisit-yes` before settle, even when the choice stays the same. An exact name or label (`A` for `A: Inline retry`) matches first, even when another option such as `A with overwrite` starts the same; only then does a short unique prefix such as `Your idea` match (1.230.0). A miss lists the accepted names, an ambiguous one lists the full labels to pick from, and both write nothing.

Park prints the parked session screen; end or close prints the ended one. Both write `session.json` (`open`, `parked` or `ended`). `reopen` and `next` set it open again.
