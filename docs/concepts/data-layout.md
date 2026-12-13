# Data layout

This page lists every folder and file the kit reads or writes in a product repo, and which command writes it. It also lists the marks the kit adds inside those files, and the spec sections the kit looks for by name. What each command does in full is in the [skills reference](../reference/skills.md). Words used here are in the [glossary](glossary.md).

The kit writes files. It does not commit, push, or open a pull request unless you ask for that in the same turn. The commit and pull request skills do that, one step at a time.

## The tree

A layout that works without extra command-line tools:

```text
docs/system/
  _template/
  landscape.md       # short description, how the parts connect, v0 vs later, bulk A#s, feature index
  repos.md           # named repos (proposed until a URL exists), Synced at, Merges into and Work items go to per repo
  sweep-progress.md  # position of /crav1-update-specs-from-changes-and-prs; not the source of truth (1.124.0)
  diagrams.md        # context diagram; /crav1-refresh-system-notes adds what is new
  glossary.md        # words the source already uses; not a feature spec
  security.md        # kept risks after /crav1-review-security (system pass); not seeded by spark
  adr/
docs/architecture/
  spec.md            # one architecture spec from /crav1-existing-to-specs
  left-out.md        # guesses that stay left out
docs/environments/
  marks.md           # confirmed environment lines from read-environment or map-pipeline-environments
docs/notes/
  index.md           # generated: one row per month
  YYYY-MM/           # month of the source date (1.61.0)
    index.md         # generated: one row per note
    YYYY-MM-DD-<slug>.md  # one full input (fact, dump, code change, meeting) and its source
    YYYY-MM-DD-pr-<repo>-<n>.md  # PR note: one per pull request, its title, description and PR record (1.65.0, 1.97.0)
docs/sources/
  YYYY-MM-DD-<slug>/ # an imported mail, transcript, chat, screenshot, or other original
docs/research/
  <topic>.md         # research notes; a spec's ## Research findings links to them
docs/playbooks/
  <topic>.md         # a filled playbook copied on apply (1.120.0); the first write stays outside the project
docs/architecture/designs/
  <topic>/           # a design sandbox, one goal, on its own design branch (1.181.0); no other skill reads it except explain-tech, read-only, as not decided
    goal.md          # end goal, drivers, constraints, criteria
    compare.md       # designs in this topic scored against the shared criteria
    designs/<name>/  # design.md, questions.md, diagrams.md, adr/ drafts, stages.md once staged
  _compare/          # one-off cross-topic comparisons, only when asked
docs/data-model/
  <model>/
    index.md         # flow, scope, revision; scope confirmed only after a yes
    confirmed.md     # append-only Approved snapshots, one stage and revision each
    proposed.md      # recommendation, decisions, examples, diagrams, transition
    questions.md     # unanswered questions, with the specs they affect
    comparisons.md   # area view and platform view, neither the default
    sources.md       # pinned sources and the hash that was checked
    checkpoint.md    # written when an auto run stops unfinished
    reviews/         # immutable report.md and report.pdf snapshots
docs/specs/
  _template/
    spec.md          # what / why / acceptance
    plan.md          # how / constraints / files / linter
    tasks.md         # ordered, testable slices
    verify.md        # acceptance matrix after implementation
    fix-log.md       # one gap from verify-build-against-spec, fix + re-proof
    live-fix.md      # legacy; new incidents go in fix-log.md
    work-item.md     # optional Azure Boards id starter (comment only)
    ui/              # design.md and experience.md templates (1.211.0)
  <change-id>/
    spec.md
    ui/              # design.md, experience.md, optional mock/; only with a user-facing UI (1.211.0)
    plan.md
    tasks.md
    verify.md
    fix-log.md
    diagrams.md      # ideas-to-spec and tighten-spec
    adr/             # slice decisions
    export/          # EARS, BDD, OpenSpec, YAML, JSON, or BMAD copies
    notes.md         # optional, from ideas-to-spec
    explore.md       # bugs from /crav1-run-exploratory-test
    walk-progress.md # position of /crav1-tighten-and-plan-ready-to-build; not the source of truth
    build-progress/  # one file per work branch for /crav1-build-walk; not the source of truth
    claims.md        # In progress: lines so another session can see a walk (1.151.0)
    work-item.md     # Azure Boards ids, one per line
```

`/crav1-plan-from-spec` writes `plan.md` and `tasks.md` into that folder so teammates see them.

## Who writes what

| Path | What it holds | Written by | Read by (examples) |
| --- | --- | --- | --- |
| `docs/system/landscape.md` | Short description, `## How the parts connect`, v0 vs later, bulk assumptions, `## Feature index`, and optionally `## Ideas`, `## Way of working`, `## Code with no slice`, `## No spec yet in ADO` | Seeded thin by `/crav1-spark-to-spec` and `/crav1-ideas-to-spec` when missing; written by `/crav1-bundle-to-specs` and `/crav1-existing-to-specs`; one index row per new spec; new lines by `/crav1-refresh-system-notes`; system notes by `/crav1-existing-to-specs` when missing; a "No spec yet in ADO" row by `/crav1-ado-sync` | `/crav1-explain-existing-system`, `/crav1-what-do-we-know-about-this`, `/crav1-ado-sync`, `/crav1-build-features` |
| `docs/system/repos.md` | Named repos and a `## Synced at` section, one line per repo and branch | The same commands that seed the landscape; `/crav1-refresh-system-notes`, `/crav1-existing-to-specs`, `/crav1-add-to-spec`, and, where they read repos, `/crav1-bundle-to-specs` and `/crav1-ideas-to-spec` update `Synced at` for a whole repo they read. A one-slice read writes a `Synced at` line in that slice’s `spec.md` instead | `/crav1-explain-existing-system`, `/crav1-plan-from-spec`, `/crav1-update-specs-from-changes-and-prs` |
| `docs/system/sweep-progress.md` | The current sweep's flow, budget, fetch results, queue, proposals, and the previous inventory's open pull requests. Position only | `/crav1-update-specs-from-changes-and-prs`, through `scripts/sweep_progress.py`, after the run is going ahead | `/crav1-update-specs-from-changes-and-prs` on resume |
| `docs/system/diagrams.md` | The context diagram | Seeded with the landscape; new nodes by `/crav1-refresh-system-notes` and the same pass in spark, ideas, intake, match, match-dump, and add-to-spec | `/crav1-explain-existing-system` |
| `docs/system/glossary.md` | Words the source already uses | Filled when missing and appended to by spark, ideas, intake, match, match-dump, and add-to-spec. Existing rows are not rewritten. A meaning the source does not state is `to be researched` | Every skill that writes a spec |
| `.crav1/glossary-list.md` (repo root) | A copy of the glossary list to open; not committed. The folder's own `.crav1/.gitignore` (`*`) keeps that list out of git | `/crav1-glossary as-file`, overwritten each run (1.102.0) | You |
| `.crav1/kit.json` (repo root) | The product repo's vendor list, `schema` 1 and `vendors` (`cursor`, `claude`, `codex`). The version is not stored here. Committed even when `.crav1/.gitignore` is `*` | `/crav1-update-kit`, and `add` or `remove` for one vendor (1.204.0) | `/crav1-update-kit` |
| `.crav1/flags.local.json` (repo root) | Early-access flags for this repo, for example `{"kit2": true}`. Not committed. `.crav1/.gitignore` lists `flags.local.json`. Unknown flags are kept. A file that cannot be read counts as no flags | `/crav1-update-kit` `flags-on` and `flags-off` (1.206.0) | `/crav1-update-kit` on plan and apply, and `flags-list` |
| `docs/system/security.md` | Kept risks from a system pass | `/crav1-review-security` | `/crav1-review-security`, `/crav1-plan-from-spec`, `/crav1-tighten-plan`, `/crav1-explain-existing-system` |
| `docs/system/adr/` | Cross-cutting decisions | `/crav1-bundle-to-specs`, `/crav1-ideas-to-spec`, and `/crav1-existing-to-specs`, only for a choice that had real alternatives | Plan, explain-existing-system, security review |
| `docs/architecture/spec.md` | One architecture spec from code | `/crav1-existing-to-specs`, when missing | The lanes that extend it |
| `docs/architecture/left-out.md` | Guesses that stay left out, under `## Left out`, and `## Dismissed` lines | `/crav1-existing-to-specs` | `/crav1-existing-to-specs` on a re-read, `/crav1-read-environment` |
| `docs/environments/marks.md` | One confirmed line per resource and environment | `/crav1-read-environment` and `/crav1-map-pipeline-environments`, appending only confirmed lines; `/crav1-ado-sync` appends, once per work item home, an `Azure Boards task type (<project>): <type>` line and an `Azure Boards task done state (<project>): <state>` line | `/crav1-read-environment`, `/crav1-what-do-we-know-about-this`. Line format: [Environment marks](../environments-marks.md) |
| `docs/specs/<slug>/plan.md`, `tasks.md` readiness marks | `Reviewed:` in `plan.md`, `(after: T#)` on task lines, `Blocks:` and `Blocks: none` under spec open questions | `/crav1-review-plan`, `/crav1-tighten-plan`, `/crav1-plan-from-spec`, `/crav1-resolve-open-questions` | `/crav1-tasks-ready-to-build` |
| `docs/notes/YYYY-MM/` | One note per input with the full input and its source, by source date; generated `index.md` per month and a top `index.md` | `/crav1-add-to-spec` for every input (1.61.0); `/crav1-review-pr` for its follow-ups note and the PR note, `/crav1-merge-pr` for the PR note (1.65.0); `/crav1-retire-spec` convert to note. Indexes: `notes_index.py` only |
| `docs/sources/YYYY-MM-DD-<slug>/` | The original of an imported transcript, minutes, chat, screenshot, or diagram, or a mail written as text (`mail.md`, 1.111.0; the original mail stays outside the repo), plus a `README.md` | `/crav1-add-to-spec`, `/crav1-bundle-to-specs`, `/crav1-existing-to-specs` | Anyone checking a quote. See [Data policy](data-policy.md) |
| `docs/research/<topic>.md` | A short research note with the recommendation, trade-offs, confidence, and a link to the full study | The researcher (no slash command; see [guild routing](../guild-routing.md)). Skills only add or clear a stale mark | add, match-dump, add-to-spec, meeting, refresh-system-notes, explain-existing-system, what-do-we-know-about-this, ado-sync |
| `docs/playbooks/<topic>.md` | The shared copy of a filled playbook report. The file name comes from the subject, lowercase kebab-case. A `Docs path:` line fixes it. `Applied as:` detects a hand-edit since the last apply. The first write stays outside the project. A draft with no filled answer is not copied | `/crav1-resolve-open-questions` `apply <file>`, also at the end of a playbook walk and in step 1 of `/crav1-tighten-and-plan-ready-to-build` | `/crav1-resolve-open-questions`, `/crav1-what-do-we-know-about-this` `report-playbook-walk`, `/crav1-tighten-and-plan-ready-to-build` |
| `docs/architecture/designs/<topic>/` | A design sandbox: goal, competing designs, decisions, draft ADRs, open questions, stages, comparisons, `session.json` (open, parked or ended), and `proposal.md` / `proposal.html` (1.181.0, session and proposal 1.200.0). Each open question in `questions.md` may carry `Asked: <date>` (1.201.1). Dated proposal pages may also live under `docs/architecture/proposals/<date>/`. At go-ahead the chosen design is copied under `## Decided, not built yet` in `docs/architecture/spec.md` | `/crav1-design-architecture`, through its `scripts/design_run.py` only | `/crav1-design-architecture` only. Every other skill ignores this folder, also after the design branch is merged |
| `docs/data-model/<model>/` | Confirmed and proposed data model, questions, both comparison views, pinned sources, `history.md` for revised items (1.121.0), and immutable review snapshots | `/crav1-model-data`; `reviews/` by `/crav1-what-do-we-know-about-this` `report-data-model-full` | `/crav1-model-data`, `/crav1-what-do-we-know-about-this` |
| `docs/specs/<slug>/spec.md` | What and why, acceptance, open questions | spark, ideas, intake (through `crav1-bundle-slice-agent`), match; then tighten-spec, resolve-open-questions, add-to-spec, match-dump, add-to-spec, and review-security | Every later lane |
| `docs/specs/<slug>/ui/` | `design.md` (look, layout, tokens) and `experience.md` (screens, states, interactions, UI checks); the Markdown is the source of truth. Optional throwaway `mock/`, never a plan input. No binary file (1.211.0) | `/crav1-design-ui`, after one yes | `/crav1-plan-from-spec` (signed-off screens), `/crav1-review-plan`, `/crav1-verify-build-against-spec` |
| `docs/specs/<slug>/plan.md`, `tasks.md` | How, constraints, files, linter; ordered testable tasks | `/crav1-plan-from-spec`, `/crav1-tighten-plan`; `[x]` on a task row by implement and build-tasks | Build, verify, review |
| `docs/specs/<slug>/build-map.md` | How the slice will be built, by branch, in waves. The row branch is `(map:)`, else `(branch:)`, else the plan step, else `committed later on` (1.129.0). Since 1.133.0 the Tasks field is `T#` plus the short name (`T5 orders-api: require pipeline 6 as build validation`). A done task is `~~T# short name~~ ✓ done` with its pull request, branch, or commit. Other prose drops task ids. A mismatch note when the task text names another branch. Since 1.132.0 a ticked task stays in its wave. A wave whose every task is done is a `<details>` block; the rows stay. Rewritten every ready check, so the ids match `tasks.md`; committed with the spec | `/crav1-tasks-ready-to-build`, through `scripts/build_map.py` | The owner, `/crav1-build-tasks`, and `/crav1-tasks-ready-to-build` `build-map` |
| `docs/specs/<slug>/build-progress/<branch>.md` | Position of `/crav1-build-walk` for one work branch (1.142.0). The file name writes each `/` as `--`. It records the step, normalized hashes (`Content stamp: normalized`), `Owner:`, `Cut from:`, and the merge list. A checkbox, a `(PR n)`, and `(live yes: …)` do not change the hash. Not the source of truth | `/crav1-build-walk`, through `scripts/build_walk.py`, after a yes | `/crav1-build-walk`. `/crav1-finalize-commit` settles a stamp-only conflict. `/crav1-update-kit` leaves it alone |
| `docs/specs/<slug>/claims.md` | Shared lock for a walk in progress (1.151.0). Each `In progress: <branch>, <T#>, <user>, since <ISO time>` line is pushed after yes when `/crav1-build-walk` starts on that branch. The ready check holds those tasks as `in progress by <user> since <date>` and does not offer them in Run next. Tighten-and-plan, plan-from-spec, and tighten-plan leave those task lines unchanged. A claim older than three days (or `Claim max age: N days`) warns, and is never cleared on its own. Cleared when the branch is merged or ticked, or the user says stop and is done with this walk, or `release-claim`. A mid-walk stop before a merge does not clear the claim. Content stamps ignore these lines. This file is used instead of `build-map.md` so a ready check can rewrite the map without dropping the claim | `/crav1-build-walk`, through `scripts/claims.py`, after a yes, then pushed | `/crav1-build-walk`, `/crav1-tasks-ready-to-build`, `/crav1-tighten-and-plan-ready-to-build`, `/crav1-plan-from-spec`, `/crav1-tighten-plan` |
| `docs/specs/<slug>/verify.md` | The acceptance matrix. Since 1.136.0 it can list **Implemented, verified, tick pending**. The ready check reads it and, when it is behind `tasks.md`, prints a Waiting line. A verify-only change does not reopen the ready check. The tighten-and-plan walk and `/crav1-tasks-ready-to-build` do not write it. Verify may tick one merged row in `tasks.md` after a yes | `/crav1-verify-build-against-spec`; one row by `/crav1-fix-build-gaps` | `/crav1-open-pr`, `/crav1-review-pr`, `/crav1-tasks-ready-to-build`, `/crav1-tighten-and-plan-ready-to-build` |
| `docs/specs/<slug>/fix-log.md` | One gap from verify, the fix, and the re-proof | `/crav1-fix-build-gaps` | Verify, review |
| `docs/specs/<slug>/live-fix.md` | Legacy. New incidents go in `fix-log.md` | Nothing new | Read when present |
| `docs/specs/<slug>/diagrams.md`, `adr/`, `export/`, `notes.md` | Slice diagrams, slice decisions, export copies, idea notes | `/crav1-ideas-to-spec`; `/crav1-tighten-spec` for a named diagram or ADR; `/crav1-export-spec` and plan for `export/` | Architecture review, plan |
| `docs/specs/<slug>/explore.md` | Bugs found by exploratory testing | `/crav1-run-exploratory-test` | `/crav1-fix-bug` when you say so |
| `docs/specs/<slug>/walk-progress.md` | Which steps of the tighten-and-plan walk are done, when, and the spec, plan, and tasks version each step covered. The ready check also records a `verify.md` version and `Result: ready`, `Result: ready-partial`, or `Result: not-ready` (an older `Result: done` still reads). `ready-partial` means some tasks can start and some are held. It is covered, and it is not a `not-ready` mark. The playbook step records the `docs/playbooks/` path, not a file outside the repo. Since 1.123.0 the script stamps `Done`, a later step inside the walk does not reopen earlier steps, an optional extra the walk runs is an `- Extra:` line, and an outside change reopens only the steps it affects. Since 1.127.0 an `Acknowledged stamp:` line quiets one shared Done warning. Since 1.135.0 a spec finding records `- Jump-back:` with `Continue:`, and the same finding coming back records `- Open point:`. Since 1.138.0 `Content stamp: normalized` means a checkbox tick or a `(PR n)` on a Match `Branch:` line does not reopen a step. Since 1.139.0 a merge conflict that is only those hash lines is settled by `resolve-stamps`; `Done` and `Result` stay, and a real edit keeps the upstream hash. This file is position only | `/crav1-tighten-and-plan-ready-to-build`, after a yes | `/crav1-tighten-and-plan-ready-to-build` on resume |
| `docs/specs/<slug>/work-item.md` | Azure Boards ids, one per line | spark, ideas, and intake after an opt-in on Azure Repos; `/crav1-ado-sync` (task lines `Work item: <id> — task: T<n> <title>`) after a yes, and `/crav1-ado-sync` for an added task | Commit and pull request skills, `/crav1-ado-sync`, and `/crav1-tasks-ready-to-build` for a task's short title |
| Transfer data policy rule | The once-per-repo answers for the personal-data check | Any skill that imports a source, after a yes. See [Data policy](data-policy.md) | The same skills |
| Commit-style rule | The commit style chosen for later commits | `/crav1-finalize-commit`, and build-tasks when onward is chosen | The commit skills |

