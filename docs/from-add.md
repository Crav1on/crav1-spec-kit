# From new information to an existing spec

Kit not in this project yet? [Install first](install.md) (Cursor and Claude Code; the slash commands match, the files do not). After a Cursor plugin install, the short command loop is [plugins/crav1/README.md](../plugins/crav1/README.md). Claude Code has no plugin.

Use this when **one spec already exists** and there is **new information** for that spec. Minutes, a transcript, an email, or a chat thread with many items is [from-meeting](from-add-to-spec-meeting.md). A kept addition is handed here. The quote label follows the kind and the date. A `State:` line is not part of that quote. The impact check still runs.

`/crav1-tighten-spec` stays for mushy wording. This command is for new information. Since 1.134.0 the PR record, the merge-safe formats, and the picture offer name other skills and do not open them. The rule is [Opening another kit skill](reference/open-skill-file.md). [Match](from-existing-to-specs-with-bundle.md) creates the folders. This command updates one that already exists. It does not replace [intake](from-bundle-to-specs.md), [a spark](from-nothing.md), or [a pile of ideas](from-ideas.md). It does not write application code.

A not-started spec (match status `not in the code`, or a thin spec) can keep taking information until planning. Adding information does not start planning and does not write `plan.md` or `tasks.md`. A kit script this command runs uses the interpreter in [Running a kit script](reference/running-scripts.md). Since 1.144.0 that is `python` on Windows and `python3` elsewhere, with `PYTHONUTF8=1` and `-X utf8`, including the notes index and `merge_safe_migrate.py`.

Since 1.61.0 every input is saved once as one full note in `docs/notes/YYYY-MM/` (by source date, with the import date recorded); for a fact, the fact plus the passage around it. The spec gets only its own short point with `Full source: <note>`, and the note gets the slug in `used_by`. Notes are never absorbed. The same source again is not imported twice; a disagreement is flagged as a conflict, never overwritten. A parked spec gets nothing; the note waits for it.

## First prompt

New chat. Strong reasoning model. Not the host plan UI yet.

Name the spec when one folder is the target. Paste the new information in the same message.

```text
/crav1-add-to-spec
@docs/specs/<slug>/

<the new information, in your words>

Add this to that spec. Do not write code. Do not plan.
```

That slash command *is* the prompt.


To find code that no spec covers yet, with no change to point at, `/crav1-add-to-spec` is not the skill: run `/crav1-existing-to-specs recheck` (1.108.0), then bring a gap back here after a yes.

## Steps

| Phase | You | Agent |
| --- | --- | --- |
| Target | Named one `docs/specs/<slug>/`, or pick from the options | Options only when the target was not named, or more than one existing spec could fit. One option per spec folder. Does not ask for a typed slug. Does not create a slug |
| Add | — | Quotes the new information in that `spec.md`. Labels what is new versus what was already there. Inferred stays inferred. Does not invent acceptance, architecture, or tasks |
| Impact | If other files are affected, pick apply or leave them alone | Reads `docs/system/` and the other specs. Lists each proposed edit in one line. Does not edit those files until apply |
| Stop | Glance, then `/crav1-finalize-commit` if a changed file should be in git | Does not plan, implement, or commit |

No spec folders under `docs/specs/` (other than `_template`): the command stops and points at spark, ideas, intake, or match.

Match status stays as it is unless the new information itself says the status changed.

## What gets written

The target `docs/specs/<slug>/spec.md`, unless the new words were already there.

A mail, a transcript, a chat, a screenshot, or another original that is quoted is also written under `docs/sources/YYYY-MM-DD-<slug>/`, with a `README.md`. The spec `Source:` and `Trace:` lines link to that folder. A short fact typed for this spec does not get a source folder. This command does not commit.

`docs/system/` and other specs change only when apply is picked. Each of those edits was listed in one line (file and what would change). Leaving them alone writes nothing outside the target spec.

