# Generated views, hand edits, and the 1.x import

Since 2.0.0-alpha.12 the files people read about build state are views of `.crav1-2/events.jsonl`. Since 2.0.0-alpha.25 the repo-wide dashboards live in `crav1/views/`, out of the SoT.

- **Generated**: rebuilt by a script from the log, deterministic. The same log gives the same bytes.
- **Authored**: prose the kit (model) or you write, which is itself the record: `spec.md`, `plan.md`.

## The header

Every generated file starts with two lines:

```text
<!-- generated from .crav1-2/events.jsonl, edits are picked up. Rebuild: python -m crav1_2 view -->
<!-- upto 01KC... -->
```

The second line names the last event the file was built from. The engine uses it to tell your edit from a log that moved on.

`python -m crav1_2 view` writes every view. A file whose body has not changed is not written, so running it twice changes nothing. Once `view` has run, every engine command ends by rebuilding the views that no longer match the log, except the words that only read: since 2.0.0-alpha.27 `show-sot` and `show-state` neither rebuild views nor record hand edits, so with views on they write nothing.

A view never overwrites an authored file. A 1.x `tasks.md` stays as it is, and the reply names `import-1x`, which turns it into a view.

## Per-spec views

In place in `crav1/specs/<slug>/`:

| File | Shows |
| --- | --- |
| `tasks.md` | One checkbox line per task (`- [ ] T3 Write the runbook <!-- task_... -->`), then each task's waits and branch. |
| `verify.md` | Each task's last verify result, how, and the date. |
| `status.md` | The branch-state report (C036). Since 2.0.0-alpha.31 its first line under the title is the reminder "A feature is the capability the product gains, and a spec is the document that describes it." Then branches and pull requests (a merge says how sure it is, for example "confirmed by the pull request host"), open questions with any passage that may answer them, answered questions, approvals, and claims. Since 2.0.0-alpha.32 a parked or retired spec says so under the reminder (`State: parked since <date>: <why>`, or `State: retired on <date>, merged into <slug>`), and a spec others were merged into lists them (`Merged from: <slug>, ...`); an active spec shows neither line. |

The reminder appears exactly twice in the kit's output: once when `new-spec` starts a spec, and on each status page. It is never written into `spec.md`, `plan.md` or outside text; `review plain` refuses it, because it names the kit word spec.

`spec.md` is authored only: problem, goals, acceptance checks, steps (2.0.0-alpha.32: written by `split-steps`, `- S1: <outcome>` lines a plan groups its tasks by), constraints. It links to `status.md`; the template has the line `Status: [status.md](status.md)`. The Branches paragraph, the Match Branch line, Open questions and the Approved line are not stored in `spec.md` in 2.0; they are views in `status.md`. The spec's fingerprint (`crav1_2.spec_views.spec_fingerprint`) covers intent only, so a merge, a tick or a claim never moves it, and a plan review does not reopen on a merge mark.

Inside a spec's own views the short form (`T3 Write the runbook`) is enough. Committed views show dates in UTC so every machine builds the same bytes.

## Repo-wide views

One file per kind in `crav1/views/`, each linked from `crav1/sot/index.md` (as `../views/<page>`) once it exists. Since 2.0.0-alpha.17 the index links `facts.md`, `decisions.md` and `assumptions.md` always and the generated views only when views are on (`view` has run), so every link resolves; `view` rewrites the index with all eight (the feature list joins in 2.0.0-alpha.31). There is no `todos.md` since 2.0.0-alpha.26: todos are JSONL in the project folder (`.crav1-2/todos.jsonl`, `.crav1-2/todos.local.jsonl`) and `todo list` shows them:

| File | Shows | Committed |
| --- | --- | --- |
| `crav1/views/build-map.md` | Per slice, branches in waves; a branch waits for its base branch and the branches that hold what its tasks wait on; each task with its state. Written only by `build map <slug> yes` since 2.0.0-alpha.34 (decision 16), never by a view rebuild | no |
| `crav1/views/claims.md` | Claims that hold now; a claim past its until is gone | no |
| `crav1/views/ready.md` | Every task's state and why; since 2.0.0-alpha.32 the tasks of a parked or retired spec are left out | no |
| `crav1/views/designs.md` (2.0.0-alpha.13) | Per design topic, sorted by slug: its state and park line, what is decided (oldest first; a replaced decision only as the "was" of its replacement), what is open (questions with who and when, and any clash), and the notes in the user's words. Empty sections are left out. Since 2.0.0-alpha.16: a `### Stages` section when the topic has stages, one line each (`Stage 1, Gateway in test (ST-NT2W): settled`, or `needs another look:` and the decisions whose pick changed after the settle), and `went ahead <date>` in the state line after a go-ahead. | yes |
| `crav1/views/features.md` (2.0.0-alpha.31, FD2) | One row per 2.0 spec, sorted by slug: the feature in one line (the slice label), the slug, links to its `spec.md` and `status.md`, and its state from the fold (merged, pull request open, on a work branch, or no branch yet; tasks done of all; open questions). A slice whose folder is a 1.x spec, or has no `spec.md`, is not listed. Which slices have a 2.0 `spec.md` is read once per rebuild, and the hand-edit base reuses it. A hand edit is treated like any other generated view. Since 2.0.0-alpha.32 the state of a parked or retired spec leads its State cell (`parked since <date>`, `retired on <date>, merged into <slug>`), and parked specs sort after the active ones, retired ones last. | yes |

`crav1/sot/decisions.md` also shows each design decision as one short block (question, chosen, over, why, date) after the link-to-spec decisions, which render as before. `design commit <topic>` writes `crav1/views/designs.md` even when views are off, then commits it with the log.