The host file names for the two rules are in [install](../install.md) and on the skill pages.

**Kit drop-in (1.131.0).** `/crav1-update-kit` replaces the installed kit on the current branch from a published release: `.cursor/skills/crav1/`, `.cursor/agents/crav1-*.md`, the `crav1-*` folders and `README.md` under `.cursor/agent-assets/`, `.cursor/rules/crav1.mdc`, and the Claude Code twins under `.claude/` (`crav1-*` skills, `crav1-docs`, `crav1-*` agents, `crav1-*` agent assets, and `CLAUDE.md`). A file already copied from `docs/specs/_template/` or `docs/system/_template/` is replaced only when it still matches the old kit apart from line endings (1.132.0). Kit files are compared the same way: CRLF and LF are not a local edit. Specs, `walk-progress.md`, `build-progress/`, `claims.md`, plans, tasks, notes, playbooks, the build map, and the rest of `docs/system/` are not part of that replace. Since 1.201.0 that allow-list is the vendor table `vendors.json` in the update-kit skill. Since 1.202.0 the kit repo holds generated copies under `vendors/codex/` and `vendors/copilot/`. Since 1.204.0 Codex is part of the replace when `.crav1/kit.json` lists it (or, when that file is missing, when its marker file is present): `.agents/skills/crav1-*`, `.agents/skills/crav1-docs/`, and `agents/openai.yaml` on command-only skills. Copilot is still not part of the replace. Since 1.206.0 `.crav1/flags.local.json` is an early-access flag file for this repo, written by `flags-on` and `flags-off`, and `.crav1/.gitignore` lists `flags.local.json`. The project's `.gitignore` is not changed. With no flag file, the replace matches 1.205.0. Since 1.205.0 the commit stages the files the release ships. A skill or agent named `crav1-2-`, a `.crav1-2/` folder, and `sot/` are not part of that replace. The project's `AGENTS.md` is not written. Since 1.208.0 a merge of two pristine installs of those copies is settled to the newer release by `kit_merge.py settle` in `/crav1-finalize-commit`, including a file the newer release adds or deletes. A copy that was edited by hand is left. Since 1.210.0 a plan's `files` object is the counts plus the changed lists (`update`, `merge`, `add`, `delete`, `clash`, `left_extra`). The unchanged paths are the `unchanged` count unless `--list-unchanged`. When `kit2` is on, kit 2.0 is installed from the newest published `v2.0.0-*` pre-release, and from the bundled tree when that lookup fails. Since 1.203.0 the installed `crav1-docs/` folder is a compact edition of these pages, generated for the kit's skills. The pages in this repo stay the human edition. `llms.txt` at the kit repo root indexes them for outside tools. A held task in the ready check includes one whose only wait is an `(after:)` on a task that is not built yet, and the reason is on that held line.

## Notes

Since 1.61.0 every `/crav1-add-to-spec` input (fact, dump, code change, meeting) becomes **one note** that holds the full input and its source. A fact's note holds the fact plus the passage around it. Each matching spec gets only its own short points, each followed by `Full source: docs/notes/YYYY-MM/<file>.md`. Notes are never absorbed; `used_by` grows as specs take points. There is no Note choice and no "never used" flag. The rule is `crav1-add-to-spec` `references/notes.md`.

Each note is `docs/notes/YYYY-MM/YYYY-MM-DD-<slug>.md`. The date and the month folder are the **source date** (meeting date, mail sent date, commit date). The note also records `imported`. A source with no date is filed under the import date with `source_date: none`, and the run says so. The shape is `docs/notes/_template/note.md`:

```text
---
title: Title
kind: fact | dump | code change | meeting | email | chat | review-pr | pull request | converted spec
source: <mail subject, sender, sent date | meeting date and title | file path | commit sha | PR <n> <repo URL path>>
source_date: YYYY-MM-DD
imported: YYYY-MM-DD
source_folder: docs/sources/YYYY-MM-DD-slug/
commits: []   # code change only (1.64.0)
pr_note:      # code change or review-pr from a pull request (1.65.0)
used_by: []
waiting_for: []
later_for: []   # saved for later on a spec, or general (1.195.0); written only when used
---
# Title

Source date: YYYY-MM-DD. Imported: YYYY-MM-DD.

<the full input, verbatim>
```

**Generated indexes.** `docs/notes/index.md` (one row per month) and `docs/notes/YYYY-MM/index.md` (title, date, kind, source, used by, waiting for) are built from the front matter by `notes_index.py` in the `crav1-add-to-spec` skill folder (`scripts/notes_index.py`). `--check` fails when an index is stale, so a product repo can run it in CI. No skill edits an index by hand. Lookups for a spec follow its `Full source:` links; matching new input and the duplicate check read the indexes.

**Duplicate check.** The same source again (the same mail, meeting date and title, file, or commit) is not written twice: the run says `already imported on <date> as <note>` and offers reuse (for specs that took nothing yet) or skip. The same point from a different source adds the new note as a second source on the existing spec line. A disagreement is written as a `**Conflict:**` line for the user to decide, never an overwrite; `/crav1-resolve-open-questions` settles it (1.111.0). Since 1.64.0 a code change is also matched commit by commit: the note's `commits:` list (or its `source` expanded with git) and `git patch-id` for the same change under another SHA. Commits already imported are left out, and a fully imported change takes the reuse-or-skip path.

**Parked specs.** A parked spec gets nothing written; its slug goes in the note's `waiting_for` until `/crav1-retire-spec` un-parks it. `waiting_for` holds parked slugs only.