No `plan.md`. No `tasks.md`. No application code. A missing `docs/system/` is not seeded here. This command does not create `glossary.md`. When that file already exists, a new row from the new information can be one of the listed edits. It is not written unless apply is chosen. A meaning the new information does not state is `to be researched`. Existing rows are not rewritten. A quote that is a yes for an `## Approval needed` item is not written as `Answered:` or `Approved:` (1.141.0). Name [Record a person's yes](from-record-approval.md).

Since 1.211.0, when the slice has a `ui/` folder, `/crav1-add-to-spec` warns before the write card when the new information touches a signed-off UI screen, for example `This change touches the signed-off screen Orders list (S1).` It does not edit `ui/` and does not clear the yes. Run [`/crav1-design-ui`](from-design-ui.md) to change the screen; it says whether the change is material (the yes is cleared) or a typo (the yes stays).

Since 1.207.0 a clear answer also runs the stale-state check. Notes that still say the choice is open, and lines that still carry the old value, are one card with a diff. On yes each note gains `Superseded <date> by <decision>.` A verbatim quote is left as it is.

## After

When this changed an existing spec, the run ends as [How a run ends](reference/run-ending.md) says:

```text
Run next:
The new information is not tightened yet.

Tighten the spec:
`/crav1-tighten-spec orders-api`

Uncommitted: 1 file; commit with `/crav1-finalize-commit` when ready.
```

`scripts/ending.py` prints that block from the shared helper (1.200.0). When a `design/<topic>` branch is checked out or owns the change, the same helper shows a stay card first. The recommended option stays on that branch.

Resolve and the plan are not listed here. `/crav1-tighten-spec` names them when they apply, as the [New information on an existing slice](reference/workflow.md#new-info) route says. This command does not run the next step. `/crav1-help next` gives the full order.

A handoff from `/crav1-read-environment` or `/crav1-suggest-tests-for-code` asks once at the end of that run, not once per item: The system picture may now be out of date. Run `/crav1-refresh-system-notes`? It does not run that command. A meeting handoff does not ask.

When the spec already has a tighten-and-plan walk and this edit only touches Match, In the code, Trace (1.215.0), a Synced at line, or adds a question that is already answered, the run offers Restamp (Recommended) or Leave the stamps (1.148.0). Restamp refreshes the walk's stamps. No step reopens. The walk is not started. A goal, a constraint, or a new open question still waits for the walk's next resume, which reopens only the step that owns that section.

A dump or a code change confirms the sort on one card: `yes (Recommended)`, or typed changes on that card's free-text answer (1.130.0). Since 1.145.0 that reply prints a findings table immediately before the card. The card names each item and its recommendation. It does not say `table above` unless that table is in the reply. The card is not asked without the table. A meeting item stays its own question, which already names the item. See [From a dump](from-add-to-spec-dump.md) and [From a code change](from-add-to-spec-code-change.md).

Reference page: [add-to-spec](reference/skills/crav1-add-to-spec.md)

Since 1.212.0 the stale-state check (`--question`) matches a question by its words, not its place.

## 1.218.0 changes

After a spec line is added, the ending says plainly whether it creates work: `No new work: T3 already covers the new spec line.`, or that no task covers it yet, with the [gap and fix path](reference/gap-path.md) card **Add as work?**.

## 1.220.0 changes

`/crav1-add-to-spec` lists the questions in the source that are addressed to you under `Asked of you:` in its ending. Each gets a card with two options: **Draft a reply from the specs** answers from the specs and notes, with their sources, in the source's language, shown here only and never sent; **Skip it** drafts nothing. When the specs cannot answer, it says what is missing and offers an ask draft instead. The ending's `Written:` line lists every place the run wrote ([write destinations](reference/write-destinations.md)).

## 1.222.0 changes

When `/crav1-add-to-spec` adds an open question, it settles in the same run which tasks wait for the answer, so a branch run never reads the question as a hold by surprise. Each added question gets a card: **None, the work goes ahead**, **Hold** the tasks it names, or **Hold the whole slice**. When the same input says the work goes ahead without waiting for the answers, the question gets `Blocks: none` with the run's closing yes and no extra card.