Since 2.0.0-alpha.19 a passage cited in a client repo or a stored copy shows as a link in `crav1/sot/facts.md`, `decisions.md` and the note pages: a permalink, a relative link, or plain text when none can be formed ([starter.md](starter.md#clickable-citations-200-alpha19)). Each writer reads `.crav1-2/repos.json` (the project folder since 2.0.0-alpha.26) once and passes it to the render. The same record gives the generated page `crav1/sot/system/repos.md` (2.0.0-alpha.26): one row per repo (name, location, URL, commit), rebuilt on every view run, after `repos remove` and after the starter's yes. There is no page until the record exists; a hand edit is read like any other generated view, and an authored file of that name is kept.

The generated page `crav1/sot/system/security.md` (2.0.0-alpha.33) lists the kept security findings from the log (`review.ran` with check `security` and the latest `finding.recorded` of each finding): an Open table first, oldest first, then a Closed table, each row with the finding's handle (`FN-1JA6`), severity, target, day and text, and on a closed row when and how it closed. A struck finding is not listed. It is written through the system notes' one writer after every `critique record`, `strike` and `bring-back` of a security finding, whether views are on or not, and rebuilt on every view run. There is no page until a security review ran; a hand edit is read like any other generated view. A finding closes only through the shared close-check (2.0.0-alpha.38), once it is both verified and merged.

## Breadcrumbs

Where context is not already clear (cross-spec lists such as `ready.md` and `claims.md` in `crav1/views/`), an item shows as `slice › feature › item`:

```text
Feed intake › feed-intake › T3 Write the runbook
```

The feature is the task's branch without the `feat/` prefix, or `(no branch)`. A breadcrumb is built in the view from ids and current labels and never stored, so a rename changes every breadcrumb. The separator is `›`, because `|` breaks Markdown tables. When a breadcrumb is too wide, the middle levels are shortened first.

## Commit or not

| Committed | Not committed (gitignored, rebuilt on every command) |
| --- | --- |
| `crav1/specs/<slug>/tasks.md`, `verify.md`, `status.md`; `crav1/sot/facts.md`, `decisions.md`, `assumptions.md`; `crav1/views/designs.md`, `features.md` (2.0.0-alpha.31); `crav1/sot/system/repos.md` (2.0.0-alpha.26); `crav1/sot/system/security.md` (2.0.0-alpha.33); `.crav1-2/events.jsonl`, `.crav1-2/todos.jsonl` | `crav1/views/claims.md`, `ready.md`, `build-map.md` (`crav1/views/.gitignore`); `.crav1-2/snapshot.json`, `.crav1-2/events.local.jsonl`, `.crav1-2/settings.local.json`, `.crav1-2/todos.local.jsonl` and `glossary-list.md` (`.crav1-2/.gitignore`, 2.0.0-alpha.26) |

`init` writes both `.gitignore` files. A merge conflict in a committed view is never resolved by hand: the log merges by union, and the next engine command (or `view`) rebuilds the view from the merged log and says so.

## Hand edits

At the start of every engine command (except the read-only `show-sot` and `show-state`, 2.0.0-alpha.27), each generated file is compared with the view of the log at its `upto` event.

- **Clear edits** are recorded at once with `by: hand`, with a one-line notice and an undo command:
  - a tick or untick on a task line (`task.ticked`, `task.unticked`) or a todo line (`todo.closed`, `todo.reopened`);
  - a new label on a line whose id still matches (`item.renamed`).

  ```text
  Recorded your edit in `crav1/specs/feed-intake/tasks.md`: T1 Write the runbook ticked (by hand). Undo: `python -m crav1_2 undo 01KC...`
  ```

- **Unclear edits** go on one card, and the file stays as it is until you answer: deleted lines, new lines without an id, moved or merged lines, and text that maps to nothing.
  1. Keep the edits: write what the log can hold, then rebuild the files (Recommended): `python -m crav1_2 hand-edits record`. A deleted task line becomes `task.removed`, a new task line becomes `task.created`, a deleted todo line closes the todo. Line order and free text have no place in the log.
  2. Drop the edits: rebuild the files as the log says: `python -m crav1_2 hand-edits undo`.

Undo is always a reverse event, never a rewrite of the log: `undo <event id>` appends `task.unticked` for a tick, the earlier label for a rename, `todo.reopened` for a closed todo, and `task.removed` for a created task.

The gitignored views depend on the clock (a claim expires), so they are rebuilt on every command and an edit there is replaced, not picked up.

## The one-time import

`python -m crav1_2 import-1x` shows what it would write and changes nothing. `python -m crav1_2 import-1x yes` does it:

| 1.x file | Events |
| --- | --- |
| `crav1/specs/<slug>/tasks.md` (authored) | `slice.created`, `task.created` with waits, `task.ticked`; the file then becomes its view |
| `crav1/specs/<slug>/build-progress/<branch>.md` | `branch.created`, `pr.opened`, `pr.merged` (when git shows the merge commit, `seen: git`), `task.ticked` for built tasks, `verify.recorded` for verified ones |
| `crav1/specs/<slug>/walk-progress.md` | `question.opened` for each question the resolve step kept open. The step stamps are not carried over: 2.0 reruns parts by content fingerprint. |
| `crav1/specs/<slug>/claims.md` | `claim.taken`, until the day after it started |

It appends through the engine, removes the record files, writes the views, and in a git repo commits exactly those paths in one commit. Then (2.0.0-alpha.15) it records that commit as kit work, `commit.created`, in a record commit that holds only the log line. Items already in the log (same slug, task position, branch name, pull request number, or claim) are reused, so a second run finds nothing to do. No transition views are written under the old names. Since 2.0.0-alpha.26 the import leaves `.crav1/todos.md` and `.crav1/todos.local.md` where they are and writes no `todo.*` event; `todo convert` moves them into the JSONL todo files once, after its own yes.
