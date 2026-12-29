# Part events and part states

The walk record tracks parts, not only steps. Three event kinds are added to `.crav1-2/events.jsonl`. The log stays append-only and stays schema 1. An old log still loads. Since 2.0.0-alpha.11 an older engine skips an event type or a field it does not know, with one warning per run, and reads the rest (see [the events log](#the-events-log) below).

| Kind | Data |
| --- | --- |
| `part.started` | `flow`, `spec`, `part` |
| `part.finished` | `flow`, `spec`, `part`, `inputs`, `outputs`, optional `handover` (2.0.0-alpha.34) |
| `part.reopened` | `flow`, `spec`, `part`, `reason`, optional `finding` |

`inputs` and `outputs` map an input code (`spec:constraints`, `tasks:all`, `sot:all`) to its fingerprint when the part finished. `outputs` is never empty. `finding` is `{"part": ..., "what": <input code>}`.

## Words that write

- `part-start <flow> <slug> <part>` (2.0.0-alpha.34) appends one `part.started`: one fresh worker took the part. It is the first writer of `part.started`.
- `part-finish <flow> <slug> <part> [handover-file <path>]` appends one `part.finished` with the fingerprints of what the part reads and writes now. With `handover-file`, the worker's one block for the next part goes on the event as `handover`: secret-redacted, at most 2,000 characters (the schema refuses a longer block or one that still holds a secret).
- `part-reopen <flow> <slug> <part> <what>` appends one `part.reopened` with the finding. `because <reason>` adds or replaces the reason.

All three refuse an unknown flow, slice, or part, and need `init`. The walk runs them (2.0.0-alpha.34): `flow next <flow> <slug>` names the next part and its packet and writes nothing (see `skills/crav1-2-walk/references/walk.md`). No `v` bump for `handover`: an alpha.33 reader drops the field with its one warning.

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
- `by` is the writing tool: engine, walk, chain, fuku, hand, or design (the design session, 2.0.0-alpha.13). `for` is the person, from git `user.name` in the repo. From 2.0.0-alpha.26 every new line carries a non-empty one-line `for`: with no git `user.name` the append is refused before anything is written ("Refused: git has no user.name here. Set it with `git config user.name "Your Name"` and run again.").
- Lines written by 2.0.0-alpha.10 and earlier have no `after` and no `for`, keep their `at` offset, and carry `run`. Lines from 2.0.0-alpha.11 to alpha.25 may say `"for": null`. Both load as they are; reading never rewrites the file, and the `for` check is on the write side only.
- Host events (2.0.0-alpha.26): `pr.opened`, `pr.merged`, `pr.closed`, `claim.taken` and `claim.released` written by a host word (ship, build, claim) carry an optional `login` in `data`, the signed-in GitHub login read with the read-only `gh api graphql` viewer call. It is left out when no host is signed in, on Azure DevOps, and when host reads are off. `review.posted` keeps its `reviewer` field as it was.
- `repo.by_user(events, user)` keeps the lines written for one person. The gates that read another person's event go through it: the re-review base in `review pick` (the newest review must be the caller's own line), the own-claim check in `claim take`, `claim release`, `build launch` and `build result`, and "started by" in `build next`. A line with no `for` is nobody's; an old claim.taken without `for` still counts by its owner.

Which readers are per user and which read shared project state (2.0.0-alpha.49):

| Reader | Reads | What it reads |
| --- | --- | --- |
| Claims (`claim take`, `claim release`, `build launch`, `build result`) | per user, `repo.by_user` | your own `claim.taken` lines |
| The close-check (after every `verify record`) | per user, `repo.by_user` | your own verify rows and recorded merges, which close what they prove |
| The re-review "yours" (`review pick`, `review post`) | per user, `repo.by_user` | your own `review.posted` lines, by the signed-in login |
| The walk resume (`flow next`) | per user, `repo.by_user` | your own `part.*` lines |
| The merge gates (`ship merge`) | per user, `repo.by_user` | each person's latest review per login: one person's approve never lifts another's changes-needed |
| Approvals (the record-approval gate) | shared project state | every `approval.recorded` for the spec, whoever recorded it; the list only marks yours |
| The plan review's handled findings (`plan_review.handled`) | shared project state | a kept finding is handled once any task links it or it is struck |
| Azure Boards link lookups (`workitem.linked`) | shared project state | the board item a spec or task is linked to, whoever pushed it |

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

### Changes only add (decision G, 2.0.0-alpha.21)

The event schema grows only by adding:

- A change adds a new event type, or a new optional field on an existing type. Nothing else.
- A field is never renamed, never removed, and never given a new meaning. A type is never renamed or removed either. When a meaning has to change, a new field or a new type carries it and the old one stays readable.
- A new field is optional: an event without it means what it meant before the field existed.
- Older readers skip what they do not know (see above), so an older engine still reads every log a newer one writes. `v` stays 1.
- The schema is declared `v1 stable` at Gate A. From then on this rule is a promise, not a habit.

### Facts from outside

A fact learned from outside carries `seen`: git, host, walk, or user. A fact recorded twice keeps every `seen` value: a merge seen in git and then confirmed by the pull request host folds to one merge with `seen` `git, host`.

### Never rewritten

The log is append-only. `.crav1-2/snapshot.json` is a cache of the folded state up to one event id (`upto`). It is gitignored by `.crav1-2/.gitignore`, refreshed by writers, and rebuilt when it is deleted; reads use it only when the log still starts with the bytes it covers, and no output depends on it. `python -m crav1_2 log` prints the log for people: true order, repeated lines skipped, local times. It writes nothing.

### Event types added in 2.0.0-alpha.11

| Group | Type | Data |
| --- | --- | --- |
| Branches and pull requests | `branch.created` | `branch`, `name`, `base`, `slice`, `tasks`, optional `repo` |
| | `pr.opened` | `pr`, `number`, `branch`, `into`, optional `repo`, `release` (2.0.0-alpha.24), `login` (2.0.0-alpha.26) |
| | `pr.merged` | `pr`, `commit`, `on` (UTC), `seen`, optional `login` (2.0.0-alpha.26) |
| | `pr.closed` | `pr`, `reason`, optional `by`, `seen`, `login` (2.0.0-alpha.26) |
| | `branch.deleted` | `branch`, `seen` |
| Tasks and verify | `task.created` | `task`, `slice`, `label`, optional `after_tasks`, `step` (a spec step such as `S2`, 2.0.0-alpha.35), `verify_note` (the task's named checks, items split by `;`, C071), `owner` (who owns a production write, C071) |
| | `task.changed` | `task`, `after_tasks`, `links` or `step` (a label change is `item.renamed`) |
| | `task.ticked`, `task.unticked` | `task`, optional `seen` |
| | `task.removed` | `task`, optional `replaced_by` |
| | `verify.recorded` | `task`, `result` (verified, failed, unverified), `how` |
| Identity | `slice.created` | `slice`, `slug`, `label` |
| | `slice.parked` (2.0.0-alpha.32) | `slice`, optional `why` |
| | `slice.resumed` (2.0.0-alpha.32) | `slice` |
| | `slice.retired` (2.0.0-alpha.32) | `slice`, `how` (`retired`, `merged` or `converted`), optional `into` (the slice it was merged into; required when `merged`), `note` (the note it became; required when `converted`), `why` |
| | `item.renamed` | `item` (any item id), `label` |
| Questions and approvals | `question.opened` | `question`, `text`, optional `slice` (required before 2.0.0-alpha.13), `design`, `who` |
| | `answer.matched` | `question` (a question id), `note`, `passage`; the question stays open. The older form with the question's text and `spec` still loads. |
| | `question.answered` | `question`, `answer`, optional `refs` |
| | `question.held` (2.0.0-alpha.35) | `question`, `scope` (`full` or a spec step such as `S2`), optional `waits_for` (an outside pull request or release, in plain words) |
| | `question.unheld` (2.0.0-alpha.35) | `question`, `how` (`answered`, `met` or `lifted`); lifts every hold of the question |
| | `approval.requested` | `approval`, `role`, `holds` (task ids), optional `slice`, `what` (C046: what the role gives a yes to; one role and one what is one approval) |
| | `approval.recorded` | `approval`, `role`, optional `who` and `quote` (2.0.0-alpha.35: the person of the role who said yes, and their words), `source`, `said_on`, `accepted_by` and `accepted_on` (C046: where the quote came from and its date, who accepted it and when; both dates are kept); a record whose role is not the requested role clears nothing |
| | `approval.cleared` (C046) | `approval`, `on` (a date), `why`: a material change; the recorded yes no longer counts and the approval holds its tasks again |
| | `approval.skipped` (C046) | `approval`, `how` (`implied` or `skipped`), `gate` (`merge`, `verify`, `ready` or `walk`), `reason`, `tasks` (task ids), `on` (a date), optional `who`; the gate did not wait, and the hold on those tasks is released; it is not the yes |
| Claims and todos | `claim.taken` | `claim`, `branch`, `tasks`, `owner`, `until` (UTC), optional `login` (2.0.0-alpha.26) |
| | `claim.released` | `claim`, `why`, optional `login` (2.0.0-alpha.26) |
| | `todo.added` | `todo`, `text`, optional `slice`, `remind` (a date) |
| | `todo.closed` | `todo`, `why` |
| | `todo.reopened` (2.0.0-alpha.12) | `todo` |
| | (2.0.0-alpha.26) | The three `todo.*` types stay defined and folded, so older lines load; nothing writes them any more. Todos are JSONL in `.crav1-2/todos.jsonl` and `.crav1-2/todos.local.jsonl` (`crav1_2.todos`), and `import-1x` no longer turns 1.x todos into events. |
| Designs and stages | `design.opened` | `design`, `topic`, optional `slice` (required before 2.0.0-alpha.13), `end_state` |
| | `stage.defined` | `stage`, `design`, `label`, `reads` (decision ids) |
| | `stage.changed` | `stage`, `reads` |
| | `stage.settled` | `stage` |
| | `decision.made` (2.0.0-alpha.13) | `decision`, `question`, `options` (one-line texts, 2 to 12), `chosen` (one of the options, case ignored), `why`, optional `design` (required before 2.0.0-alpha.14), `who`, `replaces` (a decision id), `answers` (a question id; closes it), `no_alternative` (required with one option), `original_date` (a date, 2.0.0-alpha.14), `source` (a note id, `#`, a passage id, like `2026-12-11-architecture-doc#p-003`, 2.0.0-alpha.14) |
| | `note.captured` (2.0.0-alpha.13) | `design`, `kind` (concern or idea), `text` (the user's words, verbatim) |
| | `design.parked` (2.0.0-alpha.13) | `design`, `where` (where we were, in the user's words) |
| | `design.went_ahead` (2.0.0-alpha.16) | `design`, `wrote` (the relative paths go-ahead wrote, at least one), optional `slice` (the spec slug of `--slice`), `accepted_findings` (the findings the user accepted, in their words, up to 12) |
| Policy | `policy.set` (2.0.0-alpha.14) | `types` (one or more, comma separated), `mode` (auto-accept or review), `hosted` (where the repo is hosted, in your words) |
| Source changes (2.0.0-alpha.15) | `commit.created` | `commit`, `branch` (a branch name), `tasks` (task ids, `T3` or `login/T3`; may be empty), optional `content` (the commit's 40-character `git patch-id`) |
| | `repo.changed` | `repo`, `branches` (names, at least one), `head` (a commit), optional `unnamed` (how many commits the log does not name) |
| | `scan.done` | `repo`, `covered` (full commit hashes, at least one: the visible branch tips), `imported` (0 or more) |
| | `change.imported` | `commit`, `note` (the SoT entry, a note id), `branch`, optional `content` (patch id) |
| | `change.linked` | `to` (`spec:<slug>`, `feature:<slug>`, `task:<slug>/T<n>`, `task:<task id>`, or `none` for a branch only), and `commit`, `branch` or both; optional `note`, `role` (main or extra) |
| | `source.included` | `path` (a relative file or folder path) |
| Starter (2.0.0-alpha.20) | `copy.redacted` | `copy` (the stored copy rewritten), `count` (addresses replaced), `why`, optional `note` (the note id of its folder) |
| Capture (2.0.0-alpha.29) | `asked.opened` | `asked` (an `asked_<ULID>` id, handle `AQ`), `text`, `who`, optional `note` (a note id) and `passage` (`p-NNN`) |
| | `asked.closed` | `asked`, `how` (`answered` or `skipped`) |
| | `note.marked` | `note` (a note id), `mark` (`used_by`, `later_for` or `waiting_for`), `value` |
| Environments (2.0.0-alpha.30) | `env.marked` | `env` (the name a listing returned), `host` (`azure`, `azure-devops` or `github`), `kind` (`subscription`, `resource-group` or `environment`), `production` (true or false, from the guard), `source` (the read that saw it, no data), optional `login` |
| | `promotion.lined` | `pipeline` (a repo-relative YAML path), `env`, `branch` (a branch, a pattern, or a value as written), `order` (the stage order, 1 or more), optional `repo` (a repo from the client repo record), `source` (the YAML file the line came from when it is not the pipeline), `unresolved` (`env`, `branch` or both: the value is kept as written, never guessed) |
| | `boards.lined` (C126) | `project` (the Azure DevOps `org/project`), `task_type` (the work item type a task becomes), `done_state` (that type's done state, read from the project), `source` (the read), optional `login`; once per project |
| Reviews (2.0.0-alpha.33) | `review.ran` | `review` (`RV`), `check` (`architecture`, `security`, `carte-blanche` or `plan`), `target` (`system`, `spec`, `design` or `change`), `agent`, optional `ref` (the slug, topic, branch or pull request) |
| | `finding.recorded` | `finding` (`FN`), `review`, `severity` (`blocker`, `major` or `minor`), `text`, `state` (`kept` or `struck`; `why` required when struck), optional `where`, `why`, `blocks` (`plan`) |
| | `finding.closed` | `finding`, `how`; written by no user word (the shared close-check, 2.0.0-alpha.38) |

`decision.made` is written only by an engine word, `design decide` (which needs a design) or `starter apply yes`; `append` refuses it. A change is a new `decision.made` with `replaces`, appended together with `decision.superseded`, which now also takes `decision_<ULID>` ids. `note.added` and `note.extended` take an optional `design`: the topic whose captured notes an `add-to-sot this-session` sweep saved. `--design` on `append` takes the topic slug for its id. The session is in [design.md](design.md).

Stages and go-ahead (2.0.0-alpha.16): `design stage <topic> --label "<name>" --reads <ids>` writes `stage.defined`, `design stage-change <stage> --reads <ids>` writes `stage.changed`, and `design stage-settle <stage>` writes `stage.settled`, each `by: design` and only when the user asks. `design go-ahead <topic>` is the one engine word that writes `design.went_ahead`; `append` refuses it. The decisions that stand at a go-ahead count as accepted, derived from the log, so a later new pick on one of them shows as a reversal at the next go-ahead review.

Imported decisions (2.0.0-alpha.14): `starter apply yes` is the other engine word that writes `decision.made`, one per decision you confirmed, with no `design`, the date it was first made as `original_date` and the note passage it came from as `source`. A passage that records a pick with only one option gets `no_alternative`: `alternatives not recorded in the source`. A passage with a pick and no reason stays a fact; no decision is written for it. `sot/decisions.md` shows `decided <original_date> (imported <day>)` and a link to the source passage. A design-less decision is never in a design clash; a later decision replaces it with the normal `replaces`. `note.added` and `note.extended` take an optional `read_commit`: the commit the code a note cites was read at. `policy.set` stores the repo's personal-data policy; the latest one wins, and no policy file is written.

Starter reruns (2.0.0-alpha.20): `starter apply yes` adds to a note it wrote earlier with `note.extended` (no new passages) instead of planning the note again. Optional `know_replaced` names the headings of earlier know blocks that a changed block replaces; optional `located` points passages already in the note at a copy stored later (copy and lines). `copy.redacted` records a stored copy rewritten because an address in it is on the redact list or was answered redact; only `starter apply yes` writes it. No `v` bump: an alpha.19 reader drops the two fields and skips the type with its one warning, and reads the rest of the log.

Source changes (2.0.0-alpha.15): `/crav1-2-import-source-changes` reads these. A commit is kit work only when a `commit.created` names it; the engine writes one after each commit it makes (`design commit`, `import-1x yes`), in a record commit that holds only the log line, because a commit cannot hold its own hash. `source commit-created` writes one for any other kit commit. The repo position is the union of `covered` over every `scan.done`: each hash covers its ancestors. `scan.done` and `change.imported` are written only by `source apply yes` (the first `scan.done` also by `starter apply yes` or `source start yes`); `append` refuses them. Each imported change is one SoT note; `change.linked` with its `commit` and `note` links it, and `change.linked` with only a `branch` records which work a hand-made branch belongs to. Disagreements reuse `question.opened`. `repo.changed` imports nothing. Hashes in `commit`, `head` and `change.*` are the first 12 characters; `covered` keeps full hashes. Details: [import-source-changes.md](import-source-changes.md).

Capture (2.0.0-alpha.29, placeholders): `add-to-sot` writes `asked.opened` for each passage the extractor marks `asked` (a question the source asks of the user); the SoT index lists the open ones under "Asked of you", and `append asked.closed --asked <id> --how answered|skipped --by engine` closes one. A passage marked `contradicts` (`<note id>#p-NNN`) opens one `question.opened` that names both passages. The capture payload's `marks` become `note.marked` events, shown on the note page; a mark is never a note field. No `v` bump: an alpha.28 reader skips the three types with its one warning and reads the rest of the log.

Changed copies (2.0.0-alpha.49, C031): `note.added` and `note.extended` take an optional `copies_changed`, one row per stored copy that is no longer the untouched original: `file` (one of the event's `files`), `redacted` (the kinds removed: a secret kind, `email`, `phone`, `postal-address` or `ip-address`, never a value), `in_source` (how many places the source had blacked out, marked `[redacted in source]`) and `left_out` (each part a partial extract skipped, with `why`). The note page lists them under `Changed copies`. No `v` bump: an older reader skips the field with its one warning and reads the rest of the log.

Environments (2.0.0-alpha.30, placeholders): `env read yes` writes one `env.marked` per environment a read-only listing saw, after the production guard ran on its name (`env guard`); `env map yes` writes one `promotion.lined` per pipeline, environment and branch it reads from the pipeline YAML, and nothing when nothing changed. Both are engine-word only; `append` refuses them. The fold keeps the latest mark per host, kind and name and the latest line per repo, pipeline, environment and branch; `sot/environments.md` renders them. No `v` bump: an alpha.29 reader skips the two types with its one warning and reads the rest of the log. Since C126, `env read yes` on an Azure DevOps repo also writes one `boards.lined` per project, once: the Azure Boards task type (the recorded `child-type`, default User Story) and that type's done state, read from the project (`az devops invoke` GET). A later read finds it in the log and never writes it again; `append` refuses it.

The spec lifecycle (2.0.0-alpha.32, placeholders, A2 D9): `slice.parked`, `slice.resumed` and `slice.retired` fold into a slice state of `active`, `parked` or `retired` (`crav1_2.spec_lifecycle`; every reader asks `is_active`). A slice with no lifecycle event is active, so an older log folds as before. Resume brings back a parked spec only; a retired spec stays retired. Retiring deletes and moves nothing: the spec folder stays where it is. No `v` bump: an alpha.31 reader skips the three types with its one warning and sees every spec as active.

Reviews (2.0.0-alpha.33, placeholders, A4 D3): `critique record <check> <target> yes` writes one `review.ran` and one `finding.recorded` (`state` kept) per finding of the agent's checked answer; `critique strike FN-xxxx why "..." yes` and `critique bring-back <target> FN-xxxx yes` write the same finding again, struck or kept, and the latest record wins. `finding.closed` is defined now and written only by the shared close-check of 2.0.0-alpha.38, once a security finding is both verified and merged; no user word writes it. All three are engine-word only; `append` refuses them, and lint does not count a finding recorded again as an id clash. `review.posted` is the pull request review and is unchanged. No `v` bump: an alpha.32 reader skips the three types with its one warning and reads the rest of the log. Details: [../review.md](../review.md).

Holds (2.0.0-alpha.35, placeholders, A2 D12, decision 42): **an open question with no hold blocks nothing.** `question.held` holds the tasks its scope covers: `full` every task of the question's spec, `S2` only the tasks whose `step` is S2 (the optional `step` field on `task.created` and `task.changed`, new in this alpha). `question.unheld` lifts every hold of the question, and an answered question holds nothing. The one task-state function (`view_model.task_states`) reads only these: no `Blocks:` line is read, and that parser stays for the 1.x import. `critique record` writes `question.held` scope `full` on the question a planning-blocking finding opens (A4 D10); `ship merge ... for-release yes` writes `question.unheld how: met` for each hold of the spec whose `waits_for` names a release, the pull request or its branch (A8 D12). No `v` bump: an alpha.34 reader skips the two types and drops `step` with its one warning, and sees no question hold.

The open-questions words (2.0.0-alpha.35, A11 D6) are the engine word `question`: `question list` reads only; `question settle ... answer yes` writes `question.answered` (and `question.unheld how: answered` when the question was held) after folding the answer into the spec through the guarded spec write; `question hold ... yes` writes `question.held`; `question approval ... yes` writes `approval.requested` or `approval.recorded` with the new optional `who` and `quote`. Since C046 the recorded yes also keeps `source`, `said_on`, `accepted_by` and `accepted_on`; `question approval <slug> <AP> clear material-change <why> yes` writes `approval.cleared`; and `question approval <slug> gate <gate> ... yes` (and verify and the merge themselves) writes `approval.skipped` for an implied approval or a skip with the user's typed reason, with one owned line under the spec's `## Trace`. A record whose role differs from the request is kept in the fold but clears nothing.

The draft words (2.0.0-alpha.35, decision 34) print plain text and write no file. `question reply ... sent yes` writes `asked.closed how: answered` for the questions the user sent a reply to. `question research <Q> yes` tracks a research request as one `question.opened` (its text the request, `who` the role, the same spec or topic): no new type.

New writers of existing types (2.0.0-alpha.22, no schema change): `task-add` writes `task.created`, and `slice.created` first for a new slice. `ship branch` writes `branch.created` (and `slice.created` for a new slice). `ship commit` writes `commit.created` through the same record function as `source commit-created`, with a record commit of its own when the kit lives in the same repo. `ship pr` writes `branch.created` when the branch has no record and `pr.opened` once per pull request, both with `repo` when the work is in a repo from `.crav1-2/repos.json`. `ship merge` writes `pr.merged` (`seen: host`) and, when the host deleted the source branch, `branch.deleted` (`seen: host`). No new type and no new field: an alpha.21 engine reads every log these words write. Details: [../ship.md](../ship.md).

New writers of existing types (2.0.0-alpha.23, the build walk): `claim take` writes `claim.taken` and `claim release` and `claim prune` write `claim.released`. `build launch` writes `branch.created` (tasks with no record yet) and `claim.taken`. `build result` writes only what the log lacks of `branch.created`, `pr.opened` and `claim.released` (the result and the checks in its `why`). `build tick` writes `task.ticked` (`seen: host`) and `claim.released` for finished claims. `build live <slug> <T> mark` writes `approval.requested` (role `live`, `holds` the task, `slice`) and `build live ... approve` writes `approval.recorded` (role `live`), the recorded live yes. `build stop` writes `verify.recorded` (`result: unverified`, `how: stopped: <reason>`) with a `handover`. `build split` writes `task.created`, `task.changed` and `task.removed` (`replaced_by`). `ship commit ... handover-file <path>` writes `commit.created` with a `handover`. No new type; one additive field: the optional `handover` (the worker's checked five-field block) on `commit.created` and `verify.recorded`. An alpha.22 engine reads every log these words write and skips the `handover` field with one warning. Details: [../build.md](../build.md).

New writer of an existing type (2.0.0-alpha.24, verify): `verify record` writes `verify.recorded` (`task`, `result`, `how`; no `handover`). No new type and no new field; an alpha.23 engine reads every log it writes. `verify tick-acceptance` edits `spec.md` and appends nothing. Details: [../verify.md](../verify.md).

Review and release (2.0.0-alpha.24): one new type and one optional field (decision G: existing types change only by adding). `review.posted` (`pr`, `number`, `head`, `reviewer`, `verdict` of `approve`, `approve-with-comments` or `changes-needed`, `kind` of `review`, `re-review` or `reply`, optional `repo`) is written only by `review post yes` (after the one comment is posted) and `review posted yes` (a review you posted yourself); `append` refuses it. The fold keeps a list per pull request; a re-review compares against the reviewer's latest one. `pr.opened` gains the optional `release` (`true`), written by `ship release yes`, which also writes `branch.created` for the source when it has no record. An alpha.23 engine skips `review.posted` and the `release` field with its one warning and reads the rest. Details: [../review.md](../review.md) and [../ship.md](../ship.md).

The fold derives, and never writes:

- a claim past its `until` is gone, with no clean-up event; taking the same claim again with a later `until` renews it;
- a stage needs another look when a decision it reads changed its pick after its last settle, and the state names those decisions (2.0.0-alpha.16). A `decision.made` that replaces it with a different `chosen` (case and spaces ignored) is a change; a wording fix (same pick) and `item.renamed` are not. A legacy decision (`D-0001`, link-to-spec) changes on `decision.recorded` and `decision.superseded`, as before. A later `design.opened` whose `end_state` really differs reopens every settled stage of the topic. `stage.changed` needs a new `stage.settled`; until then the stage is open;
- a design clash: two live `decision.made` (not replaced) that replace the same decision, also with the same pick, or two live `decision.made` on one design with the same question and different picks. The fold picks neither; the replaced decision keeps no `superseded_by`. The clash shows as one open question until a new decision names either clashing decision in `replaces`, and the engine supersedes the other in the same call.

Branches (2.0.0-alpha.13): design lines are lines in the committed log, so they stay on their branch until it merges, like code. No branch is made for a topic and nothing is written to another branch. The union merge keeps both branches' lines, the order between them falls back to time, and a clash becomes an open question instead of the later one winning. The cost: another branch does not see these decisions until the merge, and an abandoned branch drops them unless they were saved first (`add-to-sot this-session`, or park and merge). `design commit <topic>` puts the log and the design views in one commit of their own, followed (2.0.0-alpha.15) by a record commit that holds only its `commit.created` line.

An alpha.11 or alpha.12 engine skips the three new types and the new fields with its one warning, but refuses a whole log that holds a `design.opened` or `question.opened` without `slice`, or any line `by: design`, because it checks the required fields of types it knows and the writer of every line. An alpha.10 engine reads no log written since alpha.11: it refuses every event type and field it does not know.

An alpha.13 or older engine refuses a whole log that holds a `decision.made` without `design` (an imported decision). It skips `policy.set` and the fields `read_commit`, `original_date` and `source` with its one warning. Update the engine before you read such a log.

An alpha.14 or older engine skips the six source-change types with its one warning and reads the rest; it does not know a kit commit from a manual one.

The generated views built from these events, hand edits in them, and the one-time import of 1.x record files are in [views.md](views.md) (2.0.0-alpha.12). Personal events go to `.crav1-2/events.local.jsonl`: the same line format, gitignored, folded with the main log, never committed.