**Saved for later (1.195.0).** A meeting item saved for later adds a spec slug, or `general` for team-workflow information, to the note's `later_for`. Nothing is written into the spec. `/crav1-help`, `/crav1-tighten-spec`, `/crav1-show-or-ask-open-questions`, and `/crav1-retire-spec` list these notes as saved for later, never as waiting; `notes_index.py later --slug <slug>` lists them.

**Older notes.** Notes from before 1.61.0 (flat in `docs/notes/`, no front matter, maybe `Absorbed by`) are still read; `Absorbed by` counts as used by. To move them, run `notes_index.py migrate-dry-run` first by hand (prints planned moves, source fills, and link rewrites; writes nothing), then the one-time move, `notes_index.py migrate` (1.62.0). It files notes by source date, fills `source` and `source_folder` from each note's `Source:` lines and list items (1.63.0: `source_folder` is the first `docs/sources/` path, `source` that line; empty when there is none, never guessed; `/crav1-add-to-spec` uses these for its already-imported check), rebases every relative link inside a moved note (folders, any file type, anchors) and rewrites every markdown link to a moved note anywhere in the repo, anchors kept, with correct relative paths and lists each changed file, and rebuilds the indexes. Re-running is safe. Old spec lines keep their source lines; nothing is backfilled. `/crav1-bundle-to-specs`, `/crav1-ideas-to-spec`, `/crav1-spark-to-spec`, `/crav1-tighten-spec`, and `/crav1-existing-to-specs` add their slug to `used_by` when they quote a note; `/crav1-ado-sync`, `/crav1-help`, and `/crav1-show-or-ask-open-questions` read the month folders and the generated indexes.

### PR note (1.65.0)

One note per pull request holds its title and description: `docs/notes/YYYY-MM/YYYY-MM-DD-pr-<repo>-<n>.md`, filed by the pull request's created date, `kind: pull request`, keyed by `source: PR <n> <repo URL path>` (host, repo and number), so it is never written twice. The body names the URL, the author, base ← head and the state, then `## Description as of <date>` and the description after the personal-data and secrets check; images get the four options. When a later read finds a changed description, a new dated section is appended; earlier text is never removed. `/crav1-review-pr` writes or reuses it on every review, `/crav1-merge-pr` after a merge, and `/crav1-add-to-spec` for a code change from a pull request (or a branch with exactly one pull request on a signed-in host). `/crav1-open-pr` does not. A code-change note from that pull request carries `pr_note:` with its path. From 1.97.0 the PR note also holds the shared `## PR record` and the review history (below), and `/crav1-pr-status` writes it too.

### PR record (1.97.0)

