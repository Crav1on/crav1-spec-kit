# Part events and part states

The walk record tracks parts, not only steps. Three event kinds are added to `.crav1-2/events.jsonl`. The log stays append-only and stays schema 1. An old log still loads. Since 2.0.0-alpha.11 an older engine skips an event type or a field it does not know, with one warning per run, and reads the rest (see [the events log](#the-events-log) below).

| Kind | Data |
| --- | --- |
| `part.started` | `flow`, `spec`, `part` |
| `part.finished` | `flow`, `spec`, `part`, `inputs`, `outputs` |
| `part.reopened` | `flow`, `spec`, `part`, `reason`, optional `finding` |

`inputs` and `outputs` map an input code (`spec:constraints`, `tasks:all`, `sot:all`) to its fingerprint when the part finished. `outputs` is never empty. `finding` is `{"part": ..., "what": <input code>}`.

## Words that write

- `part-finish <flow> <slug> <part>` appends one `part.finished` with the fingerprints of what the part reads and writes now.
- `part-reopen <flow> <slug> <part> <what>` appends one `part.reopened` with the finding. `because <reason>` adds or replaces the reason.

Both refuse an unknown flow, slice, or part, and need `init`. No skill runs them in this alpha. `part.started` has no word yet.

## State

A part's state on one spec comes from its events only, in the fold order (the `after` chain, then time and id; see below): `started`, `finished`, or `reopened`. A part with no event is "not run yet". `finished` keeps the fingerprints. `reopened` keeps the last finish's fingerprints and the reason. Two logs merged in any order fold to the same states. Two events written in the same second keep the order they were written in.

`parts <slug>` prints each part of each shipped flow with its state. A part the log names but no shipped flow has is listed as a problem. The generated `sot/` pages do not change.

## The events log

Since 2.0.0-alpha.11 the log has these rules. There is one log per repo, `.crav1-2/events.jsonl`; slice and spec ids go in `data`.

### One line

```json
{"v":1,"id":"01KC...","after":"01KB...","at":"2026-12-09T00:50:00Z","by":"walk","for":"person A","type":"task.ticked","data":{"task":"task_01KC..."}}
```

- `v` is the schema version. It stays 1 when a new event type or a new field is added. It goes up only when an existing type changes meaning or a key is removed, and an engine refuses a higher `v`.
- `id` is the event's ULID. `after` is the id of the last event the writer saw (null for the first line). `at` is UTC with `Z`; views show local time.
- `by` is the writing tool: engine, walk, chain, fuku, or hand. `for` is the person, from git `user.name` in the repo (null when git has none).
- Lines written by 2.0.0-alpha.10 and earlier have no `after` and no `for`, keep their `at` offset, and carry `run`. They load as they are; reading never rewrites the file.

### Only the engine appends

```text
python -m crav1_2 append <type> --field value ... --by <writer>
```

Scripts, skills and the chain call this command; nothing else writes the file. The engine fills `id`, `after`, `at` and `for`, checks the line against the schema and appends it. An unknown type or field is refused with a plain message. A dashed field name reads as an underscore (`--after-tasks`); a list field takes commas; `--id <ULID>` sets the event id. A type that creates an item (`task.created`, `claim.taken`, ...) gets a new item id when the item field is left out. An event whose id is already in the log with the same content is a no-op; the same id with other content is refused. `append` with no type still reads JSON lines on stdin, and the engine's own words write through the same path.

### Stable ids

Every item gets an id when it is created: a ULID with a kind prefix, such as `task_01KC...`, `branch_`, `pr_`, `slice_`, `question_`, `claim_`, `todo_`, `design_`, `stage_`, `approval_` or `decision_`. Ids never count, so two branches cannot mint the same one. Events link items only by id; a label is a plain field, and a new label is an `item.renamed` event. Views show a short handle, such as `D-1JA6`. The counting ids of earlier alphas (`F-0001`, `G-0001`, `C-0001`, `D-0001`, `A-0001`, `I-0001`) map once, on read, to new ids that every machine computes the same way; the folded state lists them under `legacy_ids`. The lint reports `id-clash` when one event id has two different lines, or when two events create the same item.

### Order

The engine orders the log by the `after` chain, not by clock: an event always comes after the one it names. Only between events that did not see each other (two branches, or old lines with no `after`) does the order fall back to time in UTC, then id. `.crav1-2/.gitattributes` keeps `events.jsonl merge=union`, so a merge keeps both branches' lines, and the merged log folds to the same state in either line order. A line repeated by a merge is skipped.

### Unknown types and fields

A reader skips an event type it does not know, and drops a field it does not know, with one warning per run; it reads the rest. A writer refuses both.

### Facts from outside

A fact learned from outside carries `seen`: git, host, walk, or user. A fact recorded twice keeps every `seen` value: a merge seen in git and then confirmed by the pull request host folds to one merge with `seen` `git, host`.

### Never rewritten

The log is append-only. `.crav1-2/snapshot.json` is a cache of the folded state up to one event id (`upto`). It is gitignored by `.crav1-2/.gitignore`, refreshed by writers, and rebuilt when it is deleted; reads use it only when the log still starts with the bytes it covers, and no output depends on it. `python -m crav1_2 log` prints the log for people: true order, repeated lines skipped, local times. It writes nothing.

### Event types added in 2.0.0-alpha.11

| Group | Type | Data |
| --- | --- | --- |
| Branches and pull requests | `branch.created` | `branch`, `name`, `base`, `slice`, `tasks`, optional `repo` |
| | `pr.opened` | `pr`, `number`, `branch`, `into`, optional `repo` |
| | `pr.merged` | `pr`, `commit`, `on` (UTC), `seen` |
| | `pr.closed` | `pr`, `reason`, optional `by`, `seen` |
| | `branch.deleted` | `branch`, `seen` |
| Tasks and verify | `task.created` | `task`, `slice`, `label`, optional `after_tasks` |
| | `task.changed` | `task`, `after_tasks` or `links` (a label change is `item.renamed`) |
| | `task.ticked`, `task.unticked` | `task`, optional `seen` |
| | `task.removed` | `task`, optional `replaced_by` |
| | `verify.recorded` | `task`, `result` (verified, failed, unverified), `how` |
| Identity | `slice.created` | `slice`, `slug`, `label` |
| | `item.renamed` | `item` (any item id), `label` |
| Questions and approvals | `question.opened` | `question`, `slice`, `text` |
| | `answer.matched` | `question` (a question id), `note`, `passage`; the question stays open. The older form with the question's text and `spec` still loads. |
| | `question.answered` | `question`, `answer`, optional `refs` |
| | `approval.requested` | `approval`, `role`, `holds` (task ids), optional `slice` |
| | `approval.recorded` | `approval`, `role` |
| Claims and todos | `claim.taken` | `claim`, `branch`, `tasks`, `owner`, `until` (UTC) |
| | `claim.released` | `claim`, `why` |
| | `todo.added` | `todo`, `text`, optional `slice`, `remind` (a date) |
| | `todo.closed` | `todo`, `why` |
| | `todo.reopened` (2.0.0-alpha.12) | `todo` |
| Designs and stages | `design.opened` | `design`, `slice`, `topic` |
| | `stage.defined` | `stage`, `design`, `label`, `reads` (decision ids) |
| | `stage.changed` | `stage`, `reads` |
| | `stage.settled` | `stage` |

The fold derives, and never writes:

- a claim past its `until` is gone, with no clean-up event; taking the same claim again with a later `until` renews it;
- a stage needs another look when a decision it reads was recorded, renamed or superseded after its last settle, and the state names those decisions.

The generated views built from these events, hand edits in them, and the one-time import of 1.x record files are in [views.md](views.md) (2.0.0-alpha.12). Personal events go to `.crav1-2/events.local.jsonl`: the same line format, gitignored, folded with the main log, never committed.
