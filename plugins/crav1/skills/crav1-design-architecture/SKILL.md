---
name: crav1-design-architecture
description: >-
  Use when the user wants to decide how the architecture should change:
  systems, environments, hosting, data flows, integrations or deployment.
  Compares real options one decision at a time in a sandbox, then copies
  the chosen design into the architecture spec only at go-ahead.
disable-model-invocation: true
icon: compass
color: purple
---

<!-- Skill files: 1.228.0 -->

# Design architecture

The user brings an idea, a need or a pain point. You work out an architecture change with them. You read what the kit already knows, put two or three real options on the table, argue them out one decision at a time, fold in the user's own ideas, and record each settled choice in a sandbox until the user says `go-ahead`.

Command: `/crav1-design-architecture`.

**Architecture here means the whole landscape**, not only code structure: systems and services and how they connect, environments (dev, test, prod and any others in use), infrastructure and hosting, data flows, integrations, and deployment. Goal criteria, the design, the stages and the go-ahead review may all use these.

This is cross-cutting. It is not a lane. It may run from any lane. It does not start Specify, Plan or Build. It is a later skill, not a starter option. When the user asks for startup options, name only `/crav1-spark-to-spec`, `/crav1-ideas-to-spec`, `/crav1-bundle-to-specs`, `/crav1-existing-to-specs`, `/crav1-read-environment`, and `/crav1-fix-bug`.

Review and tighten find and fix problems in what is written. Design creates new decisions. This skill never critiques the whole spec; `/crav1-review-architecture` never proposes a new architecture.

## Choice words (1.181.0, change-goal and builds-on 1.188.0)

Route first, load second. Exact words, no flags, hyphen-only.

- **Nothing, a topic, or `resume`:** one entry, the status screen. `/crav1-design-architecture`, `/crav1-design-architecture <topic>`, and the same words with `resume` before or after the topic all print that screen from the current files. `resume` changes nothing. There is no `new` word.
- **`next`:** the guided card for the next open decision. Cards appear only from this word, or from a command on the screen that leads into a decision.
- **`park`:** park the session. It prints the parked session screen; Run next is `reopen` (the plain command leaves it parked).
- **`end` or `close`:** end the session. It prints the ended session screen; Run next is `reopen`.
- **`reopen`:** open a parked or ended session again and print the status screen.
- **`status`:** read-only. Show open topics, designs, settled and open decisions, stages and questions. Writes nothing.
- **`fan-out`:** start a competing design under the same goal, as a copy of the current design or from a blank start. The user picks copy or blank.
- **`stage-it`:** suggest a split of the designed end state into stages; the user names and divides them. Optional.
- **`go-ahead`:** review the chosen design, then copy it after the user fixes or accepts the findings. The one step that writes outside the sandbox.
- **`compare-topics`:** one-off comparison of designs from different topics, with criteria the user picks. Never runs unless asked.
- **`prepare`:** gather facts, draft options with recommendations, refresh comparisons. Settles nothing.
- **`change-goal`:** change an open topic's goal in place: ask, end goal, drivers, constraints, criteria, and the decision list (add, drop, reorder, rename). Offer it whenever the user wants a different goal for a topic that exists; never recreate the topic. A card shows the old and the new goal before anything is written.
- **`note`:** save discussion that is not a decision yet (an improvement scan, a vision, a scope list, answers) into the topic folder. Allowed in prepare.
- **`small-fix`:** record a change that needs no design choice; it is copied at go-ahead with no ADR.
- **`builds-on`:** start a new topic that builds on an existing one: `builds-on orders-platform` followed by the idea text. The base topic's settled decisions become fixed inputs.
- **`proposal` and `stages`:** write or list the proposal and the stages. Stage numbers start at 1 everywhere.

A run without the user in the chat, such as a bot or a scheduled job, is always `prepare`, even when another word is given. With no word and no idea text it stops with:

```text
Missing choice. Use one of: <idea text>, resume, park, status, prepare.
```

## Load only the chosen path (1.230.0)

Pick the path from the word, then open only that path's file. Never open `scripts/design_run.py`; the script prints each screen.

- **The screen words** (nothing, a topic, `resume`, `status`, `park`, `end`, `reopen`, `questions`): run that move and give its text as-is. No reference.
- **`next`, a decision card, `settle`, `note`, `add-decision`:** `references/session.md` and, for a card, `references/options.md`. The usage below is enough to call the script.
- **New idea text, `change-goal`, `builds-on`, `fan-out`, `stage-it`, `prepare`, `compare-topics`, the commit card:** `references/flow.md`, only the step for that word.
- **`go-ahead`:** `references/go-ahead.md`.
- **A move or an input key not shown here:** `references/inputs.md`.

Usage, from the repo root (`<py>` is `py -3` on Windows, else `python3`):

```text
<py> scripts/design_run.py note --topic <topic> --title "<title>" [--kind scan|vision|scope|answers|goal|other] --text "<text>"
<py> scripts/design_run.py add-decision --topic <topic> --title "<decision>" [--detail]
<py> scripts/design_run.py settle --topic <topic> --decision "<words of the title>" --input <temp>/settle.json [--revisit-yes]
```

`settle.json`: `chosen` (the full name, or its label: `A` picks `A: Inline retry`), `options` (each `name`, `good`, `bad`, `not_chosen`, `yours`), `why`, `end_state`, optional `adr_title`, `diagram`, `sources`, `reverses`. `note` takes `--input` with `text` or `items` instead of `--text`. A refusal exits 2, names what to fix and writes nothing.