The PR note's `## PR record` section, right after the header lines, is the one shared record of a pull request. `/crav1-pr-status`, `/crav1-review-pr`, `/crav1-add-to-spec` and `/crav1-merge-pr` read and write it. One line per item, kinds in this order: `- Order:` (a pull request it depends on, or that depends on it), `- Point:` (one point with its status: `done <sha>`, `agreed`, `declined`, `answered` (1.199.0: answered and accepted, no code change), `open`, `waiting on <name>`, `needs <name>`, `follow-up` or `migrated`), `- Read:` (what one person's last pr-status run saw; `Read: sweep` is the sweep watermark, not a person, 1.124.0), `- Ready:` (yes, no or merged, and why), `- Reviewed:` (the full SHA `/crav1-review-pr` reviewed, and what that run covered, 1.214.0) and `- State:` (the host state). Lines are merge-safe: each sits in sorted place, a skill replaces only its own line where it is, and a Point is never deleted. After the record comes the dated history, each section word for word and never rewritten: `## Description as of`, `## PR updates as of`, `## Comment as drafted`, `## Comment as posted` (with a source line), `## Replies as drafted (not posted)`, `## Fix record, <date>` (one `- Fix:` line per thread `/crav1-review-pr fix` handled, 1.216.0), whose heading `ado_threads.py reply --pr <n> --thread <id> --file <draft file> --note <PR note>` marks `thread <id> posted <date>` once that reply is posted (1.199.0). Review follow-ups are `follow-up` Points; `/crav1-ado-sync` reads them as open items. `/crav1-merge-pr` reads the `Ready` line. The full format, with made-up examples, is the add-to-spec reference `pr-record.md`. See [From a pull request's threads](../from-pr-status.md).

**Before 1.97.0** `/crav1-review-pr` kept follow-ups, `Asked on the PR:` questions, `(done in <sha>)` and `(Not in the posted comment, <date>; still open.)` marks and the comment history in a separate `docs/notes/YYYY-MM/review-pr-[<repo>-]<n>-follow-ups.md` (`kind: review-pr`). Such a note is still read, as `migrated` Points. `/crav1-add-to-spec migrate-formats` moves it into its PR note, keeping every line: one Point per bullet, the dated sections into the history by date, the intro and bullets under `## Review follow-ups, moved <date>`, then it deletes the old file and rewrites links to it. See [From a pull request review](../from-review-pr.md#comment-as-posted-1670).

## Sources

Each imported source is one folder, `docs/sources/YYYY-MM-DD-<slug>/`. The date is the date of the source. When the date is unknown, the folder is `docs/sources/undated-<slug>/`. The slug is short, lowercase, with hyphens, and never a person's name. The folder holds the original files and a `README.md`. A pasted mail, transcript, or chat with no file is still a source and is written as a text file. The full convention is the add-to-spec reference [sources.md](../../.cursor/skills/crav1/crav1-add-to-spec/references/sources.md). The personal-data part is summarized in [Data policy](data-policy.md).

A quote in a spec from an imported source carries `Source: docs/sources/YYYY-MM-DD-<slug>/`. Under `## Trace`, each pass adds one line: `Trace: docs/sources/YYYY-MM-DD-<slug>/ — <what this pass marked new, already there, and inferred>.`

## Research and stale marks

When a kept quote changes what a research note says, the skill asks before it marks the note stale. On yes, it adds one blockquote below the note's title and owner line:

```text
> Stale since <date>: <one line on what changed>. Source: docs/sources/YYYY-MM-DD-<slug>/
```

On each spec the quote was written into, or that links to that note, it adds under `## Research findings`:

```text
Stale since <date>: <one line>. See <note path>.
Point: <short label>. <the research line or the question, quoted>.
```

There is one `Point:` line per hit. When the note is updated, `/crav1-refresh-system-notes` or `/crav1-add-to-spec` checks each point and clears, narrows, or routes it. `/crav1-explain-existing-system`, `/crav1-what-do-we-know-about-this`, and `/crav1-ado-sync` show a stale note as stale and do not clear it. The full rules are in [research-stale.md](../../.cursor/skills/crav1/crav1-add-to-spec/references/research-stale.md).

## Open question marks

Under each item in a spec's `## Open questions`, the kit can add four kinds of lines:

```text
- <question>
  - Pending: drafted <date> for <who>, <channel>. Not marked as sent yet. Question <n> of that draft.
  - Asked: <date>, <channel> to <who>. Question <n>. Date from <the user's yes | email <date> | meeting <date> | chat <date>>.
  - Answered: <date>, <who>, <kind>: "<quote>" Source: docs/sources/YYYY-MM-DD-<slug>/
  - Blocks: T2, T4
```

The ready check also reads three lines it does not write (1.209.0). `Q:` or `question:` is the question a held task quotes. `Ask:` or `owner:` is who has the answer; `owner` wins when both are present. `Statement:` or `Answer:` is a reply or a note, and it is not the question. When none of `owner`, `Ask`, "Waiting for", Pending, or Asked names anyone, a claim on the task names the runner. With neither an owner nor a runner, the line says nobody is named.

`Blocks:` names the tasks that wait on a kept-open question, or `Blocks: none` when the question blocks no current task. A short reason may follow in parentheses: `Blocks: none (later phase)`. `/crav1-resolve-open-questions` writes a task list after a keep-open pick of tasks, and writes `Blocks: none` when the pick is None. The whole slice writes `Blocks: whole slice`. `/crav1-plan-from-spec` writes `Blocks: T#` for a question that blocks some current tasks, and `Blocks: none` for a leftover that blocks none. The risk line for `Blocks: T2, T4` is `kept open; blocks T2, T4 until resolved.` Only a question with no `Blocks:` line keeps "do not implement until resolved" (1.126.0). Since 1.137.0, a kept-open question with no `Blocks:` line holds the `T#` ids named in its text for [`/crav1-tasks-ready-to-build`](../from-tasks-ready-to-build.md), and holds the whole slice only when no task is named and resolve-open-questions has never been recorded. Any `Blocks:` line wins over a plan Risk that says do not implement until resolved. A risk matches on the question's first sentence, a `(question: <first words>)` tag, or the same Blocks tasks named in the risk. A risk that matches no question still blocks the slice. Older specs with no line behave as before. Since 1.132.0 a task that waits on a held task is held too (`held, waits on T3`), and the ready check result is `ready`, `ready-partial`, or `not-ready`. Since 1.133.0 the ready check groups those ready and held tasks by build-map branch and names each as `T#` plus its short name. The walk record is unchanged. See [Readiness marks](#readiness-marks).

`/crav1-show-or-ask-open-questions` writes `Pending:` or `Asked:` after you say whether the draft was sent. `/crav1-add-to-spec` write `Answered:` when a kept quote clearly answers that question. `/crav1-resolve-open-questions` then walks the question with you. The full format is in [open-questions.md](../../.cursor/skills/crav1/crav1-add-to-spec/references/open-questions.md).

## Approval needed

`## Approval needed` sits beside `## Open questions`. An item is a gate, not a question to fold into the spec. Resolve does not walk it and does not remove it.

```text
- The partner approves applying the CI build policy.
  - Person: the partner
  - Holds: T4
  - Approved: the partner, 2026-10-02, https://github.com/example/widgets/pull/12#discussion_r9, "Yes, apply the policy." (accepted by Alex 2026-11-12)
```

A UI screen item from `/crav1-design-ui` (1.211.0) has `Holds: none (...)` and a `Screen:` mark of per-screen hashes; the plan waits for its yes. A material change appends `Cleared:`, and an `Approved:` line above it no longer counts. Example: [Design the UI](../from-design-ui.md#what-gets-written).

`Person:` is who gives the yes. `Holds:` is the tasks that wait. A matching `Approved:` line clears the hold and stays. The source date is the quote's date. The date in parentheses is the day it was accepted. `/crav1-show-or-ask-open-questions` may write `Asked:` or `Pending:` under the item and never sends the draft. An edit confined to this section does not reopen a tighten-and-plan step. The ready check reads the live section.

## Readiness marks

[`/crav1-tasks-ready-to-build`](../from-tasks-ready-to-build.md) reads these marks and does not write them. It rewrites `build-map.md` every run (1.128.0). Since 1.150.0 the tighten-and-plan ready check prints a `Run next:` block first. Each command is a complete invocation for a new session, and each held line is in that same reply. A reopened tasks-ready-to-build step is not a blocker. Since 1.151.0 the ready check, the tighten-and-plan walk, and `/crav1-build-walk` fetch the specs repo first; a copy that is behind origin stops and Run next is `git pull --no-rebase`. A claimed task is held `in progress by <user> since <date>` and is not offered in Run next.

<!-- crav1-readiness:start -->
<!-- Generated from docs/reference/marks.yaml by scripts/gen-marks.py. Do not edit by hand. -->

| Mark | Where | Written by | Meaning |
| --- | --- | --- | --- |
| `Blocks: T<n>[, T<n>]` | `docs/specs/<slug>/spec.md` (indented under a kept-open question) | `/crav1-resolve-open-questions`, `/crav1-plan-from-spec` | The question blocks only those tasks. This line wins over a plan Risk that says do not implement until resolved. |
| `Blocks: none [(<reason>)]` | `docs/specs/<slug>/spec.md` (indented under a kept-open question) | `/crav1-resolve-open-questions`, `/crav1-plan-from-spec`, `/crav1-tighten-and-plan-ready-to-build` | The question blocks no current task. A short reason in parentheses is optional. Since 1.137.0 a missing Blocks line holds T# ids named in the question text, and holds the whole slice only when no task is named and resolve-open-questions has never been recorded. |
| `Blocks: whole slice` | `docs/specs/<slug>/spec.md` (indented under a kept-open question) | `/crav1-resolve-open-questions` | The question holds every unfinished task. The ready check says Holds the whole slice. This stays after resolve-open-questions is recorded and through an open-questions edit. A missing Blocks line does not mean this. |
| `Person: <who>` | `docs/specs/<slug>/spec.md` (indented under an Approval needed item) | `/crav1-plan-from-spec`, `/crav1-build-tasks`, `/crav1-design-ui` | The person whose yes the item waits on. |
| `Holds: T<n>[, T<n>] \| none (<reason>)` | `docs/specs/<slug>/spec.md` (indented under an Approval needed item) | `/crav1-plan-from-spec`, `/crav1-build-tasks`, `/crav1-design-ui` | The tasks that wait until a matching Approved line is recorded. Other tasks can still start. A UI screen item holds `none (...)`; the plan waits for it. |
| `Approved: <person>, <source date>, <source>, "<quote>" (accepted by <recorder> <date>)` | `docs/specs/<slug>/spec.md` (indented under an Approval needed item) | `/crav1-record-approval` | A lasting record of a named person's yes. The source date is the quote's date. The last date is when it was accepted. Resolve and every other skill leave the line in place. This is not the data-model stage line. |
| `Reviewed: <date>, P# open: <n>` | `docs/specs/<slug>/plan.md` (under the # Plan title) | `/crav1-review-plan`, `/crav1-tighten-plan` | The plan was reviewed, and how many reviewer findings are still open. |
| `(after: T<n>[, T<n>][, PR <n>])` | `docs/specs/<slug>/tasks.md` (end of a task line) | `/crav1-plan-from-spec`, `/crav1-tighten-plan` | The task needs those tasks done first, or waits until that pull request is merged. A same-branch task pushed and verified counts as done (1.212.0). |
| `(step: <n>)` | `docs/specs/<slug>/tasks.md` (end of a task line) | `/crav1-plan-from-spec` | The task belongs to this numbered Approach step on the build map. When absent, a task id written in the step is the link. This mark wins when both are present. |
| `(map: [<repo> ]<branch>)` | `docs/specs/<slug>/tasks.md` (end of a task line) | `/crav1-plan-from-spec`, `/crav1-create-feature-branch`, `/crav1-tasks-ready-to-build`, `/crav1-tighten-plan` | The task is built on this branch instead of its plan step's branch. Tasks that name the same branch share it. When absent, a branch named on the task line is the row, else the plan step (1.140.0). Since 1.129.0 the build prompt writes this mark, and does not commit it, when the picked branch is not the offered branch. Since 1.161.0 a confirmed `fix-loop` (ready check) or `fix-loop` plan issue (tighten-plan) writes or replaces it, uncommitted, to break a loop between branches, keeping a repo word. |
| `In progress: <branch>, <T#>, <user>, since <ISO time>` | `docs/specs/<slug>/claims.md` | `/crav1-build-walk` | A build walk is in progress on that branch and those tasks. A whole-branch run (1.155.0) names every open task on the branch on one line. The ready check holds them and does not offer them in Run next. The claim is never cleared on its own. |
<!-- crav1-readiness:end -->

Since 1.212.0 a done `open-pr`, `comment`, `merge-base` or `wait-merge` step in `build-progress/<branch>.md` marks the tasks before it pushed.

When a mark is missing, the reader falls back and labels the reason **inferred**:

- No `Reviewed:` line: the task can still be ready, with a warning to run `/crav1-review-plan`.
- No `(after: …)`: the task just before it blocks it while unticked (1.103.0; before, every earlier unticked task did).
- A kept-open question with no `Blocks:` line holds the `T#` ids named in its text, and holds the whole slice only when no task is named and resolve-open-questions has never been recorded (1.137.0). `Blocks: none` blocks no task. A plan Risk that says do not implement until resolved blocks the whole slice when it matches no question, or matches a question with no `Blocks:` line. It matches on the question's first sentence, a `(question: <first words>)` tag, or the same Blocks tasks named in the risk (1.126.0). A `Blocks:` line wins.

A ticked task is Done only when `verify.md` lists it as verified. Otherwise it shows as Needs verify. Since 1.136.0 a ticked task that `verify.md` still lists as not implemented, a `Next:` line that names a ticked task, or a merged task that is still `Not implemented`, is not Needs verify. The ready check flags `verify.md` as behind and prints `Waiting: /crav1-verify-build-against-spec <slug> - verify.md is behind tasks.md (T2)`. It does not print a `Next:` line from `verify.md` that names a ticked task. A merged task whose status is `Implemented, verified, tick pending` is not behind. The open checkbox is a Gap. Since 1.169.0 an older `Next:` line is stale only for a ticked task whose own row says Not implemented, claimed done or unverified, or has no row. A Verified or Failed row means verify is current, and verify no longer writes a `Next:` line. A verify-only change does not reopen the ready check and does not force `not-ready`. The walk and the ready check do not write `verify.md`. Only the walk's record or `clear --yes` restamps `walk-progress.md`.

## One spec, several branches (1.64.0)

A spec's work can sit on several branches, and in several repos. The rules are in `crav1-add-to-spec` `references/branches.md`; the marks are in the tables below.

- **Where branches are named:** the `Synced at` slice lines (one per repo and branch, 1.84.0), the Match `Branch:` lines (one per branch, 1.86.0), and a task's `(branch: …)` part. Together, minus base branches and `(dropped)` entries, these are the spec's **work branches**.
- **Base branch:** the repo's `Merges into` cell in `docs/system/repos.md`, else the default branch. A branch diff starts at the **fork point** (where the branch split off), so a branch cut from `develop` in a repo whose default is `main` shows only its own commits, even before the `Merges into` cell is filled (1.64.1).
- **Same change after a rebase:** commits are matched by `git patch-id`; when an imported commit is gone from disk after a force push, the note's commit line (`<short sha> <author date> <subject>`) is matched instead (1.64.1).
- **Done across branches:** every work branch merged into its base (contained, the same change, or a merged PR on GitHub or Azure DevOps). A deleted branch whose work is in the base counts as merged. Report only: no skill writes `Status:` because of it.
- **Other repos:** code is read from the sibling checkout `../<repo>`, read-only. Refs on disk only; nothing fetches.

```text
docs/system/repos.md      | orders-api | … | develop | … |
                          ## Synced at
                          - orders-api develop@00344be, 2026-10-15
docs/specs/orders/spec.md   Synced at: orders-api develop@00344be, 2026-10-15
                            Synced at: orders-api feat/orders-retry@155b5c4, 2026-10-19
                            - Branch: feat/orders-retry
                            - Branch: feature/orders-openapi
docs/specs/orders/tasks.md  - [ ] T3: … (verify: unit — …) (spec: …) (after: T1) (branch: feat/orders-retry)
docs/notes/2026-10/…md      commits: [155b5c4, 2c0e1a9]
```

## Merge-safe formats (1.84.0)

Two people run the kit on their own machines and merge. These formats keep their additions on different lines, so git merges them cleanly most of the time; `/crav1-finalize-commit` resolves the rest by rule. The full rules are in `crav1-add-to-spec` `references/merge-safe.md`.

- **`Synced at`:** one line per repo and branch. In `spec.md`: `Synced at: <repo> <branch>@<short sha>, <date>`. In `docs/system/repos.md`: a `## Synced at` section after the table, `- <repo> <branch>@<short sha>, <date>`; the table has no `Synced at` column. A read replaces only its own line.
- **Match `Branch:` (1.86.0):** one line per branch, `- Branch: [<repo> ]<branch>` plus its markers; never `; `-joined.
- **Open questions:** `- ` bullets found by their words. `Q#` is shown, never written.
- **Sorted place:** a new `Synced at` or Match `Branch:` line (by repo, then branch), open question (by its words), `**New:**` line (by date, then text) or glossary row (by term) goes before the first existing one that sorts after it. Existing lines are never reordered. Appending always hits the same spot, the end, so two people's additions collide there; sorted places almost never coincide.
- **Migration:** a project made before 1.84.0 runs `/crav1-add-to-spec migrate-formats` once after updating, and again after 1.86.0 to split `; `-joined `Branch:` lists. It rewrites every `spec.md` and `repos.md` at once, keeps every line, checks nothing was lost before it writes, and a second run changes nothing.

## Work item homes

Each implementation repo has its own work item home: the Azure DevOps (ADO) project its work items go to. The home is the `Work items go to` cell for that repo in `docs/system/repos.md`:

```text
ADO: <org>/<project>
```

- The specs repo itself never has a home. Its cell stays empty.
- Skills that write `repos.md` add the column when it is missing and leave new cells empty. The first Azure Boards skill that needs a home asks once per repo, with the repo's own ADO project marked as the suggestion, and writes the cell after the answer. A later run reads the cell and does not ask again. To change a home, edit the row.
- A task goes to the home of the repo it touches. A Feature goes to the homes of its spec's repos: one Feature per home, each holding only its own repos' tasks. Features in the same org are linked as related. Features in different orgs mention each other in the description.
- `Jira: <project>` is reserved for later. Nothing reads or sends to Jira yet, so a repo with a `Jira:` cell is treated as having no home.

## Work item file

`docs/specs/<slug>/work-item.md` is optional and only for Azure Boards linking. One id per line, optionally with the milestone or slice it belongs to:

```text
Work item: 52 (ADO: contoso/orders)
Work item: 81 — October billing (ADO: contoso/orders)
```

Each id line ends with its [work item home](#work-item-homes), `(ADO: <org>/<project>)`. An older line without the tag is read as the org and project in `docs/environments/marks.md`, and the next skill that writes the file adds the tag. One spec may record one Feature per home, and a Feature line and its task lines share a home.

The commit and pull request skills turn the id into a mention from the git remote: `#52` on Azure Repos, `AB#52` on GitHub. Any other host adds no mention. Leave the ids out of `tasks.md`. Task lines (`Work item: <id> — task: T<n> <title>`) record the child work items of the Feature. The mention keeps the Feature id; a commit that clearly implements one recorded task adds that task's id too, and the commit skills ask when it is unclear. A task id is never the only mention. Nothing blocks when the file is missing. The template comment is [`docs/specs/_template/work-item.md`](../specs/_template/work-item.md).

## All marks

Every mark and line format the kit writes inside product files, generated from [marks.yaml](../reference/marks.yaml). The sections above explain the open question, research, and readiness marks in more detail.

<!-- crav1-marks:start -->
<!-- Generated from docs/reference/marks.yaml by scripts/gen-marks.py. Do not edit by hand. -->

### `spec.md` lines

| Mark | Format | Where | Written by | Read by | Since |
| --- | --- | --- | --- | --- | --- |
| Parked | `Parked: <YYYY-MM-DD>, <reason>` | `docs/specs/<slug>/spec.md` (first line) | `/crav1-retire-spec` | `/crav1-add-to-spec`, `/crav1-ado-sync`, `/crav1-build-features`, `/crav1-build-tasks`, `/crav1-help`, `/crav1-plan-from-spec`, `/crav1-show-or-ask-open-questions` | 1.60.0 |
| UI: none | `UI: none (<reason>)` | `docs/specs/<slug>/spec.md` (under the title) | `/crav1-design-ui` | `/crav1-plan-from-spec`, `/crav1-tighten-and-plan-ready-to-build` | 1.211.0 |
| Moved pointer | `Moved: <retired \| merged \| converted> <YYYY-MM-DD>, see <new path>. Reason: <reason>` | `docs/specs/<slug>/spec.md` (the old path, whole file) | `/crav1-retire-spec` | `/crav1-add-to-spec`, `/crav1-ado-sync`, `/crav1-build-features`, `/crav1-build-tasks`, `/crav1-help`, `/crav1-plan-from-spec`, `/crav1-show-or-ask-open-questions` | 1.60.0 |
| Retired | `Retired: <YYYY-MM-DD>, <reason>` | `docs/specs/retired/<slug>/spec.md` (first line) | `/crav1-retire-spec` | — | 1.60.0 |
| Merged | `Merged: <YYYY-MM-DD> into <target slug>, <reason>` | `docs/specs/retired/<slug>/spec.md` (first line) | `/crav1-retire-spec` | — | 1.60.0 |
| Synced at (slice line) | `Synced at: <repo> <branch>@<short sha>, <date>[ (dropped)]` | `docs/specs/<slug>/spec.md` (after the title, before the first heading) | `/crav1-add-to-spec`, `/crav1-bundle-to-specs`, `crav1-bundle-slice-agent`, `/crav1-spark-to-spec`, `/crav1-ideas-to-spec`, `/crav1-refresh-system-notes`, `/crav1-finalize-commit`, `/crav1-merge-pr` | `/crav1-plan-from-spec`, `/crav1-tighten-spec`, `/crav1-help`, `/crav1-verify-build-against-spec`, `/crav1-tasks-ready-to-build`, `/crav1-open-pr`, `/crav1-merge-pr`, `/crav1-review-pr`, `/crav1-update-specs-from-changes-and-prs` | 1.29.0 |
| Match status | `- Status: <done \| partial \| not in the code>` | `docs/specs/<slug>/spec.md` (under ## Match) | `/crav1-existing-to-specs`, `/crav1-add-to-spec` | `/crav1-plan-from-spec`, `/crav1-tighten-spec`, `/crav1-explain-existing-system` | 1.0.0 |
| Branch | `[- ]Branch: [<repo> ]<branch>[ (into <branch>)\| (spec branch)][ (PR <n>)]` | `docs/specs/<slug>/spec.md` (under ## Match, or after the title) | `/crav1-tighten-spec`, `/crav1-add-to-spec`, `/crav1-open-pr`, `/crav1-finalize-commit`, `/crav1-merge-pr` | `/crav1-tighten-spec`, `/crav1-plan-from-spec`, `/crav1-open-pr`, `/crav1-help`, `/crav1-verify-build-against-spec`, `/crav1-tasks-ready-to-build`, `/crav1-merge-pr`, `/crav1-review-pr` | 1.32.0 |
| (spec branch) | `[<repo> ]<branch> (spec branch)` | `docs/specs/<slug>/spec.md` (end of a Match Branch: line) | `/crav1-add-to-spec`, `/crav1-tighten-spec`, `/crav1-open-pr` | `/crav1-create-feature-branch`, `/crav1-plan-from-spec`, `/crav1-help` | 1.68.0 |
| (into …) | `[<repo> ]<branch> (into <branch>)` | `docs/specs/<slug>/spec.md` (end of a Match Branch: line) | `/crav1-add-to-spec`, `/crav1-tighten-spec`, `/crav1-open-pr`, `/crav1-create-feature-branch`, `/crav1-build-tasks` | `/crav1-open-pr`, `/crav1-help`, `/crav1-verify-build-against-spec`, `/crav1-tasks-ready-to-build`, `/crav1-merge-pr` | 1.68.0 |
| (dropped) | `<branch>@<short sha>, <date> (dropped)` | `docs/specs/<slug>/spec.md` (end of a Synced at line) | `/crav1-tighten-spec` | `/crav1-help`, `/crav1-verify-build-against-spec`, `/crav1-tasks-ready-to-build`, `/crav1-plan-from-spec` | 1.64.0 |
| New | `**New:** "<quote>"` | `docs/specs/<slug>/spec.md` | `/crav1-add-to-spec` | — | 1.0.0 |
| Inferred | `**Inferred:** <connection the source does not state>` | `docs/specs/<slug>/spec.md` | `/crav1-add-to-spec` | — | 1.0.0 |
| Full source | `Full source: docs/notes/YYYY-MM/<file>.md[; <second note>]` | `docs/specs/<slug>/spec.md` (after a point) | `/crav1-add-to-spec`, `/crav1-bundle-to-specs`, `/crav1-ideas-to-spec`, `/crav1-spark-to-spec`, `/crav1-tighten-spec`, `/crav1-existing-to-specs` | `/crav1-add-to-spec` | 1.60.0 |
| Conflict | `**Conflict:** "<new words>" (Full source: <note>) vs the line above` | `docs/specs/<slug>/spec.md` (under the point it disagrees with) | `/crav1-add-to-spec`, `/crav1-finalize-commit` | `/crav1-resolve-open-questions` | 1.61.0 |
| Superseded line | `Superseded <YYYY-MM-DD> by <decision>.` | `docs/specs/<slug>/spec.md` (on a note under a settled constraint or question) | `/crav1-resolve-open-questions`, `/crav1-add-to-spec` | `/crav1-resolve-open-questions` | 1.207.0 |
| Source | `Source: docs/sources/YYYY-MM-DD-<slug>/` | `docs/specs/<slug>/spec.md` (after a quote) | `/crav1-add-to-spec` | — | 1.37.0 |
| Trace | `[- ]Trace: <source> — <what this pass marked new, already there, and inferred>` | `docs/specs/<slug>/spec.md` (under ## Trace) | `/crav1-add-to-spec`, `/crav1-bundle-to-specs`, `/crav1-existing-to-specs`, `/crav1-finalize-commit`, `/crav1-merge-pr` | — | 1.30.0 |
| Approval gate note | `- Trace: approval gate, <merge \| verify \| ready \| walk> — Approval <implied \| skipped>: <reason> (T<n>[, PR <n>])[, by <who>], <YYYY-MM-DD>.` | `docs/specs/<slug>/spec.md` (under ## Trace) | `/crav1-merge-pr`, `/crav1-tasks-ready-to-build`, `/crav1-build-walk`, `/crav1-verify-build-against-spec` | `/crav1-record-approval`, `/crav1-merge-pr`, `/crav1-tasks-ready-to-build` | 1.219.0 |
| Seen in | `Seen in <host> <environment>.` | `docs/specs/<slug>/spec.md`; `docs/architecture/spec.md`; `docs/system/*.md` | `/crav1-add-to-spec`, `/crav1-existing-to-specs`, `/crav1-refresh-system-notes` | `/crav1-read-environment` | 1.13.0 |
| Playbook link | `Playbook: docs/playbooks/<topic>.md` | `docs/specs/<slug>/spec.md` (after the title) | `/crav1-resolve-open-questions` | `/crav1-resolve-open-questions`, `/crav1-what-do-we-know-about-this`, `/crav1-tighten-and-plan-ready-to-build` | 1.120.0 |

### Open question marks

| Mark | Format | Where | Written by | Read by | Since |
| --- | --- | --- | --- | --- | --- |
| Pending | `  - Pending: drafted <date> for <who>, <channel>. Not marked as sent yet. Question <n> of that draft.` | `docs/specs/<slug>/spec.md` (indented under an open question) | `/crav1-show-or-ask-open-questions` | `/crav1-resolve-open-questions`, `/crav1-show-or-ask-open-questions` | 1.40.0 |
| Asked | `  - Asked: <date>, <channel> to <who>. Question <n>. Date from <the user's yes \| email <date> \| meeting <date> \| chat <date>>.` | `docs/specs/<slug>/spec.md` (indented under an open question) | `/crav1-show-or-ask-open-questions` | `/crav1-resolve-open-questions`, `/crav1-show-or-ask-open-questions` | 1.40.0 |
| Answered | `  - Answered: <date>, <who>, <kind>: "<quote>" Source: docs/sources/YYYY-MM-DD-<slug>/` | `docs/specs/<slug>/spec.md` (indented under an open question) | `/crav1-add-to-spec` | `/crav1-resolve-open-questions`, `/crav1-show-or-ask-open-questions` | 1.40.0 |
| Blocks | `  - Blocks: T<n>[, T<n>]` | `docs/specs/<slug>/spec.md` (indented under a kept-open question) | `/crav1-resolve-open-questions`, `/crav1-plan-from-spec` | `/crav1-tasks-ready-to-build` | 1.54.0 |
| Blocks none | `  - Blocks: none [(<reason>)]` | `docs/specs/<slug>/spec.md` (indented under a kept-open question) | `/crav1-resolve-open-questions`, `/crav1-plan-from-spec`, `/crav1-tighten-and-plan-ready-to-build` | `/crav1-tasks-ready-to-build` | 1.125.0 |
| Blocks whole slice | `  - Blocks: whole slice` | `docs/specs/<slug>/spec.md` (indented under a kept-open question) | `/crav1-resolve-open-questions` | `/crav1-tasks-ready-to-build` | 1.137.0 |

### Approval needed

| Mark | Format | Where | Written by | Read by | Since |
| --- | --- | --- | --- | --- | --- |
| Person | `  - Person: <who>` | `docs/specs/<slug>/spec.md` (indented under an Approval needed item) | `/crav1-plan-from-spec`, `/crav1-build-tasks`, `/crav1-design-ui` | `/crav1-tasks-ready-to-build`, `/crav1-record-approval`, `/crav1-show-or-ask-open-questions` | 1.141.0 |
| Holds | `  - Holds: T<n>[, T<n>] \| none (<reason>)` | `docs/specs/<slug>/spec.md` (indented under an Approval needed item) | `/crav1-plan-from-spec`, `/crav1-build-tasks`, `/crav1-design-ui` | `/crav1-tasks-ready-to-build`, `/crav1-build-tasks`, `/crav1-record-approval` | 1.141.0 |
| Approved (person's yes) | `  - Approved: <person>, <source date>, <source>, "<quote>" (accepted by <recorder> <date>)` | `docs/specs/<slug>/spec.md` (indented under an Approval needed item) | `/crav1-record-approval` | `/crav1-tasks-ready-to-build`, `/crav1-build-tasks`, `/crav1-resolve-open-questions`, `/crav1-show-or-ask-open-questions` | 1.141.0 |
| Screen (UI sign-off) | `  - Screen: S<n>, version <12 hex>, shape name=<6 hex> path=<6 hex> layout=<6 hex> states=<6 hex> interactions=<6 hex> checks=<6 hex> other=<6 hex>` | `docs/specs/<slug>/spec.md` (indented under a UI screen's Approval needed item) | `/crav1-design-ui` | `/crav1-plan-from-spec`, `/crav1-tighten-and-plan-ready-to-build` | 1.211.0 |
| Cleared (UI material change) | `  - Cleared: <YYYY-MM-DD>, material change: <why>` | `docs/specs/<slug>/spec.md` (indented under a UI screen's Approval needed item) | `/crav1-design-ui` | `/crav1-record-approval`, `/crav1-plan-from-spec` | 1.211.0 |

### Research and stale marks

| Mark | Format | Where | Written by | Read by | Since |
| --- | --- | --- | --- | --- | --- |
| Stale (note) | `> Stale since <date>: <one line on what changed>. Source: docs/sources/YYYY-MM-DD-<slug>/` | `docs/research/<topic>.md` (below the title and owner line) | `/crav1-add-to-spec` | `/crav1-what-do-we-know-about-this`, `/crav1-ado-sync`, `/crav1-plan-from-spec` | 1.37.0 |
| Stale (spec finding) | `Stale since <date>: <one line>. See <note path>.` | `docs/specs/<slug>/spec.md` (under ## Research findings) | `/crav1-add-to-spec` | `/crav1-what-do-we-know-about-this`, `/crav1-plan-from-spec` | 1.37.0 |
| Stale, narrowed | `[> ]Stale since <date>, N of M points open: <points>.[ See <note path>.]` | `docs/research/<topic>.md`; `docs/specs/<slug>/spec.md` (under ## Research findings) | `/crav1-add-to-spec`, `/crav1-refresh-system-notes` | `/crav1-what-do-we-know-about-this` | 1.38.0 |
| Point | `Point: <short label>. <the research line or the question, quoted>.` | `docs/specs/<slug>/spec.md` (under a Stale since line) | `/crav1-add-to-spec` | `/crav1-refresh-system-notes` | 1.38.0 |
| Cleared | `Cleared <date>: updated note <path or commit>.` | `docs/specs/<slug>/spec.md` (under ## Research findings) | `/crav1-add-to-spec`, `/crav1-refresh-system-notes` | — | 1.37.0 |
| Resolved | `Resolved <date>: <point>. Updated note <path or commit>. <how>.` | `docs/specs/<slug>/spec.md` (under a narrowed Stale since line) | `/crav1-add-to-spec` | — | 1.38.0 |
| Waiting point | `<point>: <waiting for the note's owner. Follow-up <N> of this mark. \| open question on <slug>, waiting for <who>.>` | `docs/specs/<slug>/spec.md` (under a narrowed Stale since line) | `/crav1-add-to-spec` | — | 1.38.0 |

### `plan.md` and `tasks.md`

| Mark | Format | Where | Written by | Read by | Since |
| --- | --- | --- | --- | --- | --- |
| Reviewed | `Reviewed: <date>, P# open: <n>` | `docs/specs/<slug>/plan.md` (under the # Plan title) | `/crav1-review-plan`, `/crav1-tighten-plan` | `/crav1-tasks-ready-to-build`, `/crav1-help` | 1.54.0 |
| Task line | `- [ ] T<n>: <what> (verify: <kind> — <named check>) (spec: <REQ or acceptance>)` | `docs/specs/<slug>/tasks.md` | `/crav1-plan-from-spec`, `/crav1-tighten-plan`, `/crav1-build-tasks` | `/crav1-build-tasks`, `/crav1-review-plan`, `/crav1-tasks-ready-to-build`, `/crav1-verify-build-against-spec` | 1.0.0 |
| (verify: ui …) on a UI check | `(verify: ui — <named check>) (spec: ui/experience.md S<n>-C<n>)` | `docs/specs/<slug>/tasks.md` (on a task line) | `/crav1-plan-from-spec` | `/crav1-verify-build-against-spec`, `/crav1-review-plan`, `crav1-plan-reviewer-agent` | 1.211.0 |
| (verify: …) | `(verify: <kind> — <named check>[; <kind> — <named check>])` | `docs/specs/<slug>/tasks.md` (on a task line) | `/crav1-plan-from-spec`, `/crav1-tighten-plan` | `/crav1-build-tasks`, `/crav1-review-plan` | 1.0.0 |
| (spec: …) | `(spec: <REQ or acceptance>)` | `docs/specs/<slug>/tasks.md` (on a task line) | `/crav1-plan-from-spec`, `/crav1-tighten-plan` | `/crav1-review-plan`, `/crav1-ado-sync` | 1.0.0 |
| (after: …) | `(after: T<n>[, T<n>][, PR <n>])` | `docs/specs/<slug>/tasks.md` (end of a task line) | `/crav1-plan-from-spec`, `/crav1-tighten-plan` | `/crav1-tasks-ready-to-build`, `/crav1-help` | 1.54.0 |
| (after-release: …) | `(after-release: <branch>)` | `docs/specs/<slug>/tasks.md` (on a manual prod task line) | `/crav1-plan-from-spec` | `/crav1-tighten-and-plan-ready-to-build` | 1.197.0 |
| (branch: …) | `(branch: [<repo> ]<branch>)` | `docs/specs/<slug>/tasks.md` (end of a task line, after (after: …)) | `/crav1-plan-from-spec` | `/crav1-build-tasks`, `/crav1-build-features`, `/crav1-create-feature-branch`, `/crav1-tasks-ready-to-build`, `/crav1-verify-build-against-spec`, `/crav1-help`, `/crav1-review-pr` | 1.64.0 |
| (step: …) | `(step: <n>)` | `docs/specs/<slug>/tasks.md` (end of a task line) | `/crav1-plan-from-spec` | `/crav1-tasks-ready-to-build` | 1.128.0 |
| (map: …) | `(map: [<repo> ]<branch>)` | `docs/specs/<slug>/tasks.md` (end of a task line) | `/crav1-plan-from-spec`, `/crav1-create-feature-branch`, `/crav1-tasks-ready-to-build`, `/crav1-tighten-plan` | `/crav1-tasks-ready-to-build`, `/crav1-build-tasks`, `/crav1-create-feature-branch`, `/crav1-build-features` | 1.128.0 |
| Runs live | `(Runs live)` | `docs/specs/<slug>/tasks.md` (on a task line) | `/crav1-build-walk` | `/crav1-build-walk` | 1.142.0 |
| Live yes | `(live yes: <name>, <YYYY-MM-DD>)` | `docs/specs/<slug>/tasks.md` (on a Runs live task line) | `/crav1-build-walk` | `/crav1-build-walk` | 1.142.0 |
| Checks | `Checks: <test command>; in: <folder>; setup: <notes>` | `docs/specs/<slug>/plan.md` (under ## Checks) | `/crav1-plan-from-spec` | `/crav1-build-walk`, `/crav1-verify-build-against-spec` | 1.218.0 |
| Manual step | `- Step <kind>: <what>` | `docs/specs/<slug>/tasks.md` (indented under a manual, secret, host setup or live task) | `/crav1-plan-from-spec`, `/crav1-build-walk` | `/crav1-build-walk` | 1.221.0 |

### `ui/` (UI design, 1.211.0)

| Mark | Format | Where | Written by | Read by | Since |
| --- | --- | --- | --- | --- | --- |
| UI screen heading | `### <name> (S<n>)` | `docs/specs/<slug>/ui/experience.md`; `docs/specs/<slug>/ui/design.md` | `/crav1-design-ui` | `/crav1-plan-from-spec` | 1.211.0 |
| UI acceptance check | `- [ ] <yes/no check a stranger could mark> (S<n>-C<n>)` | `docs/specs/<slug>/ui/experience.md` (under a screen's #### Checks) | `/crav1-design-ui` | `/crav1-plan-from-spec`, `/crav1-verify-build-against-spec`, `crav1-plan-reviewer-agent` | 1.211.0 |

### Walk progress

| Mark | Format | Where | Written by | Read by | Since |
| --- | --- | --- | --- | --- | --- |
| Walk | `Walk: tighten-and-plan-ready-to-build` | `docs/specs/<slug>/walk-progress.md` (near the title) | `/crav1-tighten-and-plan-ready-to-build` | `/crav1-tighten-and-plan-ready-to-build` | 1.119.0 |
| Slice | `Slice: docs/specs/<slug>/` | `docs/specs/<slug>/walk-progress.md` (near the title) | `/crav1-tighten-and-plan-ready-to-build` | `/crav1-tighten-and-plan-ready-to-build` | 1.119.0 |
| Step | `- Step: <playbook \| review-architecture \| tighten-spec \| resolve-open-questions \| plan-from-spec \| review-and-tighten-plan \| tasks-ready-to-build>` | `docs/specs/<slug>/walk-progress.md` | `/crav1-tighten-and-plan-ready-to-build` | `/crav1-tighten-and-plan-ready-to-build` | 1.119.0 |
| Extra | `- Extra: <review-security \| research \| model-data \| show-or-ask-open-questions \| suggest-tests-for-code>` | `docs/specs/<slug>/walk-progress.md` | `/crav1-tighten-and-plan-ready-to-build` | `/crav1-tighten-and-plan-ready-to-build` | 1.123.0 |
| Done | `  Done: <YYYY-MM-DDTHH:MM:SS+HH:MM>` | `docs/specs/<slug>/walk-progress.md` (under a step) | `/crav1-tighten-and-plan-ready-to-build` | `/crav1-tighten-and-plan-ready-to-build` | 1.119.0 |
| Result | `  Result: <done \| nothing-to-do \| skipped \| applied \| reapplied \| ready \| ready-partial \| not-ready \| jumped \| open-point>` | `docs/specs/<slug>/walk-progress.md` (under a step) | `/crav1-tighten-and-plan-ready-to-build` | `/crav1-tighten-and-plan-ready-to-build` | 1.119.0 |
| Acknowledged stamp | `Acknowledged stamp: <YYYY-MM-DDTHH:MM:SS+HH:MM> (<step>, <step>)` | `docs/specs/<slug>/walk-progress.md` (before the steps) | `/crav1-tighten-and-plan-ready-to-build` | `/crav1-tighten-and-plan-ready-to-build` | 1.127.0 |
| Spec version | `  Spec version: <12 hex \| missing>` | `docs/specs/<slug>/walk-progress.md` (under a step that covers the spec) | `/crav1-tighten-and-plan-ready-to-build` | `/crav1-tighten-and-plan-ready-to-build` | 1.119.0 |
| Spec body | `  Spec body: <12 hex \| missing>` | `docs/specs/<slug>/walk-progress.md` (under a step that covers the spec) | `/crav1-tighten-and-plan-ready-to-build` | `/crav1-tighten-and-plan-ready-to-build` | 1.137.0 |
| Questions version | `  Questions version: <12 hex \| missing>` | `docs/specs/<slug>/walk-progress.md` (under a step that covers the spec) | `/crav1-tighten-and-plan-ready-to-build` | `/crav1-tighten-and-plan-ready-to-build` | 1.137.0 |
| Kept questions | `  Kept questions: <12 hex> [<12 hex> ...] \| none` | `docs/specs/<slug>/walk-progress.md` (under resolve-open-questions) | `/crav1-tighten-and-plan-ready-to-build` | `/crav1-tighten-and-plan-ready-to-build` | 1.137.0 |
| Section stamps | `  Section stamps: <slug>@<12 hex> [<slug>@<12 hex> ...] \| none` | `docs/specs/<slug>/walk-progress.md` (under a step that covers the spec) | `/crav1-tighten-and-plan-ready-to-build` | `/crav1-tighten-and-plan-ready-to-build` | 1.148.0 |
| Question ids | `  Question ids: <id>@<12 hex>[=a] [<id>@<12 hex>[=a] ...] \| none` | `docs/specs/<slug>/walk-progress.md` (under resolve-open-questions) | `/crav1-tighten-and-plan-ready-to-build` | `/crav1-tighten-and-plan-ready-to-build` | 1.148.0 |
| Content stamp | `  Content stamp: normalized` | `docs/specs/<slug>/walk-progress.md` (under a step) | `/crav1-tighten-and-plan-ready-to-build` | `/crav1-tighten-and-plan-ready-to-build` | 1.138.0 |
| Plan version | `  Plan version: <12 hex \| missing>` | `docs/specs/<slug>/walk-progress.md` (under a step that covers the plan) | `/crav1-tighten-and-plan-ready-to-build` | `/crav1-tighten-and-plan-ready-to-build` | 1.119.0 |
| Tasks version | `  Tasks version: <12 hex \| missing>` | `docs/specs/<slug>/walk-progress.md` (under a step that covers the tasks) | `/crav1-tighten-and-plan-ready-to-build` | `/crav1-tighten-and-plan-ready-to-build` | 1.119.0 |
| Verify version | `  Verify version: <12 hex \| missing>` | `docs/specs/<slug>/walk-progress.md` (under the ready check) | `/crav1-tighten-and-plan-ready-to-build` | `/crav1-tighten-and-plan-ready-to-build` | 1.119.0 |
| Playbook | `  Playbook: <path>@<12 hex>` | `docs/specs/<slug>/walk-progress.md` (under the playbook step) | `/crav1-tighten-and-plan-ready-to-build` | `/crav1-tighten-and-plan-ready-to-build` | 1.119.0 |
| Jump-back | `- Jump-back: <P#>` | `docs/specs/<slug>/walk-progress.md` (after the locked steps) | `/crav1-tighten-and-plan-ready-to-build` | `/crav1-tighten-and-plan-ready-to-build` | 1.135.0 |
| Open point | `- Open point: <P#>` | `docs/specs/<slug>/walk-progress.md` (after the locked steps) | `/crav1-tighten-and-plan-ready-to-build` | `/crav1-tighten-and-plan-ready-to-build` | 1.135.0 |
| Finding | `  Finding: <one line>` | `docs/specs/<slug>/walk-progress.md` (under a jump-back or open point) | `/crav1-tighten-and-plan-ready-to-build` | `/crav1-tighten-and-plan-ready-to-build` | 1.135.0 |
| Jump open | `  Open: ../crav1-tighten-spec/SKILL.md` | `docs/specs/<slug>/walk-progress.md` (under a jump-back) | `/crav1-tighten-and-plan-ready-to-build` | `/crav1-tighten-and-plan-ready-to-build` | 1.135.0 |
| Continue | `  Continue: <step>[, <step>]` | `docs/specs/<slug>/walk-progress.md` (under a jump-back or open point) | `/crav1-tighten-and-plan-ready-to-build` | `/crav1-tighten-and-plan-ready-to-build` | 1.135.0 |
| Finding key | `  Key: <12 hex>` | `docs/specs/<slug>/walk-progress.md` (under a jump-back or open point) | `/crav1-tighten-and-plan-ready-to-build` | `/crav1-tighten-and-plan-ready-to-build` | 1.135.0 |
| Finding topic | `  Topic: <short topic>` | `docs/specs/<slug>/walk-progress.md` (under a jump-back or open point) | `/crav1-tighten-and-plan-ready-to-build` | `/crav1-tighten-and-plan-ready-to-build` | 1.146.0 |
| Finding alias | `  Alias: <12 hex> [<12 hex> ...]` | `docs/specs/<slug>/walk-progress.md` (under a jump-back or open point) | `/crav1-tighten-and-plan-ready-to-build` | `/crav1-tighten-and-plan-ready-to-build` | 1.146.0 |
| Question key | `  Question: <12 hex> <12 hex> <text>` | `docs/specs/<slug>/walk-progress.md` (under resolve-open-questions) | `/crav1-tighten-and-plan-ready-to-build` | `/crav1-tighten-and-plan-ready-to-build` | 1.146.0 |
| Build walk | `Walk: build-walk` | `docs/specs/<slug>/build-progress/<branch>.md` (near the title) | `/crav1-build-walk` | `/crav1-build-walk` | 1.142.0 |
| Build branch | `Branch: <branch>` | `docs/specs/<slug>/build-progress/<branch>.md` (near the title) | `/crav1-build-walk` | `/crav1-build-walk` | 1.142.0 |
| Build owner | `Owner: <self \| other>` | `docs/specs/<slug>/build-progress/<branch>.md` (near the title) | `/crav1-build-walk` | `/crav1-build-walk` | 1.142.0 |
| Build tasks | `Tasks: <T# name>[; <T# name>]` | `docs/specs/<slug>/build-progress/<branch>.md` (near the title) | `/crav1-build-walk` | `/crav1-build-walk` | 1.142.0 |
| Cut from | `Cut from: <branch>` | `docs/specs/<slug>/build-progress/<branch>.md` (near the title) | `/crav1-build-walk` | `/crav1-build-walk` | 1.142.0 |
| Merge list none | `Merge list: none` | `docs/specs/<slug>/build-progress/<branch>.md` (near the title) | `/crav1-build-walk` | `/crav1-build-walk` | 1.142.0 |
| Merge order | `Merge: <branch> into <branch>` | `docs/specs/<slug>/build-progress/<branch>.md` (under Merge list) | `/crav1-build-walk` | `/crav1-build-walk` | 1.142.0 |
| Build step | `- Step: <build \| verify \| commit \| open-pr \| merge-base \| merge-pr \| tick \| comment>` | `docs/specs/<slug>/build-progress/<branch>.md` | `/crav1-build-walk`, `/crav1-merge-pr` | `/crav1-build-walk` | 1.142.0 |
| Build content stamp | `  Content stamp: normalized` | `docs/specs/<slug>/build-progress/<branch>.md` (under a step) | `/crav1-build-walk` | `/crav1-build-walk` | 1.142.0 |
| Whole-branch run | `Run: whole branch` | `docs/specs/<slug>/build-progress/<branch>.md` (under ## Run) | `/crav1-build-walk` | `/crav1-build-walk` | 1.155.0 |
| Run yes | `Run yes: <user>, <ISO time>` | `docs/specs/<slug>/build-progress/<branch>.md` (under ## Run) | `/crav1-build-walk` | `/crav1-build-walk` | 1.155.0 |
| Task stamps | `Task stamps: <T#> <hash>[, <T#> <hash>]` | `docs/specs/<slug>/build-progress/<branch>.md` (under ## Run) | `/crav1-build-walk` | `/crav1-build-walk` | 1.155.0 |
| Next task | `Next task: <T# \| none>` | `docs/specs/<slug>/build-progress/<branch>.md` (under ## Run) | `/crav1-build-walk` | `/crav1-build-walk` | 1.155.0 |
| Built | `- Built: <T#>, commit <sha>, tests <green \| red \| none>` | `docs/specs/<slug>/build-progress/<branch>.md` (under ## Run) | `/crav1-build-walk` | `/crav1-build-walk` | 1.155.0 |
| Fresh session hint | `Fresh session hint: every <N> tasks` | `docs/specs/<slug>/build-progress/<branch>.md` (under ## Run) | `/crav1-build-walk` | `/crav1-build-walk` | 1.155.0 |
| Branch run status | `- Branch run: <branch>: <state> (<ISO time>). Log: build-progress/<file>.md` | `docs/specs/<slug>/walk-progress.md` (under ## Branch runs) | `/crav1-build-walk`, `/crav1-merge-pr` | `/crav1-build-walk`, `/crav1-tasks-ready-to-build`, `/crav1-tighten-and-plan-ready-to-build` | 1.155.0 |
| In progress claim | `In progress: <branch>, <T#>, <user>, since <ISO time>` | `docs/specs/<slug>/claims.md` | `/crav1-build-walk` | `/crav1-build-walk`, `/crav1-tasks-ready-to-build`, `/crav1-tighten-and-plan-ready-to-build`, `/crav1-plan-from-spec`, `/crav1-tighten-plan` | 1.151.0 |
| Claim max age | `Claim max age: <N> days` | `docs/specs/<slug>/claims.md` | `/crav1-build-walk` | `/crav1-build-walk`, `/crav1-tasks-ready-to-build`, `/crav1-tighten-and-plan-ready-to-build` | 1.151.0 |
| Work item answer | `Work item answer: <id or none>` | `docs/specs/<slug>/build-progress/<branch>.md` (header) | `/crav1-finalize-commit` | `/crav1-finalize-commit`, `/crav1-build-walk` | 1.218.0 |
| Manual task state | `- Parked: <T#>, waiting on you: <why> (<YYYY-MM-DD>)` | `docs/specs/<slug>/build-progress/<branch>.md` (under ## Manual) | `/crav1-build-walk` | `/crav1-build-walk` | 1.221.0 |

### `docs/playbooks/`

| Mark | Format | Where | Written by | Read by | Since |
| --- | --- | --- | --- | --- | --- |
| Docs path | `Docs path: docs/playbooks/<topic>.md` | `docs/playbooks/<topic>.md` (after the Report line) | `/crav1-resolve-open-questions` | `/crav1-resolve-open-questions`, `/crav1-what-do-we-know-about-this`, `/crav1-tighten-and-plan-ready-to-build` | 1.120.0 |
| Applied as | `Applied as: <12 hex>` | `docs/playbooks/<topic>.md` (after Docs path) | `/crav1-resolve-open-questions` | `/crav1-resolve-open-questions`, `/crav1-tighten-and-plan-ready-to-build` | 1.120.0 |

### `docs/system/`

| Mark | Format | Where | Written by | Read by | Since |
| --- | --- | --- | --- | --- | --- |
| Synced at (repo line) | `- <repo> <branch>@<short sha>, <date>` | `docs/system/repos.md` (## Synced at section, after the table) | `/crav1-add-to-spec`, `/crav1-bundle-to-specs`, `/crav1-ideas-to-spec`, `/crav1-refresh-system-notes`, `/crav1-existing-to-specs` | `/crav1-refresh-system-notes`, `/crav1-update-specs-from-changes-and-prs` | 1.29.0 |
| Merges into | `<branch>` | `docs/system/repos.md` (Merges into column) | `/crav1-add-to-spec` | `/crav1-open-pr`, `/crav1-add-to-spec`, `/crav1-review-pr` | 1.64.0 |
| Work items go to | `ADO: <org>/<project>` | `docs/system/repos.md` (Work items go to column) | `/crav1-ado-sync` | `/crav1-ado-sync`, `/crav1-finalize-commit`, `/crav1-open-pr`, `/crav1-what-do-we-know-about-this` | 1.50.0 |
| Sweep item | `- <id> \| <pending \| current \| done \| collected \| dropped \| skipped> \| <branch \| pr> \| <repo> \| <ref> \| <command> \| <outcome> \| <flags> \| <slug or reason>` | `docs/system/sweep-progress.md` (## Items) | `/crav1-update-specs-from-changes-and-prs` | `/crav1-update-specs-from-changes-and-prs` | 1.124.0 |
| Sweep proposal | `- <repo> <pr <n> \| branch <ref>> \| <slug \| -> \| <text>` | `docs/system/sweep-progress.md` (## Proposals) | `/crav1-update-specs-from-changes-and-prs` | `/crav1-update-specs-from-changes-and-prs` | 1.124.0 |
| Sweep waiting | `- <repo> \| <fetch failed \| no checkout \| signed out \| rate limit> \| <detail>` | `docs/system/sweep-progress.md` (## Waiting) | `/crav1-update-specs-from-changes-and-prs` | `/crav1-update-specs-from-changes-and-prs` | 1.124.0 |
| Reference-only line | `<title>: reference only, see docs/notes/<YYYY-MM>/<YYYY-MM-DD>-<slug>.md` | `docs/system/landscape.md` (under ## How the parts connect) | `/crav1-retire-spec` | — | 1.60.0 |

### `docs/data-model/`

| Mark | Format | Where | Written by | Read by | Since |
| --- | --- | --- | --- | --- | --- |
| Data model | `Data model: docs/data-model/<model>/` | `docs/specs/<slug>/spec.md` (after the title) | `/crav1-model-data` | `/crav1-model-data`, `/crav1-what-do-we-know-about-this` | 1.118.0 |
| Approved stage | `Approved: <business-model \| physical-design> r<n>, <YYYY-MM-DD>` | `docs/data-model/<model>/confirmed.md` | `/crav1-model-data` | `/crav1-model-data`, `/crav1-what-do-we-know-about-this` | 1.118.0 |

### `docs/environments/marks.md`

| Mark | Format | Where | Written by | Read by | Since |
| --- | --- | --- | --- | --- | --- |
| Environment mark | `<resource-id-or-name> \| <group> \| <environment> \| <source>` | `docs/environments/marks.md` | `/crav1-read-environment`, `/crav1-map-pipeline-environments` | `/crav1-read-environment`, `/crav1-what-do-we-know-about-this` | 1.18.0 |
| Promotion line | `<repo> \| <branch, pattern or tag <pattern>> \| <environment>[ (after <environment>)] \| <source>` | `docs/environments/promotion.md` | `/crav1-map-pipeline-environments` | `/crav1-help`, `/crav1-verify-build-against-spec`, `/crav1-tasks-ready-to-build`, `/crav1-merge-pr` | 1.69.0 |
| Azure Boards task type | `Azure Boards task type[ (<project>)]: <type>` | `docs/environments/marks.md` | `/crav1-ado-sync` | `/crav1-ado-sync` | 1.45.0 |
| Azure Boards task done state | `Azure Boards task done state[ (<project>)]: <state>` | `docs/environments/marks.md` | `/crav1-ado-sync` | `/crav1-ado-sync` | 1.48.0 |

### `work-item.md`

| Mark | Format | Where | Written by | Read by | Since |
| --- | --- | --- | --- | --- | --- |
| Work item | `Work item: <id>[ — <milestone or slice>] (ADO: <org>/<project>)` | `docs/specs/<slug>/work-item.md` | `/crav1-ado-sync` | `/crav1-finalize-commit`, `/crav1-ado-sync` | 1.0.0 |
| Work item task | `Work item: <id> — task: T<n> <title> (ADO: <org>/<project>)` | `docs/specs/<slug>/work-item.md` | `/crav1-ado-sync` | `/crav1-finalize-commit`, `/crav1-ado-sync` | 1.45.0 |

### Notes and sources

| Mark | Format | Where | Written by | Read by | Since |
| --- | --- | --- | --- | --- | --- |
| used_by | `used_by: [<slug>, <slug>]` | `docs/notes/YYYY-MM/<note>.md` (front matter) | `/crav1-add-to-spec`, `/crav1-bundle-to-specs`, `/crav1-ideas-to-spec`, `/crav1-spark-to-spec`, `/crav1-tighten-spec`, `/crav1-existing-to-specs`, `/crav1-retire-spec` | `/crav1-ado-sync` | 1.61.0 |
| commits | `commits: [<short sha>[, <short sha>]]` | `docs/notes/YYYY-MM/<note>.md` (front matter, code change notes only) | `/crav1-add-to-spec` | `/crav1-add-to-spec`, `/crav1-tighten-spec` | 1.64.0 |
| Commit line (code change note) | `<short sha> <author date> <subject>` | `docs/notes/YYYY-MM/<note>.md` (body of a code change note, one per imported commit) | `/crav1-add-to-spec` | `/crav1-add-to-spec` | 1.64.1 |
| kind | `kind: <fact \| dump \| code change \| meeting \| email \| chat \| review-pr \| pull request \| converted spec>` | `docs/notes/YYYY-MM/<note>.md` (front matter); `docs/notes/_template/note.md` | `/crav1-add-to-spec`, `/crav1-review-pr`, `/crav1-merge-pr`, `/crav1-retire-spec` | `/crav1-add-to-spec`, `/crav1-review-pr` | 1.65.0 |
| PR note source | `source: PR <n> <repo URL path>` | `docs/notes/YYYY-MM/YYYY-MM-DD-pr-<repo>-<n>.md` (front matter) | `/crav1-add-to-spec`, `/crav1-review-pr`, `/crav1-merge-pr` | `/crav1-add-to-spec`, `/crav1-review-pr`, `/crav1-merge-pr` | 1.65.0 |
| pr_note | `pr_note: docs/notes/YYYY-MM/<file>.md` | `docs/notes/YYYY-MM/<note>.md` (front matter of a code change or review-pr note from a pull request) | `/crav1-add-to-spec` | `/crav1-add-to-spec` | 1.65.0 |
| PR record | `## PR record` | `docs/notes/YYYY-MM/YYYY-MM-DD-pr-<repo>-<n>.md` (body, after the header lines) | `/crav1-pr-status`, `/crav1-review-pr`, `/crav1-add-to-spec`, `/crav1-merge-pr` | `/crav1-pr-status`, `/crav1-review-pr`, `/crav1-add-to-spec`, `/crav1-merge-pr`, `/crav1-help`, `/crav1-ado-sync` | 1.97.0 |
| Order (PR record) | `- Order: <after \| before> PR <n> <repo> (<branch>) \| <why> \| <YYYY-MM-DD>` | `docs/notes/YYYY-MM/YYYY-MM-DD-pr-<repo>-<n>.md` (PR record) | `/crav1-pr-status` | `/crav1-pr-status`, `/crav1-add-to-spec` | 1.97.0 |
| Point (PR record) | `- Point: <anchor> \| <status> \| <owner> \| <tags or -> \| <text>` | `docs/notes/YYYY-MM/YYYY-MM-DD-pr-<repo>-<n>.md` (PR record) | `/crav1-pr-status`, `/crav1-review-pr`, `/crav1-add-to-spec`, `/crav1-merge-pr` | `/crav1-pr-status`, `/crav1-review-pr`, `/crav1-add-to-spec`, `/crav1-merge-pr`, `/crav1-help`, `/crav1-ado-sync` | 1.97.0 |
| Read (PR record) | `- Read: <name> \| <short sha>, push <n>, newest comment <timestamp> \| <YYYY-MM-DD>` | `docs/notes/YYYY-MM/YYYY-MM-DD-pr-<repo>-<n>.md` (PR record) | `/crav1-pr-status` | `/crav1-pr-status`, `/crav1-update-specs-from-changes-and-prs` | 1.97.0 |
| Read sweep | `- Read: sweep \| <short sha>, push <n>, newest comment <timestamp> \| <YYYY-MM-DD>` | `docs/notes/YYYY-MM/YYYY-MM-DD-pr-<repo>-<n>.md` (PR record) | `/crav1-update-specs-from-changes-and-prs` | `/crav1-update-specs-from-changes-and-prs`, `/crav1-pr-status` | 1.124.0 |
| Ready (PR record) | `- Ready: <yes \| no \| merged> \| <why> \| <YYYY-MM-DD> by <skill>` | `docs/notes/YYYY-MM/YYYY-MM-DD-pr-<repo>-<n>.md` (PR record) | `/crav1-pr-status`, `/crav1-merge-pr` | `/crav1-merge-pr`, `/crav1-pr-status` | 1.97.0 |
| Reviewed (PR record) | `- Reviewed: <full sha> \| <YYYY-MM-DD> \| <what this run covered>[ \| reviewer: <id>]` | `docs/notes/YYYY-MM/YYYY-MM-DD-pr-<repo>-<n>.md` (PR record) | `/crav1-review-pr` | `/crav1-review-pr` | 1.214.0 |
| Fix record | `## Fix record, <YYYY-MM-DD>` | `docs/notes/YYYY-MM/YYYY-MM-DD-pr-<repo>-<n>.md` (history, after the PR record) | `/crav1-review-pr` | `/crav1-review-pr` | 1.216.0 |
| Fix line | `- Fix: thread <id> \| <fix\|skip\|pushback\|decision> \| <short sha or -> \| <replied\|drafted\|handed off\|left> \| <why>` | `docs/notes/YYYY-MM/YYYY-MM-DD-pr-<repo>-<n>.md` (under Fix record) | `/crav1-review-pr` | `/crav1-review-pr` | 1.216.0 |
| State (PR record) | `- State: <active \| draft \| merged \| abandoned \| closed> \| <YYYY-MM-DD>` | `docs/notes/YYYY-MM/YYYY-MM-DD-pr-<repo>-<n>.md` (PR record, last line) | `/crav1-pr-status`, `/crav1-review-pr`, `/crav1-add-to-spec`, `/crav1-merge-pr` | `/crav1-pr-status`, `/crav1-add-to-spec`, `/crav1-merge-pr` | 1.97.0 |
| Description version (PR note) | `## Description as of <YYYY-MM-DD>` | `docs/notes/YYYY-MM/YYYY-MM-DD-pr-<repo>-<n>.md` (body) | `/crav1-add-to-spec`, `/crav1-review-pr`, `/crav1-merge-pr` | `/crav1-add-to-spec`, `/crav1-review-pr`, `/crav1-merge-pr` | 1.65.0 |
| Asked on the PR | `- Asked on the PR: <question>` | `docs/notes/YYYY-MM/review-pr-<n>-follow-ups.md` (a bullet, before 1.97.0) | — | `/crav1-add-to-spec` | 1.66.0 |
| Comment as drafted | `## Comment as drafted, <YYYY-MM-DD>` | `docs/notes/YYYY-MM/YYYY-MM-DD-pr-<repo>-<n>.md` (history, after the PR record; the follow-ups note before 1.97.0) | `/crav1-review-pr` | `/crav1-review-pr` | 1.67.0 |
| Comment as posted | `## Comment as posted, <YYYY-MM-DD> (by <name>)[, edited]` | `docs/notes/YYYY-MM/YYYY-MM-DD-pr-<repo>-<n>.md` (history, after the PR record; the follow-ups note before 1.97.0) | `/crav1-review-pr` | `/crav1-review-pr` | 1.67.0 |
| Posted comment source | `<Read from the PR thread: <url>. \| Pasted in chat. \| Posted from this review on the user's yes: <url>.> Draft compared: <YYYY-MM-DD \| none>. Description reviewed: as of <YYYY-MM-DD> (PR note).[ Verbatim except: <kind> removed.][ Edited on the host.]` | `docs/notes/YYYY-MM/YYYY-MM-DD-pr-<repo>-<n>.md` (first line under Comment as posted; the follow-ups note before 1.97.0) | `/crav1-review-pr` | `/crav1-review-pr` | 1.67.0 |
| Not in the posted comment | `<bullet> (Not in the posted comment, <YYYY-MM-DD>; still open.)` | `docs/notes/YYYY-MM/review-pr-<n>-follow-ups.md` (end of a bullet, before 1.97.0) | — | `/crav1-review-pr` | 1.67.0 |
| waiting_for | `waiting_for: [<parked slug>]` | `docs/notes/YYYY-MM/<note>.md` (front matter) | `/crav1-add-to-spec`, `/crav1-retire-spec` | `/crav1-help`, `/crav1-show-or-ask-open-questions`, `/crav1-ado-sync` | 1.61.0 |
| later_for | `later_for: [<slug or general>]` | `docs/notes/YYYY-MM/<note>.md` (front matter) | `/crav1-add-to-spec` | `/crav1-help`, `/crav1-tighten-spec`, `/crav1-show-or-ask-open-questions`, `/crav1-retire-spec` | 1.195.0 |
| Converted from spec | `Converted from spec, no research owner` | `docs/notes/YYYY-MM/<note>.md` (body, after the Source line) | `/crav1-retire-spec` | `/crav1-add-to-spec` | 1.60.0 |
| Absorbed by / Used by (older notes) | `<Absorbed by \| Used by> <slug>` | `docs/notes/<note>.md` (before 1.61.0) | — | `/crav1-add-to-spec` | 1.36.0 |
| (done in …) | `(done in <short sha>)` | `docs/notes/YYYY-MM/review-pr-<n>-follow-ups.md` (end of a follow-up, before 1.97.0) | — | `/crav1-add-to-spec` | 1.51.0 |
| Superseded by | `Superseded by: docs/sources/<newer>/` | `docs/sources/YYYY-MM-DD-<slug>/README.md` | `/crav1-add-to-spec` | `/crav1-add-to-spec` | 1.43.0 |

<!-- crav1-marks:end -->

## Spec sections the kit looks for

The kit finds these headings by name. Keep the names when you edit by hand.

| Heading | Where | What reads or writes it |
| --- | --- | --- |
| `## Acceptance criteria` | `spec.md` | Yes or no lines. Plan maps each to a task. Verify checks them |
| `## Open questions` | `spec.md` | Tighten-spec, resolve-open-questions, show-or-ask-open-questions; the marks above |
| `## Approval needed` | `spec.md` | Plan-from-spec and build-tasks add an item. Record-approval writes `Approved:`. Show-or-ask drafts the request. Resolve does not remove the item or an `Approved:` line |
| `## Assumptions`, `## Constraints` | `spec.md` | Written by intake and ideas; read by resolve-open-questions and plan |
| `## Repos` | `spec.md` | Written by intake for a one-repo feature |
| `## Match` | `spec.md` | Match status: done, partial, not in the code, or retired. Read by plan, tighten-spec, explain-existing-system, build-features |
| `## In the code` | `spec.md` | Paths of code that already exists. Plan and tighten-spec read that code first |
| `## Research findings` | `spec.md` | Links to `docs/research/` notes and stale marks |
| `## Trace` | `spec.md`, `plan.md` | Source trace lines on the spec; acceptance to task map on the plan |
| `## Security` | `spec.md` | Kept findings from `/crav1-review-security` on one spec |
| `## Dismissed test suggestions` | `spec.md` | Suggestions dismissed in `/crav1-suggest-tests-for-code`. Not acceptance and not a task |
| `## Linter` | `plan.md` | The linter or checker the build must leave green, or a line that there is none |
| `## Left as committed` | `plan.md` | Built pieces you chose to leave. Not offered again unless you say so |
| `## How the parts connect`, `## Feature index` | `docs/system/landscape.md` | The picture. Refresh-system-notes adds lines. Explain-existing-system compares them |
| `## Left out`, `## Dismissed` | `docs/architecture/left-out.md` | Existing-to-specs and read-environment |
| `used_by` | front matter of a note in `docs/notes/YYYY-MM/` | Which specs took points from the note (older notes: `## Used by`) |

## Renamed skills (1.56.0)

The files above did not move. Only the skills that write them were renamed. The old names were removed in 1.58.0; the [renamed skills](../README.md#renamed-skills-1560) table maps each old name to the new one. A merged skill keeps each old skill's rules in `.cursor/skills/crav1/<skill>/branches/<id>/BRANCH.md`.
