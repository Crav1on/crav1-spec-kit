# Design session start (1.200.0)

One entry. Starting fresh and coming back print the same screen. The script builds it from `session.json` and the topic files: `design_run.py screen --vendor copilot` with or without `--topic`, and `design_run.py resume --topic <topic> --vendor copilot` with no `--json`. Those two texts match for the same files. `resume --json` is the old field payload for a caller that reads `next_decision`; the skill does not print it.

## What the screen shows

A status line, where the user is, what is waiting and on whom, uncommitted files, any proposal pages, what needs doing, then `Run next` with one label above one command:

- No topic yet: start a topic, and open each topic that already exists.
- A topic with a decision still open: **Next decision** first (`/crav1-design-architecture <topic> next`), then the proposal, stages and park.
- Every decision settled: write stages, edit the proposal, review go-ahead, then park.
- Parked or ended: the same screen from the files. The come-back command is `/crav1-design-architecture <topic>`, never a `resume` word.

## Screen shape (1.201.1)

`Run next` comes first, with one reason line, then the status. A topic whose `goal.md` is on `design/<topic>` while this checkout is another branch gets the switch card. `resume --json` leaves Status as it is, including parked. A source that changed still marks that one decision reopened. Waiting lines name each person once, with the date recorded on the question, and stay near 120 characters. When every open decision is `to-question` or `to-research`, Run next names the open-questions command and the proposal. A parked screen has no Park command. An ended screen has one command, `reopen`. Proposal pages include dated files under `docs/architecture/proposals/` whose path or opening text names the topic.

## While it is open

The session stays open until the user parks or ends it. A decision, an ending or a commit does not close it. Free-form requests (edit the proposal, explain, compare, draft) stay inside the session: one question per card, nothing settled without a `choose-*` word, files only in the topic folder. Say the status on every turn, as its own short section (1.226.0): the open line, the step on its own line when there is one, and Park on its own line.

```text
Design session open: <topic>
Step: <decision>.
Park: `/crav1-design-architecture <topic> park`
```

The `ending` of an open design (1.226.0) is sections with a blank line between them: the checkpoint, the status section, then `Run next:` with the screen's own next commands (the same list the screen shows, Park included), one label line above one command each. The reason line is left out when it only repeats the checkpoint.

`next` is the guided card. A yes that adds or changes a decision starts that decision; do not add a stop-or-go card after it. When other decisions can still be made, recommend going on. Recommend stop only when nothing else can be decided, or the user asked to stop.

Stages and renames (1.226.0): `settle` marks the stages `needs another look` only when the end-state text or the chosen option really changed; a goal change, a revisit or a changed source only reopens the decision. A `stage` move keeps the state of a name already saved; a new name starts `open`. A rename in `change-goal` puts the new title in `questions.md`, the diagram heading and the session in the same write, and every move also matches the former titles.

A decision that already waits on a named person is `to-question`, not a `choose-*`. A reopened decision needs `--revisit-yes` before settle, even when the choice stays the same. A short unique prefix such as `Your idea` matches the option; a miss lists the accepted names and writes nothing.

Park prints `Session parked` and the plain command. End or close prints `Session ended` and the same command. Both write `session.json` (`open`, `parked` or `ended`).