## The script owns the sandbox

Run `scripts/design_run.py` from the repo root (the folder that holds `docs/`), not from the skill folder. It owns the folder format and every move. `docs/architecture/designs/<topic>/inputs/` holds only the user's own saved goal files; scratch input goes in the session's temp folder. On Windows run `py -3`, elsewhere `python3` (`crav1-docs/reference/running-scripts.md`). Content goes in through `--input <json file>`. Do not hand-edit the design files, and never tell the user to hand-edit a spec file. The script saves after every move, so any session can stop and pick up again. There is no cap on decisions per session.

The sandbox is `docs/architecture/designs/<topic>/` on its own design branch (recommended name `design/<topic>`). One goal per topic, in `goal.md`. Each design lives in `designs/<name>/` with `design.md`, `questions.md`, `diagrams.md`, `adr/`, and `stages.md` once staged. `compare.md` scores designs in the topic against the shared criteria. One-off cross-topic comparisons go under `_compare/`. No other skill reads this tree, even after the branch is merged (except `/crav1-explain-tech`, which only lists mentions read-only and calls them not decided, 1.192.0).

## Goal changes and linked topics (1.188.0)

- **A goal changes in place.** `change-goal` rewrites `goal.md` and logs each change under `## Goal changes` with the date, the reason and what was added, removed, renamed, dropped or reordered. A dropped decision stays in the design, marked `dropped` with its reason; it is never deleted. A settled or leaning decision the change touches is marked reopened (`needs another look`), and `resume` continues there. Open questions and leans on the other decisions stay.
- **A linked topic builds on a base topic.** `create --builds-on <base>` records `Builds on: <base>` in `goal.md` and lists the base's settled decisions under `## Fixed from the base topic`. Its design branch is cut from the base's: `git switch design/<base>`, then `git switch -c design/<topic>`. Later base changes come in with `git merge design/<base>` (or `git merge main` once the base pull request is merged), never a rebase. `resume` re-reads the base and names decisions settled or reopened there since the last run.
- **A base decision changes only in the base topic.** The linked topic may not settle, add or change it; the script refuses and offers a revisit, which marks the decision reopened in the base topic.
- **Each topic has its own go-ahead and design pull request.** Go-ahead on a linked topic waits until the base topic's design pull request is merged (`references/go-ahead.md`).

## Stored order, cards and branches (1.189.0)

- Decisions and open questions keep the order they were added, or the goal's order after `change-goal`. Big decisions come first; a detail decision is proposed only after the big ones.
- `create` creates or checks the design branch `design/<topic>` (cut from `design/<base>` for a linked topic). A design branch behind the default branch or `design/<base>` gets a yes card for `git merge --no-ff`, never a rebase (`references/flow.md`, Step 0). Creating the branch, those merges, `switch-branch` and `commit` of the topic folder, each after its yes, are the only git writes the skill makes.
- Step 1 reads the plans, tasks and build maps of slices the ask touches. Planned work is an input, never a new proposal.

## Order, branches, commits and kit version (1.190.0)

- Never offer to recreate a topic that exists; a new or saved goal goes through `change-goal`. `resume` lists saved goal files in `inputs/` not yet applied.
- A session that ends with uncommitted design files offers a commit card first. Never state a kit version you did not read; `kit_check` warns when the files differ and offers `/crav1-update-kit`.

## Hard rules

- One decision per round, each with a reasoned recommendation first, labelled `(Recommended)`. A real tie is said as a tie.
- Two or three real options at the same level. No straw men.
- The user's own idea is its own option, labelled **Your idea**, scored on the same drivers. Never folded silently into another option.
- Claims in confirmed specs, code or config are facts when the file shows them. Claims in a user-supplied file stay ideas until one of those sources supports them.
- A choice that would reverse an accepted ADR, a constraint, an approval item, or a current environment fact is a revisit and needs a separate yes.
- A requirement that shows up is named as one and routed to `/crav1-add-to-spec` at the end. It is not designed here.
- When a slice needs both a UI design and an architecture design, `/crav1-design-ui` runs first (1.211.0).
- Design the end state first. Stage only when the user asks. The user names and divides the stages.
- Before go-ahead, write nothing outside the topic folder. Do not write `Asked:` or `Pending:` lines in any spec.
- A run without the user never settles a decision, never stages, never gives go-ahead, and never writes a real ADR.
- Do not push, merge, tag, or open a pull request; commit only through `commit` after its yes. A commit stays local; the screen's `Ahead:` line names the push as the user's optional step (1.230.0).

## End

The script prints the ending: `design_run.py ending --topic <topic> --input <state.json>`. Give that text as-is. Shape follows `crav1-docs/reference/run-ending.md`. A design that is still open stays open: the ending is the session status line first, then the checkpoint, then `Run next` (`references/session.md`). It does not end the session. Only `park` and `end` change `session.json`.

- A routed requirement names the slice and the requirement text: `/crav1-add-to-spec <slice> <text>`. Never the bare word `fact`.
- After go-ahead, until the design pull request is merged: push the design branch first, then open its pull request. Name no planning step.
- After that pull request is merged: `/crav1-tighten-spec <slug>` for an affected slice, or `/crav1-plan-from-spec` when no slice exists yet.
- Uncommitted files use the shared line: Uncommitted, the count, then the commit command in one code span.
- Stop and commit is a yes for the commit card only when this skill has said so. Otherwise show the commit card.
