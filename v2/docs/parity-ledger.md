# Kit 2.0 parity ledger

This ledger lists every function of kit 1.x as it stands on `main` at 1.230.0 and says where each one lives, or will live, in kit 2.0, at 2.0.0-alpha.24. It was seeded on 2026-12-02 from `.cursor/skills/crav1/`, the root `CHANGELOG.md`, and the `v2/` tree at 2.0.0-alpha.7 (unreleased). It was regrouped the same day into capabilities, with no row changed. The owner's 26 decisions of 2026-12-02 are applied to the capabilities and rows; see [Owner decisions (2026-12-02)](#owner-decisions-2026-12-02). On 2026-12-13 it was brought up to 1.230.0 (the functions 1.218.0 to 1.230.0 added) and to 2.0.0-alpha.19 (the rows alpha.8 to alpha.19 prove marked `ported`). On 2026-12-15 the rows 2.0.0-alpha.22 proves (the ship words) were marked `ported`. On 2026-12-16 the rows 2.0.0-alpha.23 proves (the build plan, claims, the tick and the live yes) were marked `ported`; rows only the skill or worker text says stay `not yet`. The same day the rows 2.0.0-alpha.24 proves (verify, fix and the review words) were marked `ported`. On 2026-12-21 the rows 2.0.0-alpha.29 proves (the add-to-sot capture words) were marked `ported`. On 2026-12-22 the rows 2.0.0-alpha.30 proves (read-environment, map-cicd, the production guard, show-promotion and the pipeline-run check after a merge, C124 to C130) were marked `ported`; C127 and C128 have no proven row yet.

The ledger has two levels:

- **Capabilities** are things a user can do with the kit, such as "walk a spec to ready-to-build" or "turn a meeting into spec items". The owner reviews the [Capabilities](#capabilities) table, the [owner decisions](#owner-decisions-2026-12-02) and the [Needs your call](#needs-your-call) list.
- **Function rows** are the machine level: every choice word, branch, card, check, ending rule, write and script behaviour, one row each, under the capability it belongs to. Builds and tests work from the [function rows](#function-rows).

Each of the 2,783 function rows sits under exactly one of the 151 capabilities: 2,759 rows for 1.x functions and 24 rows for new things the owner decisions add.

## The principle

Every 1.x function worth keeping is ported to 2.0, whatever the skill. A skill may be ported as is, folded into another 2.0 skill, or superseded by one, but its functionality carries over. A function is dropped only by an explicit owner decision with a reason. Nothing counts as carried over unless this ledger shows it.

## Statuses

| Status | Meaning |
| --- | --- |
| `ported (<test>)` | A 2.0 test or replay proves the function. The status names that test as `file::Class::test`. |
| `folded into <2.0 skill>` | The function lives inside a 2.0 skill that does more, but no test proves it yet. |
| `superseded by <2.0 skill>` | A 2.0 skill covers the same need with a different mechanism, but no test proves it yet. |
| `dropped (<decision>, <date>)` | The owner decided to drop it, with a reason. Only the owner writes this status. |
| `carried` | A kept 1.x function that is renamed and carried over unchanged at the swap-over, and ported after 2.0.0. It counts as a home for the cutover gate. |
| `not yet` | Not in 2.0 yet. This is the default. |
| `not yet (new by decision <n>)` | A new 2.0 function an owner decision adds. It has no 1.x row and is counted as `not yet`. |

A Note of `candidate to drop?` marks a function that looks obsolete. It is a question for the owner, not a decision, and the status stays `not yet`. A Note of `partial:` says what a 2.0 skill already does and what is missing.

A capability takes its status from its rows:

- `ported` when every row is ported.
- `partial` when some rows are ported and some are not.
- `carried` when every row is carried.
- Otherwise the weakest status among its rows, from weakest to strongest: `not yet`, `carried`, `superseded`, `folded`. So carried rows mixed with `not yet` rows give `not yet`, because the `not yet` rows still have no home; carried rows mixed only with folded or superseded rows give `carried`; and carried rows mixed with ported rows give `partial`, as any rows that are not all ported do.
- `dropped` rows are left out of that count; a capability whose rows are all dropped is `dropped`.
- An owner decision that folds or supersedes a whole capability sets its status to `folded into <2.0 home>` or `superseded by <2.0 home>`. Its rows keep their own statuses: a row that 2.0 does not do yet stays `not yet`, and a ported row stays ported.

## Rules

- **Ported needs proof.** A row is `ported` only when a test under `v2/tests/` exercises the function. Name the test in the status. A test that only checks that a doc says something does not count. Neither does a ready-check parity test cited for a 1.x write the ready check never makes.
- **New 1.x functions the same day.** Every 1.x release adds its new functions here on the day it ships, as `not yet` rows. A new row goes under an existing capability. When no capability fits, add a new capability at the end of the table and list it in Needs your call.
- **Cutover gate.** At cutover every kept function is `ported`, `folded`, `superseded`, `dropped` by an owner decision, or `carried`. This replaces the earlier rule that no kept function may be `not yet` at cutover (owner decision, 2026-12-13). The 30 capabilities whose skills are carried are listed with Part `carried` in the [Capabilities](#capabilities) table.
- **Drop only by decision.** Only the owner writes `dropped`, with the decision and the date. Everyone else uses `not yet` and a note.
- **One home per rule.** A ready rule that several 1.x skills rely on is counted under `crav1-tasks-ready-to-build`. The walk, build and plan rows that act on the same rule point there and stay `not yet` until 2.0 does that action too.
- **One capability per row.** Every function row sits under exactly one capability. A capability's status, function count and 2.0 home are worked out from its rows, so change the rows, then the capability line.

## Owner decisions (2026-12-02)

The owner decided the 26 capabilities that needed a call. Each decision is written into the [Capabilities](#capabilities) table and into the rows: as a 2.0 home, as `dropped (decision <n>, 2026-12-02)` with the reason in the Note, or as a new row with status `not yet (new by decision <n>)`. The last column says where the decision differs from the recommendation the ledger gave.

| # | Capability | Question | Decision | Against the recommendation |
| ---: | --- | --- | --- | --- |
| 1 | [C022](#c022-add-a-fact-to-a-spec-as-a-quoted-labelled-line) Add a fact to a spec as a quoted, labelled line | 1.x writes a quoted `**New:**` line into the spec section; 2.0 link-to-spec writes `crav1-2:item` lines with an origin tag. Which one stays? | Keep the 2.0 `crav1-2:item` lines: superseded by `crav1-2-link-to-spec`. Port the 1.x "already there", "inferred" and thin-spec rules as finder rules. | As recommended. |
| 2 | [C025](#c025-sort-a-pile-of-notes-tickets-and-docs-onto-many-specs) Sort a pile of notes, tickets and docs onto many specs | Sorting one pile onto many specs: 2.0 link-to-spec reads one spec at a time. How does a dump reach several specs? | Extend `crav1-2-link-to-spec` so the finder proposes the spec per item, with one confirm card for the whole sort. The "fits no spec" pile stays. | As recommended. |
| 3 | [C026](#c026-turn-meeting-minutes-or-a-transcript-into-spec-items) Turn meeting minutes or a transcript into spec items | 1.x lists meeting items `M1`, `M2` and asks keep, later, leave or dismiss per item; 2.0 captures the meeting as one note and raises gap cards. Port the per-item list? | Superseded by add-to-sot `meeting` plus link-to-spec cards. Port the routing (a new feature to a starter, a bug to fix-bug) and "save for later". | As recommended. |
| 4 | [C027](#c027-bring-a-commit-branch-or-pull-request-onto-specs) Bring a commit, branch or pull request onto specs (with C028 and C029) | 2.0 has no code-change or pull request source kind. Where do C027, C028 and C029 land? | Add `code-change` and `pr` source kinds to `crav1-2-add-to-sot`, keep the PR record as events, and let a 2.0 sweep call them. One capture path. | As recommended. |
| 5 | [C030](#c030-keep-an-imported-source-as-its-own-folder) Keep an imported source as its own folder | Where do imported originals live in 2.0: `docs/sources/<folder>/` with a README, or under `sot/`? | Fold into `crav1-2-add-to-sot`. Originals are kept as text only in the repo: a PDF gets its extracted text with tables as Markdown; an image gets its visible text plus a description, a diagram as mermaid; an unclear part is marked "check the original". The binary stays outside the repo, wherever the user chooses (OneDrive or other); the text copy records file name, date, size and the user-given location so the right file can be found. Port the newer-version and date rules. Addendum: after each import, a clean second read of the original (fresh, not seeing the first result) is compared with the text copy and note, and anything missed or different is listed for the user. The same re-read can run later on demand (for example after a kit improvement) over stored text copies, and over the binary when the user points to it. | Differs. The recommendation ported the image and binary options (commit as-is, compress, convert, leave out); the decision keeps only text in the repo and the binary outside. The location record and the second read are new. |
| 6 | [C031](#c031-check-imported-sources-for-personal-data-and-secrets) Check imported sources for personal data and secrets | 2.0 keeps names on purpose and removes only secrets. Keep the 1.x personal-data card and the transfer data policy file? | Keep secret redaction always. Drop the per-import personal-data card. The data policy (GDPR redaction, for example mobile numbers) is on by default and is turned off only by an expressed decision. Every import ending carries one line saying it is on and how to turn it off. | Differs. The recommendation made the data policy an opt-in; the decision turns it on by default, opt-out only, with an ending line on every import. |
| 7 | [C032](#c032-keep-one-full-note-per-input) Keep one full note per input | Do `sot/<date-slug>/note.md` notes replace `docs/notes/YYYY-MM/` notes with `used_by`, `Full source:` links and generated indexes? | Superseded by `crav1-2-add-to-sot` notes in `sot/<date-slug>/note.md`. Port `used_by`, `later_for` and `waiting_for` as events and keep the duplicate check. One note store. | As recommended. |
| 8 | [C037](#c037-migrate-1x-files-to-the-merge-safe-and-month-folder-formats) Migrate 1.x files to the merge-safe and month-folder formats | Drop the one-time 1.x format migrations (`migrate-formats`, the notes `migrate` move, `merge_safe_migrate.py`, the pre-1.61 note read)? | Drop the one-time 1.x format migrations; projects migrate with 1.x before they move. New: a separate 1.x-to-2.0 move step brings `docs/notes/` and `docs/sources/` into `sot/` (text copies, events, pointers to binaries). It goes on the roadmap before cutover. | Drop as recommended. The move step is new; it is not the old migrations ported. |
| 9 | [C048](#c048-keep-the-system-picture-current) Keep the system picture current (with C014, C017, C019, C139, C010) | `v2/crav1_2/paths.py` refuses writes under `docs/system/`. Does 2.0 keep the system notes (picture, landscape, repos, glossary) that C048, C014, C017, C019, C139 and C010 rely on? | Keep `docs/system/` (picture, landscape, repos, glossary). Lift the `paths.py` write refusal for the skills that own those files. | As recommended. |
| 10 | [C050](#c050-export-a-spec-to-ears-bdd-openspec-yaml-json-or-bmad) Export a spec to EARS, BDD, OpenSpec, YAML, JSON or BMAD | 2.0 keeps scenarios in `spec.md` and lists those with no test. Keep the BDD export, and the other formats? | Drop the BDD export. Port the EARS, OpenSpec, YAML, JSON and BMAD exports, written only on request. C4 with text is already in `report-feature-full` (levels 1 and 2, 3 when described) and `report-change-full`; the owner finds feature-full enough, so there is no separate `report-c4`. | As recommended. The C4 answer is added. |
| 11 | [C061](#c061-review-architecture-with-an-independent-critic) Review architecture with an independent critic | The skill text forbids naming `/crav1-review-security` in the ending; its reference page lists it as an optional next step. Which stands? | Keep the skill text: the architecture review ending does not name `/crav1-review-security`. Fix the 1.x reference page to match (see [Queued 1.x fixes](#queued-1x-fixes)). | As recommended. |
| 12 | [C077](#c077-walk-a-spec-to-ready-to-build-one-step-at-a-time) Walk a spec to ready-to-build, one step at a time | Where does the guided spec walk live in 2.0? The ready check owns slice state but writes nothing. | A 2.0 walk skill runs the steps in order and calls `crav1-2-ready-check` for its end. The ready check stays read-only. | As recommended. |
| 13 | [C080](#c080-record-each-walk-step-and-reopen-only-what-changed) Record each walk step and reopen only what changed | 1.x stamps each walk step with file hashes and reopens steps by section; `docs/ready-check-parity.md` leaves step-stamp drift out of 2.0 on purpose. Port the stamps? | Record walk steps and reopen reasons as events. Drop the hash stamps, `resolve-stamps` and `ack-stamps`. Keep reopening only the dependent steps on real section edits. | As recommended; keeping the section-based reopen is said outright. |
| 14 | [C083](#c083-decide-each-tasks-state-and-the-ready-result) Decide each task's state and the ready result | The standalone `task_order.py` (Ready, Next pick, `--failed`) was replaced by one Run next block per ready branch (1.133.0, 1.164.0). Port it? | Drop `task_order.py`. The ready check's per-branch Run next block is the one answer. | As recommended. |
| 15 | [C084](#c084-know-which-pull-requests-must-merge-and-in-what-order) Know which pull requests must merge, and in what order | Merge waits need host lookups (`gh`, `az`) for merged pull requests and their owners; the 2.0 ready check does no host lookup and no git. Where do the lookups go? | Merged-PR and owner lookups live in the walk and PR skills and are recorded as events the ready check reads; the ready check stays offline. Plus an opt-in add-on lets the ready check do a live host lookup (`gh`, `az`) when chosen: the live result shows in that run and is flagged if it differs from the recorded events, and nothing is written, so the ready check stays read-only. | Differs. The opt-in live lookup in the ready check is added; the recommendation had no host lookup there at all. |
| 16 | [C085](#c085-draw-the-build-map-of-branches-and-waves) Draw the build map of branches and waves | The 1.x ready check rewrites `build-map.md` on every run; the 2.0 ready check writes nothing. Where does the map come from? | A separate map command (`crav1_2/branch_map.py`) writes `build-map.md` only on request. The ready check stays read-only. | As recommended. |
| 17 | [C088](#c088-build-several-specs-in-a-row-on-one-board) Build several specs in a row on one board | Three ways to build many tasks: the build-features board, a build-tasks range, and a build-walk branch run. Keep all three? | Fold the build-features board into branch runs (one per spec branch). Keep build-tasks for one task or a range. | As recommended. |
| 18 | [C095](#c095-claim-tasks-so-two-people-do-not-build-the-same-one) Claim tasks so two people do not build the same one | 1.x claims live in a committed `claims.md`; 2.0 keeps state in `.crav1-2/events.jsonl`. Which one is the record? | Claims are events in `.crav1-2/events.jsonl`, with `claims.md` rendered as a view. Add `.gitattributes` `merge=union` for `events.jsonl`, so merging develop into a branch keeps both sides and a double claim is flagged. | As recommended. The union merge is added. |
| 19 | [C128](#c128-confirm-what-the-environment-shows-and-hand-it-on) Confirm what the environment shows and hand it on | The read-environment reference page says it writes `promotion.md`; the skill writes only `marks.md`. Which stands? | Keep the skill text: read-environment writes only `marks.md`, and promotion lines come from C129. Fix the 1.x reference page (see [Queued 1.x fixes](#queued-1x-fixes)). | As recommended. |
| 20 | [C132](#c132-answer-kit-questions-from-the-local-docs-with-a-source) Answer kit questions from the local docs with a source | Help answers pre-1.56 skill names with "renamed to ..., removed in 1.58.0" and lists the renamed-skills table. Port that? | Drop the pre-1.56 rename answers in 2.0. Reuse the help mechanism for a 1.x-to-2.0 name table: new name, folded in, or dropped, per these decisions. | As recommended. |
| 21 | [C135](#c135-answer-what-we-know-about-one-feature-from-all-its-docs) Answer what we know about one feature from all its docs | `crav1-2-show-sot` reads only `sot/`; what-do-we-know reads specs, plans, tasks, system notes and live sources. Does show-sot replace it, or does a 2.0 skill read specs too? | A new 2.0 what-do-we-know skill reads specs and `sot/` together and keeps all report types (feature, change, build, playbook; short and full; decision-tree loading). `crav1-2-show-sot` stays a quick `sot/`-only viewer. | As recommended, choosing a new skill over extending show-sot. |
| 22 | [C136](#c136-add-live-reads-from-azure-and-azure-devops-to-an-answer) Add live reads from Azure and Azure DevOps to an answer | Live Azure and Azure DevOps reads sit inside the what-do-we-know answer. Keep them there or move them? | Move live Azure and Azure DevOps reads to read-environment (C124). What-do-we-know cites a saved read with its date. An opt-in "read live now" add-on runs read-environment first (prod rules apply) and then cites it. | Differs. The opt-in "read live now" add-on is added. |
| 23 | [C139](#c139-answer-questions-about-the-system-from-its-notes) Answer questions about the system from its notes | Four read-only explain skills (C139, C140, C141, C135). Port all four, or fold some? | Fold C139 into the 2.0 what-do-we-know as its whole-system ask (scope chosen, only that branch loads). Keep C140 (explain a technology) and C141 (explain a file, function or diff) as they are. | As recommended. |
| 24 | [C144](#c144-update-the-installed-kit-to-a-published-release) Update the installed kit to a published release (with C148) | 1.x updates a project drop-in by a three-way overlay; 2.0 installs at user level with `v2/install.py`. Does 2.0 keep project drop-ins? | No project drop-ins in 2.0. A 2.0 updater reruns `v2/install.py` from a release tag at user level. The project repo keeps a small kit version pin; the updater and the ready check warn on a mismatch. The overlay is not ported. C148 follows: the PR dry run installs the PR branch at user level for a test instead of overlaying. | As recommended. The version pin and the mismatch warning are added. |
| 25 | [C145](#c145-add-or-remove-a-vendor-such-as-codex) Add or remove a vendor such as Codex | The 2.0 install skips Codex because 1.x Codex lives in the project, yet 2.0 skill text reads Codex sessions. Does 2.0 support Codex, and how? | 2.0 supports Codex at user level, like Cursor and Claude Code, with `$crav1-2-` commands. | As recommended. |
| 26 | [C147](#c147-install-or-remove-kit-20-beside-1x) Install or remove kit 2.0 beside 1.x (with C146) | The `kit2` flag and the `install-kit2` / `uninstall-kit2` cards exist to run 2.0 beside 1.x. What happens to them at the 2.0 release? | Keep the `kit2` flag and the `install-kit2` / `uninstall-kit2` cards while 1.x and 2.0 ship side by side; drop them at the 2.0 release. C146 stays in 2.0 as a general early-access flag mechanism. | Differs for C146: the recommendation let it go with `kit2` unless 2.0 needed flags; the decision keeps it. |

### Queued 1.x fixes

Decisions 11 and 19 keep the 1.x skill text and correct the 1.x reference page instead. This ledger does not edit 1.x files; these fixes wait for a 1.x release.

- `crav1-docs/reference/skills/crav1-review-architecture.md`: take `/crav1-review-security` out of the `limits:` line and the "Optional next" line, so the page matches the skill ending (decision 11, C061).
- `crav1-docs/reference/skills/crav1-read-environment.md`: the `writes:` line names only `docs/environments/marks.md`; `promotion.md` lines come from `/crav1-map-pipeline-environments` (decision 19, C128, C129).

### Swap-over enablers (2.0.0-alpha.21)

Decisions 8, 20 and 26 lead to the swap-over, when the 2.0 names replace the 1.x ones. 2.0.0-alpha.21 makes the names changeable and renames nothing; no row changes status. Every 2.0 name and the rename table live in `v2/crav1_2/names.py` (test: `test_names.py::NamesTest::test_rename_table`), and the read-only `swap-preview` word lists what the swap-over would rename (test: `test_swap_preview.py::SwapPreviewTest::test_lists_the_renames_and_writes_nothing`).

## Needs your call

A capability added later for a new 1.x function, or a row that needs an owner decision, is listed here with its question. Three are open, added for 1.220.0 to 1.230.0:

- [C149](#c149-draft-a-reply-to-questions-asked-of-you) Draft a reply to questions asked of you (1.220.0). No capability drafts a reply for you: C054 drafts questions you send, and C023 links answers you receive. Keep it as its own capability, or fold it into C054 as the other direction of the same drafts?
- [C150](#c150-guide-a-manual-task-step-by-step-with-checks) Guide a manual task step by step with checks (1.221.0, 1.222.0, 1.226.0). C097 covers only a live task's recorded yes. Keep guided manual steps as their own capability in the 2.0 walk, or fold them into C097?
- [C151](#c151-maintain-the-kit-release-headings-skill-markers-and-session-reviews) Maintain the kit: release headings, skill markers and session reviews (1.221.0, 1.227.0, 1.229.0, 1.230.0). These are maintainer tools of the kit repo, not functions a project uses. Port them for 2.0, keep them as repo tooling outside this ledger, or drop them by decision?

One question came up when the carried capabilities were set (2026-12-13):

- [C136](#c136-add-live-reads-from-azure-and-azure-devops-to-an-answer) Its 11 1.x rows are `carried`, but its two rows new by decision 22 (cite a saved read-environment read, and the opt-in "read live now" add-on) are new 2.0 functions with no 1.x function to carry, so they stay `not yet` and the capability keeps its decision 22 status, `folded into the 2.0 read-environment (C124)`. Since C124 is now carried, should those two rows wait until after 2.0.0 with it (and count how for the cutover gate), or move to the 2.0 what-do-we-know skill (C135, alpha.29)?

One row question came up while the alpha.8 to alpha.19 work was checked:

- [C031](#c031-check-imported-sources-for-personal-data-and-secrets) Five rows are `dropped (decision 6, 2026-12-02)`: the four setup questions, the numbered flagged list, the one flagged-items card, unplaced items always asked, and the `review` and `auto-accept` modes. The starter built in 2.0.0-alpha.14 to alpha.19 does these things (`starter_items.py`, `starter_preview.py`): it lists flagged items with answers, asks unplaced items, and keeps a `review` or `auto-accept` policy set by setup questions. Does decision 6 still stand for the starter, or should those rows come back as `not yet` (or `ported`) under the starter?

## Capabilities

151 capabilities over 2,783 function rows: 2,759 for 1.x functions and 24 new by decision. By capability status: not yet 60, partial 51, folded 7, superseded 4, carried 29, dropped 0. By row status: ported 233, folded 25, superseded 35, dropped 33, carried 578, not yet 1,879 (22 of them new by decision).

Two columns tie each capability to the 2.0 full-path plan (revision of 2026-12-13):

- **Part** is the one plan part that builds the capability: `Part 0` (this ledger refresh), `alpha.20` (source import), `alpha.22` (ship), `alpha.23` (build), `alpha.24` (verify, fix, review), `alpha.25` (start a spec), `alpha.26` (spec walk and questions), `alpha.27` (plan and ready check), `alpha.28` (more ways in), `alpha.29` (design finish, look-up), `alpha.30` (install, update, help, Grok), or `carried` (carried over unchanged, ported after 2.0.0). alpha.21 and alpha.31 have no capability of their own. C149, C150 and C151, added for 1.220.0 to 1.230.0, take the part of the capability closest to them: C054, C097 and C148.
- **Record files** says whether the 1.x functions behind the capability read or write the 1.x record files that `import-1x` retires (build-progress, walk-progress, claims and todos): `reads`, `writes`, `reads and writes`, or `no`. It was found from the 1.x skill files and scripts the rows cite. A carried capability marked `no` can run unchanged under its new name; one that reads or writes them needs those files or their 2.0 views. No 1.x function reads or writes the todos files.

| ID | Area | Capability | 1.x skills | 2.0 home | Status | Part | Record files | Functions | Rows |
| --- | --- | --- | --- | --- | --- | --- | --- | ---: | --- |
| C001 | Kit rules | **Keep specs as the source of truth.** Specs, not chat, hold the truth; the layout always includes `docs/system/`; output stays in English; no app scaffolding unless asked. | `crav1-docs` | `crav1-2-link-to-spec` | `not yet` | alpha.25 | no | 7 | [rows](#c001-keep-specs-as-the-source-of-truth) |
| C002 | Kit rules | **Offer the six starters and give next steps only from the workflow order.** Name only the six startup commands and run none by naming them, keep one written order of commands, and ask help before suggesting more than one step. | `crav1-docs`, `crav1-existing-to-specs` | `crav1-2-help`, `crav1-2-ready-check` | `not yet` | alpha.30 | no | 14 | [rows](#c002-offer-the-six-starters-and-give-next-steps-only-from-the-workflow-order) |
| C003 | Kit rules | **Ask few questions, on plain cards with one closing yes.** Never ask what is settled, take choice words, batch questions, confirm all writes once, and keep cards short with the recommended option first. | `crav1-docs` | `crav1_2/cards.py`, `crav1_2/words.py`, `crav1-2-spec`, `crav1_2/cli.py` and 4 more | `partial` | alpha.27 | no | 30 | [rows](#c003-ask-few-questions-on-plain-cards-with-one-closing-yes) |
| C004 | Kit rules | **End every run with one Next or Run next block.** One shared ending shape: Run next with a reason, Waiting lines, Uncommitted line, and the ready-check and walk blocks. | `crav1-docs` | `crav1_2/ending.py`, `crav1_2/words.py`, `crav1-2-walk`, `crav1_2/ready_check.py` and 2 more | `partial` | alpha.27 | reads | 29 | [rows](#c004-end-every-run-with-one-next-or-run-next-block) |
| C005 | Kit rules | **Run kit scripts the same way on every host.** Pick the interpreter, force UTF-8, never pipe output, open other skills by file, and run only the scripts a skill names. | `crav1-docs` | `crav1-2-ready-check`, `crav1_2/paths.py`, `crav1-2-add-to-sot` | `partial` | alpha.30 | no | 17 | [rows](#c005-run-kit-scripts-the-same-way-on-every-host) |
| C006 | Kit rules | **Catch up by merging with nothing lost, never rebase or squash.** Pull with a merge, settle kit-file conflicts by rule, prove nothing was lost, and merge pull requests with a merge commit. | `crav1-finalize-commit`, `crav1-docs`, `crav1-build-walk` | `crav1_2/ship_git.py`, `crav1_2/ship_pr.py`, `crav1_2/host_write.py` | `partial` | alpha.22 | reads and writes | 19 | [rows](#c006-catch-up-by-merging-with-nothing-lost-never-rebase-or-squash) |
| C007 | Kit rules | **Find and read a pull request the same way in every PR skill.** Resolve which pull request from numbers, URLs or branches, read it read-only with `gh` or `az`, and never sign in or store a token. | `crav1-docs` | `crav1_2/ship_pr.py`, `crav1_2/host_write.py`, `crav1_2/host_read.py` and 1 more | `partial` | alpha.22 | reads | 11 | [rows](#c007-find-and-read-a-pull-request-the-same-way-in-every-pr-skill) |
| C008 | Kit rules | **Explain the method, layout and first steps in the kit docs.** The method, walkthroughs, kit glossary, docs index, skills list, file layout and marks reference. | `crav1-docs` | `crav1_2/templates/spec.md`, `crav1-2-help`, `crav1_2/ready_check.py` and 1 more | `partial` | alpha.30 | no | 21 | [rows](#c008-explain-the-method-layout-and-first-steps-in-the-kit-docs) |
| C009 | Start a slice | **Turn one sentence into a small slice with questions.** Restate the spark, pick greenfield or brownfield, propose the smallest slice, and ask up to seven questions with assumptions and a branch prompt in one turn. | `crav1-spark-to-spec` | `crav1-2-link-to-spec` | `not yet` | alpha.25 | no | 16 | [rows](#c009-turn-one-sentence-into-a-small-slice-with-questions) |
| C010 | Start a slice | **Write the first spec and seed system notes for a spark.** Seed a thin `docs/system/`, write the spec by the fill rules, add the feature index row and picture, and end with the gaps left. | `crav1-spark-to-spec` | `crav1_2/templates/`, `crav1-2-scenarios`, `crav1_2/ending.py` | `not yet` | alpha.25 | no | 24 | [rows](#c010-write-the-first-spec-and-seed-system-notes-for-a-spark) |
| C011 | Start a slice | **Turn a pile of ideas into a v0 with assumptions.** Restate intent, cluster ideas, propose v0 against later, number assumptions, and run a short architecture interview. | `crav1-ideas-to-spec` | none yet | `not yet` | alpha.28 | no | 12 | [rows](#c011-turn-a-pile-of-ideas-into-a-v0-with-assumptions) |
| C012 | Start a slice | **Write the first spec, system notes, diagrams and ADRs for an idea pile.** Branch first, seed a thin `docs/system/`, write the spec, diagrams and ADRs, and update the feature index and picture. | `crav1-ideas-to-spec` | `crav1_2/templates/`, `crav1-2-scenarios`, `crav1_2/ending.py` | `not yet` | alpha.28 | no | 21 | [rows](#c012-write-the-first-spec-system-notes-diagrams-and-adrs-for-an-idea-pile) |
| C013 | Start a slice | **Map a pile of notes and repos into features and repos.** Label each input intent or context, propose v0 against later, feature slugs, the repo map and bulk assumptions, and interview only mushy slugs. | `crav1-bundle-to-specs` | `crav1-2-add-to-sot` | `not yet` | alpha.28 | no | 13 | [rows](#c013-map-a-pile-of-notes-and-repos-into-features-and-repos) |
| C014 | Start a slice | **Write the system notes for a bundle.** Write landscape, repos, diagrams, cross-cutting ADRs and glossary once, then the feature index and picture. | `crav1-bundle-to-specs` | none yet | `not yet` | alpha.28 | no | 12 | [rows](#c014-write-the-system-notes-for-a-bundle) |
| C015 | Start a slice | **Write one spec per feature in parallel workers.** Launch one slice worker per ready slug, with fixed input and a status block, then report what is left. | `crav1-bundle-to-specs` | none yet | `not yet` | alpha.28 | no | 14 | [rows](#c015-write-one-spec-per-feature-in-parallel-workers) |
| C016 | Start a slice | **Start specs from existing repos.** Ask repos-only or repos-and-bundle and one spec or one per feature, skip what the message answers, and never read an unnamed checkout. | `crav1-existing-to-specs` | none yet | `not yet` | alpha.28 | no | 9 | [rows](#c016-start-specs-from-existing-repos) |
| C017 | Start a slice | **Write an architecture spec from repos.** Confirm what the code shows, accept or leave out guesses, and write the architecture spec, left-out list and system notes, adding only new lines on a re-read. | `crav1-existing-to-specs` | none yet | `not yet` | alpha.28 | no | 30 | [rows](#c017-write-an-architecture-spec-from-repos) |
| C018 | Start a slice | **Match a dump against existing code, one spec per slice.** Map each slice of a dump to done, partial or not in the code, seed the system notes, and write one spec per slice. | `crav1-existing-to-specs` | none yet | `not yet` | alpha.28 | no | 18 | [rows](#c018-match-a-dump-against-existing-code-one-spec-per-slice) |
| C019 | Start a slice | **Recheck repos against specs.** Find code no spec covers and spec claims whose code is gone, refresh the landscape list, and offer a card per gap. | `crav1-existing-to-specs` | none yet | `not yet` | alpha.28 | no | 18 | [rows](#c019-recheck-repos-against-specs) |
| C020 | Start a slice | **Offer a spec or feature branch while specifying.** Detect the default branch and offer `feat/` or `spec/` branches, never push, commit or reset. | `crav1-create-feature-branch` | `crav1-2-ship`, `crav1_2/ship_git.py` | `not yet` | alpha.22 | no | 11 | [rows](#c020-offer-a-spec-or-feature-branch-while-specifying) |
| C021 | Add new information | **Pick what kind of new information to add and route it.** Take a fact, dump, code change, meeting, mail, chat or PR reference; skip the question when the message shows the kind, and stop or point elsewhere when nothing fits. | `crav1-add-to-spec` | `crav1-2-add-to-sot`, `crav1_2/intake.py` | `partial` | alpha.25 | no | 10 | [rows](#c021-pick-what-kind-of-new-information-to-add-and-route-it) |
| C022 | Add new information | **Add a fact to a spec as a quoted, labelled line.** Quote new information word for word as `**New:**`, say what is already there, label inferred links, settle conflicting or newer sources, and check what it changes in the system notes and other specs. | `crav1-add-to-spec` | `crav1-2-link-to-spec` (item lines and finder rules, decision 1), `crav1-2-add-to-sot`, `crav1_2/paths.py` | `superseded by crav1-2-link-to-spec` | alpha.28 | no | 17 | [rows](#c022-add-a-fact-to-a-spec-as-a-quoted-labelled-line) |
| C023 | Add new information | **Link answers and asked marks to open questions.** Match an answer in new information to its open question as `Answered:`, record `Asked:` and `Pending:` marks, and list leftover open-state lines. | `crav1-add-to-spec`, `crav1-docs` | `crav1-2-link-to-spec`, `crav1-2-add-to-sot` | `not yet` | alpha.26 | no | 13 | [rows](#c023-link-answers-and-asked-marks-to-open-questions) |
| C024 | Add new information | **Take hand-offs from other skills into a spec.** Accept quotes handed over by read-environment, suggest-tests, Azure Boards sync and the meeting path, each with its own quote form. | `crav1-add-to-spec` | none yet | `not yet` | alpha.26 | no | 6 | [rows](#c024-take-hand-offs-from-other-skills-into-a-spec) |
| C025 | Add new information | **Sort a pile of notes, tickets and docs onto many specs.** Sort a later pile into belongs-here, already-there and fits-nothing, confirm the sort once, and update the glossary and picture. | `crav1-add-to-spec` | planned: `crav1-2-link-to-spec` finder proposes the spec per item (decision 2), `crav1-2-add-to-sot`, `crav1_2/quotes.py` | `folded into crav1-2-link-to-spec` | alpha.28 | no | 12 | [rows](#c025-sort-a-pile-of-notes-tickets-and-docs-onto-many-specs) |
| C026 | Add new information | **Turn meeting minutes or a transcript into spec items.** Extract items from minutes, a mail thread or a chat, match each to specs, and ask keep, later, leave or dismiss one by one. | `crav1-add-to-spec` | `crav1-2-add-to-sot` `meeting` plus `crav1-2-link-to-spec` cards (decision 3), `agents`, `crav1-2-ready-check` | `superseded by crav1-2-add-to-sot` | alpha.28 | reads | 20 | [rows](#c026-turn-meeting-minutes-or-a-transcript-into-spec-items) |
| C027 | Add new information | **Bring a commit, branch or pull request onto specs.** Read a code change against its fork point, sort it onto specs, and write a code-change note without repeating commits already imported. | `crav1-add-to-spec` | planned: `code-change` kind in `crav1-2-add-to-sot` (decision 4); `crav1_2/source_scan.py` (import of source changes) | `folded into crav1-2-add-to-sot` | alpha.28 | no | 6 | [rows](#c027-bring-a-commit-branch-or-pull-request-onto-specs) |
| C028 | Add new information | **Read a pull request and its threads into a PR note.** Write one note per pull request with its description, comment threads and a PR record of points, and take its candidate points into specs. | `crav1-add-to-spec`, `crav1-docs` | `crav1_2/pr_capture.py` (`add-to-sot from-pr`, under the existing `document` and `chat` kinds, no `pr` kind), `crav1_2/host_read.py`; planned: PR record events (decision 4) | `folded into crav1-2-add-to-sot` | alpha.28 | no | 20 | [rows](#c028-read-a-pull-request-and-its-threads-into-a-pr-note) |
| C029 | Add new information | **Sweep every repo's branches and pull requests into specs.** Inventory unmerged branches and open or merged pull requests per repo, take each through the add-to-spec note path within a time budget, and write spec lines only after a yes. | `crav1-update-specs-from-changes-and-prs` | planned: 2.0 sweep over `crav1-2-add-to-sot` (decision 4); `crav1_2/source_apply.py` | `partial` | alpha.28 | reads and writes | 54 | [rows](#c029-sweep-every-repos-branches-and-pull-requests-into-specs) |
| C030 | Add new information | **Keep an imported source as its own folder.** Store a mail, transcript, document or image once under `docs/sources/` with a README, convert it to text, and handle images and binaries. | `crav1-add-to-spec`, `crav1-bundle-to-specs`, `crav1-docs`, `crav1-existing-to-specs` | `crav1-2-add-to-sot` (text copies, location record, re-read; decision 5), `crav1-2-link-to-spec` | `folded into crav1-2-add-to-sot` | alpha.20 | no | 40 | [rows](#c030-keep-an-imported-source-as-its-own-folder) |
| C031 | Add new information | **Check imported sources for personal data and secrets.** Redact secrets always; flag personal data under a transfer data policy rule and ask keep or redact. | `crav1-add-to-spec`, `crav1-docs`, `crav1-show-or-ask-open-questions`, `crav1-bundle-to-specs`, `crav1-review-pr` | `crav1_2/redact.py` (secrets always; data policy on by default, decision 6), `crav1_2/settings.py` (`data_policy`), `crav1-2-add-to-sot` | `partial` | alpha.20 | no | 27 | [rows](#c031-check-imported-sources-for-personal-data-and-secrets) |
| C032 | Add new information | **Keep one full note per input.** Write every input as a dated note under `docs/notes/` with `used_by`, `Full source:` links and generated indexes. | `crav1-add-to-spec`, `crav1-docs`, `crav1-bundle-to-specs`, `crav1-existing-to-specs`, `crav1-ideas-to-spec`, `crav1-spark-to-spec`, `crav1-tighten-spec` | `crav1-2-add-to-sot` notes in `sot/<date-slug>/note.md`, `crav1-2-link-to-spec`, `crav1_2/views.py` and 3 more; `note.marked` events for `used_by`, `later_for`, `waiting_for` in `crav1_2/add_to_sot.py` (decision 7) | `superseded by crav1-2-add-to-sot` | alpha.20 | no | 23 | [rows](#c032-keep-one-full-note-per-input) |
| C033 | Add new information | **Mark research stale and clear it when it is updated.** Compare new information with `docs/research/`, mark a note stale after a yes, draft a revisit request, and clear or narrow the mark when the note is updated. | `crav1-add-to-spec`, `crav1-refresh-system-notes`, `crav1-docs`, `crav1-resolve-open-questions` | none yet | `not yet` | alpha.28 | no | 18 | [rows](#c033-mark-research-stale-and-clear-it-when-it-is-updated) |
| C034 | Add new information | **Track which branch and commit each spec was synced from.** Keep `Synced at` and Match `Branch:` lines merge-safe, report branch state and promotion, and sweep every open branch with new commits. | `crav1-add-to-spec`, `crav1-refresh-system-notes`, `crav1-docs`, `crav1-open-pr` | `crav1_2/source_scan.py`, `crav1_2/source_apply.py`, `crav1_2/slice_read.py` and 3 more | `not yet` | Part 0 | no | 21 | [rows](#c034-track-which-branch-and-commit-each-spec-was-synced-from) |
| C035 | Add new information | **Take in commits merged since the last sync.** After a merge, check each `Synced at` branch for newly merged commits and offer one take-in card. | `crav1-add-to-spec`, `crav1-update-specs-from-changes-and-prs`, `crav1-build-walk`, `crav1-merge-pr`, `crav1-pr-status`, `crav1-tighten-and-plan-ready-to-build` | `crav1_2/source_scan.py`, `crav1_2/source_apply.py` | `partial` | Part 0 | no | 9 | [rows](#c035-take-in-commits-merged-since-the-last-sync) |
| C036 | Add new information | **Report the state of a spec's branches.** Say which work branches and sub-branches are merged, gone, rewritten or reverted. | `crav1-help`, `crav1-merge-pr`, `crav1-tasks-ready-to-build`, `crav1-verify-build-against-spec`, `crav1-add-to-spec` | none yet | `not yet` | alpha.28 | no | 10 | [rows](#c036-report-the-state-of-a-specs-branches) |
| C037 | Add new information | **Migrate 1.x files to the merge-safe and month-folder formats.** One-time rewrites of older note, spec and PR-record formats, with a dry run and a nothing-lost check. | `crav1-add-to-spec` | planned: 1.x-to-2.0 move step (decision 8); the 1.x migrations are dropped | `not yet` | alpha.30 | no | 6 | [rows](#c037-migrate-1x-files-to-the-merge-safe-and-month-folder-formats) |
| C038 | Add new information | **End an add-to-spec run and restamp the walk.** Report what was written, name the next step, and restamp a walk when only Match or trace lines changed. | `crav1-add-to-spec` | `crav1_2/ending.py` | `not yet` | alpha.28 | reads and writes | 7 | [rows](#c038-end-an-add-to-spec-run-and-restamp-the-walk) |
| C039 | Specify | **Walk spec issues one at a time.** List sharp issues in the spec, walk them on cards or in a batch, patch only what the pick allows, and say when the spec is tight enough. | `crav1-tighten-spec` | `crav1-2-scenarios`, `crav1_2/lint.py`, `crav1_2/cards.py` and 1 more | `not yet` | alpha.26 | no | 28 | [rows](#c039-walk-spec-issues-one-at-a-time) |
| C040 | Specify | **Check the spec against the committed code.** Read the code on the spec's repo and branch, and raise one issue per disagreement or gone branch. | `crav1-tighten-spec` | none yet | `not yet` | alpha.26 | no | 14 | [rows](#c040-check-the-spec-against-the-committed-code) |
| C041 | Specify | **Fix spec issues from a fixed catalog of patches.** Make a line testable, cut from v0, move to a constraint or ADR, add a missing path, keep, ask, or sync a diagram. | `crav1-tighten-spec` | `crav1-2-link-to-spec`, `crav1-2-scenarios` | `not yet` | alpha.26 | no | 11 | [rows](#c041-fix-spec-issues-from-a-fixed-catalog-of-patches) |
| C042 | Specify | **Tick acceptance boxes only from passing verify rows.** Tick a spec acceptance box only when a verify row proves it, and never from verify itself. | `crav1-tighten-spec`, `crav1-tighten-and-plan-ready-to-build`, `crav1-verify-build-against-spec` | `crav1_2/verify.py` (`verify tick-acceptance`), `crav1-2-verify` | `partial` | alpha.24 | no | 5 | [rows](#c042-tick-acceptance-boxes-only-from-passing-verify-rows) |
| C043 | Specify | **Walk open questions one card at a time.** List open questions, show one card with real options and keep open, and patch nothing until the user picks. | `crav1-resolve-open-questions` | `crav1-2-link-to-spec`, `crav1-2-ready-check`, `crav1_2/refs.py` | `not yet` | alpha.26 | no | 22 | [rows](#c043-walk-open-questions-one-card-at-a-time) |
| C044 | Specify | **Fold an answer into the right place in the spec.** Write a decision into requirements, constraints, an ADR or non-goals, fix what it makes stale, and recap each patch. | `crav1-resolve-open-questions` | `crav1-2-link-to-spec`, `crav1_2/paths.py` | `not yet` | alpha.26 | no | 15 | [rows](#c044-fold-an-answer-into-the-right-place-in-the-spec) |
| C045 | Specify | **Settle conflicting quotes.** Write a `**Conflict:**` line instead of overwriting, show both sides, and settle it keeping both sources. | `crav1-resolve-open-questions`, `crav1-add-to-spec` | `crav1-2-link-to-spec` | `not yet` | alpha.26 | no | 7 | [rows](#c045-settle-conflicting-quotes) |
| C046 | Specify | **Record a person's yes on an approval item.** Create approval items that hold tasks, record `Approved:` lines with source and quote after a yes, and clear them on a material change. | `crav1-record-approval`, `crav1-tasks-ready-to-build`, `crav1-build-tasks`, `crav1-plan-from-spec`, `crav1-add-to-spec`, `crav1-docs` | `crav1_2/slice_read.py` | `partial` | alpha.26 | no | 38 | [rows](#c046-record-a-persons-yes-on-an-approval-item) |
| C047 | Specify | **Apply a filled-in playbook report back to the specs.** Read answers and changes from a filled report, sort new, settled and conflicting, confirm once, keep a copy under `docs/playbooks/`, also as the spec walk's first step. | `crav1-resolve-open-questions`, `crav1-tighten-and-plan-ready-to-build` | none yet | `carried` | carried | reads and writes | 29 | [rows](#c047-apply-a-filled-in-playbook-report-back-to-the-specs) |
| C048 | Specify | **Keep the system picture current.** Add new parts and connections to the short description, diagram and connections list without rewriting, and offer a refresh when something changed. | `crav1-refresh-system-notes`, `crav1-add-to-spec`, `crav1-build-features`, `crav1-fix-bug`, `crav1-fix-build-gaps`, `crav1-read-environment` | `crav1_2/system_notes.py` (one writer for the system notes under `sot/system/`; `add-to-sot system-picture` writes the picture page) (decision 9) | `partial` | alpha.22 | no | 21 | [rows](#c048-keep-the-system-picture-current) |
| C049 | Specify | **Suggest missing tests for one piece of code.** Read one area and its tests, suggest one check per real way to break it, and keep, leave or dismiss each into the spec. | `crav1-suggest-tests-for-code` | none yet | `carried` | carried | no | 22 | [rows](#c049-suggest-missing-tests-for-one-piece-of-code) |
| C050 | Specify | **Export a spec to EARS, BDD, OpenSpec, YAML, JSON or BMAD.** Write only the requested formats under `export/`, add nothing that is not in the spec, and keep ids stable. | `crav1-export-spec`, `crav1-ideas-to-spec`, `crav1-bundle-to-specs` | planned: 2.0 export of EARS, OpenSpec, YAML, JSON and BMAD, on request; BDD dropped, scenarios stay in `crav1-2-scenarios` (decision 10) | `carried` | carried | no | 24 | [rows](#c050-export-a-spec-to-ears-bdd-openspec-yaml-json-or-bmad) |
| C051 | Specify | **Retire, merge or convert a spec without deleting it.** Move a finished spec to `retired/`, merge it into another, or turn it into a note, leaving a `Moved:` pointer and listing links to fix. | `crav1-retire-spec` | none yet | `carried` | carried | no | 23 | [rows](#c051-retire-merge-or-convert-a-spec-without-deleting-it) |
| C052 | Specify | **Park a spec and pick it up again.** Mark a spec `Parked:` so other skills skip it, save notes for it, and fold the waiting notes back in on un-park. | `crav1-retire-spec` | none yet | `not yet` | alpha.26 | no | 8 | [rows](#c052-park-a-spec-and-pick-it-up-again) |
| C053 | Open questions | **Show every open question and its marks.** List open questions per spec with asked, pending and answered marks, approval items and counts per person. | `crav1-show-or-ask-open-questions` | `crav1-2-ready-check`, `crav1-2-show-sot` | `not yet` | alpha.26 | no | 14 | [rows](#c053-show-every-open-question-and-its-marks) |
| C054 | Open questions | **Draft questions for a person as a mail, agenda or chat.** Gather every fitting question, draft it in the chosen form with no kit words, and record `Asked:` or `Pending:` after. | `crav1-show-or-ask-open-questions` | `crav1-2-link-to-spec`, `crav1_2/paths.py` | `not yet` | alpha.28 | no | 33 | [rows](#c054-draft-questions-for-a-person-as-a-mail-agenda-or-chat) |
| C055 | Open questions | **Draft a research request and track it.** Draft a self-contained research request for one question, mark it pending, and take the note back through add-to-spec. | `crav1-show-or-ask-open-questions`, `crav1-docs` | `crav1-2-add-to-sot` | `carried` | carried | no | 6 | [rows](#c055-draft-a-research-request-and-track-it) |
| C056 | Design | **Run an architecture design session on a topic.** Open, resume, prepare, park and end a design topic, with a status screen that names who is waited on. | `crav1-design-architecture` | `crav1_2/design.py`, `crav1_2/design_views.py` | `not yet` | alpha.29 | no | 25 | [rows](#c056-run-an-architecture-design-session-on-a-topic) |
| C057 | Design | **Shape a design: rival designs, stages, goal changes and linked topics.** Fan out competing designs, split the end state into stages, change the goal with a log, and build a topic on a settled base. | `crav1-design-architecture` | `crav1_2/design.py`, `crav1_2/design_views.py` | `not yet` | alpha.29 | no | 14 | [rows](#c057-shape-a-design-rival-designs-stages-goal-changes-and-linked-topics) |
| C058 | Design | **Decide design questions one at a time and settle them as draft ADRs.** Read the facts, show options on decision cards, record questions and research, and settle a choice as a draft ADR and diagram. | `crav1-design-architecture` | `crav1_2/design.py`, `crav1_2/design_goahead.py` | `partial` | alpha.29 | no | 27 | [rows](#c058-decide-design-questions-one-at-a-time-and-settle-them-as-draft-adrs) |
| C059 | Design | **Go ahead with the chosen design.** Review the chosen design, then copy its end state, stages, questions and ADRs into the architecture spec and `docs/system/adr/`. | `crav1-design-architecture` | `crav1_2/design_goahead.py` | `partial` | alpha.29 | no | 7 | [rows](#c059-go-ahead-with-the-chosen-design) |
| C060 | Design | **Keep a design on its own branch, committed and caught up.** Create and check the `design/<topic>` branch, merge the base in, commit the topic folder, and print the design ending. | `crav1-design-architecture` | `crav1_2/design.py`, `crav1_2/design_goahead.py` | `not yet` | alpha.29 | no | 13 | [rows](#c060-keep-a-design-on-its-own-branch-committed-and-caught-up) |
| C061 | Design | **Review architecture with an independent critic.** Separate requirements, decisions and hunches, check ADRs and diagrams, and list numbered issues for tighten-spec. | `crav1-review-architecture` | `agents`, `crav1_2/scenarios.py` | `not yet` | alpha.29 | no | 12 | [rows](#c061-review-architecture-with-an-independent-critic) |
| C062 | Design | **Review security for the system, a spec or a change.** Read trust, data and attack surface, show numbered findings with a plain check, and write them after one confirm. | `crav1-review-security` | none yet | `not yet` | alpha.29 | no | 24 | [rows](#c062-review-security-for-the-system-a-spec-or-a-change) |
| C063 | Design | **Decide whether a slice needs a UI and describe its screens.** Say `no`, `unclear` or `yes` for a UI step, then write screens, states, UI checks and design tokens in Markdown, with an optional mock that must match. | `crav1-design-ui` | none yet | `carried` | carried | no | 23 | [rows](#c063-decide-whether-a-slice-needs-a-ui-and-describe-its-screens) |
| C064 | Design | **Get screens signed off and plan only signed-off screens.** Track each screen's sign-off, clear it on a material change, stop planning a UI slice with no sign-off, and give each signed-off UI check a task. | `crav1-design-ui`, `crav1-plan-from-spec` | none yet | `carried` | carried | no | 16 | [rows](#c064-get-screens-signed-off-and-plan-only-signed-off-screens) |
| C065 | Design | **Model data for an area with scope, gap questions and staged approvals.** Read the docs first, confirm scope, ask gap questions, approve the business model and then the physical design, and link the model from the spec. | `crav1-model-data` | none yet | `carried` | carried | no | 25 | [rows](#c065-model-data-for-an-area-with-scope-gap-questions-and-staged-approvals) |
| C066 | Design | **Record data model decisions with evidence, checks and drift.** Keep evidence, fit and approval apart, catch common modelling mistakes with examples, pin sources and find drift. | `crav1-model-data` | none yet | `carried` | carried | no | 24 | [rows](#c066-record-data-model-decisions-with-evidence-checks-and-drift) |
| C067 | Design | **Model data automatically within a time and pass budget.** Run proposal passes under a budget, stop on stable, stall, cycle, time or passes, and never approve on its own. | `crav1-model-data` | none yet | `carried` | carried | no | 13 | [rows](#c067-model-data-automatically-within-a-time-and-pass-budget) |
| C068 | Plan | **Check that a spec is ready to plan.** Stop without a primary user, v0 and non-goals or with blocking questions, list stale research, and refuse code. | `crav1-plan-from-spec` | `crav1-2-ready-check` | `not yet` | alpha.27 | no | 10 | [rows](#c068-check-that-a-spec-is-ready-to-plan) |
| C069 | Plan | **Plan around pieces that are already built.** Read the work branches without checkout, mark pieces already there, and offer finish, add a test or leave for each built piece. | `crav1-plan-from-spec` | none yet | `not yet` | alpha.27 | no | 12 | [rows](#c069-plan-around-pieces-that-are-already-built) |
| C070 | Plan | **Write `plan.md` and `tasks.md` with a trace, then recap.** Write constraints, approach, files, a requirements trace, risks and one task line per piece of work, then recap what was written and name the next step. | `crav1-plan-from-spec` | `crav1_2/slice_read.py`, `crav1-2-ready-check`, `crav1_2/branch_map.py` and 2 more | `not yet` | alpha.27 | reads | 25 | [rows](#c070-write-planmd-and-tasksmd-with-a-trace-then-recap) |
| C071 | Plan | **Choose the checks each task needs.** Name the linter, pick verify kinds, add regression and security checks, and keep prod checks read-only. | `crav1-plan-from-spec` | none yet | `not yet` | alpha.27 | no | 12 | [rows](#c071-choose-the-checks-each-task-needs) |
| C072 | Plan | **Record dependencies between tasks and pull requests.** Write `(after:)` marks, find dependency and branch loops, and hold a task for a release. | `crav1-tasks-ready-to-build`, `crav1-plan-from-spec` | `crav1_2/ready_check.py`, `crav1_2/slice_read.py`, `crav1_2/branch_map.py` | `partial` | alpha.27 | reads | 25 | [rows](#c072-record-dependencies-between-tasks-and-pull-requests) |
| C073 | Plan | **Say which tasks each open question holds.** Write one `Blocks:` line per kept-open question (tasks, none or whole slice) and treat a missing line as holding the slice. | `crav1-tasks-ready-to-build`, `crav1-plan-from-spec`, `crav1-resolve-open-questions`, `crav1-add-to-spec`, `crav1-docs` | `crav1_2/slice_read.py`, `crav1_2/holds.py`, `crav1_2/ready_check.py` and 2 more | `partial` | alpha.27 | reads | 29 | [rows](#c073-say-which-tasks-each-open-question-holds) |
| C074 | Plan | **Review a plan with an independent reviewer.** Run the plan reviewer on spec, plan and tasks, list numbered issues, and stamp `Reviewed:` with the open count. | `crav1-review-plan` | `agents`, `crav1-2-ready-check`, `crav1_2/slice_read.py` | `not yet` | alpha.27 | no | 24 | [rows](#c074-review-a-plan-with-an-independent-reviewer) |
| C075 | Plan | **Walk plan findings one at a time.** List plan issues from the review and the checks, walk them on cards or in a batch, and patch only plan and tasks. | `crav1-tighten-plan` | `crav1-2-ready-check`, `crav1_2/ready_check.py`, `crav1_2/branch_map.py` | `not yet` | alpha.27 | reads and writes | 42 | [rows](#c075-walk-plan-findings-one-at-a-time) |
| C076 | Plan | **Fix plan issues from a fixed catalog of patches.** Split tasks, add verify kinds, cases, regression, integration and security checks, fix the trace, loops and files, or send it to the spec. | `crav1-tighten-plan` | none yet | `not yet` | alpha.27 | reads | 15 | [rows](#c076-fix-plan-issues-from-a-fixed-catalog-of-patches) |
| C077 | Spec walk | **Walk a spec to ready-to-build, one step at a time.** Start or resume the guided walk, run its start checks, and never start Build. | `crav1-tighten-and-plan-ready-to-build` | planned: new 2.0 walk skill that ends with `crav1-2-ready-check` (decision 12) | `not yet` | alpha.26 | reads and writes | 12 | [rows](#c077-walk-a-spec-to-ready-to-build-one-step-at-a-time) |
| C078 | Spec walk | **Run review, tighten, resolve, extras, UI and plan inside the walk.** Step through architecture review, tighten-spec, resolve, optional extras, the UI step, the plan, holds and plan review. | `crav1-tighten-and-plan-ready-to-build` | none yet | `not yet` | alpha.26 | reads and writes | 24 | [rows](#c078-run-review-tighten-resolve-extras-ui-and-plan-inside-the-walk) |
| C079 | Spec walk | **Send a plan finding back to the spec and continue.** Jump back from a spec-tagged plan finding to the skill that owns it, record it, and rerun what changed. | `crav1-tighten-and-plan-ready-to-build` | `crav1_2/parts.py` | `not yet` | alpha.26 | reads and writes | 10 | [rows](#c079-send-a-plan-finding-back-to-the-spec-and-continue) |
| C080 | Spec walk | **Record each walk step and reopen only what changed.** Stamp each step with file versions, reopen only steps whose sections changed, and settle stamp-only conflicts. | `crav1-tighten-and-plan-ready-to-build`, `crav1-tighten-plan` | `crav1_2/parts.py`, `crav1_2/slice_read.py`; planned: walk step and reopen events from the new 2.0 walk skill (decision 13) | `partial` | alpha.26 | reads and writes | 29 | [rows](#c080-record-each-walk-step-and-reopen-only-what-changed) |
| C081 | Spec walk | **End the spec walk with the ready check.** Run the ready check inside the walk, record its result, and offer jump-back or waiting lines. | `crav1-tighten-and-plan-ready-to-build` | `crav1_2/ready_check.py`, `crav1-2-ready-check` | `partial` | alpha.26 | reads and writes | 27 | [rows](#c081-end-the-spec-walk-with-the-ready-check) |
| C082 | Ready check | **Check which tasks are ready to build and name the next step.** Run the ready check for one spec or all specs, then lead with catch-up steps, one block per ready branch, held tasks and waiting lines. | `crav1-tasks-ready-to-build` | `crav1-2-ready-check`, `crav1_2/ready_check.py`, `crav1_2/ending.py` | `partial` | alpha.27 | reads and writes | 29 | [rows](#c082-check-which-tasks-are-ready-to-build-and-name-the-next-step) |
| C083 | Ready check | **Decide each task's state and the ready result.** Sort every task into ready, waiting, blocked, needs verify or done, count them, and give ready, ready-partial or not-ready. | `crav1-tasks-ready-to-build` | `crav1_2/ready_check.py`, `crav1_2/slice_read.py` | `partial` | alpha.27 | reads | 20 | [rows](#c083-decide-each-tasks-state-and-the-ready-result) |
| C084 | Ready check | **Know which pull requests must merge, and in what order.** Hold tasks that wait on a pull request, find its owner from the host, and list the merges in order. | `crav1-tasks-ready-to-build` | `crav1_2/ready_check.py`, `crav1_2/slice_read.py`; planned: merge and owner events from the 2.0 walk and PR skills, opt-in live lookup (decision 15) | `partial` | alpha.22 | reads and writes | 16 | [rows](#c084-know-which-pull-requests-must-merge-and-in-what-order) |
| C085 | Ready check | **Draw the build map of branches and waves.** Write `build-map.md` with tasks grouped onto branches in waves, a flowchart and overlap lines, and open it in the browser. | `crav1-tasks-ready-to-build` | `crav1_2/branch_map.py`; planned: map command that writes `build-map.md` on request (decision 16) | `partial` | alpha.23 | reads | 16 | [rows](#c085-draw-the-build-map-of-branches-and-waves) |
| C086 | Build | **Pick a spec and the tasks to build, and set up the run.** Find the spec, list ready tasks in dependency order, take one task, a range or all tasks, and set the commit style and tool approvals once. | `crav1-build-tasks`, `crav1-docs` | `crav1_2/build_plan.py`, `crav1-2-build`, `crav1-2-ready-check`, `crav1_2/ready_check.py` | `partial` | alpha.23 | reads and writes | 20 | [rows](#c086-pick-a-spec-and-the-tasks-to-build-and-set-up-the-run) |
| C087 | Build | **Build each task in its own worker.** Implement, test, tick and commit one task per worker, return a status block, and handle needs-fix, needs-yes and blocked results. | `crav1-build-tasks` | `crav1-2-build`, `crav1-2-build-task-agent`, `crav1_2/build_results.py` | `not yet` | alpha.23 | reads and writes | 22 | [rows](#c087-build-each-task-in-its-own-worker) |
| C088 | Build | **Build several specs in a row on one board.** Queue ready specs, run each spec's tasks in order on its own branch, and handle each status with choice words. | `crav1-build-features` | planned: 2.0 branch run, one per spec branch (C096); build-tasks keeps one task or a range (decision 17) | `folded into the 2.0 branch run (C096)` | alpha.23 | reads and writes | 23 | [rows](#c088-build-several-specs-in-a-row-on-one-board) |
| C089 | Build | **Keep implementation code off base branches.** Offer a work branch before any code, stop on a base branch, and check before every edit and commit. | `crav1-create-feature-branch`, `crav1-build-tasks`, `crav1-build-features`, `crav1-docs` | `crav1_2/ship_git.py` | `not yet` | alpha.22 | no | 18 | [rows](#c089-keep-implementation-code-off-base-branches) |
| C090 | Build | **Pick the right branch for each task.** Recommend a branch per task from the build map, check it out or create it, and record a different pick. | `crav1-create-feature-branch`, `crav1-build-tasks`, `crav1-build-features`, `crav1-build-walk` | `crav1_2/branch_map.py` | `not yet` | alpha.23 | reads | 18 | [rows](#c090-pick-the-right-branch-for-each-task) |
| C091 | Build walk | **Walk one task or a whole branch, with choice words and resume.** Start the walk from a task, branch or no argument, read the state from files, and resume from the progress file. | `crav1-build-walk` | `crav1-2-build`, `crav1_2/build_plan.py`, `crav1_2/claims.py`, `crav1-2-ready-check`, `crav1_2/ready_check.py`, `crav1_2/slice_read.py` | `partial` | alpha.23 | reads | 15 | [rows](#c091-walk-one-task-or-a-whole-branch-with-choice-words-and-resume) |
| C092 | Build walk | **Keep the specs repo and code branch caught up during a walk.** Fetch before reading, catch up by merge never rebase, and settle and push the walk's files at the end. | `crav1-build-walk` | `crav1_2/ship_git.py`, `crav1_2/slice_read.py` | `partial` | alpha.22 | reads and writes | 15 | [rows](#c092-keep-the-specs-repo-and-code-branch-caught-up-during-a-walk) |
| C093 | Build walk | **Step the walk through commit, pull request, merge and tick.** Show one card per step, record each step in the progress file, and settle progress-file conflicts. | `crav1-build-walk` | `crav1_2/build_results.py`, `crav1-2-build` | `partial` | alpha.23 | reads and writes | 23 | [rows](#c093-step-the-walk-through-commit-pull-request-merge-and-tick) |
| C094 | Build walk | **Build on another person's branch.** Detect another owner, offer switch or own, and comment instead of opening, merging or editing their pull request. | `crav1-build-walk` | `crav1_2/build_plan.py`, `crav1_2/build_results.py`, `crav1-2-build` | `partial` | alpha.23 | reads and writes | 10 | [rows](#c094-build-on-another-persons-branch) |
| C095 | Build walk | **Claim tasks so two people do not build the same one.** Write, warn on, release and prune claim lines in `claims.md`, and hold a claimed task in the ready check. | `crav1-build-walk`, `crav1-tasks-ready-to-build`, `crav1-tighten-and-plan-ready-to-build`, `crav1-plan-from-spec`, `crav1-merge-pr`, `crav1-tighten-plan` | `crav1_2/claims.py`, `crav1_2/build_plan.py`, `crav1_2/sot_views.py`, `crav1_2/ready_check.py`: claim events in `.crav1-2/events.jsonl`, `claims.md` as a view, `merge=union` (decision 18) | `partial` | alpha.23 | reads and writes | 26 | [rows](#c095-claim-tasks-so-two-people-do-not-build-the-same-one) |
| C096 | Build walk | **Run every open task on a branch in one go.** Plan, start, guard, record and resume a whole-branch run, stopping only at real stops and before the merge. | `crav1-build-walk` | `crav1-2-build`, `crav1_2/build_plan.py`, `crav1_2/claims.py`, `crav1_2/branch_map.py` | `partial` | alpha.23 | reads and writes | 17 | [rows](#c096-run-every-open-task-on-a-branch-in-one-go) |
| C097 | Build walk | **Run a live task only after a recorded yes.** Dry-run a runs-live script, ask for the live yes, stamp it on the task, and hold it for an unapproved item. | `crav1-build-walk` | `crav1_2/build_live.py`, `crav1-2-build` | `partial` | alpha.23 | no | 5 | [rows](#c097-run-a-live-task-only-after-a-recorded-yes) |
| C098 | Build walk | **End a walk with Run next and Waiting lines.** Print the script ending as-is, with one entry per ready branch and Waiting lines that name who and why. | `crav1-build-walk` | `crav1_2/build_plan.py`, `crav1-2-build`, `crav1_2/ready_check.py`, `crav1_2/slice_read.py`, `crav1-2-ready-check` | `partial` | alpha.23 | reads | 22 | [rows](#c098-end-a-walk-with-run-next-and-waiting-lines) |
| C099 | Verify and fix | **Verify a build against its spec, task by task.** Classify each task with evidence a stranger could rerun, list acceptance with no task, write `verify.md`, and handle work verified on an unmerged branch. | `crav1-verify-build-against-spec` | `crav1_2/verify.py`, `crav1_2/spec_views.py`, `crav1-2-verify` | `partial` | alpha.24 | reads and writes | 30 | [rows](#c099-verify-a-build-against-its-spec-task-by-task) |
| C100 | Verify and fix | **Prepare the live host and test dependencies before verifying.** Refresh the live host, check test dependencies, and ask start, skip or stop for each missing one. | `crav1-verify-build-against-spec` | `crav1_2/verify_deps.py`, `crav1-2-verify` | `partial` | alpha.24 | no | 10 | [rows](#c100-prepare-the-live-host-and-test-dependencies-before-verifying) |
| C101 | Verify and fix | **Reply after verify with the next step.** Print the brief verify reply and name fix, build, plan, tighten, open-pr or nothing next. | `crav1-verify-build-against-spec` | `crav1_2/verify.py` (`verify next`) | `partial` | alpha.24 | reads | 12 | [rows](#c101-reply-after-verify-with-the-next-step) |
| C102 | Verify and fix | **Run an exploratory test of a built slice.** Use the slice in a careful pass and a random pass of the same length, record bugs as found, and write `explore.md`. | `crav1-run-exploratory-test` | none yet | `carried` | carried | no | 18 | [rows](#c102-run-an-exploratory-test-of-a-built-slice) |
| C103 | Verify and fix | **Fix verify gaps one at a time with the smallest fix.** Queue failed and unverified rows from the verify report or a live site, fix the next one, rerun its evidence, and log it. | `crav1-fix-build-gaps` | `crav1_2/verify_fix.py` (`verify fix`), `crav1-2-verify` | `partial` | alpha.24 | no | 24 | [rows](#c103-fix-verify-gaps-one-at-a-time-with-the-smallest-fix) |
| C104 | Verify and fix | **Classify a real bug and name its lane.** Take one named bug, decide whether it is a spec, plan, code or host-setting miss, and name the command for that lane without running it. | `crav1-fix-bug` | `crav1_2/verify_fix.py` (`verify bug`), `crav1-2-verify` | `partial` | alpha.24 | no | 30 | [rows](#c104-classify-a-real-bug-and-name-its-lane) |
| C105 | Commit and pull requests | **Draft a commit message in the house style.** Draft first, in the CRAV1 or git-log style, persist the style choice, then offer commit, copy, change or stop. | `crav1-finalize-commit` | `crav1-2-ship` | `not yet` | alpha.22 | no | 21 | [rows](#c105-draft-a-commit-message-in-the-house-style) |
| C106 | Commit and pull requests | **Commit and push safely, then name the next step.** Commit staged files, guard base branches, push only on `commit-push`, check task state, and end with the right next step. | `crav1-finalize-commit` | `crav1_2/ship_git.py` | `partial` | alpha.22 | reads | 17 | [rows](#c106-commit-and-push-safely-then-name-the-next-step) |
| C107 | Commit and pull requests | **Mention the work item in a commit message.** Find the work item for the slice and append `#<id>` or `AB#<id>` by remote, or offer to record one. | `crav1-finalize-commit` | `crav1_2/ship_git.py` | `partial` | alpha.22 | reads and writes | 11 | [rows](#c107-mention-the-work-item-in-a-commit-message) |
| C108 | Commit and pull requests | **Strip tool attribution trailers from commits.** Strip known tool trailers once, offer a commit-msg hook per repo, and list each tool's off switch. | `crav1-finalize-commit` | `crav1_2/ship_git.py` | `partial` | alpha.22 | no | 9 | [rows](#c108-strip-tool-attribution-trailers-from-commits) |
| C109 | Commit and pull requests | **Draft a pull request from the spec, tasks and verify report.** Pick the base, check the tree, and draft a title and body with tasks, verified line, risks and work item. | `crav1-open-pr` | `crav1_2/ship_pr.py` | `partial` | alpha.22 | reads | 19 | [rows](#c109-draft-a-pull-request-from-the-spec-tasks-and-verify-report) |
| C110 | Commit and pull requests | **Push and open the pull request, or update the existing one.** Push after a yes, open the pull request on GitHub or Azure DevOps, or update or comment on an existing one, never force-push. | `crav1-open-pr` | `crav1_2/ship_git.py`, `crav1_2/ship_pr.py`, `crav1_2/host_write.py` | `partial` | alpha.22 | reads and writes | 22 | [rows](#c110-push-and-open-the-pull-request-or-update-the-existing-one) |
| C111 | Commit and pull requests | **Read a pull request's threads and report where it stands.** Classify every point in every thread as done, agreed, declined, open or waiting, print the verdict and Ready line, and draft replies and status changes. | `crav1-pr-status` | `crav1_2/review_threads.py`, `crav1_2/host_read.py`, `crav1-2-review-pr` | `partial` | alpha.24 | reads and writes | 44 | [rows](#c111-read-a-pull-requests-threads-and-report-where-it-stands) |
| C112 | Commit and pull requests | **Pick and read a pull request to review.** Resolve the pull request, read it read-only from GitHub or Azure DevOps, find its spec repo, and handle branches, other repos and work outside the kit. | `crav1-review-pr` | `crav1_2/review.py`, `crav1_2/review_post.py`, `crav1_2/review_threads.py`, `crav1_2/host_read.py`, `crav1-2-review-pr` | `partial` | alpha.24 | reads | 29 | [rows](#c112-pick-and-read-a-pull-request-to-review) |
| C113 | Commit and pull requests | **Review a pull request against its spec, plan and verify report.** Check spec, plan, verify, body, linter and secrets, raise bugs, tests and questions, and give a verdict and lane per miss. | `crav1-review-pr` | `crav1_2/review.py`, `crav1_2/review_post.py`, `crav1-2-review-pr` | `partial` | alpha.24 | reads and writes | 19 | [rows](#c113-review-a-pull-request-against-its-spec-plan-and-verify-report) |
| C114 | Commit and pull requests | **Post a review and record what was posted.** Offer to post with a vote, compare the posted text with the draft, and keep the comment and kit record in the PR note. | `crav1-review-pr` | `crav1_2/review_post.py`, `crav1-2-review-pr` | `partial` | alpha.24 | no | 23 | [rows](#c114-post-a-review-and-record-what-was-posted) |
| C115 | Commit and pull requests | **Re-review only what changed since the last review.** Read commits since the recorded SHA, mark earlier points done or check it, and reply in the old threads. | `crav1-review-pr` | `crav1_2/review_post.py`, `crav1-2-review-pr` | `partial` | alpha.24 | no | 12 | [rows](#c115-re-review-only-what-changed-since-the-last-review) |
| C116 | Commit and pull requests | **Work review threads waiting on the author.** Plan fix, skip, pushback or decision per thread, commit each fix, and post replies only after a yes. | `crav1-review-pr` | `crav1_2/review_threads.py`, `crav1-2-review-pr` | `partial` | alpha.24 | no | 13 | [rows](#c116-work-review-threads-waiting-on-the-author) |
| C117 | Commit and pull requests | **Merge a named pull request with a merge commit.** Merge only a named, open pull request whose required checks and PR record pass, on GitHub or Azure DevOps, never squash, rebase or bypass. | `crav1-merge-pr` | `crav1_2/host_write.py`, `crav1_2/ship_pr.py`, `crav1_2/host_read.py` | `partial` | alpha.22 | reads and writes | 30 | [rows](#c117-merge-a-named-pull-request-with-a-merge-commit) |
| C118 | Commit and pull requests | **Tidy up after a merge.** Report the merge, fast-forward the local target, delete or keep the branch, update the PR record, prune claims and report the spec's branches. | `crav1-merge-pr` | `crav1_2/ship_pr.py` | `partial` | alpha.22 | reads and writes | 10 | [rows](#c118-tidy-up-after-a-merge) |
| C119 | Azure Boards | **Choose a Boards sync and find where work items go.** Pick one of five syncs by card or word, find the org and project, and record a work item home per repo. | `crav1-ado-sync`, `crav1-docs` | none yet | `carried` | carried | no | 11 | [rows](#c119-choose-a-boards-sync-and-find-where-work-items-go) |
| C120 | Azure Boards | **Suggest Features from the specs, read-only.** List candidate Features per milestone or slice, with dates only when the docs state them. | `crav1-ado-sync` | none yet | `carried` | carried | no | 11 | [rows](#c120-suggest-features-from-the-specs-read-only) |
| C121 | Azure Boards | **Push specs to Azure Boards as Features.** Preview each Feature from the spec's acceptance checks, create or update it on a yes, and record its id. | `crav1-ado-sync` | none yet | `carried` | carried | no | 13 | [rows](#c121-push-specs-to-azure-boards-as-features) |
| C122 | Azure Boards | **Push tasks to Azure Boards as child items.** Create or update one child item per task under its Feature, set only New and done states, and record the ids. | `crav1-ado-sync` | none yet | `carried` | carried | no | 12 | [rows](#c122-push-tasks-to-azure-boards-as-child-items) |
| C123 | Azure Boards | **Read Boards changes back into specs and tasks.** Show differences in tasks and Features since the push, keep or dismiss each, and post a reply comment on a yes. | `crav1-ado-sync` | none yet | `carried` | carried | no | 16 | [rows](#c123-read-boards-changes-back-into-specs-and-tasks) |
| C124 | Environments | **Read a cloud host's resources, list and show only.** Run only when the host is named, use the Azure, AWS or Google Cloud reader, stop on missing CLI or login, and never print secrets. | `crav1-read-environment` | `crav1_2/env.py` (`env read`, read-environment: names only), `crav1_2/host_read.py` | `partial` | alpha.30 | no | 18 | [rows](#c124-read-a-cloud-hosts-resources-list-and-show-only) |
| C125 | Environments | **Never read production data.** Stop on a prod word, read pre-prod, shared and prod-only resources for shape only after one yes, and never open production data. | `crav1-read-environment`, `crav1-docs` | `crav1_2/env.py` (`env guard`, `guarded_read`); planned: the shape read after one yes with the live reads (alpha.41) | `partial` | alpha.30 | no | 14 | [rows](#c125-never-read-production-data) |
| C126 | Environments | **Mark which environment each resource belongs to.** Mark from names, groups, tags, marks lines and evidence, with whole-word environment tokens and prod-wins rules. | `crav1-read-environment`, `crav1-docs` | `crav1_2/env.py` (`env.marked` from names; the guard's whole-word tokens), `crav1_2/ship_release.py` (`name_rank`) | `partial` | alpha.30 | no | 17 | [rows](#c126-mark-which-environment-each-resource-belongs-to) |
| C127 | Environments | **Look inside databases and storage for structure only.** After a yes, read schemas and storage layout with existing identity, never rows, blobs, counts or keys. | `crav1-read-environment` | none yet | `carried` | carried | no | 19 | [rows](#c127-look-inside-databases-and-storage-for-structure-only) |
| C128 | Environments | **Confirm what the environment shows and hand it on.** Show Skipped, Seen, Links, System, Architecture, Match and Left out sections, confirm each, and hand lines to the skill that owns them. | `crav1-read-environment` | none yet | `carried` | carried | no | 20 | [rows](#c128-confirm-what-the-environment-shows-and-hand-it-on) |
| C129 | Environments | **Map pipeline stages to environments, read-only.** Read Azure DevOps pipeline definitions, propose an environment mark per deployed resource and promotion lines per branch, and append them on a yes. | `crav1-map-pipeline-environments` | `crav1_2/env.py` (`env map`, map-cicd: `promotion.lined`), `crav1_2/pipeline_map.py` (the YAML in the repo, GitHub and Azure) | `partial` | alpha.30 | no | 36 | [rows](#c129-map-pipeline-stages-to-environments-read-only) |
| C130 | Environments | **Show how far a branch has been promoted through environments.** Read `promotion.md` to report which environments a branch has reached, with an optional check of the latest pipeline runs. | `crav1-docs`, `crav1-verify-build-against-spec`, `crav1-help`, `crav1-merge-pr`, `crav1-tasks-ready-to-build`, `crav1-add-to-spec` | `crav1_2/env.py` (`ship promotion`, show-promotion; the run check after `merge-pr`), `crav1_2/host_read.py` | `partial` | alpha.30 | no | 14 | [rows](#c130-show-how-far-a-branch-has-been-promoted-through-environments) |
| C131 | Environments | **Change a repo host setting through a checked-in script.** Draft an idempotent `apply` and read-only `check` script for a branch policy or pipeline setting, apply it only on a yes, and call it done only when `check` is all ok. | `crav1-host-setup` | none yet | `carried` | carried | no | 30 | [rows](#c131-change-a-repo-host-setting-through-a-checked-in-script) |
| C132 | Explain and look up | **Answer kit questions from the local docs with a source.** Explain a skill, a concept, two skills side by side, the skill list or what is new, from local docs only, with a `Source:` line. | `crav1-help`, `crav1-build-walk`, `crav1-glossary` | `crav1-2-help`; planned: 1.x-to-2.0 name table (decision 20) | `not yet` | alpha.30 | no | 26 | [rows](#c132-answer-kit-questions-from-the-local-docs-with-a-source) |
| C133 | Explain and look up | **Say where a slice is on its route and what runs next.** Read a slice's files to name its route step, task counts, branches and the next command, read-only. | `crav1-help` | `crav1-2-ready-check`, `crav1_2/ready_check.py`, `crav1-2-help` | `not yet` | alpha.26 | reads and writes | 15 | [rows](#c133-say-where-a-slice-is-on-its-route-and-what-runs-next) |
| C134 | Explain and look up | **Rank what to do next from the records.** List the top items for a person, spec, branch or pull request, each with its reason, age and command. | `crav1-help` | `crav1-2-todo` | `not yet` | alpha.29 | no | 8 | [rows](#c134-rank-what-to-do-next-from-the-records) |
| C135 | Explain and look up | **Answer what we know about one feature from all its docs.** Find one slice from a name or sentence and answer in fixed sections from spec, plan, tasks, notes and research, read-only. | `crav1-what-do-we-know-about-this` | planned: new 2.0 what-do-we-know skill over specs and `sot/`; `crav1-2-show-sot` stays a quick viewer (decision 21) | `not yet` | alpha.29 | no | 32 | [rows](#c135-answer-what-we-know-about-one-feature-from-all-its-docs) |
| C136 | Explain and look up | **Add live reads from Azure and Azure DevOps to an answer.** Read resource settings, recent changes, work items and pull requests read-only, with a production card and retry or skip. | `crav1-what-do-we-know-about-this` | planned: 2.0 read-environment (C124); what-do-we-know cites a saved read or runs "read live now" (decision 22) | `folded into the 2.0 read-environment (C124)` | carried | no | 13 | [rows](#c136-add-live-reads-from-azure-and-azure-devops-to-an-answer) |
| C137 | Explain and look up | **Write a short or full report on a feature, change, build or data model.** Write a report file outside the repo with fixed sections, diagrams and labelled live reads. | `crav1-what-do-we-know-about-this` | planned: new 2.0 what-do-we-know skill (decision 21); `crav1-2-ready-check` | `carried` | carried | reads | 13 | [rows](#c137-write-a-short-or-full-report-on-a-feature-change-build-or-data-model) |
| C138 | Explain and look up | **Write a playbook report and walk it with the user.** Write a playbook of kept items, answers needed, conflicts and steps, then walk it one item at a time and hand it to apply. | `crav1-what-do-we-know-about-this` | planned: new 2.0 what-do-we-know skill (decision 21) | `carried` | carried | no | 23 | [rows](#c138-write-a-playbook-report-and-walk-it-with-the-user) |
| C139 | Explain and look up | **Answer questions about the system from its notes.** Answer from `docs/system/` only, quoting it, go deeper on request, and list slices missing from the picture. | `crav1-explain-existing-system` | planned: whole-system ask of the new 2.0 what-do-we-know skill (decision 23) | `folded into the 2.0 what-do-we-know skill` | alpha.29 | no | 16 | [rows](#c139-answer-questions-about-the-system-from-its-notes) |
| C140 | Explain and look up | **Explain a technology where this project uses it.** Explain one technology in a short or deeper answer, with every place the specs mention it and who owns it, and save it as a note on a yes. | `crav1-explain-tech` | none yet | `carried` | carried | no | 24 | [rows](#c140-explain-a-technology-where-this-project-uses-it) |
| C141 | Explain and look up | **Explain a file, function or diff in plain words.** Walk code in run order, give reasons only from code and docs, or teach the language, with a small flowchart, read-only. | `crav1-explain-this-code` | none yet | `carried` | carried | no | 17 | [rows](#c141-explain-a-file-function-or-diff-in-plain-words) |
| C142 | Explain and look up | **List, look up and research glossary terms.** Show the glossary or one term with its source, research terms with no meaning (docs first, the web only for public terms), and never rewrite a row that has a meaning. | `crav1-glossary`, `crav1-add-to-spec`, `crav1-docs` | none yet | `carried` | carried | no | 38 | [rows](#c142-list-look-up-and-research-glossary-terms) |
| C143 | Kit | **Install the kit for Cursor, Claude Code or Codex.** Project drop-in, user scope, Cursor plugin and Codex vendor tree, listed with `/crav1` after install. | `crav1-docs` | `install.py` | `partial` | alpha.30 | no | 6 | [rows](#c143-install-the-kit-for-cursor-claude-code-or-codex) |
| C144 | Kit | **Update the installed kit to a published release.** Overlay a release tag with a three-way merge, keep project files, run migrations, and commit once after a yes. | `crav1-update-kit`, `crav1-docs` | planned: 2.0 updater over `install.py` at user level, kit version pin; overlay dropped (decision 24) | `superseded by the 2.0 updater` | alpha.30 | no | 37 | [rows](#c144-update-the-installed-kit-to-a-published-release) |
| C145 | Kit | **Add or remove a vendor such as Codex.** Install or remove one vendor's kit files from the installed release and print its command prefix. | `crav1-update-kit` | planned: user-level vendors, Codex included, in `install.py` (decision 25) | `not yet` | alpha.30 | no | 12 | [rows](#c145-add-or-remove-a-vendor-such-as-codex) |
| C146 | Kit | **Turn early-access flags on and off.** List, turn on and turn off flags in a local, ignored file. | `crav1-update-kit` | planned: 2.0 early-access flags (decision 26) | `not yet` | alpha.30 | no | 7 | [rows](#c146-turn-early-access-flags-on-and-off) |
| C147 | Kit | **Install or remove kit 2.0 beside 1.x.** With the `kit2` flag, install kit 2.0 at user level, offer to remove it when the flag is off, and protect project data. | `crav1-update-kit` | `install.py`; the `kit2` flag and cards go at the 2.0 release (decision 26) | `partial` | alpha.30 | no | 17 | [rows](#c147-install-or-remove-kit-20-beside-1x) |
| C148 | Kit | **Try a kit change on a real project before release.** Maintainer dry run of a kit pull request or branch in a temp worktree, with one copyable report. | `crav1-update-kit` | planned: 2.0 PR dry run with a user-level install (decision 24) | `not yet` | alpha.30 | reads | 10 | [rows](#c148-try-a-kit-change-on-a-real-project-before-release) |
| C149 | Add new information | **Draft a reply to questions asked of you.** Find questions in new information that are addressed to you, draft a reply from the specs and notes with their sources, shown only and never sent, or say what is missing. | `crav1-add-to-spec` | none yet | `not yet` | alpha.28 | no | 3 | [rows](#c149-draft-a-reply-to-questions-asked-of-you) |
| C150 | Build walk | **Guide a manual task step by step with checks.** Pause a walk at a manual, secret, host-setup or live task with a guided checklist, check each step read-only, explain a step on request, and tick the task on a later **Done?**. | `crav1-build-walk`, `crav1-plan-from-spec` | none yet | `not yet` | alpha.23 | reads and writes | 8 | [rows](#c150-guide-a-manual-task-step-by-step-with-checks) |
| C151 | Kit | **Maintain the kit: release headings, skill markers and session reviews.** Maintainer tools in the kit repo: one script for the changelog release headings with a lint check, the skill-files marker check, and an opt-in review of a kit session. | `crav1-session-review`, `crav1-docs` | none yet | `not yet` | alpha.30 | no | 5 | [rows](#c151-maintain-the-kit-release-headings-skill-markers-and-session-reviews) |

## How to read a row

- **Function**: what the user gets, in plain words. Choice words and file names are in code spans.
- **1.x skill**: the 1.x skill folder the row was listed under when the ledger was seeded.
- **1.x source**: the file that holds the rule. A path that starts with `crav1-` is under `.cursor/skills/crav1/`; any other path is from the repository root. The version after `·` is the root `CHANGELOG.md` release that added the function, when it could be found.
- **2.0 home**: a path under `v2/`, `none yet`, or `planned: <home>` when an owner decision names a 2.0 home that does not exist yet, such as `planned: new 2.0 walk skill`.
- **Status** and **Note**: as above. A Note that starts `decision <n>:` cites the [owner decision](#owner-decisions-2026-12-02) that set the row.
- A row added by an owner decision has `none (new)` as its 1.x skill and `owner decision <n>, 2026-12-02` as its 1.x source.

The grain is finer than a skill: every choice word, branch, card, check, ending rule, write, and script behaviour that a user would miss. Cross-cutting rules (asking, cards, endings, scripts, git, data policy) are listed once, under `crav1-docs`.

## Function rows

One heading per capability, in the order of the Capabilities table. Rows keep their seeded order inside a capability.

### C001: Keep specs as the source of truth

Specs, not chat, hold the truth; the layout always includes `docs/system/`; output stays in English; no app scaffolding unless asked.

1.x skills: `crav1-docs`. Status: `not yet`. 7 functions.

| Function | 1.x skill | 1.x source | 2.0 home | Status | Note |
| --- | --- | --- | --- | --- | --- |
| Specs, not chat history, are the source of truth; change work under `docs/specs/<change-id>/` | `crav1-docs` | `crav1-docs/reference/standing-rules.md` | `v2/README.md` | not yet | partial: 2.0 reads 1.x specs and keeps notes in `sot/`, but no always-on rule says it |
| Layout always includes `docs/system/`; landscape, glossary and `Synced at` rules live in writing skills | `crav1-docs` | `crav1-docs/reference/standing-rules.md` | none yet | not yet | decision 9 keeps `docs/system/`; 2.0 never reads or writes it today |
| Kit output stays in English; only a requested draft and quoted names keep their language | `crav1-docs` | `crav1-docs/reference/standing-rules.md` · 1.212.0 | none yet | not yet |  |
| Shared conventions: `docs/sources/`, personal-data check, `Pending:`/`Asked:`/`Answered:` lines, stale marks, `Used by <slug>` on notes | `crav1-docs` | `crav1-docs/reference/standing-rules.md` | `v2/skills/crav1-2-link-to-spec/` | not yet | partial: link-to-spec writes an `Answered:` line when it closes a question; the rest is not carried |
| Do not scaffold an application unless asked; prefer editing the spec or plan when implementation drifts | `crav1-docs` | `crav1-docs/CHANGELOG.md` | none yet | not yet |  |
| Short always-loaded rule (`crav1.mdc`, `.claude/CLAUDE.md`) holds the short form; the full text is `standing-rules.md` | `crav1-docs` | `crav1-docs/reference/standing-rules.md` · 1.157.0 | none yet | not yet | 2.0 has no always-on rule file; each skill carries its own text |
| Instructions, skills and specs are kept apart; do not put a whole spec in always-on instructions | `crav1-docs` | `crav1-docs/concepts/method.md` | none yet | not yet |  |

### C002: Offer the six starters and give next steps only from the workflow order

Name only the six startup commands and run none by naming them, keep one written order of commands, and ask help before suggesting more than one step.

1.x skills: `crav1-docs`, `crav1-existing-to-specs`. Status: `not yet`. 14 functions.

| Function | 1.x skill | 1.x source | 2.0 home | Status | Note |
| --- | --- | --- | --- | --- | --- |
| Startup options: name only the six starters (spark, ideas, bundle, existing, read-environment, fix-bug) | `crav1-docs` | `crav1-docs/reference/standing-rules.md` | none yet | not yet | 2.0 has no starter skills; `crav1-2-help` lists six 2.0 skills instead |
| Naming the startup list runs no skill and moves no work into a lane | `crav1-docs` | `crav1-docs/reference/standing-rules.md` | none yet | not yet |  |
| Each starter runs only when the user names its subject (repos, host, a real bug) | `crav1-docs` | `crav1-docs/reference/standing-rules.md` | none yet | not yet |  |
| Call `/crav1-help` and quote its answer with its source before suggesting more than one next step | `crav1-docs` | `crav1-docs/reference/standing-rules.md` | `v2/skills/crav1-2-help/` | not yet | partial: `crav1-2-help` is a static skill list with no cited answers and no always-on rule calls it |
| Never give an order from memory, and none that is not in `workflow.yaml` | `crav1-docs` | `crav1-docs/reference/standing-rules.md` | none yet | not yet | 2.0 has no workflow file |
| While `/crav1-what-do-we-know-about-this` runs, do not start help | `crav1-docs` | `crav1-docs/reference/standing-rules.md` · 1.117.0 | none yet | not yet |  |
| One written source for the order of commands: `workflow.yaml`, with generated `workflow.md` and a CI drift check | `crav1-docs` | `crav1-docs/reference/workflow.yaml` · 1.52.0 | none yet | not yet | 2.0 has no workflow file |
| Route New slice: starter, optional branch, tighten, resolve, plan, review, tighten-plan, build, verify, commit, PR, merge | `crav1-docs` | `crav1-docs/reference/workflow.md` | none yet | not yet |  |
| Route New information on an existing slice: add, tighten, resolve, plan, build, verify, commit | `crav1-docs` | `crav1-docs/reference/workflow.md` | none yet | not yet |  |
| Routes Bug, Before a pull request, Outside pull request, Azure Boards sync, Repos vs specs | `crav1-docs` | `crav1-docs/reference/workflow.md` | none yet | not yet |  |
| Optional steps: the step before names both the optional step and the next required one; `loop_to`, `then`, `also_next`, `override` | `crav1-docs` | `crav1-docs/reference/workflow.yaml` | none yet | not yet |  |
| The ready check may run any time, not only at its route step | `crav1-docs` | `crav1-docs/reference/workflow.yaml` · 1.54.0 | `v2/skills/crav1-2-ready-check/` | folded into crav1-2-ready-check |  |
| Build skills verify each task inside the worker, then go to open-pr; build-walk gives one Next while it runs | `crav1-docs` | `crav1-docs/reference/workflow.md` | none yet | not yet |  |
| Starter option that runs only when the user names repos; startup list stays six commands | `crav1-existing-to-specs` | `crav1-existing-to-specs/SKILL.md` · 1.56.0 | none yet | not yet | 2.0 has no skill that reads repos |

### C003: Ask few questions, on plain cards with one closing yes

Never ask what is settled, take choice words, batch questions, confirm all writes once, and keep cards short with the recommended option first.

1.x skills: `crav1-docs`. Status: `partial`. 30 functions.

| Function | 1.x skill | 1.x source | 2.0 home | Status | Note |
| --- | --- | --- | --- | --- | --- |
| Never ask what the conversation, files or an earlier answer already settles; say so in one line | `crav1-docs` | `crav1-docs/reference/standing-rules.md` · 1.70.0 | `v2/skills/crav1-2-misc/` | not yet | partial: 2.0 skills only say to take a word already in the invocation |
| Where a default is obvious, pick it and state it, for example `Using develop as the base` | `crav1-docs` | `crav1-docs/reference/standing-rules.md` | none yet | not yet |  |
| A choice word in the invocation answers its question; no question is asked for it | `crav1-docs` | `crav1-docs/reference/standing-rules.md` · 1.93.0 | `v2/crav1_2/words.py` | ported (test_words_table.py::WordsTableTest::test_the_skill_folders_are_the_shipped_roster) | 2.0.0-alpha.27: every skill with final words says not to ask, and with no word prints the table's card |
| A missing word stops the run and lists the words; a headless run stops only where its skill says | `crav1-docs` | `crav1-docs/reference/standing-rules.md` | `v2/crav1_2/cli.py` | ported (test_add_show.py::Capture::test_missing_word_stops_and_lists_the_words) | tested for add-to-sot; every skill's no-word card comes from the words table (`test_words_table.py::WordsTableTest::test_no_word_card_comes_from_the_table`) |
| Batch the remaining questions into one prompt, not one per turn | `crav1-docs` | `crav1-docs/reference/standing-rules.md` | `v2/skills/crav1-2-link-to-spec/` | not yet | partial: link-to-spec shows cards one at a time, though it groups low-impact gaps and answered questions into one card each |
| Confirm all writes once at the end with one yes that lists what will be written | `crav1-docs` | `crav1-docs/reference/standing-rules.md` | `v2/skills/crav1-2-link-to-spec/` | not yet | partial: 2.0 writes after the last card answer, no single closing yes listing every write |
| Prompt budget: most prompts per run, closing yes included, is `prompt_budget` in `skills.yaml` | `crav1-docs` | `crav1-docs/reference/standing-rules.md` · 1.95.0 | none yet | not yet |  |
| Choice words are plain words, never `--flags` | `crav1-docs` | `crav1-docs/reference/standing-rules.md` · 1.157.0 | `v2/crav1_2/cli.py` | ported (test_ready_check.py::ReadOnly::test_cli_words_and_refusals) | engine refuses any `-` argument with "words, not flags"; test drives ready-check |
| Coded item is plain name first, code in parentheses; a header that is only the code is wrong | `crav1-docs` | `crav1-docs/reference/question-cards.md` | `v2/crav1_2/refs.py` | ported (test_alpha6.py::ReadableRefs::test_name_first_then_code) |  |
| The code stays typeable: input takes `T3` or `Add login page (T3)` | `crav1-docs` | `crav1-docs/reference/question-cards.md` | `v2/crav1_2/refs.py` | ported (test_alpha6.py::ReadableRefs::test_codes_stay_typeable) |  |
| Cards have at most 4 options; a fifth goes under Other | `crav1-docs` | `crav1-docs/reference/question-cards.md` | `v2/crav1_2/cards.py` | ported (test_link.py::Cards::test_check_6_every_card_and_a_missing_fact) | 2.0 enforces 2 to 4 options in `card_problems` |
| A recommended option is listed first and labelled `(Recommended)` | `crav1-docs` | `crav1-docs/reference/question-cards.md` | `v2/crav1_2/cards.py` | not yet | label tested, first position not asserted (nearest 2.0 test: `test_link.py::Cards::test_check_6_every_card_and_a_missing_fact`); test asserts the label; first position is by `format_card` and not asserted |
| A recommendation appears only when a fact backs it; otherwise the card names the missing fact | `crav1-docs` | `crav1-docs/reference/question-cards.md` | `v2/crav1_2/cards.py` | ported (test_add_show.py::Cards::test_a_recommendation_needs_a_backing_fact) | 2.0 rule; stricter than 1.x, which recommends freely |
| Each option says what happens when picked | `crav1-docs` | `crav1-docs/reference/question-cards.md` | `v2/crav1_2/cards.py` | ported (test_link.py::Cards::test_check_6_every_card_and_a_missing_fact) | 2.0 also requires an undo line per option |
| The recommended option says why in a few words | `crav1-docs` | `crav1-docs/reference/question-cards.md` | `v2/crav1_2/cards.py` | ported (test_alpha6.py::ReadableRefs::test_link_cards_endings_and_views_have_no_bare_code) | test asserts the `Why:` text on a link card |
| Never an option that only tells the user to type elsewhere; no `Edits` option | `crav1-docs` | `crav1-docs/reference/question-cards.md` | `v2/crav1_2/cards.py` | not yet | nearest 2.0 test: `test_link.py::Ending::test_check_7_run_next_and_no_bookkeeping_card`; partial: test only checks the card and ending never say "edit the file" |
| None, skip and all are real options on the card, not left in the question text | `crav1-docs` | `crav1-docs/reference/question-cards.md` | `v2/crav1_2/cards.py` | ported (test_link.py::Cards::test_check_6_every_card_and_a_missing_fact) | test asserts `skip` is on every link card |
| Typed changes use the card's free-text answer, with the hint on that option | `crav1-docs` | `crav1-docs/reference/question-cards.md` · 1.130.0 | `v2/crav1_2/cards.py` | not yet | partial: `pick-some` carries a "Type the numbers" hint; no general typed-change answer |
| Batch card: findings table (Id, Issue, Options, Recommendation) before the card, `On yes:` line, `batch_offer.py` | `crav1-docs` | `crav1-docs/reference/question-cards.md` · 1.145.0 | `v2/crav1_2/link_to_spec.py` | not yet | partial: 2.0 prints numbered lines above grouped cards, no table or `On yes:` line |
| Card question is short and plain: no brackets, no kit terms | `crav1-docs` | `crav1-docs/reference/question-cards.md` · 1.164.0 | none yet | not yet |  |
| Background goes before the card in one sentence, never inside the question | `crav1-docs` | `crav1-docs/reference/question-cards.md` | `v2/crav1_2/cards.py` | folded into crav1-2-link-to-spec | `format_card` puts the preamble before the `Card:` line; no test |
| Fewer cards: answers you would give together are one card; never re-ask a yes on record | `crav1-docs` | `crav1-docs/reference/question-cards.md` | `v2/skills/crav1-2-link-to-spec/` | not yet | only the shared assumption card is tested; the no re-ask rule is not (nearest 2.0 test: `test_link.py::WriteBack::test_assumption_batch_and_must_stays_a_source_item`); test shows low-impact gaps share one assumption card |
| One question per card; no option that corrects itself mid-sentence | `crav1-docs` | `crav1-docs/reference/question-cards.md` · 1.190.0 | none yet | not yet |  |
| Walk card rules: plain labels, `suggest` only for wording findings, `On yes:` only when it adds a fact | `crav1-docs` | `crav1-docs/reference/question-cards.md` · 1.196.0 | none yet | not yet | belongs to the tighten-and-plan walk, not in 2.0 |
| `kit-lint.py` checks `Card:` blocks: brackets, options, Recommended first, two questions | `crav1-docs` | `crav1-docs/reference/question-cards.md` · 1.164.0 | `v2/crav1_2/cards.py` | not yet | partial: `card_problems` checks option count, words, impact, undo and fact only |
| Card options name the destination, such as **Yes, write to tasks.md** | `crav1-docs` | `crav1-docs/reference/question-cards.md` · 1.220.0 | none yet | not yet | |
| A confirm card, the closing yes included, always has a second option such as **Change something** or **Not now**; `kit-lint` fails a card with one option and a write or post card that does not say where it lands | `crav1-docs` | `crav1-docs/reference/question-cards.md` · 1.220.0 | none yet | not yet | |
| Cards say outcomes: what each answer does and where it lands, never a script word; a card leads with keeping a promise a posted reply made; `kit-lint` checks those cards | `crav1-docs` | `crav1-docs/reference/question-cards.md` · 1.221.0 | none yet | not yet | review-pr fix card, fix-bug **Add as work?**, update-kit card |
| A card that asks what you saw has no recommended option; `kit-lint` fails a "What did" card with one | `crav1-docs` | `crav1-docs/reference/question-cards.md` · 1.222.0 | none yet | not yet | |
| When the questions tool is not available, every card a script prints opens with `Questions tool not available: reply yes, or type changes.` | `crav1-docs` | `crav1-docs/reference/question-cards.md` · 1.226.0 | none yet | not yet | |

### C004: End every run with one Next or Run next block

One shared ending shape: Run next with a reason, Waiting lines, Uncommitted line, and the ready-check and walk blocks.

1.x skills: `crav1-docs`. Status: `partial`. 29 functions.

| Function | 1.x skill | 1.x source | 2.0 home | Status | Note |
| --- | --- | --- | --- | --- | --- |
| A run ends with one `Next:` line | `crav1-docs` | `crav1-docs/reference/standing-rules.md` · 1.122.0 | `v2/crav1_2/ending.py` | ported (test_link.py::Ending::test_check_7_run_next_and_no_bookkeeping_card) | 2.0 replaced `Next:` with `Run next:` for every engine ending and refuses a `Next:` line |
| Ready checks and the build walk end with the `Run next:` block first and no `Next:` line | `crav1-docs` | `crav1-docs/reference/standing-rules.md` · 1.157.0 | `v2/skills/crav1-2-walk/` | ported (test_ready_check.py::Parity::test_all_ready) | ready check only; there is no walk in 2.0 |
| A skill names the next step and does not run it unless it already runs it | `crav1-docs` | `crav1-docs/reference/run-ending.md` · 1.122.0 | `v2/skills/crav1-2-add-to-sot/` | ported (test_add_show.py::MailCapture::test_instructions_keep_names_and_do_not_run_the_suggestion) | test checks the "Do not run it." line in the add-to-sot skill |
| Run next: one short reason, a label on its own line, the command alone in its code span | `crav1-docs` | `crav1-docs/reference/run-ending.md` · 1.177.0 | `v2/crav1_2/words.py` | ported (test_words_table.py::WordsTableTest::test_run_next_names_only_built_words) | 2.0.0-alpha.27: `words.run_next` prints the reason as the label on its own line, then the command alone in its code span, and names only built words |
| Nothing needed now is `Run next: nothing needed now.` | `crav1-docs` | `crav1-docs/reference/run-ending.md` | `v2/crav1_2/ending.py` | ported (test_add_show.py::ThisSession::test_dry_run_and_stop_write_nothing) |  |
| A card the run asks comes before the ending; the ending is printed once, after the answers | `crav1-docs` | `crav1-docs/reference/run-ending.md` | `v2/skills/crav1-2-link-to-spec/` | ported (test_link.py::Ending::test_check_7_run_next_and_no_bookkeeping_card) |  |
| A script's ending is printed once as-is, in its order; at most a three-line summary after | `crav1-docs` | `crav1-docs/reference/run-ending.md` · 1.215.0 | `v2/skills/crav1-2-walk/` | folded into crav1-2-walk | `walk ready-check` says print the engine text once, one lead sentence at most |
| Ready-check ending built by one shared script; at most one lead sentence before `Run next:` | `crav1-docs` | `crav1-docs/reference/run-ending.md` · 1.156.0 | `v2/crav1_2/ready_check.py` | folded into crav1-2-walk |  |
| Ready branch block: bold branch, description line, open tasks, whole-branch and first-task commands, `---` between blocks | `crav1-docs` | `crav1-docs/reference/run-ending.md` · 1.164.0 | `v2/crav1_2/ready_check.py` | not yet | 2.0 names one `/crav1-2-build branch <slug>` command and builds no branch blocks |
| Branch description line rules: up to three clean plan sentences, else trimmed note, else heading, else task names | `crav1-docs` | `crav1-docs/reference/run-ending.md` · 1.166.0 | none yet | not yet |  |
| `Catch up first` block: verify behind tasks, orphan verify rows, specs repo ahead of origin | `crav1-docs` | `crav1-docs/reference/run-ending.md` · 1.167.0 | none yet | not yet |  |
| Not-ready ending starts with `Run next:` naming the first real step; `Fix T#:` for a failed verify | `crav1-docs` | `crav1-docs/reference/run-ending.md` · 1.169.0 | `v2/crav1_2/ready_check.py` | not yet | partial: 2.0 names the spec skill, `/crav1-2-build branch` or `/crav1-2-walk look-ahead` from the words table (2.0.0-alpha.27), not tighten-plan, verify, push or fix steps |
| Held, Branch runs, Built on, Left and Waiting lines follow Run next in a fixed order | `crav1-docs` | `crav1-docs/reference/run-ending.md` | none yet | not yet |  |
| Standalone ready check prints a brief reply; the word `full` adds the per-task lists | `crav1-docs` | `crav1-docs/reference/run-ending.md` · 1.156.0 | `v2/skills/crav1-2-walk/` | not yet | partial: 2.0 prints its own plain text; no `full` word |
| Verify reply shape: result counts, changed since last verify, Run next, Waiting, report path | `crav1-docs` | `crav1-docs/reference/run-ending.md` · 1.168.0 | none yet | not yet | 2.0 has no verify skill |
| `Waiting:` line names the step and who or what it waits on; a refused permission check is not a missing yes | `crav1-docs` | `crav1-docs/reference/run-ending.md` · 1.129.0 | none yet | not yet | 2.0 ready check shows who a task waits for in each reason, not a `Waiting:` line |
| Waiting on someone, then check again: label naming who above the command | `crav1-docs` | `crav1-docs/reference/run-ending.md` · 1.199.0 | none yet | not yet |  |
| Trailing `Uncommitted:` line when the run changed files that are not committed | `crav1-docs` | `crav1-docs/reference/run-ending.md` | none yet | not yet | 2.0 engine commits nothing and prints no such line |
| Which step stays Next: Conflict line, new information, starter `Left:` line, paused walk, unfinished build-progress, base branch push | `crav1-docs` | `crav1-docs/reference/run-ending.md` | none yet | not yet |  |
| Four pull-request skills never print a `Next:` line | `crav1-docs` | `crav1-docs/reference/run-ending.md` · 1.177.0 | none yet | not yet | no PR skills in 2.0 |
| `--vendor codex` prints `$crav1-` in place of `/crav1-` | `crav1-docs` | `crav1-docs/reference/run-ending.md` · 1.201.0 | none yet | not yet | 2.0 skips Codex |
| Ready-check reply names the build map and a `Zoom the map in your browser` label with `open-map` | `crav1-docs` | `crav1-docs/reference/run-ending.md` · 1.164.0 | none yet | not yet | 2.0 writes no build map |
| Endings describe a commit by what it did, with the short hash in parentheses at the end | `crav1-docs` | `crav1-docs/reference/run-ending.md` · 1.218.0 | none yet | not yet | |
| Every write or post line says what changes, where it lands and who sees it; chat-only text says `Shown here only, nothing is written`; a local commit says `not pushed` | `crav1-docs` | `crav1-docs/reference/write-destinations.md` · 1.220.0 | none yet | not yet | `destinations.py` in `crav1-finalize-commit` prints the wording |
| The commit, verify, ready-check, build-walk and update-kit endings end with one `Written:` line listing every place the run wrote | `crav1-docs` | `crav1-docs/reference/run-ending.md` · 1.221.0 | none yet | not yet | |
| Endings, cards and Waiting lines name a build pipeline by its name first, numbers in parentheses; with only a number the kit reads the name from Azure DevOps, read-only | `crav1-docs` | `crav1-docs/reference/run-ending.md` · 1.221.0 | none yet | not yet | |
| One numbered Run next in the order to run it, each step with a one-line reason: blocking step first, then a step that frees held tasks, the work, plan housekeeping, commit and push; "Catch up first" marks only a blocking step | `crav1-docs` | `crav1-docs/reference/run-ending.md` · 1.222.0 | none yet | not yet | verify reply and walk endings |
| A table in chat never has HTML line breaks in a cell; parts are joined with `; ` and a long row moves to a list; `kit-lint` fails one in the kit's text and printed endings | `crav1-docs` | `crav1-docs/reference/run-ending.md` · 1.222.0 | none yet | not yet | |
| An ending never prints the same `Waiting:` line twice, in the ready checks and the build walk | `crav1-docs` | `crav1-docs/reference/run-ending.md` · 1.223.0 | none yet | not yet | |

### C005: Run kit scripts the same way on every host

Pick the interpreter, force UTF-8, never pipe output, open other skills by file, and run only the scripts a skill names.

1.x skills: `crav1-docs`. Status: `partial`. 17 functions.

| Function | 1.x skill | 1.x source | 2.0 home | Status | Note |
| --- | --- | --- | --- | --- | --- |
| Kit files are changed with the host edit tool; never an inline `python -`, `node -e` or heredoc script | `crav1-docs` | `crav1-docs/reference/standing-rules.md` · 1.99.1 | `v2/crav1_2/paths.py` | not yet | partial: the 2.0 engine writes through a path guard (`test_paths.py`), and the skills say not to pipe output; no edit-tool rule |
| Run only the scripts a skill names, with every required argument | `crav1-docs` | `crav1-docs/reference/standing-rules.md` · 1.144.0 | `v2/skills/crav1-2-ready-check/` | folded into crav1-2-ready-check | each 2.0 skill names its one engine command |
| Name a local file as a code span, repo first when several repos; never a link, `file://` or absolute path | `crav1-docs` | `crav1-docs/reference/standing-rules.md` · 1.99.1 | none yet | not yet |  |
| Interpreter: `python` on Windows, `python3` elsewhere, then `py -3`; the Store alias message means not found | `crav1-docs` | `crav1-docs/reference/running-scripts.md` · 1.144.0 | `v2/skills/crav1-2-ready-check/` | not yet | partial: 2.0 skills fix `python -X utf8 -m crav1_2` with no fallback order |
| Set `PYTHONUTF8=1` and `-X utf8`; use the same interpreter for every script in a run | `crav1-docs` | `crav1-docs/reference/running-scripts.md` | `v2/skills/crav1-2-ready-check/` | not yet | partial: 2.0 passes `-X utf8` only |
| Do not redirect or pipe script output; a PowerShell `>` adds a BOM | `crav1-docs` | `crav1-docs/reference/running-scripts.md` · 1.164.0 | `v2/skills/crav1-2-add-to-sot/` | ported (test_alpha5.py::Alpha5::test_skills_say_not_to_pipe_and_merges_use_a_merge_commit) | test checks four skills; the PowerShell BOM note is not carried |
| Silent Python finder snippet for bash and PowerShell | `crav1-docs` | `crav1-docs/reference/running-scripts.md` · 1.136.0 | none yet | not yet |  |
| Do not use `/tmp` as a portable path; use the host temp directory | `crav1-docs` | `crav1-docs/reference/running-scripts.md` | none yet | not yet |  |
| Named script forms: `resolve_spec.py --root`, `build_map.py --recommend`, `open_build_map.py [--export]`, `walk_progress.py readiness --write-map` | `crav1-docs` | `crav1-docs/reference/running-scripts.md` | none yet | not yet | 2.0 writes no build map |
| `build_map.py` needs a spec folder; a file path prints `A spec folder is required`; first line is the branch | `crav1-docs` | `crav1-docs/reference/running-scripts.md` · 1.140.0 | none yet | not yet |  |
| Open another kit skill by reading its sibling `SKILL.md` file, never by starting a slash command | `crav1-docs` | `crav1-docs/reference/open-skill-file.md` | none yet | not yet | 2.0 skills do not open each other |
| A command-only refusal is never a reason to stop; follow the file instead | `crav1-docs` | `crav1-docs/reference/open-skill-file.md` · 1.134.0 | none yet | not yet |  |
| A `Command:` line inside an opened skill is not started again; the opened skill prints no Run next of its own | `crav1-docs` | `crav1-docs/reference/open-skill-file.md` · 1.196.0 | none yet | not yet |  |
| `--get <field>` prints one field, so no pipe is needed: `build_walk.py next`, `repo_sync.py status`, `verify_rows.py set`, `walk_progress.py readiness`, then `branch_run.py`, `repo_sync.py` and `pr_common.py` | `crav1-docs` | `crav1-docs/reference/running-scripts.md` · 1.218.0 | none yet | not yet | extended in 1.220.0 |
| A script that only needs your yes exits 0 and says so in its JSON | `crav1-docs` | `crav1-docs/reference/running-scripts.md` · 1.218.0 | none yet | not yet | |
| Set `MSYS_NO_PATHCONV=1` for a `rev:path` argument on Git Bash | `crav1-docs` | `crav1-docs/reference/running-scripts.md` · 1.218.0 | none yet | not yet | |
| Long script output is capped and says how to see more; `kit-lint` flags a reference over 6 KB and a skill whose first reads are over 15 KB, and files already over may not grow | `crav1-docs` | `crav1-docs/reference/running-scripts.md` · 1.222.0 | none yet | not yet | |

### C006: Catch up by merging with nothing lost, never rebase or squash

Pull with a merge, settle kit-file conflicts by rule, prove nothing was lost, and merge pull requests with a merge commit.

1.x skills: `crav1-finalize-commit`, `crav1-docs`, `crav1-build-walk`. Status: `partial`. 19 functions.

| Function | 1.x skill | 1.x source | 2.0 home | Status | Note |
| --- | --- | --- | --- | --- | --- |
| Kit 2.0 merges never use squash; both walk merges use a merge commit | `crav1-build-walk` | `crav1-build-walk/SKILL.md` | `v2/crav1_2/ship_pr.py` | ported (test_ship_pr.py::NoSquashAnywhere::test_no_ship_code_path_can_build_a_squash_or_rebase) | no ship code path builds a squash or rebase; the two merges are ship words: `ship catch-up` merges the base in with a merge commit (test_ship_git.py::Inside::test_catch_up_merges_and_stops_on_a_conflict) and `ship merge` merges the pull request with one (test_ship_pr.py::GitHubInside::test_merge_with_a_merge_commit_when_all_are_green); there is no 2.0 walk yet to call them |
| Never rebase; a branch that is behind catches up by merging its base in | `crav1-docs` | `crav1-docs/reference/standing-rules.md` | `v2/crav1_2/ship_git.py` | ported (test_ship_git.py::Inside::test_catch_up_merges_and_stops_on_a_conflict) | `ship catch-up` merges the base in (two parents); git refuses `rebase` (test_ship_git.py::Pieces::test_git_refuses_force_and_rewrites) |
| A branch that is behind catches up by merging the base in; never rebase, `pull --rebase` or force-push | `crav1-docs` | `crav1-docs/reference/pr-common.md` · 1.208.0 | `v2/crav1_2/ship_git.py` | ported (test_ship_git.py::Inside::test_catch_up_merges_and_stops_on_a_conflict) | a remote branch that is ahead refuses the push and names catch-up (test_ship_git.py::Inside::test_push_sets_the_upstream_and_refuses_a_remote_ahead); force and rebase never run (test_ship_git.py::Pieces::test_git_refuses_force_and_rewrites) |
| Merge is a merge commit, never squash | `crav1-docs` | `crav1-docs/reference/pr-common.md` · 1.217.0 | `v2/crav1_2/host_write.py` | ported (test_ship_pr.py::GitHubInside::test_merge_with_a_merge_commit_when_all_are_green) | runs on GitHub and Azure DevOps (the Azure classes reuse the test); squash and rebase flags never start (test_host_write.py::AllowList::test_refused_flags_and_commands_off_the_list) |
| After the commit: fetch and compare with upstream; no upstream says so and stops; offline runs the check on local merges | `crav1-finalize-commit` | `crav1-finalize-commit/references/pull.md` · 1.81.0 | none yet | not yet | |
| Behind: `git pull --no-rebase --no-commit`, never rebase, never an auto-committed merge; `pull` with uncommitted changes stops | `crav1-finalize-commit` | `crav1-finalize-commit/references/pull.md` · 1.81.0 | `v2/crav1_2/ship_git.py` | not yet | partial: `ship catch-up` refuses a dirty tree and merges, never rebases (test_ship_git.py::Inside::test_catch_up_merges_and_stops_on_a_conflict), but commits the merge itself; there is no uncommitted merge for a nothing-lost check |
| Kit-file conflicts settled by rule: keep both sides' added lines, open questions and approval items matched by words, never drop `Approved:` | `crav1-finalize-commit` | `crav1-finalize-commit/references/pull.md` · 1.84.0 | none yet | not yet | |
| `Synced at` and Match `Branch:` lines merge one line per repo and branch, newer wins | `crav1-finalize-commit` | `crav1-finalize-commit/references/pull.md` · 1.86.0 | none yet | not yet | |
| Real disagreement on one line: card `keep both`, `mine`, `theirs`, `stop`; headless writes a `**Conflict:**` line | `crav1-finalize-commit` | `crav1-finalize-commit/references/pull.md` · 1.111.0 | `v2/crav1_2/ship_git.py` | not yet | partial: `ship catch-up` stops on a conflict, lists the files and settles nothing (test_ship_git.py::Inside::test_catch_up_merges_and_stops_on_a_conflict); there is no per-line card |
| Pristine installed kit copies settled to the newer release with `kit_merge.py settle`; hand-edited copies stop the merge | `crav1-finalize-commit` | `crav1-finalize-commit/references/pull.md` · 1.208.0 | none yet | not yet | |
| `walk-progress.md` stamp-only conflicts settled by `resolve-stamps`; mixed hunks offer `settle stamps` or `stop` | `crav1-finalize-commit` | `crav1-finalize-commit/references/pull.md` · 1.139.0 | none yet | not yet | |
| `build-progress` hash-only conflicts settled by the build walk's `resolve-stamps` | `crav1-finalize-commit` | `crav1-finalize-commit/references/pull.md` · 1.142.0 | none yet | not yet | |
| Notes index rebuilt with `notes_index.py` into the same merge commit, never on its own | `crav1-finalize-commit` | `crav1-finalize-commit/references/pull.md` · 1.123.0 | none yet | not yet | |
| `nothing_lost.py` must print `"nothing_lost": true` before saying Nothing lost; lost lines are listed with file and side | `crav1-finalize-commit` | `crav1-finalize-commit/scripts/nothing_lost.py` · 1.123.0 | none yet | not yet | |
| Lines lost in an already-committed merge: card `restore`, `show me`, `stop`; never amend the merge | `crav1-finalize-commit` | `crav1-finalize-commit/references/pull.md` · 1.123.0 | none yet | not yet | |
| One merge commit with `kit_merge.py commit` (`--cleanup=strip`); this run makes at most two commits | `crav1-finalize-commit` | `crav1-finalize-commit/scripts/kit_merge.py` · 1.123.0 | none yet | not yet | |
| Ending `Merged <upstream> into <branch>. Nothing lost. Ready to push.` or `Up to date. Ready to push.` | `crav1-finalize-commit` | `crav1-finalize-commit/references/pull.md` · 1.123.0 | none yet | not yet | |
| Kit merges use a merge commit and never squash | `crav1-finalize-commit` | `crav1-finalize-commit/SKILL.md` | `v2/crav1_2/ship_git.py` | ported (test_ship_git.py::Inside::test_catch_up_merges_and_stops_on_a_conflict) | `ship catch-up` makes a merge commit with two parents; no ship code path builds a squash (test_ship_pr.py::NoSquashAnywhere::test_no_ship_code_path_can_build_a_squash_or_rebase) |
| `kit_merge.py` stages and removes settled kit copies in batches of at most 80 paths | `crav1-finalize-commit` | `crav1-finalize-commit/scripts/kit_merge.py` · 1.220.1 | none yet | not yet | |

### C007: Find and read a pull request the same way in every PR skill

Resolve which pull request from numbers, URLs or branches, read it read-only with `gh` or `az`, and never sign in or store a token.

1.x skills: `crav1-docs`. Status: `partial`. 11 functions.

| Function | 1.x skill | 1.x source | 2.0 home | Status | Note |
| --- | --- | --- | --- | --- | --- |
| The four pull-request skills share one read-only script and none runs another | `crav1-docs` | `crav1-docs/reference/pr-common.md` · 1.158.0 | none yet | not yet |  |
| Which pull request: number forms and three URL shapes; `parse` stops on a repo mismatch; a branch name is not a PR | `crav1-docs` | `crav1-docs/reference/pr-common.md` | none yet | not yet |  |
| A bare number resolves from kit records first (`resolve`); several candidates are asked, never picked | `crav1-docs` | `crav1-docs/reference/pr-common.md` · 1.177.0 | none yet | not yet |  |
| Host order: `gh`, then `az`, then the no-host step; never ask for a sign-in the resolved host does not need | `crav1-docs` | `crav1-docs/reference/pr-common.md` | `v2/crav1_2/host_read.py` | not yet | partial: `ci-status` and `pr-threads` pick `gh` or `az` from the pull-request URL or the git remote, report `no-host` for any other remote, and name only that CLI's sign-in (`gh auth login` or `az login`) (test_host_read.py::Live::test_missing_cli_no_remote_and_lookup_off, ::Live::test_not_signed_in_is_classified); there is no try-gh-then-az order |
| Who opened a PR and whether it merged, read with a short timeout and a stated reason on failure | `crav1-docs` | `crav1-docs/reference/pr-common.md` · 1.177.2 | `v2/crav1_2/host_read.py` | not yet | 2.0 ready check reads local files only; partial: host reads run under a short timeout, and a failure is a plain reason (`gh gave no answer within 8 s`, `gh is not signed in`), exit 0 and never a failed check (test_host_read.py::Live::test_timeout_says_so_plainly); neither word reads the PR's author or merge state; `host_write.pr_state` reads open, merged, closed and draft (test_host_write.py::State::test_github_states), still not the author |
| `find` lists open pull requests for a head branch; more than one is asked, never newest | `crav1-docs` | `crav1-docs/reference/pr-common.md` | `v2/crav1_2/host_write.py` | not yet | partial: `find_pr` lists the open pull requests for the head branch (test_host_write.py::OpenOrUpdate::test_github_opens_when_none_then_updates); with several it takes the first and does not ask |
| A PR that a skill reads or merges must be open; `checks` summarises policies; never bypass a check | `crav1-docs` | `crav1-docs/reference/pr-common.md` | `v2/crav1_2/ship_pr.py` | ported (test_ship_pr.py::GitHubInside::test_merge_refuses_until_every_check_is_green) | `ship merge` lists each check or Azure DevOps policy that is not green and refuses (the Azure classes reuse the test); a draft, closed or merged PR is refused (test_host_write.py::Merge::test_draft_closed_and_merged_are_refused); bypass and admin flags never start (test_host_write.py::AllowList::test_refused_flags_and_commands_off_the_list) |
| PR skills only read `claims.md`; they never write, clear or commit it | `crav1-docs` | `crav1-docs/reference/pr-common.md` · 1.151.0 | `v2/crav1_2/ready_check.py` | not yet | partial: 2.0 ready check reads claims, tested by `test_own_claim_is_not_held`; PR skills are not in 2.0 |
| `branch-check` deletes the source branch after merge unless another open PR uses it as base | `crav1-docs` | `crav1-docs/reference/pr-common.md` · 1.217.0 | `v2/crav1_2/host_write.py` | not yet | partial: the host deletes the source branch through its merge option (test_host_write.py::Merge::test_azure_complete_with_no_fast_forward); there is no check for another open PR based on it |
| Never start a browser or device-code sign-in; never print or store a token; secrets and personal data redacted | `crav1-docs` | `crav1-docs/reference/pr-common.md` | `v2/crav1_2/host_read.py` | not yet | partial: only listed read subcommands may start, as argument lists with no shell, and neither word writes a file (test_host_read.py::Live::test_only_read_only_commands_start, ::Recorded::test_neither_word_writes_a_file); no test for token output, and thread text is not run through redaction |
| Every host lookup stops at its timeout (10 seconds for Azure CLI, 8 for GitHub CLI); after one lookup gets no answer the run uses the recorded state and says `Host not reached, used the recorded state.` | `crav1-docs` | `crav1-docs/reference/pr-common.md` · 1.222.0 | none yet | not yet | several tasks at once are answered from one pass |

### C008: Explain the method, layout and first steps in the kit docs

The method, walkthroughs, kit glossary, docs index, skills list, file layout and marks reference.

1.x skills: `crav1-docs`. Status: `partial`. 21 functions.

| Function | 1.x skill | 1.x source | 2.0 home | Status | Note |
| --- | --- | --- | --- | --- | --- |
| Skills list by lane and group, six starters marked, with subagents, generated from `skills.yaml` | `crav1-docs` | `crav1-docs/reference/skills.md` | `v2/skills/crav1-2-help/` | not yet | partial: help lists six 2.0 skills, no lanes or subagent table |
| `index.yaml`: one entry per skill with lane, starter flag, page and purpose; help reads it first | `crav1-docs` | `crav1-docs/reference/index.yaml` · 1.106.0 | none yet | not yet |  |
| Guild routing: lanes, skills and subagents per lane, with a choice-words list for bots | `crav1-docs` | `crav1-docs/guild-routing.md` | none yet | not yet |  |
| Readiness marks `Reviewed:`, `(after: T#)`, `(after: PR n)`, `(step:)`, `(map:)`, claims, release gates | `crav1-docs` | `crav1-docs/concepts/data-layout.md` | `v2/crav1_2/ready_check.py` | not yet | only `(after:)` order is tested; 2.0 writes none of these marks (nearest 2.0 test: `test_ready_check.py::Parity::test_order_problems`); read side only; the single test covers `(after:)` order; marks are not written by 2.0 |
| All marks table generated from `marks.yaml`: parked, moved, UI, walk, build, claim and note marks | `crav1-docs` | `crav1-docs/concepts/data-layout.md` | none yet | not yet | 2.0 marks are `crav1-2:item` lines with `[src:]`, `[dec:]`, `[asm:]` tags |
| Spec sections the kit reads: Acceptance criteria, Open questions, Match, In the code, Trace, Linter | `crav1-docs` | `crav1-docs/concepts/data-layout.md` | `v2/crav1_2/templates/spec.md` | not yet | partial: the 2.0 template keeps Constraints, scenarios and Open questions only |
| `.crav1/` files: `kit.json` vendors, `flags.local.json`, `glossary-list.md`, `.gitignore` | `crav1-docs` | `crav1-docs/concepts/data-layout.md` · 1.204.0 | `v2/skills/crav1-2-todo/` | not yet | partial: 2.0 adds `.crav1/todos.md` and `todos.local.md`; the others belong to update-kit and glossary |
| The method: four phases (specify, plan, tasks, implement), working loop A to E, human gates between phases | `crav1-docs` | `crav1-docs/concepts/method.md` | none yet | not yet |  |
| A shipping or outside bug is `/crav1-fix-bug`, not a spec loop | `crav1-docs` | `crav1-docs/concepts/method.md` | none yet | not yet |  |
| Six starting points with first prompts: spark, ideas, bundle, existing repos, later dump, code change | `crav1-docs` | `crav1-docs/concepts/method.md` | none yet | not yet |  |
| Setup steps: short instructions, spec layout in git, skills, verification, template families, day-to-day | `crav1-docs` | `crav1-docs/concepts/method.md` | none yet | not yet |  |
| Minimal `spec.md` template with problem, goals, non-goals, acceptance and open questions | `crav1-docs` | `crav1-docs/concepts/method.md` | `v2/crav1_2/templates/spec.md` | ported (test_alpha6.py::Scenarios::test_template_has_scenarios_rules_and_limits) | 2.0 template writes acceptance as Given/When/Then scenarios with ids |
| Minimal `plan.md` and `tasks.md` templates with `## Linter`, `## Trace`, `(verify:)` and `(spec:)` | `crav1-docs` | `crav1-docs/concepts/method.md` | none yet | not yet | 2.0 has no plan or task writer |
| Best practices: small testable tasks, context hygiene, verify against the spec, repair the spec on drift | `crav1-docs` | `crav1-docs/concepts/method.md` | none yet | not yet |  |
| Kit glossary: abbreviations table (SDD, ADR, ADO, PR, EARS, BDD) and kit words | `crav1-docs` | `crav1-docs/concepts/glossary.md` | none yet | not yet | help concept mode reads it |
| First 15 minutes: pick an install path, open the repo, type `/crav1`, spark, tighten, plan, one task | `crav1-docs` | `crav1-docs/first-run.md` | none yet | not yet |  |
| Walkthrough from one sentence: greenfield and brownfield first prompts, branch prompt `feat/<slug>` or `spec/<slug>` | `crav1-docs` | `crav1-docs/from-nothing.md` | none yet | not yet |  |
| Walkthrough from one sentence: why the old first prompt is wrong, and the turn-by-turn table | `crav1-docs` | `crav1-docs/from-nothing.md` | none yet | not yet |  |
| Docs index: where next, by type, by reader, and the renamed-skills table | `crav1-docs` | `crav1-docs/README.md` · 1.56.0 | `v2/README.md` | not yet | partial: `v2/README.md` is a 2.0 manual, not an index |
| Bundled `crav1-docs/` is a compact edition; nine rule files copied byte for byte; each page ends with a `human:` link | `crav1-docs` | `crav1-docs/README.md` · 1.147.0 | none yet | not yet |  |
| Bundled `CHANGELOG.md` keeps the newest 15 releases and ends with a line to the full file | `crav1-docs` | `crav1-docs/CHANGELOG.md` · 1.147.0 | `v2/CHANGELOG.md` | not yet | partial: 2.0 has its own unreleased changelog; no bundled slice or pointer line |

### C009: Turn one sentence into a small slice with questions

Restate the spark, pick greenfield or brownfield, propose the smallest slice, and ask up to seven questions with assumptions and a branch prompt in one turn.

1.x skills: `crav1-spark-to-spec`. Status: `not yet`. 16 functions.

| Function | 1.x skill | 1.x source | 2.0 home | Status | Note |
| --- | --- | --- | --- | --- | --- |
| Greenfield mode: no application to change, or the user said greenfield; thin landscape is seeded after the answers | `crav1-spark-to-spec` | `crav1-spark-to-spec/SKILL.md` | none yet | not yet | 2.0 has no spec-writing skill; specs stay 1.x and 2.0 only adds linked lines |
| Brownfield mode: a real codebase is in context; the spark is a feature, v0 is this feature, not a rewrite | `crav1-spark-to-spec` | `crav1-spark-to-spec/SKILL.md` | none yet | not yet | |
| Mode when an existing `docs/specs/<old>/spec.md` is `@`-mentioned: still a spark, new slug unless the user says `extend` | `crav1-spark-to-spec` | `crav1-spark-to-spec/SKILL.md` | none yet | not yet | |
| Later feature on an existing `docs/system/`: new slug, constraints from the landscape then the app | `crav1-spark-to-spec` | `crav1-spark-to-spec/SKILL.md` | none yet | not yet | |
| A dump, many files, or several features or repos stops and points to `/crav1-bundle-to-specs` | `crav1-spark-to-spec` | `crav1-spark-to-spec/SKILL.md` | none yet | not yet | |
| A pile of ideas plus hunches for one feature points to `/crav1-ideas-to-spec` | `crav1-spark-to-spec` | `crav1-spark-to-spec/SKILL.md` | none yet | not yet | |
| Named repos with no feature sentence, where the job is the architecture the code shows, points to `/crav1-existing-to-specs` | `crav1-spark-to-spec` | `crav1-spark-to-spec/SKILL.md` | none yet | not yet | |
| First response restates the spark in one sentence, names the mode, and says what this turn will write to `docs/system/` | `crav1-spark-to-spec` | `crav1-spark-to-spec/SKILL.md` | none yet | not yet | |
| Proposes the smallest useful slice (what ships now versus later) | `crav1-spark-to-spec` | `crav1-spark-to-spec/SKILL.md` | none yet | not yet | |
| Asks at most 7 clarifying questions, multiple choice with an other option: user, job, today's pain, demo done-state, out of scope, constraints, failure | `crav1-spark-to-spec` | `crav1-spark-to-spec/SKILL.md` | none yet | not yet | |
| Greenfield picks no stack the user did not name; brownfield proposes no new stack or host | `crav1-spark-to-spec` | `crav1-spark-to-spec/SKILL.md` | none yet | not yet | |
| Lists numbered assumptions A1, A2 to use if a question is skipped; brownfield assumes the existing architecture is preserved | `crav1-spark-to-spec` | `crav1-spark-to-spec/SKILL.md` | `v2/skills/crav1-2-link-to-spec/references/cards.md` | not yet | partial: link-to-spec writes assumption lines from SoT gaps (test_link.py::WriteBack::test_assumption_batch_and_must_stays_a_source_item), not from a spark |
| Proposes a kebab slug and the `/crav1-create-feature-branch` Specify options (`feat/<slug>` first) for brownfield or a repo with commits; empty greenfield skips | `crav1-spark-to-spec` | `crav1-spark-to-spec/SKILL.md` · 1.17.0 | none yet | not yet | |
| Questions, assumptions and branch prompt are one prompt answered in one reply; the branch prompt is asked alone only when the reply skipped it | `crav1-spark-to-spec` | `crav1-spark-to-spec/SKILL.md` · 1.90.5 | none yet | not yet | |
| Stops and waits: no `spec.md` or `docs/system/` until the answers or "use your assumptions", and until the branch choice is done or skipped | `crav1-spark-to-spec` | `crav1-spark-to-spec/SKILL.md` | none yet | not yet | |
| Branch first when the repo has commits, through `/crav1-create-feature-branch` | `crav1-spark-to-spec` | `crav1-spark-to-spec/SKILL.md` · 1.17.0 | none yet | not yet | |

### C010: Write the first spec and seed system notes for a spark

Seed a thin `docs/system/`, write the spec by the fill rules, add the feature index row and picture, and end with the gaps left.

1.x skills: `crav1-spark-to-spec`. Status: `not yet`. 24 functions.

| Function | 1.x skill | 1.x source | 2.0 home | Status | Note |
| --- | --- | --- | --- | --- | --- |
| Seeds `docs/system/landscape.md`: short paragraph, v0 versus later, bulk A#, only constraints the repo or spark shows, one line per stated connection, empty feature index | `crav1-spark-to-spec` | `crav1-spark-to-spec/references/landscape.md` | none yet | not yet | |
| Seeds `docs/system/repos.md`: the repo in front of you, status `exists` or `proposed`, one boundaries line if shown, an empty `## Synced at` section | `crav1-spark-to-spec` | `crav1-spark-to-spec/references/landscape.md` | none yet | not yet | |
| Seeds `docs/system/diagrams.md`: one system-context diagram of what is actually there, no invented services | `crav1-spark-to-spec` | `crav1-spark-to-spec/references/landscape.md` | none yet | not yet | |
| Seeds `docs/system/adr/` only when a cross-cutting choice already had real alternatives | `crav1-spark-to-spec` | `crav1-spark-to-spec/references/landscape.md` | none yet | not yet | |
| Seeds or fills `glossary.md` from the repo, the spark and answers; meaning the source never states is `to be researched`; ordinary English and bare code identifiers are skipped | `crav1-spark-to-spec` | `crav1-spark-to-spec/references/landscape.md` · 1.3.0 | none yet | not yet | |
| Existing `glossary.md`: only new words are appended, in sorted place; existing rows and filled meanings are never edited | `crav1-spark-to-spec` | `crav1-spark-to-spec/references/landscape.md` · 1.84.0 | none yet | not yet | |
| Existing `docs/system/` is not rewritten, except the index row, a repo and ADR row for a new repo, glossary rows, and the picture update | `crav1-spark-to-spec` | `crav1-spark-to-spec/SKILL.md` | none yet | not yet | |
| Writes `docs/specs/<slug>/spec.md` from the template with a short slug from this idea, not the whole product name | `crav1-spark-to-spec` | `crav1-spark-to-spec/SKILL.md` | `v2/crav1_2/templates/` | not yet | partial: 2.0 ships a spec template with scenarios (`spec-template`) but no skill writes a spec from a spark |
| Fill rule: goals are outcomes; non-goals matter as much, and brownfield lists "do not replace existing auth" style non-goals | `crav1-spark-to-spec` | `crav1-spark-to-spec/references/spec-rules.md` · 1.95.1 | none yet | not yet | |
| Fill rule: journeys include one happy, one failure, one empty or first-run path of this feature | `crav1-spark-to-spec` | `crav1-spark-to-spec/references/spec-rules.md` · 1.95.1 | none yet | not yet | |
| Fill rule: each acceptance item is a yes/no checkbox testable by a stranger; unit, system or browser named only when obvious; no test list | `crav1-spark-to-spec` | `crav1-spark-to-spec/references/spec-rules.md` · 1.95.1 | `v2/skills/crav1-2-scenarios/SKILL.md` | not yet | partial: 2.0 keeps behaviour checks as Given/When/Then scenarios with ids; this skill writes checkboxes |
| Fill rule: open questions stay open; remaining assumptions go in a short `## Assumptions` section | `crav1-spark-to-spec` | `crav1-spark-to-spec/references/spec-rules.md` · 1.95.1 | none yet | not yet | |
| Brownfield does not respec the product or invent an architecture; only constraints that affect the slice are noted | `crav1-spark-to-spec` | `crav1-spark-to-spec/references/spec-rules.md` · 1.95.1 | none yet | not yet | |
| Adds one feature-index row on `docs/system/landscape.md` for a new spec folder (slug, path, repo, `v0`); `extend` adds no second row | `crav1-spark-to-spec` | `crav1-spark-to-spec/references/spec-rules.md` | none yet | not yet | |
| Picture update: adds what this pass added to the short description, the diagram and how the parts connect; never rewrites existing lines; no second turn | `crav1-spark-to-spec` | `crav1-spark-to-spec/SKILL.md` | none yet | not yet | |
| Slice `Synced at: <repo> <branch>@<short sha>, <date>` line on `spec.md` when only that slice's code was read; `repos.md` Synced at lines stay untouched | `crav1-spark-to-spec` | `crav1-spark-to-spec/references/landscape.md` · 1.84.0 | none yet | not yet | |
| Closing output: spec path and `docs/system/` paths written, mode, 3 to 5 decisions still worth arguing as a list, not a question | `crav1-spark-to-spec` | `crav1-spark-to-spec/SKILL.md` · 1.90.5 | none yet | not yet | |
| A bare `yes` after the closing decisions does not run the next skill | `crav1-spark-to-spec` | `crav1-spark-to-spec/SKILL.md` · 1.90.5 | none yet | not yet | |
| On a `spec/<slug>` branch the output says no implement there and does not list the later pull request | `crav1-spark-to-spec` | `crav1-spark-to-spec/SKILL.md` | none yet | not yet | |
| Last line counts gaps (acceptance not testable) and open questions: `Left: 2 gaps to tighten, 3 open questions. Next: /crav1-tighten-spec <slug>` | `crav1-spark-to-spec` | `crav1-spark-to-spec/SKILL.md` · 1.70.0 | `v2/crav1_2/ending.py` | not yet | partial: 2.0 endings use `Run next:` but no skill counts spec gaps |
| Last line when nothing is left: `Nothing left to tighten. Next: /crav1-plan-from-spec <slug>` | `crav1-spark-to-spec` | `crav1-spark-to-spec/SKILL.md` · 1.70.0 | none yet | not yet | |
| Uncommitted line is added when a file changed; the next step is not run | `crav1-spark-to-spec` | `crav1-spark-to-spec/SKILL.md` · 1.122.0 | none yet | not yet | |
| After a new spec folder on Azure Repos only, offers once to write `work-item.md`; no question on GitHub or other hosts | `crav1-spark-to-spec` | `crav1-spark-to-spec/SKILL.md` | none yet | not yet | |
| Refuses application code and `plan.md` unless asked; does not invent a company, market or user unless marked an assumption | `crav1-spark-to-spec` | `crav1-spark-to-spec/SKILL.md` | none yet | not yet | |

### C011: Turn a pile of ideas into a v0 with assumptions

Restate intent, cluster ideas, propose v0 against later, number assumptions, and run a short architecture interview.

1.x skills: `crav1-ideas-to-spec`. Status: `not yet`. 12 functions.

| Function | 1.x skill | 1.x source | 2.0 home | Status | Note |
| --- | --- | --- | --- | --- | --- |
| Whole message and every `@` file is the bundle; the user is never asked to label `Format:`, `Bundle:` or bullets; headings are honored when present | `crav1-ideas-to-spec` | `crav1-ideas-to-spec/SKILL.md` | none yet | not yet | 2.0 has no spec-writing skill; specs stay 1.x |
| Two or more v0 feature slices or two or more repos writes nothing and sends the user to `/crav1-bundle-to-specs` with the same `@` refs | `crav1-ideas-to-spec` | `crav1-ideas-to-spec/SKILL.md` | none yet | not yet | |
| Named repos and no idea pile, where the job is the architecture the code shows, goes to `/crav1-existing-to-specs` | `crav1-ideas-to-spec` | `crav1-ideas-to-spec/SKILL.md` | none yet | not yet | |
| Capture restates intent (who, job, outcome, UX), hunches (stack, shape, constraints) and undecided items, quoting the user's phrases | `crav1-ideas-to-spec` | `crav1-ideas-to-spec/SKILL.md` | none yet | not yet | |
| Clusters ideas and marks duplicates and contradictions (two claims that cannot both be v0) | `crav1-ideas-to-spec` | `crav1-ideas-to-spec/SKILL.md` | none yet | not yet | |
| Proposes v0 versus later, preferring to cut hunches not needed for the v0 demo | `crav1-ideas-to-spec` | `crav1-ideas-to-spec/SKILL.md` | none yet | not yet | |
| Asks at most 5 product questions when journeys, non-goals or done are mushy; a clear v0 skips them | `crav1-ideas-to-spec` | `crav1-ideas-to-spec/SKILL.md` | none yet | not yet | |
| Numbers assumptions A1... in the first response | `crav1-ideas-to-spec` | `crav1-ideas-to-spec/SKILL.md` | none yet | not yet | |
| First response writes no files and does not start the architecture interview until the user answers or says "use assumptions and continue" | `crav1-ideas-to-spec` | `crav1-ideas-to-spec/SKILL.md` | none yet | not yet | |
| Architecture interview: at most 7 technical questions (boundary, data, control flow, auth, failure, stated constraints, what must not change) as options | `crav1-ideas-to-spec` | `crav1-ideas-to-spec/references/interview.md` · 1.71.0 | none yet | not yet | |
| Offers 2 to 3 architecture options at one abstraction level, each with a shape, one good and one bad; picks no winner unless the user did | `crav1-ideas-to-spec` | `crav1-ideas-to-spec/references/interview.md` · 1.71.0 | none yet | not yet | |
| Lists which hunches would become ADRs and which stay implementation details outside requirements; stops again | `crav1-ideas-to-spec` | `crav1-ideas-to-spec/references/interview.md` · 1.71.0 | none yet | not yet | |

### C012: Write the first spec, system notes, diagrams and ADRs for an idea pile

Branch first, seed a thin `docs/system/`, write the spec, diagrams and ADRs, and update the feature index and picture.

1.x skills: `crav1-ideas-to-spec`. Status: `not yet`. 21 functions.

| Function | 1.x skill | 1.x source | 2.0 home | Status | Note |
| --- | --- | --- | --- | --- | --- |
| Branch first when the repo has commits, through `/crav1-create-feature-branch`; no spec or system files until the branch choice is done or skipped | `crav1-ideas-to-spec` | `crav1-ideas-to-spec/SKILL.md` · 1.17.0 | none yet | not yet | |
| Seeds a thin `docs/system/` when missing: `landscape.md`, `repos.md`, `diagrams.md`, `glossary.md`, and an ADR only for a cross-cutting choice with alternatives | `crav1-ideas-to-spec` | `crav1-ideas-to-spec/references/landscape.md` | none yet | not yet | |
| Glossary rows only for words the source already uses; unstated meaning is `to be researched`; existing glossary gets only new rows in sorted place | `crav1-ideas-to-spec` | `crav1-ideas-to-spec/references/landscape.md` · 1.84.0 | none yet | not yet | |
| A needed new repo gets a landscape ADR and a `repos.md` row before the spec; nothing else in an existing landscape is rewritten | `crav1-ideas-to-spec` | `crav1-ideas-to-spec/references/landscape.md` | none yet | not yet | |
| When the run read a whole repo, sets that repo's `Synced at` line in `repos.md` (`- <repo> <branch>@<short sha>, <date>`), replacing only that line, adding the section if missing | `crav1-ideas-to-spec` | `crav1-ideas-to-spec/references/landscape.md` · 1.84.0 | none yet | not yet | |
| When the run read only one slice, writes or updates `Synced at: <repo> <branch>@<short sha>, <date>` on that slice's `spec.md`; unread repos get no stamp | `crav1-ideas-to-spec` | `crav1-ideas-to-spec/references/landscape.md` · 1.84.0 | none yet | not yet | |
| `spec.md` from the template plus `## Constraints` (accepted ones only), `## Assumptions` and `## Trace` (idea cluster to section) | `crav1-ideas-to-spec` | `crav1-ideas-to-spec/SKILL.md` | `v2/crav1_2/templates/` | not yet | partial: 2.0 spec template has scenarios, rules and limits but no skill writes the spec from a pile |
| Acceptance stays a yes/no checkbox; unit, system or browser named only when obvious from the source; no test list | `crav1-ideas-to-spec` | `crav1-ideas-to-spec/SKILL.md` | `v2/skills/crav1-2-scenarios/SKILL.md` | not yet | partial: 2.0 expresses behaviour checks as Given/When/Then scenarios |
| `diagrams.md` with at least a context diagram and a v0 happy-path sequence; state or data model only when needed | `crav1-ideas-to-spec` | `crav1-ideas-to-spec/references/diagrams.md` | none yet | not yet | |
| Diagram type choice: mermaid for graph, sequence, state, entity and deploy views; ASCII for trees, field tables, CLI layouts and a linear pipeline | `crav1-ideas-to-spec` | `crav1-ideas-to-spec/references/diagrams.md` | none yet | not yet | |
| Never the same view as both mermaid and ASCII; class diagrams, every microservice and CI/CD are skipped | `crav1-ideas-to-spec` | `crav1-ideas-to-spec/references/diagrams.md` | none yet | not yet | |
| A diagram that encodes a decision needs an ADR or a `proposed` caption | `crav1-ideas-to-spec` | `crav1-ideas-to-spec/references/diagrams.md` | none yet | not yet | |
| ADRs only for choices with real alternatives; hunches with no alternative become constraints; default status `proposed` | `crav1-ideas-to-spec` | `crav1-ideas-to-spec/SKILL.md` | none yet | not yet | |
| Exports are projections; if they conflict with `spec.md`, the spec wins and the export is fixed | `crav1-ideas-to-spec` | `crav1-ideas-to-spec/SKILL.md` | none yet | not yet | |
| Optional short `notes.md` in the spec folder so the raw pile is not lost | `crav1-ideas-to-spec` | `crav1-ideas-to-spec/SKILL.md` | none yet | not yet | |
| One feature-index row on `docs/system/landscape.md` for a new spec folder; no second row for an existing slug | `crav1-ideas-to-spec` | `crav1-ideas-to-spec/SKILL.md` | none yet | not yet | |
| Picture update: adds new facts to the short description, diagram and connections; existing lines and glossary rows are not rewritten | `crav1-ideas-to-spec` | `crav1-ideas-to-spec/SKILL.md` | none yet | not yet | |
| Closing output: paths written, ADRs captured versus still open, 3 to 5 remaining arguments; no pull request listed on a `spec/<slug>` branch | `crav1-ideas-to-spec` | `crav1-ideas-to-spec/SKILL.md` | none yet | not yet | |
| Last line `Left: N gaps to tighten, M open questions. Next: /crav1-tighten-spec <slug>`, or `Nothing left to tighten. Next: /crav1-plan-from-spec <slug>`; Uncommitted line when a file changed | `crav1-ideas-to-spec` | `crav1-ideas-to-spec/SKILL.md` · 1.70.0 | `v2/crav1_2/ending.py` | not yet | partial: 2.0 endings use `Run next:`; no skill counts spec gaps |
| Azure Repos only: one optional offer to write `work-item.md` for a new spec folder | `crav1-ideas-to-spec` | `crav1-ideas-to-spec/SKILL.md` | none yet | not yet | |
| Refuses application code, and `plan.md` unless asked | `crav1-ideas-to-spec` | `crav1-ideas-to-spec/SKILL.md` | none yet | not yet | |

### C013: Map a pile of notes and repos into features and repos

Label each input intent or context, propose v0 against later, feature slugs, the repo map and bulk assumptions, and interview only mushy slugs.

1.x skills: `crav1-bundle-to-specs`. Status: `not yet`. 13 functions.

| Function | 1.x skill | 1.x source | 2.0 home | Status | Note |
| --- | --- | --- | --- | --- | --- |
| Intake is everything after the command and every `@`; the user is not asked to label intent versus context | `crav1-bundle-to-specs` | `crav1-bundle-to-specs/SKILL.md` | `v2/skills/crav1-2-add-to-sot/references/from-sources.md` | not yet | partial: `from-sources` captures files as thin notes but does not partition them into slices |
| Intent versus context: notes, briefs, screenshots, diagrams, PDFs, chat are intent; existing code and other repos are context, not a second product spec | `crav1-bundle-to-specs` | `crav1-bundle-to-specs/SKILL.md` | none yet | not yet | |
| An `@` codebase with no other word defaults to "new system, this code is context"; `extract-as-is` is an explicit override that still partitions into slices | `crav1-bundle-to-specs` | `crav1-bundle-to-specs/SKILL.md` | none yet | not yet | |
| Named repos and no intake files, where the job is one architecture spec, goes to `/crav1-existing-to-specs` | `crav1-bundle-to-specs` | `crav1-bundle-to-specs/SKILL.md` | none yet | not yet | |
| A one-liner with no files goes to `/crav1-spark-to-spec`; one pile for one feature and one repo is fine for `/crav1-ideas-to-spec` but may continue here | `crav1-bundle-to-specs` | `crav1-bundle-to-specs/SKILL.md` | none yet | not yet | |
| Map step labels each `@` intent or context (user can flip a label) | `crav1-bundle-to-specs` | `crav1-bundle-to-specs/SKILL.md` | none yet | not yet | |
| Map proposes v0 versus later and feature slugs, preferring to cut hunches not needed for the v0 demo | `crav1-bundle-to-specs` | `crav1-bundle-to-specs/SKILL.md` | none yet | not yet | |
| Map proposes the repo map (1 to N): purpose, create versus exists, what must not cross a boundary; status `proposed` until a URL exists | `crav1-bundle-to-specs` | `crav1-bundle-to-specs/SKILL.md` | none yet | not yet | |
| Map publishes bulk program-level assumptions A1... (user, system demo, shared non-goals, repo boundaries, export format, constraints) | `crav1-bundle-to-specs` | `crav1-bundle-to-specs/SKILL.md` | none yet | not yet | |
| Each slug is flagged ready or mushy (no who/job/outcome, no demoable done-state, contradicts itself, unaccepted repo split, mostly later); the user may override | `crav1-bundle-to-specs` | `crav1-bundle-to-specs/SKILL.md` | none yet | not yet | |
| Map stops with no files; confirming the map confirms the bulk assumptions unless edited | `crav1-bundle-to-specs` | `crav1-bundle-to-specs/SKILL.md` | none yet | not yet | |
| Mushy interview: parent only, only mushy slugs, at most 5 questions per slug, landscape questions never re-asked | `crav1-bundle-to-specs` | `crav1-bundle-to-specs/references/interview.md` · 1.71.0 | none yet | not yet | |
| "Use assumptions" makes a mushy slug ready; leftovers become Open questions in its spec | `crav1-bundle-to-specs` | `crav1-bundle-to-specs/references/interview.md` · 1.71.0 | none yet | not yet | |

### C014: Write the system notes for a bundle

Write landscape, repos, diagrams, cross-cutting ADRs and glossary once, then the feature index and picture.

1.x skills: `crav1-bundle-to-specs`. Status: `not yet`. 12 functions.

| Function | 1.x skill | 1.x source | 2.0 home | Status | Note |
| --- | --- | --- | --- | --- | --- |
| Branch first when the repo has commits; intake uses one branch for the whole dump (landscape kebab or `system`) | `crav1-bundle-to-specs` | `crav1-bundle-to-specs/references/landscape.md` | none yet | not yet | |
| Writes `docs/system/landscape.md` with v0 versus later, bulk A#, connections, and a feature index filled after the workers return | `crav1-bundle-to-specs` | `crav1-bundle-to-specs/references/landscape.md` | none yet | not yet | |
| Writes `repos.md` for 1 to N repos with an empty `## Synced at` section and the `Work items go to` column left empty | `crav1-bundle-to-specs` | `crav1-bundle-to-specs/references/landscape.md` | none yet | not yet | |
| Writes `docs/system/diagrams.md` with a system-context flowchart across repos; slice sequences stay in the slice; ASCII for trees; no duplicate views | `crav1-bundle-to-specs` | `crav1-bundle-to-specs/references/diagrams.md` | none yet | not yet | |
| Writes cross-cutting ADRs only; hunches with no alternative become constraints on `landscape.md`; status `proposed` until accepted | `crav1-bundle-to-specs` | `crav1-bundle-to-specs/references/landscape.md` | none yet | not yet | |
| Writes or fills `glossary.md` in the same pass; unstated meaning is `to be researched`; existing glossary gets only new sorted rows | `crav1-bundle-to-specs` | `crav1-bundle-to-specs/references/landscape.md` · 1.84.0 | none yet | not yet | |
| Existing `docs/system/` is not rewritten except Synced at lines of repos read whole, glossary rows, the index and the picture | `crav1-bundle-to-specs` | `crav1-bundle-to-specs/references/landscape.md` | none yet | not yet | |
| Whole repo read: sets that repo's `Synced at` line in `repos.md`, touching only repos read; notes alone are not a repo read | `crav1-bundle-to-specs` | `crav1-bundle-to-specs/references/landscape.md` · 1.84.0 | none yet | not yet | |
| Slice-only read: workers get repo, branch, sha and date and write the slice `Synced at:` line on `spec.md`; workers never invent one | `crav1-bundle-to-specs` | `crav1-bundle-to-specs/references/worker.md` · 1.84.0 | none yet | not yet | |
| No `tasks.md`, no `git init`, no remotes and no code unless the user explicitly asked to create repos | `crav1-bundle-to-specs` | `crav1-bundle-to-specs/references/landscape.md` | none yet | not yet | |
| Index step: after workers return, fills the landscape feature index (slug, spec path, repos); slice specs are not rewritten | `crav1-bundle-to-specs` | `crav1-bundle-to-specs/SKILL.md` | none yet | not yet | |
| Picture update after the index; workers never touch it; existing lines and glossary rows stay | `crav1-bundle-to-specs` | `crav1-bundle-to-specs/SKILL.md` | none yet | not yet | |

### C015: Write one spec per feature in parallel workers

Launch one slice worker per ready slug, with fixed input and a status block, then report what is left.

1.x skills: `crav1-bundle-to-specs`. Status: `not yet`. 14 functions.

| Function | 1.x skill | 1.x source | 2.0 home | Status | Note |
| --- | --- | --- | --- | --- | --- |
| Launches one `crav1-bundle-slice-agent` per accepted v0 slug; later items stay on the landscape as later | `crav1-bundle-to-specs` | `crav1-bundle-to-specs/SKILL.md` · 1.56.0 | none yet | not yet | 2.0 agents are the gap finder and the source extractor only |
| Ready slugs may run in parallel; a worker starts only when its slug is ready or bulk-assumed | `crav1-bundle-to-specs` | `crav1-bundle-to-specs/SKILL.md` | none yet | not yet | |
| Worker input is exactly: slug and cluster, `docs/system/` paths, refs, bulk A#, mushy answers, formats, repos, optional Synced at, optional source folders, template paths | `crav1-bundle-to-specs` | `crav1-bundle-to-specs/references/worker.md` | none yet | not yet | |
| Worker writes `spec.md` (with `## Repos`, `## Constraints`, `## Assumptions`, `## Trace`), slice `diagrams.md`, slice ADRs, `export/`, optional `notes.md` | `crav1-bundle-to-specs` | `crav1-bundle-to-specs/references/worker.md` | none yet | not yet | |
| Worker copies applicable bulk A# and adds slice-local A# only when intake forces a guess; ungrounded requirements become Open questions | `crav1-bundle-to-specs` | `crav1-bundle-to-specs/references/worker.md` | none yet | not yet | |
| Worker must not interview, edit another slug, rewrite `docs/system/`, write code, `plan.md`, `tasks.md`, `work-item.md`, `docs/sources/`, or commit | `crav1-bundle-to-specs` | `crav1-bundle-to-specs/references/worker.md` | none yet | not yet | |
| Worker ends with a `STATUS: done \| blocked` block (slug, paths, detail) | `crav1-bundle-to-specs` | `crav1-bundle-to-specs/references/worker.md` | none yet | not yet | |
| One feature and one repo after Map: the parent writes that slug itself and still writes a thin `docs/system/` | `crav1-bundle-to-specs` | `crav1-bundle-to-specs/SKILL.md` | none yet | not yet | |
| Closing output: paths written, ready versus interviewed slugs, landscape versus slice ADRs and open ones, 3 to 5 remaining arguments | `crav1-bundle-to-specs` | `crav1-bundle-to-specs/SKILL.md` | none yet | not yet | |
| Last line counted per slug and summed: `Left: N gaps to tighten, M open questions across K specs. Next: /crav1-tighten-spec <first slug>`, or `Nothing left to tighten. Next: /crav1-plan-from-spec <slug>` | `crav1-bundle-to-specs` | `crav1-bundle-to-specs/SKILL.md` · 1.70.0 | none yet | not yet | |
| Does not commit; the Uncommitted line is the reminder; the next step is not run | `crav1-bundle-to-specs` | `crav1-bundle-to-specs/SKILL.md` | none yet | not yet | |
| Azure Repos only: one question listing every new spec folder without `work-item.md`; slice workers do not ask | `crav1-bundle-to-specs` | `crav1-bundle-to-specs/SKILL.md` | none yet | not yet | |
| Later features are told to use `/crav1-spark-to-spec` or `/crav1-ideas-to-spec` with `@docs/system/` and a new slug; a new repo means landscape ADR, `repos.md` row, spec, index row | `crav1-bundle-to-specs` | `crav1-bundle-to-specs/SKILL.md` | none yet | not yet | |
| Refuses application code and `plan.md` unless asked; does not specify in its own voice for more than one slug | `crav1-bundle-to-specs` | `crav1-bundle-to-specs/SKILL.md` | none yet | not yet | |

### C016: Start specs from existing repos

Ask repos-only or repos-and-bundle and one spec or one per feature, skip what the message answers, and never read an unnamed checkout.

1.x skills: `crav1-existing-to-specs`. Status: `not yet`. 9 functions.

| Function | 1.x skill | 1.x source | 2.0 home | Status | Note |
| --- | --- | --- | --- | --- | --- |
| Opening question 1: `repos-only` or `repos-and-bundle` | `crav1-existing-to-specs` | `crav1-existing-to-specs/SKILL.md` · 1.56.0 | none yet | not yet | |
| Opening question 2: `one-spec` or `spec-per-feature` | `crav1-existing-to-specs` | `crav1-existing-to-specs/SKILL.md` · 1.56.0 | none yet | not yet | |
| Skip an opening question the message already answers (no files = repos only, a dump = bundle) | `crav1-existing-to-specs` | `crav1-existing-to-specs/SKILL.md` | none yet | not yet | |
| Route table: four answer pairs pick repos-only or repos-and-bundle branch; bundle with one spec is context only | `crav1-existing-to-specs` | `crav1-existing-to-specs/SKILL.md` · 1.56.0 | none yet | not yet | |
| Choice words taken as given for a person, bot, or headless run | `crav1-existing-to-specs` | `crav1-existing-to-specs/SKILL.md` · 1.56.0 | none yet | not yet | |
| Headless run with a missing choice stops and lists the valid words | `crav1-existing-to-specs` | `crav1-existing-to-specs/SKILL.md` | none yet | not yet | |
| No repo named: stop and ask; never read the open checkout on its own | `crav1-existing-to-specs` | `crav1-existing-to-specs/SKILL.md` · 1.9.0 | none yet | not yet | recheck is the one exception |
| Named repo means a checkout, a path, or "this repo"; a bare URL is refused, no clone | `crav1-existing-to-specs` | `crav1-existing-to-specs/branches/repos-only/BRANCH.md` · 1.9.0 | none yet | not yet | |
| `recheck` / `repos-vs-specs` skips the opening questions and loads only the recheck branch | `crav1-existing-to-specs` | `crav1-existing-to-specs/SKILL.md` · 1.108.0 | none yet | not yet | |

### C017: Write an architecture spec from repos

Confirm what the code shows, accept or leave out guesses, and write the architecture spec, left-out list and system notes, adding only new lines on a re-read.

1.x skills: `crav1-existing-to-specs`. Status: `not yet`. 30 functions.

| Function | 1.x skill | 1.x source | 2.0 home | Status | Note |
| --- | --- | --- | --- | --- | --- |
| Name the pass before reading: first write, missing architecture spec, or later re-read | `crav1-existing-to-specs` | `crav1-existing-to-specs/branches/repos-only/references/already-there.md` · 1.11.0 | none yet | not yet | |
| A real note vs the untouched template (template sentence, sample diagram) decides what "already there" means | `crav1-existing-to-specs` | `crav1-existing-to-specs/branches/repos-only/references/already-there.md` · 1.11.0 | none yet | not yet | |
| Several named repos: ask where the files go (one option per repo, or a new clean repo) before the read | `crav1-existing-to-specs` | `crav1-existing-to-specs/branches/repos-only/BRANCH.md` · 1.9.0 | none yet | not yet | one repo is the destination with no question |
| `A new clean repo`: `git init`, no remote, named from the code or `architecture`, created only when about to write | `crav1-existing-to-specs` | `crav1-existing-to-specs/branches/repos-only/BRANCH.md` · 1.9.0 | none yet | not yet | |
| Confirm the read in four kinds of section (each repo, inferred, links, left out), all in one questions call; nothing written between answers | `crav1-existing-to-specs` | `crav1-existing-to-specs/branches/repos-only/references/read.md` · 1.12.0 | none yet | not yet | one call since 1.70.0 |
| Named-repo section: confirmed facts with a path each; card `Write every fact`, `Write none`, `I will edit this section` | `crav1-existing-to-specs` | `crav1-existing-to-specs/branches/repos-only/references/read.md` · 1.12.0 | none yet | not yet | a fact with no path is not confirmed |
| Inferred section: guesses stay out until accepted; card `Accept none`, `Accept every guess`, edit | `crav1-existing-to-specs` | `crav1-existing-to-specs/branches/repos-only/references/read.md` · 1.12.0 | none yet | not yet | |
| Links section: only code that reaches another named repo; one repo says "Only one repo was named."; none found says so; no option accepts a guessed link | `crav1-existing-to-specs` | `crav1-existing-to-specs/branches/repos-only/references/read.md` · 1.12.0 | none yet | not yet | |
| Left-out section card: keep every line, accept every line, dismiss every line, or edit | `crav1-existing-to-specs` | `crav1-existing-to-specs/branches/repos-only/references/read.md` · 1.12.0 | none yet | not yet | |
| `I will edit this section`: wait for the edit, take it as the answer; struck facts and unproven additions stay out; per-line accept, keep, or dismiss marks | `crav1-existing-to-specs` | `crav1-existing-to-specs/branches/repos-only/references/read.md` · 1.12.0 | none yet | not yet | an unmarked line stays left out |
| Every item stays listed in its section; already-written facts and links are marked as already written | `crav1-existing-to-specs` | `crav1-existing-to-specs/branches/repos-only/references/read.md` · 1.12.0 | none yet | not yet | |
| Each re-read checks every `left-out.md` line against the code; a shown fact or link graduates and leaves the file | `crav1-existing-to-specs` | `crav1-existing-to-specs/branches/repos-only/references/read.md` · 1.12.0 | none yet | not yet | a similar name or README wish is not enough |
| Branch step in the destination repo through create-feature-branch: `feat/architecture`, `spec/architecture`, stay; typed name accepted | `crav1-existing-to-specs` | `crav1-existing-to-specs/branches/repos-only/BRANCH.md` · 1.9.0 | none yet | not yet | skipped for a repo with no commits and on a re-read that adds nothing |
| Skip writing when every confirmed fact is already a line: say the files are current | `crav1-existing-to-specs` | `crav1-existing-to-specs/branches/repos-only/BRANCH.md` · 1.11.0 | none yet | not yet | a missing `docs/architecture/spec.md` is never "current" |
| Write `docs/architecture/spec.md` (locked path, outside `docs/system` and `docs/specs`) from the skill's spec template | `crav1-existing-to-specs` | `crav1-existing-to-specs/branches/repos-only/assets/spec.md` · 1.9.0 | none yet | not yet | |
| Spec fill: Confirmed with paths, Accepted from a guess labelled, How the repos connect lines, Open questions; no Left out heading | `crav1-existing-to-specs` | `crav1-existing-to-specs/branches/repos-only/references/first-write.md` · 1.12.0 | none yet | not yet | |
| Write `docs/architecture/left-out.md`: Left out, Dismissed, and removal rules; every line says the code does not show it | `crav1-existing-to-specs` | `crav1-existing-to-specs/branches/repos-only/references/first-write.md` · 1.12.0 | none yet | not yet | accepted line moves to the spec as accepted, not as a link |
| First write also fills `landscape.md` (paragraph, connection lines, v0, bulk assumptions, constraints, one feature-index row `architecture`) | `crav1-existing-to-specs` | `crav1-existing-to-specs/branches/repos-only/references/first-write.md` · 1.9.0 | none yet | not yet | `None the code states.` when nothing is stated |
| First write fills `repos.md` rows (status, URL, boundaries only when shown) and adds an empty `Work items go to` column | `crav1-existing-to-specs` | `crav1-existing-to-specs/branches/repos-only/references/first-write.md` · 1.50.0 | none yet | not yet | never fills a work item home |
| First write draws one context diagram: nodes are the named repos, an edge only when the code shows it | `crav1-existing-to-specs` | `crav1-existing-to-specs/branches/repos-only/references/first-write.md` · 1.9.0 | none yet | not yet | |
| `glossary.md` from code terms only; `to be researched` when the code gives no meaning; written even with no rows | `crav1-existing-to-specs` | `crav1-existing-to-specs/branches/repos-only/references/first-write.md` | none yet | not yet | |
| ADR only where the code shows a real choice with real alternatives | `crav1-existing-to-specs` | `crav1-existing-to-specs/branches/repos-only/references/first-write.md` · 1.9.0 | none yet | not yet | |
| Missing-architecture-spec pass: write spec and left-out file; leave existing system notes untouched except a `Synced at` line | `crav1-existing-to-specs` | `crav1-existing-to-specs/branches/repos-only/references/first-write.md` · 1.11.0 | none yet | not yet | |
| Later re-read adds only new lines to the spec and each system note; never rewrites, reorders, or deletes an existing line | `crav1-existing-to-specs` | `crav1-existing-to-specs/branches/repos-only/references/later-re-read.md` · 1.11.0 | none yet | not yet | |
| Re-read per-file rules: short description sentence, connection bullets, diagram nodes and edges, repo rows, glossary rows in sorted place, ADR, index row | `crav1-existing-to-specs` | `crav1-existing-to-specs/branches/repos-only/references/later-re-read.md` · 1.84.0 | none yet | not yet | |
| Re-read moves parts of a `Decided, not built yet` block up to Confirmed when the code now shows them; never reads `docs/architecture/designs/` | `crav1-existing-to-specs` | `crav1-existing-to-specs/branches/repos-only/references/later-re-read.md` · 1.181.0 | none yet | not yet | |
| `Synced at` line per repo and branch in `repos.md`: `- repo branch@sha7, date`, replaced in place, sorted, only for repos read | `crav1-existing-to-specs` | `crav1-existing-to-specs/branches/repos-only/references/synced-at.md` · 1.84.0 | none yet | not yet | on the missing-spec pass only when `repos.md` exists |
| Handoff from read-environment: add new architecture lines marked `Seen in <host> <environment>.`, keep `shared with prod` or `prod only` labels, write nothing when the spec is missing | `crav1-existing-to-specs` | `crav1-existing-to-specs/branches/repos-only/BRANCH.md` | none yet | not yet | |
| Handoff from read-environment: a left-out line the environment now shows comes off `left-out.md` | `crav1-existing-to-specs` | `crav1-existing-to-specs/branches/repos-only/BRANCH.md` | none yet | not yet | |
| Repos-only report: pass name, paths written, counts (confirmed, accepted, left out, dismissed), link found or not, `Run next: nothing needed now.`, Uncommitted line | `crav1-existing-to-specs` | `crav1-existing-to-specs/branches/repos-only/BRANCH.md` · 1.122.0 | none yet | not yet | says `spec/architecture` is specify-only when chosen |

### C018: Match a dump against existing code, one spec per slice

Map each slice of a dump to done, partial or not in the code, seed the system notes, and write one spec per slice.

1.x skills: `crav1-existing-to-specs`. Status: `not yet`. 18 functions.

| Function | 1.x skill | 1.x source | 2.0 home | Status | Note |
| --- | --- | --- | --- | --- | --- |
| Where specs go (bundle route): options per `@`-mentioned repo plus `A new clean repo`; no typed path; no files; bundle-only repos not offered | `crav1-existing-to-specs` | `crav1-existing-to-specs/branches/repos-and-bundle/BRANCH.md` · 1.0.0 | none yet | not yet | |
| Bundle route created clean repo named from the dump or `system`, only after the map is confirmed | `crav1-existing-to-specs` | `crav1-existing-to-specs/branches/repos-and-bundle/BRANCH.md` · 1.0.0 | none yet | not yet | |
| Refuse a greenfield input: one line goes to spark, a pile of ideas to ideas or bundle; do not match a brief to empty code | `crav1-existing-to-specs` | `crav1-existing-to-specs/branches/repos-and-bundle/BRANCH.md` · 1.0.0 | none yet | not yet | |
| Map: per slice a slug, title, repo, first match `done` / `partial` / `not in the code`, evidence paths, code facts vs dump-only facts | `crav1-existing-to-specs` | `crav1-existing-to-specs/branches/repos-and-bundle/BRANCH.md` · 1.0.0 | none yet | not yet | a not-in-code slice is still listed |
| Map lists code no slice covers on the side (repo, path, one line) | `crav1-existing-to-specs` | `crav1-existing-to-specs/branches/repos-and-bundle/BRANCH.md` · 1.0.0 | none yet | not yet | |
| Facts treated as accepted go on the map; a fact left off stays inferred | `crav1-existing-to-specs` | `crav1-existing-to-specs/branches/repos-and-bundle/BRANCH.md` · 1.0.0 | none yet | not yet | |
| Map confirm: findings table then one card, `yes (Recommended)` or typed changes; no `Edits` option; a map edit is the confirmation | `crav1-existing-to-specs` | `crav1-existing-to-specs/branches/repos-and-bundle/BRANCH.md` · 1.145.0 | none yet | not yet | card shape from the standing rules |
| One branch for the whole dump through create-feature-branch (`feat/<landscape>` or `system`, `spec/…`, stay) | `crav1-existing-to-specs` | `crav1-existing-to-specs/branches/repos-and-bundle/BRANCH.md` · 1.0.0 | none yet | not yet | |
| Seed `docs/system/` (landscape, repos, diagrams, glossary, ADR only for a real choice) from repos and the confirmed match, no intake interview | `crav1-existing-to-specs` | `crav1-existing-to-specs/branches/repos-and-bundle/references/landscape.md` · 1.0.0 | none yet | not yet | glossary seeded in the same pass since 1.3.0 |
| `## Code with no slice` section in the landscape from the map's uncovered code | `crav1-existing-to-specs` | `crav1-existing-to-specs/branches/repos-and-bundle/references/landscape.md` · 1.31.0 | none yet | not yet | |
| Existing `docs/system/`: fill gaps only (unlisted repo rows, new ADR, missing diagram, glossary rows in sorted place); never set an existing `Synced at` | `crav1-existing-to-specs` | `crav1-existing-to-specs/branches/repos-and-bundle/references/landscape.md` | none yet | not yet | |
| One `docs/specs/<slug>/spec.md` per confirmed slice, written in chat or by one worker per slug; no match-slice subagent | `crav1-existing-to-specs` | `crav1-existing-to-specs/branches/repos-and-bundle/BRANCH.md` · 1.0.0 | none yet | not yet | workers never edit `docs/system/` |
| Done and partial slice spec: Status, What the dump says, In the code (partial names what is missing), three-way Trace, open questions left open | `crav1-existing-to-specs` | `crav1-existing-to-specs/branches/repos-and-bundle/references/slice.md` | none yet | not yet | no invented acceptance criteria or journeys |
| `not in the code` slice stays thin: status, dump text, one sentence, empty Trace, open questions | `crav1-existing-to-specs` | `crav1-existing-to-specs/branches/repos-and-bundle/references/slice.md` | none yet | not yet | not thickened or planned here |
| Worker handoff must carry match status and trace, and ends with a `STATUS:` block; a worker without them does not write | `crav1-existing-to-specs` | `crav1-existing-to-specs/branches/repos-and-bundle/references/slice.md` | none yet | not yet | |
| One feature-index row per slice on the landscape with the match status in Notes; no duplicate row for a slug | `crav1-existing-to-specs` | `crav1-existing-to-specs/branches/repos-and-bundle/BRANCH.md` · 1.0.0 | none yet | not yet | |
| Picture update after the index (short description, diagram, connections) without a second turn | `crav1-existing-to-specs` | `crav1-existing-to-specs/branches/repos-and-bundle/BRANCH.md` | none yet | not yet | shares rules with refresh-system-notes |
| Bundle-route report: paths written, done / partial / not in the code counts, where the uncovered-code note is, Run next `/crav1-tighten-spec <first slug>` | `crav1-existing-to-specs` | `crav1-existing-to-specs/branches/repos-and-bundle/BRANCH.md` · 1.122.0 | none yet | not yet | |

### C019: Recheck repos against specs

Find code no spec covers and spec claims whose code is gone, refresh the landscape list, and offer a card per gap.

1.x skills: `crav1-existing-to-specs`. Status: `not yet`. 18 functions.

| Function | 1.x skill | 1.x source | 2.0 home | Status | Note |
| --- | --- | --- | --- | --- | --- |
| Recheck repos: the named ones, else every row of `docs/system/repos.md`; none: stop (headless message) | `crav1-existing-to-specs` | `crav1-existing-to-specs/branches/recheck/BRANCH.md` · 1.108.0 | none yet | not yet | |
| Recheck optional path scope narrows units and stale-claim checks | `crav1-existing-to-specs` | `crav1-existing-to-specs/branches/recheck/BRANCH.md` · 1.108.0 | none yet | not yet | |
| Recheck `since` word compares only code changed after the repo's `Synced at`; no line means whole repo, said aloud | `crav1-existing-to-specs` | `crav1-existing-to-specs/branches/recheck/references/units.md` · 1.108.0 | none yet | not yet | |
| Recheck reads each repo from its sibling checkout `../<repo>`; asks or stops on a missing path; never fetches, pulls, or writes there | `crav1-existing-to-specs` | `crav1-existing-to-specs/branches/recheck/BRANCH.md` · 1.108.0 | none yet | not yet | |
| Recheck reads every spec's `## In the code`, Match status, `Repo:` line, and the architecture spec as coverage | `crav1-existing-to-specs` | `crav1-existing-to-specs/branches/recheck/BRANCH.md` · 1.108.0 | none yet | not yet | parked and retired specs do not count as coverage |
| Recheck with no spec folders stops and points at `repos-and-bundle` | `crav1-existing-to-specs` | `crav1-existing-to-specs/branches/recheck/BRANCH.md` · 1.108.0 | none yet | not yet | |
| Large repo (over 200 units, no scope): card with pick a path, changed since last read, whole repo anyway | `crav1-existing-to-specs` | `crav1-existing-to-specs/branches/recheck/BRANCH.md` · 1.108.0 | none yet | not yet | headless stops with a unit count |
| What counts as a unit (route, job, module, UI folder, CLI command, flag, migration set) and what is skipped (tests, generated, vendor, build, docs) | `crav1-existing-to-specs` | `crav1-existing-to-specs/branches/recheck/references/units.md` · 1.108.0 | none yet | not yet | |
| Code with no spec: covered by a spec path or name; uncovered unit is a gap; undescribable unit is `unclear: <path>` | `crav1-existing-to-specs` | `crav1-existing-to-specs/branches/recheck/BRANCH.md` · 1.108.0 | none yet | not yet | |
| Stale claims: a cited path that is gone; a done or partial slice whose paths are all gone is a stale slice | `crav1-existing-to-specs` | `crav1-existing-to-specs/branches/recheck/BRANCH.md` · 1.108.0 | none yet | not yet | reported only, no spec edit |
| `broad citation:` flag for a folder citation that covers everything under it | `crav1-existing-to-specs` | `crav1-existing-to-specs/branches/recheck/BRANCH.md` · 1.108.0 | none yet | not yet | |
| Refresh `## Code with no slice` in `docs/system/landscape.md`: true lines stay, covered come off, new gaps added, `## Dismissed` kept | `crav1-existing-to-specs` | `crav1-existing-to-specs/branches/recheck/BRANCH.md` · 1.108.0 | none yet | not yet | no note written when `docs/system/` is missing |
| Recheck sets `Synced at` in `repos.md` only for a repo read whole (no scope, no `since`) | `crav1-existing-to-specs` | `crav1-existing-to-specs/branches/recheck/BRANCH.md` · 1.108.0 | none yet | not yet | |
| Recheck report per repo: gaps with nearest spec, stale claims, unclear and broad, counts, note lines, or the "No gaps" line | `crav1-existing-to-specs` | `crav1-existing-to-specs/branches/recheck/BRANCH.md` · 1.108.0 | none yet | not yet | |
| Per-gap batch card: add to nearest spec, new spec, `Ignore` (dismissed), `Leave` | `crav1-existing-to-specs` | `crav1-existing-to-specs/branches/recheck/references/handoff.md` · 1.108.0 | none yet | not yet | add hands the gap to add-to-spec after a yes; headless never asks or hands off |
| A stale claim gets no choice; the report names `/crav1-tighten-spec` for that spec | `crav1-existing-to-specs` | `crav1-existing-to-specs/branches/recheck/references/handoff.md` · 1.108.0 | none yet | not yet | |
| Recheck never writes into any `spec.md` and never adds an open question, even when asked | `crav1-existing-to-specs` | `crav1-existing-to-specs/branches/recheck/BRANCH.md` · 1.108.0 | none yet | not yet | |
| Recheck ending: Run next names add-to-spec, tighten-spec, spark-to-spec, or nothing, by the first gap | `crav1-existing-to-specs` | `crav1-existing-to-specs/branches/recheck/BRANCH.md` · 1.108.0 | none yet | not yet | |

### C020: Offer a spec or feature branch while specifying

Detect the default branch and offer `feat/` or `spec/` branches, never push, commit or reset.

1.x skills: `crav1-create-feature-branch`. Status: `not yet`. 11 functions.

| Function | 1.x skill | 1.x source | 2.0 home | Status | Note |
| --- | --- | --- | --- | --- | --- |
| Standalone `/crav1-create-feature-branch <slug>`; also called by spark, ideas, bundle, existing-to-specs, build-tasks and build-features | `crav1-create-feature-branch` | `crav1-create-feature-branch/SKILL.md` · 1.0.0 | `v2/skills/crav1-2-ship/` | not yet | partial: `crav1-2-ship` offers the branch through the engine word `ship branch <slug> [spec]`; no starter calls it yet |
| Detect step: current branch, default branch (`origin/HEAD`, then `gh`, then `main` or `master`), slug source, dirty tree | `crav1-create-feature-branch` | `crav1-create-feature-branch/SKILL.md` · 1.0.0 | none yet | not yet | |
| Skips the prompt with no repo, no commits, on the right `feat/` or `spec/` branch, on a work branch, or after an earlier answer or `branch: already-done` | `crav1-create-feature-branch` | `crav1-create-feature-branch/SKILL.md` · 1.0.0 | none yet | not yet | |
| Specify prompt: `feat/<slug> (Recommended)`, `spec/<slug>` (specify-only), or Stay; typed name is the free-text answer | `crav1-create-feature-branch` | `crav1-create-feature-branch/SKILL.md` · 1.0.0 | none yet | not yet | |
| Specify prompt skipped when already on a non-default branch the user chose | `crav1-create-feature-branch` | `crav1-create-feature-branch/SKILL.md` · 1.0.0 | none yet | not yet | |
| Intake of several slugs gets one branch for the dump, named after the landscape or `system` | `crav1-create-feature-branch` | `crav1-create-feature-branch/SKILL.md` · 1.0.0 | none yet | not yet | |
| Dirty tree never checks out an existing branch; tells the user to commit or stash, then re-asks | `crav1-create-feature-branch` | `crav1-create-feature-branch/SKILL.md` · 1.0.0 | none yet | not yet | |
| Checkout: `git checkout -b <name>`, or `git checkout <name>` when it exists; no `-B`, no reset | `crav1-create-feature-branch` | `crav1-create-feature-branch/SKILL.md` · 1.0.0 | `v2/crav1_2/ship_git.py` | not yet | partial: `ship branch` makes `feat/<slug>` from the base with `git switch -c` and appends `branch.created` (test_ship_git.py::Inside::test_branch_is_recorded); a branch that exists is refused, not checked out |
| Build started on `spec/<slug>` stops with three options: wait for merge, convert to `feat/<slug>`, or stay and specify | `crav1-create-feature-branch` | `crav1-create-feature-branch/SKILL.md` · 1.0.0 | none yet | not yet | |
| Spec-first ending on `spec/<slug>` after plan: Run next `/crav1-open-pr` with the reason and an Uncommitted line; no build start | `crav1-create-feature-branch` | `crav1-create-feature-branch/SKILL.md` · 1.122.0 | none yet | not yet | |
| Never push, open a PR, commit, throw away uncommitted work, or create branches in an empty repo | `crav1-create-feature-branch` | `crav1-create-feature-branch/SKILL.md` · 1.0.0 | none yet | not yet | |

### C021: Pick what kind of new information to add and route it

Take a fact, dump, code change, meeting, mail, chat or PR reference; skip the question when the message shows the kind, and stop or point elsewhere when nothing fits.

1.x skills: `crav1-add-to-spec`. Status: `partial`. 10 functions.

| Function | 1.x skill | 1.x source | 2.0 home | Status | Note |
| --- | --- | --- | --- | --- | --- |
| Opening question with four options: a fact, a dump, a code change, a meeting | `crav1-add-to-spec` | `crav1-add-to-spec/references/opening.md` · 1.56.0 | `v2/crav1_2/intake.py` | ported (test_add_show.py::WordPick::test_unclear_input_shows_one_card) | when the input does not plainly show one word, 2.0 shows the words card once and writes nothing; the options are the 2.0 capture words |
| Skip the opening question when the message shows the kind (@-mentioned spec, `.eml`, SHA, minutes) | `crav1-add-to-spec` | `crav1-add-to-spec/references/opening.md` · 1.56.0 | `v2/crav1_2/intake.py` | ported (test_add_show.py::WordPick::test_mail_with_no_word_is_from_mail) | with no word, `intake.pick_word` picks the word the input shows (an `.eml` or mail headers, chat lines, meeting notes, a document, one sentence, a PR, a repo folder; ::WordPick::test_url_is_from_pr) and the ending says `Captured as <word> (picked from the input).`; no pick from an @-mentioned spec or a SHA |
| Choice word in the invocation is taken without asking (`fact`, `dump`, `code-change`, `meeting`, `mail`, `chat`) | `crav1-add-to-spec` | `crav1-add-to-spec/SKILL.md` | `v2/skills/crav1-2-add-to-sot/SKILL.md` | not yet | partial: 2.0 has `mail`, `chat`, `meeting`, `document`, `fact`; no `dump` or `code-change` word |
| Headless or bot run with no choice stops and names the valid words | `crav1-add-to-spec` | `crav1-add-to-spec/SKILL.md` | `v2/skills/crav1-2-add-to-sot/SKILL.md` | ported (test_add_show.py::Capture::test_missing_word_stops_and_lists_the_words) | no word and no readable input shows the words card once, exits 0 and writes nothing; the word list is the 2.0 list, not the 1.x list |
| `mail` and `chat` words run the dump path; "this mail" or "this chat" picks the word | `crav1-add-to-spec` | `crav1-add-to-spec/SKILL.md` · 1.72.0 | `v2/skills/crav1-2-add-to-sot/references/capture.md` | not yet | partial: 2.0 captures the source as a note and sorts it onto no spec |
| A PR ref alone (`pr71`, `#71`, `pr 71`, `pr <repo> 71`) means `code-change` for that pull request | `crav1-add-to-spec` | `crav1-add-to-spec/references/scope.md` · 1.76.0 | `v2/crav1_2/intake.py` | ported (test_add_show.py::WordPick::test_url_is_from_pr) | a PR number such as `#12` or a GitHub or Azure DevOps PR URL picks `from-pr` (decision 4 lands as `from-pr`, not `code-change`); `pr 71` and `pr <repo> 71` are not picked |
| Code not in any spec, no change named: name `/crav1-existing-to-specs recheck` and stop | `crav1-add-to-spec` | `crav1-add-to-spec/SKILL.md` · 1.108.0 | none yet | not yet | |
| A tighten-only message (no new information) names `/crav1-tighten-spec` and edits nothing | `crav1-add-to-spec` | `crav1-add-to-spec/references/opening.md` | none yet | not yet | |
| No spec folders exist: stop, point at the four starters, create no slug and seed no `docs/system/` | `crav1-add-to-spec` | `crav1-add-to-spec/references/fact.md` | none yet | not yet | |
| Headless run in two passes: questions written to a temp file, then answers applied from it | `crav1-add-to-spec` | `crav1-add-to-spec/references/sources-rare.md` | none yet | not yet | |

### C022: Add a fact to a spec as a quoted, labelled line

Quote new information word for word as `**New:**`, say what is already there, label inferred links, settle conflicting or newer sources, and check what it changes in the system notes and other specs.

1.x skills: `crav1-add-to-spec`. Status: `superseded by crav1-2-link-to-spec` (decision 1). 17 functions.

| Function | 1.x skill | 1.x source | 2.0 home | Status | Note |
| --- | --- | --- | --- | --- | --- |
| Target spec for a fact: a named folder is taken; otherwise one option per existing spec, no typed slug | `crav1-add-to-spec` | `crav1-add-to-spec/references/fact.md` | `v2/skills/crav1-2-link-to-spec/SKILL.md` | superseded by crav1-2-link-to-spec | decision 1: the 2.0 item lines stay; 2.0 link-to-spec takes the spec slug as a word; the add-to-sot ending asks which spec when it is not clear (test_add_show.py::MailCapture::test_run_next_asks_when_the_spec_is_not_clear) |
| A file under `docs/research/` with no new quote runs the research clear check, with no slug question | `crav1-add-to-spec` | `crav1-add-to-spec/references/fact.md` · 1.38.0 | none yet | not yet | |
| Typed fact is quoted word for word, labelled `**New:**`, in the section it extends | `crav1-add-to-spec` | `crav1-add-to-spec/references/fact.md` | `v2/skills/crav1-2-link-to-spec/` | superseded by crav1-2-link-to-spec | decision 1: a `crav1-2:item` line with an origin tag replaces the `**New:**` line; the `fact` word of add-to-sot records the passage in a `sot/` note |
| A new point is placed among the section's `**New:**` lines by date, then text, not at the end | `crav1-add-to-spec` | `crav1-add-to-spec/references/merge-safe.md` · 1.84.0 | `v2/skills/crav1-2-link-to-spec/` | superseded by crav1-2-link-to-spec | decision 1: link-to-spec writes `crav1-2:item` lines, not `**New:**` lines |
| Say what is already in the spec and do not paste a second copy (`**Already there:**`) | `crav1-add-to-spec` | `crav1-add-to-spec/references/fact.md` | `v2/skills/crav1-2-link-to-spec/SKILL.md` | not yet | decision 1: port as a finder rule; nearest 2.0 test: `test_link.py::FinderShape::test_covered_dry_run_returns_an_ending`; partial: 2.0 marks the gap `covered` and writes nothing; no per-heading report line |
| Label a drawn connection `**Inferred:**`, never as an accepted fact | `crav1-add-to-spec` | `crav1-add-to-spec/references/fact.md` | planned: finder rule in `v2/skills/crav1-2-link-to-spec/` | not yet | decision 1: port as a finder rule; 2.0 items carry an origin tag (`[src:]`, `[dec:]`, `[asm:]`) today |
| A thin spec stays thin: no Problem, Goals or Acceptance headings added, no `## In the code` unless named | `crav1-add-to-spec` | `crav1-add-to-spec/SKILL.md` | planned: finder rule in `v2/skills/crav1-2-link-to-spec/` | not yet | decision 1: port as a finder rule |
| Add an acceptance checkbox only for a check a stranger could run; kind left for plan | `crav1-add-to-spec` | `crav1-add-to-spec/references/fact.md` | none yet | not yet | |
| Do not write `plan.md`, `tasks.md`, `diagrams.md`, `adr/`, `export/`, `verify.md`, `fix-log.md` or `work-item.md`; match status unchanged | `crav1-add-to-spec` | `crav1-add-to-spec/references/fact.md` | `v2/crav1_2/paths.py` | not yet | partial: 2.0 refuses writes outside its own lines in a spec; it writes `tasks.md` Waits lines on `ask-owner` |
| Signed-off UI screens: say once, above the write card, that the change touches a signed-off screen; Run next is `/crav1-design-ui` | `crav1-add-to-spec` | `crav1-add-to-spec/SKILL.md` · 1.211.0 | none yet | not yet | |
| Append one `## Trace` line saying what this pass marked new, already there and inferred (heading not created for that alone) | `crav1-add-to-spec` | `crav1-add-to-spec/references/fact.md` | none yet | not yet | |
| Sources disagree: the newest source that records a decision wins; otherwise an open question; one conflict pass after a multi-file intake | `crav1-add-to-spec` | `crav1-add-to-spec/references/sources-rare.md` | none yet | not yet | |
| A plain uncontested fact is applied without asking and listed in the summary; a decision-changing or conflicting fact is asked | `crav1-add-to-spec` | `crav1-add-to-spec/references/sources-rare.md` | none yet | not yet | |
| Impact check before any other edit: read `docs/system/` and every other spec; if affected, one card Apply the listed edits or Leave the other files alone | `crav1-add-to-spec` | `crav1-add-to-spec/references/fact.md` | `v2/skills/crav1-2-link-to-spec/` | not yet | partial: 2.0 reads only the one spec the user names; no landscape or cross-spec check |
| Listed `docs/system/` edit to a `repos.md` row keeps the `Synced at` line unset and uncleared | `crav1-add-to-spec` | `crav1-add-to-spec/references/fact.md` | none yet | not yet | |
| Do not edit `plan.md` or `tasks.md`; one report line says they were left alone | `crav1-add-to-spec` | `crav1-add-to-spec/references/fact.md` | none yet | not yet | |
| A missing glossary row the new information uses can be one listed edit; meaning only from the source, else `to be researched` | `crav1-add-to-spec` | `crav1-add-to-spec/references/fact.md` | none yet | not yet | |

### C023: Link answers and asked marks to open questions

Match an answer in new information to its open question as `Answered:`, record `Asked:` and `Pending:` marks, and list leftover open-state lines.

1.x skills: `crav1-add-to-spec`, `crav1-docs`. Status: `not yet`. 13 functions.

| Function | 1.x skill | 1.x source | 2.0 home | Status | Note |
| --- | --- | --- | --- | --- | --- |
| A clear answer to an open question is linked under it as an `Answered:` line with date, who, kind, quote and source | `crav1-add-to-spec` | `crav1-add-to-spec/references/open-questions.md` · 1.40.0 | `v2/skills/crav1-2-link-to-spec/references/cards.md` | not yet | nearest 2.0 test: `test_link.py::WriteBack::test_close_all_pick_some_and_skip`; partial: 2.0 asks a `close-all` or `pick-some` card first, writes a decision event too, and the source is a `sot/` note pointer, not `docs/sources/` |
| A clear answer is matched to the open question by its words and recorded | `crav1-add-to-spec` | `crav1-add-to-spec/references/open-questions.md` · 1.40.0 | `v2/skills/crav1-2-add-to-sot/references/this-session.md` | not yet | nearest 2.0 test: `test_add_show.py::ThisSession::test_claude_checks_quotes_and_a_parked_run_resumes`; partial: `answer.matched` is recorded for `this-session` passages that name the question; the spec is not edited at capture |
| An unclear or hedged answer is shown as a possible answer; the question stays open and nothing is linked | `crav1-add-to-spec` | `crav1-add-to-spec/references/open-questions.md` · 1.40.0 | none yet | not yet | |
| One item that clearly answers two questions links to both; two items for one question each get their own line | `crav1-add-to-spec` | `crav1-add-to-spec/references/open-questions.md` | none yet | not yet | |
| A mail, transcript or chat that shows a question being asked writes `Asked:` with the source date (`Date from <kind> <date>.`) | `crav1-add-to-spec` | `crav1-add-to-spec/references/open-questions.md` · 1.40.0 | none yet | not yet | |
| A quoted-back question takes the date of the earlier mail it quotes; no date, leave the mark as is | `crav1-add-to-spec` | `crav1-add-to-spec/references/open-questions.md` | none yet | not yet | |
| `Pending:` and `Asked:` lines: one per person, a later mark replaces the earlier, `Pending:` removed when `Asked:` is written | `crav1-add-to-spec` | `crav1-add-to-spec/references/open-questions.md` | none yet | not yet | |
| After a meeting import, questions asked but not answered go back to open; `Pending:` becomes `Asked:` | `crav1-add-to-spec` | `crav1-add-to-spec/references/open-questions.md` | none yet | not yet | |
| After an `Answered:` line, list leftover open-state notes and old values; on yes append `Superseded <date> by <decision>.` | `crav1-add-to-spec` | `crav1-add-to-spec/references/open-questions.md` · 1.207.0 | none yet | not yet | |
| Answer that would change a spec line names `/crav1-resolve-open-questions` and does not run it | `crav1-add-to-spec` | `crav1-add-to-spec/references/open-questions.md` | none yet | not yet | |
| Dump or code change adds `Answered:` lines and `Asked:` lines after the imported-sources check | `crav1-add-to-spec` | `crav1-add-to-spec/references/dump-answers.md` | none yet | not yet | |
| `stale_state_lines.py`: list leftover open-state notes and old values after a decision; write only with `--yes`; a quote line is never changed; a question matched by words | `crav1-add-to-spec` | `crav1-add-to-spec/scripts/stale_state_lines.py` · 1.207.0 | none yet | not yet | |
| Open-question lines `Pending:`, `Asked:`, `Answered:` and `Blocks:` under a spec question | `crav1-docs` | `crav1-docs/concepts/data-layout.md` | `v2/skills/crav1-2-link-to-spec/` | not yet | `Blocks:` is read and `Answered:` written on close; 2.0 has no `Pending:` or `Asked:` (nearest 2.0 test: `test_ready_check.py::Parity::test_blocked_by_an_open_question`); read side only; 2.0 link-to-spec writes `Answered:` on close, and no `Pending:` or `Asked:` |

### C024: Take hand-offs from other skills into a spec

Accept quotes handed over by read-environment, suggest-tests, Azure Boards sync and the meeting path, each with its own quote form.

1.x skills: `crav1-add-to-spec`. Status: `not yet`. 6 functions.

| Function | 1.x skill | 1.x source | 2.0 home | Status | Note |
| --- | --- | --- | --- | --- | --- |
| Handoff from read-environment: a quote starting `Seen in <host> <environment>.`, label kept, no impact question | `crav1-add-to-spec` | `crav1-add-to-spec/references/handoffs-read-environment.md` | none yet | not yet | |
| Handoff from suggest-tests: keep adds one acceptance checkbox; dismiss writes `Dismissed test suggestion.` under `## Dismissed test suggestions` | `crav1-add-to-spec` | `crav1-add-to-spec/references/handoffs-suggest-tests.md` | none yet | not yet | |
| Handoff from ado-sync push-features: a kept change goes into the spec as `**New:**` before the Feature preview is rebuilt | `crav1-add-to-spec` | `crav1-add-to-spec/references/handoffs-ado-push.md` | none yet | not yet | |
| Handoff from ado-sync pull-spec-changes: quote starts `From ADO <date>. <who>.` or `From the user <date>. Answer to the ADO question.` | `crav1-add-to-spec` | `crav1-add-to-spec/references/handoffs-ado-pull.md` | none yet | not yet | |
| Handoff from the meeting path: quote starts `From <kind> <date>.`, source folder and note path passed, no second research check | `crav1-add-to-spec` | `crav1-add-to-spec/references/handoffs-meeting.md` | none yet | not yet | |
| Handoff for an answer link or an asked mark: one `Answered:` or `Asked:` line, no keep question, no other spec line changed | `crav1-add-to-spec` | `crav1-add-to-spec/references/handoffs-import-answers.md` | none yet | not yet | |

### C025: Sort a pile of notes, tickets and docs onto many specs

Sort a later pile into belongs-here, already-there and fits-nothing, confirm the sort once, and update the glossary and picture.

1.x skills: `crav1-add-to-spec`. Status: `folded into crav1-2-link-to-spec` (decision 2). 12 functions.

| Function | 1.x skill | 1.x source | 2.0 home | Status | Note |
| --- | --- | --- | --- | --- | --- |
| `dump` word: sort a later pile of notes, tickets, docs, diagrams onto many specs | `crav1-add-to-spec` | `crav1-add-to-spec/branches/dump/BRANCH.md` · 1.56.0 | planned: `v2/skills/crav1-2-link-to-spec/` finder proposes the spec per item | not yet | decision 2; partial: add-to-sot `document` captures one source as one note; no sort onto specs |
| Dump sort: three piles (belongs to this spec with `Recommendation: Keep.`, already in that spec, does not fit any), no writes yet | `crav1-add-to-spec` | `crav1-add-to-spec/branches/dump/BRANCH.md` · 1.56.0 | planned: `v2/skills/crav1-2-link-to-spec/` finder proposes the spec per item | not yet | decision 2: the finder proposes the spec per item and keeps the "fits no spec" pile |
| Dump sort lines for answers: `Answers: "<question>"`, `Possible answer to:`, and `Asked in this dump` (not a pile) | `crav1-add-to-spec` | `crav1-add-to-spec/branches/dump/BRANCH.md` · 1.40.0 | planned: `v2/skills/crav1-2-link-to-spec/` finder proposes the spec per item | not yet | decision 2 |
| Greeting, scheduling and thanks are dropped as noise and are not on a pile | `crav1-add-to-spec` | `crav1-add-to-spec/branches/dump/BRANCH.md` | `v2/crav1_2/quotes.py` | not yet | partial: 2.0 drops signatures, sign-offs, confidentiality lines and empty quoted lines (test_alpha5.py::Alpha5::test_low_value_passages_are_dropped), not greetings or scheduling |
| A passage partly new and partly there is split; every fact treated as accepted is on the sort | `crav1-add-to-spec` | `crav1-add-to-spec/branches/dump/BRANCH.md` | planned: `v2/skills/crav1-2-link-to-spec/` finder proposes the spec per item | not yet | decision 2 |
| The sort confirmation card: `yes (Recommended)` writes it as shown; typed changes (`drop 13`) edit it; no per-fact keep question | `crav1-add-to-spec` | `crav1-add-to-spec/branches/dump/BRANCH.md` · 1.111.1 | planned: `v2/skills/crav1-2-link-to-spec/` finder proposes the spec per item | not yet | decision 2: one confirm card for the whole sort; partial: add-to-sot has a `keep-all`, `pick-some`, `stop` card for `this-session` only |
| Dump input has no size limit; not split into several runs; no slug asked first | `crav1-add-to-spec` | `crav1-add-to-spec/branches/dump/BRANCH.md` | planned: `v2/skills/crav1-2-link-to-spec/` finder proposes the spec per item | not yet | decision 2 |
| Dump: one note per separate source, never split one source | `crav1-add-to-spec` | `crav1-add-to-spec/branches/dump/references/duplicate-and-note.md` · 1.61.0 | none yet | not yet | |
| Does-not-fit pile is listed and left alone; a request for a new spec points at spark, ideas, bundle or existing-to-specs and writes no folder | `crav1-add-to-spec` | `crav1-add-to-spec/references/dump-new-spec.md` | planned: `v2/skills/crav1-2-link-to-spec/` finder proposes the spec per item | not yet | decision 2: the "fits no spec" pile stays |
| Dump glossary: create `glossary.md` only when `docs/system/` exists; append only new rows in sorted place; `to be researched` when undefined | `crav1-add-to-spec` | `crav1-add-to-spec/references/dump-landscape.md` · 1.84.0 | none yet | not yet | |
| Dump picture update: add what the confirmed quotes add to the description, diagram and connections; never rewrite existing lines | `crav1-add-to-spec` | `crav1-add-to-spec/references/dump-landscape.md` | none yet | not yet | |
| In the dump sort each kept fact says where it lands (Constraint, Note or Plan) in a Where column; a fix's design, cost and turned-down alternatives go to the full note or the plan's Approach, not Constraints | `crav1-add-to-spec` | `crav1-docs/reference/skills/crav1-add-to-spec.md` · 1.226.0 | none yet | not yet | |

### C026: Turn meeting minutes or a transcript into spec items

Extract items from minutes, a mail thread or a chat, match each to specs, and ask keep, later, leave or dismiss one by one.

1.x skills: `crav1-add-to-spec`. Status: `superseded by crav1-2-add-to-sot` (decision 3). 20 functions.

| Function | 1.x skill | 1.x source | 2.0 home | Status | Note |
| --- | --- | --- | --- | --- | --- |
| `meeting` word: minutes or transcript onto specs, item by item | `crav1-add-to-spec` | `crav1-add-to-spec/branches/meeting/BRANCH.md` · 1.56.0 | `v2/skills/crav1-2-add-to-sot/references/capture.md` | superseded by crav1-2-add-to-sot | decision 3: add-to-sot `meeting` captures the transcript as one note with passages; link-to-spec cards take it onto specs |
| Meeting: no input and no `@` stops with two options (paste, or `@` a file); no file scan or guess | `crav1-add-to-spec` | `crav1-add-to-spec/branches/meeting/BRANCH.md` · 1.56.0 | `v2/skills/crav1-2-add-to-sot/` | superseded by crav1-2-add-to-sot | decision 3 |
| Meeting kind is `meeting`, `email` or `chat` from the input; if unclear, ask once; one kind for the run | `crav1-add-to-spec` | `crav1-add-to-spec/branches/meeting/BRANCH.md` · 1.56.0 | `v2/crav1_2/intake.py` | ported (test_add_show.py::WordPick::test_unclear_input_shows_one_card) | decision 3: with no word, 2.0 picks `from-meeting`, `from-mail` or `from-chat` from the input (::WordPick::test_url_is_from_pr, ::WordPick::test_mail_with_no_word_is_from_mail) and shows the words card once when unclear; several kinds may share one note |
| Meeting date comes from the input; if none, one card with Skip (no date) and a typed date; never invented | `crav1-add-to-spec` | `crav1-add-to-spec/branches/meeting/BRANCH.md` · 1.56.0 | `v2/skills/crav1-2-add-to-sot/` | superseded by crav1-2-add-to-sot | decision 3 |
| Extract requirements, decisions, changes, open questions, bugs, exploration, debt, general gathering, each as a quote with speaker and time | `crav1-add-to-spec` | `crav1-add-to-spec/branches/meeting/references/extract-and-match.md` · 1.56.0 | `v2/agents/crav1-2-source-extractor-agent.md` | superseded by crav1-2-add-to-sot | decision 3: 2.0 extracts passages and know-about answers, not typed items |
| A point in an AI meeting summary is not the person's unless the note marks it as theirs | `crav1-add-to-spec` | `crav1-add-to-spec/branches/meeting/references/extract-and-match.md` · 1.200.0 | `v2/agents/crav1-2-source-extractor-agent.md` | superseded by crav1-2-add-to-sot | decision 3 |
| Match each item as addition, answer, new feature, bug or unclear; list every candidate spec | `crav1-add-to-spec` | `crav1-add-to-spec/branches/meeting/references/extract-and-match.md` · 1.56.0 | `v2/skills/crav1-2-link-to-spec/` | superseded by crav1-2-link-to-spec | decision 3: link-to-spec gap cards; the new-feature and bug routing is ported (rows below) |
| Build-state line `State: built, partly built, planned or not built` with evidence from `spec.md`, `plan.md`, `tasks.md`, `verify.md`; `(inference, not in the docs)` when from code | `crav1-add-to-spec` | `crav1-add-to-spec/branches/meeting/references/build-state.md` | `v2/skills/crav1-2-ready-check/SKILL.md` | superseded by crav1-2-link-to-spec | decision 3: no per-item state; the 2.0 ready check reports task state for one slice |
| The item list `M1`, `M2`, ...: Quote, Speaker, Time, Source, Fits, Also fits, Answers, State, Recommended; relisted each turn | `crav1-add-to-spec` | `crav1-add-to-spec/branches/meeting/BRANCH.md` · 1.56.0 | `v2/skills/crav1-2-link-to-spec/` | superseded by crav1-2-link-to-spec | decision 3: link-to-spec cards replace the per-item list |
| Item answer cards: Keep, Save for later, Leave, Dismiss with a recommendation; one question per item up to four items, the batch card above four | `crav1-add-to-spec` | `crav1-add-to-spec/branches/meeting/references/one-batch.md` · 1.70.0 | `v2/skills/crav1-2-link-to-spec/` | superseded by crav1-2-link-to-spec | decision 3: link-to-spec cards; "save for later" is ported (row below) |
| Batch reply such as `M1 keep, M2 later, M3 leave`; an unmarked item stays unanswered | `crav1-add-to-spec` | `crav1-add-to-spec/branches/meeting/references/one-batch.md` · 1.70.0 | `v2/skills/crav1-2-link-to-spec/` | superseded by crav1-2-link-to-spec | decision 3 |
| Keep an addition: hand the quote (after redaction, with kind, date, source folder, note path) to the fact path; ask which spec when several fit, with Treat as a new feature | `crav1-add-to-spec` | `crav1-add-to-spec/branches/meeting/references/one-batch.md` · 1.56.0 | `v2/skills/crav1-2-link-to-spec/` | superseded by crav1-2-link-to-spec | decision 3 |
| Keep a new feature names `/crav1-spark-to-spec`, `/crav1-ideas-to-spec` or `/crav1-bundle-to-specs` (bundle for two or more); never run | `crav1-add-to-spec` | `crav1-add-to-spec/branches/meeting/references/one-batch.md` · 1.56.0 | planned: routing on a `v2/skills/crav1-2-link-to-spec/` card | not yet | decision 3: port the routing of a new feature to a starter |
| Keep a bug names `/crav1-fix-bug`; an unclear keep asks which spec or Treat as a new feature | `crav1-add-to-spec` | `crav1-add-to-spec/branches/meeting/references/one-batch.md` · 1.56.0 | planned: routing on a `v2/skills/crav1-2-link-to-spec/` card | not yet | decision 3: port the routing of a bug to fix-bug |
| An `answer` item is not asked; handed on as an answer link plus the `Asked in this <kind>` lines | `crav1-add-to-spec` | `crav1-add-to-spec/branches/meeting/references/one-batch.md` · 1.40.0 | `v2/skills/crav1-2-link-to-spec/` | superseded by crav1-2-link-to-spec | decision 3: link-to-spec closes a question with an `Answered:` line |
| Save for later writes the slug (or `general`) to the note's `later_for`; listed by help, tighten-spec, show-or-ask and retire-spec | `crav1-add-to-spec` | `crav1-add-to-spec/branches/meeting/references/one-batch.md` · 1.195.0 | planned: "save for later" on a `v2/skills/crav1-2-link-to-spec/` card, recorded as a `later_for` event | not yet | decision 3: port "save for later"; decision 7: `later_for` is an event |
| Leave and Dismiss write nothing; dismiss is for this run only, no dismissals file | `crav1-add-to-spec` | `crav1-add-to-spec/branches/meeting/references/one-batch.md` · 1.56.0 | `v2/skills/crav1-2-link-to-spec/` | superseded by crav1-2-link-to-spec | decision 3 |
| After each answer: recap the item; an apply, research or revisit question takes the turn before the next item | `crav1-add-to-spec` | `crav1-add-to-spec/branches/meeting/references/after-the-list.md` · 1.56.0 | `v2/skills/crav1-2-link-to-spec/` | superseded by crav1-2-link-to-spec | decision 3 |
| Meeting end report: counts block (Extracted, Answers linked, Possible answers, Asked marks, Kept as addition, new feature, bug, Saved for later, Left, Dismissed, Handoffs, Note, Named not run) | `crav1-add-to-spec` | `crav1-add-to-spec/branches/meeting/references/after-the-list.md` · 1.195.0 | `v2/skills/crav1-2-link-to-spec/` | superseded by crav1-2-link-to-spec | decision 3: the link-to-spec ending replaces the counts block |
| Meeting ending with several changed specs: the first gets the Run next; others on `Also changed, not tightened:` and `Also reopened, resume its walk:` lines | `crav1-add-to-spec` | `crav1-add-to-spec/branches/meeting/references/after-the-list.md` · 1.195.0 | `v2/skills/crav1-2-link-to-spec/` | superseded by crav1-2-link-to-spec | decision 3 |

### C027: Bring a commit, branch or pull request onto specs

Read a code change against its fork point, sort it onto specs, and write a code-change note without repeating commits already imported.

1.x skills: `crav1-add-to-spec`. Status: `folded into crav1-2-add-to-sot` (decision 4). 6 functions.

| Function | 1.x skill | 1.x source | 2.0 home | Status | Note |
| --- | --- | --- | --- | --- | --- |
| `code-change` word: a commit, range, branch diff or pull request onto specs | `crav1-add-to-spec` | `crav1-add-to-spec/branches/code-change/BRANCH.md` · 1.56.0 | planned: `code-change` source kind in `v2/skills/crav1-2-add-to-sot/` | not yet | decision 4: 2.0 has no code-change source kind yet |
| Code change pointer: a commit, range, branch diff (from its fork point) or a pull request; if none named, options of recent commits or the branch diff | `crav1-add-to-spec` | `crav1-add-to-spec/branches/code-change/references/change.md` · 1.56.0 | planned: `code-change` source kind in `v2/skills/crav1-2-add-to-sot/` | not yet | decision 4 |
| Branch pointer also finds its pull request on the host; one PR writes a PR note, else `no PR note: <why>` | `crav1-add-to-spec` | `crav1-add-to-spec/branches/code-change/references/change.md` · 1.65.0 | planned: `code-change` source kind in `v2/skills/crav1-2-add-to-sot/` | not yet | decision 4 |
| Overlap check: commits already in a code-change note are skipped; same change by `git patch-id`; `may already be in <note>`; rewritten branch says so | `crav1-add-to-spec` | `crav1-add-to-spec/references/notes.md` · 1.64.0 | `v2/crav1_2/source_scan.py` | ported (test_import_source_changes.py::Position::test_rewritten_history_falls_back_to_content) | decision 4 |
| Code-change sort: belongs, already described there, fits none; the same confirm card as the dump | `crav1-add-to-spec` | `crav1-add-to-spec/branches/code-change/BRANCH.md` · 1.56.0 | planned: `v2/skills/crav1-2-link-to-spec/` finder proposes the spec per item | not yet | decision 4: captured by add-to-sot; decision 2: sorted by the link-to-spec finder with one confirm card; partial: each imported change is linked to the spec its branch names, to every other spec and planned task it touches, or, with no spec, to the branch and the SoT with a suggested spec, under one preview and one yes (test_import_source_changes.py::Belonging::test_a_feature_branch_decides_the_main_spec_and_each_touched_spec_is_linked, ::Belonging::test_no_spec_yet_points_at_the_branch_and_the_sot); no "already described there" outcome |
| Code-change note: `kind: code change`, `commits:` oldest first, a commit line per commit, full messages, files and diff hunks; `pr_note:` when from a PR | `crav1-add-to-spec` | `crav1-add-to-spec/branches/code-change/references/full-note.md` · 1.64.1 | planned: `code-change` source kind in `v2/skills/crav1-2-add-to-sot/` | not yet | decision 4: a `sot/` note of the `code-change` kind; partial: each manual commit becomes one SoT note `sot/<date>-manual-<commit>/` with the commit, author, branch, the files changed and `read_commit` (test_import_source_changes.py::PreviewAndYes::test_preview_writes_nothing_and_yes_writes_entries_and_events_and_never_a_spec); one note per commit, no diff hunks, no PR note |

### C028: Read a pull request and its threads into a PR note

Write one note per pull request with its description, comment threads and a PR record of points, and take its candidate points into specs.

1.x skills: `crav1-add-to-spec`, `crav1-docs`. Status: `folded into crav1-2-add-to-sot` (decision 4). 20 functions.

| Function | 1.x skill | 1.x source | 2.0 home | Status | Note |
| --- | --- | --- | --- | --- | --- |
| `pr71 all`: also read the description and every comment thread into the PR note | `crav1-add-to-spec` | `crav1-add-to-spec/references/pr-comments.md` · 1.76.0 | `v2/crav1_2/pr_capture.py` | ported (test_from_pr.py::FromPr::test_from_pr_uses_existing_kinds) | decision 4: `add-to-sot from-pr <pr>` captures the description as `document` passages and the conversation and review threads as `chat` passages, with a flat text copy `pr-<n>.md`; no `pr` kind (::FromPr::test_no_code_change_or_pr_kind) |
| `pr<n> candidates` (or `candidates 1,3`): take only the record's `to spec` and `to decision` Points not yet `in spec` | `crav1-add-to-spec` | `crav1-add-to-spec/references/pr-candidates.md` · 1.100.0 | planned: `pr` source kind in `v2/skills/crav1-2-add-to-sot/` | not yet | decision 4: Points read from the PR record events |
| PR note: one note per pull request, keyed `source: PR <n> <repo URL path>`, filed by created date, never a second note | `crav1-add-to-spec` | `crav1-add-to-spec/references/notes.md` · 1.65.0 | planned: `pr` source kind in `v2/skills/crav1-2-add-to-sot/` | not yet | decision 4: a `sot/` note of the `pr` kind |
| PR note read again: new `## Description as of <date>` only when the text changed; earlier sections never rewritten | `crav1-add-to-spec` | `crav1-add-to-spec/references/notes.md` · 1.65.0 | planned: `pr` source kind in `v2/skills/crav1-2-add-to-sot/` | not yet | decision 4 |
| PR description goes through the personal-data and secrets check and the four image options; images saved as `<note>-<n>.webp` or `.md` | `crav1-add-to-spec` | `crav1-add-to-spec/references/notes.md` · 1.65.0 | planned: `pr` source kind in `v2/skills/crav1-2-add-to-sot/` | not yet | decision 4; decision 5: images become text copies, no image options; decision 6: the data policy applies without a card |
| PR read with `gh pr view` or `az repos pr show`, read-only, never log in; the note goes in the specs repo or is printed with its path | `crav1-add-to-spec` | `crav1-add-to-spec/references/notes.md` · 1.65.0 | `v2/crav1_2/pr_capture.py` | ported (test_from_pr.py::FromPr::test_from_pr_uses_existing_kinds) | decision 4: `from-pr` reads only through `host_read` (GitHub `gh api graphql`, no mutation; Azure DevOps `az devops invoke` GET, ::FromPr::test_azure_pr_reads_with_get_only), never a shell, and writes the note under `sot/` |
| `pr<n> all` writes a `## PR updates as of <date>` section: description if changed, one heading per thread, bots skipped, edited comments marked | `crav1-add-to-spec` | `crav1-add-to-spec/references/pr-comments.md` · 1.76.0 | planned: `pr` source kind in `v2/skills/crav1-2-add-to-sot/` | not yet | decision 4 |
| `pr<n> all` adds an `open` Point for each thread with no Point and updates `host <status>` on those that have one | `crav1-add-to-spec` | `crav1-add-to-spec/references/pr-comments.md` · 1.97.0 | planned: PR record events from `v2/skills/crav1-2-add-to-sot/` | not yet | decision 4: the PR record is kept as events |
| `pr<n> all`, signed out: ask to sign in, paste the comments, or stop; headless prints `PR <n> comments not read.` | `crav1-add-to-spec` | `crav1-add-to-spec/references/pr-comments.md` · 1.76.0 | `v2/crav1_2/pr_capture.py` | not yet | decision 4; partial: when the host cannot be read, `from-pr` stops in plain words and writes nothing (test_from_pr.py::FromPr::test_unreadable_pr_writes_nothing, a host that has no such pull request), and `from-file <json>` reads a recorded result (::FromPr::test_from_file_recording); no sign-in card and no signed-out test yet |
| `pr<n> all` ending: Run next names `/crav1-pr-status` for every PR touched | `crav1-add-to-spec` | `crav1-add-to-spec/references/pr-comments.md` · 1.193.0 | planned: `pr` source kind in `v2/skills/crav1-2-add-to-sot/` | not yet | decision 4 |
| `pr<n> candidates`: stop with `No PR record for PR <n>` when there is none, or `No open candidates in PR <n>.` with a pr-status Run next | `crav1-add-to-spec` | `crav1-add-to-spec/references/pr-candidates.md` · 1.100.0 | planned: `pr` source kind in `v2/skills/crav1-2-add-to-sot/` | not yet | decision 4 |
| Candidates run as one `fact` dump from the PR record; a not-yet-decided `to decision` Point becomes an open question with `Pending:` | `crav1-add-to-spec` | `crav1-add-to-spec/references/pr-candidates.md` · 1.100.0 | planned: `pr` source kind in `v2/skills/crav1-2-add-to-sot/` | not yet | decision 4 |
| `pr_points.py in-spec` and `answered` set `in spec <slug> <date>` or `answered <date>` on one Point, only with `--yes` | `crav1-add-to-spec` | `crav1-add-to-spec/scripts/pr_points.py` · 1.193.0 | planned: PR record events from `v2/skills/crav1-2-add-to-sot/` | not yet | decision 4: a Point's state is an event |
| PR record lines in the PR note: Order, Point, Read, Ready, Reviewed, State; Point statuses (done, agreed, declined, answered, open, waiting on, needs, follow-up, migrated) and tags | `crav1-add-to-spec` | `crav1-add-to-spec/references/pr-record.md` · 1.97.0 | planned: PR record events from `v2/skills/crav1-2-add-to-sot/` | not yet | decision 4: the PR record is kept as events |
| Record merge-safety: change only your own line, found by thread id or anchor and words; new line in sorted place; never delete a Point | `crav1-add-to-spec` | `crav1-add-to-spec/references/pr-record.md` · 1.97.0 | planned: PR record events from `v2/skills/crav1-2-add-to-sot/` | not yet | decision 4: the PR record is kept as events |
| Reading the record: `Ready` stale after a newer push or comment; `resolved, code unchanged` flag; an old follow-ups note read as `migrated` Points | `crav1-add-to-spec` | `crav1-add-to-spec/references/pr-record.md` · 1.97.0 | planned: PR record events from `v2/skills/crav1-2-add-to-sot/` | not yet | decision 4 |
| PR threads read-only on each host: never log in; Azure DevOps only through the thread script; GitHub `gh` and GraphQL review threads | `crav1-add-to-spec` | `crav1-add-to-spec/references/pr-threads.md` · 1.97.0 | `v2/crav1_2/host_read.py` | ported (test_host_read.py::Live::test_every_call_is_a_read_only_argument_list_without_a_shell) | decision 4 |
| Thread status change (set-status or resolve) only after a yes for that one thread; a host status is a hint, not the verdict | `crav1-add-to-spec` | `crav1-add-to-spec/references/pr-threads.md` · 1.97.0 | planned: `pr` source kind in `v2/skills/crav1-2-add-to-sot/` | not yet | decision 4 |
| Pushes after a comment: check the point's lines in today's diff against the pushes after the settling reply | `crav1-add-to-spec` | `crav1-add-to-spec/references/pr-threads.md` · 1.97.0 | planned: `pr` source kind in `v2/skills/crav1-2-add-to-sot/` | not yet | decision 4 |
| PR note and shared `## PR record` with Order, Point, Read, State lines | `crav1-docs` | `crav1-docs/concepts/data-layout.md` · 1.97.0 | planned: PR record events from `v2/skills/crav1-2-add-to-sot/` | not yet | decision 4: the PR record is kept as events |

### C029: Sweep every repo's branches and pull requests into specs

Inventory unmerged branches and open or merged pull requests per repo, take each through the add-to-spec note path within a time budget, and write spec lines only after a yes.

1.x skills: `crav1-update-specs-from-changes-and-prs`. Status: `partial`. 54 functions.

| Function | 1.x skill | 1.x source | 2.0 home | Status | Note |
| --- | --- | --- | --- | --- | --- |
| Own skill, not a choice on add-to-spec; later skill, not a starter option | `crav1-update-specs-from-changes-and-prs` | `crav1-update-specs-from-changes-and-prs/SKILL.md` · 1.124.0 | planned: 2.0 sweep over `crav1-2-add-to-sot` | not yet | decision 4: a 2.0 sweep calls the `code-change` and `pr` kinds; 2.0 `crav1-2-todo` has a `sweep` word, but it only closes done todos; it is not this sweep |
| `manual-flow` word: asks before fetching, confirms the inventory, shows each spec change before writing | `crav1-update-specs-from-changes-and-prs` | `crav1-update-specs-from-changes-and-prs/references/manual-flow.md` · 1.124.0 | planned: 2.0 sweep over `crav1-2-add-to-sot` | not yet | decision 4 |
| `auto-flow` word: fetches without asking, writes notes and `Synced at` only, spec changes stay proposals | `crav1-update-specs-from-changes-and-prs` | `crav1-update-specs-from-changes-and-prs/references/auto-flow.md` · 1.124.0 | planned: 2.0 sweep over `crav1-2-add-to-sot` | not yet | decision 4 |
| No flow word: card `Manual flow (Recommended)` or `Auto flow`; headless run stops and names the two words | `crav1-update-specs-from-changes-and-prs` | `crav1-update-specs-from-changes-and-prs/SKILL.md` · 1.124.0 | planned: 2.0 sweep over `crav1-2-add-to-sot` | not yet | decision 4 |
| Optional repo name from `docs/system/repos.md` narrows the sweep to one row | `crav1-update-specs-from-changes-and-prs` | `crav1-update-specs-from-changes-and-prs/SKILL.md` · 1.124.0 | planned: 2.0 sweep over `crav1-2-add-to-sot` | not yet | decision 4; decision 9 keeps `docs/system/repos.md` |
| Optional whole number of minutes sets the time budget | `crav1-update-specs-from-changes-and-prs` | `crav1-update-specs-from-changes-and-prs/SKILL.md` · 1.124.0 | planned: 2.0 sweep over `crav1-2-add-to-sot` | not yet | decision 4 |
| `fetch` word takes the Fetch answer; `no-fetch` uses what is on disk; `specs-comments` reads the specs repo's PR comments | `crav1-update-specs-from-changes-and-prs` | `crav1-update-specs-from-changes-and-prs/references/manual-flow.md` · 1.124.0 | planned: 2.0 sweep over `crav1-2-add-to-sot` | not yet | decision 4 |
| `all` word skips the inventory question | `crav1-update-specs-from-changes-and-prs` | `crav1-update-specs-from-changes-and-prs/references/manual-flow.md` · 1.124.0 | planned: 2.0 sweep over `crav1-2-add-to-sot` | not yet | decision 4 |
| Headless manual flow with neither `fetch` nor `no-fetch` stops; with one, takes every item and writes no spec line | `crav1-update-specs-from-changes-and-prs` | `crav1-update-specs-from-changes-and-prs/references/manual-flow.md` · 1.124.0 | planned: 2.0 sweep over `crav1-2-add-to-sot` | not yet | decision 4 |
| `scope` command lists repos in scope: rows with a URL, not `proposed`, not the specs repo; others listed and skipped | `crav1-update-specs-from-changes-and-prs` | `crav1-update-specs-from-changes-and-prs/references/common.md` · 1.124.0 | planned: 2.0 sweep over `crav1-2-add-to-sot` | not yet | decision 4 |
| Specs repo found by URL match (case, trailing `.git`, `dev.azure.com/<org>` equals `<org>.visualstudio.com`) | `crav1-update-specs-from-changes-and-prs` | `crav1-update-specs-from-changes-and-prs/references/common.md` · 1.124.0 | planned: 2.0 sweep over `crav1-2-add-to-sot` | not yet | decision 4 |
| The specs repo's branches are never items; its PR comments are read only after a yes or when it is named; auto flow only when named | `crav1-update-specs-from-changes-and-prs` | `crav1-update-specs-from-changes-and-prs/references/common.md` · 1.124.0 | planned: 2.0 sweep over `crav1-2-add-to-sot` | not yet | decision 4 |
| Other repos read from sibling `../<repo>`; manual asks for a missing path once; auto and headless record `missing` | `crav1-update-specs-from-changes-and-prs` | `crav1-update-specs-from-changes-and-prs/references/common.md` · 1.124.0 | planned: 2.0 sweep over `crav1-2-add-to-sot` | not yet | decision 4 |
| Manual start prompt: fetch question (`Fetch` Recommended, `Use what is already on disk`, `Stop`) and specs-repo question (`Leave the specs repo out`, `Read its pull request comments this time`) | `crav1-update-specs-from-changes-and-prs` | `crav1-update-specs-from-changes-and-prs/references/manual-flow.md` · 1.124.0 | planned: 2.0 sweep over `crav1-2-add-to-sot` | not yet | decision 4; specs-repo question only when such a row exists and was not named |
| Budget stated in one line: default 20 minutes, a number replaces it, above 45 uses 45, headless uses 20 without asking | `crav1-update-specs-from-changes-and-prs` | `crav1-update-specs-from-changes-and-prs/references/auto-flow.md` · 1.124.0 | planned: 2.0 sweep over `crav1-2-add-to-sot` | not yet | decision 4 |
| `start` records flow, scope, budget; same flow and scope resumes the queue; a different scope while items are pending is refused | `crav1-update-specs-from-changes-and-prs` | `crav1-update-specs-from-changes-and-prs/scripts/sweep_progress.py` · 1.124.0 | planned: 2.0 sweep over `crav1-2-add-to-sot` | not yet | decision 4 |
| `start --replace` keeps the last open-PR list and drops the unfinished queue (said before it is used) | `crav1-update-specs-from-changes-and-prs` | `crav1-update-specs-from-changes-and-prs/references/common.md` · 1.124.0 | planned: 2.0 sweep over `crav1-2-add-to-sot` | not yet | decision 4 |
| `start` refuses `--include-specs-comments yes` in auto flow unless the named repo is the specs repo | `crav1-update-specs-from-changes-and-prs` | `crav1-update-specs-from-changes-and-prs/scripts/sweep_progress.py` · 1.124.0 | planned: 2.0 sweep over `crav1-2-add-to-sot` | not yet | decision 4 |
| `note-fetch` records `ok`, `local`, `failed`, `missing`, `signed-out` and the open PR numbers; `failed` and `missing` need a reason | `crav1-update-specs-from-changes-and-prs` | `crav1-update-specs-from-changes-and-prs/scripts/sweep_progress.py` · 1.124.0 | planned: 2.0 sweep over `crav1-2-add-to-sot` | not yet | decision 4 |
| `note-fetch --open -` (or an empty value) records no open pull requests | `crav1-update-specs-from-changes-and-prs` | `crav1-update-specs-from-changes-and-prs/references/common.md` · 1.215.0 | planned: 2.0 sweep over `crav1-2-add-to-sot` | not yet | decision 4 |
| Read-only `git fetch` per repo, never push, delete, or rebase; a failed or missing repo is skipped and the run goes on | `crav1-update-specs-from-changes-and-prs` | `crav1-update-specs-from-changes-and-prs/references/common.md` · 1.124.0 | planned: 2.0 sweep over `crav1-2-add-to-sot` | not yet | decision 4 |
| A signed-out host still allows branch items from refs on disk and skips PR threads; never logs in | `crav1-update-specs-from-changes-and-prs` | `crav1-update-specs-from-changes-and-prs/references/common.md` · 1.124.0 | planned: 2.0 sweep over `crav1-2-add-to-sot` | not yet | decision 4 |
| Inventory: unmerged branches with commits past `Synced at`, base branches (`main`, `master`, `develop`, `release/*`, `Merges into`) excluded; stale branches stay | `crav1-update-specs-from-changes-and-prs` | `crav1-update-specs-from-changes-and-prs/references/common.md` · 1.124.0 | planned: 2.0 sweep over `crav1-2-add-to-sot` | not yet | decision 4 |
| Inventory: open pull requests including drafts, from `gh` or `az` for the row's URL | `crav1-update-specs-from-changes-and-prs` | `crav1-update-specs-from-changes-and-prs/references/common.md` · 1.124.0 | planned: 2.0 sweep over `crav1-2-add-to-sot` | not yet | decision 4 |
| Inventory: PRs closed or merged since the last sweep; none on the first sweep; `closed-since` refused until a sweep is archived | `crav1-update-specs-from-changes-and-prs` | `crav1-update-specs-from-changes-and-prs/references/common.md` · 1.124.0 | planned: 2.0 sweep over `crav1-2-add-to-sot` | not yet | decision 4 |
| A branch that is the head of an inventoried PR is not its own item (`--head-branch`) | `crav1-update-specs-from-changes-and-prs` | `crav1-update-specs-from-changes-and-prs/references/common.md` · 1.124.0 | planned: 2.0 sweep over `crav1-2-add-to-sot` | not yet | decision 4 |
| Out of the inventory: Slack, mail, issues, a new review-pr; bot and system threads skipped | `crav1-update-specs-from-changes-and-prs` | `crav1-update-specs-from-changes-and-prs/references/common.md` · 1.124.0 | planned: 2.0 sweep over `crav1-2-add-to-sot` | not yet | decision 4 |
| `add-item` stores each item's add-to-spec command (`code-change <repo> <branch>` or `pr <repo> <n> all`) and rejects base branches and specs-repo branches | `crav1-update-specs-from-changes-and-prs` | `crav1-update-specs-from-changes-and-prs/scripts/sweep_progress.py` · 1.124.0 | planned: 2.0 sweep over `crav1-2-add-to-sot` | not yet | decision 4: each item names an add-to-sot `code-change` or `pr` capture |
| Inventory card: `All, one by one` (Recommended), `I'll name which to drop`, `Stop`; more than eight adds `All, in small groups` (at most four) | `crav1-update-specs-from-changes-and-prs` | `crav1-update-specs-from-changes-and-prs/references/manual-flow.md` · 1.124.0 | planned: 2.0 sweep over `crav1-2-add-to-sot` | not yet | decision 4 |
| `drop` records each named item; `Stop` calls `pause` and ends | `crav1-update-specs-from-changes-and-prs` | `crav1-update-specs-from-changes-and-prs/references/manual-flow.md` · 1.124.0 | planned: 2.0 sweep over `crav1-2-add-to-sot` | not yet | decision 4 |
| Each item opens add-to-spec's `SKILL.md` and follows its note part without starting the command; the inner ending is not printed | `crav1-update-specs-from-changes-and-prs` | `crav1-update-specs-from-changes-and-prs/SKILL.md` · 1.134.0 | planned: 2.0 sweep over `crav1-2-add-to-sot` | not yet | decision 4: one capture path through add-to-sot |
| `begin-item` and `resume`: next item, counts, budget; one current item at a time | `crav1-update-specs-from-changes-and-prs` | `crav1-update-specs-from-changes-and-prs/scripts/sweep_progress.py` · 1.124.0 | planned: 2.0 sweep over `crav1-2-add-to-sot` | not yet | decision 4 |
| Before the write card only the note, the PR note, and the `Read` line are written; spec and `repos.md` writes wait for the yes | `crav1-update-specs-from-changes-and-prs` | `crav1-update-specs-from-changes-and-prs/references/manual-flow.md` · 1.193.0 | planned: 2.0 sweep over `crav1-2-add-to-sot` | not yet | decision 4 |
| `synced-at` plans the `Synced at: <repo> <branch>@<sha7>, <date>` stamp and writes it only with `--yes`; replaces the repo and branch entry in place | `crav1-update-specs-from-changes-and-prs` | `crav1-update-specs-from-changes-and-prs/scripts/sweep_progress.py` · 1.193.0 | `v2/crav1_2/source_apply.py` | ported (test_import_source_changes.py::PreviewAndYes::test_preview_writes_nothing_and_yes_writes_entries_and_events_and_never_a_spec) | decision 4 |
| `write-card` prints the exact planned spec lines under their headings, then the card; refuses with no lines | `crav1-update-specs-from-changes-and-prs` | `crav1-update-specs-from-changes-and-prs/scripts/sweep_progress.py` · 1.215.0 | planned: 2.0 sweep over `crav1-2-add-to-sot` | not yet | decision 4 |
| Write card options: `Write the lines above (Recommended)` or `No, notes only` (no spec line, no stamp); free text edits | `crav1-update-specs-from-changes-and-prs` | `crav1-update-specs-from-changes-and-prs/scripts/sweep_progress.py` · 1.215.0 | planned: 2.0 sweep over `crav1-2-add-to-sot` | not yet | decision 4 |
| A sort, `Answered:` line, or new open question that would change a spec is shown and confirmed once, not asked twice | `crav1-update-specs-from-changes-and-prs` | `crav1-update-specs-from-changes-and-prs/references/manual-flow.md` · 1.124.0 | planned: 2.0 sweep over `crav1-2-add-to-sot` | not yet | decision 4 |
| Headless manual flow never writes a spec line; it records the change as a proposal | `crav1-update-specs-from-changes-and-prs` | `crav1-update-specs-from-changes-and-prs/references/manual-flow.md` · 1.124.0 | planned: 2.0 sweep over `crav1-2-add-to-sot` | not yet | decision 4 |
| `complete` outcomes `notes`, `synced-at`, `notes+synced-at`, `proposal`, `spec`, with `--slug`, `--question`, `--conflict`, `--proposal` | `crav1-update-specs-from-changes-and-prs` | `crav1-update-specs-from-changes-and-prs/scripts/sweep_progress.py` · 1.124.0 | planned: 2.0 sweep over `crav1-2-add-to-sot` | not yet | decision 4; `spec` refused in auto flow; a proposal needs its text |
| `skip` an item with a reason; `--waiting` adds a rate-limit Waiting line | `crav1-update-specs-from-changes-and-prs` | `crav1-update-specs-from-changes-and-prs/scripts/sweep_progress.py` · 1.124.0 | planned: 2.0 sweep over `crav1-2-add-to-sot` | not yet | decision 4 |
| Auto flow writes the PR note, history, new Points, and the earned `Synced at`; never a quote, `Answered:`, open question, or `Conflict:` line | `crav1-update-specs-from-changes-and-prs` | `crav1-update-specs-from-changes-and-prs/references/auto-flow.md` · 1.124.0 | planned: 2.0 sweep over `crav1-2-add-to-sot` | not yet | decision 4 |
| Auto flow takes every item, drops none, and keeps stale branches as items with proposals | `crav1-update-specs-from-changes-and-prs` | `crav1-update-specs-from-changes-and-prs/references/auto-flow.md` · 1.124.0 | planned: 2.0 sweep over `crav1-2-add-to-sot` | not yet | decision 4 |
| `read-line` builds `- Read: sweep \| <sha>, push <n>, newest comment <time or none> \| <date>`; not a person, so `since-last` ignores it | `crav1-update-specs-from-changes-and-prs` | `crav1-update-specs-from-changes-and-prs/references/common.md` · 1.124.0 | planned: 2.0 sweep over `crav1-2-add-to-sot` | not yet | decision 4: the read is a PR record event; in 1.x it is added to the PR note in sorted place, other `Read` lines untouched |
| `budget` check between items; at the limit finish the begun item, `pause`, and end; a later run resumes without redoing done items | `crav1-update-specs-from-changes-and-prs` | `crav1-update-specs-from-changes-and-prs/references/common.md` · 1.124.0 | planned: 2.0 sweep over `crav1-2-add-to-sot` | not yet | decision 4; hard stop 45 minutes; a budget stop exits 3 |
| `pause` and `finish` set the run status; `finish` is refused while items are pending | `crav1-update-specs-from-changes-and-prs` | `crav1-update-specs-from-changes-and-prs/scripts/sweep_progress.py` · 1.124.0 | planned: 2.0 sweep over `crav1-2-add-to-sot` | not yet | decision 4 |
| Run state in `docs/system/sweep-progress.md` owned by the script; never hand-edited; a write without `--yes` prints `needs-yes` and exits 2 | `crav1-update-specs-from-changes-and-prs` | `crav1-update-specs-from-changes-and-prs/scripts/sweep_progress.py` · 1.124.0 | planned: 2.0 sweep over `crav1-2-add-to-sot` | not yet | decision 4 |
| `common.md` lists every subcommand and argument so no `--help` is run | `crav1-update-specs-from-changes-and-prs` | `crav1-update-specs-from-changes-and-prs/references/common.md` · 1.215.0 | planned: 2.0 sweep over `crav1-2-add-to-sot` | not yet | decision 4 |
| `ending` command returns the whole ending text, printed once as-is, then at most a short summary | `crav1-update-specs-from-changes-and-prs` | `crav1-update-specs-from-changes-and-prs/references/common.md` · 1.215.0 | planned: 2.0 sweep over `crav1-2-add-to-sot` | not yet | decision 4 |
| Run next by state: pending items = this command again; open question or conflict written = `/crav1-resolve-open-questions <slugs>`; proposals = `manual-flow`; else nothing needed | `crav1-update-specs-from-changes-and-prs` | `crav1-update-specs-from-changes-and-prs/scripts/sweep_progress.py` · 1.193.0 | planned: 2.0 sweep over `crav1-2-add-to-sot` | not yet | decision 4 |
| Proposal lines, one `Waiting:` line per skipped repo or rate limit, and `Uncommitted:` counted by `git status` under `docs/` | `crav1-update-specs-from-changes-and-prs` | `crav1-update-specs-from-changes-and-prs/references/common.md` · 1.215.0 | planned: 2.0 sweep over `crav1-2-add-to-sot` | not yet | decision 4 |
| Walk check on each slice the sweep wrote: a reopened walk is Run next naming the steps and resume with tighten-and-plan; else a `Walk on` line | `crav1-update-specs-from-changes-and-prs` | `crav1-update-specs-from-changes-and-prs/references/common.md` · 1.215.0 | planned: 2.0 sweep over `crav1-2-add-to-sot` | not yet | decision 4; decision 12: the walk is the new 2.0 walk skill |
| Restamp card before the ending when only Match, In the code, Trace, or `Synced at` changed; `--leave-stamps` skips it; headless takes Restamp | `crav1-update-specs-from-changes-and-prs` | `crav1-update-specs-from-changes-and-prs/references/common.md` · 1.215.0 | planned: 2.0 sweep over `crav1-2-add-to-sot` | not yet | decision 4; decision 13 drops the hash stamps, so a 2.0 sweep has nothing to restamp and records no reopen for these sections |
| Never commits, pushes, deletes, posts, votes, or resolves a thread; never runs review-pr, pr-status, resolve-open-questions, finalize-commit, or tighten-spec | `crav1-update-specs-from-changes-and-prs` | `crav1-update-specs-from-changes-and-prs/SKILL.md` · 1.124.0 | planned: 2.0 sweep over `crav1-2-add-to-sot` | not yet | decision 4; partial: the import of source changes writes SoT notes and events only, never edits a spec and never commits; HEAD is unchanged after the yes (test_import_source_changes.py::PreviewAndYes::test_preview_writes_nothing_and_yes_writes_entries_and_events_and_never_a_spec); push, delete and the other skills are not tested |
| Never invents a repo not in `repos.md`; never reads Slack, mail, or issues; never sweeps a base branch | `crav1-update-specs-from-changes-and-prs` | `crav1-update-specs-from-changes-and-prs/SKILL.md` · 1.124.0 | planned: 2.0 sweep over `crav1-2-add-to-sot` | not yet | decision 4 |

### C030: Keep an imported source as its own folder

Store a mail, transcript, document or image once under `docs/sources/` with a README, convert it to text, and handle images and binaries.

1.x skills: `crav1-add-to-spec`, `crav1-bundle-to-specs`, `crav1-docs`, `crav1-existing-to-specs`. Status: `folded into crav1-2-add-to-sot` (decision 5). 40 functions, 4 of them new by decision 5.

| Function | 1.x skill | 1.x source | 2.0 home | Status | Note |
| --- | --- | --- | --- | --- | --- |
| Flags a question in the source that is addressed to the user and offers a sourced draft reply | `crav1-add-to-spec` | queued 1.x change, no file or version yet | none yet | not yet | queued 2026-12-02, not built in 1.x yet |
| Imported source folder `docs/sources/YYYY-MM-DD-<slug>/` (or `undated-<slug>`), one folder per source, written once before the first quote | `crav1-add-to-spec` | `crav1-add-to-spec/references/sources.md` · 1.35.0 | `v2/skills/crav1-2-add-to-sot/references/capture.md` | folded into crav1-2-add-to-sot | decision 5: one `sot/<id>/` note folder per source; 2.0 writes no `docs/sources/` folder |
| Ask once whether a mail and its attachment, or a meeting and its screenshot, are one source or several | `crav1-add-to-spec` | `crav1-add-to-spec/references/sources.md` | `v2/skills/crav1-2-add-to-sot/` | not yet | decision 5 |
| Source folder `README.md`: kind, sender or participants, date and time as shown, how converted, where the original lives, left-out list, superseded-by | `crav1-add-to-spec` | `crav1-add-to-spec/references/sources.md` | `v2/skills/crav1-2-add-to-sot/` | not yet | decision 5: the text copy records file name, date, size and the user-given location of the original (new row below) |
| A pasted mail, transcript or chat with no file is written as a text file; the README says it was pasted | `crav1-add-to-spec` | `crav1-add-to-spec/references/sources.md` | `v2/skills/crav1-2-add-to-sot/` | not yet | decision 5 |
| Spec quote gets `Source: docs/sources/...` and a `Trace:` line; `## Trace` is created when missing | `crav1-add-to-spec` | `crav1-add-to-spec/references/sources.md` | `v2/skills/crav1-2-link-to-spec/` | superseded by crav1-2-link-to-spec | decision 5: link-to-spec items carry a pointer to the passage in the `sot/` note |
| A mail is written as text `mail.md` with a `From`, `To`, `Cc`, `Date`, `Subject`, `Message-ID` header block and the body word for word; the original stays outside the repo | `crav1-add-to-spec` | `crav1-add-to-spec/references/sources-mail.md` · 1.111.0 | `v2/skills/crav1-2-add-to-sot/references/capture.md` | not yet | decision 5: only the text copy is kept in the repo; 2.0 today copies the original `.eml` into the note folder after secret redaction, with no `mail.md` header block |
| The mail duplicate check matches `Message-ID`, else `Date`, `Subject` and `From`; an old mail file counts | `crav1-add-to-spec` | `crav1-add-to-spec/references/sources-mail.md` · 1.111.0 | `v2/skills/crav1-2-add-to-sot/` | not yet | decision 5; decision 7 keeps the duplicate check |
| A mail passage keeps the date of the message that holds it, not the import date | `crav1-add-to-spec` | `crav1-add-to-spec/references/open-questions.md` | `v2/skills/crav1-2-add-to-sot/references/capture.md` | ported (test_alpha5.py::Alpha5::test_each_mail_message_keeps_its_own_date) | 1.x states this for the asked-on date and the quote label `From email <date>.` |
| Every image in a mail is listed and numbered (inline or attached) with what it shows and a recommendation | `crav1-add-to-spec` | `crav1-add-to-spec/references/sources-mail.md` · 1.35.0 | `v2/skills/crav1-2-add-to-sot/` | not yet | decision 5: each image gets its visible text plus a description, a diagram as mermaid |
| One images card: accept all recommendations, or go one by one; free-text flips such as `convert 2, compress 4` | `crav1-add-to-spec` | `crav1-add-to-spec/references/sources-mail.md` | `v2/skills/crav1-2-add-to-sot/` | not yet | decision 5 converts every image to text; whether a card is still needed (for example to leave an image out) is open |
| Four image options: commit as-is, compress, convert to text (`<name>.md`), leave out, each with its placeholder in `mail.md` | `crav1-add-to-spec` | `crav1-add-to-spec/references/sources-mail.md` | `v2/skills/crav1-2-add-to-sot/` | not yet | decision 5: only text is kept in the repo, so commit as-is and compress go; convert to text is the path, and the binary stays outside |
| Image recommendation: convert to text for a diagram, table or reproducible text; compress otherwise; leave out above about 10 MB | `crav1-add-to-spec` | `crav1-add-to-spec/references/sources-binary.md` | `v2/skills/crav1-2-add-to-sot/` | not yet | decision 5: every image is converted to text; no compress |
| A secret readable in an image bars commit as-is for that image | `crav1-add-to-spec` | `crav1-add-to-spec/references/sources-mail.md` | `v2/skills/crav1-2-add-to-sot/` | not yet | decision 5: no image is committed; a secret read from an image is redacted in its text copy (decision 6) |
| Auto-accept in the transfer rule covers image options only when the rule text says so | `crav1-add-to-spec` | `crav1-add-to-spec/references/sources-mail.md` | none yet | dropped (decision 5, 2026-12-02) | decision 5 leaves no image options to accept, and decision 6 drops the per-import card |
| Binary file handed over: four options per file (as-is, compress, convert to text, leave out and name where the original lives) | `crav1-add-to-spec` | `crav1-add-to-spec/references/sources-binary.md` · 1.35.0 | `v2/skills/crav1-2-add-to-sot/references/capture.md` | not yet | decision 5: the binary stays outside the repo, wherever the user chooses; the text copy records where; partial: 2.0 copies named `originals` (a bad name is refused: test_add_show.py::Capture::test_bad_original_name_is_refused) but offers no convert or location record; partial: in the starter, a tracked binary is cited in place by path, commit and SHA-256 and never copied; `convert` and `leave-out` are verdicts; a store on a tracked binary is cited instead (test_starter_apply.py::SourceBinaries::test_a_committed_image_is_cited_by_path_commit_and_sha256_and_never_copied, ::SourceBinaries::test_convert_is_a_verdict_and_a_failed_convert_is_cited_instead); add-to-sot copies named `originals` (bad name refused: test_add_show.py::Capture::test_bad_original_name_is_refused) and converts Word, spreadsheet, slide and PDF originals, with no location record (this replaces the existing partial note) |
| Screenshot compress: crop bars, no sharpening, WebP samples q70, q85 and lossless; user picks; only the pick is written | `crav1-add-to-spec` | `crav1-add-to-spec/references/sources-binary.md` | none yet | dropped (decision 5, 2026-12-02) | originals are kept as text only in the repo, so no screenshot is compressed and stored |
| A `.docx` or PDF transcript is converted to `transcript.md` word for word and checked before use | `crav1-add-to-spec` | `crav1-add-to-spec/references/sources-binary.md` · 1.195.0 | `v2/skills/crav1-2-add-to-sot/` | not yet | decision 5: a PDF gets its extracted text with tables as Markdown; partial: add-to-sot converts a Word original to Markdown and stores only the text (test_starter_apply.py::AddToSotOriginals::test_a_word_original_is_converted_never_copied), and the starter checks a Word conversion word for word (test_starter_tools.py::Check::test_quotes_docx_labels_and_svg); a PDF converts only with a PDF tool installed, and that path has no passing test (only "no PDF tool": ::Convert::test_pdf_without_a_tool_and_an_image_are_not_converted) |
| Git LFS is a note only, never an option | `crav1-add-to-spec` | `crav1-add-to-spec/references/sources-binary.md` | `v2/skills/crav1-2-add-to-sot/` | not yet | decision 5: no binary is stored in the repo, so LFS never applies |
| Extract images into a temp folder outside the repo and delete it at the end, also on failure | `crav1-add-to-spec` | `crav1-add-to-spec/references/sources-binary.md` | `v2/skills/crav1-2-add-to-sot/` | not yet | decision 5 |
| An image the kit cannot view is left out as `[Image left out: <name>, not viewed]` and listed for a person to check | `crav1-add-to-spec` | `crav1-add-to-spec/references/sources-binary.md` | `v2/skills/crav1-2-add-to-sot/` | not yet | decision 5: an unclear part is marked "check the original"; partial: the starter preview lists a left-out image as `- sketch.png: [Image left out: sketch.png, not viewed]` (test_starter_apply.py::Starter::test_preview_writes_nothing_and_names_kind_and_place); add-to-sot does not, and decision 5's text copy of an image is not built |
| Exact duplicate images are stored once; the README lists each place; one question per image | `crav1-add-to-spec` | `crav1-add-to-spec/references/sources-binary.md` | `v2/skills/crav1-2-add-to-sot/` | not yet | decision 5: the text copy describes a repeated image once and lists each place; partial: `starter scan` marks files with the same bytes (`duplicate_of`, `also_at`) and the preview lists `Same bytes, stored once` (test_starter_tools.py::Scan::test_rows_hold_facts_hashes_and_no_kind); this applies to any file, images are not stored at all, and there is no README |
| Text under a black box in a PDF is never copied; mark `[redacted in source]` | `crav1-add-to-spec` | `crav1-add-to-spec/references/sources-rare.md` | `v2/skills/crav1-2-add-to-sot/` | not yet | decision 5 |
| A `.docx` is read with tracked changes accepted, each change and comment listed in the README; ones that affect a spec become open questions | `crav1-add-to-spec` | `crav1-add-to-spec/references/sources-rare.md` | `v2/skills/crav1-2-add-to-sot/` | not yet | decision 5; partial: `starter convert` accepts tracked changes, counts them, and returns each comment with author, date and text (test_starter_tools.py::Convert::test_word_to_markdown_with_tracked_changes_and_comments); no README listing and no open question per change |
| An ambiguous date (`03/04`) is kept as written with an open question; never guessed | `crav1-add-to-spec` | `crav1-add-to-spec/references/sources-rare.md` | `v2/skills/crav1-2-add-to-sot/` | not yet | decision 5: port the date rules; partial: `starter check` reports a date that reads two ways (`03/04/2025 reads two ways (day/month or month/day)`) and leaves an unambiguous one alone (test_starter_tools.py::Check::test_code_citations_decisions_and_dates); no open question is opened by the engine |
| A newer version of an imported document marks the older folder `Superseded by:`; only the newest is read for specs | `crav1-add-to-spec` | `crav1-add-to-spec/references/sources-rare.md` | `v2/skills/crav1-2-add-to-sot/` | not yet | decision 5: port the newer-version rule; partial: a changed document on a rerun is stored in a new dated folder (`…-architecture-doc-2`), the older copy is kept, and a newer imported decision supersedes the older one (test_starter_apply.py::Starter::test_yes_writes_originals_notes_manifest_and_decisions); no `Superseded by:` mark on the older copy |
| A `.docx` becomes Markdown with `docx_to_md.py convert` (paragraphs, headings, lists, bold, created date) and is checked word for word with `check` | `crav1-add-to-spec` | `crav1-add-to-spec/scripts/docx_to_md.py` · 1.195.0 | `v2/skills/crav1-2-add-to-sot/` | not yet | decision 5: the text copy; the word-for-word check sits beside the second read (new row below); partial: `starter convert` turns a Word file into Markdown (headings, paragraphs) and `starter check` checks it word for word (test_starter_tools.py::Check::test_quotes_docx_labels_and_svg, ::Convert::test_word_to_markdown_with_tracked_changes_and_comments); lists, bold and the created date are in `starter_convert.py` but not asserted |
| Imported sources: a mail, transcript, minutes, chat, screenshot or diagram that will be quoted gets a folder `docs/sources/YYYY-MM-DD-<slug>/`, written once by the parent | `crav1-bundle-to-specs` | `crav1-bundle-to-specs/references/sources.md` | `v2/skills/crav1-2-add-to-sot/references/capture.md` | folded into crav1-2-add-to-sot | decision 5: 2.0 captures each source as a note under `sot/`; the specs are not written from it here |
| Several documents get one folder each; after all are read the conflict pass runs; a run with no window uses the two-pass mode | `crav1-bundle-to-specs` | `crav1-bundle-to-specs/references/sources.md` | `v2/skills/crav1-2-link-to-spec/SKILL.md` | not yet | partial: link-to-spec finds conflicts between notes and one spec, per slug |
| A mail is written as text `mail.md`, the original stays outside the repo, and each embedded image is listed with convert-to-text or compress recommended, asked once before writing | `crav1-bundle-to-specs` | `crav1-bundle-to-specs/references/sources.md` | `v2/skills/crav1-2-add-to-sot/references/capture.md` | not yet | decision 5: text copy only, every image converted to text; partial: 2.0 keeps the mail's day, runner, file and names (test_add_show.py::MailCapture::test_mail_keeps_the_day_the_runner_the_file_and_the_names); no image convert or compress card |
| A file that is not an imported source does not get a folder; the worker writes the `Source:` and `Trace:` lines and does not import again | `crav1-bundle-to-specs` | `crav1-bundle-to-specs/references/sources.md` | none yet | not yet | |
| Sources folder `docs/sources/YYYY-MM-DD-<slug>/` with originals and a `README.md`; quotes carry `Source:` and `Trace:` lines | `crav1-docs` | `crav1-docs/concepts/data-layout.md` | `v2/skills/crav1-2-add-to-sot/` | not yet | decision 5: text copies in `sot/` with a location record for each binary; partial: 2.0 copies originals and points the note at them; no per-folder README or Trace line |
| Original kept under `docs/sources/` so every quote can be checked | `crav1-docs` | `crav1-docs/concepts/data-policy.md` | `v2/skills/crav1-2-add-to-sot/` | ported (test_add_show.py::MailCapture::test_mail_keeps_the_day_the_runner_the_file_and_the_names) | 2.0 copies the original with secrets removed; decision 5 keeps a mail (text) in the repo but moves a binary original outside, so this test must follow when binaries stop being copied |
| Source rules: superseded versions kept, newest decision wins, ambiguous dates kept as written | `crav1-docs` | `crav1-docs/concepts/data-policy.md` | `v2/skills/crav1-2-add-to-sot/` | not yet | decision 5: port the newer-version and date rules; partial: older stored copies are kept and the newer imported decision supersedes the older (test_starter_apply.py::Starter::test_yes_writes_originals_notes_manifest_and_decisions); ambiguous dates are flagged by `starter check` (test_starter_tools.py::Check::test_code_citations_decisions_and_dates); starter only, not add-to-sot |
| Word files accept tracked changes flagged; comments listed; duplicate images stored once | `crav1-docs` | `crav1-docs/concepts/data-policy.md` | `v2/skills/crav1-2-add-to-sot/` | not yet | decision 5 |
| Imported sources: a quoted mail, transcript, chat, or screenshot is stored once under `docs/sources/YYYY-MM-DD-<slug>/` with the personal-data and secrets check before slices | `crav1-existing-to-specs` | `crav1-existing-to-specs/branches/repos-and-bundle/BRANCH.md` · 1.30.0 | `v2/skills/crav1-2-add-to-sot/` | not yet | decision 5: stored once as a `sot/` text copy; decision 6: the data policy applies without a card; the check itself lives in add-to-spec |
| The original stays outside the repo, wherever the user chooses (OneDrive or other); the repo keeps only a text copy, which records file name, date, size and the user-given location so the right file can be found | none (new) | owner decision 5, 2026-12-02 | planned: `v2/skills/crav1-2-add-to-sot/` | not yet (new by decision 5) | partial: `sot/` holds UTF-8 text only; a tracked binary stays where it is and is cited by path, commit and SHA-256 (test_starter_apply.py::SourceBinaries::test_a_committed_image_is_cited_by_path_commit_and_sha256_and_never_copied), and `sot/repos.json` records each scanned repo's location, URL and commit (test_starter_repos.py::Setups::test_setup_two_the_kit_in_its_own_repo_reads_a_sibling_checkout); a binary from outside any repo gets no name, date, size or user-given location record |
| Text copy by kind: a PDF gets its extracted text with tables as Markdown; an image gets its visible text plus a description, a diagram as mermaid; an unclear part is marked "check the original" | none (new) | owner decision 5, 2026-12-02 | planned: `v2/skills/crav1-2-add-to-sot/` | not yet (new by decision 5) | partial: `starter convert` turns Word into Markdown, a spreadsheet into one CSV per sheet, and slides into Markdown, outside the repo; PDF needs a tool; an image is not converted (test_starter_tools.py::Convert::test_spreadsheet_slides_and_the_out_folder, ::Convert::test_pdf_without_a_tool_and_an_image_are_not_converted); no image text, description or mermaid, and no "check the original" mark |
| Import re-read: after each import, a clean second read of the original (fresh, not seeing the first result) is compared with the text copy and note; anything missed or different is listed for the user | none (new) | owner decision 5, 2026-12-02 | planned: `v2/skills/crav1-2-add-to-sot/` | not yet (new by decision 5) | addendum to decision 5 |
| On-demand re-read: the same second read runs later when asked (for example after a kit improvement) over stored text copies, and over the binary when the user points to it | none (new) | owner decision 5, 2026-12-02 | planned: `v2/skills/crav1-2-add-to-sot/` | not yet (new by decision 5) | addendum to decision 5 |

### C031: Check imported sources for personal data and secrets

Redact secrets always; flag personal data under a transfer data policy rule and ask keep or redact.

1.x skills: `crav1-add-to-spec`, `crav1-docs`, `crav1-show-or-ask-open-questions`, `crav1-bundle-to-specs`, `crav1-review-pr`. Status: `partial`. 27 functions, 2 of them new by decision 6.

| Function | 1.x skill | 1.x source | 2.0 home | Status | Note |
| --- | --- | --- | --- | --- | --- |
| Personal data check: flag work and private emails, phones and addresses in text and images, with a recommendation each (keep work contact details, redact private ones) | `crav1-add-to-spec` | `crav1-add-to-spec/references/sources.md` · 1.43.0 | planned: data policy in `v2/crav1_2/redact.py` | not yet | decision 6: the data policy (GDPR redaction, for example mobile numbers) is on by default and redacts without a per-import card; partial: since 2.0.0-alpha.29 add-to-sot replaces every phone number and mail address with `[redacted: personal data]` by default and keeps names, with no work/private split and no addresses (test_data_policy.py::DataPolicy::test_mobile_number_in_chat_redacted_by_default); partial: the starter flags emails, phones and other personal-data shapes in text it stores or quotes, by kind and place, never the value, and writes nothing until each is answered keep, redact or not-personal with a work/private place; a work email is kept, the rest redacted (test_starter_apply.py::Starter::test_yes_writes_originals_notes_manifest_and_decisions, ::Starter::test_preview_writes_nothing_and_names_kind_and_place); not in add-to-sot, nothing read from images, and it asks per item where decision 6 redacts by default |
| Secrets (connection strings, SAS tokens, API keys, passwords, private keys, VPN configs) are always redacted, listed by kind, never by value | `crav1-add-to-spec` | `crav1-add-to-spec/references/sources.md` · 1.43.0 | `v2/crav1_2/redact.py` | ported (test_redact.py::Patterns::test_every_shape_is_found_and_the_value_removed) | decision 6: secret redaction stays always on; nearest 2.0 test: `test_add_show.py::Capture::test_secret_value_is_not_stored`; partial: 2.0 patterns are keys, bearer tokens, private keys and `password`, `token` assignments; the note says `Redactions: secret`, not the 1.x kind list; 2.0.0-alpha.20: a bearer token needs a token-shaped value and `Bearer authentication` in prose stays, in add-to-sot and the starter (`test_starter_bearer.py::BearerRule::test_add_to_sot_keeps_the_prose_and_removes_the_token`) |
| Secrets are redacted in the mail copy; the original stays unchanged | `crav1-add-to-spec` | `crav1-add-to-spec/references/sources-mail.md` | `v2/crav1_2/redact.py` | ported (test_add_show.py::MailCapture::test_mail_keeps_the_day_the_runner_the_file_and_the_names) | 1.x edits `mail.md`; 2.0 edits the copy of the `.eml` |
| A secret in a `from-sources` quote stops the run and the source is not rewritten | `crav1-add-to-spec` | `crav1-add-to-spec/references/sources.md` | `v2/skills/crav1-2-add-to-sot/references/from-sources.md` | not yet | 2.0 refuses on a secret (`v2/crav1_2/add_to_sot.py`); no test opened for this refusal |
| Transfer data policy rule file, two host copies (`.cursor/rules/...mdc`, `.claude/rules/...md`); read the running host's copy, write the other from it | `crav1-add-to-spec` | `crav1-add-to-spec/references/sources-flagged.md` · 1.43.0 | planned: data policy in `v2/crav1_2/redact.py` | not yet | decision 6: the policy is on by default; a rule file is needed only to record an expressed opt-out; partial: 2.0 records the opt-out as the shared settings key `data_policy` (`settings data-policy off yes`), not a rule file (test_data_policy.py::DataPolicy::test_policy_off_keeps_numbers) |
| When both rule copies exist and differ, say so and ask which wins; never merge | `crav1-add-to-spec` | `crav1-add-to-spec/references/sources-flagged.md` · 1.43.0 | planned: data policy in `v2/crav1_2/redact.py` | not yet | decision 6 |
| Rule present with types, `auto-accept` or `review`, and hosted line: apply it, show one line naming it, ask no setup question | `crav1-add-to-spec` | `crav1-add-to-spec/references/sources-flagged.md` | planned: data policy in `v2/crav1_2/redact.py` | not yet | decision 6: the one line is the import ending line (new row below); partial: the starter stores the policy as one `policy.set` event (latest wins) and every later preview shows `Personal-data policy: <types>; <mode>; hosted: <where>.` instead of the setup questions (test_starter_apply.py::Starter::test_a_decision_without_a_reason_is_refused_and_a_policy_is_an_event); add-to-sot reads only the on/off `data_policy` setting and prints one ending line while it is on (test_data_policy.py::DataPolicy::test_ending_says_how_to_turn_off); no types, mode or hosted place |
| Rule incomplete: say what is missing, ask setup for this run, rewrite only after a yes | `crav1-add-to-spec` | `crav1-add-to-spec/references/sources-flagged.md` | planned: data policy in `v2/crav1_2/redact.py` | not yet | decision 6 |
| No rule and something flagged: four setup questions (types, auto-accept or review, hosted where, save the answers) | `crav1-add-to-spec` | `crav1-add-to-spec/references/sources-flagged.md` | none yet | dropped (decision 6, 2026-12-02) | the data policy is on by default, so an import asks no setup questions |
| Nothing flagged and no secret: say so in one line and continue | `crav1-add-to-spec` | `crav1-add-to-spec/references/sources-flagged.md` | planned: data policy in `v2/crav1_2/redact.py` | not yet | decision 6 |
| The "not legal advice" note with the hosted place, shown once above the flagged list | `crav1-add-to-spec` | `crav1-add-to-spec/references/sources-flagged.md` | planned: data policy in `v2/crav1_2/redact.py` | not yet | decision 6 drops the flagged list; the note needs a new place, such as the import ending line; partial: when items are flagged, the starter preview prints `Not legal advice. …` once, after the policy line that names the hosted place (test_starter_apply.py::Starter::test_preview_writes_nothing_and_names_kind_and_place); it comes below the flagged list, not above, and only in the starter |
| Flagged list: numbered items with `Recommended: keep.` or `redact.`, unplaced items with no recommendation, secrets last by kind | `crav1-add-to-spec` | `crav1-add-to-spec/references/sources-flagged.md` | none yet | dropped (decision 6, 2026-12-02) | part of the per-import personal-data card; the data policy redacts by default |
| One flagged-items card: accept all recommendations, or go one by one; free-text flips such as `keep 3, redact 5` | `crav1-add-to-spec` | `crav1-add-to-spec/references/sources-flagged.md` | none yet | dropped (decision 6, 2026-12-02) | the per-import personal-data card is dropped |
| Unplaced items are always asked keep or redact, even under auto-accept, in one questions call | `crav1-add-to-spec` | `crav1-add-to-spec/references/sources-flagged.md` · 1.70.0 | none yet | dropped (decision 6, 2026-12-02) | the per-import personal-data card is dropped; the data policy redacts by default |
| A redaction is noted in the README by kind, says the file is no longer the untouched original; nothing written until every item is answered | `crav1-add-to-spec` | `crav1-add-to-spec/references/sources-flagged.md` | `v2/skills/crav1-2-add-to-sot/` | not yet | decision 6: no items are asked; decision 5: the text copy notes each redaction by kind; partial: the starter's yes refuses while a flagged item has no answer and writes nothing (test_starter_apply.py::Starter::test_yes_refuses_an_unanswered_flag); a redaction is marked in place by kind (`[redacted: personal data]`, `[redacted: secret]`), and the result check compares a redacted copy with the plan and says so (::FaithfulBytes::test_the_result_check_names_what_differs); no README note |
| A redact on an as-is image cannot leave the image unchanged: ask for compress, convert or leave out | `crav1-add-to-spec` | `crav1-add-to-spec/references/sources-flagged.md` | none yet | dropped (decision 5, 2026-12-02) | no image is kept as-is in the repo; its text copy is redacted |
| Personal-data and secrets check on imported sources, with one question for flagged items and a transfer data policy that may be written after a yes | `crav1-bundle-to-specs` | `crav1-bundle-to-specs/references/sources.md` · 1.35.0 | `v2/crav1_2/redact.py` | not yet | decision 6: the data policy is on by default, with no flagged-items question; partial: 2.0 removes secret values (test_add_show.py::Capture::test_secret_value_is_not_stored) and keeps names; the data policy runs in add-to-sot, not in the starter's bundle path |
| Secrets are always redacted, listed by kind only, never stored | `crav1-docs` | `crav1-docs/concepts/data-policy.md` | `v2/crav1_2/redact.py` | ported (test_add_show.py::Capture::test_secret_value_is_not_stored) | decision 6 keeps it |
| Personal-data table: work email, office phone and address kept; private ones redacted; unplaceable ones asked | `crav1-docs` | `crav1-docs/concepts/data-policy.md` | planned: data policy in `v2/crav1_2/redact.py` | not yet | decision 6: the policy (GDPR redaction, for example mobile numbers) is on by default; nothing is asked per import; partial: add-to-sot keeps names and redacts every phone number and mail address, work ones too (test_data_policy.py::DataPolicy::test_mobile_number_in_chat_redacted_by_default); no address handling |
| Once-per-repo transfer data policy: four questions, saved as a project rule file | `crav1-docs` | `crav1-docs/concepts/data-policy.md` | planned: data policy in `v2/crav1_2/redact.py` | not yet | decision 6: on by default; turned off only by an expressed decision; partial: with no policy in the log, the starter preview asks for the one-time answers (types, auto-accept or review, where the repo is hosted), and the yes saves them as one `policy.set` event, not a rule file, and writes no `.claude`/`.cursor` file (test_starter_apply.py::Starter::test_a_decision_without_a_reason_is_refused_and_a_policy_is_an_event); starter only; decision 6 makes the policy on by default instead |
| Policy modes `review` and `auto-accept`; items with no recommendation always asked in one batch | `crav1-docs` | `crav1-docs/concepts/data-policy.md` | none yet | dropped (decision 6, 2026-12-02) | the per-import card is dropped; the policy applies without asking |
| Import hard cases: temp files outside the repo, unviewable images, headless two-pass, partial extracts, black-boxed text | `crav1-docs` | `crav1-docs/concepts/data-policy.md` | `v2/skills/crav1-2-add-to-sot/` | not yet | decision 5; partial: the starter's two-pass mode leaves its questions and answers in the system temp folder, outside the repo, and finishes from them (test_starter_apply.py::Starter::test_two_pass_leaves_questions_in_temp_and_finishes); `starter convert` refuses an output inside the repo (test_starter_tools.py::Convert::test_spreadsheet_slides_and_the_out_folder); an unviewed image is listed as `[Image left out: <name>, not viewed]`; no partial-extract or black-boxed-text handling |
| Personal-data and secrets check on the draft and posted text before saving; secrets always redacted by kind | `crav1-review-pr` | `crav1-review-pr/references/comment-as-posted.md` · 1.67.0 | none yet | not yet | decision 6: the data policy applies here too, on by default |
| Personal-data and secrets check runs on the draft; a secret is always removed and never a choice | `crav1-show-or-ask-open-questions` | `crav1-show-or-ask-open-questions/references/drafting.md` | `v2/crav1_2/redact.py` | not yet | decision 6: on by default; partial: 2.0 removes secret values on capture (test_add_show.py::Capture::test_secret_value_is_not_stored) but keeps names and drafts nothing |
| Transfer data policy is used when it exists, may be written after a yes, and an unplaceable item is asked one at a time | `crav1-show-or-ask-open-questions` | `crav1-show-or-ask-open-questions/references/drafting.md` · 1.71.2 | planned: data policy in `v2/crav1_2/redact.py` | not yet | decision 6: the policy is on by default; whether a draft still asks about an unplaceable item is open |
| Data policy on by default: GDPR redaction (for example mobile numbers) applies to every import; it is turned off only by an expressed decision | none (new) | owner decision 6, 2026-12-02 | `v2/crav1_2/redact.py` | ported (test_data_policy.py::DataPolicy::test_mobile_number_in_chat_redacted_by_default) | add-to-sot replaces phone numbers and mail addresses with `[redacted: personal data]` in quotes, know blocks and copies, and keeps names; only `settings data-policy off yes` turns it off (::DataPolicy::test_policy_off_keeps_numbers); the starter keeps its own answers |
| Every import ending carries one line saying the data policy is on and how to turn it off | none (new) | owner decision 6, 2026-12-02 | `v2/crav1_2/add_to_sot.py` | ported (test_data_policy.py::DataPolicy::test_ending_says_how_to_turn_off) | every add-to-sot capture ending, dry run included, carries one `Data policy is on:` line naming `settings data-policy off`; no line when it is off |

### C032: Keep one full note per input

Write every input as a dated note under `docs/notes/` with `used_by`, `Full source:` links and generated indexes.

1.x skills: `crav1-add-to-spec`, `crav1-docs`, `crav1-bundle-to-specs`, `crav1-existing-to-specs`, `crav1-ideas-to-spec`, `crav1-spark-to-spec`, `crav1-tighten-spec`. Status: `superseded by crav1-2-add-to-sot` (decision 7). 23 functions.

| Function | 1.x skill | 1.x source | 2.0 home | Status | Note |
| --- | --- | --- | --- | --- | --- |
| The note keeps the source date apart from the import (Added) date | `crav1-add-to-spec` | `crav1-add-to-spec/references/notes.md` · 1.61.0 | `v2/skills/crav1-2-add-to-sot/references/capture.md` | ported (test_add_show.py::MailCapture::test_mail_keeps_the_day_the_runner_the_file_and_the_names) | 1.x names the note file and month folder by source date; 2.0 names `sot/<date>-<slug>/` |
| Every input becomes one full note `docs/notes/YYYY-MM/YYYY-MM-DD-<slug>.md` by source date; no source date means the import date and `source_date: none` | `crav1-add-to-spec` | `crav1-add-to-spec/references/notes.md` · 1.61.0 | `v2/skills/crav1-2-add-to-sot/` | superseded by crav1-2-add-to-sot | decision 7: one note store, `sot/<date>-<slug>/note.md` plus an event; no month folder, no `source_date: none` |
| Note is never absorbed and never split; no absorb question; `used_by` grows as specs take points | `crav1-add-to-spec` | `crav1-add-to-spec/references/notes.md` · 1.61.0 | planned: `used_by` event in `.crav1-2/events.jsonl` | not yet | decision 7: port `used_by` as an event; 2.0 tracks reads per spec in the event log today |
| Note front matter: title, kind, source, source_date, imported, source_folder, commits, pr_note, used_by, waiting_for, later_for | `crav1-add-to-spec` | `crav1-add-to-spec/assets/note.md` · 1.61.0 | `v2/crav1_2/notes.py` | superseded by crav1-2-add-to-sot | decision 7: the 2.0 note shape (passages, anchors, Know about this); `used_by`, `waiting_for` and `later_for` become events (rows below) |
| Duplicate check: same source again says `already imported on <date> as <note>`; options Reuse the existing note (Recommended) or Skip | `crav1-add-to-spec` | `crav1-add-to-spec/references/notes.md` · 1.61.0 | `v2/skills/crav1-2-add-to-sot/` | not yet | decision 7: keep the duplicate check; partial: 2.0 only extends a `this-session` note with new passages (`note.extended`); partial: a starter rerun on the same commit reuses the earlier verdicts, skips notes whose sources are unchanged (`Unchanged, skipped: 2 notes`, `Nothing new since the last run.`) and writes nothing (test_starter_verdicts.py::Reruns::test_a_rerun_on_the_same_commit_reuses_verdicts_and_writes_nothing); add-to-sot only extends a `this-session` note; no `already imported on <date> as <note>` message and no Reuse/Skip choice |
| Same point from a different source adds the new note as a second `Full source:`; never repeat the point | `crav1-add-to-spec` | `crav1-add-to-spec/references/notes.md` · 1.61.0 | none yet | not yet | |
| Each spec point is followed by `Full source: docs/notes/...`; the slug is added to `used_by` | `crav1-add-to-spec` | `crav1-add-to-spec/references/notes.md` · 1.61.0 | `v2/skills/crav1-2-link-to-spec/` | not yet | decision 7: `used_by` as an event; partial: written items carry a pointer to the note passage |
| A parked spec (`Parked:` line) gets nothing written; its slug goes in `waiting_for`; say `saved as a note for <slug> (parked)` | `crav1-add-to-spec` | `crav1-add-to-spec/references/notes.md` · 1.60.0 | planned: `waiting_for` event in `.crav1-2/events.jsonl` | not yet | decision 7: port `waiting_for` as an event |
| Skip `docs/specs/retired/` and `Moved:` pointers as targets | `crav1-add-to-spec` | `crav1-add-to-spec/references/notes-1.61.md` · 1.60.0 | none yet | not yet | |
| Notes saved for later: `later_for: [<slug> or general]`; never `waiting_for` | `crav1-add-to-spec` | `crav1-add-to-spec/references/notes.md` · 1.195.0 | planned: `later_for` event in `.crav1-2/events.jsonl` | not yet | decision 7: port `later_for` as an event; partial: add-to-sot accepts a `later_for` mark as a `note.marked` event, but no test writes one and no save-for-later card sets it |
| Converted-spec note says `Converted from spec, no research owner`; shown stale, no revisit offered | `crav1-add-to-spec` | `crav1-add-to-spec/references/notes-1.61.md` | none yet | not yet | |
| Indexes are generated: `notes_index.py` builds `docs/notes/index.md` and each month `index.md`; never hand-edited | `crav1-add-to-spec` | `crav1-add-to-spec/scripts/notes_index.py` · 1.61.0 | `v2/crav1_2/views.py` | superseded by crav1-2-add-to-sot | decision 7: one note store; 2.0 rebuilds `sot/index.md` and the fact, decision and assumption views from the log (test_views.py::Render::test_delete_and_rebuild_is_byte_identical) |
| `notes_index.py --check` exits 1 when an index differs from a rebuild | `crav1-add-to-spec` | `crav1-add-to-spec/scripts/notes_index.py` · 1.61.0 | `v2/crav1_2/lint.py` | not yet | 2.0 has `lint`, not an index drift check |
| `notes_index.py later --slug <slug or general>` lists notes saved for later | `crav1-add-to-spec` | `crav1-add-to-spec/scripts/notes_index.py` · 1.195.0 | planned: `later_for` event in `.crav1-2/events.jsonl` | not yet | decision 7: the list is read from `later_for` events |
| A spec line that quotes a `docs/notes/` note adds the slug to `used_by` and a `Full source:` link; notes never absorbed | `crav1-bundle-to-specs` | `crav1-bundle-to-specs/references/notes.md` · 1.61.0 | `v2/skills/crav1-2-link-to-spec/SKILL.md` | superseded by crav1-2-link-to-spec | different mechanism: `Full source: sot/...` anchors; decision 7 ports `used_by` as an event |
| Notes folder: one note per input at `docs/notes/YYYY-MM/` with front matter and the full source | `crav1-docs` | `crav1-docs/concepts/data-layout.md` · 1.61.0 | `v2/skills/crav1-2-add-to-sot/` | ported (test_add_show.py::Capture::test_session_chat_writes_one_note_one_event_and_the_index) | 2.0 note lives at `sot/<YYYY-MM-DD-slug>/note.md`, not `docs/notes/` |
| Generated notes indexes (per month and top level); a check fails when stale | `crav1-docs` | `crav1-docs/concepts/data-layout.md` · 1.61.0 | `v2/crav1_2/views.py` | not yet | the rebuild is tested; there is no stale-index check (nearest 2.0 test: `test_views.py::Render::test_delete_and_rebuild_is_byte_identical`); 2.0 rebuilds `sot/index.md`; no CI `--check` word |
| Same source again is not written twice: `already imported on <date> as <note>` | `crav1-docs` | `crav1-docs/concepts/data-layout.md` · 1.61.0 | `v2/crav1_2/fold.py` | not yet | decision 7: keep the duplicate check; partial: 2.0 drops an exact duplicate event and a repeated session id adds only new passages; no import-date message; partial: the starter writes nothing for a source already imported and unchanged (test_starter_verdicts.py::Reruns::test_a_rerun_on_the_same_commit_reuses_verdicts_and_writes_nothing), and a decision already recorded is reported `Already recorded` (test_starter_atomic.py::NothingDropped::test_a_rerun_keeps_decisions_and_address_answers_once); the message does not name the import date or note |
| Note fields `used_by`, `waiting_for`, `later_for`, `commits`, `pr_note`; older flat notes migrate | `crav1-docs` | `crav1-docs/concepts/data-layout.md` · 1.195.0 | `v2/crav1_2/add_to_sot.py` | not yet | decision 7: `used_by`, `waiting_for` and `later_for` become events; decision 4: `commits` and `pr_note` go with the `code-change` and `pr` kinds; decision 8: older flat notes are not migrated in 2.0; partial: capture payload `marks` become `note.marked` events, shown on the note page and never note fields (test_add_show.py::Contradiction::test_note_marks_are_events); the test covers `used_by` and `waiting_for` only, and `from-pr` writes no `pr_note` |
| A quoted `docs/notes/` note gets this slug in `used_by` and a `Full source:` link; index regenerated; never `Absorbed by` | `crav1-existing-to-specs` | `crav1-existing-to-specs/branches/repos-and-bundle/BRANCH.md` | `v2/skills/crav1-2-link-to-spec/SKILL.md` | superseded by crav1-2-link-to-spec | decision 7: `Full source: sot/...` anchors; `used_by` as an event |
| A spec line that quotes a `docs/notes/` note adds the slug to `used_by` and a `Full source:` link; notes are never absorbed | `crav1-ideas-to-spec` | `crav1-ideas-to-spec/references/notes.md` · 1.61.0 | `v2/skills/crav1-2-link-to-spec/SKILL.md` | superseded by crav1-2-link-to-spec | different mechanism: `Full source: sot/...` anchors; decision 7 ports `used_by` as an event |
| A spec line that quotes a `docs/notes/` note adds the slug to the note's `used_by` and a `Full source:` link; notes are never absorbed | `crav1-spark-to-spec` | `crav1-spark-to-spec/references/notes.md` · 1.61.0 | `v2/skills/crav1-2-link-to-spec/SKILL.md` | superseded by crav1-2-link-to-spec | different mechanism: link-to-spec writes `Full source: sot/facts.md#F-...` anchors (test_link.py::WriteBack::test_check_5_item_lines_and_the_1x_scripts); no notes index; decision 7 ports `used_by` as an event |
| A fix that quotes a `docs/notes/` note adds the slug to `used_by` and a `Full source:` link; notes never absorbed | `crav1-tighten-spec` | `crav1-tighten-spec/references/notes.md` · 1.61.0 | `v2/skills/crav1-2-link-to-spec/SKILL.md` | superseded by crav1-2-link-to-spec | different mechanism: `Full source: sot/...` anchors; decision 7 ports `used_by` as an event |

### C033: Mark research stale and clear it when it is updated

Compare new information with `docs/research/`, mark a note stale after a yes, draft a revisit request, and clear or narrow the mark when the note is updated.

1.x skills: `crav1-add-to-spec`, `crav1-refresh-system-notes`, `crav1-docs`, `crav1-resolve-open-questions`. Status: `not yet`. 18 functions.

| Function | 1.x skill | 1.x source | 2.0 home | Status | Note |
| --- | --- | --- | --- | --- | --- |
| Research compare after each kept quote: list a contradiction or an answered open question against `docs/research/*.md` and `## Research findings`; unclear is not a hit | `crav1-add-to-spec` | `crav1-add-to-spec/references/research-stale.md` · 1.37.0 | none yet | not yet | |
| Mark research stale only after a yes (Yes, No); the research question comes before the landscape question | `crav1-add-to-spec` | `crav1-add-to-spec/references/research-stale-mark.md` · 1.37.0 | none yet | not yet | |
| The mark: `> Stale since <date>: ...` on the research note; a `Stale since` line and `Point:` lines under `## Research findings` | `crav1-add-to-spec` | `crav1-add-to-spec/references/research-stale-mark.md` · 1.37.0 | none yet | not yet | |
| Offer a revisit-request draft for the note's owner (or without an owner); drafted in chat, never sent | `crav1-add-to-spec` | `crav1-add-to-spec/references/research-stale-mark.md` · 1.37.0 | none yet | not yet | |
| Clear check on an updated research note: judge each listed point resolved, partly or not addressed, with no question to the user | `crav1-add-to-spec` | `crav1-add-to-spec/references/research-stale-clear.md` · 1.38.0 | none yet | not yet | |
| All points resolved: remove the blockquote and the `Stale since` line; add `Cleared <date>: ...` and one line per point | `crav1-add-to-spec` | `crav1-add-to-spec/references/research-stale-clear.md` · 1.38.0 | none yet | not yet | |
| Some points open: narrow to `Stale since <date>, N of M points open: ...`; add `Resolved <date>:` lines | `crav1-add-to-spec` | `crav1-add-to-spec/references/research-stale-clear.md` · 1.38.0 | none yet | not yet | |
| Route each open point: follow-up revisit to the owner, open question waiting for someone else, decision question, or ask who can answer | `crav1-add-to-spec` | `crav1-add-to-spec/references/research-stale-clear.md` · 1.38.0 | none yet | not yet | |
| Older mark with no `Point:` lines is split into the hits it was made from, not counted as one point | `crav1-add-to-spec` | `crav1-add-to-spec/references/research-stale-clear.md` | none yet | not yet | |
| Follow-up revisit request numbered `Follow-up N of this mark`; three or more suggests a conversation instead | `crav1-add-to-spec` | `crav1-add-to-spec/references/research-stale-clear.md` | none yet | not yet | |
| The updated note's own open questions that lie outside the owner are written on each linked spec, as someone-else-has-the-fact or a decision | `crav1-add-to-spec` | `crav1-add-to-spec/references/research-stale-clear.md` | none yet | not yet | |
| A spec line the update says should change becomes an open question naming the wording's source; the line is not rewritten | `crav1-add-to-spec` | `crav1-add-to-spec/references/research-stale-clear.md` | none yet | not yet | |
| A kept quote or a resolved question that settles a waiting stale point re-checks it: `Resolved`, then `Cleared <date>: open question on <slug> answered.` | `crav1-add-to-spec` | `crav1-add-to-spec/references/research-stale-clear.md` | none yet | not yet | |
| Readers show a stale or narrowed research note as stale and never clear it themselves | `crav1-add-to-spec` | `crav1-add-to-spec/references/research-stale.md` | none yet | not yet | |
| Research stale marks: blockquote on the note, `Stale since` and `Point:` lines on specs | `crav1-docs` | `crav1-docs/concepts/data-layout.md` | none yet | not yet |  |
| Pointed at an updated `docs/research/` note: judge each listed stale point, clear or narrow the mark, route the unresolved points, no question to the user | `crav1-refresh-system-notes` | `crav1-refresh-system-notes/references/research-note.md` · 1.38.0 | none yet | not yet | rules live in add-to-spec `research-stale-clear.md` |
| Research: an older mark with no point lines is split into its hits; the note's own open questions are routed even when the mark clears; `Cleared <date>:` line written only on a clear | `crav1-refresh-system-notes` | `crav1-refresh-system-notes/references/research-note.md` · 1.38.0 | none yet | not yet | drafts stay in chat; nothing is sent |
| Stale research point: when the answered question was waiting on one, re-check it, clear the mark when no point is open, include a summary in the recap | `crav1-resolve-open-questions` | `crav1-resolve-open-questions/references/stale-point.md` | none yet | not yet | |

### C034: Track which branch and commit each spec was synced from

Keep `Synced at` and Match `Branch:` lines merge-safe, report branch state and promotion, and sweep every open branch with new commits.

1.x skills: `crav1-add-to-spec`, `crav1-refresh-system-notes`, `crav1-docs`, `crav1-open-pr`. Status: `not yet`. 21 functions.

| Function | 1.x skill | 1.x source | 2.0 home | Status | Note |
| --- | --- | --- | --- | --- | --- |
| `branches`, `branches-all`, `branches-skip-stale`: import every open branch with new commits in one batch | `crav1-add-to-spec` | `crav1-add-to-spec/references/branches-sweep.md` · 1.79.0 | `v2/crav1_2/source_scan.py` | not yet | partial: `/crav1-2-import-source-changes` reads every visible branch (local heads and fetched remote refs) and takes each new commit once in one preview and one yes (test_import_source_changes.py::Position::test_each_commit_once_across_branches_and_nothing_twice, ::Position::test_unpushed_and_remote_commits_are_both_read); it imports into SoT notes, not specs, with no stale marking and no skip-stale choice |
| Fork point: the candidate parent with the fewest own commits; `(into ...)` marker wins; headless stops with `No fork point found for <branch>. Name a commit range.` | `crav1-add-to-spec` | `crav1-add-to-spec/references/branches.md` · 1.64.0 | none yet | not yet | |
| Sibling checkout `../<repo>` read-only; headless stops `No checkout found for <repo>. Name its path.` | `crav1-add-to-spec` | `crav1-add-to-spec/references/branches.md` · 1.64.0 | none yet | not yet | |
| Spec branch and sub-branches: the into question (`Does it merge into <parent>?`), `(into ...)` and `(spec branch)` markers written after a yes | `crav1-add-to-spec` | `crav1-add-to-spec/references/branches.md` · 1.68.0 | none yet | not yet | |
| `Merges into` question: record the parent in the `repos.md` cell after a yes, never create `repos.md` | `crav1-add-to-spec` | `crav1-add-to-spec/branches/code-change/references/change.md` · 1.64.0 | none yet | not yet | |
| `Synced at` for a whole-repo read goes in `repos.md` `## Synced at`, one line per repo and branch; one-slice read goes in the slice's `spec.md` | `crav1-add-to-spec` | `crav1-add-to-spec/branches/code-change/references/synced-at.md` · 1.84.0 | none yet | not yet | |
| No stamp before the confirmed writes; a notes-only answer writes no `Synced at`, `Branch:` line or spec line | `crav1-add-to-spec` | `crav1-add-to-spec/branches/code-change/references/synced-at.md` · 1.193.0 | `v2/crav1_2/source_apply.py` | not yet | partial: the position (`scan.done`) is written only by `source apply yes`; the preview writes nothing and no spec is ever edited (test_import_source_changes.py::PreviewAndYes::test_preview_writes_nothing_and_yes_writes_entries_and_events_and_never_a_spec); a notes-only import still moves the position, so the second half has no 2.0 match |
| A one-slice read of a work branch adds a `- Branch:` line under `## Match` in sorted place; a base branch is never added | `crav1-add-to-spec` | `crav1-add-to-spec/branches/code-change/references/synced-at.md` · 1.67.1 | none yet | not yet | |
| Branches sweep: list unmerged branches with new commits, stale ones marked, one confirm card (all, skip stale, name, stop), a shared commit imported once | `crav1-add-to-spec` | `crav1-add-to-spec/references/branches-sweep.md` · 1.79.0 | `v2/crav1_2/source_scan.py` | not yet | partial: the preview lists each new commit with its branch and one yes imports them; a commit shared by several branches is imported once, and `skip` covers a commit without importing it (test_import_source_changes.py::Position::test_each_commit_once_across_branches_and_nothing_twice, ::PreviewAndYes::test_skip_covers_a_commit_without_importing_it); no stale marking and no per-branch all/skip-stale/name choice |
| Merge-safe `Synced at`: one slice line and one `repos.md` bullet per repo and branch, sorted, a new read replaces only its own line | `crav1-add-to-spec` | `crav1-add-to-spec/references/merge-safe.md` · 1.84.0 | none yet | not yet | |
| Merge-safe Match `Branch:` lines, open questions as plain bullets found by their words, `Q#` display only | `crav1-add-to-spec` | `crav1-add-to-spec/references/merge-safe.md` · 1.86.0 | `v2/crav1_2/slice_read.py` | not yet | partial: 2.0 reads questions by words and `Blocks:`; it writes no Branch line |
| One spec, several branches: `Synced at`, Match `Branch:`, task `(branch:)`, merged across branches | `crav1-docs` | `crav1-docs/concepts/data-layout.md` · 1.64.0 | `v2/crav1_2/branch_map.py` | not yet | one loop fixture; `Synced at` and Match lines are not read (nearest 2.0 test: `test_ready_check.py::Parity::test_branches_in_a_loop`); 2.0 groups branches from files, no git |
| Merge-safe formats: one line per repo and branch, sorted insert, `migrate-formats` | `crav1-docs` | `crav1-docs/concepts/data-layout.md` · 1.84.0 | `v2/crav1_2/paths.py` | not yet | partial: 2.0 owns `crav1-2:item` lines and checks 1.x lines are unchanged (`check-lines`); no migration |
| Reading spec files is not reading a repo: the alone path sets no `Synced at` and does not stamp the docs repo | `crav1-refresh-system-notes` | `crav1-refresh-system-notes/SKILL.md` | none yet | not yet | |
| A whole-repo read sets that repo's `Synced at` line in `repos.md` (`<branch>@<sha7>, <date>`); adds the section when missing; no row or no file means no write | `crav1-refresh-system-notes` | `crav1-refresh-system-notes/SKILL.md` · 1.84.0 | `v2/crav1_2/starter_write.py` | not yet | partial: the starter's first yes on a whole repo records the repo's position as one `scan.done` event with the visible branch tips (test_import_source_changes.py::FirstRun::test_the_starter_writes_the_starting_position); later `source apply yes` moves it; no `repos.md` line |
| A one-slice read writes that slice's `Synced at: <repo> <branch>@<sha7>, <date>` line in `spec.md` and leaves `repos.md` alone | `crav1-refresh-system-notes` | `crav1-refresh-system-notes/SKILL.md` · 1.84.0 | none yet | not yet | |
| A rewritten branch says `<branch>: branch rewritten since last read (was <sha>)` and measures drift from the fork point; never an error | `crav1-refresh-system-notes` | `crav1-refresh-system-notes/SKILL.md` | `v2/crav1_2/source_scan.py` | not yet | a repo other than the open one is read from `../<repo>`; partial: after history is rewritten, a commit with the same content (`git patch-id`) as one already imported is not imported again and the preview says "History was rewritten", naming the new commit and the one it matches (test_import_source_changes.py::Position::test_rewritten_history_falls_back_to_content); no drift from the fork point is measured |
| Never stamp a repo or slice that was not read; a consumer uses the older of the repo and slice line, none means unknown | `crav1-refresh-system-notes` | `crav1-refresh-system-notes/SKILL.md` · 1.84.0 | none yet | not yet | |
| After a work commit and after a merge, one card asks **Add these N lines to the spec?** (**Yes, write them**, **Change something**, **Not now**); nothing is asked when there are none | `crav1-add-to-spec` | `crav1-docs/reference/write-at-source.md` · 1.219.0 | none yet | not yet | finalize-commit, merge-pr and the build walk's commit and merge steps |
| `spec_lines.py` collects the lines from what the work touched: In the code paths not yet named, the `Synced at` stamp, the Match `Branch:` line and one Trace line; the kit only words them and writes on yes | `crav1-add-to-spec` | `crav1-add-to-spec/scripts/spec_lines.py` · 1.219.0 | none yet | not yet | |
| `/crav1-open-pr` adds `- Branch: <head> (PR <n>)` for any work branch of the slice, `fix/...` included | `crav1-open-pr` | `crav1-open-pr/references/after.md` · 1.219.0 | none yet | not yet | `pr_common.py match-line` |

### C035: Take in commits merged since the last sync

After a merge, check each `Synced at` branch for newly merged commits and offer one take-in card.

1.x skills: `crav1-add-to-spec`, `crav1-update-specs-from-changes-and-prs`, `crav1-build-walk`, `crav1-merge-pr`, `crav1-pr-status`, `crav1-tighten-and-plan-ready-to-build`. Status: `partial`. 9 functions.

| Function | 1.x skill | 1.x source | 2.0 home | Status | Note |
| --- | --- | --- | --- | --- | --- |
| `merged_since_sync.py check`: has a branch in the `Synced at` lines merged since the recorded commit; one yes card; headless only reports | `crav1-add-to-spec` | `crav1-add-to-spec/scripts/merged_since_sync.py` · 1.194.0 | `v2/crav1_2/source_scan.py` | ported (test_import_source_changes.py::Position::test_each_commit_once_across_branches_and_nothing_twice) |  |
| `merged_since_sync.py stamp` moves `Synced at` to the merge, only with `--yes` | `crav1-add-to-spec` | `crav1-add-to-spec/scripts/merged_since_sync.py` · 1.194.0 | `v2/crav1_2/source_apply.py` | ported (test_import_source_changes.py::PreviewAndYes::test_preview_writes_nothing_and_yes_writes_entries_and_events_and_never_a_spec) |  |
| `start_check.py state`: `origin/<base>` before a stale local base, one quiet fetch, merged tip found with its merge commit and PR number | `crav1-add-to-spec` | `crav1-add-to-spec/scripts/start_check.py` · 1.196.0 | none yet | not yet | |
| Merged-since-sync check after a walk branch's pull request merges, with a take-in yes card | `crav1-build-walk` | `crav1-build-walk/references/sync.md` · 1.194.0 | none yet | not yet | |
| Merged-since-sync check with a take-in card, using `--merged <branch>=<merge commit>` after the branch is deleted | `crav1-merge-pr` | `crav1-merge-pr/references/after-merge.md` · 1.194.0 | none yet | not yet | |
| Merged-since-sync check before the closing prompt, with a take-in yes card; skipped for a PR with no spec | `crav1-pr-status` | `crav1-pr-status/references/offers.md` · 1.194.0 | none yet | not yet | `merged_since_sync.py check` |
| At the start: merged-since-sync check against each `Synced at:` branch, with one `take-in` card | `crav1-tighten-and-plan-ready-to-build` | `crav1-tighten-and-plan-ready-to-build/references/steps.md` · 1.194.0 | none yet | not yet | |
| Merged-since-sync check per spec before its write card: one yes card to take in merged PR commits, then stamp; `not now` writes nothing | `crav1-update-specs-from-changes-and-prs` | `crav1-update-specs-from-changes-and-prs/references/manual-flow.md` · 1.194.0 | none yet | not yet | the check script lives in `crav1-add-to-spec`; fetch once since 1.196.0; per-branch base since 1.195.0 |
| Auto flow runs the same check headless and prints its report line when the status is `merged`; writes nothing for it | `crav1-update-specs-from-changes-and-prs` | `crav1-update-specs-from-changes-and-prs/references/auto-flow.md` · 1.194.0 | `v2/crav1_2/source_apply.py` | not yet | partial: `source signal` is the headless check: with no `yes` it reports and writes nothing; `source signal yes` records one `repo.changed` and imports nothing (test_import_source_changes.py::PreviewAndYes::test_signal_writes_repo_changed_once_and_imports_nothing); no auto flow calls it yet |

### C036: Report the state of a spec's branches

Say which work branches and sub-branches are merged, gone, rewritten or reverted.

1.x skills: `crav1-help`, `crav1-merge-pr`, `crav1-tasks-ready-to-build`, `crav1-verify-build-against-spec`, `crav1-add-to-spec`. Status: `not yet`. 10 functions.

| Function | 1.x skill | 1.x source | 2.0 home | Status | Note |
| --- | --- | --- | --- | --- | --- |
| Branch state report: the Branches line (merged by ancestor, patch-id or host PR; gone, rewritten, shared, reverted), Sub-branches line | `crav1-add-to-spec` | `crav1-add-to-spec/references/branches.md` · 1.64.0 | none yet | not yet | |
| Status Branches line: merged count per repo, own commits since fork, deleted, rewritten, age in whole days | `crav1-help` | `crav1-help/references/status.md` · 1.64.0 | none yet | not yet | 2.0 ready check uses no git |
| Status sub-branch count, `left behind`, and `merged, reverted on <base>` lines; report only | `crav1-help` | `crav1-help/references/status.md` · 1.68.0 | none yet | not yet |  |
| Spec branches line: `<n> of <m> branches of <slug> now merged into <target>`, with the verify hint when all are in | `crav1-merge-pr` | `crav1-merge-pr/references/after-merge.md` · 1.64.0 | none yet | not yet | |
| Sub-branch counts, `left behind` and reverted-branch reporting | `crav1-merge-pr` | `crav1-merge-pr/references/after-merge.md` · 1.68.0 | none yet | not yet | |
| Branches line under the counts: work branches contained or same change by `git cherry`, `(also in <slug>)` | `crav1-tasks-ready-to-build` | `crav1-tasks-ready-to-build/references/work-branches.md` · 1.64.0 | none yet | not yet | deliberate difference: 2.0 does no git |
| Sub-branches `(into <spec branch>)` and reverted merges reported | `crav1-tasks-ready-to-build` | `crav1-tasks-ready-to-build/references/sub-branches.md` · 1.68.0 | none yet | not yet | |
| Branches line in the TL;DR for spec work branches: merged or not, own commits, deleted, rewritten, unknown | `crav1-verify-build-against-spec` | `crav1-verify-build-against-spec/references/work-branches.md` · 1.64.0 | none yet | not yet | report only |
| Sub-branches line and `merged, reverted on <base>` entries; done counts top-level branches only | `crav1-verify-build-against-spec` | `crav1-verify-build-against-spec/references/sub-branches.md` · 1.68.0 | none yet | not yet | report only |
| Merged state comes from git (a merge commit on the base, or the branch already in the base) or the host, never from the word "merged" in the spec; when git shows a merge the Match line does not say, a yes card marks that line merged | `crav1-tasks-ready-to-build` | `crav1-tighten-and-plan-ready-to-build/scripts/walk_progress.py` · 1.222.0 | none yet | not yet | |

### C037: Migrate 1.x files to the merge-safe and month-folder formats

One-time rewrites of older note, spec and PR-record formats, with a dry run and a nothing-lost check.

1.x skills: `crav1-add-to-spec`. Status: `not yet` (the 5 migration rows are dropped by decision 8; the move step is new). 6 functions, 1 of them new by decision 8.

| Function | 1.x skill | 1.x source | 2.0 home | Status | Note |
| --- | --- | --- | --- | --- | --- |
| `migrate-formats`: one-time rewrite to the merge-safe formats, dry run then one yes | `crav1-add-to-spec` | `crav1-add-to-spec/SKILL.md` · 1.84.0 | none yet | dropped (decision 8, 2026-12-02) | one-time 1.84 to 1.97 migration; a project migrates with 1.x before it moves, and 2.0 has its own formats |
| Old notes (pre-1.61.0, flat, `Absorbed by`) are still read; `Absorbed by` counts as used by | `crav1-add-to-spec` | `crav1-add-to-spec/references/notes.md` · 1.61.0 | none yet | dropped (decision 8, 2026-12-02) | legacy-format read; a project migrates with 1.x before it moves, and 2.0 starts a new store |
| `notes_index.py migrate-dry-run` and `migrate`: move flat notes into month folders, fill source fields, rewrite links | `crav1-add-to-spec` | `crav1-add-to-spec/scripts/notes_index.py` · 1.61.0 | none yet | dropped (decision 8, 2026-12-02) | one-time move, no longer named by any command since 1.85.0; a project migrates with 1.x before it moves |
| `merge_safe_migrate.py --dry-run`, run, `--check`, `--selftest`: nothing-lost check, `LOST` line leaves a file alone (exit 2), second run says `already merge-safe` | `crav1-add-to-spec` | `crav1-add-to-spec/scripts/merge_safe_migrate.py` · 1.84.0 | none yet | dropped (decision 8, 2026-12-02) | one-time migration; a project migrates with 1.x before it moves |
| Migration also gives every PR note a `## PR record` and moves review-pr follow-ups notes into their PR notes | `crav1-add-to-spec` | `crav1-add-to-spec/references/merge-safe.md` · 1.97.0 | none yet | dropped (decision 8, 2026-12-02) | one-time migration; a project migrates with 1.x before it moves |
| 1.x-to-2.0 move step: bring `docs/notes/` and `docs/sources/` into `sot/` as text copies, events, and pointers to binaries; on the roadmap before cutover | none (new) | owner decision 8, 2026-12-02 | planned: 1.x-to-2.0 move step | not yet (new by decision 8) | separate from the dropped one-time 1.x migrations; uses the decision 5 text copies and the decision 7 events |

### C038: End an add-to-spec run and restamp the walk

Report what was written, name the next step, and restamp a walk when only Match or trace lines changed.

1.x skills: `crav1-add-to-spec`. Status: `not yet`. 7 functions.

| Function | 1.x skill | 1.x source | 2.0 home | Status | Note |
| --- | --- | --- | --- | --- | --- |
| Run ending: `The new information is not tightened yet.` with `/crav1-tighten-spec <slug>`; a changed spec with an open walk gets `The new information reopened the walk.` with `/crav1-tighten-and-plan-ready-to-build <slug>` | `crav1-add-to-spec` | `crav1-add-to-spec/references/stop.md` · 1.195.0 | `v2/crav1_2/ending.py` | not yet | partial: 2.0 endings start `Run next:` but name `/crav1-2-link-to-spec` or `/crav1-add-to-spec`; none names tighten-spec |
| Run ending when nothing changed: `Run next: nothing needed now.`; a `**Conflict:**` written names `/crav1-resolve-open-questions <slug>` | `crav1-add-to-spec` | `crav1-add-to-spec/branches/dump/BRANCH.md` · 1.193.0 | `v2/crav1_2/ending.py` | not yet | partial: 2.0 prints this only for a stopped `this-session` card (test_add_show.py::ThisSession::test_dry_run_and_stop_write_nothing) |
| `ending.py` prints the ending from the shared helper; a checked-out `design/<topic>` branch is a stay card and never offers a switch to the default branch | `crav1-add-to-spec` | `crav1-add-to-spec/scripts/ending.py` · 1.200.0 | none yet | not yet | |
| Walk restamp: when the spec has `walk-progress.md` and the change is only Match, In the code, Trace or Synced at, offer Restamp (Recommended) or Leave the stamps | `crav1-add-to-spec` | `crav1-add-to-spec/references/walk-restamp.md` · 1.148.0 | none yet | not yet | |
| Restamp runs `walk_progress.py restamp-covered --yes`; headless takes Restamp; a reopening change leaves the walk to reopen its steps | `crav1-add-to-spec` | `crav1-add-to-spec/references/walk-restamp.md` · 1.148.0 | none yet | not yet | |
| Stop report: target spec, source folder, note and date, transfer policy written, added and already there, open-question links, impact, research, glossary, picture lines | `crav1-add-to-spec` | `crav1-add-to-spec/references/stop.md` · 1.71.0 | none yet | not yet | |
| After add-to-spec adds a spec line, its ending says plainly whether that line creates work | `crav1-add-to-spec` | `crav1-add-to-spec/scripts/ending.py` · 1.218.0 | none yet | not yet | |

### C039: Walk spec issues one at a time

List sharp issues in the spec, walk them on cards or in a batch, patch only what the pick allows, and say when the spec is tight enough.

1.x skills: `crav1-tighten-spec`. Status: `not yet`. 28 functions.

| Function | 1.x skill | 1.x source | 2.0 home | Status | Note |
| --- | --- | --- | --- | --- | --- |
| Spec is the `@`-mentioned one, else the latest edited under `docs/specs/` (not `_template/`); several candidates ask which slug | `crav1-tighten-spec` | `crav1-tighten-spec/SKILL.md` | `v2/skills/crav1-2-scenarios/SKILL.md` | not yet | partial: 2.0 skills take the slug as a word and never guess |
| Reads `spec.md` and notes `diagrams.md`, `adr/`, `tasks.md`, `export/` | `crav1-tighten-spec` | `crav1-tighten-spec/SKILL.md` | none yet | not yet | |
| Findings from `crav1-review-architecture-agent` or `crav1-spec-reviewer-agent` already in the chat each become their own issue, split if bundled | `crav1-tighten-spec` | `crav1-tighten-spec/SKILL.md` | none yet | not yet | |
| Issue list `I1`, `I2` with one defect, ambiguity or misplaced decision each; sources in order: reviewer, code disagreements, fresh read, gone branch, stale mark | `crav1-tighten-spec` | `crav1-tighten-spec/SKILL.md` | none yet | not yet | |
| Typical issue shapes: acceptance not yes/no, test list or unneeded check kind, missing happy, fail or empty path, mechanism in a requirement, open question cuttable to non-goal, tech gap with no home, diagram or ADR contradicting the spec | `crav1-tighten-spec` | `crav1-tighten-spec/SKILL.md` | `v2/crav1_2/lint.py` | not yet | partial: 2.0 lint checks scenario shape (ids, step order, MUST inside a scenario) and event-log problems, not these 1.x spec shapes |
| Skips nitpicks, merges duplicates, prefers few sharp issues | `crav1-tighten-spec` | `crav1-tighten-spec/SKILL.md` | none yet | not yet | |
| A stale research mark under `## Research findings` may be one issue; the mark and the research note are not changed | `crav1-tighten-spec` | `crav1-tighten-spec/SKILL.md` | none yet | not yet | |
| No issues and the tight-enough list passes: offers only to stop and use Plan Mode, or to run `crav1-spec-reviewer-agent` | `crav1-tighten-spec` | `crav1-tighten-spec/SKILL.md` | none yet | not yet | |
| Index every turn: remaining `I#` titles only, current one marked | `crav1-tighten-spec` | `crav1-tighten-spec/SKILL.md` | none yet | not yet | |
| Current issue card: finding with the quoted line, why it matters, 2 to 4 options each with a plain name, what changes and impact | `crav1-tighten-spec` | `crav1-tighten-spec/SKILL.md` · 1.196.0 | `v2/skills/crav1-2-scenarios/SKILL.md` | not yet | partial: the 2.0 scenarios card names a missing fact and has no recommendation, but covers only check-to-scenario conversion |
| No option letters or catalog ids on the card; evidence in a bullet above; ends with an `On yes:` line | `crav1-tighten-spec` | `crav1-tighten-spec/SKILL.md` · 1.196.0 | `v2/crav1_2/cards.py` | not yet | partial: 2.0 cards share a card builder and a card check (test_link.py::Cards::test_check_6_every_card_and_a_missing_fact) but not this format |
| A "whether" finding with no deciding source is recommended `ask` or `keep`, never a patch that makes the decision; a patch contradicting a source line quotes it and is never recommended; `ask` or `keep` is always listed | `crav1-tighten-spec` | `crav1-tighten-spec/SKILL.md` · 1.195.0 | `v2/skills/crav1-2-link-to-spec/references/cards.md` | not yet | partial: link-to-spec gives a recommendation only when a fact is cited (test_add_show.py::Cards::test_a_recommendation_needs_a_backing_fact) |
| Answer by letter for this issue, or a batch `I1 A, I3 C, I4 D`; an issue already answered with a patch letter skips the menu | `crav1-tighten-spec` | `crav1-tighten-spec/SKILL.md` | none yet | not yet | |
| `suggest` (wording findings only): names the letter it would pick and why, re-offers the same menu with that one first and `(Recommended)`, at most one alternate; never patches | `crav1-tighten-spec` | `crav1-tighten-spec/references/catalog.md` · 1.196.0 | none yet | not yet | |
| No turn-level `apply-notes` and no menu of workflow modes ("apply the whole review", "full pass") | `crav1-tighten-spec` | `crav1-tighten-spec/SKILL.md` | none yet | not yet | |
| After a pick: patch only what that resolution allows, recap Added, Removed, Still open, warn if acceptance is still mushy, advance | `crav1-tighten-spec` | `crav1-tighten-spec/SKILL.md` | none yet | not yet | |
| A patch that makes `diagrams.md`, `adr/` or `export/` contradict the spec is followed by `sync-here` or by that drift as the next issue | `crav1-tighten-spec` | `crav1-tighten-spec/SKILL.md` | none yet | not yet | |
| Batch for 8 or fewer issues: one card after a findings table (Id, Issue, Options, Recommendation); `yes (Recommended)` applies all; unmentioned items keep their recommendation | `crav1-tighten-spec` | `crav1-tighten-spec/SKILL.md` · 1.145.0 | none yet | not yet | |
| Batch card hint names the item, `Type your changes, e.g. Login page (I1) keep`; table printed by `batch_offer.py --title ... --items <file>` | `crav1-tighten-spec` | `crav1-tighten-spec/SKILL.md` · 1.196.0 | none yet | not yet | |
| An issue whose only work is an `Answered:` line, or that repeats an open question, is not walked: `Left for /crav1-resolve-open-questions: I3, I10.` | `crav1-tighten-spec` | `crav1-tighten-spec/SKILL.md` · 1.123.0 | none yet | not yet | |
| More than 8 issues: one count line (issues to fix, open questions, small wording) first, full list not printed | `crav1-tighten-spec` | `crav1-tighten-spec/references/pacing.md` · 1.123.0 | none yet | not yet | |
| Large batch asks each time: next one (Recommended), a small group of at most 4 ids, or stop; the whole list is never offered | `crav1-tighten-spec` | `crav1-tighten-spec/references/pacing.md` · 1.123.0 | none yet | not yet | |
| Notes saved for later on this spec (`later_for` names the slug) are listed once at the start as `Saved for later: <note>` and are input, not issues | `crav1-tighten-spec` | `crav1-tighten-spec/SKILL.md` · 1.195.0 | none yet | not yet | |
| Hard rules: prefer cutting scope, architecture goes to Constraints or ADRs, preserve architecture only when a real codebase exists, never expand v0, no Plan Mode or code | `crav1-tighten-spec` | `crav1-tighten-spec/SKILL.md` | none yet | not yet | |
| Tight-enough checklist: one primary user, v0 versus later explicit, non-goals, happy, fail and empty paths, every acceptance a yes/no check, open questions listed | `crav1-tighten-spec` | `crav1-tighten-spec/references/done.md` | none yet | not yet | |
| Done with open questions left: Run next with reason `Open questions are still listed.` above `/crav1-resolve-open-questions <slug>`; never a `Next:` line | `crav1-tighten-spec` | `crav1-tighten-spec/references/done.md` · 1.196.0 | none yet | not yet | |
| Done with none left: Run next with reason `The spec is tight enough to plan.` above `/crav1-plan-from-spec <slug>`; the spec reviewer is not named | `crav1-tighten-spec` | `crav1-tighten-spec/references/done.md` · 1.196.0 | none yet | not yet | |
| Tighten-spec warns when the spec's pull request notes hold follow-ups not yet in the spec, and names the add-to-spec command | `crav1-tighten-spec` | `crav1-tighten-spec/references/pr-follow-ups.md` · 1.220.0 | none yet | not yet | |

### C040: Check the spec against the committed code

Read the code on the spec's repo and branch, and raise one issue per disagreement or gone branch.

1.x skills: `crav1-tighten-spec`. Status: `not yet`. 14 functions.

| Function | 1.x skill | 1.x source | 2.0 home | Status | Note |
| --- | --- | --- | --- | --- | --- |
| Committed-code read, step 1: a spec with no code behind it (`not in the code`, no `## In the code`) skips the read | `crav1-tighten-spec` | `crav1-tighten-spec/references/code-first.md` | none yet | not yet | |
| Committed-code read, step 2: a partial spec or one naming paths but no readable repo is too thin; stops and names `/crav1-add-to-spec` or `/crav1-existing-to-specs` | `crav1-tighten-spec` | `crav1-tighten-spec/references/code-first.md` | none yet | not yet | |
| Committed-code read, step 3: reads the code on the repo and branch the spec names, not the open checkout | `crav1-tighten-spec` | `crav1-tighten-spec/references/code-first.md` | none yet | not yet | |
| Repo and branch come from the Match repo line, a `Synced at` line or another spec line, never from `docs/system/repos.md` or the open checkout | `crav1-tighten-spec` | `crav1-tighten-spec/references/code-first.md` | none yet | not yet | |
| Another repo is read from the sibling `../<repo>`; a missing checkout asks for the path with options, or a headless run stops with `No checkout found for <repo>. Name its path.` | `crav1-tighten-spec` | `crav1-tighten-spec/references/code-first.md` | none yet | not yet | |
| Several work branches are read without checkout (`git show`, `git diff`) from refs on disk, never fetched; each piece names its branch; an unmerged-only piece is `only on <branch>, not merged`; remote copy age is named | `crav1-tighten-spec` | `crav1-tighten-spec/references/code-first.md` · 1.64.0 | none yet | not yet | |
| A stub (placeholder such as `.gitkeep` on main) is not the code; stop and say so | `crav1-tighten-spec` | `crav1-tighten-spec/references/code-first.md` | none yet | not yet | |
| Spec names no branch: stop and ask which branch has the code, options being the listed branches; main is never assumed | `crav1-tighten-spec` | `crav1-tighten-spec/references/code-first.md` | none yet | not yet | |
| After that answer, a yes/no question in the same batch writes `Branch: <name>` onto the spec (under `## Match` or after the title), in sorted place, never replacing or joining lines; repo-prefixed when the spec spans repos | `crav1-tighten-spec` | `crav1-tighten-spec/references/code-first.md` · 1.86.0 | none yet | not yet | |
| A written branch that split off another listed branch asks "<branch> split off <parent>. Does it merge into <parent>?"; yes writes `(into <parent>)` and `(spec branch)`; headless asks nothing | `crav1-tighten-spec` | `crav1-tighten-spec/references/code-first.md` · 1.68.0 | none yet | not yet | |
| Only committed files count; an uncommitted edit is not the fact | `crav1-tighten-spec` | `crav1-tighten-spec/references/code-first.md` | none yet | not yet | |
| One issue per disagreement between spec and code, quoting both sides; the spec is not rewritten to match the code | `crav1-tighten-spec` | `crav1-tighten-spec/references/code-first.md` | none yet | not yet | |
| Finish the gap, add a verify test and leave it are not offered here; they belong to `/crav1-plan-from-spec` | `crav1-tighten-spec` | `crav1-tighten-spec/SKILL.md` | none yet | not yet | |
| A listed work branch that is gone and not merged is one issue with `mark-dropped`, `to-open-question` and `keep`; a gone but merged branch shows `merged, branch deleted` with no offer; a rewritten branch is only reported | `crav1-tighten-spec` | `crav1-tighten-spec/SKILL.md` · 1.64.0 | none yet | not yet | |

### C041: Fix spec issues from a fixed catalog of patches

Make a line testable, cut from v0, move to a constraint or ADR, add a missing path, keep, ask, or sync a diagram.

1.x skills: `crav1-tighten-spec`. Status: `not yet`. 11 functions.

| Function | 1.x skill | 1.x source | 2.0 home | Status | Note |
| --- | --- | --- | --- | --- | --- |
| `make-testable`: rewrites a SHALL or acceptance into one yes/no check, no extra features, no test list | `crav1-tighten-spec` | `crav1-tighten-spec/references/catalog.md` | `v2/skills/crav1-2-scenarios/SKILL.md` | not yet | partial: scenarios `convert-all` and `pick-some` turn old checks into Given/When/Then, a different target form |
| `cut-from-v0`: moves the capability to non-goals or later and shrinks dependent journeys and acceptance | `crav1-tighten-spec` | `crav1-tighten-spec/references/catalog.md` | none yet | not yet | |
| `to-constraint`: removes the mechanism from requirements and records it under `## Constraints` | `crav1-tighten-spec` | `crav1-tighten-spec/references/catalog.md` | none yet | not yet | |
| `to-adr`: writes or fixes `adr/NNNN`, status `proposed` unless already decided | `crav1-tighten-spec` | `crav1-tighten-spec/references/catalog.md` | none yet | not yet | |
| `to-open-question`: adds or keeps a numbered open question instead of guessing | `crav1-tighten-spec` | `crav1-tighten-spec/references/catalog.md` | `v2/skills/crav1-2-link-to-spec/references/cards.md` | not yet | partial: the silent-gap card has an `open-question` word that writes an open question from a source gap |
| `mark-dropped`: ends the gone branch's `Synced at` line with ` (dropped)` | `crav1-tighten-spec` | `crav1-tighten-spec/references/catalog.md` · 1.64.0 | none yet | not yet | |
| `add-missing-path`: writes the absent happy, fail or empty path with a matching yes/no acceptance line | `crav1-tighten-spec` | `crav1-tighten-spec/references/catalog.md` | none yet | not yet | |
| `keep`: accepts the current text and says the cost; no disk change | `crav1-tighten-spec` | `crav1-tighten-spec/references/catalog.md` | `v2/skills/crav1-2-link-to-spec/references/cards.md` | not yet | partial: the `skip` word leaves a gap as it is (test_link.py::WriteBack::test_skip_leaves_the_question_open_and_a_later_run_does_not_ask_again) |
| `ask`: at most 3 questions about this issue, no edits, the issue is retried next turn | `crav1-tighten-spec` | `crav1-tighten-spec/references/catalog.md` | `v2/skills/crav1-2-link-to-spec/references/cards.md` | not yet | partial: `ask-owner` writes a `Waits on:` line and a `Blocks:` mark instead of asking the user |
| `tick-from-verify`: ticks one acceptance box only when `verify.md` has a passing row on the base branch, quoting task, status and evidence | `crav1-tighten-spec` | `crav1-tighten-spec/references/catalog.md` · 1.195.0 | none yet | not yet | |
| `sync-here`: updates the named diagram, ADR or export to match the spec; may be a second letter on the same issue | `crav1-tighten-spec` | `crav1-tighten-spec/references/catalog.md` | none yet | not yet | |

### C042: Tick acceptance boxes only from passing verify rows

Tick a spec acceptance box only when a verify row proves it, and never from verify itself.

1.x skills: `crav1-tighten-spec`, `crav1-tighten-and-plan-ready-to-build`, `crav1-verify-build-against-spec`. Status: `partial`. 5 functions.

| Function | 1.x skill | 1.x source | 2.0 home | Status | Note |
| --- | --- | --- | --- | --- | --- |
| At the start: `tickable --write` ticks acceptance items a passing verify row proves, with no card for clear evidence | `crav1-tighten-and-plan-ready-to-build` | `crav1-tighten-and-plan-ready-to-build/references/steps.md` · 1.196.0 | none yet | not yet | failing or evidence-less rows go to tighten-spec as issues |
| Clear acceptance ticks need no card: `walk_progress.py tickable --root <spec-folder> --write` ticks items whose verify row passed on the base, with evidence, and prints one `Ticked N acceptance items from verify` line | `crav1-tighten-spec` | `crav1-tighten-spec/SKILL.md` · 1.196.0 | none yet | not yet | |
| `tickable` adds `recheck item N (verify A#)` to the verify note of a later open task that touches the evidence files; only failing or unmatched rows become carded issues | `crav1-tighten-spec` | `crav1-tighten-spec/SKILL.md` · 1.196.0 | none yet | not yet | |
| A spec acceptance box is ticked only through `tick-from-verify`; `/crav1-verify-build-against-spec` only reports it open | `crav1-tighten-spec` | `crav1-tighten-spec/SKILL.md` · 1.195.0 | `v2/crav1_2/verify.py` (`verify tick-acceptance`) | ported (test_verify_fix.py::Acceptance::test_ticks_only_from_a_passing_row_naming_the_item) | 2.0: one word ticks a box, through the path guard, only from a passing verify row; verify record never ticks |
| Never tick an acceptance box in `spec.md`; report it and let `/crav1-tighten-spec` tick through `tick-from-verify` | `crav1-verify-build-against-spec` | `crav1-verify-build-against-spec/references/tick-pending.md` · 1.195.0 | `v2/crav1_2/verify.py` | ported (test_verify.py::Record::test_preview_writes_nothing_then_yes_appends_one_row_and_a_repeat_appends_nothing) | 2.0: verify record and verify show never tick; `verify tick-acceptance` is the one word |

### C043: Walk open questions one card at a time

List open questions, show one card with real options and keep open, and patch nothing until the user picks.

1.x skills: `crav1-resolve-open-questions`. Status: `not yet`. 22 functions.

| Function | 1.x skill | 1.x source | 2.0 home | Status | Note |
| --- | --- | --- | --- | --- | --- |
| Short question list by default; `detailed` shows blocks, why, known so far, who can answer, asked status, sources, suggested answer | `crav1-resolve-open-questions` | `crav1-resolve-open-questions/references/detailed.md` · 1.74.0 | `v2/skills/crav1-2-ready-check/` | not yet | partial: ready check lists blocking questions with who and the SoT answer, but has no per-question detail entry |
| Spec is picked by @-mention, branch, pull request (`pr71`, `#71`), topic words, or the latest edited spec; several specs ask which | `crav1-resolve-open-questions` | `crav1-resolve-open-questions/SKILL.md` · 1.75.0 | `v2/skills/crav1-2-link-to-spec/` | not yet | partial: link-to-spec takes a slug or `note-<id>` only; no branch, PR or topic scope |
| The architecture spec `docs/architecture/spec.md` can be picked; `docs/architecture/designs/` is never read | `crav1-resolve-open-questions` | `crav1-resolve-open-questions/SKILL.md` · 1.181.0 | none yet | not yet | |
| One named question (`Q2`, `orders Q3`, matching words) is walked alone and the run stops after it | `crav1-resolve-open-questions` | `crav1-resolve-open-questions/references/one-question.md` · 1.90.5 | none yet | not yet | |
| Ending after one question lists the still-open titles and `Run next` names `/crav1-resolve-open-questions <slug>` | `crav1-resolve-open-questions` | `crav1-resolve-open-questions/references/one-question.md` · 1.90.5 | none yet | not yet | |
| List includes every open-question bullet (older numbered items too) and unresolved assumptions A1, A2 not already a question | `crav1-resolve-open-questions` | `crav1-resolve-open-questions/SKILL.md` | none yet | not yet | |
| `Q#` numbers are display only, never written; a `Q#: letter` answer is mapped back to the question by its words | `crav1-resolve-open-questions` | `crav1-resolve-open-questions/SKILL.md` · 1.84.0 | `v2/crav1_2/refs.py` | not yet | partial: 2.0 names items by plain name plus code and takes either as input, but for its own items only |
| Empty list says so and points to Plan Mode with `spec.md` attached, not to this skill | `crav1-resolve-open-questions` | `crav1-resolve-open-questions/SKILL.md` | none yet | not yet | |
| Index every turn: remaining `Q#` titles only, current one marked | `crav1-resolve-open-questions` | `crav1-resolve-open-questions/SKILL.md` | none yet | not yet | |
| Current question card: quotes the spec line, says what is undecided, why it is still open, 2 to 4 options each with impact | `crav1-resolve-open-questions` | `crav1-resolve-open-questions/SKILL.md` | `v2/skills/crav1-2-link-to-spec/references/cards.md` | not yet | partial: link-to-spec cards name impact and undo per option but cover new gaps from a source, not a walk of every open question |
| Question with an `Answered:` line quotes that answer and its source and offers it as first option | `crav1-resolve-open-questions` | `crav1-resolve-open-questions/SKILL.md` | `v2/skills/crav1-2-link-to-spec/references/cards.md` | not yet | partial: the Answers card shows SoT answers with `close-all`, `pick-some`, `skip`; it records an `Answered:` line but does not fold the answer into the spec |
| `Asked:` and `Pending:` lines are shown in the `detailed` entry only | `crav1-resolve-open-questions` | `crav1-resolve-open-questions/references/detailed.md` · 1.74.0 | `v2/skills/crav1-2-ready-check/` | not yet | partial: ready check takes who from `owner:`, `Ask:`, `Pending:`, `Asked:` but only for blocking questions |
| Keep open is always offered and is a valid finish; the question is not nagged again | `crav1-resolve-open-questions` | `crav1-resolve-open-questions/SKILL.md` | `v2/tests/test_link.py` | not yet | 2.0 has no resolve walk; link-to-spec `skip` keeps a question open (nearest 2.0 test: `test_link.py::WriteBack::test_skip_leaves_the_question_open_and_a_later_run_does_not_ask_again`); the test covers `skip` on a link-to-spec card, not a resolve walk |
| Always at least two substantive answers besides keep open, unless the only honest choice is keep versus cut | `crav1-resolve-open-questions` | `crav1-resolve-open-questions/SKILL.md` | none yet | not yet | |
| No turn-level "answer all with assumptions"; guessing is `ask` or keep open | `crav1-resolve-open-questions` | `crav1-resolve-open-questions/SKILL.md` | none yet | not yet | |
| Nothing is patched until the user picks a letter or sends a batch of `Q#: letter` answers | `crav1-resolve-open-questions` | `crav1-resolve-open-questions/SKILL.md` | `v2/skills/crav1-2-link-to-spec/SKILL.md` | not yet | partial: link-to-spec writes only after a card answer, but for its own cards |
| Batch answer on one card with a findings table first, `yes (Recommended)` for all, typed changes such as `Q1 A, Q2 keep` | `crav1-resolve-open-questions` | `crav1-resolve-open-questions/SKILL.md` · 1.145.0 | `v2/skills/crav1-2-link-to-spec/references/cards.md` | not yet | partial: 2.0 batch cards take `pick-some 1 3`, not `Q# letter` overrides |
| Recap after each patch: Added, Removed, Still open for that question | `crav1-resolve-open-questions` | `crav1-resolve-open-questions/references/after-choice.md` | none yet | not yet | |
| List done and new gaps appeared: `Run next` names `/crav1-tighten-spec <slug>` | `crav1-resolve-open-questions` | `crav1-resolve-open-questions/references/list-done.md` | none yet | not yet | |
| List done and no new gaps, or empty list: `Run next` names `/crav1-plan-from-spec <slug>` | `crav1-resolve-open-questions` | `crav1-resolve-open-questions/references/list-done.md` | none yet | not yet | |
| Only kept-open items remain: `Run next: nothing needed now.`; export and architecture review are not named | `crav1-resolve-open-questions` | `crav1-resolve-open-questions/references/list-done.md` | none yet | not yet | |
| Refuses to write application code and to start Plan Mode until the user is done | `crav1-resolve-open-questions` | `crav1-resolve-open-questions/SKILL.md` | none yet | not yet | |

### C044: Fold an answer into the right place in the spec

Write a decision into requirements, constraints, an ADR or non-goals, fix what it makes stale, and recap each patch.

1.x skills: `crav1-resolve-open-questions`. Status: `not yet`. 15 functions.

| Function | 1.x skill | 1.x source | 2.0 home | Status | Note |
| --- | --- | --- | --- | --- | --- |
| Answer option folds the decision into a requirement, journey, acceptance, `## Constraints`, non-goals or an ADR and removes the question with its `Asked:`, `Pending:`, `Answered:` lines | `crav1-resolve-open-questions` | `crav1-resolve-open-questions/references/after-choice.md` | none yet | not yet | 2.0 never edits or removes a 1.x spec line |
| When the question had an `Answered:` line, its quote and source stay with the folded decision | `crav1-resolve-open-questions` | `crav1-resolve-open-questions/references/after-choice.md` | `v2/skills/crav1-2-link-to-spec/references/cards.md` | not yet | partial: `close-all` writes one decision per closed question in the SoT log |
| Answer in my words (`answer-custom`) puts the user's prose in the right section, not into Open questions | `crav1-resolve-open-questions` | `crav1-resolve-open-questions/SKILL.md` | none yet | not yet | |
| Cut from v0 (`cut-from-v0`) moves the item to non-goals or later and removes the question | `crav1-resolve-open-questions` | `crav1-resolve-open-questions/SKILL.md` | none yet | not yet | |
| Record as constraint (`to-constraint`) writes the accepted tech or limit under `## Constraints`, not a SHALL about libraries | `crav1-resolve-open-questions` | `crav1-resolve-open-questions/SKILL.md` | none yet | not yet | |
| Decide via ADR (`to-adr`) writes or updates `adr/NNNN` as proposed or accepted and removes the question | `crav1-resolve-open-questions` | `crav1-resolve-open-questions/SKILL.md` | none yet | not yet | |
| Narrow first (`ask`) asks at most 3 multiple-choice questions about this question and edits no file | `crav1-resolve-open-questions` | `crav1-resolve-open-questions/SKILL.md` | none yet | not yet | |
| Sync this artifact (`sync-here`) updates the diagram or ADR an answer invalidates; only with an answer | `crav1-resolve-open-questions` | `crav1-resolve-open-questions/SKILL.md` | none yet | not yet | |
| If an answer makes a named diagram or ADR wrong, the next item is that drift; it is not skipped silently | `crav1-resolve-open-questions` | `crav1-resolve-open-questions/references/after-choice.md` | none yet | not yet | |
| An acceptance line added by an answer is yes/no and names unit, system or browser only when obvious | `crav1-resolve-open-questions` | `crav1-resolve-open-questions/references/after-choice.md` | none yet | not yet | |
| Never removes an `Approved:` line and does not walk `## Approval needed` | `crav1-resolve-open-questions` | `crav1-resolve-open-questions/SKILL.md` · 1.141.0 | `v2/crav1_2/paths.py` | not yet | partial: the 2.0 spec write guard allows only 2.0 lines (test_paths.py::Guard::test_spec_write_allows_only_2_0_lines) but nothing names `Approved:` |
| Stale-state check after Answer or Cut from v0: `stale_state_lines.py` lists notes still saying `Possible answer`, `Waiting for`, `stands until`, `**Conflict:**` and lines with the old value | `crav1-resolve-open-questions` | `crav1-resolve-open-questions/references/after-choice.md` · 1.212.0 | none yet | not yet | |
| One card `Mark N notes superseded and update M lines?` with the diff; yes runs the script with `--yes` and appends `Superseded <date> by <decision>.` | `crav1-resolve-open-questions` | `crav1-resolve-open-questions/references/after-choice.md` · 1.212.0 | none yet | not yet | |
| Stale-state check never changes a blockquote, an `Answered:` line, or an old value only inside quotes | `crav1-resolve-open-questions` | `crav1-resolve-open-questions/references/after-choice.md` · 1.212.0 | none yet | not yet | |
| Stale-state check finds the question by its words or stable id; a bare `Q#` is refused; `--changed <C#>` for a constraint | `crav1-resolve-open-questions` | `crav1-resolve-open-questions/references/after-choice.md` · 1.212.0 | none yet | not yet | |

### C045: Settle conflicting quotes

Write a `**Conflict:**` line instead of overwriting, show both sides, and settle it keeping both sources.

1.x skills: `crav1-resolve-open-questions`, `crav1-add-to-spec`. Status: `not yet`. 7 functions.

| Function | 1.x skill | 1.x source | 2.0 home | Status | Note |
| --- | --- | --- | --- | --- | --- |
| Disagreement is written as `**Conflict:** "<new>" (Full source: <note>) vs the line above`, never an overwrite; Run next names resolve-open-questions | `crav1-add-to-spec` | `crav1-add-to-spec/references/notes.md` · 1.111.0 | `v2/skills/crav1-2-link-to-spec/references/cards.md` | superseded by crav1-2-link-to-spec | link-to-spec offers a conflicting-gap card (`prefer-source`, `keep-spec`, `ask-owner`, `skip`) and writes no `**Conflict:**` line |
| Every `**Conflict:**` line is listed after the questions as `C1`, `C2` with no choice word | `crav1-resolve-open-questions` | `crav1-resolve-open-questions/references/conflicts.md` · 1.111.0 | none yet | not yet | 2.0 does not write or list `**Conflict:**` lines in a spec |
| Conflict question shows the decided line (who, when, source) beside the new quote (who, when, note) | `crav1-resolve-open-questions` | `crav1-resolve-open-questions/references/conflicts.md` · 1.111.0 | `v2/skills/crav1-2-link-to-spec/references/cards.md` | superseded by crav1-2-link-to-spec | conflicting-gap card is shown at link time, not on an existing Conflict line |
| Conflict options: take the new quote, keep the decided line, answer in my words, keep it open; recommendation first with the newer owner source preferred | `crav1-resolve-open-questions` | `crav1-resolve-open-questions/references/conflicts.md` · 1.111.0 | `v2/skills/crav1-2-link-to-spec/references/cards.md` | not yet | partial: `prefer-source`, `keep-spec`, `ask-owner`, `skip` exist; no answer-in-my-words option |
| Settling a conflict keeps the decided line's source and adds the new note as a second source, removes the Conflict line | `crav1-resolve-open-questions` | `crav1-resolve-open-questions/references/conflicts.md` · 1.111.0 | none yet | not yet | |
| Settling a conflict adds a trace to the note named in `Full source:` and rebuilds the notes index | `crav1-resolve-open-questions` | `crav1-resolve-open-questions/references/conflicts.md` · 1.111.0 | none yet | not yet | 2.0 has no docs/notes index; notes live under `sot/` |
| Headless or bot run lists the conflicts and settles none | `crav1-resolve-open-questions` | `crav1-resolve-open-questions/references/conflicts.md` · 1.111.0 | none yet | not yet | |

### C046: Record a person's yes on an approval item

Create approval items that hold tasks, record `Approved:` lines with source and quote after a yes, and clear them on a material change.

1.x skills: `crav1-record-approval`, `crav1-tasks-ready-to-build`, `crav1-build-tasks`, `crav1-plan-from-spec`, `crav1-add-to-spec`, `crav1-docs`. Status: `partial`. 38 functions.

| Function | 1.x skill | 1.x source | 2.0 home | Status | Note |
| --- | --- | --- | --- | --- | --- |
| A yes for an `## Approval needed` item is not `Answered:`; name `/crav1-record-approval`, never write `Approved:` | `crav1-add-to-spec` | `crav1-add-to-spec/references/fact.md` | none yet | not yet | |
| `needs_yes` is waiting, not blocked: offer the Approval needed item card `write the item` or `leave it` | `crav1-build-tasks` | `crav1-build-tasks/references/approval-needed.md` · 1.129.0 | none yet | not yet | |
| Approval item written with `approval_needed.py add-item`; headless writes it; `Approved:` is never written here | `crav1-build-tasks` | `crav1-build-tasks/references/approval-needed.md` · 1.141.0 | none yet | not yet | |
| After `needs_yes`, Waiting names the person's yes; Run next is the draft request or `/crav1-record-approval` | `crav1-build-tasks` | `crav1-build-tasks/references/approval-needed.md` · 1.157.0 | none yet | not yet | |
| `## Approval needed` items with `Person:`, `Holds:`, `Approved:`, `Cleared:` hold tasks | `crav1-docs` | `crav1-docs/concepts/data-layout.md` | `v2/crav1_2/slice_read.py` | ported (test_ready_check.py::Parity::test_waiting_on_an_approval) | read side only; 2.0 does not record an approval |
| A constraint where a named person gives a yes before something becomes an `## Approval needed` item with `Person:` and `Holds:` listing the tasks that do that work | `crav1-plan-from-spec` | `crav1-plan-from-spec/references/write.md` · 1.141.0 | `v2/crav1_2/slice_read.py` | not yet | partial: the ready check reads `Holds:` and `Approved:` (test_ready_check.py::Parity::test_waiting_on_an_approval) but writes no item |
| `approval_needed.py` `gates` suggests the `holds` list; no second item for the same person and what; no match asks once which tasks; never `Approved:` | `crav1-plan-from-spec` | `crav1-plan-from-spec/references/write.md` · 1.141.0 | none yet | not yet | |
| Take the person, the source (link, `mail`, or `meeting`) with its date, and the quote; ask for a missing value instead of guessing | `crav1-record-approval` | `crav1-record-approval/SKILL.md` · 1.141.0 | none yet | not yet | a headless run with a value missing stops and names it |
| Find the spec with `resolve_spec.py` when no folder was given; several matches are listed and the run stops | `crav1-record-approval` | `crav1-record-approval/SKILL.md` · 1.141.0 | none yet | not yet | |
| `show`: print the `Approved:` line, the matching constraint, and the tasks it unblocks; writes nothing | `crav1-record-approval` | `crav1-record-approval/scripts/approval_needed.py` · 1.141.0 | none yet | not yet | |
| Choice word `accept` (Recommended): write the line, only after the line was shown in this run | `crav1-record-approval` | `crav1-record-approval/SKILL.md` · 1.141.0 | none yet | not yet | an earlier chat yes, or the word `yes` inside the quote, is not `accept` |
| Choice word `stop`: write nothing | `crav1-record-approval` | `crav1-record-approval/SKILL.md` · 1.141.0 | none yet | not yet | |
| A headless run without `accept` stops with `Missing choice. Use: accept.` and writes nothing | `crav1-record-approval` | `crav1-record-approval/SKILL.md` · 1.141.0 | none yet | not yet | |
| The line shape: `Approved: <person>, <source date>, <source>, "<quote>" (accepted by <recorder> <date>)`, with both dates kept | `crav1-record-approval` | `crav1-record-approval/references/line.md` · 1.141.0 | none yet | not yet | 2.0 reads this line (slice_read, todos) but never writes it |
| Refuse a source date or accepted date that is not `YYYY-MM-DD`, and a quote that holds a double quote | `crav1-record-approval` | `crav1-record-approval/scripts/approval_needed.py` · 1.141.0 | none yet | not yet | |
| Show the constraint from `## Constraints` that names this person next to the quote; with none, say so and still ask | `crav1-record-approval` | `crav1-record-approval/references/line.md` · 1.141.0 | none yet | not yet | the quote does not satisfy the constraint until `accept` |
| Check the quote for personal data and secrets before the write; a secret is removed and is never a choice | `crav1-record-approval` | `crav1-record-approval/SKILL.md` · 1.141.0 | none yet | not yet | rule lives in `crav1-add-to-spec` `references/sources.md` |
| No item, or two items, matches: stop and list them; never invent an item | `crav1-record-approval` | `crav1-record-approval/SKILL.md` · 1.141.0 | none yet | not yet | `show` exits 2 with `item` or `ambiguous` |
| `--item "UI screen <name> (S<n>)"` picks one item when the person has several | `crav1-record-approval` | `crav1-record-approval/SKILL.md` · 1.211.0 | none yet | not yet | |
| `write --yes`: append the `Approved:` line under the item; keep the item, `Person:`, `Holds:`, `Asked:`, `Pending:`, and the constraint | `crav1-record-approval` | `crav1-record-approval/scripts/approval_needed.py` · 1.141.0 | none yet | not yet | without `--yes` it writes nothing |
| The same line already under the item is left as it is (`already`) | `crav1-record-approval` | `crav1-record-approval/references/line.md` · 1.141.0 | none yet | not yet | |
| The write keeps the file's line endings | `crav1-record-approval` | `crav1-record-approval/scripts/approval_needed.py` · 1.141.0 | none yet | not yet | |
| A `Cleared: <date>, material change: <why>` mark voids the `Approved:` lines above it, and the new line goes below it even when its words match | `crav1-record-approval` | `crav1-record-approval/references/line.md` · 1.211.0 | `v2/crav1_2/slice_read.py` | not yet | partial: 2.0 ready check reads `Cleared:` as voiding earlier lines (no test); it never writes the new line |
| A matching `Approved:` line (same person) clears the item's hold on the next ready check | `crav1-record-approval` | `crav1-record-approval/references/line.md` · 1.141.0 | `v2/crav1_2/slice_read.py` | not yet | 2.0 writes no `Approved:` line; the read is ported under crav1-tasks-ready-to-build (nearest 2.0 test: `test_ready_check.py::Parity::test_waiting_on_an_approval`); covers reading the line, not writing it |
| `add-item --person --what --holds T#,T# --yes`: create an Approval needed item (used by plan and UI sign-off, not by the user) | `crav1-record-approval` | `crav1-record-approval/scripts/approval_needed.py` | none yet | not yet | |
| `approval_needed.py <spec> [tasks.md]` prints items, holds, constraints, and gates as JSON | `crav1-record-approval` | `crav1-record-approval/scripts/approval_needed.py` · 1.141.0 | none yet | not yet | engine reads the same marks but has no command |
| Edits no `plan.md`, `tasks.md`, `verify.md`, or `docs/system/`; sends, applies, ticks, and commits nothing | `crav1-record-approval` | `crav1-record-approval/SKILL.md` · 1.141.0 | none yet | not yet | |
| A live `apply` still needs the user's own yes in that build run; the task stays unticked until then | `crav1-record-approval` | `crav1-record-approval/SKILL.md` · 1.142.0 | none yet | not yet | |
| Ending: the line, who it is for, the tasks it unblocks, Run next `/crav1-build-tasks <T#>` with the reason "that approval is on record and the task can start" | `crav1-record-approval` | `crav1-record-approval/SKILL.md` · 1.141.0 | none yet | not yet | |
| Ending for a UI screen item: Run next `/crav1-plan-from-spec <slug>` with the reason "that screen is signed off and the plan can cover it" | `crav1-record-approval` | `crav1-record-approval/SKILL.md` · 1.211.0 | none yet | not yet | |
| `Uncommitted:` line after the spec changed, pointing to `/crav1-finalize-commit` | `crav1-record-approval` | `crav1-docs/from-record-approval.md` · 1.141.0 | none yet | not yet | |
| Approval needed item: tasks on `Holds:` are Waiting on the `Person:` (`Nobody is named to give it yet.` with none), other tasks still start | `crav1-tasks-ready-to-build` | `crav1-tasks-ready-to-build/references/approval-holds.md` · 1.141.0 | `v2/crav1_2/slice_read.py` | ported (test_ready_check.py::Parity::test_waiting_on_an_approval) | |
| A matching `Approved:` line (same person) clears the hold; the item and line stay | `crav1-tasks-ready-to-build` | `crav1-tasks-ready-to-build/references/approval-holds.md` · 1.141.0 | `v2/crav1_2/slice_read.py` | ported (test_ready_check.py::Parity::test_waiting_on_an_approval) | |
| No `Holds:` line: hold the `T#` ids named in the item text that exist in `tasks.md` | `crav1-tasks-ready-to-build` | `crav1-tasks-ready-to-build/references/approval-holds.md` · 1.141.0 | `v2/crav1_2/slice_read.py` | ported (test_ready_check.py::Parity::test_waiting_on_an_approval) | |
| `Holds: none`, and a `Holds:` that is neither tasks nor none, hold nothing | `crav1-tasks-ready-to-build` | `crav1-tasks-ready-to-build/references/approval-holds.md` · 1.141.0 | `v2/crav1_2/slice_read.py` | folded into crav1-2-ready-check | no test proves it |
| A `Cleared:` mark on an item voids the `Approved:` lines above it | `crav1-tasks-ready-to-build` | `crav1-record-approval/references/line.md` · 1.211.0 | `v2/crav1_2/slice_read.py` | folded into crav1-2-ready-check | no test proves it |
| Approval gates: a test-only, docs-only or chore-only change is an implied approval, said as `Approval implied: <kind> change (T<n>)` | `crav1-record-approval` | `crav1-docs/reference/gate-skip.md` · 1.219.0 | none yet | not yet | `gate_skip.py`; merge, verify, ready check and build walk |
| Any other gated change gets one card, **Wait for the approval** or **Skip it, with a reason**; the reason is recorded in the spec Trace and on the merge line, and a recorded skip releases the hold on its tasks; never a silent skip | `crav1-record-approval` | `crav1-record-approval/scripts/gate_skip.py` · 1.219.0 | none yet | not yet | |

### C047: Apply a filled-in playbook report back to the specs

Read answers and changes from a filled report, sort new, settled and conflicting, confirm once, keep a copy under `docs/playbooks/`, also as the spec walk's first step.

1.x skills: `crav1-resolve-open-questions`, `crav1-tighten-and-plan-ready-to-build`. Status: `carried`. 29 functions.

| Function | 1.x skill | 1.x source | 2.0 home | Status | Note |
| --- | --- | --- | --- | --- | --- |
| `apply <file>` reads back a filled-in playbook report and writes its answers after one confirm | `crav1-resolve-open-questions` | `crav1-resolve-open-questions/references/apply.md` · 1.110.0 | none yet | carried | playbook reports come from `/crav1-what-do-we-know-about-this`, which has no 2.0 home either |
| `apply` reads the report date and kit version from the `Report:` line; no date means every item may be stale | `crav1-resolve-open-questions` | `crav1-resolve-open-questions/references/apply.md` · 1.110.0 | none yet | carried |  |
| `apply` reads item blocks (`**N<n>:**`, `**C<n>:**`, `**K<n>:**` with an `Answer:` or `Change:` line under each) | `crav1-resolve-open-questions` | `crav1-resolve-open-questions/references/apply.md` · 1.115.1 | none yet | carried |  |
| `apply` also reads the older table layout with separate `N<n> Answer:`, `C<n> Answer:`, `K<n> Change:` lines | `crav1-resolve-open-questions` | `crav1-resolve-open-questions/references/apply.md` · 1.110.0 | none yet | carried |  |
| In a filled playbook `yes`, `ok`, `accept` mean the recommended answer; empty means leave open; an empty K change keeps the decision | `crav1-resolve-open-questions` | `crav1-resolve-open-questions/references/apply.md` · 1.110.0 | none yet | carried |  |
| `apply` names spec, plan and task changes since the report date (`git log --since`) before the items | `crav1-resolve-open-questions` | `crav1-resolve-open-questions/references/apply.md` · 1.110.0 | none yet | carried |  |
| `apply` sorts each filled item as new, already settled the same way, or conflicting, in one findings table | `crav1-resolve-open-questions` | `crav1-resolve-open-questions/references/apply.md` · 1.110.0 | none yet | carried |  |
| `apply` conflict: file's answer and spec's answer side by side with who and when; options keep spec, take file, keep open | `crav1-resolve-open-questions` | `crav1-resolve-open-questions/references/apply.md` · 1.110.0 | none yet | carried |  |
| `apply` writes nothing until one confirm card; `yes (Recommended)` or typed changes such as `only 1 and 3` or `skip K2`; no Edits option | `crav1-resolve-open-questions` | `crav1-resolve-open-questions/references/apply.md` · 1.110.0 | none yet | carried |  |
| After the confirm: N answers patch the question, C answers settle the Conflict line, K changes open `crav1-add-to-spec` `references/fact.md` without starting add-to-spec | `crav1-resolve-open-questions` | `crav1-resolve-open-questions/references/apply.md` · 1.134.0 | none yet | carried |  |
| `apply` never edits the filled file's `Answer:` or `Change:` lines | `crav1-resolve-open-questions` | `crav1-resolve-open-questions/references/apply.md` · 1.110.0 | none yet | carried |  |
| `apply` end report: what changed per spec, skipped and why, still open, the `docs/playbooks/` path; suggests rerunning the playbook report | `crav1-resolve-open-questions` | `crav1-resolve-open-questions/references/apply.md` · 1.110.0 | none yet | carried |  |
| `playbook_store.py prepare` says `draft` when no filled `Answer:` or `Change:` line sits outside a code fence; a draft is not copied | `crav1-resolve-open-questions` | `crav1-resolve-open-questions/scripts/playbook_store.py` · 1.120.0 | none yet | carried |  |
| `playbook_store.py name --subject` proposes a kebab-case file name from the report subject, shown once before the first copy; the user may change it | `crav1-resolve-open-questions` | `crav1-resolve-open-questions/scripts/playbook_store.py` · 1.120.0 | none yet | carried |  |
| Same playbook on a later apply: a `Docs path:` line wins, else the one title-subject match; two matches stop and list them | `crav1-resolve-open-questions` | `crav1-resolve-open-questions/scripts/playbook_store.py` · 1.120.0 | none yet | carried |  |
| `ask-overwrite`: committed copy edited in the repo since the last apply (`Applied as:` hash mismatch) shows a diff and needs `--overwrite` after a yes | `crav1-resolve-open-questions` | `crav1-resolve-open-questions/scripts/playbook_store.py` · 1.120.0 | none yet | carried |  |
| `playbook_store.py write --yes` copies the file to `docs/playbooks/<topic>.md`, stamps `Docs path:` and `Applied as:`; without `--yes` it writes nothing and exits 2 | `crav1-resolve-open-questions` | `crav1-resolve-open-questions/scripts/playbook_store.py` · 1.120.0 | none yet | carried |  |
| `write --spec` adds one `Playbook: docs/playbooks/<topic>.md` line after the title of each spec the apply changed, replacing an older one | `crav1-resolve-open-questions` | `crav1-resolve-open-questions/scripts/playbook_store.py` · 1.120.0 | none yet | carried |  |
| Read-back of `Answer:` and `Change:` works on the committed `docs/playbooks/` copy as on the outside file; the copy is not a git commit | `crav1-resolve-open-questions` | `crav1-resolve-open-questions/references/apply.md` · 1.120.0 | none yet | carried |  |
| Step 1 card, already applied: `Keep it as it is` (`skip`) or `Apply it again` (`reapply`), asked even when the file is unchanged | `crav1-tighten-and-plan-ready-to-build` | `crav1-tighten-and-plan-ready-to-build/references/playbook.md` · 1.164.0 | none yet | carried |  |
| Step 1 card, already skipped: `Skip it again` (`skip`) or `Apply it` (`apply`) | `crav1-tighten-and-plan-ready-to-build` | `crav1-tighten-and-plan-ready-to-build/references/playbook.md` · 1.164.0 | none yet | carried |  |
| Step 1, playbook not recorded, changed, or a different file: show the changes and apply only on yes | `crav1-tighten-and-plan-ready-to-build` | `crav1-tighten-and-plan-ready-to-build/references/playbook.md` · 1.119.0 | none yet | carried |  |
| Apply goes through resolve-open-questions `apply` (new, settled, conflicting) and add-to-spec fact rules; one yes writes | `crav1-tighten-and-plan-ready-to-build` | `crav1-tighten-and-plan-ready-to-build/references/playbook.md` · 1.119.0 | none yet | carried |  |
| Apply copies the playbook to `docs/playbooks/<topic>.md`, shows the kebab-case name once, shows a diff before overwrite | `crav1-tighten-and-plan-ready-to-build` | `crav1-tighten-and-plan-ready-to-build/references/playbook.md` · 1.120.0 | none yet | carried |  |
| When every filled playbook item is already settled, say it was already applied even with no progress line | `crav1-tighten-and-plan-ready-to-build` | `crav1-tighten-and-plan-ready-to-build/references/playbook.md` · 1.164.0 | none yet | carried |  |
| `skip` records `Result: skipped` only when the earlier result was not an apply; `reapply` writes only on yes | `crav1-tighten-and-plan-ready-to-build` | `crav1-tighten-and-plan-ready-to-build/references/playbook.md` · 1.164.0 | none yet | carried |  |
| A missing playbook file stops step 1; answers are never invented | `crav1-tighten-and-plan-ready-to-build` | `crav1-tighten-and-plan-ready-to-build/references/playbook.md` · 1.119.0 | none yet | carried |  |
| `playbook-status --root --playbook`: did this walk already apply that file | `crav1-tighten-and-plan-ready-to-build` | `crav1-tighten-and-plan-ready-to-build/references/playbook.md` · 1.146.0 | none yet | carried |  |
| No step runs before the playbook choice, including a read-only ready check | `crav1-tighten-and-plan-ready-to-build` | `crav1-tighten-and-plan-ready-to-build/references/playbook.md` · 1.164.0 | none yet | carried |  |

### C048: Keep the system picture current

Add new parts and connections to the short description, diagram and connections list without rewriting, and offer a refresh when something changed.

1.x skills: `crav1-refresh-system-notes`, `crav1-add-to-spec`, `crav1-build-features`, `crav1-fix-bug`, `crav1-fix-build-gaps`, `crav1-read-environment`. Status: `partial`. 21 functions, 1 of them new by decision 9.

| Function | 1.x skill | 1.x source | 2.0 home | Status | Note |
| --- | --- | --- | --- | --- | --- |
| Picture offer once at the end of a read-environment or suggest-tests handoff: "Run `/crav1-refresh-system-notes`?" yes or no, never run | `crav1-add-to-spec` | `crav1-add-to-spec/references/handoffs-picture.md` | none yet | not yet | |
| Picture offer once per board when a slug is `done` or a slice is retired: `Run /crav1-refresh-system-notes?` yes or no | `crav1-build-features` | `crav1-build-features/references/picture-offer.md` | none yet | not yet | |
| Picture offer: when the bug changes which part talks to which, asks once `The system picture may now be out of date. Run /crav1-refresh-system-notes?` (yes or no) and does not run it; no connection change, no question | `crav1-fix-bug` | `crav1-fix-bug/SKILL.md` | none yet | not yet | |
| Picture offer after a live fix that changes how parts connect: `Run /crav1-refresh-system-notes?` yes or no | `crav1-fix-build-gaps` | `crav1-fix-build-gaps/branches/live-gaps/BRANCH.md` | none yet | not yet | a port, timeout, or check change does not ask |
| Picture offer after one or more marks lines are added: `The system picture may now be out of date. Run /crav1-refresh-system-notes?` | `crav1-read-environment` | `crav1-read-environment/references/sections.md` · 1.26.0 | none yet | not yet | |
| Add what is new to the three picture places and rewrite nothing already there | `crav1-refresh-system-notes` | `crav1-refresh-system-notes/SKILL.md` · 1.8.0 | `v2/crav1_2/system_notes.py` | not yet | decision 9 keeps the picture; partial: `add-to-sot system-picture` writes `sot/system/picture.md` (components, links, an optional mermaid diagram) and keeps a hand-written `## Confirmed` section (test_system_notes.py::SystemNotes::test_confirmed_section_kept), but it replaces the rest of the page instead of adding only what is new |
| Run alone: the source is each `docs/specs/<slug>/spec.md`, skipping `_template` and sentences marked inferred | `crav1-refresh-system-notes` | `crav1-refresh-system-notes/SKILL.md` · 1.8.0 | none yet | not yet | |
| Run alone with no spec folders: say so, write nothing, do not invent a picture from the repo | `crav1-refresh-system-notes` | `crav1-refresh-system-notes/SKILL.md` · 1.8.0 | none yet | not yet | |
| Run from a caller (spark, ideas, intake, match, match-dump, add-to-spec): only what that pass added is new; no interview, no scan of other specs | `crav1-refresh-system-notes` | `crav1-refresh-system-notes/references/picture.md` · 1.8.0 | none yet | not yet | |
| `docs/system/` missing: stop and name one command by what the user brought (five-way list), or name all five; never seed the folder | `crav1-refresh-system-notes` | `crav1-refresh-system-notes/SKILL.md` · 1.8.0 | none yet | not yet | a caller that does not seed does nothing |
| A part or connection the source does not state is not new; never infer from code; a "does not" line counts as a connection | `crav1-refresh-system-notes` | `crav1-refresh-system-notes/references/picture.md` · 1.8.0 | none yet | not yet | |
| Short description: replace the template sentence; otherwise keep every sentence and add one sentence per new part at the end | `crav1-refresh-system-notes` | `crav1-refresh-system-notes/references/picture.md` · 1.8.0 | none yet | not yet | |
| Diagram: replace the sample fence with stated parts, else append new nodes and edges; never rename or redraw; one fence only | `crav1-refresh-system-notes` | `crav1-refresh-system-notes/references/picture.md` · 1.8.0 | none yet | not yet | |
| Write a missing `diagrams.md` from the asset when `docs/system/` exists | `crav1-refresh-system-notes` | `crav1-refresh-system-notes/references/picture.md` · 1.8.0 | none yet | not yet | |
| `## How the parts connect`: add the heading and intro line when missing, then one bullet per new connection, never edit an old bullet | `crav1-refresh-system-notes` | `crav1-refresh-system-notes/references/picture.md` · 1.8.0 | none yet | not yet | |
| Nothing new: write nothing and say the picture is current | `crav1-refresh-system-notes` | `crav1-refresh-system-notes/references/picture.md` · 1.8.0 | none yet | not yet | |
| Never writes glossary rows, a feature-index row, spec, plan, tasks, `repos.md` content, ADRs, or code | `crav1-refresh-system-notes` | `crav1-refresh-system-notes/SKILL.md` · 1.8.0 | none yet | not yet | |
| Handoff from read-environment: add lines marked `Seen in <host> <environment>.`, keep `shared with prod` and `prod only` labels, add a connection only if the section says it is shown; nothing when `docs/system/` is missing | `crav1-refresh-system-notes` | `crav1-refresh-system-notes/references/handoff-read-environment.md` | none yet | not yet | |
| Report: what was added (file and line), the `Synced at` line written or none, the research summary, `Run next: nothing needed now.`, Uncommitted line | `crav1-refresh-system-notes` | `crav1-refresh-system-notes/SKILL.md` · 1.122.0 | none yet | not yet | |
| Never commits, plans, or runs explain, plan-from-spec, spark, or finalize-commit; never clears a research mark except through the research note path | `crav1-refresh-system-notes` | `crav1-refresh-system-notes/SKILL.md` · 1.8.0 | none yet | not yet | |
| `v2/crav1_2/paths.py` lets the 2.0 skills that own `docs/system/` files (picture, landscape, repos, glossary) write there; every other writer is still refused | none (new) | owner decision 9, 2026-12-02 | `v2/crav1_2/system_notes.py` | ported (test_system_notes.py::SystemNotes::test_refuses_docs_system_and_root_sot) | serves C048, C014, C017, C019, C139 and C010; the system notes live under `sot/system/`, and `write_system_page` is their one writer (the picture, `repos.md`, go-ahead pages); it writes only there (::SystemNotes::test_writes_only_under_sot_system) and refuses `docs/system/`, a root SoT and every other path |

### C049: Suggest missing tests for one piece of code

Read one area and its tests, suggest one check per real way to break it, and keep, leave or dismiss each into the spec.

1.x skills: `crav1-suggest-tests-for-code`. Status: `carried`. 22 functions.

| Function | 1.x skill | 1.x source | 2.0 home | Status | Note |
| --- | --- | --- | --- | --- | --- |
| Pointer is one repo or one area (folder, file, module, page); everything after the command and every `@` is the pointer | `crav1-suggest-tests-for-code` | `crav1-suggest-tests-for-code/SKILL.md` · 1.17.0 | none yet | carried | 2.0 has no test-suggestion skill |
| Whole system, several repos, or `docs/system/` as code stops with no list and nothing invented | `crav1-suggest-tests-for-code` | `crav1-suggest-tests-for-code/SKILL.md` · 1.17.0 | none yet | carried |  |
| Several named areas ask with options only, one per area already named; no whole-system option | `crav1-suggest-tests-for-code` | `crav1-suggest-tests-for-code/SKILL.md` · 1.17.0 | none yet | carried |  |
| No code pointed at stops and asks for one repo or area; does not scan the repo to pick one | `crav1-suggest-tests-for-code` | `crav1-suggest-tests-for-code/SKILL.md` · 1.17.0 | none yet | carried |  |
| Spec choice: the named spec, the only spec, or options only (`docs/specs/<slug>/` with title) when several; skips `_template` | `crav1-suggest-tests-for-code` | `crav1-suggest-tests-for-code/SKILL.md` · 1.17.0 | none yet | carried |  |
| No existing spec stops, names the fitting starter without running it, writes nothing; never creates a slug or folder | `crav1-suggest-tests-for-code` | `crav1-suggest-tests-for-code/SKILL.md` · 1.17.0 | none yet | carried |  |
| Reads only the pointed code, its existing tests, and that spec | `crav1-suggest-tests-for-code` | `crav1-suggest-tests-for-code/SKILL.md` · 1.17.0 | none yet | carried |  |
| Skips breaks already covered by tests, checks already on the spec as acceptance, and lines under `## Dismissed test suggestions` | `crav1-suggest-tests-for-code` | `crav1-suggest-tests-for-code/SKILL.md` · 1.17.0 | none yet | carried | partial parallel: `crav1-2-ready-check` lists spec scenarios whose test is empty, but never reads code or tests and does not suggest anything |
| Kind follows the code: a function gets `unit` checks (one per real way to break), a page `browser`, a boundary `integration` | `crav1-suggest-tests-for-code` | `crav1-suggest-tests-for-code/SKILL.md` · 1.17.0 | none yet | carried | No contract, load, speed, accessibility, golden, property, smoke, chaos or fuzz kinds |
| One kind per thing: never a unit, browser and integration check on the same function | `crav1-suggest-tests-for-code` | `crav1-suggest-tests-for-code/SKILL.md` · 1.17.0 | none yet | carried |  |
| When nothing can break uncovered, says so and invents no suggestion | `crav1-suggest-tests-for-code` | `crav1-suggest-tests-for-code/SKILL.md` · 1.17.0 | none yet | carried |  |
| Suggestion list `C1`, `C2` (continuing the chat's highest `C#`) with kind, what can break, check, where; all shown before the first question | `crav1-suggest-tests-for-code` | `crav1-suggest-tests-for-code/SKILL.md` · 1.17.0 | none yet | carried |  |
| Every later turn repeats the full list with `kept`, `left` or `dismissed` marks; nothing dropped to keep it short | `crav1-suggest-tests-for-code` | `crav1-suggest-tests-for-code/SKILL.md` · 1.17.0 | none yet | carried |  |
| One batch question call: one question per suggestion, each with `Keep`, `Leave`, `Dismiss`, and a single yes takes each recommendation | `crav1-suggest-tests-for-code` | `crav1-suggest-tests-for-code/SKILL.md` · 1.70.0 | none yet | carried |  |
| Findings table printed in the same reply right before the batch card; card names each item and recommendation; never `table above` without it | `crav1-suggest-tests-for-code` | `crav1-suggest-tests-for-code/SKILL.md` · 1.145.0 | none yet | carried |  |
| Batch words like `C1 keep, C2 leave` apply only to named suggestions in order; silence is not dismiss | `crav1-suggest-tests-for-code` | `crav1-suggest-tests-for-code/SKILL.md` · 1.70.0 | none yet | carried |  |
| `Keep` opens the add-to-spec suggest-tests handoff, which adds one `**New:**` acceptance checkbox quoting the suggestion; does not start `/crav1-add-to-spec` | `crav1-suggest-tests-for-code` | `crav1-add-to-spec/references/handoffs-suggest-tests.md` · 1.71.0 | none yet | carried | partial parallel: 2.0 scenarios are the new acceptance format, but nothing writes a kept test suggestion into a spec |
| `Leave` writes nothing; suggestion stays listed and is offered again by a later run | `crav1-suggest-tests-for-code` | `crav1-suggest-tests-for-code/SKILL.md` · 1.17.0 | none yet | carried |  |
| `Dismiss` writes `Dismissed test suggestion.` plus the quote under `## Dismissed test suggestions`; not acceptance; never planned; not offered again | `crav1-suggest-tests-for-code` | `crav1-add-to-spec/references/handoffs-suggest-tests.md` · 1.17.0 | none yet | carried |  |
| After each answer recaps that one suggestion and asks the next; after the last, repeats the full list with marks | `crav1-suggest-tests-for-code` | `crav1-suggest-tests-for-code/SKILL.md` · 1.17.0 | none yet | carried |  |
| Does not write tests, change code, edit `plan.md`, `tasks.md`, `verify.md`, commit, push or open a PR; Plan later turns a kept line into a task | `crav1-suggest-tests-for-code` | `crav1-suggest-tests-for-code/SKILL.md` · 1.17.0 | none yet | carried |  |
| Ending: kept but not yet in the spec names `/crav1-add-to-spec` alone with its reason; nothing kept is `Run next: nothing needed now.`; no mention of plan; Uncommitted line | `crav1-suggest-tests-for-code` | `crav1-suggest-tests-for-code/SKILL.md` · 1.122.0 | none yet | carried |  |

### C050: Export a spec to EARS, BDD, OpenSpec, YAML, JSON or BMAD

Write only the requested formats under `export/`, add nothing that is not in the spec, and keep ids stable.

1.x skills: `crav1-export-spec`, `crav1-ideas-to-spec`, `crav1-bundle-to-specs`. Status: `carried`. 24 functions.

| Function | 1.x skill | 1.x source | 2.0 home | Status | Note |
| --- | --- | --- | --- | --- | --- |
| Asks output formats unless named in intake; `EARS` is the default; never every format | `crav1-bundle-to-specs` | `crav1-bundle-to-specs/SKILL.md` | planned: 2.0 export, on request | carried | decision 10: exports are written only on request |
| Find the spec: the user's @-mention, else the most recently edited spec, skipping `_template` | `crav1-export-spec` | `crav1-export-spec/SKILL.md` · 1.0.0 | planned: 2.0 export, on request | carried | decision 10 |
| Ask which format when none was named | `crav1-export-spec` | `crav1-export-spec/SKILL.md` · 1.0.0 | planned: 2.0 export, on request | carried | decision 10: EARS, OpenSpec, YAML, JSON or BMAD |
| EARS export to `export/ears.md`: SHALL lines with WHEN, IF, WHERE, WHILE triggers, a happy and a failure scenario for each | `crav1-export-spec` | `crav1-ideas-to-spec/references/formats.md` · 1.0.0 | planned: 2.0 export, on request | carried | decision 10 |
| BDD export to `export/bdd.md`: Feature and Scenario with Given, When, Then; every acceptance checkbox mapped to a scenario | `crav1-export-spec` | `crav1-ideas-to-spec/references/formats.md` · 1.0.0 | `v2/skills/crav1-2-scenarios/SKILL.md` | dropped (decision 10, 2026-12-02) | 2.0 writes Given/When/Then scenarios with stable ids inside `spec.md` itself (`convert-all` card), so a separate `export/bdd.md` repeats them |
| OpenSpec export under `export/openspec/`: ADDED, MODIFIED, REMOVED, RENAMED for a brownfield delta, MODIFIED as a full block | `crav1-export-spec` | `crav1-ideas-to-spec/references/formats.md` · 1.0.0 | planned: 2.0 export, on request | carried | decision 10 |
| YAML export to `export/spec.yaml`: id, title, actors, goals, constraints, journeys, requirements with EARS text and scenarios, adrs, open_questions | `crav1-export-spec` | `crav1-ideas-to-spec/references/formats.md` · 1.0.0 | planned: 2.0 export, on request | carried | decision 10 |
| JSON export to `export/spec.json`: the YAML keys as a pretty-printed object | `crav1-export-spec` | `crav1-ideas-to-spec/references/formats.md` · 1.0.0 | planned: 2.0 export, on request | carried | decision 10 |
| BMAD export (Behavior, Model, API, Data) | `crav1-export-spec` | `crav1-ideas-to-spec/references/formats.md` · 1.0.0 | planned: 2.0 export, on request | carried | decision 10 |
| Write only the requested formats, only under `docs/specs/<slug>/export/` | `crav1-export-spec` | `crav1-export-spec/SKILL.md` · 1.0.0 | planned: 2.0 export, on request | carried | decision 10 |
| Add no requirement that is not in `spec.md`, ADRs or diagrams | `crav1-export-spec` | `crav1-export-spec/SKILL.md` · 1.0.0 | planned: 2.0 export, on request | carried | decision 10 |
| Anything the target format cannot express goes under `open_questions` or Open Questions, and is said so | `crav1-export-spec` | `crav1-export-spec/SKILL.md` · 1.0.0 | planned: 2.0 export, on request | carried | decision 10 |
| A spec too vague to export stops the run and names `/crav1-tighten-spec` | `crav1-export-spec` | `crav1-export-spec/SKILL.md` · 1.0.0 | planned: 2.0 export, on request | carried | decision 10 |
| Keep ids stable when `export/spec.yaml` or `export/spec.json` already exists; never reorder them | `crav1-export-spec` | `crav1-export-spec/SKILL.md` · 1.0.0 | planned: 2.0 export, on request | carried | decision 10 |
| Leave `spec.md` and application code unchanged; `spec.md` stays the canonical source | `crav1-export-spec` | `crav1-ideas-to-spec/references/formats.md` · 1.0.0 | planned: 2.0 export, on request | carried | decision 10 |
| Export format word (`EARS`, `BDD`, `OpenSpec`, `YAML`, `JSON`, `BMAD`) named anywhere in the blob counts as chosen | `crav1-ideas-to-spec` | `crav1-ideas-to-spec/SKILL.md` | planned: 2.0 export, on request | carried | decision 10: `BDD` is no longer a format word |
| No format named: asks once, multiple choice | `crav1-ideas-to-spec` | `crav1-ideas-to-spec/SKILL.md` | planned: 2.0 export, on request | carried | decision 10: exports are written only on request |
| "Use your default" exports EARS plus diagrams plus ADRs; never every format | `crav1-ideas-to-spec` | `crav1-ideas-to-spec/SKILL.md` | planned: 2.0 export, on request | carried | decision 10: exports are written only on request |
| `export/ears.md`: EARS with WHEN, IF, WHERE, WHILE triggers and SHALL; no library names; each SHALL has a happy and a failure scenario | `crav1-ideas-to-spec` | `crav1-ideas-to-spec/references/formats.md` · 1.38.0 | planned: 2.0 export, on request | carried | decision 10 |
| `export/bdd.md`: Feature and Scenario blocks in Given/When/Then; every acceptance checkbox maps to a scenario | `crav1-ideas-to-spec` | `crav1-ideas-to-spec/references/formats.md` · 1.38.0 | `v2/skills/crav1-2-scenarios/SKILL.md` | dropped (decision 10, 2026-12-02) | 2.0 puts scenarios in `spec.md` itself and lists scenarios without a test, so a separate BDD export repeats them |
| `export/openspec/` with `proposal.md`, `design.md`, `tasks.md` and `specs/<capability>/spec.md` (ADDED requirements, four-hash scenarios; MODIFIED as a full block) | `crav1-ideas-to-spec` | `crav1-ideas-to-spec/references/formats.md` · 1.39.0 | planned: 2.0 export, on request | carried | decision 10 |
| `export/spec.yaml` with stable ids (`REQ-001`, `S1`) that are never reordered | `crav1-ideas-to-spec` | `crav1-ideas-to-spec/references/formats.md` · 1.38.0 | planned: 2.0 export, on request | carried | decision 10 |
| `export/spec.json` as the same information as the YAML, two-space indent | `crav1-ideas-to-spec` | `crav1-ideas-to-spec/references/formats.md` · 1.38.0 | planned: 2.0 export, on request | carried | decision 10 |
| `export/bmad.md` with Behavior, Model, API, Data sections; empty section says `None for v0.` plus why | `crav1-ideas-to-spec` | `crav1-ideas-to-spec/references/formats.md` · 1.38.0 | planned: 2.0 export, on request | carried | decision 10 |

### C051: Retire, merge or convert a spec without deleting it

Move a finished spec to `retired/`, merge it into another, or turn it into a note, leaving a `Moved:` pointer and listing links to fix.

1.x skills: `crav1-retire-spec`. Status: `carried`. 23 functions.

| Function | 1.x skill | 1.x source | 2.0 home | Status | Note |
| --- | --- | --- | --- | --- | --- |
| Name the spec as a folder under `docs/specs/<slug>/` or an @-mention; skip `_template` and `retired/`; no spec or several matches asks with one option per folder | `crav1-retire-spec` | `crav1-retire-spec/SKILL.md` · 1.60.0 | none yet | carried |  |
| Headless run with no spec stops: `Missing spec. Name docs/specs/<slug>/.` | `crav1-retire-spec` | `crav1-retire-spec/SKILL.md` · 1.60.0 | none yet | carried |  |
| Opening question: Retire (Recommended), Merge, Park, Convert to note | `crav1-retire-spec` | `crav1-retire-spec/SKILL.md` · 1.60.0 | none yet | carried |  |
| Skip the opening question when wording answers it ("retire", "done", "merge into", "park", "not now", "just reference") | `crav1-retire-spec` | `crav1-retire-spec/SKILL.md` · 1.60.0 | none yet | carried |  |
| Choice words `retire`, `merge`, `park`, `convert-to-note` are taken without asking; headless with none stops and lists them | `crav1-retire-spec` | `crav1-retire-spec/SKILL.md` · 1.60.0 | none yet | carried |  |
| Ask for a one-line reason when none was given; headless writes `reason not given` | `crav1-retire-spec` | `crav1-retire-spec/SKILL.md` · 1.60.0 | none yet | carried |  |
| Summary first: every file created, moved or changed, with lines added and removed, then yes or no; no writes until yes; headless writes only when the invocation says `yes` | `crav1-retire-spec` | `crav1-retire-spec/SKILL.md` · 1.60.0 | none yet | carried |  |
| Never delete: a moved spec leaves `Moved: <retired, merged or converted> <date>, see <new path>. Reason: <reason>` at the old path; other files move with it | `crav1-retire-spec` | `crav1-retire-spec/SKILL.md` · 1.60.0 | none yet | carried |  |
| Retire: move the folder to `docs/specs/retired/<slug>/` and add `Retired: <date>, <reason>` as its first line | `crav1-retire-spec` | `crav1-retire-spec/branches/retire/BRANCH.md` · 1.60.0 | none yet | carried |  |
| Retire removes the slug's row from `## Feature index` in `docs/system/landscape.md` | `crav1-retire-spec` | `crav1-retire-spec/branches/retire/BRANCH.md` · 1.60.0 | none yet | carried |  |
| Retire lists every inbound link to the old path or slug as `link to fix: <file>:<line>` and rewrites none | `crav1-retire-spec` | `crav1-retire-spec/branches/retire/BRANCH.md` · 1.60.0 | none yet | carried |  |
| Every spec-scanning skill skips `docs/specs/retired/` | `crav1-retire-spec` | `crav1-retire-spec/branches/retire/BRANCH.md` · 1.60.0 | none yet | carried |  |
| Merge target: use the named one; otherwise suggest only real fits with a reason each (feature area, overlapping requirements, same landscape line, links), best first | `crav1-retire-spec` | `crav1-retire-spec/branches/merge/BRANCH.md` · 1.60.0 | none yet | carried |  |
| No merge fit says `no good merge fit found` and offers park, retire or convert; headless lists the fits or says so | `crav1-retire-spec` | `crav1-retire-spec/branches/merge/BRANCH.md` · 1.60.0 | none yet | carried |  |
| Merge moves content, open questions with their lines, and decisions into the target, each marked `(from <slug>)`; the target's own lines are not rewritten | `crav1-retire-spec` | `crav1-retire-spec/branches/merge/BRANCH.md` · 1.60.0 | none yet | carried |  |
| A requirement already in the target is not copied again; the summary lists it as `already in target` | `crav1-retire-spec` | `crav1-retire-spec/branches/merge/BRANCH.md` · 1.60.0 | none yet | carried |  |
| Merge moves the source to `docs/specs/retired/<slug>/` with `Merged: <date> into <target slug>, <reason>`, leaves the pointer, removes its feature-index row | `crav1-retire-spec` | `crav1-retire-spec/branches/merge/BRANCH.md` · 1.60.0 | none yet | carried |  |
| Convert to note: write `docs/notes/YYYY-MM/<date>-<slug>.md` (`kind: converted spec`, dated by the spec's first commit date, body is the spec as it was) with a `Source:` line | `crav1-retire-spec` | `crav1-retire-spec/references/convert-to-note.md` · 1.95.1 | none yet | carried |  |
| Convert adds one landscape line under `## How the parts connect` (`<title>: reference only, see <note path>`), append only | `crav1-retire-spec` | `crav1-retire-spec/references/convert-to-note.md` · 1.95.1 | none yet | carried |  |
| Convert regenerates the notes index, removes the feature-index row, moves the rest to `docs/specs/retired/<slug>/` and leaves the pointer | `crav1-retire-spec` | `crav1-retire-spec/references/convert-to-note.md` · 1.95.1 | none yet | carried |  |
| A converted note has no research owner: `Converted from spec, no research owner`; no revisit request is offered | `crav1-retire-spec` | `crav1-retire-spec/references/convert-to-note.md` · 1.95.1 | none yet | carried |  |
| Closing message: what was done with each path written, `link to fix:` lines or `no links found`, and for park how to un-park (`/crav1-retire-spec un-park docs/specs/<slug>/`) | `crav1-retire-spec` | `crav1-retire-spec/SKILL.md` · 1.60.0 | none yet | carried |  |
| Edit no spec but the named one (and the merge target); run no other skill; do not commit | `crav1-retire-spec` | `crav1-retire-spec/SKILL.md` · 1.60.0 | none yet | carried |  |

### C052: Park a spec and pick it up again

Mark a spec `Parked:` so other skills skip it, save notes for it, and fold the waiting notes back in on un-park.

1.x skills: `crav1-retire-spec`. Status: `not yet`. 8 functions.

| Function | 1.x skill | 1.x source | 2.0 home | Status | Note |
| --- | --- | --- | --- | --- | --- |
| Park: add `Parked: <date>, <reason>` as the first line of `spec.md`; the spec is not moved and its feature-index row stays | `crav1-retire-spec` | `crav1-retire-spec/branches/park/BRANCH.md` · 1.60.0 | none yet | not yet | |
| While parked, plan, build and the ado-sync push branches skip it with `skipped: <slug> (parked)` | `crav1-retire-spec` | `crav1-retire-spec/branches/park/BRANCH.md` · 1.60.0 | none yet | not yet | |
| While parked, help and show-or-ask list it as parked with the count of waiting notes; add-to-spec saves matching input as a note waiting for it | `crav1-retire-spec` | `crav1-retire-spec/branches/park/BRANCH.md` · 1.60.0 | none yet | not yet | |
| Un-park (words un-park, unpark, resume, pick up again; spec has `Parked:`): skips the opening question | `crav1-retire-spec` | `crav1-retire-spec/SKILL.md` · 1.60.0 | none yet | not yet | |
| Un-park finds notes with the slug in `waiting_for` (or an old `Waiting for <slug> (parked)` line) and lists `later_for` notes as `saved for later` that stay put | `crav1-retire-spec` | `crav1-retire-spec/branches/park/BRANCH.md` · 1.195.0 | none yet | not yet | |
| Un-park reads each waiting note in full and suggests what fits now, saying when another active spec is the better fit | `crav1-retire-spec` | `crav1-retire-spec/branches/park/BRANCH.md` · 1.60.0 | none yet | not yet | |
| Un-park summary, then on yes: remove `Parked:`, add the chosen points by the add-to-spec rules, move the slug from `waiting_for` to `used_by`, run the notes index generator | `crav1-retire-spec` | `crav1-retire-spec/branches/park/BRANCH.md` · 1.60.0 | none yet | not yet | |
| A waiting note is never marked absorbed | `crav1-retire-spec` | `crav1-retire-spec/branches/park/BRANCH.md` · 1.61.0 | none yet | not yet | |

### C053: Show every open question and its marks

List open questions per spec with asked, pending and answered marks, approval items and counts per person.

1.x skills: `crav1-show-or-ask-open-questions`. Status: `not yet`. 14 functions.

| Function | 1.x skill | 1.x source | 2.0 home | Status | Note |
| --- | --- | --- | --- | --- | --- |
| Opening question asks Show or Ask; skipped when the message already says which | `crav1-show-or-ask-open-questions` | `crav1-show-or-ask-open-questions/SKILL.md` · 1.56.0 | none yet | not yet | |
| Choice word `show` takes the overview branch without asking | `crav1-show-or-ask-open-questions` | `crav1-show-or-ask-open-questions/SKILL.md` · 1.56.0 | `v2/skills/crav1-2-ready-check/` | not yet | partial: ready check shows blocking questions of one slice, not an all-spec overview |
| Choice word `ask` takes the drafting branch without asking | `crav1-show-or-ask-open-questions` | `crav1-show-or-ask-open-questions/SKILL.md` · 1.56.0 | none yet | not yet | |
| Headless or bot run with no choice stops and says `Missing choice. Use one of: show, ask.` | `crav1-show-or-ask-open-questions` | `crav1-show-or-ask-open-questions/SKILL.md` · 1.106.0 | `v2/skills/crav1-2-show-sot/SKILL.md` | not yet | partial: 2.0 commands stop and list valid words when a word is missing (test_add_show.py::Capture::test_missing_word_stops_and_lists_the_words) but not for this skill |
| `all-specs` makes a repo-wide sweep; a spec on the command keeps the gather to that spec and the ending names it | `crav1-show-or-ask-open-questions` | `crav1-show-or-ask-open-questions/branches/ask/BRANCH.md` · 1.212.0 | none yet | not yet | |
| Show: one section per spec with open questions, one line per question with its marks (`Asked <date>, <channel> to <who>`, `Pending since <date> for <who>`, `Blocks T2, T4`, `not asked yet`) | `crav1-show-or-ask-open-questions` | `crav1-show-or-ask-open-questions/branches/show/BRANCH.md` · 1.40.0 | `v2/skills/crav1-2-ready-check/` | not yet | partial: ready check reads who from `owner:`, `Ask:`, `Pending:`, `Asked:` and `Blocks:` but only for blocking questions of one slice |
| Show: an answered question still waiting for resolve is listed under `Answered, not resolved` | `crav1-show-or-ask-open-questions` | `crav1-show-or-ask-open-questions/branches/show/BRANCH.md` | `v2/skills/crav1-2-ready-check/` | not yet | partial: a blocking question with a SoT answer is shown with that answer and stays open |
| Show ends with counts (open, asked, pending, not asked, answered not resolved) and a per-person tally | `crav1-show-or-ask-open-questions` | `crav1-show-or-ask-open-questions/branches/show/BRANCH.md` | none yet | not yet | |
| Show also lists each unapproved `## Approval needed` item with its person and `Holds:` tasks | `crav1-show-or-ask-open-questions` | `crav1-show-or-ask-open-questions/references/approval.md` · 1.141.0 | `v2/skills/crav1-2-ready-check/` | not yet | partial: ready check holds tasks on unapproved items and names the approver but has no overview list |
| Show ending: not-asked questions name `/crav1-show-or-ask-open-questions ask`; all answered name `/crav1-resolve-open-questions`; otherwise nothing needed now | `crav1-show-or-ask-open-questions` | `crav1-show-or-ask-open-questions/branches/show/BRANCH.md` | none yet | not yet | |
| Show reads `## Open questions` in `docs/architecture/spec.md` too; their marks go under that question in that file | `crav1-show-or-ask-open-questions` | `crav1-show-or-ask-open-questions/SKILL.md` · 1.181.0 | none yet | not yet | |
| Retired specs and `Moved:` pointers are skipped | `crav1-show-or-ask-open-questions` | `crav1-show-or-ask-open-questions/references/asked.md` · 1.60.0 | none yet | not yet | |
| A parked spec is still listed with its heading marked `(parked)` and can still be asked | `crav1-show-or-ask-open-questions` | `crav1-show-or-ask-open-questions/references/asked.md` · 1.60.0 | none yet | not yet | |
| A note waiting for a parked slug is shown as `waiting for parked <slug>`; a note with `later_for` is shown as `saved for later`; neither counts as open | `crav1-show-or-ask-open-questions` | `crav1-show-or-ask-open-questions/references/asked.md` · 1.195.0 | none yet | not yet | |

### C054: Draft questions for a person as a mail, agenda or chat

Gather every fitting question, draft it in the chosen form with no kit words, and record `Asked:` or `Pending:` after.

1.x skills: `crav1-show-or-ask-open-questions`. Status: `not yet`. 33 functions.

| Function | 1.x skill | 1.x source | 2.0 home | Status | Note |
| --- | --- | --- | --- | --- | --- |
| Ask input is a person or group, a spec, or a topic; a question routed via a person ("Finance via person A") is that person's | `crav1-show-or-ask-open-questions` | `crav1-show-or-ask-open-questions/branches/ask/BRANCH.md` | none yet | not yet | |
| No person, spec or topic named: stop and ask with options only (a person, a spec, a topic) | `crav1-show-or-ask-open-questions` | `crav1-show-or-ask-open-questions/branches/ask/BRANCH.md` | none yet | not yet | |
| Branch and pull request (`pr71`, `#71`) can scope the question set | `crav1-show-or-ask-open-questions` | `crav1-show-or-ask-open-questions/branches/ask/BRANCH.md` · 1.75.0 | none yet | not yet | |
| Pending first: questions with a `Pending:` line are shown before any new question, one line per draft (`Drafted for person A on <date> (mail), not marked as sent yet. 5 questions.`) | `crav1-show-or-ask-open-questions` | `crav1-show-or-ask-open-questions/references/asked.md` · 1.40.0 | none yet | not yet | |
| Pending card, `Mark as sent`: writes `Asked:` with the date the user gives or today | `crav1-show-or-ask-open-questions` | `crav1-show-or-ask-open-questions/references/asked.md` · 1.40.0 | none yet | not yet | |
| Pending card, `Keep pending`: the mark stays and is shown again next run | `crav1-show-or-ask-open-questions` | `crav1-show-or-ask-open-questions/references/asked.md` · 1.40.0 | none yet | not yet | |
| Pending card, `Drop the mark`: the pending mark is removed and the questions are open as before | `crav1-show-or-ask-open-questions` | `crav1-show-or-ask-open-questions/references/asked.md` · 1.40.0 | none yet | not yet | |
| Pending questions are never mixed silently into a new draft; the user says so to include them | `crav1-show-or-ask-open-questions` | `crav1-show-or-ask-open-questions/references/asked.md` | none yet | not yet | |
| Gather every question that fits; nothing dropped to keep the list short; the same question on two specs is one question, both specs get the mark | `crav1-show-or-ask-open-questions` | `crav1-show-or-ask-open-questions/branches/ask/BRANCH.md` | none yet | not yet | |
| Gathered list shown numbered with each spec path, for the user only (not in the draft) | `crav1-show-or-ask-open-questions` | `crav1-show-or-ask-open-questions/branches/ask/BRANCH.md` | none yet | not yet | |
| Skips questions with a clear `Answered:` line and says how many and why | `crav1-show-or-ask-open-questions` | `crav1-show-or-ask-open-questions/branches/ask/BRANCH.md` | `v2/skills/crav1-2-link-to-spec/references/cards.md` | not yet | partial: link-to-spec records `Answered:` lines from SoT notes, but nothing drafts around them |
| Skips questions already asked of this person unless asked again, and says how many and when | `crav1-show-or-ask-open-questions` | `crav1-show-or-ask-open-questions/branches/ask/BRANCH.md` | none yet | not yet | |
| Gathers each `## Approval needed` item with no `Approved:` line; draft names `Person:` and what to approve, never `Holds:`, slug or task id | `crav1-show-or-ask-open-questions` | `crav1-show-or-ask-open-questions/references/approval.md` · 1.141.0 | none yet | not yet | |
| Output kind asked only when not named; `Mail`: greeting, why, numbered grouped questions, thank-you | `crav1-show-or-ask-open-questions` | `crav1-show-or-ask-open-questions/references/drafting.md` · 1.40.0 | none yet | not yet | |
| Output kind `Meeting agenda`: title, purpose, topics as agenda points with questions, time when named | `crav1-show-or-ask-open-questions` | `crav1-show-or-ask-open-questions/references/drafting.md` · 1.40.0 | none yet | not yet | |
| Output kind `Chat message`: short opener and numbered questions, no headings | `crav1-show-or-ask-open-questions` | `crav1-show-or-ask-open-questions/references/drafting.md` · 1.40.0 | none yet | not yet | |
| Output kind `Meeting questions`: every selected question as a numbered list to ask out loud, no agenda layout; unanswered ones go back to open | `crav1-show-or-ask-open-questions` | `crav1-show-or-ask-open-questions/references/drafting.md` · 1.40.0 | none yet | not yet | |
| Output kind `PR comment`, only when the draft has an Approval needed item; text to paste, channel recorded as `PR comment` | `crav1-show-or-ask-open-questions` | `crav1-show-or-ask-open-questions/references/approval.md` · 1.141.0 | none yet | not yet | |
| Draft rules: numbered across the whole draft, grouped by topic in plain words, each question self-contained with context, one ask per question | `crav1-show-or-ask-open-questions` | `crav1-show-or-ask-open-questions/references/drafting.md` | none yet | not yet | |
| Draft never names a spec slug, path, file, question id or the kit | `crav1-show-or-ask-open-questions` | `crav1-show-or-ask-open-questions/references/drafting.md` | none yet | not yet | |
| A question marked as a decision is phrased as a choice with the options the spec names; no added or answered questions | `crav1-show-or-ask-open-questions` | `crav1-show-or-ask-open-questions/references/drafting.md` | none yet | not yet | |
| Draft language is English by default or the language named; gathered list, summary lines and ending stay English | `crav1-show-or-ask-open-questions` | `crav1-show-or-ask-open-questions/references/drafting.md` · 1.212.0 | none yet | not yet | |
| Draft is shown in one copyable block followed by `Nothing was sent.` | `crav1-show-or-ask-open-questions` | `crav1-show-or-ask-open-questions/references/drafting.md` | none yet | not yet | |
| `Asked?` card after the draft, option `Yes, asked`: writes `Asked:` under each question with today's date, kind and who | `crav1-show-or-ask-open-questions` | `crav1-show-or-ask-open-questions/references/asked.md` · 1.40.0 | none yet | not yet | |
| `Asked?` card, option `No`: nothing is written | `crav1-show-or-ask-open-questions` | `crav1-show-or-ask-open-questions/references/asked.md` · 1.40.0 | none yet | not yet | |
| `Asked?` card, option `Pending`: writes `Pending:` under each question; next run shows it first | `crav1-show-or-ask-open-questions` | `crav1-show-or-ask-open-questions/references/asked.md` · 1.40.0 | none yet | not yet | |
| A question asked of the same person again replaces the earlier line for that person; a later import that shows the ask replaces the date | `crav1-show-or-ask-open-questions` | `crav1-show-or-ask-open-questions/references/asked.md` | none yet | not yet | |
| Marks are written only under the questions in the draft and only in `spec.md` or the architecture spec; question text and other lines are untouched | `crav1-show-or-ask-open-questions` | `crav1-show-or-ask-open-questions/SKILL.md` | `v2/crav1_2/paths.py` | not yet | partial: the 2.0 spec write guard allows only 2.0 lines, but it is a guard for another writer |
| Asking the owner of a gap: `ask-owner` writes a `Waits on:` line and a `Blocks:` mark, no draft | `crav1-show-or-ask-open-questions` | `crav1-show-or-ask-open-questions/SKILL.md` | `v2/skills/crav1-2-link-to-spec/references/cards.md` | not yet | partial: test_link.py::WriteBack::test_ask_owner_writes_a_waits_line_and_no_new_task writes the marks; no mail, agenda or chat draft and no Asked line |
| Does not write `Approved:`, `docs/system/`, plan, tasks, verify or a draft file; does not send, commit, push or open a pull request | `crav1-show-or-ask-open-questions` | `crav1-show-or-ask-open-questions/SKILL.md` | none yet | not yet | |
| Ending summary: draft kind, language and audience; question count and specs; skipped and why; marks written or none | `crav1-show-or-ask-open-questions` | `crav1-show-or-ask-open-questions/SKILL.md` · 1.212.0 | none yet | not yet | |
| Ending: `Run next: nothing needed now.` and `Waiting: /crav1-add-to-spec, after the answers come back.` (left out when nothing was drafted) | `crav1-show-or-ask-open-questions` | `crav1-show-or-ask-open-questions/SKILL.md` | none yet | not yet | |
| Uncommitted line is added when a mark was written; the next step is not run | `crav1-show-or-ask-open-questions` | `crav1-show-or-ask-open-questions/SKILL.md` | none yet | not yet | |

### C055: Draft a research request and track it

Draft a self-contained research request for one question, mark it pending, and take the note back through add-to-spec.

1.x skills: `crav1-show-or-ask-open-questions`, `crav1-docs`. Status: `carried`. 6 functions.

| Function | 1.x skill | 1.x source | 2.0 home | Status | Note |
| --- | --- | --- | --- | --- | --- |
| Researcher's note goes to `docs/research/` with a line under `## Research findings` | `crav1-docs` | `crav1-docs/guild-routing.md` · 1.41.0 | none yet | carried |  |
| `research` after `ask` drafts a self-contained research request | `crav1-show-or-ask-open-questions` | `crav1-show-or-ask-open-questions/references/research.md` · 1.77.0 | none yet | carried |  |
| `ask research`: one question picked by topic words or `<spec> Q#`; the researcher is a typed name, else `git config user.name`, else nobody | `crav1-show-or-ask-open-questions` | `crav1-show-or-ask-open-questions/references/research.md` · 1.77.0 | none yet | carried |  |
| Research request has Question, Why it matters (spec line, `Blocks:` tasks, deadline), Known so far, Sources, Who decides, Bring back (a research note under `docs/research/`) | `crav1-show-or-ask-open-questions` | `crav1-show-or-ask-open-questions/references/research.md` · 1.77.0 | none yet | carried |  |
| Research mark: `Pending: drafted <date> for <who>, research.` written without asking; no confirm and no Asked? card | `crav1-show-or-ask-open-questions` | `crav1-show-or-ask-open-questions/references/research.md` · 1.77.0 | none yet | carried |  |
| Returning research note goes through `/crav1-add-to-spec`; `/crav1-help todo` ranks the mark under Yours first | `crav1-show-or-ask-open-questions` | `crav1-show-or-ask-open-questions/references/research.md` · 1.78.0 | `v2/skills/crav1-2-add-to-sot/` | carried | partial: add-to-sot captures a returned note and link-to-spec offers the answer, but there is no research mark to rank |

### C056: Run an architecture design session on a topic

Open, resume, prepare, park and end a design topic, with a status screen that names who is waited on.

1.x skills: `crav1-design-architecture`. Status: `not yet`. 25 functions.

| Function | 1.x skill | 1.x source | 2.0 home | Status | Note |
| --- | --- | --- | --- | --- | --- |
| Idea text starts a new design topic; framing reply then one yes card | `crav1-design-architecture` | `crav1-design-architecture/SKILL.md` · 1.181.0 | `v2/crav1_2/design.py` | not yet | 2.0 has no design skills; partial: `design open <topic> --text "<end state>"` starts a topic with the user's one-line end state and refuses a new topic without it (test_design_record.py::Word::test_open_needs_the_end_state_for_a_new_topic_and_recaps_an_old_one); no framing reply and no yes card |
| No word or a topic opens the status screen; `resume` word prints the same screen and changes nothing | `crav1-design-architecture` | `crav1-design-architecture/references/session.md` · 1.200.0 | `v2/crav1_2/design.py` | not yet | partial: `design open <known topic>` is the resume: it prints a recap (where we were, decided since the start, open questions) and appends nothing (test_design_record.py::Word::test_open_needs_the_end_state_for_a_new_topic_and_recaps_an_old_one); there is no topic-less status screen and no separate `resume` word |
| `next` opens the guided card for the first open decision; cards come only from this word | `crav1-design-architecture` | `crav1-design-architecture/SKILL.md` · 1.200.0 | none yet | not yet | |
| `park` saves unsaved talk as a note, then prints `Session parked` and the plain command | `crav1-design-architecture` | `crav1-design-architecture/references/flow.md` · 1.181.0 | `v2/crav1_2/design.py` | not yet | partial: `design park <topic> --where "<user's words>"` records `design.parked` with the user's words, prints `**Design session parked: <topic>**` and a Run next naming `/crav1-2-add-to-sot this-session` and `/crav1-2-design <topic>` (test_design_record.py::Word::test_park_saves_the_users_words_and_queues_the_sweep); the talk itself is saved as a note only when the named add-to-sot sweep runs, not by park |
| `end` or `close` ends the session, prints `Session ended`; `reopen` opens it again | `crav1-design-architecture` | `crav1-design-architecture/references/session.md` · 1.200.0 | `v2/crav1_2/design.py` | not yet | partial: `end` is the same engine word as `park` (`design end` takes `--where` and writes `design.parked`); there is no ended state, no `Session ended`, no `close` and no `reopen` |
| `status` shows topics, designs, settled and open decisions, stages, questions; links shown both ways; writes nothing | `crav1-design-architecture` | `crav1-design-architecture/SKILL.md` · 1.181.0 | `v2/crav1_2/design_views.py` | not yet | partial: `design current-status <topic>` prints decided decisions (with what changed), open questions with who and since when, parked place and unswept notes, writes nothing (test_design_status.py::Picture::test_current_status_has_the_sample_shape), and a Stages section when stages exist (test_design_stages.py::Words::test_33_the_stages_section_shows_only_when_stages_exist); one topic per call, no topics list, no rival designs, no links between topics |
| `prepare` gathers facts, drafts options and recommendations, refreshes comparisons, settles nothing | `crav1-design-architecture` | `crav1-design-architecture/SKILL.md` · 1.181.0 | none yet | not yet | |
| A run without the user is always `prepare`; with no word it stops with a `Missing choice` list | `crav1-design-architecture` | `crav1-design-architecture/SKILL.md` · 1.181.0 | none yet | not yet | Script `--headless` refuses every move except status, resume, lean, note, compare, compare-topics, review, ending |
| `note` saves a scan, vision, scope list, answers or goal talk into the topic's `notes.md`; allowed in prepare | `crav1-design-architecture` | `crav1-design-architecture/references/flow.md` · 1.189.0 | `v2/crav1_2/design.py` | not yet | partial: the user's own concerns and ideas are saved word for word as `note.captured` events (`--kind concern\|idea`) on the topic and shown in `sot/designs.md` (test_design_record.py::Append::test_design_writer_appends_notes_and_questions, test_design_status.py::Picture::test_designs_md_is_the_generated_record); no `notes.md`, no scan, vision or scope-list notes, no prepare mode |
| `small-fix` records a change with no design choice; copied at go-ahead with no ADR | `crav1-design-architecture` | `crav1-design-architecture/SKILL.md` · 1.189.0 | none yet | not yet | |
| `proposal` and `stages` words write or list the proposal page and the stages; stage numbers start at 1 | `crav1-design-architecture` | `crav1-design-architecture/SKILL.md` · 1.200.0 | `v2/crav1_2/design.py` | not yet | Script `proposal` writes `proposal.md`/`.html`; `--briefing` also writes a briefing; partial: stages are defined with `design stage` and listed as `Stage 1`, `Stage 2` in `current-status` and `sot/designs.md` (test_design_stages.py::Words::test_33_the_stages_section_shows_only_when_stages_exist); there is no proposal page |
| Dated pages under `docs/architecture/proposals/` that name the topic count as the proposal | `crav1-design-architecture` | `crav1-design-architecture/references/session.md` · 1.201.1 | none yet | not yet | |
| Option names match by short unique prefix; a miss lists accepted names and writes nothing | `crav1-design-architecture` | `crav1-design-architecture/references/session.md` · 1.200.0 | none yet | not yet | |
| Status screen: Run next first, Waiting lines name each person once with the question date, about 120 characters | `crav1-design-architecture` | `crav1-design-architecture/references/session.md` · 1.201.1 | none yet | not yet | |
| When every open decision waits on a person or research, Run next names the open-questions command and the proposal | `crav1-design-architecture` | `crav1-design-architecture/references/session.md` · 1.201.1 | none yet | not yet | |
| `/crav1-explain-tech` lists design mentions read-only and calls them not decided | `crav1-design-architecture` | `crav1-design-architecture/SKILL.md` · 1.192.0 | none yet | not yet | Lives in another skill's section |
| Every design-session result starts with one bold status line `**Design session <open\|parked\|ended>: <topic>** · design/<topic>` | `crav1-design-architecture` | `crav1-docs/reference/session-screen.md` · 1.227.0 | none yet | not yet | session output only; other output keeps Run next first |
| Each fact once: Run next holds the one next action, the other commands follow under "Other commands" once each, and the next open decision is named once in `Decisions: <n> open, next: <decision>` | `crav1-design-architecture` | `crav1-docs/reference/session-screen.md` · 1.227.0 | none yet | not yet | |
| `Last worked on: <decision> (<state>)` replaces `Step:`, left out when it is the next open decision or the checkpoint names it | `crav1-design-architecture` | `crav1-docs/reference/session-screen.md` · 1.227.0 | none yet | not yet | |
| Waiting questions are shown in full, one heading per party with the date and one bullet per question | `crav1-design-architecture` | `crav1-docs/reference/session-screen.md` · 1.227.0 | none yet | not yet | |
| `park` and `end` print the full session screen, starting with the status line | `crav1-design-architecture` | `crav1-design-architecture/references/session.md` · 1.227.0 | none yet | not yet | |
| While a decision is open, `Other commands` lists only open questions and Park; Edit the proposal and Write stages still work when typed; when every decision is settled, Write stages and Review go-ahead stay | `crav1-design-architecture` | `crav1-design-architecture/references/session.md` · 1.228.0 | none yet | not yet | |
| Run next on a parked screen and the parked ending is `/crav1-design-architecture <topic> reopen`, which opens it; the plain command and `resume` still change nothing | `crav1-design-architecture` | `crav1-docs/reference/session-screen.md` · 1.230.0 | none yet | not yet | |
| The skill routes by word and opens only that path's reference file, and gives the exact usage of `note`, `add-decision` and `settle` with the `settle.json` keys | `crav1-design-architecture` | `crav1-design-architecture/SKILL.md` · 1.230.0 | none yet | not yet | |
| With more than one open question, results print ``Waiting: <n> open questions, see `questions`.``; the status screen adds `Next waiting:`; one open question is shown in full | `crav1-design-architecture` | `crav1-design-architecture/references/session.md` · 1.230.0 | none yet | not yet | |

### C057: Shape a design: rival designs, stages, goal changes and linked topics

Fan out competing designs, split the end state into stages, change the goal with a log, and build a topic on a settled base.

1.x skills: `crav1-design-architecture`. Status: `not yet`. 14 functions.

| Function | 1.x skill | 1.x source | 2.0 home | Status | Note |
| --- | --- | --- | --- | --- | --- |
| `fan-out` starts a competing design under the same goal, as `copy` or `blank`, the user picks | `crav1-design-architecture` | `crav1-design-architecture/SKILL.md` · 1.181.0 | none yet | not yet | |
| `stage-it` suggests a split of the end state into stages; the user names and divides them; staging optional | `crav1-design-architecture` | `crav1-design-architecture/references/flow.md` · 1.181.0 | `v2/crav1_2/design.py` | not yet | partial: stages exist only when the user asks; the user names each one and lists the decisions it reads (`design stage <topic> --label --reads`, `stage-change`, `stage-settle`) (test_design_stages.py::Words::test_28_a_new_pick_shows_needs_look_and_change_then_settle_clears_it); the session never suggests a split (by design, SKILL text) |
| A stage can wait on an open question naming who decides | `crav1-design-architecture` | `crav1-design-architecture/assets/stages.md` · 1.181.0 | none yet | not yet | |
| `compare-topics` one-off comparison of designs across topics, criteria picked by the user, written under `_compare/` | `crav1-design-architecture` | `crav1-design-architecture/references/flow.md` · 1.181.0 | none yet | not yet | Only when asked |
| `change-goal` rewrites an open topic's goal in place; old and new shown side by side before any write | `crav1-design-architecture` | `crav1-design-architecture/references/flow.md` · 1.188.0 | `v2/crav1_2/design.py` | not yet | partial: `design open <topic> --text "<new end state>"` records a new end state for the same topic and prints `End state changed: "<new>" (was: "<old>")` (test_design_record.py::Word::test_a_new_end_state_is_a_new_open_line_for_the_same_topic); it prints after the write, not before, and there is no separate change-goal word |
| `change-goal` logs date, reason and each add, drop, rename, reorder under `## Goal changes` | `crav1-design-architecture` | `crav1-design-architecture/assets/goal.md` · 1.188.0 | none yet | not yet | |
| A dropped decision stays in the design marked `dropped` with its reason | `crav1-design-architecture` | `crav1-design-architecture/SKILL.md` · 1.188.0 | none yet | not yet | |
| A settled or leaning decision the goal change touches is marked reopened (`needs another look`) | `crav1-design-architecture` | `crav1-design-architecture/references/flow.md` · 1.188.0 | `v2/crav1_2/design_views.py` | not yet | partial: a real end-state change (case and spaces ignored) puts every settled stage of the topic back to needs-look (test_design_stages.py::Fold::test_a_real_end_state_change_reopens_settled_stages_and_the_same_text_does_not); decisions themselves are not reopened, and there is no lean |
| Never offer to recreate an existing topic; a saved goal file in `inputs/` not yet applied is offered through `change-goal` | `crav1-design-architecture` | `crav1-design-architecture/references/flow.md` · 1.190.0 | none yet | not yet | |
| `builds-on <base> <idea>` starts a linked topic; base's settled decisions become fixed inputs | `crav1-design-architecture` | `crav1-design-architecture/SKILL.md` · 1.188.0 | none yet | not yet | |
| A base decision cannot be changed from the linked topic; script refuses and offers `revisit` in the base topic | `crav1-design-architecture` | `crav1-design-architecture/references/flow.md` · 1.188.0 | none yet | not yet | Card words `send-revisit`, `keep-it` |
| `resume` on a linked topic names decisions the base settled or reopened since the last run | `crav1-design-architecture` | `crav1-design-architecture/references/flow.md` · 1.188.0 | none yet | not yet | |
| Linked topic's `go-ahead` waits until the base design pull request is merged; Waiting line names it; `--base-merged` after the user confirms | `crav1-design-architecture` | `crav1-design-architecture/references/go-ahead.md` · 1.188.0 | none yet | not yet | |
| `settle` marks stages "needs another look" only when the end-state text or chosen option really differs; a context-only correction marks nothing; a stage move keeps saved stages' marks | `crav1-design-architecture` | `crav1-design-architecture/scripts/design_run.py` · 1.226.0 | none yet | not yet | |

### C058: Decide design questions one at a time and settle them as draft ADRs

Read the facts, show options on decision cards, record questions and research, and settle a choice as a draft ADR and diagram.

1.x skills: `crav1-design-architecture`. Status: `partial`. 27 functions.

| Function | 1.x skill | 1.x source | 2.0 home | Status | Note |
| --- | --- | --- | --- | --- | --- |
| Read step: architecture spec, `left-out.md`, system notes, environment docs, research notes with stale marks, slice specs, data models, code | `crav1-design-architecture` | `crav1-design-architecture/references/flow.md` · 1.181.0 | none yet | not yet | Stale research is shown as stale, never used as current |
| Plans, tasks and build maps of touched slices are read; planned work is named as planned, never proposed again; options list `Overlaps` | `crav1-design-architecture` | `crav1-design-architecture/references/flow.md` · 1.189.0 | none yet | not yet | |
| Missing `docs/architecture/spec.md` is said once and `/crav1-existing-to-specs repos-only one-spec` offered | `crav1-design-architecture` | `crav1-design-architecture/references/flow.md` · 1.181.0 | none yet | not yet | |
| Facts versus ideas: confirmed specs, code, config are facts; a user-supplied file stays an idea until supported | `crav1-design-architecture` | `crav1-design-architecture/SKILL.md` · 1.181.0 | none yet | not yet | |
| Framing card: `yes` or `not-yet` on goal, scope and decision order; scope round asks what else to cover | `crav1-design-architecture` | `crav1-design-architecture/references/flow.md` · 1.189.0 | none yet | not yet | |
| Decisions marked `detail` are proposed only after every big decision is settled, skipped or dropped | `crav1-design-architecture` | `crav1-design-architecture/references/flow.md` · 1.189.0 | none yet | not yet | |
| Decision card: `choose-a`, `choose-b`, `choose-c`, `choose-mine`, `discuss`; recommended first; at most 4 options, one question | `crav1-design-architecture` | `crav1-design-architecture/references/options.md` · 1.189.0 | none yet | not yet | |
| Option shape: what changes, environments, cost, risks, fits drivers, reverses, overlaps; table for 3 or more wide options | `crav1-design-architecture` | `crav1-design-architecture/references/options.md` · 1.181.0 | none yet | not yet | |
| The user's own idea is its own option, `Your idea`, scored on the same drivers, never folded in | `crav1-design-architecture` | `crav1-design-architecture/references/options.md` · 1.181.0 | none yet | not yet | `add-my-idea`; an idea that is a requirement is routed to `/crav1-add-to-spec` |
| `ask-me` asks at most 3 multiple-choice questions about this decision, then re-shows it | `crav1-design-architecture` | `crav1-design-architecture/references/flow.md` · 1.181.0 | none yet | not yet | |
| `discuss` with no text shows likely talking points on a card, not an open question | `crav1-design-architecture` | `crav1-design-architecture/references/flow.md` · 1.189.0 | none yet | not yet | |
| `to-question` records an open question naming who has the fact or decides; `answer` closes it | `crav1-design-architecture` | `crav1-design-architecture/references/flow.md` · 1.181.0 | `v2/crav1_2/design.py` | ported (test_design_record.py::Word::test_answers_closes_an_open_question_and_an_unknown_one_is_refused) | Waiting line can name that person |
| `to-research` records a research question; ending may name `/crav1-show-or-ask-open-questions ask research <topic>` | `crav1-design-architecture` | `crav1-design-architecture/references/flow.md` · 1.181.0 | none yet | not yet | No `Pending:` mark in a spec |
| `skip-for-now` leaves the decision open | `crav1-design-architecture` | `crav1-design-architecture/references/flow.md` · 1.181.0 | none yet | not yet | |
| Empty free-text Other is asked again, never a yes or a no | `crav1-design-architecture` | `crav1-design-architecture/references/flow.md` · 1.189.0 | none yet | not yet | |
| `lean` saves options, recommendation and drivers; short driver names match listed drivers, no duplicates | `crav1-design-architecture` | `crav1-design-architecture/references/inputs.md` · 1.189.0 | none yet | not yet | |
| `settle` on a `choose-*` word writes a draft ADR (status `draft`, all options under Considered options) | `crav1-design-architecture` | `crav1-design-architecture/assets/adr.md` · 1.181.0 | `v2/crav1_2/design.py` | not yet | partial parallel only: 2.0 `sot/decisions.md` records decisions from sources, not designed options; partial: a settled choice is a `decision.made` event with the question, every option, the pick and the why (test_design_record.py::Word::test_decide_appends_one_line_with_a_minted_id), rendered in `sot/designs.md` as "<pick>, over <others>. Why: …" (test_design_status.py::Picture::test_designs_md_is_the_generated_record); no draft ADR file is written before go-ahead |
| `settle` updates the end state, adds a draft diagram with planned parts dashed and labelled `planned` | `crav1-design-architecture` | `crav1-design-architecture/references/flow.md` · 1.181.0 | none yet | not yet | |
| `settle` refreshes `compare.md` when the topic has more than one design; criteria scored `yes`, `partly`, `no` | `crav1-design-architecture` | `crav1-design-architecture/assets/compare.md` · 1.181.0 | none yet | not yet | |
| Reversing an accepted ADR, constraint, approval item or environment fact is a revisit and needs `--revisit-yes` after a separate yes | `crav1-design-architecture` | `crav1-design-architecture/SKILL.md` · 1.181.0 | `v2/crav1_2/design_goahead.py` | not yet | A reopened decision needs it even when the choice stays; partial: after a go-ahead, a new pick that reverses a gone-ahead decision is a go-ahead finding ("A reversal needs its own yes."), and the next go-ahead writes nothing until it is accepted (test_design_goahead.py::GoAhead::test_39_went_ahead_event_views_and_a_later_reversal); only for design decisions, not constraints, approval items or environment facts |
| `settle-preview` lists open decisions, recommends `one-by-one`, settles nothing; there is no settle batch | `crav1-design-architecture` | `crav1-design-architecture/references/flow.md` · 1.200.0 | none yet | not yet | Refuses when a decision names a person |
| A requirement that shows up is named and routed to `/crav1-add-to-spec <slice> <text>`, never designed | `crav1-design-architecture` | `crav1-design-architecture/SKILL.md` · 1.200.0 | none yet | not yet | |
| When a slice needs a UI design and an architecture design, `/crav1-design-ui` runs first | `crav1-design-architecture` | `crav1-design-architecture/SKILL.md` · 1.211.0 | none yet | not yet | |
| A rename writes the new title into `questions.md`, the diagram heading and the session in one write; former titles are kept, so answering, asking or settling by an old title still finds the decision | `crav1-design-architecture` | `crav1-design-architecture/references/session.md` · 1.226.0 | none yet | not yet | |
| After a decision the session does not recommend going on or stopping; it shows the session screen and waits; `discuss` with no text asks "What do you want to talk through?" | `crav1-design-architecture` | `crav1-design-architecture/references/flow.md` · 1.228.0 | none yet | not yet | |
| `settle` takes a bare letter: an exact name or label wins first, a unique start only when nothing matches exactly, and an ambiguous choice is refused with the full labels | `crav1-design-architecture` | `crav1-design-architecture/scripts/design_run.py` · 1.230.0 | none yet | not yet | |
| One draft ADR per decision: settling again rewrites it, a changed title renames the file and removes the old one (`adr_replaced`), and a settle that would overwrite another decision's ADR is refused | `crav1-design-architecture` | `crav1-design-architecture/scripts/design_run.py` · 1.230.0 | none yet | not yet | |

### C059: Go ahead with the chosen design

Review the chosen design, then copy its end state, stages, questions and ADRs into the architecture spec and `docs/system/adr/`.

1.x skills: `crav1-design-architecture`. Status: `partial`. 7 functions.

| Function | 1.x skill | 1.x source | 2.0 home | Status | Note |
| --- | --- | --- | --- | --- | --- |
| `go-ahead` first picks the chosen design when the topic has several, with `compare.md` scores | `crav1-design-architecture` | `crav1-design-architecture/references/go-ahead.md` · 1.181.0 | none yet | not yet | |
| Go-ahead review card: `fix` first or `accept` the findings; ordinary sessions do not run it | `crav1-design-architecture` | `crav1-design-architecture/references/go-ahead.md` · 1.181.0 | `v2/crav1_2/design_goahead.py` | ported (test_design_goahead.py::GoAhead::test_34_review_lists_each_finding_from_the_log_and_a_clean_topic_none) | Script `review` move |
| Go-ahead writes nothing without fixed or accepted findings (`--accept-findings`) | `crav1-design-architecture` | `crav1-design-architecture/references/go-ahead.md` · 1.181.0 | `v2/crav1_2/design_goahead.py` | ported (test_design_goahead.py::GoAhead::test_37_findings_and_no_accept_write_nothing) |  |
| Go-ahead copies end state and stages as one block under `## Decided, not built yet`, never under `## Confirmed` | `crav1-design-architecture` | `crav1-design-architecture/references/go-ahead.md` · 1.181.0 | `v2/crav1_2/design_goahead.py` | not yet | partial: `design go-ahead` writes the topic's end state as one block under `## Decided, not built yet`, never under `## Confirmed`, and a second run replaces it (test_design_goahead.py::GoAhead::test_35_the_block_goes_under_decided_never_confirmed_and_a_second_run_replaces_it); the stages inside the block are not asserted |
| Go-ahead copies open questions into the spec's `## Open questions`, with who has the fact | `crav1-design-architecture` | `crav1-design-architecture/references/go-ahead.md` · 1.181.0 | `v2/crav1_2/design_goahead.py` | ported (test_design_goahead.py::GoAhead::test_38_still_open_questions_land_in_open_questions_with_who) |  |
| Go-ahead copies the chosen design's draft ADRs as numbered `accepted` ADRs to `docs/system/adr/` or `docs/specs/<slug>/adr/` | `crav1-design-architecture` | `crav1-design-architecture/references/go-ahead.md` · 1.181.0 | `v2/crav1_2/design_goahead.py` | ported (test_design_goahead.py::GoAhead::test_36_one_adr_per_live_decision_numbering_supersede_and_reword) | `--slice <slug>` picks the slice |
| Go-ahead adds planned diagrams and small fixes list; marks the chosen design `chosen`, others `rejected` | `crav1-design-architecture` | `crav1-design-architecture/references/go-ahead.md` · 1.189.0 | none yet | not yet | Rejected designs keep draft ADRs in the sandbox |

### C060: Keep a design on its own branch, committed and caught up

Create and check the `design/<topic>` branch, merge the base in, commit the topic folder, and print the design ending.

1.x skills: `crav1-design-architecture`. Status: `not yet`. 13 functions.

| Function | 1.x skill | 1.x source | 2.0 home | Status | Note |
| --- | --- | --- | --- | --- | --- |
| Design branch `design/<topic>` is created or checked by `create`; linked topic cut from `design/<base>` | `crav1-design-architecture` | `crav1-design-architecture/SKILL.md` · 1.189.0 | none yet | not yet | |
| Move on the wrong branch refuses; `switch-branch --yes` card; refused on a dirty tree, naming paths | `crav1-design-architecture` | `crav1-design-architecture/references/flow.md` · 1.190.0 | none yet | not yet | |
| Design branch behind the default branch: yes card runs `branch-behind --yes` with `git merge --no-ff`, never a rebase; conflict names files | `crav1-design-architecture` | `crav1-design-architecture/references/flow.md` · 1.189.0 | none yet | not yet | Default branch found from `origin/HEAD`, else main, then master (1.191.0) |
| After a base topic change, one yes card merges `design/<base>` into each behind linked branch (`linked-behind`) | `crav1-design-architecture` | `crav1-design-architecture/references/flow.md` · 1.189.0 | none yet | not yet | A conflict stops on that branch and leaves the rest |
| Kit version check on `resume` and `create`: warn and offer `/crav1-update-kit`; branch kit behind main gets the merge card first | `crav1-design-architecture` | `crav1-design-architecture/references/flow.md` · 1.190.0 | none yet | not yet | |
| Commit card before the ending: `commit --topic <t> --yes` commits the topic folder as `Design <topic>: <message>` | `crav1-design-architecture` | `crav1-design-architecture/references/flow.md` · 1.190.0 | `v2/crav1_2/design.py` | not yet | `stop and commit` is a yes only when the skill says so; partial: `design commit <topic>` commits only the log and the design views as `design: <topic>, <n> decision(s), <n> note(s)`, then a record commit naming it as kit work, leaving other staged and untracked files alone (test_design_branches.py::OwnCommit::test_design_commit_holds_only_the_log_and_the_design_views); it runs only when the user asks, with no commit card before the ending |
| Writes before go-ahead stay inside the topic folder; no `Asked:` or `Pending:` in any spec; no commit, push, merge, tag, PR | `crav1-design-architecture` | `crav1-design-architecture/SKILL.md` · 1.181.0 | none yet | not yet | |
| Script owns folder format; input only through `--input` JSON; scratch input in temp folder, refused from `inputs/`; unknown keys refused | `crav1-design-architecture` | `crav1-design-architecture/references/inputs.md` · 1.190.0 | none yet | not yet | |
| Ending script: `ending --topic --input state.json` prints Waiting lines, `Uncommitted: N files.`, routable commands | `crav1-design-architecture` | `crav1-design-architecture/references/inputs.md` · 1.189.0 | none yet | not yet | |
| Ending after go-ahead names push then open PR, no planning step; after merge names `/crav1-tighten-spec <slug>` or `/crav1-plan-from-spec` | `crav1-design-architecture` | `crav1-design-architecture/SKILL.md` · 1.181.0 | `v2/crav1_2/design_goahead.py` | not yet | partial: the go-ahead ending is a Run next naming `git push -u origin HEAD` before `gh pr create` and no planning step (test_design_goahead.py::GoAhead::test_35_the_block_goes_under_decided_never_confirmed_and_a_second_run_replaces_it); there is no after-merge ending |
| Open design ending is a checkpoint plus status line and `Run next` with `/crav1-design-architecture <topic>`; no `Session ended` | `crav1-design-architecture` | `crav1-design-architecture/SKILL.md` · 1.200.0 | none yet | not yet | |
| The design footer has its own open-status section, the step and Park on their own lines, and a Run next listing the same commands as the session screen | `crav1-design-architecture` | `crav1-design-architecture/references/session.md` · 1.226.0 | none yet | not yet | |
| When a park or design commit leaves the branch ahead of its upstream, the screen and ending print one `Ahead:` line naming `git push` or `/crav1-finalize-commit commit-push` as optional; `commit` returns `ahead` | `crav1-design-architecture` | `crav1-design-architecture/references/session.md` · 1.230.0 | none yet | not yet | |

### C061: Review architecture with an independent critic

Separate requirements, decisions and hunches, check ADRs and diagrams, and list numbered issues for tighten-spec.

1.x skills: `crav1-review-architecture`. Status: `not yet`. 12 functions.

| Function | 1.x skill | 1.x source | 2.0 home | Status | Note |
| --- | --- | --- | --- | --- | --- |
| Parent immediately starts the `crav1-review-architecture-agent` subagent and never reviews in its own voice | `crav1-review-architecture` | `crav1-review-architecture/SKILL.md` | `v2/agents/` | not yet | 2.0 has a gap finder and a source extractor only; the gap finder compares notes with a spec and is not an architecture critic |
| Spec folder is the `@`-mentioned one, else the latest edited under `docs/specs/` (not `_template/`); several candidates ask which slug, then delegate | `crav1-review-architecture` | `crav1-review-architecture/SKILL.md` | none yet | not yet | |
| Subagent gets read-only paths: `spec.md`, `diagrams.md`, `adr/`, `export/` when present, plus the skill's `assets/` as the expected shape, not as the spec under review | `crav1-review-architecture` | `crav1-review-architecture/SKILL.md` | none yet | not yet | |
| Subagent separates requirement (observable behaviour) from decision (how) from hunch (unjustified preference) | `crav1-review-architecture` | `.cursor/agents/crav1-review-architecture-agent.md` | none yet | not yet | |
| Preserve-architecture applies only when a codebase is in context and the spec or an ADR does not change it | `crav1-review-architecture` | `.cursor/agents/crav1-review-architecture-agent.md` | none yet | not yet | |
| ADR rule: an ADR needs at least two real options at the same abstraction level; a preference with no alternative is not an ADR | `crav1-review-architecture` | `.cursor/agents/crav1-review-architecture-agent.md` | none yet | not yet | |
| Diagrams that do not match the spec are defects | `crav1-review-architecture` | `.cursor/agents/crav1-review-architecture-agent.md` | none yet | not yet | |
| Review shape: See, Hunches versus decisions (quoted), ADR gaps, Diagram gaps, Risks and trade-offs, up to 7 architecture Questions (multiple choice where possible) | `crav1-review-architecture` | `.cursor/agents/crav1-review-architecture-agent.md` | none yet | not yet | |
| Ends with numbered `Issues for /crav1-tighten-spec` (`I1`, `I2`...), one finding each, quoting the offending line, no single global patch recommendation | `crav1-review-architecture` | `crav1-review-architecture/SKILL.md` | none yet | not yet | |
| Shows the subagent's review, then one Run next with reason `the review's issues are not walked yet` above `/crav1-tighten-spec`; tightening is not started unless already asked | `crav1-review-architecture` | `crav1-review-architecture/SKILL.md` · 1.122.0 | `v2/crav1_2/scenarios.py` | not yet | partial: the 2.0 scenarios ending also names `/crav1-tighten-spec <slug>` but only after a convert card |
| No security review is named in the ending; architecture review stays a critique of design hunches | `crav1-review-architecture` | `crav1-review-architecture/SKILL.md` | none yet | not yet | decision 11: the skill text stands; the 1.x reference page that lists `/crav1-review-security` as an optional next is queued for a fix (see Queued 1.x fixes) |
| Writes nothing: no file edits and no application code | `crav1-review-architecture` | `crav1-review-architecture/SKILL.md` | none yet | not yet | |

### C062: Review security for the system, a spec or a change

Read trust, data and attack surface, show numbered findings with a plain check, and write them after one confirm.

1.x skills: `crav1-review-security`. Status: `not yet`. 24 functions.

| Function | 1.x skill | 1.x source | 2.0 home | Status | Note |
| --- | --- | --- | --- | --- | --- |
| Whole-system target: only when `docs/system/` describes the design; writes `docs/system/security.md` | `crav1-review-security` | `crav1-review-security/SKILL.md` · 1.4.0 | none yet | not yet | 2.0 has no review or security skills |
| One-spec target: a `docs/specs/<slug>/` whose `spec.md` describes the design; writes a Security section on it | `crav1-review-security` | `crav1-review-security/SKILL.md` · 1.4.0 | none yet | not yet | |
| Change target: a commit, range, branch diff or uncommitted work; Security section goes on the spec the change belongs to | `crav1-review-security` | `crav1-review-security/SKILL.md` · 1.4.0 | none yet | not yet | |
| A named or the only real target is taken without asking | `crav1-review-security` | `crav1-review-security/SKILL.md` · 1.4.0 | none yet | not yet | |
| Unclear target asks with options only, one per real target (system, each spec with title, the change by branch or commit subject); no typed path or slug | `crav1-review-security` | `crav1-review-security/SKILL.md` · 1.4.0 | none yet | not yet | Change offered only when a diff exists or one was named; default branch from `origin/HEAD` else `main` |
| A change that belongs to several design-describing specs asks which spec; to none stops and points at `/crav1-add-to-spec` or the creating command | `crav1-review-security` | `crav1-review-security/SKILL.md` · 1.4.0 | none yet | not yet | |
| Stops when architecture is missing; does not invent one, seed `docs/system/`, create a slug, or write `security.md` | `crav1-review-security` | `crav1-review-security/SKILL.md` · 1.4.0 | none yet | not yet | |
| Rule for when a spec or `docs/system/` counts as describing the design (a title or open questions alone do not; glossary alone does not) | `crav1-review-security` | `crav1-review-security/references/design-exists.md` · 1.95.1 | none yet | not yet | |
| When architecture is missing, points at one fitting starter (`/crav1-spark-to-spec`, `ideas-to-spec`, `bundle-to-specs`, `existing-to-specs`, `/crav1-add-to-spec`) without running it | `crav1-review-security` | `crav1-review-security/references/design-exists.md` · 1.95.1 | none yet | not yet | |
| Reads only trust, data and attack surface; code only where it is a security decision; no repo-wide vulnerability scan | `crav1-review-security` | `crav1-review-security/SKILL.md` · 1.4.0 | none yet | not yet | |
| Findings shown before any write, numbered `S1`, `S2` continuing after the highest `S#` in the target file | `crav1-review-security` | `crav1-review-security/SKILL.md` · 1.4.0 | none yet | not yet | |
| Each finding has What is wrong, If it stays, Decision, Check lines | `crav1-review-security` | `crav1-review-security/SKILL.md` · 1.4.0 | none yet | not yet | |
| Each finding marked `confirmed` (design, spec or code shows it) or `inferred` (a drawn connection, not yet an accepted fact) | `crav1-review-security` | `crav1-review-security/SKILL.md` · 1.4.0 | none yet | not yet | 2.0 SoT has a related fact versus assumption split, but for source notes, not risk findings |
| The check is a plain-language proof the risk is gone; no test code, no acceptance criteria, plan or tasks written | `crav1-review-security` | `crav1-review-security/SKILL.md` · 1.4.0 | none yet | not yet | |
| No exploit steps, payloads, attack procedures or request samples in findings | `crav1-review-security` | `crav1-review-security/SKILL.md` · 1.4.0 | none yet | not yet | |
| When no risk is supported, says so, writes nothing, asks nothing | `crav1-review-security` | `crav1-review-security/SKILL.md` · 1.4.0 | none yet | not yet | |
| One confirm: keep the list or edit it; an edit is the confirmation; no write before that reply | `crav1-review-security` | `crav1-review-security/SKILL.md` · 1.4.0 | none yet | not yet | |
| A struck finding is dropped; changed wording is what gets written; an unshown finding stays out; all dropped writes nothing | `crav1-review-security` | `crav1-review-security/SKILL.md` · 1.4.0 | none yet | not yet | |
| System pass writes `docs/system/security.md` from `assets/security.md` header, kept findings under `## Findings`; existing file gets only new findings appended | `crav1-review-security` | `crav1-review-security/assets/security.md` · 1.4.0 | none yet | not yet | |
| Feature or change pass adds `## Security` with its intro (from `assets/security-section.md`) then kept findings, appended without rewriting other sections | `crav1-review-security` | `crav1-review-security/assets/security-section.md` · 1.4.0 | none yet | not yet | |
| Kept findings written as `### S# — confirmed` or `### S# — inferred` with the same four lines and the same numbers | `crav1-review-security` | `crav1-review-security/SKILL.md` · 1.4.0 | none yet | not yet | |
| Writes in this chat with no worker; one pass writes only one of the two files; leaves plan, tasks, verify, diagrams, ADRs alone | `crav1-review-security` | `crav1-review-security/SKILL.md` · 1.4.0 | none yet | not yet | |
| Not a mode of `/crav1-review-architecture`; not run from spark, plan or verify | `crav1-review-security` | `crav1-review-security/SKILL.md` · 1.4.0 | none yet | not yet | |
| Output block: target, kept findings, file written; ending `Run next: nothing needed now.` plus Uncommitted line | `crav1-review-security` | `crav1-review-security/SKILL.md` · 1.122.0 | none yet | not yet | partial: `v2/crav1_2/slice_read.py` accepts `review-security` as an extra step name in `walk-progress.md`; nothing runs the review |

### C063: Decide whether a slice needs a UI and describe its screens

Say `no`, `unclear` or `yes` for a UI step, then write screens, states, UI checks and design tokens in Markdown, with an optional mock that must match.

1.x skills: `crav1-design-ui`. Status: `carried`. 23 functions.

| Function | 1.x skill | 1.x source | 2.0 home | Status | Note |
| --- | --- | --- | --- | --- | --- |
| `with-mock` word also writes a throwaway clickable HTML mock under `ui/mock/` | `crav1-design-ui` | `crav1-design-ui/SKILL.md` · 1.211.0 | none yet | carried | 2.0 has no design skills |
| `skip-mock` word: no HTML mock; visual stays in the Markdown (Salt, Mermaid, text art) | `crav1-design-ui` | `crav1-design-ui/SKILL.md` · 1.211.0 | none yet | carried |  |
| A run with no person in the chat writes nothing, prints status and stops; names `with-mock` and `skip-mock` when no word | `crav1-design-ui` | `crav1-design-ui/SKILL.md` · 1.211.0 | none yet | carried |  |
| Spec found from an @-mention or `resolve_spec.py`; several matches listed and stop; no name asks for the slug | `crav1-design-ui` | `crav1-design-ui/SKILL.md` · 1.211.0 | none yet | carried |  |
| `status` route: `ui` value `no`, `unclear` or `yes` read from `spec.md` and `ui/` files; writes nothing | `crav1-design-ui` | `crav1-design-ui/scripts/ui_screens.py` · 1.211.0 | none yet | carried |  |
| `ui: no` says `No UI step: <why>.`, writes nothing, ends with Run next `/crav1-plan-from-spec <slug>` | `crav1-design-ui` | `crav1-design-ui/SKILL.md` · 1.211.0 | none yet | carried |  |
| `unclear` card: `design` (recommended) or `no-ui` when the spec names a screen but has no `ui/` files and no `UI: none` line | `crav1-design-ui` | `crav1-design-ui/SKILL.md` · 1.211.0 | none yet | carried |  |
| `no-ui` writes one `UI: none (<reason>)` line under the spec title after a yes; the only write on that path | `crav1-design-ui` | `crav1-design-ui/SKILL.md` · 1.211.0 | none yet | carried |  |
| `yes` route lists each screen with state `approved`, `waiting`, `changed`, `new` or `removed` and why | `crav1-design-ui` | `crav1-design-ui/SKILL.md` · 1.211.0 | none yet | carried |  |
| Binary file already under `ui/` (image, PDF, design-tool file): named, stop before any write; user removes it, never the skill | `crav1-design-ui` | `crav1-design-ui/references/feedback.md` · 1.211.0 | none yet | carried | Offers to write the description in Markdown |
| Reads spec, `docs/system/` UI patterns, existing `ui/` files and, from `## In the code` paths, existing screens, components, theme | `crav1-design-ui` | `crav1-design-ui/SKILL.md` · 1.211.0 | none yet | carried | Existing patterns win over new ones |
| A requirement the spec does not state is named and routed to `/crav1-add-to-spec <slug> <text>`, not designed | `crav1-design-ui` | `crav1-design-ui/SKILL.md` · 1.211.0 | none yet | carried |  |
| Screens as `### <name> (S<n>)` with path or window; ids stable across renames, never reused | `crav1-design-ui` | `crav1-design-ui/references/files.md` · 1.211.0 | none yet | carried |  |
| Per screen at least empty, loading, error, full-of-data states plus the slice's own; applicable interactions | `crav1-design-ui` | `crav1-design-ui/references/files.md` · 1.211.0 | none yet | carried | Click, keyboard, zoom, pan, resize, dock |
| UI acceptance checks as yes/no lines with ids `(S<n>-C<n>)`; each state and interaction gets a check | `crav1-design-ui` | `crav1-design-ui/references/files.md` · 1.211.0 | none yet | carried | 2.0 scenarios are Given/When/Then for spec behaviour; they do not carry per-screen checks |
| `ui/design.md` holds look, tokens as one `yaml` block (colors, typography, spacing, radius), visual choice, layout per screen | `crav1-design-ui` | `crav1-design-ui/references/files.md` · 1.211.0 | none yet | carried | Templates in `assets/design.md` and `assets/experience.md` |
| Markdown is the source of truth; a disagreeing picture, Salt, Mermaid or mock is fixed to match and the disagreement is said | `crav1-design-ui` | `crav1-design-ui/SKILL.md` · 1.211.0 | none yet | carried |  |
| Visual card: suggest HTML mock, PlantUML Salt or Mermaid with a one-line reason; user confirms, changes or adds | `crav1-design-ui` | `crav1-design-ui/references/visuals.md` · 1.211.0 | none yet | carried | Text art only when none can be rendered |
| HTML mock rules: self-contained, no build, no network assets, token CSS variables; throwaway, never shipped, not a plan input | `crav1-design-ui` | `crav1-design-ui/references/visuals.md` · 1.211.0 | none yet | carried |  |
| Screenshot feedback is read only to understand; what it shows is written as text; never stored in the repo | `crav1-design-ui` | `crav1-design-ui/references/feedback.md` · 1.211.0 | none yet | carried | Asks once which stands when screenshot and Markdown disagree |
| Walk opens design-ui before the plan when the slice has a UI and records `- Extra: design-ui` | `crav1-design-ui` | `crav1-design-ui/SKILL.md` · 1.211.0 | none yet | carried | partial: `v2/crav1_2/slice_read.py` accepts `design-ui` as an extra step name when parsing `walk-progress.md`; nothing runs it |
| Refuses application code; no binary under `docs/specs/`; no screenshot or pixel comparison; no commit | `crav1-design-ui` | `crav1-design-ui/SKILL.md` · 1.211.0 | none yet | carried |  |
| Runs before `/crav1-design-architecture` when a slice needs both | `crav1-design-ui` | `crav1-design-ui/SKILL.md` · 1.211.0 | none yet | carried |  |

### C064: Get screens signed off and plan only signed-off screens

Track each screen's sign-off, clear it on a material change, stop planning a UI slice with no sign-off, and give each signed-off UI check a task.

1.x skills: `crav1-design-ui`, `crav1-plan-from-spec`. Status: `carried`. 16 functions.

| Function | 1.x skill | 1.x source | 2.0 home | Status | Note |
| --- | --- | --- | --- | --- | --- |
| Signer asked in the same batch as the visual card when the spec names none | `crav1-design-ui` | `crav1-design-ui/SKILL.md` · 1.211.0 | none yet | carried |  |
| `sync` without `--yes` previews: new screen gets its own item, material change clears the yes, typo keeps it, each with a reason | `crav1-design-ui` | `crav1-design-ui/references/sign-off.md` · 1.211.0 | none yet | carried |  |
| One closing yes for files, visual and `sync` lines; then `sync --yes` writes items, `Screen:` marks and `Cleared:` lines in `spec.md` | `crav1-design-ui` | `crav1-design-ui/SKILL.md` · 1.211.0 | none yet | carried | Goes through `approval_needed.py add_item`; 2.0 has no approval-item writer |
| Material change (layout, states, interactions, checks, name, path) appends `Cleared: <date>, material change: <why>`; the older `Approved:` stops counting | `crav1-design-ui` | `crav1-design-ui/references/sign-off.md` · 1.211.0 | none yet | carried |  |
| Never writes `Approved:`; the yes is recorded by `/crav1-record-approval` | `crav1-design-ui` | `crav1-design-ui/SKILL.md` · 1.211.0 | none yet | carried |  |
| `gate` stops `/crav1-plan-from-spec` before `plan.md` and `tasks.md` in a UI slice with no signed-off screen; plan covers only signed-off screens | `crav1-design-ui` | `crav1-design-ui/references/sign-off.md` · 1.211.0 | none yet | carried | 2.0 ready check reads Approval items generally but has no UI gate |
| `touches` warns when a change touches a signed-off screen; `trace` lists UI checks with no task | `crav1-design-ui` | `crav1-design-ui/scripts/ui_screens.py` · 1.211.0 | none yet | carried | UI checks trace into `tasks.md` as `(verify: ui — <check>) (spec: ui/experience.md S<n>-C<n>)` |
| Ending: label `Record each screen's yes ...` above `/crav1-record-approval`, or `Write the plan for the signed-off screens:` above `/crav1-plan-from-spec <slug>` when all signed off; Uncommitted line | `crav1-design-ui` | `crav1-design-ui/SKILL.md` · 1.211.0 | none yet | carried |  |
| UI gate runs `ui_screens.py gate --root <spec-folder> --text` before any file and shows its lines as printed; writes nothing itself | `crav1-plan-from-spec` | `crav1-plan-from-spec/references/ui-gate.md` · 1.211.0 | none yet | carried |  |
| UI gate: a `UI: none` line or a spec naming no screen with no `ui/` folder means no UI step | `crav1-plan-from-spec` | `crav1-plan-from-spec/references/ui-gate.md` · 1.211.0 | none yet | carried |  |
| UI gate: a UI slice with no signed-off screen, an unclear UI or a binary under `ui/` stops with no `plan.md` or `tasks.md` and the printed Run next naming `/crav1-design-ui` and `/crav1-record-approval` | `crav1-plan-from-spec` | `crav1-plan-from-spec/references/ui-gate.md` · 1.211.0 | none yet | carried |  |
| UI gate: a `Cleared:` mark or a material change since the yes counts as no yes; a typo keeps the yes | `crav1-plan-from-spec` | `crav1-plan-from-spec/references/ui-gate.md` · 1.211.0 | none yet | carried |  |
| Plan covers only signed-off screens; a screen still waiting for its yes gets no task and is listed under Risks as waiting for sign-off | `crav1-plan-from-spec` | `crav1-plan-from-spec/references/ui-gate.md` · 1.211.0 | none yet | carried |  |
| Reads `ui/design.md` and `ui/experience.md` for signed-off screens; never reads `ui/mock/` | `crav1-plan-from-spec` | `crav1-plan-from-spec/references/ui-gate.md` · 1.211.0 | none yet | carried |  |
| Each UI check `(S<n>-C<n>)` maps to a task `(verify: ui — <named check>) (spec: ui/experience.md S<n>-C<n>)`, or `browser`; no screenshot or pixel comparison | `crav1-plan-from-spec` | `crav1-plan-from-spec/references/ui-gate.md` · 1.211.0 | none yet | carried |  |
| After `tasks.md`, `ui_screens.py trace --root` is run and every `UI checks with no task` and `Tasks for screens with no yes` line is fixed before the recap | `crav1-plan-from-spec` | `crav1-plan-from-spec/references/ui-gate.md` · 1.211.0 | none yet | carried |  |

### C065: Model data for an area with scope, gap questions and staged approvals

Read the docs first, confirm scope, ask gap questions, approve the business model and then the physical design, and link the model from the spec.

1.x skills: `crav1-model-data`. Status: `carried`. 25 functions.

| Function | 1.x skill | 1.x source | 2.0 home | Status | Note |
| --- | --- | --- | --- | --- | --- |
| No flow word asks a card: manual flow (recommended) or auto flow | `crav1-model-data` | `crav1-model-data/SKILL.md` · 1.118.0 | none yet | carried | 2.0 has no design or data-model skills |
| `manual-flow` word, optional scope value after it; confirms scope, business model, physical design in turn | `crav1-model-data` | `crav1-model-data/references/manual-flow.md` · 1.118.0 | none yet | carried |  |
| `auto-flow` word, optional scope value; runs recorded steps after a budget approval | `crav1-model-data` | `crav1-model-data/references/auto-flow.md` · 1.118.0 | none yet | carried |  |
| A headless run with no flow word stops and names the two words; does not guess | `crav1-model-data` | `crav1-model-data/SKILL.md` · 1.118.0 | none yet | carried |  |
| Reads the project's docs and specs first; no fixed questionnaire, no medallion or warehouse default | `crav1-model-data` | `crav1-model-data/references/common.md` · 1.118.0 | none yet | carried |  |
| `discover --root <repo>` lists candidate specs, why each is in or out of the area view, and the platform view | `crav1-model-data` | `crav1-model-data/references/common.md` · 1.118.0 | none yet | carried | Skips `_template` and retired specs; scope matched by words |
| Discovered scope is never confirmed: `scope_confirmed` false, `default_view` null; area and platform views both stay | `crav1-model-data` | `crav1-model-data/references/common.md` · 1.118.0 | none yet | carried |  |
| A given scope does not widen what is read; excluded specs are not opened to complete the platform view | `crav1-model-data` | `crav1-model-data/references/common.md` · 1.118.0 | none yet | carried |  |
| Starting notes and a saved conversation summary are context, not requirements | `crav1-model-data` | `crav1-model-data/references/common.md` · 1.118.0 | none yet | carried |  |
| `init` creates `docs/data-model/<model>/` with index, `confirmed.md`, `proposed.md`, `questions.md`, `comparisons.md`, `sources.md`; refuses an existing folder | `crav1-model-data` | `crav1-model-data/references/inputs.md` · 1.118.0 | none yet | carried |  |
| Manual card 1: is this scope right; `propose-scope` records a candidate; `confirm-scope --yes` only after a yes | `crav1-model-data` | `crav1-model-data/references/manual-flow.md` · 1.118.0 | none yet | carried | A missing scope is not a silent yes |
| Manual card 2: one batch of gap questions the docs do not answer, then the recommendation | `crav1-model-data` | `crav1-model-data/references/manual-flow.md` · 1.118.0 | none yet | carried |  |
| Manual card 3: approve the business model and the current revision; physical design not recorded before it | `crav1-model-data` | `crav1-model-data/references/manual-flow.md` · 1.118.0 | none yet | carried |  |
| Manual card 4: approve `physical-design` and that revision only; a business approval is not this yes | `crav1-model-data` | `crav1-model-data/references/manual-flow.md` · 1.118.0 | none yet | carried |  |
| Manual card 5: closing yes only for the `Data model:` spec link line, listed before the yes | `crav1-model-data` | `crav1-model-data/references/manual-flow.md` · 1.118.0 | none yet | carried |  |
| Tie stops for the user; `user_chose` recorded only after the user picks; never set by auto | `crav1-model-data` | `crav1-model-data/references/manual-flow.md` · 1.118.0 | none yet | carried |  |
| `approve` needs stage, exact revision, date and `--yes`; appends one `Approved: <stage> r<n>, <date>` snapshot to `confirmed.md` | `crav1-model-data` | `crav1-model-data/references/common.md` · 1.118.0 | none yet | carried |  |
| `approve` refuses: conditional, held, tie or unknown-evidence decisions; open blocking question; no concise transition; example gaps | `crav1-model-data` | `crav1-model-data/scripts/model_run.py` · 1.118.0 | none yet | carried |  |
| Physical approval refused without a business-model approval; earlier snapshots stay | `crav1-model-data` | `crav1-model-data/scripts/model_run.py` · 1.118.0 | none yet | carried |  |
| Confirmed text is append-only; last confirmed text stays until a new approval | `crav1-model-data` | `crav1-model-data/SKILL.md` · 1.118.0 | none yet | carried |  |
| `revise` records new text for a decision, example, question or diagram, keeps old text in `history.md`, resets item to proposed | `crav1-model-data` | `crav1-model-data/references/inputs.md` · 1.121.0 | none yet | carried | A question stays open |
| A hand edit of a model file is refused (content hash check) until redone with `revise` | `crav1-model-data` | `crav1-model-data/references/common.md` · 1.121.0 | none yet | carried |  |
| `link-line --name <model>` prints `Data model: docs/data-model/<model>/`; only that line may be added to a spec after a yes | `crav1-model-data` | `crav1-model-data/SKILL.md` · 1.118.0 | none yet | carried |  |
| Offers, not actions: schema or migration code, detailed migration plan, spec edits through `/crav1-add-to-spec` | `crav1-model-data` | `crav1-model-data/references/common.md` · 1.118.0 | none yet | carried |  |
| Ending: `Run next` names `/crav1-what-do-we-know-about-this report-data-model-full <model>` only when the review was asked for, else nothing needed; no add-to-spec; Uncommitted line | `crav1-model-data` | `crav1-model-data/SKILL.md` · 1.122.0 | none yet | carried |  |

### C066: Record data model decisions with evidence, checks and drift

Keep evidence, fit and approval apart, catch common modelling mistakes with examples, pin sources and find drift.

1.x skills: `crav1-model-data`. Status: `carried`. 24 functions.

| Function | 1.x skill | 1.x source | 2.0 home | Status | Note |
| --- | --- | --- | --- | --- | --- |
| Retain, targeted changes or redesign: existing model judged against the business need first | `crav1-model-data` | `crav1-model-data/references/common.md` · 1.118.0 | none yet | carried | Poor documentation alone is not a reason to redesign (script refuses `retain-fit`) |
| `recommend` checks gates: tie has no best fit, open gap stays provisional or held, unknown feasibility is not exclusion | `crav1-model-data` | `crav1-model-data/references/inputs.md` · 1.118.0 | none yet | carried |  |
| A confirmed decision on an axis stays in force; revisit allowed; `overrides_binding` rejected | `crav1-model-data` | `crav1-model-data/references/common.md` · 1.118.0 | none yet | carried |  |
| Requirement evidence, candidate fit and approval kept as three separate labels | `crav1-model-data` | `crav1-model-data/references/common.md` · 1.118.0 | none yet | carried |  |
| Layers, architecture, modeling method and ownership treated as separate axes | `crav1-model-data` | `crav1-model-data/references/common.md` · 1.118.0 | none yet | carried |  |
| `decide` records a business-model or physical-design decision with evidence, requirement, fit, outcome, sources, depends; duplicate id refused | `crav1-model-data` | `crav1-model-data/references/inputs.md` · 1.118.0 | none yet | carried |  |
| Inferred entities, rules and relationships carry `evidence: inference`, never described as documented | `crav1-model-data` | `crav1-model-data/references/common.md` · 1.118.0 | none yet | carried |  |
| `example --kind double-count` catches two grains added together | `crav1-model-data` | `crav1-model-data/references/common.md` · 1.118.0 | none yet | carried |  |
| `example --kind history-window` catches a short retained window asked to cover a longer period; unknown other-source coverage is an open question | `crav1-model-data` | `crav1-model-data/references/common.md` · 1.121.0 | none yet | carried |  |
| `example --kind schema-not-disproof` treats missing history columns as unknown feasibility | `crav1-model-data` | `crav1-model-data/references/common.md` · 1.118.0 | none yet | carried |  |
| `example --kind correction` blocks physical approval when restatement or void meaning is missing | `crav1-model-data` | `crav1-model-data/references/common.md` · 1.118.0 | none yet | carried |  |
| `example --kind views` and `views` record area and platform obligations; a local obligation is not promoted platform-wide | `crav1-model-data` | `crav1-model-data/references/common.md` · 1.118.0 | none yet | carried |  |
| `question` records an unanswered question with affected spec, provider, blocks; kept in `questions.md`, not copied to specs | `crav1-model-data` | `crav1-model-data/references/common.md` · 1.118.0 | none yet | carried |  |
| `diagram` stores one ER diagram and one labelled flowchart from Mermaid source; unsupported diagram types fail | `crav1-model-data` | `crav1-model-data/references/diagrams.md` · 1.118.0 | none yet | carried | Only `erDiagram` and `flowchart` LR or TD |
| Diagram rules: name the view in the caption, say what arrows mean, no claim of UML or method conformance | `crav1-model-data` | `crav1-model-data/references/diagrams.md` · 1.118.0 | none yet | carried |  |
| `transition --kind concise` covers data, history, consumers and coexistence; `none` blocks physical approval; detailed plan only offered | `crav1-model-data` | `crav1-model-data/references/common.md` · 1.118.0 | none yet | carried |  |
| Physical design written for a non-data-scientist: what to build and why, types, keys, grain after business meaning is confirmed | `crav1-model-data` | `crav1-model-data/references/common.md` · 1.118.0 | none yet | carried |  |
| `pin` records each relied-on source by path and content hash against named decisions | `crav1-model-data` | `crav1-model-data/references/common.md` · 1.118.0 | none yet | carried |  |
| `drift` compares pinned hashes and finds internal contradictions (two grains for one measure, tie versus lean on an axis); read only | `crav1-model-data` | `crav1-model-data/references/common.md` · 1.121.0 | none yet | carried | Reports what it checked, never claims nothing drifted anywhere |
| `note-drift` marks affected proposed decisions and their dependants for review; leaves `confirmed.md` alone | `crav1-model-data` | `crav1-model-data/references/common.md` · 1.118.0 | none yet | carried |  |
| On resume run `drift` first and revisit only affected decisions | `crav1-model-data` | `crav1-model-data/references/common.md` · 1.118.0 | none yet | carried |  |
| `report` writes an immutable review snapshot (`reviews/<version>/report.md` and `report.pdf`) with diagrams drawn; model unchanged | `crav1-model-data` | `crav1-model-data/scripts/model_run.py` · 1.118.0 | none yet | carried | Entered through `/crav1-what-do-we-know-about-this report-data-model-full`; PDF fails if a diagram has no Mermaid source |
| PDF diagrams wrap into rows, wide ones get a landscape page or numbered parts, titled by diagram id | `crav1-model-data` | `crav1-model-data/references/diagrams.md` · 1.121.0 | none yet | carried |  |
| `feedback` appends a review comment as a proposed revision; export and `confirmed.md` unchanged | `crav1-model-data` | `crav1-model-data/references/common.md` · 1.118.0 | none yet | carried | Comments are not approval |

### C067: Model data automatically within a time and pass budget

Run proposal passes under a budget, stop on stable, stall, cycle, time or passes, and never approve on its own.

1.x skills: `crav1-model-data`. Status: `carried`. 13 functions.

| Function | 1.x skill | 1.x source | 2.0 home | Status | Note |
| --- | --- | --- | --- | --- | --- |
| Auto budget card: 20 minutes and 5 shared correction passes, user may change; never reused from an earlier run | `crav1-model-data` | `crav1-model-data/references/auto-flow.md` · 1.118.0 | none yet | carried |  |
| A headless auto run that does not name the budget stops and shows 20 and 5 | `crav1-model-data` | `crav1-model-data/references/auto-flow.md` · 1.118.0 | none yet | carried |  |
| `auto-begin --minutes --passes` opens a run; script reads its own clock; no watcher after it | `crav1-model-data` | `crav1-model-data/references/auto-flow.md` · 1.118.0 | none yet | carried |  |
| Open auto run rejects `approve --yes` and `confirm-scope --yes`; `propose-scope` allowed; `user_chose` not set | `crav1-model-data` | `crav1-model-data/references/auto-flow.md` · 1.118.0 | none yet | carried |  |
| Auto records physical detail only as conditional, not implementable, depending on `business-model` | `crav1-model-data` | `crav1-model-data/references/auto-flow.md` · 1.118.0 | none yet | carried |  |
| `auto-baseline` records the first proposal without using a correction pass | `crav1-model-data` | `crav1-model-data/references/auto-flow.md` · 1.121.0 | none yet | carried | First `auto-pass` before a baseline is the baseline |
| `auto-pass` records a pass with fingerprint, unresolved count, progress yes or no, text file | `crav1-model-data` | `crav1-model-data/references/auto-flow.md` · 1.118.0 | none yet | carried | Rewording is `--progress no`; text match is a heuristic and said so |
| Auto stops: `stable`, `stall`, `cycle`, `time`, `passes`; time checked at pass record, not mid-pass | `crav1-model-data` | `crav1-model-data/references/auto-flow.md` · 1.118.0 | none yet | carried |  |
| `time` or `passes` stop writes `checkpoint.md` and does not apply that pass | `crav1-model-data` | `crav1-model-data/references/auto-flow.md` · 1.118.0 | none yet | carried |  |
| `revise` during an open auto run stays inside the current pass | `crav1-model-data` | `crav1-model-data/references/auto-flow.md` · 1.121.0 | none yet | carried |  |
| `auto-finish` runs drift; a stable result with material drift or inconsistency is not finished while passes remain | `crav1-model-data` | `crav1-model-data/references/auto-flow.md` · 1.118.0 | none yet | carried |  |
| On any auto stop say what is unfinished, what is conditional, that confirmed model is unchanged | `crav1-model-data` | `crav1-model-data/references/auto-flow.md` · 1.118.0 | none yet | carried |  |
| A later `auto-flow` is a new invocation: budget shown again, new count, drift first | `crav1-model-data` | `crav1-model-data/references/auto-flow.md` · 1.118.0 | none yet | carried |  |

### C068: Check that a spec is ready to plan

Stop without a primary user, v0 and non-goals or with blocking questions, list stale research, and refuse code.

1.x skills: `crav1-plan-from-spec`. Status: `not yet`. 10 functions.

| Function | 1.x skill | 1.x source | 2.0 home | Status | Note |
| --- | --- | --- | --- | --- | --- |
| Spec is the `@`-mentioned one, else the latest edited under `docs/specs/` (not `_template/`); several candidates ask which slug | `crav1-plan-from-spec` | `crav1-plan-from-spec/SKILL.md` | `v2/skills/crav1-2-ready-check/SKILL.md` | not yet | partial: 2.0 takes a slug word and lists `docs/specs/` folders with a `tasks.md` when none is given |
| Reads `spec.md` plus `diagrams.md`, `adr/`, `export/`; the spec is the source of truth and a contradicting export or diagram stops with a pointer to tighten-spec or export-spec | `crav1-plan-from-spec` | `crav1-plan-from-spec/SKILL.md` | none yet | not yet | |
| Gate: not ready without a primary user, v0 versus later and non-goals; missing happy, fail or empty path; acceptance not yes/no; says which gate failed and writes no fake plan | `crav1-plan-from-spec` | `crav1-plan-from-spec/SKILL.md` | none yet | not yet | |
| Gate: open questions that block the demo with no keep-open-and-plan-around path send the user to tighten-spec or resolve-open-questions | `crav1-plan-from-spec` | `crav1-plan-from-spec/SKILL.md` | `v2/skills/crav1-2-ready-check/SKILL.md` | not yet | partial: the 2.0 ready check lists blocking questions read-only but gates nothing |
| Ready with leftovers: each kept-open question that does not block a first demo becomes its own entry under `## Risks`; no question about parking, keeping or answering it | `crav1-plan-from-spec` | `crav1-plan-from-spec/SKILL.md` · 1.87.0 | none yet | not yet | |
| Stale research (`Stale since` under `## Research findings`, or a stale note block) is listed under Risks; it does not fail the gate and the mark is not cleared | `crav1-plan-from-spec` | `crav1-plan-from-spec/SKILL.md` | none yet | not yet | |
| Two architecture shapes still fit (ADR `proposed`, no constraint): asks at most 3 multiple-choice questions and picks no unaccepted stack | `crav1-plan-from-spec` | `crav1-plan-from-spec/SKILL.md` | none yet | not yet | |
| A parked spec is skipped with `skipped: <slug> (parked)` and `/crav1-retire-spec un-park docs/specs/<slug>/`; retired specs and `Moved:` pointers are skipped | `crav1-plan-from-spec` | `crav1-plan-from-spec/references/parked.md` · 1.60.0 | none yet | not yet | |
| Refuses application code (no feature files, refactors or scaffolds); a request to build is told to start a new chat with the plan | `crav1-plan-from-spec` | `crav1-plan-from-spec/SKILL.md` | none yet | not yet | |
| Does not use the host plan UI as a substitute for the files, does not invent endpoints, entities, screens or a performance goal, and does not run review-security, review-pr or suggest-tests | `crav1-plan-from-spec` | `crav1-plan-from-spec/SKILL.md` | none yet | not yet | |

### C069: Plan around pieces that are already built

Read the work branches without checkout, mark pieces already there, and offer finish, add a test or leave for each built piece.

1.x skills: `crav1-plan-from-spec`. Status: `not yet`. 12 functions.

| Function | 1.x skill | 1.x source | 2.0 home | Status | Note |
| --- | --- | --- | --- | --- | --- |
| Built pieces step is skipped when the spec has no code behind it | `crav1-plan-from-spec` | `crav1-plan-from-spec/references/built-pieces.md` · 1.159.0 | none yet | not yet | |
| Built pieces uses the same repo and branch test as tighten-spec: the spec's Match, `Synced at` or other line, never the open checkout or `repos.md` | `crav1-plan-from-spec` | `crav1-plan-from-spec/references/built-pieces.md` | none yet | not yet | |
| Built pieces reads every work branch without checkout, from refs on disk, never fetching; a piece only on an unmerged branch is `only on <branch>, not merged`; another repo is read from `../<repo>` | `crav1-plan-from-spec` | `crav1-plan-from-spec/references/built-pieces.md` · 1.64.0 | none yet | not yet | |
| A different open repo, an unlisted branch or a stub stops the read and names the right ones; the open tree is not read | `crav1-plan-from-spec` | `crav1-plan-from-spec/references/built-pieces.md` | none yet | not yet | |
| Spec names no branch: stop and ask which branch has the code (options are the listed branches); the branch is not written onto the spec | `crav1-plan-from-spec` | `crav1-plan-from-spec/references/built-pieces.md` | none yet | not yet | |
| A spec too thin for the read (partial, `done`, or `## In the code` without repo or paths) stops and names add-to-spec or existing-to-specs; no task is written | `crav1-plan-from-spec` | `crav1-plan-from-spec/references/built-pieces.md` | none yet | not yet | |
| A built piece that already matches v0 is marked `already there`, is not a choice, and gets no rebuild task | `crav1-plan-from-spec` | `crav1-plan-from-spec/references/built-pieces.md` | none yet | not yet | |
| Built piece choice A `Finish the gap`: a task for the gap only | `crav1-plan-from-spec` | `crav1-plan-from-spec/references/built-pieces.md` | none yet | not yet | |
| Built piece choice B `Add a verify test`: a task testing what is already there; the feature does not change | `crav1-plan-from-spec` | `crav1-plan-from-spec/references/built-pieces.md` | none yet | not yet | |
| Built piece choice C `Leave it`: no task; one `Left as committed: <piece>.` line under `## Left as committed`; a later run does not offer it again unless asked | `crav1-plan-from-spec` | `crav1-plan-from-spec/references/write.md` · 1.32.0 | none yet | not yet | |
| A spec-versus-code disagreement is its own line with the same three choices, before any task; answers may be one line or a batch (`auth A, export C`); unanswered lines block writing | `crav1-plan-from-spec` | `crav1-plan-from-spec/references/built-pieces.md` | none yet | not yet | |
| Sub-branch: a task may name `(branch: feat/orders-capacity-t3)` only when asked or already listed; never invented | `crav1-plan-from-spec` | `crav1-plan-from-spec/references/built-pieces.md` · 1.68.0 | none yet | not yet | |

### C070: Write `plan.md` and `tasks.md` with a trace, then recap

Write constraints, approach, files, a requirements trace, risks and one task line per piece of work, then recap what was written and name the next step.

1.x skills: `crav1-plan-from-spec`. Status: `not yet`. 25 functions.

| Function | 1.x skill | 1.x source | 2.0 home | Status | Note |
| --- | --- | --- | --- | --- | --- |
| Writes only `plan.md` and `tasks.md`; existing `export/openspec/design.md` and `tasks.md` are updated to match; no full OpenSpec tree unless export-spec asked | `crav1-plan-from-spec` | `crav1-plan-from-spec/SKILL.md` | none yet | not yet | |
| `plan.md` Constraints from spec constraints and accepted ADRs only; Approach as ordered v0 steps referencing diagrams | `crav1-plan-from-spec` | `crav1-plan-from-spec/references/write.md` · 1.159.0 | none yet | not yet | |
| `plan.md` Files likely touched: real paths when a repo exists, else proposed paths marked `(proposed)` | `crav1-plan-from-spec` | `crav1-plan-from-spec/references/write.md` | none yet | not yet | |
| `plan.md` Requirements trace table: acceptance or REQ id to task ids | `crav1-plan-from-spec` | `crav1-plan-from-spec/references/write.md` | `v2/skills/crav1-2-ready-check/SKILL.md` | not yet | partial: 2.0 reads scenario ids from the spec (test_ready_check.py::ScenarioHook::test_lists_scenarios_the_parser_found) but writes no trace |
| `plan.md` Risks (one per kept-open question and stale finding), Out of scope (non-goals) and Left as committed | `crav1-plan-from-spec` | `crav1-plan-from-spec/references/write.md` | none yet | not yet | |
| The `Reviewed:` header line is not written by plan-from-spec; only review-plan writes it and tighten-plan lowers it | `crav1-plan-from-spec` | `crav1-plan-from-spec/assets/plan.md` · 1.54.0 | `v2/crav1_2/slice_read.py` | not yet | partial: the 2.0 ready check reads `Reviewed: <date>, P# open: <n>` and warns (test_ready_check.py::Parity::test_order_problems has an open-review plan) but writes none |
| `tasks.md` line format `- [ ] T1: <what> (verify: <kind> — <named check>) (spec: <REQ or acceptance>)`, each task independently testable and mapped to an acceptance line, REQ or security check | `crav1-plan-from-spec` | `crav1-plan-from-spec/references/write.md` | `v2/crav1_2/slice_read.py` | not yet | partial: 2.0 parses task lines for the ready check but writes none |
| Every v0 acceptance line maps to a task, a `covered by T#`, `already there` or `left as committed`; no task is "and also the rest of the app" | `crav1-plan-from-spec` | `crav1-plan-from-spec/references/write.md` | none yet | not yet | |
| Tasks ordered so each can be verified before the next depends on it | `crav1-plan-from-spec` | `crav1-plan-from-spec/references/write.md` | none yet | not yet | |
| `(branch: <name>)` after `(verify:)`, `(spec:)`, `(after:)` on a task that finishes or tests a piece found on one work branch; repo-prefixed when the spec spans repos | `crav1-plan-from-spec` | `crav1-plan-from-spec/references/write.md` · 1.64.0 | none yet | not yet | |
| Optional build map marks: `(step: 1)` links a task to an Approach step; `(map: feat/cancel-refund)` puts it on another branch; never invented for the default | `crav1-plan-from-spec` | `crav1-plan-from-spec/references/write.md` · 1.128.0 | `v2/crav1_2/branch_map.py` | not yet | partial: 2.0 reads `(map:)` for branch grouping but writes none |
| Host setting with no repo file becomes its own `(host setup)` task whose verify is the script's `check` part; pipeline YAML and IaC stay ordinary tasks; a secret is a manual task with no value | `crav1-plan-from-spec` | `crav1-plan-from-spec/references/write.md` · 1.115.0 | none yet | not yet | |
| Rerun housekeeping (Risks wording for a merged PR, Trace shas, code-read header lines, stale Linter line, build-map refresh) is applied with no card and one line | `crav1-plan-from-spec` | `crav1-plan-from-spec/references/write.md` · 1.197.0 | none yet | not yet | |
| Recap command `plan_check.py recap --root --branch <current branch> --facts <file> [--uncommitted <n>]` prints every recap line as-is; the agent adds no line and no second `Next` | `crav1-plan-from-spec` | `crav1-plan-from-spec/scripts/plan_check.py` · 1.159.0 | `v2/crav1_2/ending.py` | not yet | partial: 2.0 endings are engine-printed text with one `Run next:` block, for 2.0 skills only |
| Recap facts file JSON: `built_pieces` (piece, choice), `branch_read`, `security_unmapped`, `stale_checked` | `crav1-plan-from-spec` | `crav1-plan-from-spec/scripts/plan_check.py` · 1.159.0 | none yet | not yet | |
| Recap lists paths written, task count, and acceptance lines no task matched by wording; each is compared by meaning first and a covering task fixes the trace row without asking | `crav1-plan-from-spec` | `crav1-plan-from-spec/references/recap.md` · 1.159.0 | none yet | not yet | |
| Spec ids such as `AC-1` on acceptance lines and trace rows make the match exact; suggested, never required | `crav1-plan-from-spec` | `crav1-plan-from-spec/references/recap.md` · 1.159.0 | `v2/skills/crav1-2-scenarios/SKILL.md` | not yet | partial: 2.0 scenarios carry stable ids `AC1`, `AC2` |
| Recap lines for each built piece with its choice, the branch read, verify notes with no kind, kept security checks with no task (must be none) | `crav1-plan-from-spec` | `crav1-plan-from-spec/references/recap.md` · 1.159.0 | none yet | not yet | |
| Recap lists kept-open questions parked as risks with their `Blocks:` lines, each approval item, and each stale research finding or that none was stale | `crav1-plan-from-spec` | `crav1-plan-from-spec/references/recap.md` · 1.159.0 | none yet | not yet | |
| Recap states that the named checks are gated by `/crav1-verify-build-against-spec`, which is not run here, and prints the linter line | `crav1-plan-from-spec` | `crav1-plan-from-spec/references/recap.md` · 1.159.0 | none yet | not yet | |
| Run next on a `spec/<slug>` branch: `Open the pull request, since this specify-only branch is not on the default branch yet:` above `/crav1-open-pr <slug>` | `crav1-plan-from-spec` | `crav1-plan-from-spec/references/recap.md` · 1.176.0 | none yet | not yet | |
| Run next on any other branch: `Review the plan, which is written and not reviewed yet:` above `/crav1-review-plan <slug>`; with no linter, build is not named | `crav1-plan-from-spec` | `crav1-plan-from-spec/references/recap.md` · 1.176.0 | none yet | not yet | |
| Uncommitted line is added when files changed and are not committed | `crav1-plan-from-spec` | `crav1-plan-from-spec/references/recap.md` | none yet | not yet | |
| Plan Constraints and Risks name the spec line by its label or first words and say only what the plan does about it; the plan lint flags a plan line that copies most of a spec constraint | `crav1-plan-from-spec` | `crav1-plan-from-spec/references/write.md` · 1.226.0 | none yet | not yet | |
| When an answered open question links a note, the plan reads only its How, Cost and Rollout sections and puts them under the matching task, which names the note; the plan lint names a linked note no task carries | `crav1-plan-from-spec` | `crav1-plan-from-spec/references/linked-notes.md` · 1.226.0 | none yet | not yet | `linked_notes.py` |

### C071: Choose the checks each task needs

Name the linter, pick verify kinds, add regression and security checks, and keep prod checks read-only.

1.x skills: `crav1-plan-from-spec`. Status: `not yet`. 12 functions.

| Function | 1.x skill | 1.x source | 2.0 home | Status | Note |
| --- | --- | --- | --- | --- | --- |
| `## Linter` states whether this repo has a linter or checker for the code the tasks touch, naming tool and command and covered paths; a plan that never says is not complete | `crav1-plan-from-spec` | `crav1-plan-from-spec/references/checks.md` · 1.6.0 | none yet | not yet | |
| No linter: stop before Build, the user adds one or chooses to go on without; nothing is installed; build commands are not named | `crav1-plan-from-spec` | `crav1-plan-from-spec/references/checks.md` · 1.6.0 | none yet | not yet | |
| Verify kinds always available: `unit`, `system`, `browser`, `integration` (only when an edge exists); a kind is one check or many, not one test per kind | `crav1-plan-from-spec` | `crav1-plan-from-spec/references/checks.md` · 1.5.0 | none yet | not yet | |
| Verify kinds only when needed: `contract`, `load` or `speed` (only with a spec-stated limit, quoted), `accessibility` (with a browser check), `ui`, `golden` or `property` | `crav1-plan-from-spec` | `crav1-plan-from-spec/references/checks.md` · 1.5.0 | none yet | not yet | |
| An algorithm in the spec gets several named checks including corner cases of stated behaviour | `crav1-plan-from-spec` | `crav1-plan-from-spec/references/checks.md` · 1.5.0 | none yet | not yet | |
| Touching behaviour that already works gets regression checks; two parts meeting get an integration check | `crav1-plan-from-spec` | `crav1-plan-from-spec/references/checks.md` · 1.5.0 | none yet | not yet | |
| Kept security checks (`docs/system/security.md`, a `## Security` section) map to a task or `covered by T#` on the Trace row; a clash with a non-goal goes to tighten-spec | `crav1-plan-from-spec` | `crav1-plan-from-spec/references/checks.md` | none yet | not yet | |
| A kept suggestion from suggest-tests that is already an acceptance line maps to a task and keeps its named kind; a line under `## Dismissed test suggestions` is not planned | `crav1-plan-from-spec` | `crav1-plan-from-spec/references/checks.md` | none yet | not yet | |
| Smoke after deploy, chaos and fuzzing for its own sake stay out; a property check for an algorithm stays | `crav1-plan-from-spec` | `crav1-plan-from-spec/references/checks.md` | none yet | not yet | |
| Prod verify rule: a prod check may only read (health, version, config, existence); a prod write is its own task marked `prod-write` with `owner:`, the user's yes and a Risks line naming its T# | `crav1-plan-from-spec` | `crav1-plan-from-spec/references/checks.md` · 1.196.0 | none yet | not yet | |
| `plan_check.py lint --root <spec-folder>` flags prod verify with a write, a prod-write task missing owner or Risks line, and ends with `Lint: N problems.` | `crav1-plan-from-spec` | `crav1-plan-from-spec/scripts/plan_check.py` · 1.196.0 | none yet | not yet | |
| Lint reads each `;` item and flags only a prod target that writes; `main.prod.bicepparam`, `PROD-like`, `unit`, `contract` and local compile items are never flagged; a manual prod task that drops or changes data needs `owner:` and a Risks line | `crav1-plan-from-spec` | `crav1-plan-from-spec/references/checks.md` · 1.197.0 | none yet | not yet | |

### C072: Record dependencies between tasks and pull requests

Write `(after:)` marks, find dependency and branch loops, and hold a task for a release.

1.x skills: `crav1-tasks-ready-to-build`, `crav1-plan-from-spec`. Status: `partial`. 25 functions.

| Function | 1.x skill | 1.x source | 2.0 home | Status | Note |
| --- | --- | --- | --- | --- | --- |
| `(after: T1, T3)` records a real dependency; a task with no `(after:)` is inferred to wait on the one before it; with a non-linear order every task after T1 gets `(after: …)` | `crav1-plan-from-spec` | `crav1-plan-from-spec/references/write.md` · 1.103.0 | `v2/crav1_2/slice_read.py` | not yet | partial: the ready check reads `(after:)` and the inferred wait and agrees with 1.x on whole slices (test_ready_sweep.py::Sweep::test_random_slices_match_1x); no skill writes the marks |
| `plan_check.py order` flags a dependency loop and an `after:` that names no task, to be fixed before the recap | `crav1-plan-from-spec` | `crav1-plan-from-spec/scripts/plan_check.py` · 1.159.0 | `v2/crav1_2/ready_check.py` | not yet | 2.0 has no plan step; the ready check reads the result (nearest 2.0 test: `test_ready_check.py::Parity::test_order_problems`); the ready check blocks tasks in a loop or with a missing `after:` target; the plan-time `order` command itself is not ported |
| `plan_check.py order` prints the dependency waves, tasks whose wait is only inferred, and task lines with no verify kind or no `(spec: …)` mark | `crav1-plan-from-spec` | `crav1-plan-from-spec/scripts/plan_check.py` · 1.159.0 | `v2/crav1_2/ready_check.py` | not yet | partial: ready check has `waves` and order reasons but not the verify-kind or spec-mark lint |
| `(after: PR 87)` on a task that waits for another pull request; prose `after PR 87 merges` is the same wait | `crav1-plan-from-spec` | `crav1-plan-from-spec/references/write.md` · 1.201.1 | `v2/crav1_2/ready_check.py` | not yet | partial: ready check reads `(after: PR n)` holds; the prose detection is not ported |
| `plan_check.py after-pr --root <spec-folder> --yes` writes the `(after: PR n)` mark on lines that only have the prose | `crav1-plan-from-spec` | `crav1-plan-from-spec/scripts/plan_check.py` · 1.201.1 | none yet | not yet | |
| Branch loops: `order` prints a `Branch loop:` line with plain-word fixes, recommended first, never asking the user to edit `tasks.md` | `crav1-plan-from-spec` | `crav1-plan-from-spec/references/checks.md` · 1.161.0 | `v2/crav1_2/branch_map.py` | not yet | 2.0 has no plan step; the ready check reads the result (nearest 2.0 test: `test_ready_check.py::Parity::test_branches_in_a_loop`); the ready check names the loop; the fix choice is not ported |
| On yes, `walk_progress.py fix-loop --root <spec-folder> --pick <n> --yes` writes `(map:)` marks or drops the one wait and rebuilds `build-map.md` | `crav1-plan-from-spec` | `crav1-plan-from-spec/references/checks.md` · 1.161.0 | none yet | not yet | 2.0 ready check never writes `build-map.md` |
| `(after-release: main)` marks a task that waits for a release; the ready check holds it as Waiting and never offers it first | `crav1-plan-from-spec` | `crav1-plan-from-spec/references/checks.md` · 1.197.0 | `v2/crav1_2/ready_check.py` | not yet | partial: ready check has `apply_release_gates` (listed in docs/ready-check-parity.md); nothing writes the mark |
| `fix-loop` and `fix-loop <n>` words: fix a branch loop after a card and a yes | `crav1-tasks-ready-to-build` | `crav1-tasks-ready-to-build/references/loop-fix.md` · 1.161.0 | none yet | not yet | |
| `(after: T1, T3)` records a wait: Waits in order while any is unticked, `waits on T1 (recorded)`, listing T numbers only (`waits on T3, T5`) | `crav1-tasks-ready-to-build` | `crav1-tasks-ready-to-build/references/rules.md` · 1.103.0 | `v2/crav1_2/ready_check.py` | ported (test_ready_check.py::Parity::test_all_ready) | |
| No `(after:)`: the task waits in order on the task just before it, `waits on T2 (inferred)` | `crav1-tasks-ready-to-build` | `crav1-tasks-ready-to-build/references/rules.md` · 1.103.0 | `v2/crav1_2/ready_check.py` | folded into crav1-2-ready-check | only the random sweep may draw it; no named fixture; sweep draws tasks with no `(after:)`; no named fixture; empty `(after: )` is covered by test_waiting_on_a_merge |
| Tasks that wait on each other in a loop are Blocked, `cycle T3 → T7 → T3 (recorded)` | `crav1-tasks-ready-to-build` | `crav1-tasks-ready-to-build/references/rules.md` · 1.103.0 | `v2/crav1_2/ready_check.py` | ported (test_ready_check.py::Parity::test_order_problems) | |
| An `(after: T9)` that names no task is Blocked, `after: T9 names no task (recorded)` | `crav1-tasks-ready-to-build` | `crav1-tasks-ready-to-build/references/rules.md` · 1.103.0 | `v2/crav1_2/ready_check.py` | ported (test_ready_check.py::Parity::test_order_problems) | |
| A task that waits on a held task is held too, `held, waits on T3 (recorded)`, under Waiting | `crav1-tasks-ready-to-build` | `crav1-tasks-ready-to-build/references/rules.md` · 1.132.0 | `v2/crav1_2/ready_check.py` | ported (test_ready_check.py::Parity::test_waiting_on_an_approval) | |
| Tasks listed in dependency order by wave (a wave is one more than its latest dependency), cycles last | `crav1-tasks-ready-to-build` | `crav1-tasks-ready-to-build/references/rules.md` · 1.103.0 | `v2/crav1_2/ready_check.py` | folded into crav1-2-ready-check | parity compares each task's bucket and reason, not the list order |
| Ready tasks carry a warning from the plan's `Reviewed:` line: `plan review has <n> open P# (recorded)` or `plan review unknown (inferred)`; none when `P# open: 0` | `crav1-tasks-ready-to-build` | `crav1-tasks-ready-to-build/references/rules.md` · 1.54.0 | `v2/crav1_2/slice_read.py` | folded into crav1-2-ready-check | warning is not one of the fields the parity compare checks |
| A task that waits on a done task's open pull request, and `(after: PR n)`, is held | `crav1-tasks-ready-to-build` | `crav1-tasks-ready-to-build/references/rules.md` · 1.180.0 | `v2/crav1_2/ready_check.py` | ported (test_ready_check.py::Parity::test_order_problems) | fixture has `(after: T1, PR 60)` |
| Merge deadlock: a task that waits on one that ticks only when its own branch merges is Blocked, naming `/crav1-tighten-plan` | `crav1-tasks-ready-to-build` | `crav1-tasks-ready-to-build/scripts/task_invariants.py` · 1.180.0 | `v2/crav1_2/ready_check.py` | folded into crav1-2-ready-check | no test proves it |
| Branches that wait for each other are a loop: their tasks are Blocked, with a `Loop:` line naming both directions | `crav1-tasks-ready-to-build` | `crav1-tasks-ready-to-build/references/build-map.md` · 1.154.0 | `v2/crav1_2/branch_map.py` | ported (test_ready_check.py::Parity::test_branches_in_a_loop) | tasks on other branches keep their own state |
| Loop fix offer: `Recommended fix (say fix-loop)` and up to two `Other fix` lines in plain words (move tasks to the branch they wait for, or drop one wait; else `/crav1-tighten-plan`) | `crav1-tasks-ready-to-build` | `crav1-tasks-ready-to-build/references/loop-fix.md` · 1.161.0 | none yet | not yet | |
| Loop fix card (picked fix first, `Leave it` last) and the `--yes` write of `(map:)` or `(after:)` marks in `tasks.md` | `crav1-tasks-ready-to-build` | `crav1-tasks-ready-to-build/references/loop-fix.md` · 1.161.0 | none yet | not yet | |
| Release gate: `(after-release: <branch>)` or a manual prod task tied to a release Risk waits | `crav1-tasks-ready-to-build` | `crav1-tighten-and-plan-ready-to-build/references/readiness.md` · 1.197.0 | `v2/crav1_2/ready_check.py` | folded into crav1-2-ready-check | no test proves it |
| Only an `(after: …)` mark or `after PR <n> merges` is a wait; a pull request named in a task's description is not | `crav1-tasks-ready-to-build` | `crav1-tighten-and-plan-ready-to-build/scripts/walk_progress.py` · 1.220.0 | none yet | not yet | |
| The missing-mark check for `after PR N merges` skips a ticked task and a task whose own pull request is recorded merged; writing the marks leaves those lines alone | `crav1-plan-from-spec` | `crav1-plan-from-spec/scripts/plan_check.py` · 1.223.0 | none yet | not yet | |
| The mark card names which done tasks were skipped and which pull requests already merged (`Done, so not checked: …`) | `crav1-plan-from-spec` | `crav1-plan-from-spec/scripts/plan_check.py` · 1.223.0 | none yet | not yet | |

### C073: Say which tasks each open question holds

Write one `Blocks:` line per kept-open question (tasks, none or whole slice) and treat a missing line as holding the slice.

1.x skills: `crav1-tasks-ready-to-build`, `crav1-plan-from-spec`, `crav1-resolve-open-questions`, `crav1-add-to-spec`, `crav1-docs`. Status: `partial`. 29 functions.

| Function | 1.x skill | 1.x source | 2.0 home | Status | Note |
| --- | --- | --- | --- | --- | --- |
| `Blocks:` line rules (task list, `none`, `whole slice`, one per question, removed when answered) | `crav1-add-to-spec` | `crav1-add-to-spec/references/open-questions.md` · 1.137.0 | `v2/crav1_2/slice_read.py` | not yet | partial: 2.0 ready check reads `Blocks:` the 1.x way; add-to-spec does not write it |
| `Blocks: none` and `Blocks: whole slice`; a missing `Blocks:` line holds the whole slice | `crav1-docs` | `crav1-docs/concepts/data-layout.md` | `v2/crav1_2/slice_read.py` | ported (test_ready_check.py::Parity::test_question_without_blocks_holds_the_whole_slice) |  |
| Once `tasks.md` exists, each kept-open question gets one `Blocks:` decision; `Blocks: T2, T4` names the blocked new tasks and the risk reads `kept open; blocks T2, T4 until resolved.` | `crav1-plan-from-spec` | `crav1-plan-from-spec/references/write.md` · 1.125.0 | `v2/crav1_2/holds.py` | not yet | 2.0 has no plan step; the ready check reads the result (nearest 2.0 test: `test_ready_check.py::Parity::test_blocked_by_an_open_question`); read side only: the ready check blocks the named task; no skill writes the line |
| `Blocks: none` (or `none (later phase)`) when the question blocks no current task; risk reads `kept open; does not block the current tasks.` | `crav1-plan-from-spec` | `crav1-plan-from-spec/references/write.md` · 1.125.0 | `v2/crav1_2/holds.py` | not yet | read side exercised only by the same fixture; the write is not ported |
| `Blocks: whole slice` when it blocks the whole current slice; risk reads `kept open; blocks the whole slice until resolved.` | `crav1-plan-from-spec` | `crav1-plan-from-spec/references/write.md` · 1.137.0 | `v2/crav1_2/holds.py` | not yet | 2.0 has no plan step; the ready check reads the result (nearest 2.0 test: `test_ready_sweep.py::Sweep::test_random_slices_match_1x`); read side only: the random slices include `Blocks: whole slice` |
| Unclear current-or-later leftovers are asked once as one batch, options `current` and `later`, no recommendation | `crav1-plan-from-spec` | `crav1-plan-from-spec/references/write.md` · 1.125.0 | none yet | not yet | |
| A question with no `Blocks:` line holds the `T#` ids named in its text, or the whole slice when none is named and resolve has never been recorded | `crav1-plan-from-spec` | `crav1-plan-from-spec/references/write.md` · 1.137.0 | `v2/crav1_2/holds.py` | not yet | 2.0 has no plan step; the ready check reads the result (nearest 2.0 test: `test_ready_check.py::Parity::test_question_without_blocks_holds_the_whole_slice`); read side; only that case keeps "do not implement until resolved" wording |
| `Blocks:` is the one exception to leaving `spec.md` alone; a re-plan that renumbers tasks replaces the `Blocks:` lines it wrote; a risk links by the question's first words or `(question: <first words>)` | `crav1-plan-from-spec` | `crav1-plan-from-spec/references/write.md` · 1.125.0 | `v2/crav1_2/paths.py` | not yet | partial: 2.0 spec writes are limited to 2.0 lines (test_paths.py::Guard::test_spec_write_allows_only_2_0_lines) |
| Keep open on a question when `tasks.md` exists asks once which tasks it blocks: each unticked `T#`, the whole slice, or none | `crav1-resolve-open-questions` | `crav1-resolve-open-questions/references/after-choice.md` · 1.125.0 | `v2/crav1_2/holds.py` | not yet | partial: link-to-spec writes `- Blocks: T1` for the `ask-owner` path from finder holds (test_link.py::WriteBack::test_ask_owner_writes_a_waits_line_and_no_new_task); no pick card |
| A pick of tasks writes one indented `- Blocks: T2, T4` line under the question, replacing an earlier `Blocks:` line | `crav1-resolve-open-questions` | `crav1-resolve-open-questions/references/after-choice.md` · 1.125.0 | `v2/crav1_2/spec_edit.py` | not yet | partial: 2.0 writes a `Blocks:` mark only on a new item it adds; never replaces a 1.x line |
| `None` writes `- Blocks: none` (not nothing); `Blocks: none` blocks no current task | `crav1-resolve-open-questions` | `crav1-resolve-open-questions/references/after-choice.md` · 1.125.0 | `v2/crav1_2/holds.py` | not yet | read side tested in ready check (test_ready_check.py::Parity::test_blocked_by_an_open_question has a `Blocks: none (later phase)` question); the write on a pick has no 2.0 home |
| `The whole slice` writes `- Blocks: whole slice`; a missing `Blocks:` line is not that pick | `crav1-resolve-open-questions` | `crav1-resolve-open-questions/references/after-choice.md` · 1.137.0 | `v2/crav1_2/holds.py` | not yet | read side tested in ready check (test_ready_check.py::Parity::test_question_without_blocks_holds_the_whole_slice); the write on a pick has no 2.0 home |
| Open question with `Blocks: T#` holds those tasks, quoted as `open question "<text>" (recorded)` | `crav1-tasks-ready-to-build` | `crav1-tasks-ready-to-build/references/rules.md` · 1.125.0 | `v2/crav1_2/slice_read.py` | ported (test_ready_check.py::Parity::test_blocked_by_an_open_question) | 2.0 adds the SoT answer note on the question |
| The quoted question is the item's own `Q:` or `question:` line, never a statement or a reply | `crav1-tasks-ready-to-build` | `crav1-tasks-ready-to-build/references/rules.md` · 1.209.0 | `v2/crav1_2/slice_read.py` | ported (test_ready_check.py::Parity::test_repeated_task_id_reads_its_last_line) | fixture holds tasks with a `Q:` line |
| `Blocks: none`, with an optional reason in parentheses, blocks no task | `crav1-tasks-ready-to-build` | `crav1-tasks-ready-to-build/references/question-holds.md` · 1.137.0 | `v2/crav1_2/slice_read.py` | ported (test_ready_check.py::Parity::test_blocked_by_an_open_question) | fixture has `Blocks: none (later phase)` |
| A question with an `Answered:` line is not kept open and holds nothing | `crav1-tasks-ready-to-build` | `crav1-tasks-ready-to-build/references/question-holds.md` · 1.137.0 | `v2/crav1_2/slice_read.py` | ported (test_ready_check.py::Parity::test_blocked_by_an_open_question) | |
| No `Blocks:` line: a `T#` named in the question text that exists in `tasks.md` is the hold, marked inferred from the text | `crav1-tasks-ready-to-build` | `crav1-tasks-ready-to-build/references/question-holds.md` · 1.137.0 | `v2/crav1_2/slice_read.py` | ported (test_ready_check.py::Parity::test_blocked_by_an_open_question) | |
| No `Blocks:` line and no task named: the whole slice is held until resolve-open-questions has been recorded | `crav1-tasks-ready-to-build` | `crav1-tasks-ready-to-build/references/question-holds.md` · 1.137.0 | `v2/crav1_2/ready_check.py` | ported (test_ready_check.py::Parity::test_question_without_blocks_holds_the_whole_slice) | 2.0 never treats the resolve record as current (see parity doc) |
| `Blocks: whole slice` (also `the whole slice`, any case) holds every unfinished task as a recorded hold | `crav1-tasks-ready-to-build` | `crav1-tasks-ready-to-build/references/question-holds.md` · 1.137.0 | `v2/crav1_2/slice_read.py` | folded into crav1-2-ready-check | only the random sweep may draw it; no named fixture; sweep draws `Blocks: whole slice`; no named fixture |
| A `Blocks:` value that is neither tasks, `none`, nor whole slice is unparsed and held as a new question | `crav1-tasks-ready-to-build` | `crav1-tasks-ready-to-build/scripts/question_blocks.py` · 1.137.0 | `v2/crav1_2/slice_read.py` | folded into crav1-2-ready-check | only the random sweep may draw it; no named fixture; sweep draws `Blocks: later, maybe` |
| Who answers a held question, from the question's own "Waiting for <who>" phrase | `crav1-tasks-ready-to-build` | `crav1-tasks-ready-to-build/references/rules.md` · 1.125.0 | `v2/crav1_2/slice_read.py` | ported (test_ready_check.py::Parity::test_blocked_by_an_open_question) | |
| Who answers a held question, from an `owner:` line | `crav1-tasks-ready-to-build` | `crav1-tasks-ready-to-build/references/rules.md` · 1.209.0 | `v2/crav1_2/slice_read.py` | ported (test_ready_check.py::Parity::test_blocked_by_an_open_question) | test asserts who is person B |
| Who answers a held question, from an `Ask:` line or the latest `Pending:` / `Asked:` line; else a claim on the task names the runner | `crav1-tasks-ready-to-build` | `crav1-tasks-ready-to-build/references/rules.md` · 1.209.0 | `v2/crav1_2/slice_read.py` | folded into crav1-2-ready-check | engine reads `Pending:` and the Asked marks; no fixture sets them |
| Nobody named: `Nobody is named to answer it yet.` and `nobody named for 1` on the Waiting line | `crav1-tasks-ready-to-build` | `crav1-tasks-ready-to-build/references/rules.md` · 1.170.0 | `v2/crav1_2/ready_check.py` | not yet | partial: 2.0 reply says `Nobody is named to answer it yet.` for a question; no `nobody named for 1` Waiting line |
| Plan `## Risks` line "do not implement until resolved" blocks the slice when it matches no question | `crav1-tasks-ready-to-build` | `crav1-tasks-ready-to-build/references/risk-blocks.md` · 1.137.0 | `v2/crav1_2/slice_read.py` | folded into crav1-2-ready-check | only the random sweep may draw it; no named fixture; sweep draws that Risk line; default run is 6 seeds |
| A Risk matches its question on the first sentence, a `(question: …)` tag, or the same `Blocks` tasks; any `Blocks:` line wins | `crav1-tasks-ready-to-build` | `crav1-tasks-ready-to-build/references/risk-blocks.md` · 1.137.0 | `v2/crav1_2/slice_read.py` | folded into crav1-2-ready-check | sweep does not generate a matching question |
| `question_blocks.py <spec>` standalone: print the question holds as JSON, exit 2 on a missing file | `crav1-tasks-ready-to-build` | `crav1-tasks-ready-to-build/scripts/question_blocks.py` · 1.137.0 | none yet | not yet | engine reads the same marks but has no such command |
| A hold on a task that does not exist is refused with a plain message | `crav1-tasks-ready-to-build` | `crav1-tasks-ready-to-build/scripts/question_blocks.py` · 1.219.0 | none yet | not yet | |
| When add-to-spec adds an open question, it settles in the same run which tasks wait for the answer, `none` included; input saying work goes ahead gives `Blocks: none` | `crav1-add-to-spec` | `crav1-add-to-spec/references/added-questions.md` · 1.222.0 | none yet | not yet | |

### C074: Review a plan with an independent reviewer

Run the plan reviewer on spec, plan and tasks, list numbered issues, and stamp `Reviewed:` with the open count.

1.x skills: `crav1-review-plan`. Status: `not yet`. 24 functions.

| Function | 1.x skill | 1.x source | 2.0 home | Status | Note |
| --- | --- | --- | --- | --- | --- |
| Parent immediately starts the `crav1-plan-reviewer-agent` subagent in the foreground and never reviews in its own voice | `crav1-review-plan` | `crav1-review-plan/SKILL.md` | `v2/agents/` | not yet | 2.0 has two agents only (gap finder, source extractor); no plan reviewer |
| Spec folder is the `@`-mentioned one, else the latest edited under `docs/specs/` (not `_template/`); several candidates ask which slug | `crav1-review-plan` | `crav1-review-plan/SKILL.md` | none yet | not yet | |
| Needs `spec.md`, `plan.md` and `tasks.md`; a missing plan or tasks stops with a pointer to `/crav1-plan-from-spec` and no invented plan | `crav1-review-plan` | `crav1-review-plan/SKILL.md` | `v2/skills/crav1-2-ready-check/SKILL.md` | not yet | partial: ready check treats a missing `plan.md` as every open task Blocked (test_ready_check.py::Parity::test_no_plan) but reviews nothing |
| Subagent gets read-only paths (`spec.md`, `plan.md`, `tasks.md`, `diagrams.md`, `adr/`) plus the skill's `assets/` as the expected shape, not as files under review | `crav1-review-plan` | `crav1-review-plan/SKILL.md` | none yet | not yet | |
| A review packet written by the spec walk is passed when it exists; the subagent never reads `spec.md` whole and reads more only by line range or grep | `crav1-review-plan` | `crav1-review-plan/SKILL.md` · 1.197.0 | none yet | not yet | |
| Quick mode: the packet says so, only the packet's tasks are reviewed and at most 5 findings are given | `crav1-review-plan` | `.cursor/agents/crav1-plan-reviewer-agent.md` · 1.197.0 | none yet | not yet | |
| Subagent follows the check rules in `crav1-plan-from-spec` `references/checks.md`, including Linter before Build | `crav1-review-plan` | `crav1-review-plan/SKILL.md` | none yet | not yet | |
| A stale research finding left out of Risks is a plan issue; stale research does not block the plan | `crav1-review-plan` | `crav1-review-plan/SKILL.md` | none yet | not yet | |
| A plan that never says whether the repo has a linter is incomplete; a plan that already says none is complete on that point and gets no `P#` | `crav1-review-plan` | `crav1-review-plan/SKILL.md` | none yet | not yet | |
| A piece marked `already there` or `left as committed` is not a missing task; a rebuild task for it is a finding | `crav1-review-plan` | `.cursor/agents/crav1-plan-reviewer-agent.md` | none yet | not yet | |
| Signed-off UI: when the slice has `ui/`, the parent runs `ui_screens.py trace --root <spec-folder>` and passes its lines plus `ui/design.md` and `ui/experience.md` | `crav1-review-plan` | `crav1-review-plan/SKILL.md` · 1.211.0 | none yet | not yet | |
| UI plan findings: a signed-off check with no task, a task for a screen with no yes, a UI check with no `(verify: ui — …)` or `browser` kind, the mock under `ui/mock/` used as input; no screenshot or pixel comparison asked | `crav1-review-plan` | `crav1-review-plan/SKILL.md` · 1.211.0 | none yet | not yet | |
| Review shape: See, Scope drift, Task quality, Trace, Files, Risks, then numbered issues | `crav1-review-plan` | `.cursor/agents/crav1-plan-reviewer-agent.md` | none yet | not yet | |
| Final section `Issues for /crav1-tighten-plan`: `P1`, `P2`... one finding each, quoting the line, tagged plan or spec; no single global patch recommendation | `crav1-review-plan` | `crav1-review-plan/SKILL.md` | none yet | not yet | |
| A spec-tagged finding is flagged as a spec defect and not pretended to be fixable in the plan; open product questions are flagged, not answered | `crav1-review-plan` | `crav1-review-plan/SKILL.md` | none yet | not yet | |
| Open count: the reply is saved to a file and `plan_check.py open-count --review <file>` prints `open: <n>`; the parent uses that value and never counts `P#` lines | `crav1-review-plan` | `crav1-review-plan/SKILL.md` · 1.202.0 | none yet | not yet | |
| Writes `Reviewed: <today>, P# open: <n>` right under the `# Plan:` title, replacing an earlier line and the template comment; nothing else in `plan.md` or `tasks.md` changes | `crav1-review-plan` | `crav1-review-plan/SKILL.md` · 1.54.0 | none yet | not yet | |
| The `Reviewed:` line is read by `/crav1-tasks-ready-to-build` to warn about open plan issues | `crav1-review-plan` | `crav1-review-plan/SKILL.md` · 1.54.0 | `v2/crav1_2/slice_read.py` | not yet | partial: `slice_read.reviewed_warning` reads it ("plan review unknown", "plan review has N open P#"); fixtures carry the line (test_ready_check.py::Parity::test_order_problems) but no test isolates the warning |
| Shows the subagent's review, then Run next with the label `Walk the plan findings, which aren't walked yet:` above `/crav1-tighten-plan <slug>`; spec-tagged findings are not named as a second step | `crav1-review-plan` | `crav1-review-plan/SKILL.md` · 1.176.0 | none yet | not yet | |
| Tighten is not started in the same turn unless the user already asked | `crav1-review-plan` | `crav1-review-plan/SKILL.md` | none yet | not yet | |
| When `## Linter` says none, Build commands are not named; the user decides to add one or go on without; nothing is installed | `crav1-review-plan` | `crav1-review-plan/SKILL.md` | none yet | not yet | |
| Writes no code, answers no product question, does not run `/crav1-review-pr`, does not commit | `crav1-review-plan` | `crav1-review-plan/SKILL.md` | none yet | not yet | |
| The plan review packet caps each spec section to the lines around the match and stays under 64 KB, with a section index instead of the text when it would be larger | `crav1-review-plan` | `crav1-tighten-and-plan-ready-to-build/references/steps.md` · 1.218.0 | none yet | not yet | |
| The plan reviewer's reply ends with its findings, with no `Next:` line of its own; the review's Run next is the only one | `crav1-review-plan` | `crav1-review-plan/SKILL.md` · 1.223.0 | none yet | not yet | |

### C075: Walk plan findings one at a time

List plan issues from the review and the checks, walk them on cards or in a batch, and patch only plan and tasks.

1.x skills: `crav1-tighten-plan`. Status: `not yet`. 42 functions.

| Function | 1.x skill | 1.x source | 2.0 home | Status | Note |
| --- | --- | --- | --- | --- | --- |
| Spec folder is the `@`-mentioned one, else the latest edited under `docs/specs/`; several candidates ask which slug; needs `spec.md`, `plan.md`, `tasks.md` or stops at `/crav1-plan-from-spec` | `crav1-tighten-plan` | `crav1-tighten-plan/SKILL.md` | `v2/skills/crav1-2-ready-check/SKILL.md` | not yet | partial: ready check requires a slug and a `tasks.md` and lists candidate folders |
| Reads the three files, plus `diagrams.md`, `adr/`, `export/openspec/`, `docs/system/security.md` and a spec Security section when present | `crav1-tighten-plan` | `crav1-tighten-plan/SKILL.md` | none yet | not yet | |
| Findings from the latest plan reviewer or `/crav1-review-plan` output in the chat each become a `P#` with their plan or spec tag, split if bundled | `crav1-tighten-plan` | `crav1-tighten-plan/SKILL.md` | none yet | not yet | |
| Issue list `P1`, `P2`... one plan or task defect each; fresh read adds only what the reviewer missed, starting from what `order` printed | `crav1-tighten-plan` | `crav1-tighten-plan/SKILL.md` | none yet | not yet | |
| Typical plan shapes: oversized task, missing verify kind or checks or `(spec:)`, algorithm without corner cases, no regression check, no integration check, unmapped security check, invented speed goal, smoke or chaos or test code, invented behaviour, trace gaps, wrong files, missing Linter, kept-open question treated as decided | `crav1-tighten-plan` | `crav1-tighten-plan/references/issues.md` · 1.159.0 | none yet | not yet | |
| Acceptance with no task is compared by meaning first: a reworded line a task already covers is a `fix-trace`, not a new task | `crav1-tighten-plan` | `crav1-tighten-plan/references/issues.md` · 1.159.0 | none yet | not yet | |
| Spec tag: the plan is fine or cannot be honest until `spec.md` changes; product behaviour is never written into the plan to fix it | `crav1-tighten-plan` | `crav1-tighten-plan/references/issues.md` | none yet | not yet | |
| A spec-tagged item is not patched here: names `/crav1-tighten-spec` or `/crav1-resolve-open-questions`, marks it skipped-for-plan, advances | `crav1-tighten-plan` | `crav1-tighten-plan/SKILL.md` | none yet | not yet | |
| Computed output rule: index, counts, waves, batch card, empty-queue `Next` and Reviewed line come from `plan_check.py`; stdout is printed as-is and no second `Next` line is written | `crav1-tighten-plan` | `crav1-tighten-plan/SKILL.md` · 1.159.0 | none yet | not yet | |
| `plan_check.py order --root <spec-folder>` prints dependency waves, loops, `after:` naming no task, inferred-only waits, task lines with no verify kind or no `(spec: …)` | `crav1-tighten-plan` | `crav1-tighten-plan/scripts/plan_check.py` · 1.159.0 | `v2/crav1_2/ready_check.py` | not yet | 2.0 has no plan step; the ready check reads the result (nearest 2.0 test: `test_ready_check.py::Parity::test_order_problems`); the ready check finds loops and missing `after:` targets for a slice; the plan-time `order` output and the verify-kind lint are not ported |
| Each problem `order` prints is a candidate `P#`; only the agent decides whether it is a real issue | `crav1-tighten-plan` | `crav1-tighten-plan/references/issues.md` · 1.159.0 | none yet | not yet | |
| `Branch loop:` line is a `P#` with the `fix-loop` option and its recommended fix, applied on the batch yes like a `fix-trace` | `crav1-tighten-plan` | `crav1-tighten-plan/references/issues.md` · 1.161.0 | `v2/crav1_2/branch_map.py` | not yet | partial: the ready check names a branch loop (test_ready_check.py::Parity::test_branches_in_a_loop); no fix is offered |
| A line saying `after PR 87 merges` with no `(after: PR 87)` is a candidate `P#`; on yes `plan_check.py after-pr --root <spec-folder> --yes` writes the mark | `crav1-tighten-plan` | `crav1-tighten-plan/references/issues.md` · 1.201.1 | none yet | not yet | |
| `plan_check.py queue --items <file> --root <spec-folder>` prints the index (remaining `P#` titles, current marked, plan or spec) and the finding counts | `crav1-tighten-plan` | `crav1-tighten-plan/scripts/plan_check.py` · 1.159.0 | none yet | not yet | |
| `queue` flags `--went-on-without-linter` (chosen this turn) and `--uncommitted <n>` change the empty-queue ending | `crav1-tighten-plan` | `crav1-tighten-plan/scripts/plan_check.py` · 1.180.0 | none yet | not yet | |
| Items file is JSON, one object per `P#`: `id`, `issue`, `tag`, `status` (open, patched, dropped, kept, skipped), `kind` for a spec finding (defect or question), `options`, `recommendation`, `current`, `changes_tasks`, `housekeeping` | `crav1-tighten-plan` | `crav1-tighten-plan/references/issues.md` · 1.159.0 | none yet | not yet | |
| Current issue card: finding with the quoted plan or task line, why it matters, 2 to 4 plan resolutions with plain name, what changes and impact on `T#` and files | `crav1-tighten-plan` | `crav1-tighten-plan/SKILL.md` | none yet | not yet | |
| Answer by letter or a batch `P1 A, P3 C`; an issue already answered with a patch letter skips the menu; unmentioned issues stay for later | `crav1-tighten-plan` | `crav1-tighten-plan/SKILL.md` | none yet | not yet | |
| `suggest` (wording findings only): names the letter it would pick, re-offers the same letters with it first and `(Recommended)`, at most one alternate; never patches | `crav1-tighten-plan` | `crav1-tighten-plan/references/issues.md` · 1.196.0 | none yet | not yet | |
| No whole-review `apply-notes` option and no single "fix the whole review" menu | `crav1-tighten-plan` | `crav1-tighten-plan/SKILL.md` | none yet | not yet | |
| After a pick: patch only `plan.md` and `tasks.md`, never `spec.md`; recap Added, Removed, Still open; update `export/openspec/design.md` and `tasks.md` to match when tasks changed | `crav1-tighten-plan` | `crav1-tighten-plan/SKILL.md` | none yet | not yet | |
| `plan_check.py batch --items <file> [--title]` prints the findings table (Id, Issue, Options, Recommendation) and its `Card:` line together; no open plan `P#`, no card | `crav1-tighten-plan` | `crav1-tighten-plan/scripts/plan_check.py` · 1.159.0 | none yet | not yet | |
| `batch_offer.py --title ... --items <file>` builds the card line only from the table it just printed; no rows, no card | `crav1-tighten-plan` | `crav1-tighten-plan/scripts/batch_offer.py` · 1.145.0 | none yet | not yet | |
| Batch card: `yes (Recommended)` applies every recommendation; free text hint `Type your changes, e.g. Retry path (P1) keep`; unmentioned items keep their recommendation | `crav1-tighten-plan` | `crav1-tighten-plan/SKILL.md` · 1.145.0 | none yet | not yet | |
| A batch card holds at most 8 findings; with more, the first 8 are printed and the rest named for the next card, paced as tighten-spec does | `crav1-tighten-plan` | `crav1-tighten-plan/references/issues.md` · 1.195.0 | none yet | not yet | |
| A finding whose fix adds, removes or reorders tasks sets `changes_tasks` and gets its own card, never a yes-to-all | `crav1-tighten-plan` | `crav1-tighten-plan/references/issues.md` · 1.195.0 | none yet | not yet | |
| Plain card labels: `batch` maps catalog ids (`park-risk`, `add-regression`) to words; one background bullet per item above the card; a short question with an `On yes:` line | `crav1-tighten-plan` | `crav1-tighten-plan/references/issues.md` · 1.196.0 | none yet | not yet | |
| Housekeeping rows (trace rows for cited constraints, missing marks, merged-state wording, merged-PR risks, stale Linter line, build-map refresh) are applied with no card; `batch` prints `Applying with no card (housekeeping): P7 …` | `crav1-tighten-plan` | `crav1-tighten-plan/references/issues.md` · 1.196.0 | none yet | not yet | |
| `plan_check.py lint` runs before the review findings are walked; each `Prod verify:` line becomes a finding that moves the check to DEV or TEST and keeps only a read-only prod check | `crav1-tighten-plan` | `crav1-tighten-plan/references/issues.md` · 1.196.0 | none yet | not yet | |
| Moving a prod write into its own task changes tasks, so it gets its own card; a lint line judged false is dropped silently | `crav1-tighten-plan` | `crav1-tighten-plan/references/issues.md` · 1.197.0 | none yet | not yet | |
| `plan_check.py reviewed --root <spec-folder> --items <file> --write` lowers `P# open` on the `Reviewed:` line to the open plan `P#`s in the items file, keeping the date | `crav1-tighten-plan` | `crav1-tighten-plan/references/issues.md` · 1.159.0 | none yet | not yet | |
| `reviewed` never adds a `Reviewed:` line when there is none; housekeeping rows never count as open; a hand-counted `--open <n>` is not the path | `crav1-tighten-plan` | `crav1-tighten-plan/references/issues.md` · 1.197.0 | none yet | not yet | |
| Empty queue with an open spec defect: Run next `Fix the spec finding, which is a spec defect:` above `/crav1-tighten-spec <slug>` | `crav1-tighten-plan` | `crav1-tighten-plan/references/issues.md` · 1.176.0 | none yet | not yet | |
| Empty queue with an open spec question: Run next `Resolve the spec finding, which is an open question:` above `/crav1-resolve-open-questions <slug>` | `crav1-tighten-plan` | `crav1-tighten-plan/references/issues.md` · 1.176.0 | none yet | not yet | |
| A spec finding already patched, dropped or kept is settled and sends nobody back | `crav1-tighten-plan` | `crav1-tighten-plan/references/issues.md` · 1.176.0 | none yet | not yet | |
| Empty queue with a named linter or a chosen go-on: Run next `Check what can be built, since the plan issues are done:` above `/crav1-tasks-ready-to-build <slug>`, never `/crav1-build-tasks` | `crav1-tighten-plan` | `crav1-tighten-plan/references/issues.md` · 1.180.0 | `v2/skills/crav1-2-ready-check/SKILL.md` | not yet | partial: the 2.0 ready check is the read-only check this ending leads to; the ending itself is not ported |
| With uncommitted files that Run next first offers `Commit the <n> changed spec files:` above `/crav1-finalize-commit` | `crav1-tighten-plan` | `crav1-tighten-plan/scripts/plan_check.py` · 1.180.0 | none yet | not yet | |
| Empty queue with no linter and no go-on: `Nothing needed now.` and no Build command named; nothing is installed | `crav1-tighten-plan` | `crav1-tighten-plan/references/issues.md` | none yet | not yet | |
| Never edits `spec.md`, diagrams or ADRs; never writes application code; never resolves an open question by encoding an answer in a task | `crav1-tighten-plan` | `crav1-tighten-plan/SKILL.md` | none yet | not yet | |
| Does not start implementation in the chat unless asked after the issues; does not run `/crav1-review-pr` | `crav1-tighten-plan` | `crav1-tighten-plan/SKILL.md` | none yet | not yet | |
| The batch card's question names the findings (`apply both recommendations (P4 and P7)?`), options with capitalised labels, **Yes, apply both (Recommended)** first, then **Not now** | `crav1-tighten-plan` | `crav1-tighten-plan/scripts/batch_offer.py` · 1.223.0 | none yet | not yet | the meeting and tighten-spec batch cards use the same script |
| For a plan fix that adds, removes or reorders tasks, each choice is tried on a copy of `tasks.md`; a choice that makes branches wait for each other is left out with one `Branch loop:` line, and the card keeps at least two options | `crav1-tighten-plan` | `crav1-tighten-plan/references/issues.md` · 1.225.0 | none yet | not yet | |

### C076: Fix plan issues from a fixed catalog of patches

Split tasks, add verify kinds, cases, regression, integration and security checks, fix the trace, loops and files, or send it to the spec.

1.x skills: `crav1-tighten-plan`. Status: `not yet`. 15 functions.

| Function | 1.x skill | 1.x source | 2.0 home | Status | Note |
| --- | --- | --- | --- | --- | --- |
| `split-task`: replaces an oversized task with independently verifiable tasks, renumbering and fixing the trace | `crav1-tighten-plan` | `crav1-tighten-plan/references/catalog.md` | none yet | not yet | |
| `add-verify`: names the kind and the checks on `verify:` and adds `(spec: …)` if missing | `crav1-tighten-plan` | `crav1-tighten-plan/references/catalog.md` | none yet | not yet | |
| `add-cases`: several checks including corner cases for an algorithm the spec describes | `crav1-tighten-plan` | `crav1-tighten-plan/references/catalog.md` | none yet | not yet | |
| `add-regression`: checks that would fail if behaviour that already works broke | `crav1-tighten-plan` | `crav1-tighten-plan/references/catalog.md` | none yet | not yet | |
| `add-integration`: an integration test for the edge where two parts meet; a system test does not replace it | `crav1-tighten-plan` | `crav1-tighten-plan/references/catalog.md` | none yet | not yet | |
| `cover-security`: maps a kept security check to a task or marks it `covered by T#` | `crav1-tighten-plan` | `crav1-tighten-plan/references/catalog.md` | none yet | not yet | |
| `drop-scope`: removes the step or task that is not in the spec, or moves it to Out of scope | `crav1-tighten-plan` | `crav1-tighten-plan/references/catalog.md` | none yet | not yet | |
| `fix-trace`: maps acceptance or REQ to tasks, adds a covering task or marks `covered by T#` | `crav1-tighten-plan` | `crav1-tighten-plan/references/catalog.md` | none yet | not yet | |
| `fix-loop`: applies the recommended or picked branch-loop fix with `walk_progress.py fix-loop --root <spec-folder> --pick <n> --yes` on the batch yes | `crav1-tighten-plan` | `crav1-tighten-plan/references/catalog.md` · 1.161.0 | none yet | not yet | |
| `retarget-files`: corrects Files likely touched, marking `(proposed)` when there is no repo | `crav1-tighten-plan` | `crav1-tighten-plan/references/catalog.md` | none yet | not yet | |
| `name-linter`: searches the repo and names tool and command under `## Linter`, or writes that there is none; installs nothing | `crav1-tighten-plan` | `crav1-tighten-plan/references/catalog.md` | none yet | not yet | |
| `park-risk`: removes a decision the plan took from a kept-open question out of tasks and lists it under Risks | `crav1-tighten-plan` | `crav1-tighten-plan/references/catalog.md` | none yet | not yet | |
| `send-to-spec`: no disk change; one Run next, tighten-spec for a defect or resolve-open-questions for a question | `crav1-tighten-plan` | `crav1-tighten-plan/references/catalog.md` | none yet | not yet | |
| `keep`: accepts the cost, no disk change | `crav1-tighten-plan` | `crav1-tighten-plan/references/catalog.md` | none yet | not yet | |
| `ask`: at most 3 questions about this issue, no edits, retried next turn | `crav1-tighten-plan` | `crav1-tighten-plan/references/catalog.md` | none yet | not yet | |

### C077: Walk a spec to ready-to-build, one step at a time

Start or resume the guided walk, run its start checks, and never start Build.

1.x skills: `crav1-tighten-and-plan-ready-to-build`. Status: `not yet`. 12 functions, 1 of them new by decision 12.

| Function | 1.x skill | 1.x source | 2.0 home | Status | Note |
| --- | --- | --- | --- | --- | --- |
| Start the walk with an optional playbook path (`docs/playbooks/<topic>.md` is accepted); no playbook skips step 1 | `crav1-tighten-and-plan-ready-to-build` | `crav1-tighten-and-plan-ready-to-build/SKILL.md` · 1.119.0 | planned: new 2.0 walk skill | not yet | decision 12 |
| Guided only: a headless or bot run stops before any step; there is no automatic mode | `crav1-tighten-and-plan-ready-to-build` | `crav1-tighten-and-plan-ready-to-build/references/common.md` · 1.119.0 | planned: new 2.0 walk skill | not yet | decision 12 |
| The walk never starts Build and never runs `/crav1-build-tasks`, `/crav1-build-walk`, `/crav1-build-features`, verify, or fix-build-gaps | `crav1-tighten-and-plan-ready-to-build` | `crav1-tighten-and-plan-ready-to-build/SKILL.md` · 1.119.0 | planned: new 2.0 walk skill | not yet | decision 12 |
| `walk_progress.py start --root <folder-or-slug>`: resolve the spec (slug, title, playbook name), sync the specs repo, return resume and playbook status in one call | `crav1-tighten-and-plan-ready-to-build` | `crav1-tighten-and-plan-ready-to-build/scripts/walk_progress.py` · 1.146.0 | planned: new 2.0 walk skill | not yet | decision 12; decision 13: resume state comes from walk events |
| `start` returns `topics_line` once for findings that had no topic, after deriving and writing the topic | `crav1-tighten-and-plan-ready-to-build` | `crav1-tighten-and-plan-ready-to-build/references/common.md` · 1.196.0 | planned: new 2.0 walk skill | not yet | decision 12 |
| `start` and `resume` return `read`: the one reference the next step needs, so only that file is opened | `crav1-tighten-and-plan-ready-to-build` | `crav1-tighten-and-plan-ready-to-build/references/common.md` · 1.164.0 | planned: new 2.0 walk skill | not yet | decision 12 |
| `version --root`: print the version stamp of each covered file | `crav1-tighten-and-plan-ready-to-build` | `crav1-tighten-and-plan-ready-to-build/scripts/walk_progress.py` · 1.146.0 | none yet | dropped (decision 13, 2026-12-02) | the version stamps are the hash stamps decision 13 drops; walk steps are recorded as events |
| `resume`: each step reads `keep`, `reopen`, or `not-started`, with `continue_from`; `--no-playbook` leaves an unstarted playbook step skipped | `crav1-tighten-and-plan-ready-to-build` | `crav1-tighten-and-plan-ready-to-build/references/progress.md` · 1.146.0 | planned: new 2.0 walk skill | not yet | decision 12; decision 13: read from walk step and reopen events; partial: `parts <slug>` lists each part as not run yet, finished or reopened (with its finding), and `flow plan` gives the parts to rerun and those skipped (test_parts.py::FreshSlice::test_parts_lists_not_run_yet, ::FindingNamesAPart::test_reopen_records_the_finding_and_the_plan_follows_it); no walk resume, no `continue_from`, no playbook step |
| Fetch the specs repo before any step; behind or diverged stops with Run next `git pull --no-rebase` | `crav1-tighten-and-plan-ready-to-build` | `crav1-tighten-and-plan-ready-to-build/SKILL.md` · 1.151.0 | planned: new 2.0 walk skill | not yet | decision 12 |
| At the start: `code-drift` counts only commits the spec has not recorded and offers add-to-spec before the plan review | `crav1-tighten-and-plan-ready-to-build` | `crav1-tighten-and-plan-ready-to-build/references/steps.md` · 1.195.0 | planned: new 2.0 walk skill | not yet | decision 12; `code-drift` takes `--code-repo`, `--base`, `--branch`, `--pr`, `--merged`, `--no-fetch` |
| At the start: a signed-off UI screen with a material change since its yes is named in one line | `crav1-tighten-and-plan-ready-to-build` | `crav1-tighten-and-plan-ready-to-build/references/steps.md` · 1.211.0 | planned: new 2.0 walk skill | not yet | decision 12 |
| A 2.0 walk skill runs the spec walk's steps in order and calls `crav1-2-ready-check` for its end; the ready check stays read-only | none (new) | owner decision 12, 2026-12-02 | planned: new 2.0 walk skill | not yet (new by decision 12) | |

### C078: Run review, tighten, resolve, extras, UI and plan inside the walk

Step through architecture review, tighten-spec, resolve, optional extras, the UI step, the plan, holds and plan review.

1.x skills: `crav1-tighten-and-plan-ready-to-build`. Status: `not yet`. 24 functions.

| Function | 1.x skill | 1.x source | 2.0 home | Status | Note |
| --- | --- | --- | --- | --- | --- |
| Step 2: architecture review always runs inside the walk, writes nothing, and is not replaced by tightening | `crav1-tighten-and-plan-ready-to-build` | `crav1-tighten-and-plan-ready-to-build/references/steps.md` · 1.119.0 | none yet | not yet | |
| Step 3: tighten-spec one issue at a time; an issue that only repeats an open question goes to step 4 as `Left for /crav1-resolve-open-questions: I3, I10.` | `crav1-tighten-and-plan-ready-to-build` | `crav1-tighten-and-plan-ready-to-build/references/steps.md` · 1.119.0 | none yet | not yet | |
| Step 4: resolve-open-questions; nothing to settle is said in one line | `crav1-tighten-and-plan-ready-to-build` | `crav1-tighten-and-plan-ready-to-build/references/steps.md` · 1.119.0 | none yet | not yet | |
| One multi-select extras card after step 4, with `None, go to plan` always present, at most three extras | `crav1-tighten-and-plan-ready-to-build` | `crav1-tighten-and-plan-ready-to-build/references/steps.md` · 1.130.0 | none yet | not yet | |
| Extra: `/crav1-show-or-ask-open-questions` when a kept question is for someone else | `crav1-tighten-and-plan-ready-to-build` | `crav1-tighten-and-plan-ready-to-build/references/steps.md` · 1.119.0 | none yet | not yet | |
| Extra: `/crav1-review-security` when the spec touches trust, access, or personal data | `crav1-tighten-and-plan-ready-to-build` | `crav1-tighten-and-plan-ready-to-build/references/steps.md` · 1.119.0 | none yet | not yet | |
| Extra: `/crav1-model-data` when the spec is about stored data with no saved model | `crav1-tighten-and-plan-ready-to-build` | `crav1-tighten-and-plan-ready-to-build/references/steps.md` · 1.119.0 | none yet | not yet | |
| Extra: research helper (flag a question that needs a technology or scaling choice); no slash command | `crav1-tighten-and-plan-ready-to-build` | `crav1-tighten-and-plan-ready-to-build/references/steps.md` · 1.119.0 | none yet | not yet | |
| Extra: `/crav1-design-architecture` is named, not opened, when an architecture change is undecided | `crav1-tighten-and-plan-ready-to-build` | `crav1-tighten-and-plan-ready-to-build/references/steps.md` · 1.181.0 | none yet | not yet | |
| Extra: `/crav1-suggest-tests-for-code` when the spec names existing code and the acceptance lines name no checks | `crav1-tighten-and-plan-ready-to-build` | `crav1-tighten-and-plan-ready-to-build/references/steps.md` · 1.119.0 | none yet | not yet | |
| A finished extra is recorded as `- Extra: <name>` with the yes that ran it; earlier steps stay done | `crav1-tighten-and-plan-ready-to-build` | `crav1-tighten-and-plan-ready-to-build/references/progress.md` · 1.127.0 | none yet | not yet | |
| `cover --yes`: count a write made outside the walk as part of it, naming no extra | `crav1-tighten-and-plan-ready-to-build` | `crav1-tighten-and-plan-ready-to-build/references/progress.md` · 1.127.0 | none yet | not yet | |
| UI step before the plan: `ui_screens.py status` decides, then `/crav1-design-ui` runs inside the walk and records `- Extra: design-ui` | `crav1-tighten-and-plan-ready-to-build` | `crav1-tighten-and-plan-ready-to-build/references/steps.md` · 1.211.0 | none yet | not yet | |
| When the plan's UI gate has no signed-off screen the walk pauses with `Paused at plan-from-spec.` and names `/crav1-design-ui` and `/crav1-record-approval` | `crav1-tighten-and-plan-ready-to-build` | `crav1-tighten-and-plan-ready-to-build/references/steps.md` · 1.211.0 | none yet | not yet | |
| Step 5: plan-from-spec writes `plan.md`, `tasks.md`, and an `## Approval needed` item; the walk writes none of them | `crav1-tighten-and-plan-ready-to-build` | `crav1-tighten-and-plan-ready-to-build/references/steps.md` · 1.119.0 | none yet | not yet | |
| After the plan, `unlinked` lists kept-open questions with no `Blocks:` line; none says so and records the plan step | `crav1-tighten-and-plan-ready-to-build` | `crav1-tighten-and-plan-ready-to-build/references/steps.md` · 1.125.0 | none yet | not yet | |
| Card `Set which tasks each kept-open question holds`: `one batch` (Recommended) or `one by one` | `crav1-tighten-and-plan-ready-to-build` | `crav1-tighten-and-plan-ready-to-build/references/steps.md` · 1.125.0 | none yet | not yet | prints a findings table before the card |
| The batch writes `Blocks: T#`, `Blocks: none (reason)`, or `Blocks: whole slice` and the matching Risk wording (`kept open; blocks T2, T4 until resolved.`) | `crav1-tighten-and-plan-ready-to-build` | `crav1-tighten-and-plan-ready-to-build/references/steps.md` · 1.125.0 | none yet | not yet | the only spec and plan write the walk makes itself |
| Step 6, spec behind the code: one add-to-spec card before the plan review, from a `code-drift` recheck | `crav1-tighten-and-plan-ready-to-build` | `crav1-tighten-and-plan-ready-to-build/references/steps.md` · 1.194.0 | none yet | not yet | |
| `review-packet`: scoped plan-reviewer input (changed tasks, their spec sections by line range, Risks) written outside the repo; `quick` for a small delta | `crav1-tighten-and-plan-ready-to-build` | `crav1-tighten-and-plan-ready-to-build/references/steps.md` · 1.197.0 | none yet | not yet | `--since`, `--tasks`, `--out` |
| Step 6: review-plan then tighten-plan; review writes the `Reviewed:` line, the open count comes from `plan_check.py open-count` | `crav1-tighten-and-plan-ready-to-build` | `crav1-tighten-and-plan-ready-to-build/references/steps.md` · 1.119.0 | none yet | not yet | |
| Tighten-plan batch card with a findings table printed first; never the words `table above` without the table | `crav1-tighten-and-plan-ready-to-build` | `crav1-tighten-and-plan-ready-to-build/references/steps.md` · 1.145.0 | none yet | not yet | |
| Cards describe a change as proposed (`would update the plan's Risks`) and say it was done only after the yes | `crav1-tighten-and-plan-ready-to-build` | `crav1-tighten-and-plan-ready-to-build/references/common.md` · 1.197.0 | none yet | not yet | |
| Plan-from-spec housekeeping (Risks wording, Trace shas, header lines) applied with no card and one summary line | `crav1-tighten-and-plan-ready-to-build` | `crav1-tighten-and-plan-ready-to-build/references/steps.md` · 1.196.0 | none yet | not yet | |

### C079: Send a plan finding back to the spec and continue

Jump back from a spec-tagged plan finding to the skill that owns it, record it, and rerun what changed.

1.x skills: `crav1-tighten-and-plan-ready-to-build`. Status: `not yet`. 10 functions.

| Function | 1.x skill | 1.x source | 2.0 home | Status | Note |
| --- | --- | --- | --- | --- | --- |
| `spec-finding` jump-back card: `Fix it in the spec first (Recommended)` (or `Record the code in the spec first`) or `Keep it as an open point and go on` | `crav1-tighten-and-plan-ready-to-build` | `crav1-tighten-and-plan-ready-to-build/references/steps.md` · 1.135.0 | none yet | not yet | |
| `spec-finding` picks the owner skill: `--kind code-drift` goes to add-to-spec, `--kind spec-text` to tighten-spec, unclear stays tighten-spec | `crav1-tighten-and-plan-ready-to-build` | `crav1-tighten-and-plan-ready-to-build/references/steps.md` · 1.194.0 | none yet | not yet | |
| `spec-finding` already fixed: re-reads `spec.md` and `Synced at:` lines and records `already-done` with no card | `crav1-tighten-and-plan-ready-to-build` | `crav1-tighten-and-plan-ready-to-build/references/steps.md` · 1.194.0 | none yet | not yet | `--expect`, `--code-repo`; a still-missing fix returns the card again |
| `spec-finding --kind stale-wording`: leftover wording is patched through `stale_state_lines.py` after a short card, not a full jump back | `crav1-tighten-and-plan-ready-to-build` | `crav1-tighten-and-plan-ready-to-build/references/steps.md` · 1.207.0 | none yet | not yet | |
| `spec-finding` same-or-new card for a close reword (`same recorded finding` or `this is new`); `--match-key`, `--new`, `--topic` | `crav1-tighten-and-plan-ready-to-build` | `crav1-tighten-and-plan-ready-to-build/references/steps.md` · 1.146.0 | none yet | not yet | |
| `spec-finding --notes-only` and `--no-scope-drift`: a notes-only patch with no scope drift covers the plan steps | `crav1-tighten-and-plan-ready-to-build` | `crav1-tighten-and-plan-ready-to-build/scripts/walk_progress.py` · 1.207.0 | none yet | not yet | |
| A plan-tagged finding stays in tighten-plan and is never passed to `spec-finding` | `crav1-tighten-and-plan-ready-to-build` | `crav1-tighten-and-plan-ready-to-build/references/steps.md` · 1.135.0 | none yet | not yet | |
| A jump back records `- Jump-back: P#` (Result jumped, `Continue:`, `Key:`, `Topic:`, `Alias:`); a return records `- Open point: P#` | `crav1-tighten-and-plan-ready-to-build` | `crav1-tighten-and-plan-ready-to-build/references/progress.md` · 1.146.0 | none yet | not yet | |
| After a jump back: rerun plan-from-spec for the changed parts, review, tighten, then the ready check, with no pause | `crav1-tighten-and-plan-ready-to-build` | `crav1-tighten-and-plan-ready-to-build/references/steps.md` · 1.196.0 | `v2/crav1_2/parts.py` | not yet | partial: a finding that names a part and what it touched gives a plan that reruns that part and only its dependents, ending with the next command (test_parts.py::FindingNamesAPart::test_a_finding_reruns_that_part_and_its_dependents_only); the planner is read-only and no walk runs the parts |
| The walk edits no spec, plan, or tasks file on a jump back and never writes `Reviewed:` or `verify.md` | `crav1-tighten-and-plan-ready-to-build` | `crav1-tighten-and-plan-ready-to-build/SKILL.md` · 1.119.0 | none yet | not yet | |

### C080: Record each walk step and reopen only what changed

Stamp each step with file versions, reopen only steps whose sections changed, and settle stamp-only conflicts.

1.x skills: `crav1-tighten-and-plan-ready-to-build`, `crav1-tighten-plan`. Status: `partial`. 29 functions, 1 of them new by decision 13.

| Function | 1.x skill | 1.x source | 2.0 home | Status | Note |
| --- | --- | --- | --- | --- | --- |
| `record --step <id> --result <result> --yes`: one step per call, the script stamps `Done`, `--when` is refused, no `--yes` writes nothing and exits 2 | `crav1-tighten-and-plan-ready-to-build` | `crav1-tighten-and-plan-ready-to-build/references/progress.md` · 1.127.0 | planned: walk step events from the new 2.0 walk skill | not yet | decision 13: a walk step is recorded as an event; partial: `part-finish <flow> <slug> <part>` appends one `part.finished` per call, with the engine's time and the fingerprints of what the part read and wrote, and refuses an unknown flow, slice or part with nothing written (test_parts.py::FindingNamesAPart::test_the_write_words_refuse_unknown_parts_and_write_nothing); no result words, no yes gate, and no walk skill calls it yet |
| The save rides on the step's last yes; a step with no card gets one fallback card `Save it` or `Not now` | `crav1-tighten-and-plan-ready-to-build` | `crav1-tighten-and-plan-ready-to-build/references/steps.md` · 1.196.0 | planned: walk step events from the new 2.0 walk skill | not yet | decision 13 |
| Result words: `done`, `nothing-to-do` (keeps an earlier done), `skipped`, `applied`, `reapplied`, `ready`, `ready-partial`, `not-ready` | `crav1-tighten-and-plan-ready-to-build` | `crav1-tighten-and-plan-ready-to-build/references/progress.md` · 1.132.0 | planned: walk step events from the new 2.0 walk skill | not yet | decision 13: the result is part of the step event |
| A step with nothing to do says so in one line and records `nothing-to-do` with its versions | `crav1-tighten-and-plan-ready-to-build` | `crav1-tighten-and-plan-ready-to-build/references/steps.md` · 1.119.0 | planned: walk step events from the new 2.0 walk skill | not yet | decision 13: recorded as an event, with no hash versions |
| Step versions: first 12 hex of a SHA-256 of the normalized text (`Spec`, `Plan`, `Tasks`, `Verify`); `Content stamp: normalized` | `crav1-tighten-and-plan-ready-to-build` | `crav1-tighten-and-plan-ready-to-build/references/progress.md` · 1.138.0 | none yet | dropped (decision 13, 2026-12-02) | hash stamps are dropped; the event log says what changed and when |
| Progress marks do not count: checkbox, `(PR n)`, `(PR n, merged)`, a trailing `(done)` or `merged`, and line endings | `crav1-tighten-and-plan-ready-to-build` | `crav1-tighten-and-plan-ready-to-build/references/progress.md` · 1.138.0 | planned: reopen rules in the new 2.0 walk skill | not yet | decision 13: a progress mark is not a real section edit and reopens nothing; partial: part fingerprints ignore line endings, trailing spaces and file times (test_parts.py::ChangedSection::test_crlf_and_lf_give_the_same_fingerprint, ::Fingerprints::test_content_not_line_ends_or_trailing_space); a tick or `(PR n)` mark in `tasks.md` still changes the `tasks` input |
| `Spec body:` and `Questions version:` split the spec stamp; an edit inside `## Open questions` reopens only resolve-open-questions | `crav1-tighten-and-plan-ready-to-build` | `crav1-tighten-and-plan-ready-to-build/references/progress.md` · 1.137.0 | `v2/crav1_2/parts.py` | ported (test_parts.py::ChangedSection::test_changed_words_name_the_input) | decision 13: keep reopening only the dependent steps on a real section edit, without stamps |
| `Section stamps:` per step and `Question ids:` on resolve-open-questions; a spec edit reopens from the first step that owns the changed section | `crav1-tighten-and-plan-ready-to-build` | `crav1-tighten-and-plan-ready-to-build/references/section-reopen.md` · 1.148.0 | `v2/crav1_2/parts.py` | ported (test_parts.py::ChangedSection::test_one_changed_section_reruns_its_readers_and_their_downstream) | decision 13: keep the section-based reopen; the stamps themselves go |
| `reopen_line` says what changed and which steps reopen; only `changed_questions` are re-asked | `crav1-tighten-and-plan-ready-to-build` | `crav1-tighten-and-plan-ready-to-build/references/section-reopen.md` · 1.148.0 | planned: reopen rules in the new 2.0 walk skill | not yet | decision 13: the reopen reason is recorded as an event; partial: `flow plan` names each rerun part with the input that changed (`it reads Constraints (spec:constraints), which changed since it finished`) and each skipped part (test_parts.py::ChangedSection::test_one_changed_section_reruns_its_readers_and_their_downstream); there is no re-ask of only the changed questions |
| `## Match`, `## In the code`, `## Trace`, a `Synced at:` line or section, `## Approval needed`, and an already answered question reopen nothing (`restamp_only`) | `crav1-tighten-and-plan-ready-to-build` | `crav1-tighten-and-plan-ready-to-build/references/section-reopen.md` · 1.215.0 | planned: reopen rules in the new 2.0 walk skill | not yet | decision 13: these are not real section edits; partial: a section no part reads reruns nothing; an edit of `## Approval needed` reruns nothing (test_parts.py::ChangedSection::test_touching_the_file_or_another_section_reruns_nothing); Match, In the code, Trace and Synced at follow the same rule but are not tested, and answering a question changes the Open questions input, so cut-tasks reruns |
| A plan or tasks change reopens the plan review and ready check; a `verify.md` change reopens nothing | `crav1-tighten-and-plan-ready-to-build` | `crav1-tighten-and-plan-ready-to-build/references/section-reopen.md` · 1.136.0 | planned: reopen rules in the new 2.0 walk skill | not yet | decision 13 |
| Reopen card per reopened step: plain question, `nothing new` or `rerun`, `card` token, never folded into another card | `crav1-tighten-and-plan-ready-to-build` | `crav1-tighten-and-plan-ready-to-build/references/progress.md` · 1.164.0 | planned: reopen rules in the new 2.0 walk skill | not yet | decision 13 |
| `clear --step <id> --card <token> --yes` refreshes one reopened step; without the token it refuses with `ask the reopen card first`; `still-reopened` when nothing cleared | `crav1-tighten-and-plan-ready-to-build` | `crav1-tighten-and-plan-ready-to-build/scripts/walk_progress.py` · 1.207.0 | planned: walk step events from the new 2.0 walk skill | not yet | decision 13: clearing a reopen is an event; partial: finishing a reopened part again (`part-finish`) clears it, and when its outputs did not change nothing downstream reruns (test_parts.py::FindingNamesAPart::test_reopen_records_the_finding_and_the_plan_follows_it); no card token and no `still-reopened` reply |
| `readiness --covered <step>`: a reopen caused only by a fact this walk just recorded gets no card, `auto_clear` and one line | `crav1-tighten-and-plan-ready-to-build` | `crav1-tighten-and-plan-ready-to-build/references/progress.md` · 1.196.0 | planned: reopen rules in the new 2.0 walk skill | not yet | decision 13 |
| `readiness --stale-seen` (or a `Stale since` research line dated on or after the last walk Done) makes reopen cards recommend `rerun` | `crav1-tighten-and-plan-ready-to-build` | `crav1-tighten-and-plan-ready-to-build/references/progress.md` · 1.207.0 | planned: reopen rules in the new 2.0 walk skill | not yet | decision 13 |
| `ack-stamps --yes` acknowledges one shared `Done` stamp; `done_stamp_warning` says steps were recorded together | `crav1-tighten-and-plan-ready-to-build` | `crav1-tighten-and-plan-ready-to-build/references/progress.md` · 1.127.0 | none yet | dropped (decision 13, 2026-12-02) | `ack-stamps` is dropped with the hash stamps |
| `resolve-stamps --yes` settles a merge conflict in `walk-progress.md` that is only hash or branch-run lines (`--settle-stamps`, `--ours-root`, `--theirs-root`) | `crav1-tighten-and-plan-ready-to-build` | `crav1-tighten-and-plan-ready-to-build/scripts/walk_progress.py` · 1.139.0 | none yet | dropped (decision 13, 2026-12-02) | `resolve-stamps` is dropped with the hash stamps; walk events merge with the decision 18 union merge |
| `restamp-covered --yes`: restamp steps whose only change is a `restamp_only` section | `crav1-tighten-and-plan-ready-to-build` | `crav1-tighten-and-plan-ready-to-build/scripts/walk_progress.py` · 1.148.0 | none yet | dropped (decision 13, 2026-12-02) | with no hash stamps there is nothing to restamp; those sections reopen nothing |
| `branch-status` writes a `## Branch runs` line per whole-branch run; `resume` returns `branch_runs`; a file with only those lines is not a paused walk | `crav1-tighten-and-plan-ready-to-build` | `crav1-tighten-and-plan-ready-to-build/references/progress.md` · 1.155.0 | planned: walk step events from the new 2.0 walk skill | not yet | decision 13: a branch run is recorded as an event |
| Paused: `Paused at <step>.` then Run next with the continue command, `continues from <step>`, and `Uncommitted:` | `crav1-tighten-and-plan-ready-to-build` | `crav1-tighten-and-plan-ready-to-build/references/progress.md` · 1.154.0 | planned: new 2.0 walk skill | not yet | decision 12 |
| A broken `walk-progress.md` (an unknown line) is refused | `crav1-tighten-and-plan-ready-to-build` | `crav1-tighten-and-plan-ready-to-build/scripts/walk_progress.py` · 1.146.0 | `v2/crav1_2/slice_read.py` | ported (test_ready_check.py::Parity::test_broken_walk_progress_is_refused_by_both) | 1.x message is inside the 2.0 refusal |
| `walk-progress.md` question ids written as `id@hash=a` are read | `crav1-tighten-and-plan-ready-to-build` | `crav1-tighten-and-plan-ready-to-build/references/progress.md` · 1.148.0 | `v2/crav1_2/slice_read.py` | ported (test_ready_check.py::Parity::test_walk_progress_question_ids_as_1x_writes_them) | 2.0 still reads the 1.x file; decision 13 records new walk steps as events |
| Walk steps and reopen reasons are recorded as events in `.crav1-2/events.jsonl`, in place of hash stamps in `walk-progress.md` | none (new) | owner decision 13, 2026-12-02 | planned: walk step events from the new 2.0 walk skill | not yet (new by decision 13) | partial: `part.started`, `part.finished` (with input and output fingerprints) and `part.reopened` (with reason and finding) are events written by `part-finish` and `part-reopen`, and fold the same in any order (test_parts.py::Events::test_new_kinds_append_fold_and_load, ::FindingNamesAPart::test_reopen_records_the_finding_and_the_plan_follows_it); no walk skill writes them yet |
| The tasks stamp ignores a `(live yes: …)` note, as it ignores a checkbox and `(PR n)`; one function owns what the stamp ignores | `crav1-tighten-and-plan-ready-to-build` | `crav1-tighten-and-plan-ready-to-build/scripts/walk_progress.py` · 1.218.0 | none yet | not yet | |
| Tighten-plan refreshes the walk's tasks fingerprint when it finishes (`walk_progress.py tasks-stamp`); ticks and live-yes notes leave it, a real task change moves it | `crav1-tighten-plan` | `crav1-tighten-plan/references/issues.md` · 1.219.0 | none yet | not yet | |
| The kit's own writes to `tasks.md` (guided-steps block, ticks, claim markers) do not reopen the plan review; a real edit to a task's text, order or size does, and the reason names the tasks | `crav1-tighten-and-plan-ready-to-build` | `crav1-tighten-and-plan-ready-to-build/scripts/walk_progress.py` · 1.222.0 | none yet | not yet | |
| Every way out of a tighten-plan run that patched `plan.md` or `tasks.md`, a stop part-way included, refreshes both fingerprints of the walk's plan review step | `crav1-tighten-plan` | `crav1-tighten-and-plan-ready-to-build/scripts/walk_progress.py` · 1.225.0 | none yet | not yet | |
| A `(PR n, merged)` or `merged` mark in the `Branches` paragraph of `tasks.md` is ignored by the fingerprint, as on task lines and Match `Branch:` lines | `crav1-tighten-and-plan-ready-to-build` | `crav1-tighten-and-plan-ready-to-build/scripts/walk_progress.py` · 1.225.0 | none yet | not yet | |
| A reopened step's card recommends Redo only when something besides the reopen keeps the slice from being ready, or the walk saw something stale; otherwise it recommends keeping the step | `crav1-tighten-and-plan-ready-to-build` | `crav1-tighten-and-plan-ready-to-build/references/section-reopen.md` · 1.225.0 | none yet | not yet | |

### C081: End the spec walk with the ready check

Run the ready check inside the walk, record its result, and offer jump-back or waiting lines.

1.x skills: `crav1-tighten-and-plan-ready-to-build`. Status: `partial`. 27 functions.

| Function | 1.x skill | 1.x source | 2.0 home | Status | Note |
| --- | --- | --- | --- | --- | --- |
| Reopened steps found by the stamps block ready; 2.0 only names them under `compare-1x` | `crav1-tighten-and-plan-ready-to-build` | `crav1-tighten-and-plan-ready-to-build/references/readiness.md` · 1.148.0 | `v2/docs/ready-check-parity.md` | not yet | deliberate difference: step-stamp drift is not judged; same test as above shows 2.0 naming the step |
| Ready check: `readiness --root <folder>` builds the rows from the spec folder; `--json <file>` takes a rows file | `crav1-tighten-and-plan-ready-to-build` | `crav1-tighten-and-plan-ready-to-build/scripts/walk_progress.py` · 1.146.0 | `v2/skills/crav1-2-ready-check/` | not yet | partial: 2.0 builds rows from the slice, no rows-file input |
| Ready check output modes: brief (default), `--full` JSON, `--text` reply only | `crav1-tighten-and-plan-ready-to-build` | `crav1-tighten-and-plan-ready-to-build/scripts/walk_progress.py` · 1.156.0 | `v2/skills/crav1-2-ready-check/` | not yet | partial: 2.0 has `plain` text and no full JSON mode for users |
| `--write-map` writes `build-map.md` during the ready check | `crav1-tighten-and-plan-ready-to-build` | `crav1-tighten-and-plan-ready-to-build/scripts/walk_progress.py` · 1.128.0 | none yet | not yet | deliberate difference: 2.0 writes nothing |
| `--user` and `--branch`: whose claim counts as yours, and only on the branch being walked | `crav1-tighten-and-plan-ready-to-build` | `crav1-tighten-and-plan-ready-to-build/scripts/walk_progress.py` · 1.160.0 | `v2/skills/crav1-2-ready-check/` | not yet | nearest 2.0 test: `test_ready_check.py::Parity::test_own_claim_is_not_held`; partial: 2.0 has the `user <name>` word and no branch scoping |
| Ready check buckets, reasons, counts, and result equal the standalone ready check | `crav1-tighten-and-plan-ready-to-build` | `crav1-tighten-and-plan-ready-to-build/references/readiness.md` · 1.133.0 | `v2/crav1_2/ready_check.py` | ported (test_ready_check.py::Parity::test_all_ready) | each rule is mapped in the crav1-tasks-ready-to-build ledger |
| `ready-partial` result is not a `not-ready` mark and the walk records `Result: ready-partial` | `crav1-tighten-and-plan-ready-to-build` | `crav1-tighten-and-plan-ready-to-build/references/readiness.md` · 1.132.0 | `v2/crav1_2/ready_check.py` | not yet | 2.0 decides the result but records nothing (nearest 2.0 test: `test_ready_check.py::Parity::test_waiting_on_an_approval`); the result is read-only in 2.0; no record |
| Needs verify is named and not started; the walk never writes `verify.md` | `crav1-tighten-and-plan-ready-to-build` | `crav1-tighten-and-plan-ready-to-build/references/readiness.md` · 1.169.0 | `v2/crav1_2/ready_check.py` | ported (test_ready_check.py::Parity::test_broken_side_files) | bucket only; the `/crav1-verify-build-against-spec` entry is not printed |
| A held task with a whole-slice question reads `Holds the whole slice.` | `crav1-tighten-and-plan-ready-to-build` | `crav1-tighten-and-plan-ready-to-build/references/readiness.md` · 1.137.0 | `v2/crav1_2/ready_check.py` | ported (test_ready_check.py::Parity::test_question_without_blocks_holds_the_whole_slice) | |
| Print the script's `reply` word for word, with `Source:`, `Build map:` and the zoom lines, once, never the raw output | `crav1-tighten-and-plan-ready-to-build` | `crav1-tighten-and-plan-ready-to-build/references/readiness.md` · 1.176.0 | `v2/skills/crav1-2-ready-check/` | not yet | partial: 2.0 prints its own text once, no such closing lines |
| `question_aliases`: `Same question: "<text>" kept as "<matched>". Say this is new to split it.` and `--new-question <key>` | `crav1-tighten-and-plan-ready-to-build` | `crav1-tighten-and-plan-ready-to-build/references/readiness.md` · 1.146.0 | `v2/crav1_2/ready_check.py` | not yet | partial: 2.0 matches a reworded kept question (`_alias_kept`) but has no line and no split option |
| A reopened step blocks ready, except resolve-open-questions alone when something can start, and the ready check's own old record | `crav1-tighten-and-plan-ready-to-build` | `crav1-tighten-and-plan-ready-to-build/references/readiness.md` · 1.150.0 | none yet | not yet | |
| Not-ready while tasks can start: Run next names the first real step (`T5 waits until the reopened /crav1-tighten-plan step finishes:`), `because` | `crav1-tighten-and-plan-ready-to-build` | `crav1-tighten-and-plan-ready-to-build/references/readiness.md` · 1.163.0 | none yet | not yet | |
| `Not ready: T12 is blocked (<reason>). T3 and T4 can start once that is cleared.` line (`hard_hit`) | `crav1-tighten-and-plan-ready-to-build` | `crav1-tighten-and-plan-ready-to-build/references/readiness.md` · 1.198.0 | none yet | not yet | |
| Jump-back offer only on rows with `can_jump_back`: jump back (Recommended), `nothing new`, or stop | `crav1-tighten-and-plan-ready-to-build` | `crav1-tighten-and-plan-ready-to-build/references/readiness.md` · 1.119.0 | none yet | not yet | |
| Only waiting rows and not-ready: no jump back, `Waiting: <n> tasks wait on open questions (<who>).` and `/crav1-show-or-ask-open-questions <slug>` | `crav1-tighten-and-plan-ready-to-build` | `crav1-tighten-and-plan-ready-to-build/references/readiness.md` · 1.137.0 | none yet | not yet | partial: 2.0 names `/crav1-2-link-to-spec` when the SoT has an answer |
| `Resume the walk when the answers from person A and the project team arrive:` only when held questions exist; a repeated question reads `same question as T26` | `crav1-tighten-and-plan-ready-to-build` | `crav1-tighten-and-plan-ready-to-build/references/readiness.md` · 1.198.0 | none yet | not yet | |
| Record after the ready check: `Result: ready`, `ready-partial`, or `not-ready` with `Verify version:`, one `record` call | `crav1-tighten-and-plan-ready-to-build` | `crav1-tighten-and-plan-ready-to-build/references/readiness.md` · 1.150.0 | none yet | not yet | deliberate difference: 2.0 writes nothing |
| `record_unchanged` skips the card and the write; `record_quiet` (`Recorded: not-ready (was ready-partial).`) records with no card | `crav1-tighten-and-plan-ready-to-build` | `crav1-tighten-and-plan-ready-to-build/references/readiness.md` · 1.198.0 | none yet | not yet | |
| Your own task pushed and waiting reads `T30 is yours and waits for PR 85's merge.`; other ready tasks still go to Run next | `crav1-tighten-and-plan-ready-to-build` | `crav1-tighten-and-plan-ready-to-build/references/readiness.md` · 1.199.0 | `v2/crav1_2/ready_check.py` | folded into crav1-2-ready-check | no test proves it |
| `Continue the build walk on <branch>:` Run next when a branch run in `walk-progress.md` is unmerged and its log is not at `comment`, `wait-merge`, or `merge-pr` | `crav1-tighten-and-plan-ready-to-build` | `crav1-tighten-and-plan-ready-to-build/references/readiness.md` · 1.155.0 | none yet | not yet | |
| Label `Commit the updated build map:` when the only uncommitted file is `build-map.md`; `Uncommitted:` line when `walk-progress.md` is not committed | `crav1-tighten-and-plan-ready-to-build` | `crav1-tighten-and-plan-ready-to-build/references/readiness.md` · 1.198.0 | none yet | not yet | |
| Ready only when `result` is `ready` and `start_build` is false; the ending ends with Run next and no `Next:` line | `crav1-tighten-and-plan-ready-to-build` | `crav1-tighten-and-plan-ready-to-build/references/readiness.md` · 1.153.0 | `v2/crav1_2/ready_check.py` | ported (test_ready_check.py::Parity::test_all_ready) | test asserts no `Next:` line and a closing Run next |
| `unlinked --root`: list kept-open questions with no `Blocks:` line; writes nothing | `crav1-tighten-and-plan-ready-to-build` | `crav1-tighten-and-plan-ready-to-build/scripts/walk_progress.py` · 1.125.0 | none yet | not yet | |
| `fix-loop --root --pick --yes --text` (a preview exits 0 and writes nothing) | `crav1-tighten-and-plan-ready-to-build` | `crav1-tighten-and-plan-ready-to-build/scripts/walk_progress.py` · 1.161.0 | none yet | not yet | |
| `pr-author --root --pr --name --branch` and `code-repo --root --pr --repo --branch` record answers in the PR's build-progress file | `crav1-tighten-and-plan-ready-to-build` | `crav1-tighten-and-plan-ready-to-build/scripts/walk_progress.py` · 1.177.1 | none yet | not yet | deliberate difference: 2.0 rewrites no PR author lines |
| Shared ending and fetch wrappers `walk_ending.py` and `repo_sync.py` in this skill | `crav1-tighten-and-plan-ready-to-build` | `crav1-tighten-and-plan-ready-to-build/scripts/walk_ending.py` · 1.156.0 | none yet | not yet | |

### C082: Check which tasks are ready to build and name the next step

Run the ready check for one spec or all specs, then lead with catch-up steps, one block per ready branch, held tasks and waiting lines.

1.x skills: `crav1-tasks-ready-to-build`. Status: `partial`. 29 functions.

| Function | 1.x skill | 1.x source | 2.0 home | Status | Note |
| --- | --- | --- | --- | --- | --- |
| Run with no word: the brief reply (header, counts row, `Result:`, ending, `Source:`, `Build map:`) | `crav1-tasks-ready-to-build` | `crav1-tasks-ready-to-build/SKILL.md` · 1.156.0 | `v2/skills/crav1-2-ready-check/` | not yet | partial: 2.0 prints its own reply (buckets, reasons, blocking questions, one `Run next:`), no `Source:` or `Build map:` lines |
| `full` word: long form with per-task lists and the Order line | `crav1-tasks-ready-to-build` | `crav1-tasks-ready-to-build/SKILL.md` · 1.156.0 | `v2/skills/crav1-2-ready-check/` | not yet | partial: 2.0 has one reply shape and no brief/full split, no Order line |
| `build-map` word: show only the short map summary (each wave, its Overlap lines) | `crav1-tasks-ready-to-build` | `crav1-tasks-ready-to-build/SKILL.md` · 1.69.0 | none yet | not yet | |
| Scope by an exact slug folder | `crav1-tasks-ready-to-build` | `crav1-tasks-ready-to-build/scripts/resolve_spec.py` · 1.137.0 | `v2/skills/crav1-2-ready-check/` | ported (test_ready_check.py::ReadOnly::test_cli_words_and_refusals) | 2.0 takes the exact slug only; an unknown slug is refused (same test) |
| Scope by a loose name: hyphen and space forms (`orders 1.0`), playbook basename, spec title, work-item name, or an ordered token subsequence (`cc 1.0`) | `crav1-tasks-ready-to-build` | `crav1-tasks-ready-to-build/scripts/resolve_spec.py` · 1.137.0 | none yet | not yet | |
| Several scope matches: list them and stop; no match: list the nearest slugs | `crav1-tasks-ready-to-build` | `crav1-tasks-ready-to-build/scripts/resolve_spec.py` · 1.137.0 | `v2/skills/crav1-2-ready-check/` | not yet | partial: 2.0 refuses an unknown slug and two slugs (test_cli_words_and_refusals) but lists no nearest slugs |
| No slug: check every folder under `docs/specs/` that has `tasks.md`, skipping `_template` | `crav1-tasks-ready-to-build` | `crav1-tasks-ready-to-build/SKILL.md` · 1.54.0 | `v2/skills/crav1-2-ready-check/` | not yet | partial: with no slug 2.0 stops and lists the folders that have `tasks.md`, it does not check them all |
| A folder with `spec.md` and no `tasks.md` is listed once as `no tasks yet (run /crav1-plan-from-spec)` | `crav1-tasks-ready-to-build` | `crav1-tasks-ready-to-build/SKILL.md` · 1.54.0 | none yet | not yet | |
| Fetch the specs repo first; behind or diverged stops with Run next `git pull --no-rebase`; ahead adds a push Waiting line; offline is said once | `crav1-tasks-ready-to-build` | `crav1-tasks-ready-to-build/references/claims-and-sync.md` · 1.151.0 | none yet | not yet | 2.0 reads local files only and does no git |
| Run next: one block per ready branch (bold branch, plan-step sentence, open tasks in walk order, `Run the whole branch:`, `Run only T#, the first task:`, or `Run T#:` for one task, `---` between blocks) | `crav1-tasks-ready-to-build` | `crav1-tasks-ready-to-build/references/build-map.md` · 1.164.0 | `v2/skills/crav1-2-ready-check/` | not yet | partial: 2.0 prints `N tasks can start.` and one command that reruns the ready check, no branch blocks |
| The ready check reply has no `Next:` line, only `Run next:` | `crav1-tasks-ready-to-build` | `crav1-tasks-ready-to-build/SKILL.md` · 1.153.0 | `v2/crav1_2/ready_check.py` | ported (test_ready_check.py::Parity::test_all_ready) | test asserts no line starts with `Next:` |
| Not-ready ending starts with the first real next step; question blocks the first task names `/crav1-resolve-open-questions <slug>` | `crav1-tasks-ready-to-build` | `crav1-tasks-ready-to-build/references/next-question.md` · 1.163.0 | `v2/crav1_2/ready_check.py` | not yet | partial: 2.0 names `/crav1-2-link-to-spec <slug>` when the SoT has an answer, otherwise its own Run next |
| Only Needs verify left: Run next `/crav1-verify-build-against-spec <slug>`; nothing left to build or verify: `nothing needed now.` with no Run next block | `crav1-tasks-ready-to-build` | `crav1-tasks-ready-to-build/references/next-verify.md` | none yet | not yet | |
| Held block: each held task on its own line under its branch, wave shown, question cut to its first sentence (about 100 characters) | `crav1-tasks-ready-to-build` | `crav1-tasks-ready-to-build/references/build-map.md` · 1.164.0 | none yet | not yet | partial: 2.0 lists blocking questions and held reasons in its own layout |
| `Waiting: <n> tasks wait on open questions (<who>)` and the open-questions entry `/crav1-show-or-ask-open-questions <slug>` | `crav1-tasks-ready-to-build` | `crav1-tighten-and-plan-ready-to-build/references/readiness.md` · 1.169.0 | none yet | not yet | |
| `**Catch up first**` block leads Run next: verify.md behind tasks.md, with `/crav1-verify-build-against-spec <slug>` | `crav1-tasks-ready-to-build` | `crav1-tasks-ready-to-build/references/verify-behind.md` · 1.167.0 | none yet | not yet | |
| Orphan verify.md row (a T# not in `tasks.md`) and a specs repo ahead of origin (`Push the specs repo (<n> commits ahead):`, `git push`) join the Catch up first block | `crav1-tasks-ready-to-build` | `crav1-tasks-ready-to-build/references/verify-behind.md` · 1.167.0 | none yet | not yet | |
| A built task whose verify failed: `T6 failed verify: <reason>.` with `Fix T6:` and `/crav1-fix-build-gaps <slug> T6`, reason cut to about 200 characters | `crav1-tasks-ready-to-build` | `crav1-tasks-ready-to-build/references/verify-behind.md` · 1.169.0 | none yet | not yet | |
| A stale `Next:` line in `verify.md` is stale only for a ticked task whose row is not current; a fresh verify is never behind | `crav1-tasks-ready-to-build` | `crav1-tasks-ready-to-build/references/verify-behind.md` · 1.169.0 | none yet | not yet | |
| Work item line: task states in Azure Boards are not read here; `/crav1-ado-sync` brings them back | `crav1-tasks-ready-to-build` | `crav1-tasks-ready-to-build/references/work-item-line.md` | none yet | not yet | |
| Shared ending builder `walk_ending.py --json` (also `--verify`) used by the ready check and the walks | `crav1-tasks-ready-to-build` | `crav1-tasks-ready-to-build/scripts/walk_ending.py` · 1.156.0 | `v2/crav1_2/ending.py` | not yet | partial: 2.0 has its own ending module, not this shape |
| `run_ending.py guard`: check an ending against the Run next rules before printing | `crav1-tasks-ready-to-build` | `crav1-tasks-ready-to-build/scripts/run_ending.py` · 1.200.0 | none yet | not yet | |
| Fetch wrapper `repo_sync.py status --repo <specs-repo>` | `crav1-tasks-ready-to-build` | `crav1-tasks-ready-to-build/scripts/repo_sync.py` · 1.151.0 | none yet | not yet | |
| When the specs repo is behind only with other slices' commits, the ready check pulls them and says one line; a stopped ready check prints no counts row of zeros | `crav1-tasks-ready-to-build` | `crav1-tasks-ready-to-build/references/claims-and-sync.md` · 1.218.0 | none yet | not yet | |
| A waiting line names the task's own pull request, or its branch with `(no pull request yet)`, and never a pull request already recorded as merged | `crav1-tasks-ready-to-build` | `crav1-tighten-and-plan-ready-to-build/scripts/walk_progress.py` · 1.220.0 | none yet | not yet | |
| Held entries show the task id and a short title; the full text stays in `tasks.md`; plural verbs for several tasks | `crav1-tasks-ready-to-build` | `crav1-tighten-and-plan-ready-to-build/scripts/walk_progress.py` · 1.220.0 | none yet | not yet | |
| The ready check lists a branch only when it has a task that can start; your own built branch with an open pull request is a Waiting line with its number | `crav1-tasks-ready-to-build` | `crav1-tighten-and-plan-ready-to-build/scripts/walk_progress.py` · 1.222.0 | none yet | not yet | |
| Held lists only branches with nothing to run; a branch with a block in Run next shows its waiting tasks' reasons there, including an open question and who has it | `crav1-tasks-ready-to-build` | `crav1-tighten-and-plan-ready-to-build/references/readiness.md` · 1.223.0 | none yet | not yet | |
| When the plan review reopens, Run next names the full walk `/crav1-tighten-and-plan-ready-to-build <slug>`, never standalone `/crav1-tighten-plan` | `crav1-tasks-ready-to-build` | `crav1-tighten-and-plan-ready-to-build/scripts/walk_progress.py` · 1.225.0 | none yet | not yet | |

### C083: Decide each task's state and the ready result

Sort every task into ready, waiting, blocked, needs verify or done, count them, and give ready, ready-partial or not-ready.

1.x skills: `crav1-tasks-ready-to-build`. Status: `partial`. 20 functions.

| Function | 1.x skill | 1.x source | 2.0 home | Status | Note |
| --- | --- | --- | --- | --- | --- |
| Ticked task with a verified row in `verify.md` is Done | `crav1-tasks-ready-to-build` | `crav1-tasks-ready-to-build/references/rules.md` · 1.54.0 | `v2/crav1_2/ready_check.py` | ported (test_ready_check.py::Parity::test_all_ready) | |
| Ticked task with no `verify.md` row, a failed row, or claimed-done-unverified is Needs verify with the row's words | `crav1-tasks-ready-to-build` | `crav1-tasks-ready-to-build/references/rules.md` · 1.54.0 | `v2/crav1_2/ready_check.py` | ported (test_ready_check.py::Parity::test_broken_side_files) | Needs verify holds only its own task, so ready branches keep their blocks (ready-partial); reason text equal to 1.x is checked by the parity compare |
| No `plan.md`: every open task is Blocked, `no plan.md (recorded)` | `crav1-tasks-ready-to-build` | `crav1-tasks-ready-to-build/references/rules.md` · 1.54.0 | `v2/crav1_2/ready_check.py` | ported (test_ready_check.py::Parity::test_no_plan) | |
| A task id written on two lines: the last line decides | `crav1-tasks-ready-to-build` | `crav1-tasks-ready-to-build/scripts/task_order.py` · 1.103.0 | `v2/crav1_2/slice_read.py` | ported (test_ready_check.py::Parity::test_repeated_task_id_reads_its_last_line) | |
| Recorded merge on the task line, a merged Match `Branch:` line, or a `merge-pr` result makes the task done; a recorded-merged task still `[ ]` is listed as needing the tick, never Ready or Next | `crav1-tasks-ready-to-build` | `crav1-tasks-ready-to-build/references/verify-behind.md` · 1.136.0 | `v2/crav1_2/slice_read.py` | ported (test_ready_check.py::Parity::test_task_merged_outside_the_walk) | |
| Counts row: Ready, Waiting, Waits in order, Blocked, Needs verify, Done | `crav1-tasks-ready-to-build` | `crav1-tasks-ready-to-build/references/rules.md` · 1.54.0 | `v2/crav1_2/ready_check.py` | ported (test_ready_check.py::Parity::test_all_ready) | counts are compared with 1.x on every fixture |
| Result `ready` when every open task can start or only waits in order | `crav1-tasks-ready-to-build` | `crav1-tasks-ready-to-build/references/rules.md` · 1.132.0 | `v2/crav1_2/ready_check.py` | ported (test_ready_check.py::Parity::test_all_ready) | |
| Result `ready-partial` when some can start and some are held | `crav1-tasks-ready-to-build` | `crav1-tasks-ready-to-build/references/rules.md` · 1.132.0 | `v2/crav1_2/ready_check.py` | ported (test_ready_check.py::Parity::test_waiting_on_an_approval) | |
| Result `not-ready` when nothing can start | `crav1-tasks-ready-to-build` | `crav1-tasks-ready-to-build/references/rules.md` · 1.132.0 | `v2/crav1_2/ready_check.py` | ported (test_ready_check.py::Parity::test_blocked_by_an_open_question) | |
| `task_state.py state`: one answer for done, tick-pending, merge-wait, open | `crav1-tasks-ready-to-build` | `crav1-tasks-ready-to-build/scripts/task_state.py` · 1.180.0 | `v2/crav1_2/ready_check.py` | not yet | partial: 2.0 has the same states inside the engine, no standalone command |
| `task_state.py clean-name`: drop a leading word like `Admin` and a trailing `(...)` tag from owner names | `crav1-tasks-ready-to-build` | `crav1-tasks-ready-to-build/scripts/task_state.py` · 1.180.0 | none yet | not yet | |
| `task_state.py commit-check`: finalize-commit decision for a task recorded merged but not ticked | `crav1-tasks-ready-to-build` | `crav1-tasks-ready-to-build/scripts/task_state.py` · 1.180.0 | none yet | not yet | |
| `task_state.py walk-start --task T#`: can the walk start this task now | `crav1-tasks-ready-to-build` | `crav1-tasks-ready-to-build/scripts/task_state.py` · 1.186.0 | none yet | not yet | engine has `ready_check.walk_starts` but no command |
| Task display name: short title from the task line (text up to the first ` (`, about 80 characters) | `crav1-tasks-ready-to-build` | `crav1-tasks-ready-to-build/scripts/task_order.py` · 1.133.0 | `v2/crav1_2/slice_read.py` | ported (test_ready_check.py::ReadOnly::test_cli_words_and_refusals) | test checks `Refund in the right currency (T2)` in the reply |
| `task_order.py` standalone: Ready, Next (task that unblocks most), `--failed`, `--json`, `--full` | `crav1-tasks-ready-to-build` | `crav1-tasks-ready-to-build/scripts/task_order.py` · 1.103.0 | none yet | dropped (decision 14, 2026-12-02) | the Next pick was replaced by one Run next block per ready branch (1.133.0, 1.164.0); the ready check's per-branch Run next block is the one answer |
| `task_invariants.py` checker: counts add up, a Blocked row is named, a ticked task is never ready, merge list order, deadlock Blocked, no `Next:` line, clean owner names, offered walk tasks can start (I1 to I8) | `crav1-tasks-ready-to-build` | `crav1-tasks-ready-to-build/scripts/task_invariants.py` · 1.180.0 | none yet | not yet | 2.0 compares fields with 1.x instead of checking invariants |
| A `tasks.md` with no task lines is a problem and the result is not-ready | `crav1-tasks-ready-to-build` | `crav1-tasks-ready-to-build/references/rules.md` | `v2/crav1_2/ready_check.py` | ported (test_ready_check.py::Parity::test_tasks_file_without_task_lines) | |
| A broken `walk-progress.md` is refused with the 1.x message | `crav1-tasks-ready-to-build` | `crav1-tighten-and-plan-ready-to-build/scripts/walk_progress.py` · 1.146.0 | `v2/crav1_2/slice_read.py` | ported (test_ready_check.py::Parity::test_broken_walk_progress_is_refused_by_both) | |
| Broken `verify.md`, `claims.md` lines and a bad side file are read and reported, not fatal | `crav1-tasks-ready-to-build` | `crav1-tasks-ready-to-build/references/rules.md` | `v2/crav1_2/slice_read.py` | ported (test_ready_check.py::Parity::test_broken_side_files) | 2.0 lists the bad event log under Problem; a `spec.md`, `plan.md`, `tasks.md`, `verify.md`, `claims.md` that is not UTF-8 is refused (test_tasks_file_that_is_not_utf8_is_refused_by_both) |
| A task line with two spaces after the checkbox is a task line | `crav1-tasks-ready-to-build` | `crav1-tasks-ready-to-build/scripts/task_state.py` · 1.219.0 | none yet | not yet | |

### C084: Know which pull requests must merge, and in what order

Hold tasks that wait on a pull request, find its owner from the host, and list the merges in order.

1.x skills: `crav1-tasks-ready-to-build`. Status: `partial`. 16 functions, 2 of them new by decision 15.

| Function | 1.x skill | 1.x source | 2.0 home | Status | Note |
| --- | --- | --- | --- | --- | --- |
| Pushed and waiting for a merge (`comment`, `wait-merge` step in `build-progress`): Waiting, not offered, with the PR number read from local files | `crav1-tasks-ready-to-build` | `crav1-tighten-and-plan-ready-to-build/references/readiness.md` · 1.171.0 | `v2/crav1_2/slice_read.py` | ported (test_ready_check.py::Parity::test_waiting_on_a_merge) | |
| A dependency pushed and verified on the same branch counts as done for its sibling tasks | `crav1-tasks-ready-to-build` | `crav1-tighten-and-plan-ready-to-build/references/readiness.md` · 1.212.0 | `v2/crav1_2/ready_check.py` | ported (test_ready_check.py::Parity::test_same_branch_task_pushed_and_verified) | |
| A task verified on an unmerged branch reads `verified on <branch>, waits for PR <n> to merge` | `crav1-tasks-ready-to-build` | `crav1-tasks-ready-to-build/SKILL.md` · 1.198.0 | `v2/crav1_2/ready_check.py` | folded into crav1-2-ready-check | only the random sweep may draw it; no named fixture; sweep draws `Implemented, verified on branch` rows with build-progress; no named fixture |
| Merge list: `Merge these PRs, in this order:` with owner and what each merge ticks; a PR whose branch has a task waiting on another PR reads `not ready to merge: T46 waits on T8 (PR 73)` | `crav1-tasks-ready-to-build` | `crav1-tasks-ready-to-build/SKILL.md` · 1.142.0 | none yet | not yet | deliberate difference: 2.0 prints no merge list |
| `Merge your PRs 71 and 73 first:` and `Ask the PR owners to merge, in this order:` Run next leads | `crav1-tasks-ready-to-build` | `crav1-tasks-ready-to-build/SKILL.md` · 1.167.0 | none yet | not yet | |
| Host lookup: ask `gh` or `az` whether a waiting pull request merged and record the merge in build-progress | `crav1-tasks-ready-to-build` | `crav1-tasks-ready-to-build/references/pr-owner.md` · 1.177.1 | planned: 2.0 walk and PR skills record a merge event | not yet | decision 15: the walk and PR skills look up the merge and record it as an event the ready check reads; the ready check stays offline (a merge nobody recorded still waits), apart from the opt-in live lookup (new row below) |
| A pull request closed without merging: `Waiting: PR <n> was closed without merging; its tasks are not done.` | `crav1-tasks-ready-to-build` | `crav1-tasks-ready-to-build/references/pr-owner.md` · 1.177.2 | planned: 2.0 walk and PR skills record a merge event | not yet | decision 15: recorded as an event the ready check reads |
| Repo first: `code repo not recorded` card, offer `docs/system/repos.md` rows, `walk_progress.py code-repo --repo` writes `Code repo:` | `crav1-tasks-ready-to-build` | `crav1-tasks-ready-to-build/references/pr-owner.md` · 1.178.0 | planned: 2.0 walk and PR skills | not yet | decision 15: asked where the lookup happens; after any repo, owner, or host answer the check runs again in the same run (1.178.0) |
| Owner of a pull request from the host, recorded as `PR author:` (`walk_progress.py pr-author`) | `crav1-tasks-ready-to-build` | `crav1-tasks-ready-to-build/references/pr-owner.md` · 1.177.1 | planned: 2.0 walk and PR skills record an owner event | not yet | decision 15: the owner is recorded as an event the ready check reads; 2.0 rewrites no PR author lines |
| Owner question offering known names (claims, PR notes, build-progress, question waiters) and `Don't know`; the answer goes to the right build-progress file by branch | `crav1-tasks-ready-to-build` | `crav1-tasks-ready-to-build/references/pr-owner.md` · 1.179.0 | planned: 2.0 walk and PR skills record an owner event | not yet | decision 15: the answer is an owner event |
| Host not reached: reason and fix under Catch up first (`az login`, `az extension add --name azure-devops`), `host_unread`, `ask_first` | `crav1-tasks-ready-to-build` | `crav1-tasks-ready-to-build/references/pr-owner.md` · 1.179.0 | planned: 2.0 walk and PR skills, and the opt-in live lookup | not yet | decision 15 |
| The walk and PR skills record a merged pull request and its owner as events; the ready check reads them and does no host lookup of its own | none (new) | owner decision 15, 2026-12-02 | planned: 2.0 walk and PR skills, read by `v2/crav1_2/ready_check.py` | not yet (new by decision 15) | |
| Opt-in live host lookup for the ready check (`gh`, `az`), only when chosen: the live result shows in that run and is flagged when it differs from the recorded events; nothing is written | none (new) | owner decision 15, 2026-12-02 | planned: opt-in add-on to `v2/skills/crav1-2-ready-check/` | not yet (new by decision 15) | the ready check stays read-only |
| A met wait (its pull request or branch already merged) does not hold the task, and the ready check offers on a yes card to clear the stale wait (`walk_progress.py clear-wait`) | `crav1-tasks-ready-to-build` | `crav1-tasks-ready-to-build/references/stale-waits.md` · 1.220.0 | none yet | not yet | |
| An `(after: <branch>)` wait counts as merged without `--code-repo`; the repo is found on its own, and you are asked only when no repo has that branch | `crav1-tasks-ready-to-build` | `crav1-tighten-and-plan-ready-to-build/scripts/walk_progress.py` · 1.221.0 | none yet | not yet | |
| A walk record's pull request comes only from its own fields (a `PR:` line or a step result), never a task title; asking the walk about one task holds it on an open pull request exactly as the ready check does, and a disagreement names the record | `crav1-tasks-ready-to-build` | `crav1-tighten-and-plan-ready-to-build/scripts/walk_progress.py` · 1.222.0 | none yet | not yet | |

### C085: Draw the build map of branches and waves

Write `build-map.md` with tasks grouped onto branches in waves, a flowchart and overlap lines, and open it in the browser.

1.x skills: `crav1-tasks-ready-to-build`. Status: `partial`. 16 functions.

| Function | 1.x skill | 1.x source | 2.0 home | Status | Note |
| --- | --- | --- | --- | --- | --- |
| `open-map` word: open the map as a zoomable page in the browser (`open_build_map.py`, vendored Mermaid and marked, `--no-open`); the reply offers it under `Build map:` as `Zoom the map in your browser:` | `crav1-tasks-ready-to-build` | `crav1-tasks-ready-to-build/references/map-page.md` · 1.162.0 | planned: map command over `v2/crav1_2/branch_map.py` | not yet | decision 16 |
| `export-map` word: write one offline HTML file with the libraries inlined, in Downloads, never inside the repo (`--out` there is refused) | `crav1-tasks-ready-to-build` | `crav1-tasks-ready-to-build/references/map-page.md` · 1.162.0 | planned: map command over `v2/crav1_2/branch_map.py` | not yet | decision 16 |
| Every run rewrites `docs/specs/<slug>/build-map.md`, ending the line `(updated)` or `(unchanged, nothing new since the last write)` | `crav1-tasks-ready-to-build` | `crav1-tasks-ready-to-build/references/build-map.md` · 1.128.0 | planned: map command over `v2/crav1_2/branch_map.py` | not yet | decision 16: a separate map command writes `build-map.md` only on request; the ready check stays read-only (test_ready_check.py::ReadOnly::test_evaluate_writes_nothing shows it); partial: `view` (and then every engine command) writes one repo-wide `sot/build-map.md` from the log and skips a view whose body is unchanged (test_sot_views.py::SotViews::test_build_map_waves, test_spec_views.py::SpecViews::test_running_view_twice_changes_nothing); no per-spec file, no `(updated)`/`(unchanged)` line, and the ready check does not write it |
| Map groups tasks onto branches: `(map:)`, then `(branch:)`, then a Branches paragraph name, then a `feat/…` name in the sentence, then the plan step name | `crav1-tasks-ready-to-build` | `crav1-tasks-ready-to-build/references/build-map.md` · 1.140.0 | `v2/crav1_2/branch_map.py` | not yet | decision 16: the map command uses this grouping; nearest 2.0 test: `test_ready_check.py::Parity::test_waiting_on_a_merge`; partial: the grouping is used for merge waits and loops only; no map file |
| Plan steps under `## Approach` own the tasks named in them; `(step: n)` on a task wins | `crav1-tasks-ready-to-build` | `crav1-tasks-ready-to-build/references/build-map.md` · 1.140.0 | `v2/crav1_2/branch_map.py` | ported (test_ready_check.py::Parity::test_branches_in_a_loop) | fixture groups tasks by plan step |
| Map fallbacks: plan with no steps, or steps that name no task, gives one branch per task, with a note in the file | `crav1-tasks-ready-to-build` | `crav1-tasks-ready-to-build/references/build-map.md` · 1.140.0 | planned: map command over `v2/crav1_2/branch_map.py` | not yet | decision 16 |
| Open task is never placed under a branch git proves merged or a done sibling's branch | `crav1-tasks-ready-to-build` | `crav1-tasks-ready-to-build/references/build-map.md` · 1.140.0 | planned: map command over `v2/crav1_2/branch_map.py` | not yet | decision 16; the 2.0 ready check does no git, so the map command would read merges from recorded events (decision 15) |
| Map row has five fields: Branch, Tasks (nested `T#` plus short name), Waits for, Question, Ready now | `crav1-tasks-ready-to-build` | `crav1-tasks-ready-to-build/references/build-map.md` · 1.185.0 | planned: map command over `v2/crav1_2/branch_map.py` | not yet | decision 16; partial: each `sot/build-map.md` line gives the wave, branch, its task handles and `Waits for:` branches, plus its pull request state (test_sot_views.py::SotViews::test_build_map_waves); no Question or Ready now field (readiness is in `sot/ready.md`) and no short task names; `build map <slug>` (read-only) adds each branch's claim, every task's unit status and the last run line to the wave lines (test_build_plan.py::Plan::test_the_map_shows_claims_and_unit_statuses) |
| Tasks field takes the short name from the `task: T# <title>` line in `work-item.md` | `crav1-tasks-ready-to-build` | `crav1-tasks-ready-to-build/references/build-map.md` · 1.133.0 | planned: map command over `v2/crav1_2/branch_map.py` | not yet | decision 16 |
| Done task stays struck through with `✓ done (PR n)`; a fully done wave folds into `<details>`; wave headings read `N branches, M can start now, K done` | `crav1-tasks-ready-to-build` | `crav1-tasks-ready-to-build/references/build-map.md` · 1.132.0 | planned: map command over `v2/crav1_2/branch_map.py` | not yet | decision 16 |
| Mermaid flowchart with waves as subgraphs; box colours green, amber, red, blue with a legend | `crav1-tasks-ready-to-build` | `crav1-tasks-ready-to-build/references/build-map.md` · 1.178.0 | planned: map command over `v2/crav1_2/branch_map.py` | not yet | decision 16 |
| `Overlap:` line under a wave for two branches sharing a `(spec: …)` requirement or a backtick path | `crav1-tasks-ready-to-build` | `crav1-tasks-ready-to-build/references/build-map.md` · 1.140.0 | planned: map command over `v2/crav1_2/branch_map.py` | not yet | decision 16 |
| `build_map.py` options: `--chat`, `--stdout`, `--root` with `--scope` for several slices | `crav1-tasks-ready-to-build` | `crav1-tasks-ready-to-build/scripts/build_map.py` · 1.140.0 | planned: map command over `v2/crav1_2/branch_map.py` | not yet | decision 16 |
| `build_map.py --recommend T#`: the branch to build a task on, with `source:`, `from:`, `because:`, `checkout:` lines; checked in the task's code repo (repo prefix, Match `Branch: <repo>`, `Repo:` line, `--code-repo`) | `crav1-tasks-ready-to-build` | `crav1-tasks-ready-to-build/references/build-map.md` · 1.140.0 | planned: map command over `v2/crav1_2/branch_map.py` | not yet | decision 16; 2.0 has no branch naming yet (git-based; deliberate difference in the ready check) |
| A build-map rewrite that changed only generated text is put back, so there is nothing to commit | `crav1-tasks-ready-to-build` | `crav1-tasks-ready-to-build/scripts/build_map.py` · 1.218.0 | none yet | not yet | |
| When `build-map.md` exists, writing an `(after: PR N)` mark rebuilds it, and so do the plan-from-spec recap and the end of tighten-plan when a plan edit changed an `(after: …)` mark | `crav1-tasks-ready-to-build` | `crav1-tasks-ready-to-build/references/build-map.md` · 1.223.0 | none yet | not yet | |

### C086: Pick a spec and the tasks to build, and set up the run

Find the spec, list ready tasks in dependency order, take one task, a range or all tasks, and set the commit style and tool approvals once.

1.x skills: `crav1-build-tasks`, `crav1-docs`. Status: `partial`. 20 functions.

| Function | 1.x skill | 1.x source | 2.0 home | Status | Note |
| --- | --- | --- | --- | --- | --- |
| Find the spec folder by @-mention or `resolve_spec.py`: exact folder, hyphen and space forms, title, ordered token subsequence | `crav1-build-tasks` | `crav1-build-tasks/SKILL.md` | none yet | not yet | |
| Several matching specs: list them and stop; no match: list nearest slugs; no name: ask which slug | `crav1-build-tasks` | `crav1-build-tasks/SKILL.md` | none yet | not yet | |
| `tasks.md` missing: stop and name `/crav1-plan-from-spec` | `crav1-build-tasks` | `crav1-build-tasks/SKILL.md` | none yet | not yet | |
| Opening question lists ready tasks in dependency order with blocked counts, the Next task first as Recommended | `crav1-build-tasks` | `crav1-build-tasks/SKILL.md` · 1.103.0 | `v2/skills/crav1-2-ready-check/`, `v2/crav1_2/build_plan.py` | not yet | partial: 2.0 lists ready and waiting tasks read-only, no pick card; `build next` lists the ready tasks of each branch in order and one Waiting line with the reason for every other task (test_build_plan.py::Plan::test_ready_waiting_and_the_ending); no blocked counts |
| Which tasks: `one-task`, `range`, `all-tasks` (one task, `T2-T5`, every unticked task until blocked) | `crav1-build-tasks` | `crav1-build-tasks/SKILL.md` | `v2/crav1_2/build_plan.py`, `v2/skills/crav1-2-build/` | ported (test_build_plan.py::Plan::test_task_and_range) | `build next <slug> task <T>` and `range <T1>-<T3>`; every open task is the `branch` word (every open task of one branch) |
| The question is skipped when the message already answers it (one `T#`, a range, `all`, "continue until blocked") | `crav1-build-tasks` | `crav1-build-tasks/SKILL.md` | `v2/skills/crav1-2-build/` | not yet | partial: skill text (`crav1-2-build` SKILL.md) says this: the first word (`task`, `branch`, `launch`, `result`) answers it, and only with none is it asked; the ledger counts no text test as proof |
| Choice word `new-branch` creates `feat/<slug>` from the into branch; without it a headless run on a base branch stops before code | `crav1-build-tasks` | `crav1-build-tasks/SKILL.md` · 1.99.0 | none yet | not yet | |
| A headless run with a missing choice stops and names `one-task`, `range`, `all-tasks` | `crav1-build-tasks` | `crav1-build-tasks/SKILL.md` | none yet | not yet | |
| A picked task blocked by a cycle or an `(after:)` naming no task: say why, ask build anyway or pick another | `crav1-build-tasks` | `crav1-build-tasks/SKILL.md` | `v2/crav1_2/ready_check.py` | not yet | partial: 2.0 reports order problems read-only, no ask |
| Held-task gate: run the readiness check, start only `can_start` tasks, say the `reason` of a refused task, no start when `not-ready` | `crav1-build-tasks` | `crav1-build-tasks/SKILL.md` · 1.132.0 | `v2/crav1_2/build_plan.py`, `v2/skills/crav1-2-build/` | ported (test_build_plan.py::Plan::test_held_claimed_and_own_claim) | `build next` offers only ready tasks; a held or claimed task waits with its reason, and nothing starts when none is ready; `build next <slug> task <T>` refuses a task that is not ready with its reason (test_build_plan.py::Plan::test_task_and_range) |
| Your own claim is never refused; `--user` passes another name | `crav1-build-tasks` | `crav1-build-tasks/SKILL.md` · 1.160.0 | `v2/crav1_2/build_plan.py` | ported (test_build_plan.py::Plan::test_own_claim_does_not_hold) | the person is git `user.name` of the project repo; no word passes another name |
| Persist the commit style once: `onward` or `log-onward` writes the rule file; an existing rule is used without asking | `crav1-build-tasks` | `crav1-build-tasks/branches/one-task/references/style-persist.md` | none yet | not yet | |
| Style question only when no rule exists, and this turn is style only; workers never ask style | `crav1-build-tasks` | `crav1-build-tasks/branches/one-task/references/style-persist.md` | none yet | not yet | |
| Permissions card with `continue`, `click`, `stop` once before the first worker; the worker never pauses | `crav1-build-tasks` | `crav1-build-tasks/branches/one-task/references/tool-approvals.md` · 1.129.0 | none yet | not yet | |
| Claude Code variant of the pause: no Cursor Settings steps, the kit sets no permission mode | `crav1-build-tasks` | `crav1-build-tasks/branches/one-task/references/tool-approvals.md` | none yet | not yet | |
| Cloud Agents skip the pause; `approvals: already-done` skips it when a parent or the walk already paused | `crav1-build-tasks` | `crav1-build-tasks/branches/one-task/references/tool-approvals.md` · 1.172.0 | none yet | not yet | |
| Undo step at the end tells the user to restore their permission settings once | `crav1-build-tasks` | `crav1-build-tasks/branches/one-task/references/tool-approvals.md` | none yet | not yet | |
| Range and `T1, T2, T5` queues: inclusive ids that exist, in dependency order; ticked skipped; unknown ids listed; empty queue stops | `crav1-build-tasks` | `crav1-build-tasks/branches/several-tasks/BRANCH.md` | `v2/crav1_2/build_plan.py` | not yet | partial: `build next <slug> range <T1>-<T3>` takes an inclusive range in order, refuses a backwards range, an unknown id and a task in it that is not ready (test_build_plan.py::Plan::test_task_and_range); no comma list, and an unknown id is refused, not listed |
| Parked (`Parked:`) and retired specs are skipped with `skipped: <slug> (parked)` and the `un-park` command | `crav1-build-tasks` | `crav1-build-tasks/SKILL.md` · 1.60.0 | none yet | not yet | |
| Build skills pause once before the first worker and wait for `continue` | `crav1-docs` | `crav1-docs/install.md` | none yet | not yet |  |

### C087: Build each task in its own worker

Implement, test, tick and commit one task per worker, return a status block, and handle needs-fix, needs-yes and blocked results.

1.x skills: `crav1-build-tasks`. Status: `not yet`. 22 functions.

| Function | 1.x skill | 1.x source | 2.0 home | Status | Note |
| --- | --- | --- | --- | --- | --- |
| Tick-only: a recorded-merged or already-verified row still `[ ]` is ticked with `tick_only.py --yes`, no worker, any ready result | `crav1-build-tasks` | `crav1-build-tasks/SKILL.md` · 1.137.0 | `v2/crav1_2/build_results.py` | not yet | partial: `build tick <slug>` ticks, with no worker, the tasks whose pull request is recorded merged, and refuses an unmerged branch (test_build_results.py::Results::test_tick_refuses_an_unmerged_branch_then_ticks_a_merged_one); a task that is only verified is not ticked |
| Each task runs in its own `crav1-build-task-agent` worker; the parent chat never implements or commits | `crav1-build-tasks` | `crav1-build-tasks/SKILL.md` · 1.56.0 | `v2/skills/crav1-2-build/`, `v2/agents/crav1-2-build-task-agent.md` | not yet | partial: skill text (`crav1-2-build` SKILL.md, references/task.md and branch.md) says this: one fresh `crav1-2-build-task-agent` worker per task, never a task in the walk's chat; the ledger counts no text test as proof |
| Worker gate: stop on an unanswered parked risk question, a spec non-goal, or a playbook-only workspace | `crav1-build-tasks` | `crav1-build-tasks/branches/implement/BRANCH.md` | none yet | not yet | |
| Worker restates the task in one sentence, writes the named tests first, changes only files this task needs | `crav1-build-tasks` | `crav1-build-tasks/branches/implement/BRANCH.md` | none yet | not yet | |
| Worker runs the live-host refresh and the dependency preflight before verify; skipped tests are not a pass | `crav1-build-tasks` | `crav1-build-tasks/branches/implement/BRANCH.md` · 1.198.0 | none yet | not yet | |
| Pass: tick `[x]` in `tasks.md` (and `export/openspec/tasks.md` when present); fail: leave `[ ]`, recap, no silent next task | `crav1-build-tasks` | `crav1-build-tasks/branches/implement/BRANCH.md` | none yet | not yet | |
| Linter rule: keep the plan's named linter green; a plan `## Linter` saying none stops code until the user chooses | `crav1-build-tasks` | `crav1-build-tasks/branches/implement/BRANCH.md` | none yet | not yet | |
| Host-setup task: write the script, show commands, run `apply` only on the user's own yes, tick only when `check` prints `ok` | `crav1-build-tasks` | `crav1-build-tasks/branches/implement/BRANCH.md` · 1.115.0 | none yet | not yet | |
| Worker never edits `spec.md`; a wrong spec stops with `/crav1-tighten-spec` | `crav1-build-tasks` | `crav1-build-tasks/branches/implement/BRANCH.md` | none yet | not yet | |
| Loop-commit after each phase using the persisted style and no commit menu; clean tree skips; never pushes | `crav1-build-tasks` | `crav1-build-tasks/branches/one-task/references/run.md` | none yet | not yet | |
| Worker returns a STATUS block: `done`, `blocked`, `needs_yes`, `permission_refused`, `needs_fix`, `needs_ready`, `needs_dependency`, `failed` | `crav1-build-tasks` | `crav1-build-tasks/branches/one-task/references/run.md` | `v2/agents/crav1-2-build-task-agent.md` | not yet | partial: agent text (`crav1-2-build-task-agent`) says this: the same words plus `overrun`, with `TASK:`, `COMMIT:`, `PHASE:` and the five-field handover; the ledger counts no text test as proof |
| `needs_fix`: ask `fix` or `stop`; `fix` relaunches the same task with `resume: fix` | `crav1-build-tasks` | `crav1-build-tasks/branches/one-task/BRANCH.md` | none yet | not yet | |
| `needs_ready`: ask the user to refresh the live host, then `ready` or `stop` | `crav1-build-tasks` | `crav1-build-tasks/branches/one-task/BRANCH.md` | none yet | not yet | |
| `needs_dependency`: show the `BLOCKER:` line, ask `start`, `skip`, or `stop`; headless uses the two-pass questions file | `crav1-build-tasks` | `crav1-build-tasks/branches/one-task/BRANCH.md` | none yet | not yet | |
| `permission_refused`: a recorded yes that the permission check refused is not a missing yes; `permission_block.py` prints the lines | `crav1-build-tasks` | `crav1-build-tasks/references/permission-block.md` · 1.143.0 | none yet | not yet | |
| `sh_eol.py` notes a new `.sh` file without `eol=lf`; accept runs `resume: eol` and adds only `*.sh text eol=lf` | `crav1-build-tasks` | `crav1-build-tasks/scripts/sh_eol.py` · 1.129.0 | none yet | not yet | |
| Batch runs one worker at a time with a short board (queued, running, done, blocked) | `crav1-build-tasks` | `crav1-build-tasks/branches/several-tasks/BRANCH.md` | none yet | not yet | |
| Batch ends at the first `blocked` or `failed` task; a task is skipped only when the user says skip | `crav1-build-tasks` | `crav1-build-tasks/branches/several-tasks/BRANCH.md` | none yet | not yet | |
| After one task: `T#` done or blocked, files changed, verify command and result, one labelled Run next entry | `crav1-build-tasks` | `crav1-build-tasks/branches/implement/BRANCH.md` · 1.176.0 | none yet | not yet | |
| After the batch: TL;DR of done, blocked, not started, and commits; one sentence that the slice is demoable when all selected are done | `crav1-build-tasks` | `crav1-build-tasks/branches/several-tasks/BRANCH.md` | none yet | not yet | |
| Ending names `/crav1-open-pr` with a reason, or the update-PR wording when a pull request is open; never runs it; the walk suppresses it | `crav1-build-tasks` | `crav1-build-tasks/SKILL.md` · 1.142.0 | none yet | not yet | |
| `tick_only.py` answers `not-tick-only` with exit 0, as documented | `crav1-build-tasks` | `crav1-build-tasks/scripts/tick_only.py` · 1.220.0 | none yet | not yet | |

### C088: Build several specs in a row on one board

Queue ready specs, run each spec's tasks in order on its own branch, and handle each status with choice words.

1.x skills: `crav1-build-features`. Status: `folded into the 2.0 branch run (C096)` (decision 17). 23 functions.

| Function | 1.x skill | 1.x source | 2.0 home | Status | Note |
| --- | --- | --- | --- | --- | --- |
| Queue from named or comma-separated slugs, or every ready slug in `docs/specs/` order when none or "all" | `crav1-build-features` | `crav1-build-features/SKILL.md` | planned: 2.0 branch run, one per spec branch (C096) | not yet | decision 17: the board becomes one branch run per spec branch |
| A ready slug has `spec.md`, `plan.md`, `tasks.md` and an open `- [ ]` row, and is not `_template/` or `docs/system/` | `crav1-build-features` | `crav1-build-features/SKILL.md` | planned: 2.0 branch run, one per spec branch (C096) | not yet | decision 17 |
| Spec files must exist on the default branch; a slug only on `spec/<slug>` or a dirty tree is skipped with a reason | `crav1-build-features` | `crav1-build-features/SKILL.md` | planned: 2.0 branch run, one per spec branch (C096) | not yet | decision 17 |
| Parked, retired, and `Moved:` pointer specs are left off the queue | `crav1-build-features` | `crav1-build-features/references/parked.md` · 1.60.0 | planned: 2.0 branch run, one per spec branch (C096) | not yet | decision 17 |
| Zero slugs stops; exactly one slug stops and names `/crav1-build-tasks`; unknown names are listed and skipped | `crav1-build-features` | `crav1-build-features/SKILL.md` | planned: 2.0 branch run, one per spec branch (C096) | not yet | decision 17: build-tasks stays for one task or a range |
| Overlap warning from the union of `Files likely touched`; the queue still runs in order unless the user says drop or skip | `crav1-build-features` | `crav1-build-features/SKILL.md` | planned: 2.0 branch run, one per spec branch (C096) | not yet | decision 17 |
| Persist the commit style once for the whole board | `crav1-build-features` | `crav1-build-features/SKILL.md` | planned: 2.0 branch run, one per spec branch (C096) | not yet | decision 17 |
| Starting the board is consent to `feat/<slug>` per slug; one `continue` or `stop` confirm when on the default or an unrelated branch | `crav1-build-features` | `crav1-build-features/SKILL.md` | planned: 2.0 branch run, one per spec branch (C096) | not yet | decision 17 |
| Tool-approvals pause once for the whole board; workers get `approvals: already-done` and `branch: already-done` | `crav1-build-features` | `crav1-build-features/SKILL.md` | planned: 2.0 branch run, one per spec branch (C096) | not yet | decision 17 |
| Switch to a slug: checkout existing `feat/<slug>`, else `git switch -c feat/<slug>` from the into branch, never from the previous feature | `crav1-build-features` | `crav1-build-features/SKILL.md` · 1.99.0 | planned: 2.0 branch run, one per spec branch (C096) | not yet | decision 17 |
| A failed checkout blocks that slug and the next starts only if the user skips | `crav1-build-features` | `crav1-build-features/SKILL.md` | planned: 2.0 branch run, one per spec branch (C096) | not yet | decision 17 |
| Board table of slug, branch, T#s, status with `queued`, `running`, `needs_fix`, `needs_ready`, `needs_dependency`, `done`, `blocked`, `skipped` | `crav1-build-features` | `crav1-build-features/SKILL.md` | planned: 2.0 branch run, one per spec branch (C096) | not yet | decision 17 |
| A finished slug with unmerged work branches shows `done (2 branches not merged)`; a shared branch counts once; report only | `crav1-build-features` | `crav1-build-features/SKILL.md` | planned: 2.0 branch run, one per spec branch (C096) | not yet | decision 17 |
| Per slug, run the build-tasks task loop in dependency order with the held-task gate before each task | `crav1-build-features` | `crav1-build-features/SKILL.md` · 1.132.0 | planned: 2.0 branch run, one per spec branch (C096) | not yet | decision 17 |
| `needs_fix`: ask `fix`, `skip-slug`, or `stop` | `crav1-build-features` | `crav1-build-features/references/status-needs-fix.md` | planned: 2.0 branch run, one per spec branch (C096) | not yet | decision 17 |
| `needs_ready`: ask the user to refresh the host, then `ready`, `skip-slug`, or `stop` | `crav1-build-features` | `crav1-build-features/references/status-needs-ready.md` | planned: 2.0 branch run, one per spec branch (C096) | not yet | decision 17 |
| `needs_dependency`: show the blocker and ask `start`, `skip`, `skip-slug`, or `stop` | `crav1-build-features` | `crav1-build-features/references/status-needs-dependency.md` | planned: 2.0 branch run, one per spec branch (C096) | not yet | decision 17 |
| `blocked` or `failed` ends the board; a blocked slug is skipped only with `skip-slug` | `crav1-build-features` | `crav1-build-features/references/status-blocked.md` | planned: 2.0 branch run, one per spec branch (C096) | not yet | decision 17 |
| Choice word `skip-slug` marks the slug skipped and moves to the next | `crav1-build-features` | `crav1-build-features/references/status-skip.md` | planned: 2.0 branch run, one per spec branch (C096) | not yet | decision 17 |
| Choice word `stop` ends the board | `crav1-build-features` | `crav1-build-features/references/status-stop.md` | planned: 2.0 branch run, one per spec branch (C096) | not yet | decision 17 |
| After the board: TL;DR of done, blocked, skipped, not started, branch tips left on, and commits | `crav1-build-features` | `crav1-build-features/SKILL.md` | planned: 2.0 branch run, one per spec branch (C096) | not yet | decision 17 |
| Ending names `/crav1-open-pr` with a reason, one pull request per `feat/<slug>`; no push or pull request here | `crav1-build-features` | `crav1-build-features/SKILL.md` | planned: 2.0 branch run, one per spec branch (C096) | not yet | decision 17 |
| Serial only: never two workers, never parallel worktrees, no product edits or commits in the parent chat | `crav1-build-features` | `crav1-build-features/SKILL.md` | planned: 2.0 branch run, one per spec branch (C096) | not yet | decision 17 |

### C089: Keep implementation code off base branches

Offer a work branch before any code, stop on a base branch, and check before every edit and commit.

1.x skills: `crav1-create-feature-branch`, `crav1-build-tasks`, `crav1-build-features`, `crav1-docs`. Status: `not yet`. 18 functions.

| Function | 1.x skill | 1.x source | 2.0 home | Status | Note |
| --- | --- | --- | --- | --- | --- |
| On `spec/<anything>` stop with no workers and follow Build on a spec-only branch | `crav1-build-features` | `crav1-build-features/SKILL.md` | none yet | not yet | |
| Dirty tree (except `agent-tools/`) means no checkout; on a base offer to carry changes with `git switch -c`; never stash | `crav1-build-features` | `crav1-build-features/references/dirty-tree.md` | none yet | not yet | |
| On `spec/<slug>` stop with no worker and follow Build on a spec-only branch | `crav1-build-tasks` | `crav1-build-tasks/branches/implement/BRANCH.md` | none yet | not yet | |
| Base guard: the worker returns `blocked` with `on base branch <b>` before any edit or commit on a base | `crav1-build-tasks` | `crav1-build-tasks/branches/one-task/references/run.md` · 1.99.0 | none yet | not yet | |
| A recommended branch that is a base branch is `blocked: branch X is a base branch`; another repo's name is blocked with `belongs to <repo>` | `crav1-build-tasks` | `crav1-build-tasks/branches/several-tasks/BRANCH.md` · 1.140.0 | none yet | not yet | |
| Build prompt: `Create feat/<slug> from <into> (Recommended)`, `Use an existing branch`, `Stop`; no Stay on a base; no `spec/` offer | `crav1-create-feature-branch` | `crav1-create-feature-branch/references/code-branch.md` · 1.99.0 | none yet | not yet | |
| On a non-base branch (`chore/x`, detached HEAD) the build prompt adds `Stay on <current>` | `crav1-create-feature-branch` | `crav1-create-feature-branch/references/code-branch.md` · 1.99.0 | none yet | not yet | |
| Implementation code is never written or committed on a base branch; spec and doc writes and the specs repo are exempt | `crav1-create-feature-branch` | `crav1-create-feature-branch/references/code-branch.md` · 1.99.0 | `v2/crav1_2/ship_git.py` | not yet | partial: `ship commit` and `ship push` refuse a base branch and a detached head (test_ship_git.py::Inside::test_refusals); nothing stops a write on a base branch, and the spec and doc exemption is not there |
| Base set: `Merges into`, default, `main`, `master`, `develop`, `development`, `dev`, `integration`, `release/*`; work-branch prefixes include `hotfix/` | `crav1-create-feature-branch` | `crav1-create-feature-branch/references/code-branch.md` · 1.99.0 | `v2/crav1_2/ship_git.py` | not yet | partial: the ship base set is the default branch, `main`, `master`, `develop` and `release/*` (`ship_git.is_base`; test_ship_git.py::Inside::test_refusals covers `main`); no `Merges into`, `development`, `dev` or `integration` |
| Existing `feat/<slug>` is offered as `Check out feat/<slug>`; `/crav1-fix-build-gaps` offers `fix/<slug>`; on `release/<x>` creates `fix/<slug>` and writes `(into release/<x>)` | `crav1-create-feature-branch` | `crav1-create-feature-branch/references/code-branch.md` · 1.99.0 | none yet | not yet | |
| `Use an existing branch` lists branches outside the base set, spec branches first; a typed base name is refused, a missing name is created from the into branch | `crav1-create-feature-branch` | `crav1-create-feature-branch/references/code-branch.md` · 1.129.0 | none yet | not yet | |
| A picked branch the spec does not list is written to the Match `Branch:` list with `(into <into>)`, uncommitted | `crav1-create-feature-branch` | `crav1-create-feature-branch/references/code-branch.md` · 1.99.0 | none yet | not yet | |
| Creating from a base: `git switch -c` carries uncommitted changes only when HEAD is the into branch, else needs a clean tree; never stashes or sends a dirty base tree to commit | `crav1-create-feature-branch` | `crav1-create-feature-branch/references/code-branch.md` · 1.99.0 | none yet | not yet | |
| Headless on a base branch stops with `Stopped: on base branch <b>`; the word `new-branch` answers with option 1 | `crav1-create-feature-branch` | `crav1-create-feature-branch/references/code-branch.md` · 1.99.0 | none yet | not yet | |
| Worker checks before its first edit and every commit; returns `STATUS: blocked` on a base branch | `crav1-create-feature-branch` | `crav1-create-feature-branch/references/code-branch.md` · 1.99.0 | none yet | not yet | |
| Task on a base branch is `blocked: branch X is a base branch`, no switch | `crav1-create-feature-branch` | `crav1-create-feature-branch/references/code-branch.md` · 1.99.0 | none yet | not yet | |
| Implementation code is never written or committed on a base branch; offer a work branch, never Stay | `crav1-docs` | `crav1-docs/reference/standing-rules.md` · 1.99.0 | `v2/crav1_2/ship_git.py` | not yet | partial: `ship commit` and `ship push` refuse a base branch and name `ship branch <slug>`, with no Stay (test_ship_git.py::Inside::test_refusals); nothing stops a write on a base branch |
| Specs and docs, and the specs repo, are exempt from the base-branch rule | `crav1-docs` | `crav1-docs/reference/standing-rules.md` | none yet | not yet |  |

### C090: Pick the right branch for each task

Recommend a branch per task from the build map, check it out or create it, and record a different pick.

1.x skills: `crav1-create-feature-branch`, `crav1-build-tasks`, `crav1-build-features`, `crav1-build-walk`. Status: `not yet`. 18 functions.

| Function | 1.x skill | 1.x source | 2.0 home | Status | Note |
| --- | --- | --- | --- | --- | --- |
| Task branches inside a slug follow `build_map.py --recommend T#`; `(map:)` beats `(branch:)`; switch on a clean tree | `crav1-build-features` | `crav1-build-features/SKILL.md` · 1.140.0 | none yet | not yet | |
| Task-branch cases: merged or deleted not used, a base is `blocked`, a name that exists nowhere gets the task-branch card once, another repo is blocked | `crav1-build-features` | `crav1-build-features/references/task-branch-cases.md` · 1.140.0 | none yet | not yet | |
| Branch question is its own card; a typed branch name is the answer; the permissions card comes after | `crav1-build-tasks` | `crav1-build-tasks/SKILL.md` · 1.129.0 | none yet | not yet | |
| `ask_order.py branch` and `ask_order.py permissions` say `ok` or `re-ask` so an answer on the wrong card is asked again | `crav1-build-tasks` | `crav1-build-tasks/scripts/ask_order.py` · 1.129.0 | none yet | not yet | |
| Task branch is the first line of `build_map.py --recommend T#`; the task line beats the plan step; a different pick is written `(map: <picked>)` | `crav1-build-tasks` | `crav1-build-tasks/SKILL.md` · 1.140.0 | `v2/crav1_2/branch_map.py` | not yet | partial: 2.0 groups branches for the ready check only; `build next` picks one branch per task (the task's recorded branch, else `feat/<slug>`, else a new `feat/<slug>-<words>`), `branch <name>` takes a different pick and refuses a base branch (test_build_plan.py::Plan::test_the_branch_pick_and_a_second_record_of_the_same_name); no `(map:)` mark is written |
| Task branch only on origin is checked out with no card; a merged or deleted branch is not offered | `crav1-build-tasks` | `crav1-build-tasks/SKILL.md` · 1.160.0 | none yet | not yet | |
| A range or all run is consent to each task's recommended branch; switch only on a clean tree, a dirty tree stops before the switch | `crav1-build-tasks` | `crav1-build-tasks/branches/several-tasks/BRANCH.md` · 1.140.0 | none yet | not yet | |
| Branch offer through `build_map.py --recommend`; a merged or deleted branch is never offered | `crav1-build-walk` | `crav1-build-walk/references/grouping.md` · 1.140.0 | none yet | not yet | |
| A task-line branch that exists only on origin, or heads an open pull request, is checked out with no card (`checkout:` line) | `crav1-build-walk` | `crav1-build-walk/references/grouping.md` · 1.160.0 | none yet | not yet | |
| Task prompt: first option is the branch `build_map.py --recommend T#` prints, with a source description and a `because:` sentence | `crav1-create-feature-branch` | `crav1-create-feature-branch/references/task-branch.md` · 1.140.0 | none yet | not yet | |
| Recommended-name order: task line `(map:)`, then `(branch:)`, then a `feat/…` name in the sentence, then `committed later on`, then the plan step, then a new name | `crav1-create-feature-branch` | `crav1-create-feature-branch/references/task-branch.md` · 1.140.0 | none yet | not yet | |
| `from <base>` after a task-line branch names the base to create from | `crav1-create-feature-branch` | `crav1-create-feature-branch/references/task-branch.md` · 1.140.0 | none yet | not yet | |
| A merged or deleted branch is not offered; a remote-only branch or open-PR head is checked out with no card (`checkout: <name>`) | `crav1-create-feature-branch` | `crav1-create-feature-branch/references/task-branch.md` · 1.160.0 | none yet | not yet | `CRAV1_NO_REMOTE_CHECK=1` turns remote reads off |
| Branch checked in the code repo (repo prefix, Match `Branch:` repo, `Repo:` line, sibling checkout); another repo's branch is not built here | `crav1-create-feature-branch` | `crav1-create-feature-branch/references/task-branch.md` · 1.160.0 | none yet | not yet | |
| Missing sub-branch offered as `Create <name> from <spec branch> (Recommended)`; `(into …)` written after the yes | `crav1-create-feature-branch` | `crav1-create-feature-branch/references/task-branch.md` · 1.68.0 | none yet | not yet | |
| A pick other than the recommended name writes `(map: <picked>)` on the task in `tasks.md`, uncommitted | `crav1-create-feature-branch` | `crav1-create-feature-branch/references/task-branch.md` · 1.140.0 | none yet | not yet | |
| A range or all-tasks run switches to each task's recommended branch without asking when it exists; `new-branch` only leaves the base | `crav1-create-feature-branch` | `crav1-create-feature-branch/references/task-branch.md` · 1.140.0 | none yet | not yet | |
| A missing or `continue` / `click` / `stop` answer on the branch card is asked again via `ask_order.py` | `crav1-create-feature-branch` | `crav1-create-feature-branch/references/task-branch.md` · 1.140.0 | none yet | not yet | |

### C091: Walk one task or a whole branch, with choice words and resume

Start the walk from a task, branch or no argument, read the state from files, and resume from the progress file.

1.x skills: `crav1-build-walk`. Status: `partial`. 15 functions.

| Function | 1.x skill | 1.x source | 2.0 home | Status | Note |
| --- | --- | --- | --- | --- | --- |
| `/crav1-build-walk` with no branch lists each ready branch as its own Run next entry | `crav1-build-walk` | `crav1-build-walk/references/grouping.md` · 1.142.0 | `v2/skills/crav1-2-ready-check/`, `v2/crav1_2/build_plan.py` | not yet | partial: the 2.0 ready check names what can start, but not per-branch blocks with a branch description, `Run the whole branch:` or `Run only T#`; `build next` ends with one walk entry and one launch entry per ready branch, tested with one ready branch only (test_build_plan.py::Plan::test_ready_waiting_and_the_ending) |
| Slug, `T#`, or branch argument picks task mode, branch mode, or a pick (`branch_run.py parse`) | `crav1-build-walk` | `crav1-build-walk/references/branch-run.md` · 1.155.0 | `v2/skills/crav1-2-build/` | not yet | partial: skill text (`crav1-2-build` SKILL.md) says this: the first word `task`, `branch`, `launch` or `result` picks one reference, and with none it asks which; the ledger counts no text test as proof |
| `T#` argument walks one task through every step | `crav1-build-walk` | `crav1-build-walk/SKILL.md` · 1.142.0 | `v2/skills/crav1-2-build/` | not yet | partial: skill text (`crav1-2-build` references/task.md) says this: `task` checks it is ready, claims it, asks the live yes when marked, starts one worker, offers push and pull request through ship, and ticks only after the merge; the ledger counts no text test as proof |
| Branch argument builds every open task on that branch in task order, one run, stops before the merge | `crav1-build-walk` | `crav1-build-walk/references/branch-run.md` · 1.155.0 | `v2/skills/crav1-2-build/` | not yet | partial: skill text (`crav1-2-build` references/branch.md) says this: `branch` builds every open task of one branch in the engine's order, one worker per task, and never merges; the ledger counts no text test as proof |
| A headless or bot run stops before any step and names the valid words | `crav1-build-walk` | `crav1-build-walk/SKILL.md` · 1.142.0 | none yet | not yet | |
| Choice word `yes` does the write, push, open, or merge just shown | `crav1-build-walk` | `crav1-build-walk/SKILL.md` · 1.142.0 | `v2/crav1_2/claims.py`, `v2/skills/crav1-2-build/` | ported (test_claims.py::ClaimsInside::test_preview_writes_nothing_then_yes_takes_the_open_tasks) | every write word previews and writes nothing; the same words with `yes` do what was shown; push, pull request and merge go through the ship words, each with its own yes |
| Choice word `stop` writes nothing further and still offers the settle-and-push card | `crav1-build-walk` | `crav1-build-walk/SKILL.md` · 1.142.0 | none yet | not yet | |
| `next --task T#` decides `start` or `cannot-start` from the same answer the ready check uses | `crav1-build-walk` | `crav1-build-walk/SKILL.md` · 1.186.0 | `v2/crav1_2/ready_check.py`, `v2/crav1_2/build_plan.py` | not yet | partial: 2.0 has `walk_starts` for the ready check, but no `next` command or start card; `build next <slug> task <T>` offers a ready task and refuses one that is not with its reason (test_build_plan.py::Plan::test_task_and_range), from the log's task states, not from the ready check's answer |
| Resume from `build-progress/<branch>.md`: report the step and do not start it | `crav1-build-walk` | `crav1-build-walk/references/progress.md` · 1.142.0 | `v2/crav1_2/build_plan.py` | ported (test_build_plan.py::Plan::test_a_stopped_task_is_offered_with_its_resume_line_and_an_overrun_waits) | from the log, not a progress file: `build next` (read-only) shows the built and stopped tasks and a stopped task's first `left` line as its resume line |
| `next --root --branch` builds the walk state from files: phase, owner, pull request, task names, Uncommitted line | `crav1-build-walk` | `crav1-build-walk/references/common.md` · 1.172.0 | none yet | not yet | |
| `next --json` accepts task strings or `{id, title}` objects; `T3` and `3` are the same; bad input returns `{"ok": false, "code", "line"}` | `crav1-build-walk` | `crav1-build-walk/references/common.md` · 1.172.0 | none yet | not yet | |
| Task name in labels is the first outcome sentence, at most 120 characters, without `fix/x from develop` or parenthesised marks | `crav1-build-walk` | `crav1-build-walk/references/common.md` · 1.201.1 | `v2/crav1_2/slice_read.py` | not yet | partial: 2.0 has `task_name` for display, rules not checked against the 1.x helper |
| Cannot-start card for a named task (held, claimed, or not in `tasks.md`): `check-ready` or `stop` | `crav1-build-walk` | `crav1-build-walk/SKILL.md` · 1.186.0 | none yet | not yet | |
| `walk_progress.py readiness --branch` gives what can start on that branch and a lead line about it alone | `crav1-build-walk` | `crav1-tighten-and-plan-ready-to-build/scripts/walk_progress.py` · 1.220.0 | `v2/crav1_2/build_plan.py` | not yet | partial: `build next <slug> branch <name>` lists only that branch's ready tasks (test_build_plan.py::Plan::test_the_branch_pick_and_a_second_record_of_the_same_name); no lead line about it |
| A build walk starts with one command that reads only the spec folder and lists the reference files this run needs now, each with its first step, and the rest with when they are read | `crav1-build-walk` | `crav1-build-walk/scripts/build_walk.py` · 1.222.0 | none yet | not yet | |

### C092: Keep the specs repo and code branch caught up during a walk

Fetch before reading, catch up by merge never rebase, and settle and push the walk's files at the end.

1.x skills: `crav1-build-walk`. Status: `partial`. 15 functions.

| Function | 1.x skill | 1.x source | 2.0 home | Status | Note |
| --- | --- | --- | --- | --- | --- |
| Fetch the specs repo before reading; behind or diverged stops with `git pull --no-rebase` as Run next | `crav1-build-walk` | `crav1-build-walk/references/sync.md` · 1.151.0 | none yet | not yet | 2.0 ready check does no git |
| Ahead, no upstream, offline, or no git repo: say it once and continue from the local copy | `crav1-build-walk` | `crav1-build-walk/references/sync.md` · 1.151.0 | none yet | not yet | |
| Code-branch check before the build: behind origin offers `fast-forward` or `stop`; diverged stops | `crav1-build-walk` | `crav1-build-walk/references/steps.md` · 1.182.0 | none yet | not yet | |
| Local base branch behind origin: card `Update local develop` fast-forwards locally, pushes nothing | `crav1-build-walk` | `crav1-build-walk/references/steps.md` · 1.197.0 | none yet | not yet | |
| Check whether the branch is really behind its base before saying so; not behind skips to the merge | `crav1-build-walk` | `crav1-build-walk/references/common.md` · 1.198.0 | none yet | not yet | |
| A pull request merged outside the walk: read its state from the host and offer one `record-merge` card | `crav1-build-walk` | `crav1-build-walk/references/steps.md` · 1.212.0 | `v2/crav1_2/slice_read.py` | not yet | partial: 2.0 reads recorded merges from local files only, no host read, no record step |
| Merge-base step: `yes` runs `git merge <base>`, never a rebase; a branch not behind records `nothing-to-do` | `crav1-build-walk` | `crav1-build-walk/references/steps.md` · 1.142.0 | `v2/crav1_2/ship_git.py` | not yet | partial: `ship catch-up` with yes merges the base in, never a rebase (test_ship_git.py::Inside::test_catch_up_merges_and_stops_on_a_conflict); a branch not behind says it is caught up and records nothing; there is no walk step |
| Settle-and-push card at the end or on `stop`: one yes commits the walk's files and pushes the specs repo | `crav1-build-walk` | `crav1-build-walk/references/sync.md` · 1.164.0 | none yet | not yet | |
| Files the walk did not write are listed and left uncommitted (`repo_sync.py settle --written`) | `crav1-build-walk` | `crav1-build-walk/references/sync.md` · 1.151.0 | none yet | not yet | |
| A behind specs repo is merged with origin first, a conflict stops and names files, never rebase | `crav1-build-walk` | `crav1-build-walk/references/sync.md` · 1.151.0 | `v2/crav1_2/ship_git.py` | ported (test_ship_git.py::Inside::test_catch_up_merges_and_stops_on_a_conflict) | `ship catch-up` in the kit's own repo merges origin in and stops on a conflict with the files listed; the walk that calls it is not in 2.0 yet |
| When the specs repo is behind only with commits to other slices, the walk pulls them (`git pull --no-rebase`) and says one line of what came in; it stops only for changes to this slice | `crav1-build-walk` | `crav1-build-walk/references/sync.md` · 1.218.0 | none yet | not yet | |
| `/crav1-build-walk merge-base <branch>` shows the incoming commits; one yes merges the base in with a merge commit, runs the plan's `Checks:` line (`skip-checks` leaves it out), stops before the push when a check fails, pushes, records the step and offers to switch back | `crav1-build-walk` | `crav1-build-walk/references/merge-base.md` · 1.218.0 | none yet | not yet | never a rebase |
| A push rejected because of other slices' commits merges origin in, never a rebase, and pushes again | `crav1-build-walk` | `crav1-build-walk/references/branch-run.md` · 1.220.0 | `v2/crav1_2/ship_git.py` | ported (test_auto_catch_up.py::Inside::test_push_with_remote_ahead_catches_up_and_pushes) | 2.0.0-alpha.28: every `commit and-push` catches up first by merging (the remote copy, then the recorded base), never a rebase, then pushes |
| `repo_sync.py code-behind --branch` compares the named branch | `crav1-build-walk` | `crav1-build-walk/scripts/repo_sync.py` · 1.220.0 | none yet | not yet | |
| A walk branch behind its base merges the base in, never a rebase, before the walk opens its pull request, and checks again before the merge when the base moved | `crav1-build-walk` | `crav1-build-walk/references/merge-base.md` · 1.221.0 | none yet | not yet | |

### C093: Step the walk through commit, pull request, merge and tick

Show one card per step, record each step in the progress file, and settle progress-file conflicts.

1.x skills: `crav1-build-walk`. Status: `partial`. 23 functions.

| Function | 1.x skill | 1.x source | 2.0 home | Status | Note |
| --- | --- | --- | --- | --- | --- |
| Commit card before the commit step, then `yes` opens the commit skill | `crav1-build-walk` | `crav1-build-walk/references/common.md` · 1.142.0 | none yet | not yet | |
| Open-pull-request step: one `yes` covers the push and the open; walk notes go to the body's Risks part as `--note` | `crav1-build-walk` | `crav1-build-walk/references/steps.md` · 1.198.0 | none yet | not yet | |
| Merge card names the pull request number; `Not yet` also commits and pushes the walk's specs files | `crav1-build-walk` | `crav1-build-walk/references/common.md` · 1.198.0 | none yet | not yet | |
| Merge card and ending say whether the branch is deleted or kept because another open pull request uses it as base | `crav1-build-walk` | `crav1-build-walk/references/common.md` · 1.217.0 | none yet | not yet | |
| Merge card names a pipeline trigger only when a pipeline file covers the base, never that a deploy starts | `crav1-build-walk` | `crav1-build-walk/references/common.md` · 1.199.0 | none yet | not yet | |
| Tick step: on `yes`, tick a recorded-merged row through the tick-only path, only when the tick-only check would take it | `crav1-build-walk` | `crav1-build-walk/references/steps.md` · 1.212.0 | `v2/crav1_2/build_results.py`, `v2/skills/crav1-2-build/` | ported (test_build_results.py::Results::test_tick_refuses_an_unmerged_branch_then_ticks_a_merged_one) | `build tick <slug>` previews, then on `yes` appends `task.ticked` for the tasks whose pull request is recorded merged; it refuses a branch with no pull request or an open one |
| Phase `wait-verify`: a merged task with open verify checks is only a Waiting line naming the checks | `crav1-build-walk` | `crav1-build-walk/references/steps.md` · 1.212.0 | none yet | not yet | |
| `progress init` writes the header: walk, slice, branch, owner, tasks, cut from, merge list | `crav1-build-walk` | `crav1-build-walk/references/progress.md` · 1.172.0 | none yet | not yet | |
| `progress record` adds steps with `Done`, `Result`, and normalized stamps; several steps, `--pr`, and `build T47` for a second task are accepted | `crav1-build-walk` | `crav1-build-walk/references/common.md` · 1.198.0 | none yet | not yet | |
| A `nothing-to-do`, `skipped`, or `not needed` result moves the walk on like `done` | `crav1-build-walk` | `crav1-build-walk/references/common.md` · 1.198.0 | none yet | not yet | |
| `progress start-task` claims an open task on a waiting branch, adds it to the header, records `start T#` | `crav1-build-walk` | `crav1-build-walk/references/common.md` · 1.186.0 | none yet | not yet | |
| `progress record-merge` writes a `merge-pr` step for a merge made outside the walk | `crav1-build-walk` | `crav1-build-walk/references/steps.md` · 1.212.0 | none yet | not yet | |
| Recording a step commits `build-progress/<branch>.md` after yes, in the step's own commit when it has one | `crav1-build-walk` | `crav1-build-walk/references/progress.md` · 1.150.0 | none yet | not yet | |
| `resolve-stamps` settles a progress-file merge conflict when every hunk is only hash lines | `crav1-build-walk` | `crav1-build-walk/references/progress.md` · 1.142.0 | none yet | not yet | partial: 2.0 has no progress file; the walk's record is the events log, which git merges by union with no conflict (test_claims.py::ClaimsInside::test_double_claim_from_a_union_merge) |
| Older progress files that record a second task only in the result are read the same way and fixed on the next write | `crav1-build-walk` | `crav1-build-walk/references/progress.md` · 1.184.0 | none yet | not yet | candidate to drop?: only for files written by old kits |
| The pull request the walk opens inside a run shows its exact text before the post | `crav1-build-walk` | `crav1-build-walk/references/steps.md` · 1.220.0 | none yet | not yet | |
| `next` offers the merge only when every task on the branch is built and a pull request exists | `crav1-build-walk` | `crav1-build-walk/scripts/build_walk.py` · 1.220.0 | none yet | not yet | |
| On a branch with a build walk every ending names `/crav1-build-walk` for the merge step, never `/crav1-merge-pr`, so the walk records the merge and ticks verified tasks in one step; the ready check's **Merge your PR first** entry runs the walk | `crav1-build-walk` | `crav1-build-walk/references/steps.md` · 1.221.0 | none yet | not yet | |
| One yes ticks a verified task everywhere: the box in `tasks.md`, its verify row, the counts, the tick-pending text, the gap line and the tick step in the walk record; the card names every file | `crav1-build-walk` | `crav1-build-walk/references/steps.md` · 1.222.0 | none yet | not yet | |
| `record` refreshes the `## Run` section in place and keeps the header and every `- Step:` block | `crav1-build-walk` | `crav1-build-walk/references/progress.md` · 1.224.0 | none yet | not yet | |
| The record commit holds only the progress file, this branch's status line in `walk-progress.md` and this task's verify row; other uncommitted or staged edits stay out | `crav1-build-walk` | `crav1-build-walk/references/progress.md` · 1.224.0 | none yet | not yet | |
| The merge step waits for a required build that is still queued or running: `policy_wait.py` checks every 30 to 60 seconds up to 20 minutes (`--limit`), at most 9 minutes per call, and says one result naming the pipeline first | `crav1-build-walk` | `crav1-build-walk/references/policy-wait.md` · 1.224.0 | none yet | not yet | passed goes on to the merge card; failed stops with the run's link |
| Recording a merge also writes `(PR n, merged)` on the spec's Match `Branch:` line and that branch's task lines, from the record alone; nothing in the `Branches` paragraph, a second run writes nothing, nothing reopens | `crav1-build-walk` | `crav1-build-walk/references/steps.md` · 1.225.0 | none yet | not yet | |

### C094: Build on another person's branch

Detect another owner, offer switch or own, and comment instead of opening, merging or editing their pull request.

1.x skills: `crav1-build-walk`. Status: `partial`. 10 functions.

| Function | 1.x skill | 1.x source | 2.0 home | Status | Note |
| --- | --- | --- | --- | --- | --- |
| Choice word `switch` builds on the other person's branch in other-owner mode | `crav1-build-walk` | `crav1-build-walk/references/other-owner.md` · 1.142.0 | none yet | not yet | |
| Choice word `own` keeps the branch as ours and does not switch | `crav1-build-walk` | `crav1-build-walk/references/other-owner.md` · 1.142.0 | none yet | not yet | |
| Choice word `edit-description` lets the run change another owner's pull request description | `crav1-build-walk` | `crav1-build-walk/references/other-owner.md` · 1.142.0 | none yet | not yet | |
| Read the pull request author and commit authors; an unnamed current user is not a switch (`build_walk.py owner`) | `crav1-build-walk` | `crav1-build-walk/references/other-owner.md` · 1.142.0 | `v2/crav1_2/build_plan.py` | not yet | partial: `build next` names the person who recorded the branch in the log, and their tasks wait as `started by <person> on <branch>` (test_build_plan.py::Plan::test_another_persons_branch_waits); no pull request or commit authors are read, and an unnamed current user is not tested |
| Other-owner card: one sentence naming the owner, then `switch`, `own`, or `stop` | `crav1-build-walk` | `crav1-build-walk/references/other-owner.md` · 1.142.0 | none yet | not yet | partial: the `branch` reference names who and offers to switch to their branch or make your own; skill text with no test |
| Other-owner mode never opens a pull request, merges the base in, or merges or completes the pull request | `crav1-build-walk` | `crav1-build-walk/references/other-owner.md` · 1.142.0 | `v2/skills/crav1-2-build/` | not yet | partial: skill text (`crav1-2-build` references/branch.md) says this: "Do not open, merge or edit their pull request" and "Another branch's tasks are never built here"; the ledger counts no text test as proof |
| Other-owner push gets one pull request comment after `yes`; the description stays unless `edit-description` | `crav1-build-walk` | `crav1-build-walk/references/other-owner.md` · 1.142.0 | none yet | not yet | |
| Other-owner ticks wait until their pull request merges, with a plain Waiting line | `crav1-build-walk` | `crav1-build-walk/references/other-owner.md` · 1.142.0 | `v2/crav1_2/build_plan.py`, `v2/crav1_2/build_results.py` | ported (test_build_plan.py::Plan::test_another_persons_branch_waits) | their tasks wait with the plain line `started by <person> on <branch>`; `build tick` ticks only after the recorded merge (test_build_results.py::Results::test_tick_refuses_an_unmerged_branch_then_ticks_a_merged_one) |
| Take-in task on another person's branch may merge the base with its own yes (`git merge --no-ff`), then suite, push, one comment | `crav1-build-walk` | `crav1-build-walk/references/other-owner.md` · 1.186.0 | none yet | not yet | |
| Other-owner verify row after a push is `Implemented, verified, tick pending`, never `Not implemented` | `crav1-build-walk` | `crav1-build-walk/references/other-owner.md` · 1.171.0 | none yet | not yet | |

### C095: Claim tasks so two people do not build the same one

Write, warn on, release and prune claim lines in `claims.md`, and hold a claimed task in the ready check.

1.x skills: `crav1-build-walk`, `crav1-tasks-ready-to-build`, `crav1-tighten-and-plan-ready-to-build`, `crav1-plan-from-spec`, `crav1-merge-pr`, `crav1-tighten-plan`. Status: `partial`. 26 functions, 2 of them new by decision 18.

| Function | 1.x skill | 1.x source | 2.0 home | Status | Note |
| --- | --- | --- | --- | --- | --- |
| Choice word `release-claim` clears this branch's claim, then commits and pushes `claims.md` after yes | `crav1-build-walk` | `crav1-build-walk/references/claims.md` · 1.151.0 | `v2/crav1_2/claims.py` | ported (test_claims.py::ClaimsInside::test_release_own_and_refuse_another_owners) | decision 18: the release is a claim event; `claims.md` is a rendered view; `claim release <slug> branch <name>` previews, then on `yes` appends `claim.released`, and refuses another person's claim |
| Claim card `Claim T27 for you and push the claim?` with `yes` and `stop`; commits only `claims.md` | `crav1-build-walk` | `crav1-build-walk/references/claims.md` · 1.151.0 | `v2/crav1_2/claims.py`, `v2/skills/crav1-2-build/` | ported (test_claims.py::ClaimsInside::test_preview_writes_nothing_then_yes_takes_the_open_tasks) | decision 18: the claim is an event; pushing the log shares it; `claim take` previews `Would claim T1, T2, T3` and writes nothing, then `yes` appends one `claim.taken` |
| `claims.py add` writes `In progress: <branch>, T#, <user>, since <local time>`; it previews first and a second start keeps the first time | `crav1-build-walk` | `crav1-build-walk/references/claims.md` · 1.151.0 | `v2/crav1_2/claims.py` | ported (test_claims.py::ClaimsInside::test_preview_writes_nothing_then_yes_takes_the_open_tasks) | decision 18: the claim line is rendered from the event; preview without `--yes` added 1.201.1; local time 1.160.0; `claim.taken` holds the branch, the tasks, the owner and an until time (24 hours); taking it again renews the same claim (test_claims.py::ClaimsInside::test_renew_keeps_the_claim_id_and_hours_are_checked) |
| Claimed task is held as `in progress by <user> since <date>` and is not offered; the claim user's own claim does not hold it | `crav1-build-walk` | `crav1-build-walk/references/claims.md` · 1.160.0 | `v2/crav1_2/build_plan.py` | ported (test_build_plan.py::Plan::test_held_claimed_and_own_claim) | decision 18: the hold is read from claim events; `build next` lists it under Waiting as `claimed by <user> until <time>` and does not offer it; your own claim does not hold it (test_build_plan.py::Plan::test_own_claim_does_not_hold) |
| Someone else's claim leaves a task waiting in the ready check | `crav1-build-walk` | `crav1-build-walk/references/claims.md` · 1.151.0 | `v2/crav1_2/build_plan.py`, `v2/crav1_2/ready_check.py` | ported (test_build_plan.py::Plan::test_held_claimed_and_own_claim) | decision 18: read from claim events; the walk's `build next` keeps the task waiting; the ready check's side is the row under crav1-tasks-ready-to-build |
| A claim older than three days or `Claim max age: N days` warns and names `release-claim`, never cleared on its own | `crav1-build-walk` | `crav1-build-walk/references/claims.md` · 1.151.0 | `v2/crav1_2/claims.py` | not yet | decision 18; partial: `claim list` warns `held more than 3 days` and names `claim release` (test_claims.py::ClaimsInside::test_list_warns_on_an_old_claim_and_is_read_only); no `Claim max age:` setting, and a 2.0 claim ends at its until time (test_claims.py::ClaimsInside::test_an_expired_claim_is_gone) |
| Claim clears when the branch is merged or ticked, on `stop` when done, or on `release-claim`; a mid-walk stop keeps it | `crav1-build-walk` | `crav1-build-walk/references/claims.md` · 1.151.0 | `v2/crav1_2/claims.py`, `v2/crav1_2/build_results.py` | not yet | decision 18: clearing is a claim event; partial: `build tick` releases the finished claim (test_build_results.py::Results::test_tick_refuses_an_unmerged_branch_then_ticks_a_merged_one), `build result` releases it when the pull request is recorded, and `claim release` on request; a mid-walk stop keeping it is not tested |
| `claims.py prune` clears finished claims with no card and prints `Cleared N finished claims` | `crav1-build-walk` | `crav1-build-walk/references/claims.md` · 1.196.0 | `v2/crav1_2/claims.py` | not yet | decision 18; partial: `claim prune` clears only finished claims and prints `Cleared N finished claims` (test_claims.py::ClaimsInside::test_prune_clears_finished_claims_only), but it previews and takes one yes |
| `claims.py preserve` keeps claimed task lines as written; `--approved T#` keeps one edit the user saw on a card | `crav1-build-walk` | `crav1-build-walk/references/claims.md` · 1.212.0 | planned: claim events in `.crav1-2/events.jsonl` | not yet | decision 18 |
| Claims prune after a confirmed merge clears finished claims silently (`claims.py prune`) | `crav1-merge-pr` | `crav1-merge-pr/references/after-merge.md` · 1.196.0 | planned: claim events in `.crav1-2/events.jsonl` | not yet | decision 18; partial: after the merge, `build tick` releases the finished claim (test_build_results.py::Results::test_tick_refuses_an_unmerged_branch_then_ticks_a_merged_one); the merge itself clears nothing |
| A task listed in `claims.md` as `In progress:` is left unchanged (no renumber, reorder, rewrite, removal) | `crav1-plan-from-spec` | `crav1-plan-from-spec/SKILL.md` · 1.151.0 | `v2/crav1_2/ready_check.py` | not yet | decision 18: claimed tasks are read from claim events; partial: ready check reads claims (test_ready_check.py::Parity::test_own_claim_is_not_held); nothing preserves claimed lines on a rewrite |
| `claims.py preserve --before <old> --after tasks.md --root <spec-folder> --write [--approved <T#>]` keeps those lines and says once which claimed tasks were kept | `crav1-plan-from-spec` | `crav1-plan-from-spec/scripts/claims.py` · 1.151.0 | planned: claim events in `.crav1-2/events.jsonl` | not yet | decision 18 |
| Someone else's `In progress:` claim holds the task, `in progress by <user> since <date>` | `crav1-tasks-ready-to-build` | `crav1-tasks-ready-to-build/references/claims-and-sync.md` · 1.151.0 | `v2/crav1_2/ready_check.py` | ported (test_ready_check.py::Parity::test_broken_side_files) | proven on 1.x `claims.md`; decision 18 moves the record to claim events, so the test must follow |
| Your own claim does not hold the task (user from `git config user.name`, or a `user <name>` word in 2.0) | `crav1-tasks-ready-to-build` | `crav1-tasks-ready-to-build/references/claims-and-sync.md` · 1.160.0 | `v2/crav1_2/ready_check.py` | ported (test_ready_check.py::Parity::test_own_claim_is_not_held) | 1.x flag is `--user`; 2.0 word is `user <name>`; decision 18 moves the record to claim events |
| A claimed task built on an unmerged branch reads `built by <user>, waits for PR <n> to merge` | `crav1-tasks-ready-to-build` | `crav1-tasks-ready-to-build/references/claims-and-sync.md` · 1.175.0 | `v2/crav1_2/ready_check.py` | folded into crav1-2-ready-check | no test proves it; decision 18 |
| A claim older than three days or the file's `Claim max age:` gets a warning and is never cleared on its own | `crav1-tasks-ready-to-build` | `crav1-tasks-ready-to-build/references/claims-and-sync.md` · 1.151.0 | planned: claim events read by `v2/crav1_2/ready_check.py` | not yet | decision 18 |
| `Continue the build walk on <branch>:` only when the walk's claim user matches the current user; another user's walk is a Waiting line | `crav1-tasks-ready-to-build` | `crav1-tasks-ready-to-build/references/claims-and-sync.md` · 1.160.0 | planned: claim events read by `v2/crav1_2/ready_check.py` | not yet | decision 18 |
| Claimed tasks in `claims.md` are left unchanged: no renumber, reorder, rewrite, or removal | `crav1-tighten-and-plan-ready-to-build` | `crav1-tighten-and-plan-ready-to-build/SKILL.md` · 1.151.0 | planned: claim events in `.crav1-2/events.jsonl` | not yet | decision 18 |
| After writing `tasks.md`, `claims.py preserve --before --after --write [--approved T#]` keeps claims and says once which were kept | `crav1-tighten-and-plan-ready-to-build` | `crav1-tighten-and-plan-ready-to-build/scripts/claims.py` · 1.151.0 | planned: claim events in `.crav1-2/events.jsonl` | not yet | decision 18 |
| A claim older than three days gets a warning and is never cleared on its own | `crav1-tighten-and-plan-ready-to-build` | `crav1-tighten-and-plan-ready-to-build/SKILL.md` · 1.151.0 | planned: claim events in `.crav1-2/events.jsonl` | not yet | decision 18 |
| At the start: `claims.py prune` clears claims whose tasks are ticked or whose branch merged and says one summary line | `crav1-tighten-and-plan-ready-to-build` | `crav1-tighten-and-plan-ready-to-build/references/steps.md` · 1.196.0 | planned: claim events in `.crav1-2/events.jsonl` | not yet | decision 18 |
| A claimed `In progress:` task line in `tasks.md` is left unchanged; `claims.py preserve --before --after --root --write [--approved <T#>]` keeps it and says once which were kept | `crav1-tighten-plan` | `crav1-tighten-plan/SKILL.md` · 1.151.0 | planned: claim events in `.crav1-2/events.jsonl` | not yet | decision 18 |
| Claims are events in `.crav1-2/events.jsonl`; `claims.md` is rendered from them as a view and is not the record | none (new) | owner decision 18, 2026-12-02 | `v2/crav1_2/sot_views.py` | ported (test_sot_views.py::SotViews::test_claims_and_todos_use_breadcrumbs) |  |
| `.gitattributes` sets `merge=union` for `events.jsonl`, so merging develop into a branch keeps both sides' events, and two claims on one task are flagged | none (new) | owner decision 18, 2026-12-02 | `.crav1-2/.gitattributes` written by `init`; `v2/crav1_2/claims.py` | ported (test_claims.py::ClaimsInside::test_double_claim_from_a_union_merge) | `init` writes `.crav1-2/.gitattributes` with `events.jsonl merge=union`, and a real git merge of two branches keeps both sides and folds like either line order (test_order.py::Appends::test_union_merge_of_two_branches_folds_like_either_line_order, ::Appends::test_init_keeps_the_union_merge_rule); two claims on one task from two merged branches both load, and `claim list` flags `Double claim on T1` and says the earlier one stands |
| A claim that is verified and only waits for its merge gets one short line instead of the over-3-days warning | `crav1-tasks-ready-to-build` | `crav1-tighten-and-plan-ready-to-build/scripts/walk_progress.py` · 1.220.0 | none yet | not yet | |
| A claim older than three days whose branch walk waits for its merge, or was stopped before merge with its pull request open, is not called stale; the ready check says it waits for that pull request | `crav1-tasks-ready-to-build` | `crav1-tasks-ready-to-build/references/claims-and-sync.md` · 1.222.0 | none yet | not yet | |

### C096: Run every open task on a branch in one go

Plan, start, guard, record and resume a whole-branch run, stopping only at real stops and before the merge.

1.x skills: `crav1-build-walk`. Status: `partial`. 17 functions.

| Function | 1.x skill | 1.x source | 2.0 home | Status | Note |
| --- | --- | --- | --- | --- | --- |
| Whole-branch start card: `Build every open task on <branch>, in this order?` with `yes` and `stop` | `crav1-build-walk` | `crav1-build-walk/references/branch-run.md` · 1.155.0 | `v2/skills/crav1-2-build/` | not yet | partial: skill text (`crav1-2-build` references/branch.md) says this: the same question with the handles in order, and **Yes, build them (Recommended)**, **Change**, **Stop**; the ledger counts no text test as proof |
| Stacking: a task needing unmerged code is cut from that branch (`Cut from:`) and an ordered merge list is shown | `crav1-build-walk` | `crav1-build-walk/references/stack.md` · 1.142.0 | `v2/crav1_2/branch_map.py` | not yet | partial: 2.0 groups branches and detects loops for the ready check, but writes no cut or merge list |
| Whole-branch `plan` lists the open tasks in order, each with the stop that holds it | `crav1-build-walk` | `crav1-build-walk/references/branch-run.md` · 1.155.0 | `v2/crav1_2/build_plan.py` | ported (test_build_plan.py::Plan::test_ready_waiting_and_the_ending) | `build next <slug> [branch <name>]` (read-only) lists the ready tasks in order and one `Waiting:` line with the reason for each task that cannot be built |
| Whole-branch `start --yes` writes one claim line for every task, the `## Run` section, and the branch's `walk-progress.md` line, then commits and pushes | `crav1-build-walk` | `crav1-build-walk/references/branch-run.md` · 1.155.0 | `v2/crav1_2/claims.py` | not yet | partial: `claim take <slug> branch <name>` with `yes` claims every open task of the branch in one `claim.taken` (test_claims.py::ClaimsInside::test_preview_writes_nothing_then_yes_takes_the_open_tasks); no `## Run` section or `walk-progress.md` line, and nothing is committed or pushed |
| Before each task: fetch and merge origin in when behind, never rebase; a conflict is a stop | `crav1-build-walk` | `crav1-build-walk/references/branch-run.md` · 1.155.0 | none yet | not yet | |
| `guard` before each task stops when someone else claimed or changed one of the run's tasks | `crav1-build-walk` | `crav1-build-walk/references/branch-run.md` · 1.155.0 | `v2/skills/crav1-2-build/`, `v2/crav1_2/build_plan.py` | not yet | partial: the walk runs `build next <slug> branch <name>` again after each task (skill text only, `crav1-2-build` references/branch.md), and a task someone else claimed then waits (test_build_plan.py::Plan::test_held_claimed_and_own_claim); a changed task is not checked |
| `after` decides fix, continue, or stop; a fair try is three attempts | `crav1-build-walk` | `crav1-build-walk/references/branch-run.md` · 1.155.0 | none yet | not yet | |
| `record` writes the built task, commits progress, claims, `walk-progress.md` and `verify.md` in one specs commit, pushes both repos | `crav1-build-walk` | `crav1-build-walk/references/branch-run.md` · 1.176.0 | none yet | not yet | |
| One progress line per task such as `T9 done, tests green, starting T10`, and a fresh-session hint every N tasks (default 3) | `crav1-build-walk` | `crav1-build-walk/references/branch-run.md` · 1.155.0 | `v2/skills/crav1-2-build/` | not yet | partial: skill text (`crav1-2-build` SKILL.md and references/branch.md) says this: one line per task (`T3 built (abc1234)`, `T4 stopped: needs_fix`); every task runs in a fresh worker, so no fresh-session hint is needed; the ledger counts no text test as proof |
| Real stops of a branch run: open question, unrecorded stakeholder yes, manual or secret or host-setup or Runs-live step | `crav1-build-walk` | `crav1-build-walk/references/branch-run.md` · 1.155.0 | `v2/crav1_2/build_plan.py`, `v2/crav1_2/build_live.py` | not yet | partial: a task held by an open approval waits (test_build_plan.py::Plan::test_held_claimed_and_own_claim), and so does a live task until its live yes (test_build_live.py::Live::test_mark_previews_then_holds_the_task); open questions, manual, secret and host-setup steps are not tested |
| Real stops of a branch run: tests or lint red after a fair try, out-of-scope change, rejected push, sync conflict | `crav1-build-walk` | `crav1-build-walk/references/branch-run.md` · 1.155.0 | none yet | not yet | |
| A branch run always stops before the pull request merge; the merge is the next run through the merge card | `crav1-build-walk` | `crav1-build-walk/references/branch-run.md` · 1.155.0 | `v2/skills/crav1-2-build/` | not yet | partial: skill text (`crav1-2-build` references/branch.md) says this: the `branch` word "Never merges"; merging is `/crav1-2-ship merge`, with its own yes; the ledger counts no text test as proof |
| Rerunning a branch run resumes from `Next task:`, reuses its claim, and builds nothing twice | `crav1-build-walk` | `crav1-build-walk/references/branch-run.md` · 1.155.0 | `v2/crav1_2/build_plan.py`, `v2/crav1_2/claims.py` | ported (test_build_plan.py::Plan::test_a_built_task_frees_its_same_branch_dependant_and_is_not_offered) | from the log: `build next` again does not offer a built task; taking the claim again renews the same claim (test_claims.py::ClaimsInside::test_renew_keeps_the_claim_id_and_hours_are_checked) |
| After the last task, open or update the pull request through the open-pr skill under the start yes | `crav1-build-walk` | `crav1-build-walk/references/branch-run.md` · 1.155.0 | none yet | not yet | partial: the `branch` reference sends the push and the pull request through `/crav1-2-ship`, each with its own yes, not under the start yes; skill text with no test of that step |
| `walk-progress.md` keeps one `- Branch run:` line per branch (`running`, `stopped at T#`, `stopped before merge`, `merged`) via `branch_run.py status` | `crav1-build-walk` | `crav1-build-walk/references/branch-run.md` · 1.155.0 | none yet | not yet | |
| `branch_run.py ending` reads the progress file and prints `Before the merge:` notes from `--note` | `crav1-build-walk` | `crav1-build-walk/references/branch-run.md` · 1.176.0 | none yet | not yet | |
| A late record does not turn a branch line that says `stopped before merge, PR open`, or `merged`, back into running; the branch's line goes in the same commit as the progress update | `crav1-build-walk` | `crav1-build-walk/scripts/branch_run.py` · 1.224.0 | none yet | not yet | |

### C097: Run a live task only after a recorded yes

Dry-run a runs-live script, ask for the live yes, stamp it on the task, and hold it for an unapproved item.

1.x skills: `crav1-build-walk`. Status: `partial`. 5 functions.

| Function | 1.x skill | 1.x source | 2.0 home | Status | Note |
| --- | --- | --- | --- | --- | --- |
| Runs-live task: write the script, run the dry run `check`, ask for `yes` before the live run | `crav1-build-walk` | `crav1-build-walk/references/live.md` · 1.142.0 | `v2/crav1_2/build_live.py`, `v2/skills/crav1-2-build/` | ported (test_build_live.py::Live::test_mark_previews_then_holds_the_task) | `build live <slug> <T> mark` holds the task until its live yes is recorded, and `build launch` refuses it (test_build_live.py::Live::test_build_launch_refuses_a_held_live_task); that the walk runs the dry run and asks the yes first is skill text only (`crav1-2-build` references/task.md); the engine never runs the dry run |
| After the live `yes`, record `(live yes: <name>, <date>)` on the task line; the stamp ignores it | `crav1-build-walk` | `crav1-build-walk/references/live.md` · 1.142.0 | `v2/crav1_2/build_live.py` | ported (test_build_live.py::Live::test_approve_clears_the_hold) | the stamp is an `approval.recorded` event (role `live`) written by the person (git `user.name`, test_build_live.py::Live::test_approve_needs_a_person), not a mark on the task line |
| An unapproved Approval needed item holds a Runs-live task; Run next is the draft request or the record command | `crav1-build-walk` | `crav1-build-walk/references/live.md` · 1.157.0 | `v2/crav1_2/build_plan.py` | not yet | partial: any open approval holds the task in `build next` (test_build_plan.py::Plan::test_held_claimed_and_own_claim), and an open live yes names `build live <slug> <T> approve` (test_build_live.py::Live::test_mark_previews_then_holds_the_task); for another approval Run next names neither the draft request nor the record command |
| An `Approved:` line clears the hold but never replaces the user's own live yes | `crav1-build-walk` | `crav1-build-walk/references/live.md` · 1.142.0 | none yet | not yet | |
| A recorded live yes that the assistant's permission check refused is not a missing yes; print the `permission_block.py` lines | `crav1-build-walk` | `crav1-build-walk/references/live.md` · 1.143.0 | none yet | not yet | |

### C098: End a walk with Run next and Waiting lines

Print the script ending as-is, with one entry per ready branch and Waiting lines that name who and why.

1.x skills: `crav1-build-walk`. Status: `partial`. 22 functions.

| Function | 1.x skill | 1.x source | 2.0 home | Status | Note |
| --- | --- | --- | --- | --- | --- |
| Task waiting on a pushed branch: built tasks wait for the merge; an open unclaimed task still starts as new work | `crav1-build-walk` | `crav1-build-walk/references/common.md` · 1.186.0 | `v2/crav1_2/build_plan.py` | ported (test_build_plan.py::Plan::test_a_built_task_frees_its_same_branch_dependant_and_is_not_offered) | `build next` lists a built task as `built, waiting for the merge` and still offers the open tasks |
| A pushed task is waiting for its merge (`comment`, `wait-merge`, open pull request) and is not offered | `crav1-build-walk` | `crav1-build-walk/references/common.md` · 1.171.0 | `v2/crav1_2/build_plan.py` | ported (test_build_plan.py::Plan::test_a_built_task_frees_its_same_branch_dependant_and_is_not_offered) | in 2.0 a task is built when its final commit carries a handover with `left: none`; it waits for the merge and is not offered; the ready check's side is ported under crav1-tasks-ready-to-build (`test_ready_check.py::Parity::test_waiting_on_a_merge`) |
| A dependency pushed and verified on the same branch counts as done for the next task | `crav1-build-walk` | `crav1-build-walk/references/common.md` · 1.212.0 | `v2/crav1_2/build_plan.py` | ported (test_build_plan.py::Plan::test_a_built_task_frees_its_same_branch_dependant_and_is_not_offered) | a dependency built on the same branch frees the next task (T3 after T2); 2.0 needs no verify step for it |
| Recorded merged task counts as done and unblocks its dependants | `crav1-build-walk` | `crav1-build-walk/references/common.md` · 1.212.0 | `v2/crav1_2/slice_read.py` | not yet | 2.0 has no walk or build; the same ready decision is ported under crav1-tasks-ready-to-build (nearest 2.0 test: `test_ready_check.py::Parity::test_task_merged_outside_the_walk`); recorded merges only; the host lookup is a difference left on purpose |
| Ending is the script's `ending` as-is: Run next first, then Built and Left, Waiting, Uncommitted, no `Next:` line | `crav1-build-walk` | `crav1-build-walk/references/common.md` · 1.157.0 | `v2/skills/crav1-2-ready-check/`, `v2/crav1_2/build_plan.py`, `v2/skills/crav1-2-build/` | not yet | partial: 2.0 ready check ends with one `Run next:` block, but not the walk's Built, Left, Uncommitted lines; `build next` ends with `Run next:` then the `Waiting:` lines, printed as they are (test_build_plan.py::Plan::test_ready_waiting_and_the_ending), with built tasks in its text; no Left or Uncommitted lines |
| Run next label follows the step the branch is on (`Merge PR 71 for T5:`, `Tick T5, now that PR 71 is merged:`) | `crav1-build-walk` | `crav1-build-walk/references/common.md` · 1.198.0 | none yet | not yet | |
| One lead sentence before Run next, such as `T5 is pushed to PR 71 and waits for its merge.` | `crav1-build-walk` | `crav1-build-walk/references/common.md` · 1.171.0 | none yet | not yet | |
| Waiting lines name who or what and why | `crav1-build-walk` | `crav1-build-walk/references/common.md` · 1.164.0 | `v2/crav1_2/build_plan.py` | ported (test_build_plan.py::Plan::test_ready_waiting_and_the_ending) | `Waiting: T3 Report the import result: waits on T2`; the who: `claimed by <person> until <time>`, `held for approval by <role>` (test_build_plan.py::Plan::test_held_claimed_and_own_claim), `started by <person> on <branch>` (test_build_plan.py::Plan::test_another_persons_branch_waits) |
| In `wait-merge` the current branch is not a Run next entry; other ready branches are | `crav1-build-walk` | `crav1-build-walk/references/common.md` · 1.171.0 | none yet | not yet | |
| Two or more tasks on one entry use the branch form, never a comma list of T#s | `crav1-build-walk` | `crav1-build-walk/references/common.md` · 1.176.0 | `v2/crav1_2/build_plan.py` | ported (test_build_plan.py::Plan::test_ready_waiting_and_the_ending) | two ready tasks on one branch give one entry, `/crav1-2-build branch <slug> <branch>` |
| Each other ready branch is its own Run next block, with the next task and the whole-branch entry | `crav1-build-walk` | `crav1-build-walk/references/common.md` · 1.164.0 | none yet | not yet | |
| `**Catch up first**` block leads Run next when the specs repo is ahead or behind | `crav1-build-walk` | `crav1-build-walk/references/common.md` · 1.167.0 | none yet | not yet | |
| With no work branch left, Run next is `/crav1-verify-build-against-spec` | `crav1-build-walk` | `crav1-build-walk/references/steps.md` · 1.157.0 | none yet | not yet | |
| Pausing prints `Paused at <step>.` then the settle card and the ending | `crav1-build-walk` | `crav1-build-walk/references/progress.md` · 1.142.0 | none yet | not yet | |
| Walk prints its own ending and suppresses the step skill's Next, such as `/crav1-open-pr` after a commit | `crav1-build-walk` | `crav1-build-walk/references/common.md` · 1.142.0 | none yet | not yet | |
| The lead line puts the verb with the task list (`PR 5 is open for T21 and T19`) | `crav1-build-walk` | `crav1-build-walk/references/ending.md` · 1.220.0 | none yet | not yet | |
| The walk ending names where the run stands now, never an earlier task or old stop text; after a merge it names the tick; task text cut at 120 characters, each task once | `crav1-build-walk` | `crav1-build-walk/references/ending.md` · 1.221.0 | none yet | not yet | |
| When the walk wrote files it did not commit (progress files, `Synced at`, the pull request note), one card offers to commit them | `crav1-build-walk` | `crav1-build-walk/references/ending.md` · 1.221.0 | none yet | not yet | |
| An ending calls a task done only when it is ticked; a built and merged task waiting on its tick is named as waiting, with the check it waits on | `crav1-build-walk` | `crav1-build-walk/references/ending.md` · 1.221.0 | none yet | not yet | |
| The walk's `Written:` line says from git whether the run's commits are pushed or local and which files are uncommitted, and lists every task the run ticked, manual tasks too | `crav1-build-walk` | `crav1-build-walk/references/ending.md` · 1.222.0 | none yet | not yet | |
| `Written:` and `Uncommitted:` are read from each repo when the ending runs (`--code-repo` adds the code repo, `--written` only for what git cannot see), one short group per repo, the repo named first | `crav1-build-walk` | `crav1-tasks-ready-to-build/scripts/walk_ending.py` · 1.224.0 | none yet | not yet | |
| A walk stopped before the merge states the pull request once (`Merge pull request N into <base>, after your yes:`) | `crav1-build-walk` | `crav1-build-walk/references/branch-run-merge.md` · 1.224.0 | none yet | not yet | |

### C099: Verify a build against its spec, task by task

Classify each task with evidence a stranger could rerun, list acceptance with no task, write `verify.md`, and handle work verified on an unmerged branch.

1.x skills: `crav1-verify-build-against-spec`. Status: `partial`. 30 functions.

| Function | 1.x skill | 1.x source | 2.0 home | Status | Note |
| --- | --- | --- | --- | --- | --- |
| Find the spec by @-mention or `resolve_spec.py`; several matches list and stop; no match lists nearest slugs; no recency pick | `crav1-verify-build-against-spec` | `crav1-verify-build-against-spec/SKILL.md` | none yet | not yet | |
| Read only `spec.md`, `plan.md`, `tasks.md`, the previous `verify.md`, a named reference, and the tests the plan names | `crav1-verify-build-against-spec` | `crav1-verify-build-against-spec/SKILL.md` · 1.168.0 | none yet | not yet | |
| Choice word `full` shows the TL;DR and Tasks overview in chat; the brief reply is the default | `crav1-verify-build-against-spec` | `crav1-verify-build-against-spec/SKILL.md` · 1.168.0 | `v2/crav1_2/verify.py` (`verify show ... full`) | ported (test_verify.py::Show::test_tldr_lines_full_table_and_branch) | |
| Classify each task in dependency order under `Tasks — overview (dependency order)` | `crav1-verify-build-against-spec` | `crav1-verify-build-against-spec/SKILL.md` · 1.103.0 | `v2/crav1_2/verify.py` (`verify show`) | ported (test_verify.py::Show::test_each_status_word) | 2.0 words: verified, failed, claimed done unverified, stopped, not built, waiting |
| A task downstream of a failed task keeps its status and starts its Verify cell with `depends on T7 (failed)` | `crav1-verify-build-against-spec` | `crav1-verify-build-against-spec/SKILL.md` | `v2/crav1_2/verify.py` | ported (test_verify.py::Show::test_a_downstream_task_keeps_its_status_and_names_the_failed_one) | |
| Status `Implemented, verified`: row `[x]` and evidence ran and passed | `crav1-verify-build-against-spec` | `crav1-verify-build-against-spec/SKILL.md` | `v2/crav1_2/verify.py` | ported (test_verify.py::Show::test_each_status_word) | 2.0: `verified`, from the latest verify row |
| Status `Implemented, verified, tick pending`: evidence passed, row still `[ ]`, on an unmerged branch or recorded merged; the open box is a Gap | `crav1-verify-build-against-spec` | `crav1-verify-build-against-spec/references/tick-pending.md` · 1.136.0 | none yet | not yet | one wording since 1.182.0; the old `on branch` wording is still read |
| Status `Implemented, verify failed`: ticked or code exists but verify ran and failed | `crav1-verify-build-against-spec` | `crav1-verify-build-against-spec/SKILL.md` | `v2/crav1_2/verify.py` | ported (test_verify.py::Show::test_each_status_word) | 2.0: `failed` |
| Status `Not implemented`: still `[ ]` and neither tick-pending case | `crav1-verify-build-against-spec` | `crav1-verify-build-against-spec/SKILL.md` | `v2/crav1_2/verify.py` | ported (test_verify.py::Show::test_each_status_word) | 2.0: `not built`, or `waiting` when a task it waits on is not built |
| Status `Claimed done, unverified`, including a ticked task whose `(branch: X)` is not checked out | `crav1-verify-build-against-spec` | `crav1-verify-build-against-spec/SKILL.md` | none yet | not yet | |
| Results `pass`, `fail`, `untested`, `missing`; evidence must be something a stranger could rerun | `crav1-verify-build-against-spec` | `crav1-verify-build-against-spec/SKILL.md` | `v2/crav1_2/verify.py` (`verify record`) | ported (test_verify.py::Record::test_refusals) | 2.0 results: verified, failed, unverified; `how` names a command or a file, at most 300 characters |
| Acceptance lines with no `T#` stay in the matrix as `missing` and are listed in the TL;DR | `crav1-verify-build-against-spec` | `crav1-verify-build-against-spec/SKILL.md` | `v2/crav1_2/verify.py` (`verify show`) | ported (test_verify.py::Show::test_changes_since_the_last_row_acceptance_with_no_task_and_dropped_rows) | 2.0 lists them as "Acceptance with no task" in `verify show` and in the generated `verify.md` |
| Read an EARS or BDD export too; `spec.md` wins | `crav1-verify-build-against-spec` | `crav1-verify-build-against-spec/SKILL.md` | none yet | not yet | |
| `(verify: ui — <named check>)` tasks: open the written line in `ui/experience.md`, mark pass, fail, or untested; no screenshot | `crav1-verify-build-against-spec` | `crav1-verify-build-against-spec/references/ui-checks.md` · 1.211.0 | none yet | not yet | |
| A UI check whose screen has no recorded yes is `missing`, not a failure | `crav1-verify-build-against-spec` | `crav1-verify-build-against-spec/references/ui-checks.md` · 1.211.0 | none yet | not yet | |
| Host-setup task is verified only when the script's `check` prints `ok` for every setting; verify never runs `apply` | `crav1-verify-build-against-spec` | `crav1-verify-build-against-spec/references/host-setup-task.md` · 1.115.0 | none yet | not yet | |
| Verified on an unmerged branch: write the branch, commit and pull request in the evidence; an after-merge check is pending, not failed | `crav1-verify-build-against-spec` | `crav1-verify-build-against-spec/references/tick-pending.md` · 1.176.0 | `v2/crav1_2/verify.py` (`verify record`) | ported (test_verify.py::Record::test_refusals) | 2.0: `how` must name the branch and the commit; the pull request number is not required |
| Tick offer is a labelled Run next step `verify_rows.py tick`; the tick waits for a yes; verify never ticks by itself | `crav1-verify-build-against-spec` | `crav1-verify-build-against-spec/references/tick-pending.md` · 1.180.0 | `v2/crav1_2/verify.py`, `v2/crav1_2/build_results.py` | ported (test_verify.py::Record::test_preview_writes_nothing_then_yes_appends_one_row_and_a_repeat_appends_nothing) | 2.0: verify never ticks; `build tick` ticks after the merge |
| `verify.md` section order: TL;DR, Tasks overview, Acceptance details, Commands run, Skipped tests, Gaps | `crav1-verify-build-against-spec` | `crav1-verify-build-against-spec/assets/verify.md` | none yet | not yet | |
| TL;DR counts and id lists for each status plus `Acceptance with no task`; no `Next:` line in `verify.md` | `crav1-verify-build-against-spec` | `crav1-verify-build-against-spec/assets/verify.md` · 1.169.0 | `v2/crav1_2/spec_views.py` (`verify.md`) | ported (test_verify.py::View::test_verify_md_lists_the_acceptance_with_no_task_as_verify_show_does) | the acceptance with no task is the same line as in `verify show` |
| A `verify.md` row for a `T#` that `tasks.md` no longer has is dropped and the reply names it | `crav1-verify-build-against-spec` | `crav1-verify-build-against-spec/SKILL.md` · 1.167.0 | `v2/crav1_2/verify.py` | ported (test_verify.py::Show::test_changes_since_the_last_row_acceptance_with_no_task_and_dropped_rows) | |
| Scoped verify: `verify_rows.py scope` returns `rerun` and `kept` rows by branch or tip movement and spec stamp | `crav1-verify-build-against-spec` | `crav1-verify-build-against-spec/references/scoped-verify.md` · 1.172.0 | none yet | not yet | |
| `verify_rows.py set` writes one row, recounts the TL;DR, records the tip under `## Row tips`; `--all-rows` moves the spec stamp | `crav1-verify-build-against-spec` | `crav1-verify-build-against-spec/references/scoped-verify.md` · 1.172.0 | none yet | not yet | |
| Hard rules: no new acceptance, no pass without evidence, no spec edit to match code, no app scaffold, no review-pr or fix-bug run | `crav1-verify-build-against-spec` | `crav1-verify-build-against-spec/SKILL.md` | none yet | not yet | |
| The verify Result line prints tick pending once, and the total counts each task once | `crav1-verify-build-against-spec` | `crav1-verify-build-against-spec/references/tick-pending.md` · 1.218.0 | none yet | not yet | |
| `verify_rows.py rerun --plan <file> --yes` writes a batch of rows at once and skips a header row; `rerun-unchanged` re-dates only rows whose inputs did not change | `crav1-verify-build-against-spec` | `crav1-verify-build-against-spec/scripts/verify_rows.py` · 1.218.0 | none yet | not yet | |
| Ticking a task, a `(PR n)` or `merged` note, or a new `Synced at` line does not make verify recheck every row; a real change names the line that moved it, and one card offers all rows or only the rows whose code moved | `crav1-verify-build-against-spec` | `crav1-verify-build-against-spec/references/scoped-verify.md` · 1.221.0 | none yet | not yet | |
| Verify loads only the reference files the run needs, from one first command | `crav1-verify-build-against-spec` | `crav1-verify-build-against-spec/SKILL.md` · 1.222.0 | `v2/skills/crav1-2-verify/` | ported (test_verify_skill.py::SkillText::test_sizes_and_the_load_size_check) | |
| Verify reruns without a helper script: every `verify_rows.py` command takes `--get line`, and `plan --from-state` builds the rows from a small results file | `crav1-verify-build-against-spec` | `crav1-verify-build-against-spec/scripts/verify_rows.py` · 1.222.0 | none yet | not yet | |
| When spec, plan or tasks changed since the last verify, the reply groups the changed lines (branch lines, task lines, acceptance, other text) with counts and the rows each group touches; branch or task line changes only recommend checking those rows | `crav1-verify-build-against-spec` | `crav1-verify-build-against-spec/references/scoped-verify.md` · 1.222.0 | none yet | not yet | |

### C100: Prepare the live host and test dependencies before verifying

Refresh the live host, check test dependencies, and ask start, skip or stop for each missing one.

1.x skills: `crav1-verify-build-against-spec`. Status: `partial`. 10 functions.

| Function | 1.x skill | 1.x source | 2.0 home | Status | Note |
| --- | --- | --- | --- | --- | --- |
| Live-host refresh before live evidence: when to refresh, documented restart, health wait, current port | `crav1-verify-build-against-spec` | `crav1-verify-build-against-spec/references/live-host.md` | none yet | not yet | |
| Cannot refresh the host: mark `untested` or `claimed done, unverified` and wait for `ready` or `stop` | `crav1-verify-build-against-spec` | `crav1-verify-build-against-spec/references/live-host.md` | none yet | not yet | |
| Record the refresh and health command under `Commands run` | `crav1-verify-build-against-spec` | `crav1-verify-build-against-spec/references/live-host.md` | none yet | not yet | |
| Local dependency preflight: detect what tests need from config and compose files, check each is running | `crav1-verify-build-against-spec` | `crav1-verify-build-against-spec/references/test-dependencies.md` | `v2/crav1_2/verify_deps.py` (`verify deps`) | ported (test_verify_deps.py::Deps::test_the_four_states_for_each_runtime) | 2.0 reads the compose files, `.env.example`, the `pyproject.toml` `[tool.*]` tables and the test configuration (`pytest.ini`, `tox.ini`, `setup.cfg` `[tool:pytest]`, a documented root `.ini`, `.cfg` or `.toml` file) |
| `dep_check.py containers --service <name>` looks for docker or podman containers first (`running`, `stopped`, `no-container`, `no-runtime`) | `crav1-verify-build-against-spec` | `crav1-verify-build-against-spec/scripts/dep_check.py` · 1.198.0 | `v2/crav1_2/verify_deps.py` | ported (test_verify_deps.py::Deps::test_the_four_states_for_each_runtime) | 2.0 asks podman first, then docker; with no runtime it checks the local port |
| Dependency down: ask `start`, `skip`, or `stop` once per dependency; a failed start asks again | `crav1-verify-build-against-spec` | `crav1-verify-build-against-spec/references/test-dependencies.md` | `v2/crav1_2/verify_deps.py`, `v2/skills/crav1-2-verify/` | ported (test_verify_skill.py::SkillText::test_each_word_follows_the_plan) | the engine ends with the three choice words; the skill asks once per dependency and checks again after start |
| A worker runs only the tests that do not need the missing dependency and never waits on a full run | `crav1-verify-build-against-spec` | `crav1-verify-build-against-spec/references/test-dependencies.md` · 1.198.0 | none yet | not yet | |
| Headless two-pass questions file and a `BLOCKER:` line at the top of the summary | `crav1-verify-build-against-spec` | `crav1-verify-build-against-spec/references/test-dependencies.md` | none yet | not yet | |
| A test skipped for a missing dependency blocks `verified` unless the user chose skip; then `Skipped tests` lists it with the date | `crav1-verify-build-against-spec` | `crav1-verify-build-against-spec/references/test-dependencies.md` | none yet | not yet | |
| A skip message in test output that the preflight missed is treated the same and the dependency is named in `verify.md` | `crav1-verify-build-against-spec` | `crav1-verify-build-against-spec/references/test-dependencies.md` | none yet | not yet | |

### C101: Reply after verify with the next step

Print the brief verify reply and name fix, build, plan, tighten, open-pr or nothing next.

1.x skills: `crav1-verify-build-against-spec`. Status: `partial`. 12 functions.

| Function | 1.x skill | 1.x source | 2.0 home | Status | Note |
| --- | --- | --- | --- | --- | --- |
| Brief chat reply from `walk_ending.py --verify <state file>`: Result line, changed-since-last-verify lines, Run next, report path | `crav1-verify-build-against-spec` | `crav1-verify-build-against-spec/references/reply.md` · 1.168.0 | none yet | not yet | |
| Reply state fields: `steps`, `plan_notes`, `waiting`, `full`, `walk` | `crav1-verify-build-against-spec` | `crav1-verify-build-against-spec/references/reply.md` · 1.168.0 | none yet | not yet | |
| `**Catch up first**` block for an uncommitted `verify.md` or a plan note, with commit and push entries | `crav1-verify-build-against-spec` | `crav1-verify-build-against-spec/references/reply.md` · 1.168.0 | none yet | not yet | |
| Next step, inner-loop ids remain: `Fix T6:` with `/crav1-fix-build-gaps <slug> T6`, several ids walk in order | `crav1-verify-build-against-spec` | `crav1-verify-build-against-spec/references/next-fix.md` · 1.168.0 | `v2/crav1_2/verify.py` (`verify next`) | ported (test_verify.py::Next::test_each_state_and_the_order) | 2.0 names `/crav1-2-verify fix <slug> T6` |
| Next step, only not-implemented tasks remain: one `/crav1-build-walk <slug> T#` per ready branch | `crav1-verify-build-against-spec` | `crav1-verify-build-against-spec/references/next-build.md` · 1.168.0 | `v2/crav1_2/verify.py` (`verify next`) | ported (test_verify.py::Next::test_each_state_and_the_order) | 2.0 names one `/crav1-2-build branch <slug> <branch>` per ready branch |
| Next step, acceptance with no task: `Plan a task for A3:` with `/crav1-plan-from-spec <slug>` | `crav1-verify-build-against-spec` | `crav1-verify-build-against-spec/references/next-plan.md` · 1.168.0 | none yet | not yet | |
| Next step, acceptance that should not stay: `/crav1-tighten-spec <slug>`, never a hand edit | `crav1-verify-build-against-spec` | `crav1-verify-build-against-spec/references/next-tighten.md` · 1.168.0 | none yet | not yet | |
| Next step, all verified and a branch not merged: `/crav1-open-pr`, or update PR `<n>` | `crav1-verify-build-against-spec` | `crav1-verify-build-against-spec/references/next-open-pr.md` · 1.168.0 | `v2/crav1_2/verify.py` (`verify next`) | ported (test_verify.py::Next::test_each_state_and_the_order) | 2.0 names `/crav1-2-ship pr <slug>`, which opens or updates the pull request |
| Next step, all verified and merged: `Nothing needed now.` | `crav1-verify-build-against-spec` | `crav1-verify-build-against-spec/references/next-done.md` · 1.168.0 | `v2/crav1_2/verify.py` (`verify next`) | ported (test_verify.py::Next::test_each_state_and_the_order) | |
| When the build walk opened this skill, the reply has no Run next and the walk prints its own ending | `crav1-verify-build-against-spec` | `crav1-verify-build-against-spec/references/next-walk.md` · 1.168.0 | none yet | not yet | |
| The verify reply never offers verify again; the walk offers verify only when `verify.md` is behind | `crav1-verify-build-against-spec` | `crav1-verify-build-against-spec/references/reply.md` · 1.222.0 | `v2/crav1_2/verify.py` (`verify next`) | ported (test_verify.py::Next::test_each_state_and_the_order) | |
| The result line puts verified first and words the rest plainly (`45 verified, 7 verified and waiting for their tick, 16 not implemented`) | `crav1-verify-build-against-spec` | `crav1-verify-build-against-spec/scripts/verify_rows.py` · 1.222.0 | `v2/crav1_2/verify.py` (`verify next`) | ported (test_verify.py::Next::test_each_state_and_the_order) | |

### C102: Run an exploratory test of a built slice

Use the slice in a careful pass and a random pass of the same length, record bugs as found, and write `explore.md`.

1.x skills: `crav1-run-exploratory-test`. Status: `carried`. 18 functions.

| Function | 1.x skill | 1.x source | 2.0 home | Status | Note |
| --- | --- | --- | --- | --- | --- |
| Runs only when the slice has a build: a checked `T#` in `tasks.md` or built code in the tree | `crav1-run-exploratory-test` | `crav1-run-exploratory-test/SKILL.md` · 1.16.0 | none yet | carried | 2.0 has no exploratory-test skill; its scenarios (`crav1-2-scenarios`) are planned checks, not exploration |
| No build, or nothing to open, run or click: stops, writes nothing, does not start Build or name a lane | `crav1-run-exploratory-test` | `crav1-run-exploratory-test/SKILL.md` · 1.16.0 | none yet | carried |  |
| Slice choice: the named `docs/specs/<slug>/`, the only built slice, or options only (slug and title) when several are built | `crav1-run-exploratory-test` | `crav1-run-exploratory-test/SKILL.md` · 1.16.0 | none yet | carried |  |
| Reads `spec.md`, `plan.md`, `tasks.md` to know the slice and keep the plan's checks out of the file | `crav1-run-exploratory-test` | `crav1-run-exploratory-test/SKILL.md` · 1.16.0 | none yet | carried |  |
| Does not run, copy or mark pass or fail the checks the plan already named | `crav1-run-exploratory-test` | `crav1-run-exploratory-test/SKILL.md` · 1.16.0 | none yet | carried | partial parallel: `crav1-2-ready-check` lists scenarios without a test, but runs nothing |
| Pass one: use the slice once, each step following what the last action showed; counts every action | `crav1-run-exploratory-test` | `crav1-run-exploratory-test/SKILL.md` · 1.16.0 | none yet | carried |  |
| A bug found in pass one is written before the next action | `crav1-run-exploratory-test` | `crav1-run-exploratory-test/SKILL.md` · 1.16.0 | none yet | carried |  |
| Pass two: no longer careful, does not replay pass one or the plan's checks; each action follows what is on screen or the last response | `crav1-run-exploratory-test` | `crav1-run-exploratory-test/SKILL.md` · 1.16.0 | none yet | carried |  |
| Pass two adds randomness: double-click, hover back and forth, repeating an action, reusing the same control; screen-only ones skipped for non-screen slices | `crav1-run-exploratory-test` | `crav1-run-exploratory-test/SKILL.md` · 1.16.0 | none yet | carried |  |
| Pass two length is the pass-one action count; user never sets a clock, minutes or timer | `crav1-run-exploratory-test` | `crav1-run-exploratory-test/SKILL.md` · 1.16.0 | none yet | carried |  |
| Stop named `matched the first pass` when the action count is reached | `crav1-run-exploratory-test` | `crav1-run-exploratory-test/SKILL.md` · 1.16.0 | none yet | carried |  |
| Stop named `the user said stop` when the user stops sooner; pass two is skipped if said in pass one; written bugs stay | `crav1-run-exploratory-test` | `crav1-run-exploratory-test/SKILL.md` · 1.16.0 | none yet | carried |  |
| Bug record: what broke, what was done, what the last action showed, which pass; written when it happens | `crav1-run-exploratory-test` | `crav1-run-exploratory-test/SKILL.md` · 1.16.0 | none yet | carried |  |
| Writes `docs/specs/<slug>/explore.md` with `## Run N`, slice, pass one actions, stop, Learned, Bugs `B1`...; appends later runs and continues `B#` numbers | `crav1-run-exploratory-test` | `crav1-run-exploratory-test/SKILL.md` · 1.16.0 | none yet | carried |  |
| No bug writes `Bugs: none` and still writes the stop | `crav1-run-exploratory-test` | `crav1-run-exploratory-test/SKILL.md` · 1.16.0 | none yet | carried |  |
| Does not edit `spec.md`, `plan.md`, `tasks.md`, `verify.md`, `fix-log.md` or code; no commit, push or PR | `crav1-run-exploratory-test` | `crav1-run-exploratory-test/SKILL.md` · 1.16.0 | none yet | carried |  |
| Bugs are not sent to `/crav1-fix-bug` unless the user says so in that turn; then `/crav1-fix-bug` rules apply for that bug without starting its lane | `crav1-run-exploratory-test` | `crav1-run-exploratory-test/SKILL.md` · 1.16.0 | none yet | carried |  |
| Output block: slice, file written, stop name, bugs written or `Bugs: none`; ending `Run next: nothing needed now.` plus Uncommitted line | `crav1-run-exploratory-test` | `crav1-run-exploratory-test/SKILL.md` · 1.122.0 | none yet | carried |  |

### C103: Fix verify gaps one at a time with the smallest fix

Queue failed and unverified rows from the verify report or a live site, fix the next one, rerun its evidence, and log it.

1.x skills: `crav1-fix-build-gaps`. Status: `partial`. 24 functions.

| Function | 1.x skill | 1.x source | 2.0 home | Status | Note |
| --- | --- | --- | --- | --- | --- |
| Opening question: gaps from the verify report, or a live-site gap | `crav1-fix-build-gaps` | `crav1-fix-build-gaps/SKILL.md` · 1.56.0 | none yet | not yet | |
| Choice words `verify-gaps` and `live-gaps` answer the question; a headless run with none stops and names them | `crav1-fix-build-gaps` | `crav1-fix-build-gaps/SKILL.md` | none yet | not yet | |
| The question is skipped when the message names a `Gap` id, `T#`, "from verify", a URL, a port, or "live" | `crav1-fix-build-gaps` | `crav1-fix-build-gaps/SKILL.md` | none yet | not yet | |
| `verify.md` missing and no live gap named: stop with Run next `Check the build against the spec:` and the verify command | `crav1-fix-build-gaps` | `crav1-fix-build-gaps/branches/verify-gaps/BRANCH.md` | none yet | not yet | |
| Inner-loop queue order: verify failed, then claimed done unverified, then wiring `G#` | `crav1-fix-build-gaps` | `crav1-fix-build-gaps/branches/verify-gaps/BRANCH.md` | `v2/crav1_2/verify_fix.py` (`verify fix`) | ported (test_verify_fix.py::Fix::test_queue_order_and_exclusions) | 2.0: failed, claimed done unverified, then stopped (no wiring gaps in 2.0) |
| Not in the queue: `Not implemented` goes to `/crav1-build-tasks`, acceptance with no task goes to plan or tighten-spec | `crav1-fix-build-gaps` | `crav1-fix-build-gaps/branches/verify-gaps/BRANCH.md` | `v2/crav1_2/verify_fix.py` | ported (test_verify_fix.py::Fix::test_queue_order_and_exclusions) | 2.0: not built goes to build, acceptance with no task to the plan step |
| A named `T#`, `A#` or `G#` is taken if inner-loop; a not-implemented or no-task id stops and points elsewhere | `crav1-fix-build-gaps` | `crav1-fix-build-gaps/branches/verify-gaps/BRANCH.md` | `v2/crav1_2/verify_fix.py` | ported (test_verify_fix.py::Fix::test_a_named_task_inside_and_outside_the_queue) | 2.0 takes a task (`T#`); `A#` and `G#` ids are not taken |
| Omitting the Gap takes the next queue item and lists the rest as `F2`, `F3` | `crav1-fix-build-gaps` | `crav1-fix-build-gaps/branches/verify-gaps/BRANCH.md` | `v2/crav1_2/verify_fix.py` | ported (test_verify_fix.py::Fix::test_queue_order_and_exclusions) | |
| Queue is rebuilt each turn minus rows fixed in `fix-log.md` whose evidence reran green; one cause behind several rows is one item | `crav1-fix-build-gaps` | `crav1-fix-build-gaps/branches/verify-gaps/BRANCH.md` | none yet | not yet | |
| Stop conditions: behaviour not in the spec, a non-goal or rejected ADR, playbook-only workspace, empty queue | `crav1-fix-build-gaps` | `crav1-fix-build-gaps/branches/verify-gaps/BRANCH.md` | none yet | not yet | |
| Confirm the before-state: rerun that row's evidence once and quote the failure | `crav1-fix-build-gaps` | `crav1-fix-build-gaps/branches/verify-gaps/BRANCH.md` | `v2/crav1_2/verify_fix.py`, `v2/skills/crav1-2-verify/references/fix.md` | ported (test_verify_fix.py::Fix::test_queue_order_and_exclusions) | the engine prints the rule and the evidence; the fresh worker reruns it |
| Choice word `new-branch` creates `fix/<slug>` from the into branch when on a base or other branch | `crav1-fix-build-gaps` | `crav1-fix-build-gaps/SKILL.md` · 1.99.0 | none yet | not yet | |
| Branch card on a base branch: `Create fix/<slug> from <into>`, `Use an existing branch`, `Stop`; other branch adds `Stay on <current>`; headless stops | `crav1-fix-build-gaps` | `crav1-fix-build-gaps/branches/verify-gaps/BRANCH.md` · 1.99.0 | none yet | not yet | |
| Smallest fix only: product code for a failed row, tests that cover existing acceptance, inner-loop wiring | `crav1-fix-build-gaps` | `crav1-fix-build-gaps/branches/verify-gaps/BRANCH.md` | `v2/crav1_2/verify_fix.py`, `v2/skills/crav1-2-verify/references/fix.md` | ported (test_verify_fix.py::Fix::test_queue_order_and_exclusions) | |
| Do not edit `spec.md`, weaken the failing check, refactor unrelated files, or add endpoints the spec lacks | `crav1-fix-build-gaps` | `crav1-fix-build-gaps/branches/verify-gaps/BRANCH.md` | `v2/crav1_2/verify_fix.py`, `v2/skills/crav1-2-verify/references/fix.md` | ported (test_verify_fix.py::Fix::test_queue_order_and_exclusions) | |
| Verify the fix in the same turn: live-host refresh, dependency preflight, rerun the same evidence, rerun repo tests | `crav1-fix-build-gaps` | `crav1-fix-build-gaps/branches/verify-gaps/BRANCH.md` | none yet | not yet | |
| Tick `tasks.md` `[x]` only when that task's stated verify now passes | `crav1-fix-build-gaps` | `crav1-fix-build-gaps/branches/verify-gaps/BRANCH.md` | none yet | not yet | |
| Write or append a dated `fix-log.md` entry: TL;DR, source, gap, before, after, tests, remaining | `crav1-fix-build-gaps` | `crav1-fix-build-gaps/branches/verify-gaps/assets/fix-log.md` | none yet | not yet | |
| Optionally patch only the one row in `verify.md`; an older `live-fix.md` may get a one-line pointer | `crav1-fix-build-gaps` | `crav1-fix-build-gaps/branches/verify-gaps/BRANCH.md` | none yet | not yet | |
| Live-gaps branch: same walk, prefer live or untested wiring rows, never auto-pick `Not implemented` | `crav1-fix-build-gaps` | `crav1-fix-build-gaps/branches/live-gaps/BRANCH.md` · 1.56.0 | none yet | not yet | |
| Short chat reply: one lead sentence with before and after, tests, files changed, remaining `F#` ids | `crav1-fix-build-gaps` | `crav1-fix-build-gaps/branches/verify-gaps/BRANCH.md` · 1.171.0 | none yet | not yet | |
| Ending: `**Catch up first**` for an uncommitted or unpushed fix with `/crav1-finalize-commit` and `/crav1-open-pr pr<n>` | `crav1-fix-build-gaps` | `crav1-fix-build-gaps/branches/verify-gaps/BRANCH.md` · 1.171.0 | none yet | not yet | |
| Ending: `Fix the next gap:` when the queue has an id, else `Check the fix against the spec:` with the verify command | `crav1-fix-build-gaps` | `crav1-fix-build-gaps/branches/verify-gaps/BRANCH.md` · 1.171.0 | none yet | not yet | |
| Hard rules: spec frozen, one item per turn unless a shared cause is named, no success without rerunning the evidence, no fix-bug run | `crav1-fix-build-gaps` | `crav1-fix-build-gaps/branches/verify-gaps/BRANCH.md` | none yet | not yet | |

### C104: Classify a real bug and name its lane

Take one named bug, decide whether it is a spec, plan, code or host-setting miss, and name the command for that lane without running it.

1.x skills: `crav1-fix-bug`. Status: `partial`. 30 functions.

| Function | 1.x skill | 1.x source | 2.0 home | Status | Note |
| --- | --- | --- | --- | --- | --- |
| Runs only when this turn names one real bug; with none named it stops and never goes hunting (no scan of the repo, `verify.md`, issues, tickets or production) | `crav1-fix-bug` | `crav1-fix-bug/SKILL.md` · 1.7.0 | `v2/crav1_2/verify_fix.py` (`verify bug`) | ported (test_verify_fix.py::Bug::test_the_missing_seen_question_and_no_bug_text) | |
| Never picks a bug for the user and never asks them to choose from bugs it found | `crav1-fix-bug` | `crav1-fix-bug/SKILL.md` · 1.7.0 | none yet | not yet | |
| Not started automatically: spark, ideas, bundle, existing, specify, plan and verify do not run it, and other skills do not run it | `crav1-fix-bug` | `crav1-fix-bug/SKILL.md` · 1.7.0 | none yet | not yet | |
| A real bug is a verify failure on work that is already shipping, or a defect from outside (a report or production) | `crav1-fix-bug` | `crav1-fix-bug/SKILL.md` · 1.7.0 | none yet | not yet | |
| Work counts as shipping when the user says it shipped, it is in production, or the failure is on the default branch after the change merged | `crav1-fix-bug` | `crav1-fix-bug/SKILL.md` · 1.7.0 | none yet | not yet | |
| Not a real bug: a design gap found before Build stays in the spec, and an unfinished task stays that task; it says where and stops with no lane | `crav1-fix-bug` | `crav1-fix-bug/SKILL.md` · 1.7.0 | `v2/crav1_2/verify_fix.py` | ported (test_verify_fix.py::Bug::test_not_a_real_bug_and_the_fix_queue) | |
| A one-off flaky check is a note, unless the user says it keeps blocking ship, in which case it is a real bug | `crav1-fix-bug` | `crav1-fix-bug/SKILL.md` · 1.7.0 | `v2/crav1_2/verify_fix.py` | ported (test_verify_fix.py::Bug::test_not_a_real_bug_and_the_fix_queue) | |
| A missing or wrong host setting (branch policy, required build, reviewers, approval, variable group) stays with host setup; points at `/crav1-host-setup` and does not run it | `crav1-fix-bug` | `crav1-fix-bug/SKILL.md` | `v2/crav1_2/verify_fix.py` | ported (test_verify_fix.py::Bug::test_the_block_for_each_lane) | 2.0 names host setup (no 2.0 host-setup skill yet) |
| A verify failure on work not shipping yet stays in the inner loop; points at `/crav1-fix-build-gaps` and does not run it | `crav1-fix-bug` | `crav1-fix-bug/SKILL.md` · 1.7.0 | `v2/crav1_2/verify_fix.py` | ported (test_verify_fix.py::Bug::test_not_a_real_bug_and_the_fix_queue) | 2.0 points at `/crav1-2-verify fix <slug>` |
| Where it was seen is one of verify, a report, or production; the place the user already named is used | `crav1-fix-bug` | `crav1-fix-bug/SKILL.md` · 1.7.0 | `v2/skills/crav1-2-add-to-sot/` | not yet | partial: add-to-sot can capture a report as a note, but records no place or lane |
| Bug named but place not: one options-only question (verify, a report, production), stops until picked, never guessed | `crav1-fix-bug` | `crav1-fix-bug/SKILL.md` · 1.7.0 | `v2/crav1_2/verify_fix.py` | ported (test_verify_fix.py::Bug::test_the_missing_seen_question_and_no_bug_text) | |
| Reads only what the user pointed at plus the spec or shipped behaviour already in front of them; no repo search for a matching bug; writes no files | `crav1-fix-bug` | `crav1-fix-bug/SKILL.md` · 1.7.0 | none yet | not yet | |
| Output block `Bug / Seen / Breaks / Lane / Why`, one line each | `crav1-fix-bug` | `crav1-fix-bug/SKILL.md` · 1.7.0 | `v2/crav1_2/verify_fix.py` | ported (test_verify_fix.py::Bug::test_the_block_for_each_lane) | |
| Lane: a spec miss (spec silent or disagreeing with shipping behaviour) goes to Specify | `crav1-fix-bug` | `crav1-fix-bug/SKILL.md` · 1.7.0 | `v2/crav1_2/verify_fix.py` | ported (test_verify_fix.py::Bug::test_the_block_for_each_lane) | 2.0 reads the lane from the user's words; the spec skill arrives later |
| Lane: a plan miss (plan never named the file or check) goes to Plan | `crav1-fix-bug` | `crav1-fix-bug/SKILL.md` · 1.7.0 | `v2/crav1_2/verify_fix.py` | ported (test_verify_fix.py::Bug::test_the_block_for_each_lane) | the plan step arrives later |
| Lane: a verify miss, or a broken implementation against a spec and plan that are right, goes to Build | `crav1-fix-bug` | `crav1-fix-bug/SKILL.md` · 1.7.0 | `v2/crav1_2/verify_fix.py` | ported (test_verify_fix.py::Bug::test_the_block_for_each_lane) | |
| An outside defect with no spec saying what shipping must do goes to Specify; no spec text is invented and no slug is created | `crav1-fix-bug` | `crav1-fix-bug/SKILL.md` · 1.7.0 | `v2/crav1_2/verify_fix.py` | ported (test_verify_fix.py::Bug::test_an_outside_defect_with_no_spec_starts_in_specify) | |
| No spec in front of it: `Breaks` is the shipped behaviour in the user's words and no `spec.md` is written | `crav1-fix-bug` | `crav1-fix-bug/SKILL.md` · 1.7.0 | none yet | not yet | |
| Names the lane but does not start it and does not run the command that lane would use | `crav1-fix-bug` | `crav1-fix-bug/SKILL.md` · 1.7.0 | `v2/crav1_2/verify_fix.py`, `v2/skills/crav1-2-verify/references/bug.md` | ported (test_verify_fix.py::Bug::test_the_block_for_each_lane) | |
| Writes nothing: no code, `spec.md`, `plan.md`, `tasks.md`, `verify.md`, pull request, Azure Boards work item, `work-item.md`, commit or push | `crav1-fix-bug` | `crav1-fix-bug/SKILL.md` · 1.7.0 | `v2/crav1_2/verify_fix.py` | ported (test_verify_fix.py::Bug::test_the_block_for_each_lane) | the test checks the log and both trees are unchanged |
| Runs no other kit skill and does not open their files; a refusal because a skill is command-only is expected | `crav1-fix-bug` | `crav1-fix-bug/SKILL.md` · 1.134.0 | none yet | not yet | |
| Run next for a spec miss: reason `the bug is a spec miss` above `/crav1-tighten-spec` | `crav1-fix-bug` | `crav1-fix-bug/SKILL.md` · 1.122.0 | none yet | not yet | |
| Run next for a plan miss: reason `the bug is a plan miss` above `/crav1-plan-from-spec` | `crav1-fix-bug` | `crav1-fix-bug/SKILL.md` · 1.122.0 | none yet | not yet | |
| Run next for a code miss: reason `the bug is a code miss` above `/crav1-build-tasks` | `crav1-fix-bug` | `crav1-fix-bug/SKILL.md` · 1.122.0 | none yet | not yet | |
| Run next for a host setting: reason `the bug is a host setting` above `/crav1-host-setup`; not a real bug ends with `Run next: nothing needed now.` | `crav1-fix-bug` | `crav1-fix-bug/SKILL.md` · 1.122.0 | none yet | not yet | |
| Gap path: a gap or bug found mid-run gets a read-only check first (real gap, already covered by a task, working as designed, or not a kit or project issue) | `crav1-fix-bug` | `crav1-docs/reference/gap-path.md` · 1.218.0 | none yet | not yet | shared by the build walk and branch runs, add-to-spec, verify, fix-bug, review-pr and the ready check; `gap_path.py` |
| Gap path: only a real gap gets the **Add as work?** card with a recommended size (small fix of one or two task rows, or a spec change of one acceptance line); on yes the kit writes the rows or the line and gives one Run next | `crav1-fix-bug` | `crav1-fix-bug/scripts/gap_path.py` · 1.218.0 | none yet | not yet | skills read `gap-path.md` only when a gap turns up |
| Fix-bug looks once at `tasks.md`: a row that covers the fix goes to `/crav1-build-tasks <slug> T<n>`, a missing row gets small-fix rows, never "go run plan-from-spec" | `crav1-fix-bug` | `crav1-fix-bug/SKILL.md` · 1.218.0 | none yet | not yet | |
| Root cause first: an inferred cause gets a read-only investigation (host and command-line reads, file checks, run history, pipeline trigger against changed paths) before any fix is offered | `crav1-fix-bug` | `crav1-fix-bug/references/root-cause.md` · 1.219.0 | none yet | not yet | `root_cause.py` |
| Only a confirmed cause gets fix options and a recommendation; an unconfirmed cause names the missing evidence, proposes no fix, and never hands off to a fix skill | `crav1-fix-bug` | `crav1-fix-bug/scripts/root_cause.py` · 1.219.0 | none yet | not yet | |

### C105: Draft a commit message in the house style

Draft first, in the CRAV1 or git-log style, persist the style choice, then offer commit, copy, change or stop.

1.x skills: `crav1-finalize-commit`. Status: `not yet`. 21 functions.

| Function | 1.x skill | 1.x source | 2.0 home | Status | Note |
| --- | --- | --- | --- | --- | --- |
| Always draft first; there is no opening question before the wording | `crav1-finalize-commit` | `crav1-finalize-commit/SKILL.md` · 1.83.0 | `v2/skills/crav1-2-ship/` | not yet | partial: the `crav1-2-ship` skill drafts the message before the preview and the one yes; skill text only, no test |
| Choices are offered after the blocks exist, never before | `crav1-finalize-commit` | `crav1-finalize-commit/SKILL.md` · 1.89.0 | none yet | not yet | |
| Choice word `message-only`: draft and show, no commit, the same as `copy` | `crav1-finalize-commit` | `crav1-finalize-commit/references/choice-words.md` | none yet | not yet | |
| Choice word `commit-now` (or `commit` typed in the invocation): draft, show, then commit with no choice question | `crav1-finalize-commit` | `crav1-finalize-commit/references/choice-words.md` · 1.76.1 | none yet | not yet | |
| Choice word `commit-push`: commit, then one plain `git push` after the fetch check says nothing was lost; no force push | `crav1-finalize-commit` | `crav1-finalize-commit/references/choice-words.md` · 1.199.0 | none yet | not yet | |
| Choice word `pull`: fetch, then the pull path or the nothing-lost check, with no commit first | `crav1-finalize-commit` | `crav1-finalize-commit/references/choice-words.md` · 1.81.0 | none yet | not yet | |
| Style words `crav1` and `git-log` answer the style question for this commit only | `crav1-finalize-commit` | `crav1-finalize-commit/references/choice-words.md` | none yet | not yet | |
| A headless run with no choice word drafts, shows the blocks, and ends as `copy` | `crav1-finalize-commit` | `crav1-finalize-commit/SKILL.md` | none yet | not yet | |
| Inspect staged files first, else unstaged; read about 8 to 15 recent log entries; try the Windows git path | `crav1-finalize-commit` | `crav1-finalize-commit/branches/message-only/BRANCH.md` | none yet | not yet | |
| CRAV1 style: one-line sentence-case Summary starting with a verb, `(T#)` when a task row completes, no Conventional Commits | `crav1-finalize-commit` | `crav1-finalize-commit/branches/message-only/references/style.md` | none yet | not yet | |
| CRAV1 style Description: hyphen bullets starting with a verb, no file list, no work-item mention in the body | `crav1-finalize-commit` | `crav1-finalize-commit/branches/message-only/references/style.md` | none yet | not yet | |
| Git-log style: copy the shape of recent subjects and bodies; never copy an old trailing `#<id>` line | `crav1-finalize-commit` | `crav1-finalize-commit/branches/message-only/BRANCH.md` | none yet | not yet | |
| Persist rule files for style (`draft-commit-style`, `draft-commit-gitlog`) in Cursor, Claude Code project and user locations, plus legacy names | `crav1-finalize-commit` | `crav1-finalize-commit/branches/message-only/BRANCH.md` | none yet | not yet | |
| Style question ids `once`, `onward`, `log-once`, `log-onward`; `onward` writes the rule and deletes the other one | `crav1-finalize-commit` | `crav1-finalize-commit/branches/message-only/BRANCH.md` · 1.89.0 | none yet | not yet | |
| The style question is asked at most once per run | `crav1-finalize-commit` | `crav1-finalize-commit/SKILL.md` · 1.90.5 | none yet | not yet | |
| Output two paste blocks, Summary and Description, GitKraken-copyable on every turn | `crav1-finalize-commit` | `crav1-finalize-commit/branches/message-only/BRANCH.md` | none yet | not yet | |
| Warn when `agent-tools/`, `artifacts/`, `bin/`, `obj/` or other build output is in the file set | `crav1-finalize-commit` | `crav1-finalize-commit/branches/message-only/BRANCH.md` | none yet | not yet | |
| Card `Commit this message?` with `commit` first, then `copy`, `change`, `stop`; no extra options | `crav1-finalize-commit` | `crav1-finalize-commit/SKILL.md` | none yet | not yet | |
| Without a questions tool: numbered lists and `Reply with choice words in one line` | `crav1-finalize-commit` | `crav1-finalize-commit/SKILL.md` | none yet | not yet | |
| `change`: redraft on rewrite, or edit the named field; show new blocks and the same choices; no commit that turn | `crav1-finalize-commit` | `crav1-finalize-commit/references/change.md` | none yet | not yet | |
| `copy` never runs `git commit`; `stop` aborts but the blocks stay copyable | `crav1-finalize-commit` | `crav1-finalize-commit/SKILL.md` | none yet | not yet | |

### C106: Commit and push safely, then name the next step

Commit staged files, guard base branches, push only on `commit-push`, check task state, and end with the right next step.

1.x skills: `crav1-finalize-commit`. Status: `partial`. 17 functions.

| Function | 1.x skill | 1.x source | 2.0 home | Status | Note |
| --- | --- | --- | --- | --- | --- |
| Choice word `new-branch` answers the base-branch prompt by creating `feat/<slug>` from the into branch | `crav1-finalize-commit` | `crav1-finalize-commit/references/base-branch.md` · 1.99.0 | none yet | not yet | |
| Commit staged files; an empty index asks whether to `git add` the intended set, never build output | `crav1-finalize-commit` | `crav1-finalize-commit/references/commit.md` | `v2/crav1_2/ship_git.py` | not yet | partial: `ship commit` stages and commits only the named files and leaves other staged and unstaged changes as they are (test_ship_git.py::Inside::test_commit_stages_only_the_named_files); there is no staged-files mode and no empty-index question |
| Commit with Summary as subject and Description as body; add no trailer; compare `git log -1` with the draft; show hash and status | `crav1-finalize-commit` | `crav1-finalize-commit/references/commit.md` | `v2/crav1_2/ship_git.py` | not yet | partial: `ship commit` commits the message as given, adds no trailer and shows the hash (test_ship_git.py::Inside::test_trailers_are_stripped_and_a_person_stays); no compare with `git log -1` |
| A failed commit shows the error, keeps the blocks, offers the choices again, and has no Run next | `crav1-finalize-commit` | `crav1-finalize-commit/references/commit.md` | none yet | not yet | |
| No amend for wording tweaks; amend only to restore the drafted message | `crav1-finalize-commit` | `crav1-finalize-commit/references/commit.md` | `v2/crav1_2/ship_git.py` | ported (test_ship_git.py::Pieces::test_git_refuses_force_and_rewrites) | stricter than 1.x: `--amend` never runs, not even to restore a message |
| Base-branch guard: code staged on a base turns the prompt into `Commit on a work branch?`; nothing is committed on the base | `crav1-finalize-commit` | `crav1-finalize-commit/references/base-branch.md` · 1.99.0 | `v2/crav1_2/ship_git.py` | ported (test_ship_git.py::Inside::test_refusals) | the engine refuses the commit on a base branch, records nothing and names `ship branch <slug>`; the question is the skill's wording |
| Base-branch card options: create `feat/<slug>` from into, use an existing branch, typed branch name, `stop`; `release/<x>` gives `fix/<slug>` | `crav1-finalize-commit` | `crav1-finalize-commit/references/base-branch.md` · 1.99.0 | none yet | not yet | |
| Changes move over with `git switch -c` from the into branch; otherwise only when git keeps them; never stash | `crav1-finalize-commit` | `crav1-finalize-commit/references/base-branch.md` · 1.99.0 | none yet | not yet | |
| Push only on `commit-push`, with `-u` when there is no upstream; a rejected push shows the error and `git pull --no-rebase` advice | `crav1-finalize-commit` | `crav1-finalize-commit/references/commit.md` · 1.199.0 | `v2/crav1_2/ship_git.py` | ported (test_ship_git.py::Inside::test_push_sets_the_upstream_and_catches_up_a_remote_ahead) | 2.0.0-alpha.28: the push is `commit and-push`, run only with yes; the upstream is set on the first push; a remote that is ahead is caught up by merging first instead of `git pull --no-rebase` |
| Kit-rewritten files that disagree with `verify.md` or `build-progress`: a typed `commit` still asks, `stop` recommended | `crav1-finalize-commit` | `crav1-finalize-commit/references/choice-words.md` · 1.173.0 | none yet | not yet | |
| `task_state.py commit-check` lists `tick_pending`: a task merged on the host but not ticked recommends `commit` and adds a run-next entry | `crav1-finalize-commit` | `crav1-finalize-commit/references/choice-words.md` · 1.180.0 | none yet | not yet | |
| Ending Run next on a base branch or in the specs repo: `The commit is only local.` and `git push` | `crav1-finalize-commit` | `crav1-finalize-commit/references/commit.md` · 1.171.0 | none yet | not yet | |
| Ending Run next resumes an unfinished spec walk first, then an unfinished build walk on this branch | `crav1-finalize-commit` | `crav1-finalize-commit/references/commit.md` · 1.157.0 | none yet | not yet | |
| Ending Run next on a feature branch: `/crav1-open-pr`, or `/crav1-open-pr pr<n>` when a pull request is open | `crav1-finalize-commit` | `crav1-finalize-commit/references/commit.md` · 1.171.0 | none yet | not yet | |
| `ending.py` builds the ending; a design branch owning the change gets a stay card, never a switch to default | `crav1-finalize-commit` | `crav1-finalize-commit/scripts/ending.py` · 1.200.0 | none yet | not yet | |
| Writes only the persist rules, the trailer hook and its saved answer, never product files | `crav1-finalize-commit` | `crav1-finalize-commit/SKILL.md` | none yet | not yet | |
| `ending.py --pushed` says the branch is in step with origin and has no push entry | `crav1-finalize-commit` | `crav1-finalize-commit/scripts/ending.py` · 1.218.0 | none yet | not yet | |

### C107: Mention the work item in a commit message

Find the work item for the slice and append `#<id>` or `AB#<id>` by remote, or offer to record one.

1.x skills: `crav1-finalize-commit`. Status: `partial`. 11 functions.

| Function | 1.x skill | 1.x source | 2.0 home | Status | Note |
| --- | --- | --- | --- | --- | --- |
| Work-item mention resolved from `docs/specs/<slug>/work-item.md` and appended as the last Description line after a blank line | `crav1-finalize-commit` | `crav1-finalize-commit/branches/message-only/references/work-item-mention.md` | `v2/crav1_2/ship_git.py` | not yet | partial: `ship commit ... item <id>` adds the mention as the last line (test_ship_git.py::Inside::test_trailers_are_stripped_and_a_person_stays), after a blank line only when the message is one line; reading the id from `work-item.md` is skill text with no test |
| Slug comes from `feat/<slug>` or `spec/<slug>`, else the one spec folder in the commit; otherwise no mention | `crav1-finalize-commit` | `crav1-finalize-commit/branches/message-only/references/work-item-mention.md` | none yet | not yet | |
| Numeric id gets `#<id>` on Azure Repos remotes and `AB#<id>` on GitHub; mixed or no remote gives no mention; a full token overrides | `crav1-finalize-commit` | `crav1-finalize-commit/branches/message-only/references/work-item-mention.md` | `v2/crav1_2/ship_git.py` | ported (test_ship_git.py::Pieces::test_mention_follows_the_remote) | a remote that is neither GitHub nor Azure DevOps refuses and asks for the full token, instead of leaving the mention out |
| Several Feature lines and no matching slice: `work_item_pick.py` asks one card, up to 4 options plus a typed Other and `No mention` | `crav1-finalize-commit` | `crav1-finalize-commit/scripts/work_item_pick.py` · 1.193.0 | none yet | not yet | also asked under `commit-now` |
| Task lines in `work-item.md` add a task mention only when exactly one task is clearly implemented; unclear asks `Feature only` | `crav1-finalize-commit` | `crav1-finalize-commit/branches/message-only/references/work-item-mention.md` | none yet | not yet | |
| Work-item lines honour the `(ADO: org/project)` home of the code repo | `crav1-finalize-commit` | `crav1-finalize-commit/branches/message-only/references/work-item-mention.md` | none yet | not yet | |
| No-mention hints after the blocks: optional-file hint on Azure Repos, no usable line, mixed remotes; a missing file never blocks | `crav1-finalize-commit` | `crav1-finalize-commit/branches/message-only/references/work-item-mention.md` | none yet | not yet | |
| Work-item offer for new spec folders on Azure Repos: one optional card, an id typed writes `work-item.md`, skip writes nothing | `crav1-finalize-commit` | `crav1-finalize-commit/branches/message-only/references/work-item-offer.md` | none yet | not yet | read by the three spec-start skills, not by finalize-commit itself |
| The work item mention follows Task, then Feature, then Spec: the Feature on every commit plus the task's own item; it asks only when ambiguous and remembers the answer (`Work item answer:` in the progress file) | `crav1-finalize-commit` | `crav1-finalize-commit/branches/message-only/references/work-item-mention.md` · 1.218.0 | none yet | not yet | |
| `work_item_pick.py --remember` with `--task` saves the pick and uses it in the same call | `crav1-finalize-commit` | `crav1-finalize-commit/scripts/work_item_pick.py` · 1.220.0 | none yet | not yet | |
| Commits in the specs repo mention the work item in the style `work-item.md` and the specs repo use (for example `AB#52`), never a guessed `#52`; a bare id with no clear host gets no mention | `crav1-finalize-commit` | `crav1-finalize-commit/references/commit.md` · 1.221.0 | none yet | not yet | |

### C108: Strip tool attribution trailers from commits

Strip known tool trailers once, offer a commit-msg hook per repo, and list each tool's off switch.

1.x skills: `crav1-finalize-commit`. Status: `partial`. 9 functions.

| Function | 1.x skill | 1.x source | 2.0 home | Status | Note |
| --- | --- | --- | --- | --- | --- |
| Added lines: strip tool trailers once by amend when HEAD is ours and unpushed, without `--no-verify`; a hook failure stops | `crav1-finalize-commit` | `crav1-finalize-commit/references/added-lines.md` · 1.82.0 | `v2/crav1_2/ship_git.py` | not yet | partial: `ship commit` strips tool lines from the message before it commits, so there is no amend (test_ship_git.py::Inside::test_trailers_are_stripped_and_a_person_stays); lines a hook adds after that are not caught |
| Known tool trailer list (Cursor, Claude Code, Copilot, Aider, Codex, Gemini and others) stripped; `Signed-off-by` and real co-authors stay | `crav1-finalize-commit` | `crav1-finalize-commit/references/tool-trailers.md` · 1.94.0 | `v2/crav1_2/ship_git.py` | ported (test_ship_git.py::Inside::test_trailers_are_stripped_and_a_person_stays) | the test strips Cursor and Claude Code lines and keeps a person's `Co-authored-by`; `Signed-off-by` stays (test_ship_git.py::Pieces::test_clean_message); the list in `ship_git.py` also names Copilot, Aider, Codex, Gemini and others |
| Lines that come back after one strip stop the run and name the tool; HEAD already pushed is never amended | `crav1-finalize-commit` | `crav1-finalize-commit/references/added-lines.md` | none yet | not yet | |
| Per-tool attribution off switches are listed after a strip | `crav1-finalize-commit` | `crav1-finalize-commit/references/added-lines.md` | none yet | not yet | |
| Trailer-hook card `strip-trailers` or `keep-trailers`, asked once per repo in the same prompt | `crav1-finalize-commit` | `crav1-finalize-commit/references/trailer-hook.md` · 1.90.0 | none yet | not yet | |
| `strip-trailers` installs `.githooks/commit-msg`, runs `git config core.hooksPath .githooks`, saves `Answer: yes`, commits both by path | `crav1-finalize-commit` | `crav1-finalize-commit/references/trailer-hook.md` · 1.90.6 | none yet | not yet | |
| `keep-trailers` saves `Answer: no` and installs nothing | `crav1-finalize-commit` | `crav1-finalize-commit/references/trailer-hook.md` · 1.90.0 | none yet | not yet | |
| Teammate card `turn-on-hook` or `skip-hook` when the hook file exists but `core.hooksPath` is not set; never set silently | `crav1-finalize-commit` | `crav1-finalize-commit/references/trailer-hook.md` · 1.182.0 | none yet | not yet | |
| Hook script `commit-msg.sh` strips the known trailers from every commit | `crav1-finalize-commit` | `crav1-finalize-commit/branches/message-only/assets/commit-msg.sh` · 1.90.0 | none yet | not yet | |

### C109: Draft a pull request from the spec, tasks and verify report

Pick the base, check the tree, and draft a title and body with tasks, verified line, risks and work item.

1.x skills: `crav1-open-pr`. Status: `partial`. 19 functions.

| Function | 1.x skill | 1.x source | 2.0 home | Status | Note |
| --- | --- | --- | --- | --- | --- |
| Runs only when the user invoked it or clearly asked to open a PR; other skills may only name it | `crav1-open-pr` | `crav1-open-pr/SKILL.md` · 1.0.0 | none yet | not yet | `crav1-2-ship` opens pull requests; this rule has no test |
| Base from the head's `(into <branch>)` marker, then the repo's `Merges into` cell, then the default branch; the draft names the source | `crav1-open-pr` | `crav1-open-pr/references/base.md` · 1.64.0 | none yet | not yet | |
| `Merges into` also read from a sibling specs checkout; disagreeing rows ask | `crav1-open-pr` | `crav1-open-pr/references/base.md` · 1.64.0 | none yet | not yet | |
| Head split off another spec branch asks once whether it merges into that parent; a yes writes the `(into …)` and `(spec branch)` markers, uncommitted | `crav1-open-pr` | `crav1-open-pr/references/base.md` · 1.68.0 | none yet | not yet | |
| Default branch lookup: `origin/HEAD`, `gh repo view`, then the single local `main`, `master` or `develop`; else asks | `crav1-open-pr` | `crav1-open-pr/references/base.md` · 1.0.0 | none yet | not yet | |
| Pre-draft checks: not a git repo, detached HEAD, dirty tree (points to `/crav1-finalize-commit`), no commits ahead, no local head, head is the base | `crav1-open-pr` | `crav1-open-pr/references/checks.md` · 1.158.0 | `v2/crav1_2/ship_pr.py` | not yet | partial: `ship pr` refuses from a base branch and before the head is pushed (test_ship_pr.py::GitHubInside::test_pr_refusals); no dirty-tree or no-commits-ahead check |
| Ambiguous base or head makes that turn the question only: no title, body or push menu | `crav1-open-pr` | `crav1-open-pr/references/checks.md` · 1.0.0 | none yet | not yet | |
| No remote or several: asks which, or drafts and stops with no push claim | `crav1-open-pr` | `crav1-open-pr/SKILL.md` · 1.0.0 | none yet | not yet | |
| Title `<slug>: <summary>` from `spec.md` H1 or latest commit subject; slug from branch name, spec Branch lists, or the single changed spec folder | `crav1-open-pr` | `crav1-open-pr/references/draft.md` · 1.64.0 | none yet | not yet | |
| Format B body: summary, `### Tasks` one line per task with full name, `### Verified`, work-item mention; no links, no tables | `crav1-open-pr` | `crav1-open-pr/references/draft.md` · 1.176.0 | none yet | not yet | replaced the older format A sections of 1.98.0 |
| `### Risks / before merge` from `pr_common.py risks` (plan Risks, release gates, walk notes) | `crav1-open-pr` | `crav1-open-pr/references/draft.md` · 1.212.0 | none yet | not yet | |
| Verified line from `verify.md`, the tests in the diff, or `Not verified on this branch yet.` | `crav1-open-pr` | `crav1-open-pr/references/draft.md` · 1.176.0 | none yet | not yet | |
| Work-item mention last line (`#<id>` on Azure Repos, `AB#<id>` on GitHub), only when the home matches the repo; never `--work-items` | `crav1-open-pr` | `crav1-open-pr/references/draft.md` · 1.176.0 | none yet | not yet | |
| Missing rollback on an infra, pipeline or PROD change is said in chat only, not in the body | `crav1-open-pr` | `crav1-open-pr/references/draft.md` · 1.98.0 | none yet | not yet | |
| Draft shown first with base, head, remote, title, body; then a card with `push` first, `open`, `stop`; edits redraft and re-offer | `crav1-open-pr` | `crav1-open-pr/references/draft.md` · 1.0.0 | none yet | not yet | |
| `open` offered only when the remote already has the head at the local commit (`git ls-remote`) | `crav1-open-pr` | `crav1-open-pr/references/draft.md` · 1.198.0 | `v2/crav1_2/ship_pr.py` | ported (test_ship_pr.py::GitHubInside::test_pr_refusals) | `ship pr` compares the remote head from `git ls-remote` with the local commit and refuses with "not pushed" |
| Opened by the build walk: its yes already chose `push`, so no card here | `crav1-open-pr` | `crav1-open-pr/references/draft.md` · 1.198.0 | none yet | not yet | |
| The pull request body lists only the risks that name a task on its branch, plus the walk's before-merge notes; the other risks are one line with a count, said in the chat | `crav1-open-pr` | `crav1-docs/reference/pr-common.md` · 1.218.0 | none yet | not yet | refined in 1.219.0 |
| `pr_common.py fit` never treats a Risks line as a task line | `crav1-open-pr` | `crav1-open-pr/scripts/pr_common.py` · 1.219.0 | none yet | not yet | |

### C110: Push and open the pull request, or update the existing one

Push after a yes, open the pull request on GitHub or Azure DevOps, or update or comment on an existing one, never force-push.

1.x skills: `crav1-open-pr`. Status: `partial`. 22 functions.

| Function | 1.x skill | 1.x source | 2.0 home | Status | Note |
| --- | --- | --- | --- | --- | --- |
| `git push -u <remote> <head>` only after the yes; never a force option or `+` refspec | `crav1-open-pr` | `crav1-open-pr/SKILL.md` · 1.0.0 | `v2/crav1_2/ship_git.py` | ported (test_ship_git.py::Inside::test_push_sets_the_upstream_and_catches_up_a_remote_ahead) | `commit and-push` without yes pushes nothing (test_ship_git.py::Inside::test_previews_write_nothing); force never runs (test_ship_git.py::Pieces::test_git_refuses_force_and_rewrites) |
| A rejected push says `git pull --no-rebase`, resolve, push again; never rebase or force-push | `crav1-open-pr` | `crav1-open-pr/SKILL.md` · 1.66.0 | `v2/crav1_2/ship_git.py` | ported (test_auto_catch_up.py::Inside::test_push_with_remote_ahead_catches_up_and_pushes) | 2.0.0-alpha.28: the push merges first (no `git pull --no-rebase` needed), then goes through; a real conflict stops with the files listed (test_auto_catch_up.py::Inside::test_real_conflict_in_src_stops_with_file_listed) |
| Version-only `walk-progress.md` conflict uses `resolve-stamps`; pristine kit copies follow `pull.md` | `crav1-open-pr` | `crav1-open-pr/SKILL.md` · 1.208.0 | none yet | not yet | |
| Open-only path checks the remote branch exists and has every local commit, else refuses to open | `crav1-open-pr` | `crav1-open-pr/references/open-only.md` · 1.86.3 | `v2/crav1_2/ship_pr.py` | ported (test_ship_pr.py::GitHubInside::test_pr_refusals) | `ship pr` refuses until the remote branch is at the local commit |
| Host order: `gh`, then `az`, then printed commands and GitKraken GUI paste; never claims a PR without a returned URL | `crav1-open-pr` | `crav1-open-pr/references/host.md` · 1.86.3 | `v2/crav1_2/host_write.py` | not yet | partial: the host comes from the git remote, and a not-signed-in host writes nothing (test_host_write.py::OpenOrUpdate::test_not_signed_in_is_a_plain_result); no printed-command fallback |
| GitHub create: lists open PRs for head and base first, then one `gh pr create`; no draft, reviewer, label or assignee unless asked | `crav1-open-pr` | `crav1-open-pr/references/github.md` · 1.158.0 | `v2/crav1_2/host_write.py` | ported (test_host_write.py::OpenOrUpdate::test_github_opens_when_none_then_updates) | lists by head branch only; `--draft` only when asked (test_host_write.py::OpenOrUpdate::test_github_draft) |
| Azure DevOps create: URL-shape parsing, `az repos pr list` first, then one `az repos pr create` with `--detect false` | `crav1-open-pr` | `crav1-open-pr/references/azure-devops.md` · 1.0.0 | `v2/crav1_2/host_write.py` | ported (test_host_write.py::OpenOrUpdate::test_azure_opens_then_updates) | organization, project and repo come from the remote through `host_read`; every Azure call carries `--detect false` |
| Azure DevOps 4,000-character guard: `pr_common.py fit` shortens task lines and adds `Task lines were shortened to fit.` | `crav1-open-pr` | `crav1-open-pr/references/azure-devops.md` · 1.176.0 | none yet | not yet | |
| Windows: multi-line description via a UTF-8 no-BOM temp file and `--description "@<file>"`, deleted after; quoted `--query` | `crav1-open-pr` | `crav1-open-pr/references/azure-devops.md` · 1.0.0 | none yet | not yet | |
| Fallback with no host create: filled `git push` and create commands, Azure DevOps create-PR page URL, GitKraken GUI paste only, never `gk ai pr create` | `crav1-open-pr` | `crav1-open-pr/references/fallback.md` · 1.0.0 | none yet | not yet | |
| Existing PR for head and base: no second PR; shows PR number, author, URL and the commits added since the description | `crav1-open-pr` | `crav1-open-pr/references/existing-pr.md` · 1.114.0 | `v2/crav1_2/ship_pr.py` | not yet | partial: a second `ship pr` updates the open PR and opens no other (test_ship_pr.py::GitHubInside::test_pr_opens_then_a_second_run_updates); no author or new commits shown |
| Existing PR choices `update`, `comment`, `push-only`, `stop`, ordered by whether the PR is yours | `crav1-open-pr` | `crav1-open-pr/references/existing-pr.md` · 1.114.0 | none yet | not yet | |
| Someone else's up-to-date PR: stops after one host read and names `/crav1-pr-status pr<n>` | `crav1-open-pr` | `crav1-open-pr/references/existing-pr.md` · 1.199.0 | none yet | not yet | |
| Update description: rewrites to format B, keeps human edits, shows the full text and a `Changed:` list | `crav1-open-pr` | `crav1-open-pr/references/existing-pr.md` · 1.114.0 | none yet | not yet | |
| Add as comment: one opening line, link-first bullets at the new head, tool-neutral wording | `crav1-open-pr` | `crav1-open-pr/references/existing-pr.md` · 1.114.0 | none yet | not yet | |
| Post card `Post this comment on PR <n>?` with `Post it (Recommended)`; typed changes redraft; a yes before a redraft does not count | `crav1-open-pr` | `crav1-open-pr/references/existing-pr.md` · 1.164.0 | none yet | not yet | |
| Posts the description with `gh pr edit` or `az repos pr update`, the comment with `gh pr comment` or an Azure DevOps thread; never edits title, reviewers or state | `crav1-open-pr` | `crav1-open-pr/references/existing-pr.md` · 1.114.0 | `v2/crav1_2/host_write.py` | not yet | partial: the update runs `gh pr edit` or `az repos pr update` without `--status` (test_host_write.py::OpenOrUpdate::test_azure_opens_then_updates), but it writes the title as well; no comment |
| One-thread reply card on an existing PR review comment: `Post your reply in thread <n> and set it to resolved?` | `crav1-open-pr` | `crav1-open-pr/references/existing-pr.md` · 1.200.0 | none yet | not yet | uses `gh_threads.py reply` |
| After the URL: prints it with base and head, adds ` (PR <n>)` to the head's Match `Branch:` line, uncommitted | `crav1-open-pr` | `crav1-open-pr/references/after.md` · 1.75.0 | none yet | not yet | |
| Run next: a Catch up first `git push` block when the specs repo is ahead, then `Review PR <n>:` with `/crav1-review-pr <repo> <n>`; `Uncommitted:` line | `crav1-open-pr` | `crav1-open-pr/references/after.md` · 1.171.0 | none yet | not yet | no `Next:` line; the build walk prints its own ending |
| Writes no PR note or PR record; never merges, never deletes the branch | `crav1-open-pr` | `crav1-open-pr/references/after.md` · 1.176.0 | none yet | not yet | |
| Hard rules: no commit, stash, checkout or new branch; no repo settings; no reviewers or auto-complete; not run from the build worker | `crav1-open-pr` | `crav1-open-pr/SKILL.md` · 1.0.0 | none yet | not yet | |

### C111: Read a pull request's threads and report where it stands

Classify every point in every thread as done, agreed, declined, open or waiting, print the verdict and Ready line, and draft replies and status changes.

1.x skills: `crav1-pr-status`. Status: `partial`. 44 functions.

| Function | 1.x skill | 1.x source | 2.0 home | Status | Note |
| --- | --- | --- | --- | --- | --- |
| Runs when this turn names a PR; with none named and one open PR on the current branch, uses it and says so; else asks | `crav1-pr-status` | `crav1-pr-status/SKILL.md` · 1.97.0 | `v2/crav1_2/review.py` | not yet | partial: with no pull request named, `review threads` refuses and asks; the current branch's pull request is never used |
| PR reference words `pr<n>`, `pr <n>`, `#<n>`, `pr <repo> <n>`, URL; bare number resolved from kit records first | `crav1-pr-status` | `crav1-pr-status/SKILL.md` · 1.177.0 | `v2/crav1_2/review.py` (`review`) | ported (test_review.py::GitHubInside::test_every_reference_form) | partial: `123`, `pr82`, `PR 82`, `#82`, URL and `<repo> <n>`; a bare number is the host's number, not resolved from kit records |
| `as-reviewer` and `as-author` override the mode | `crav1-pr-status` | `crav1-pr-status/references/modes.md` · 1.97.0 | `v2/crav1_2/review_threads.py` (`review threads`) | ported (test_review_threads.py::GitHubInside::test_threads_statuses_mode_and_ready_line) | |
| Mode picked from signed-in user vs PR author (GitHub login, Azure DevOps unique name, PAT fallback); guessed without asking when unreadable | `crav1-pr-status` | `crav1-pr-status/references/modes.md` · 1.97.0 | `v2/crav1_2/review_threads.py` (`review threads`) | not yet | partial: guessed from whether the head branch is checked out here, and said; no signed-in user compare |
| Mode changes who is "you", what is listed first, what is drafted, which status changes are offered, and the readiness rule | `crav1-pr-status` | `crav1-pr-status/references/modes.md` · 1.97.0 | `v2/crav1_2/review_threads.py` (`review threads`) | not yet | partial: the mode sets "waiting on you" and the reply drafts; no status changes are offered and the Ready rule is the same |
| `since-last` prints only what changed since your last run; with no Read line prints everything and says so | `crav1-pr-status` | `crav1-pr-status/references/since-last.md` · 1.97.0 | `v2/crav1_2/review_threads.py` (`review threads`) | ported (test_review_threads.py::GitHubInside::test_since_last_with_no_record) | partial: since the last recorded review (`review.posted`), not the last run |
| `since-last` lists new pushes, new or edited comments, new threads, changed statuses, Order and Ready changes; nothing new prints `Nothing new since your last run` and `Run next: nothing needed now.` | `crav1-pr-status` | `crav1-pr-status/references/since-last.md` · 1.193.0 | `v2/crav1_2/review_threads.py` (`review threads`) | not yet | partial: lists the commits since and the threads on files they touched, or "Nothing new since your last review"; no comment, status, Order or Ready changes |
| `no-code` reads threads only; no diff or commit check; agreed points say `code not checked` | `crav1-pr-status` | `crav1-pr-status/SKILL.md` · 1.97.0 | none yet | not yet | |
| Reads every thread with every comment, pushes with their commits and changed files, and the signed-in user; skips system and bot threads | `crav1-pr-status` | `crav1-pr-status/SKILL.md` · 1.97.0 | `v2/crav1_2/host_read.py` | not yet | partial: `pr-threads` lists every review thread with id, author, file, line, first line and resolved state, and skips Azure DevOps system comments (test_host_read.py::Recorded::test_github_threads, ::Recorded::test_azure_threads_skip_system_comments); only the first line of each thread, with no later comments, pushes, commits or signed-in user |
| Splits a thread into several points when one comment asks or answers several things; matches an existing Point by thread id, then anchor and words | `crav1-pr-status` | `crav1-pr-status/references/classify.md` · 1.97.0 | none yet | not yet | |
| Six point statuses: `done <sha>`, `agreed`, `declined`, `open`, `waiting on <name>`, `needs <name>` | `crav1-pr-status` | `crav1-pr-status/references/classify.md` · 1.97.0 | `v2/crav1_2/review_threads.py` (`review threads`) | ported (test_review_threads.py::Statuses::test_each_status) | partial: one status per thread, not per point |
| Last relevant reply decides the status unless a later push settles it; unclear text stays `open` with the words quoted | `crav1-pr-status` | `crav1-pr-status/references/classify.md` · 1.97.0 | `v2/crav1_2/review_threads.py` (`review threads`) | not yet | partial: only the first comment and the host's resolved state are read; a later push settles `done` |
| Never guess `done`: needs a commit after the request that changed the anchored lines; moved lines followed by text | `crav1-pr-status` | `crav1-pr-status/references/classify.md` · 1.97.0 | `v2/crav1_2/review_threads.py` (`review threads`) | ported (test_review_threads.py::GitHubInside::test_the_done_rule_with_and_without_an_anchor) | partial: the request point is the last recorded review's head; `git log -L` on the anchor, no anchor is never `done` |
| Changed but not clearly as asked stays `agreed` with `changed in <sha>, check it` | `crav1-pr-status` | `crav1-pr-status/references/classify.md` · 1.97.0 | `v2/crav1_2/review_threads.py` (`review threads`) | not yet | partial: a resolved thread with no anchor is `agreed` with `changed, check it`, with no sha |
| A point asking for a host setting is `done host` when the host-setup check shows it live; never runs `apply` | `crav1-pr-status` | `crav1-pr-status/references/classify.md` · 1.115.0 | none yet | not yet | |
| An answered and accepted question is `answered`, said as `answered; no code change`, set with `ado_threads.py set-point` | `crav1-pr-status` | `crav1-pr-status/references/classify.md` · 1.199.0 | none yet | not yet | |
| Flags: `resolved, code unchanged`, `done, thread still active`, `outdated` anchor | `crav1-pr-status` | `crav1-pr-status/references/classify.md` · 1.97.0 | `v2/crav1_2/review_threads.py` (`review threads`) | ported (test_review_threads.py::Statuses::test_each_status) | partial: no `outdated` flag |
| Reads the PR description: format B task lines are the tasks carried; format A Merge order, Questions and Not in this PR sections still read | `crav1-pr-status` | `crav1-pr-status/references/classify.md` · 1.176.0 | none yet | not yet | |
| `Order` lines come from the ready check merge list and `build-progress/`, else `Order: not known from the kit's records.` | `crav1-pr-status` | `crav1-pr-status/references/classify.md` · 1.176.0 | none yet | not yet | |
| Open spec questions holding a task this PR carries become points tagged `asked; from spec <date>` | `crav1-pr-status` | `crav1-pr-status/references/classify.md` · 1.176.0 | none yet | not yet | |
| Spec and decision candidates tagged `to spec` or `to decision`; chosen by `pr_common.py candidates` | `crav1-pr-status` | `crav1-pr-status/references/classify.md` · 1.193.0 | none yet | not yet | |
| Candidates are only named: `/crav1-add-to-spec pr<n> candidates`, never run or asked | `crav1-pr-status` | `crav1-pr-status/references/offers.md` · 1.100.0 | none yet | not yet | |
| Follow-up detection ("later", "separate PR", accepted limit) and drafts for `/crav1-ado-sync`, never a work item | `crav1-pr-status` | `crav1-pr-status/references/offers.md` · 1.97.0 | none yet | not yet | |
| Output order: heading, Verdict line, waiting on you, other points by status, flags, candidates, follow-ups, order, drafted replies, run ending, Ready, record line; local files named as a code span with the repo first, never a link or absolute path | `crav1-pr-status` | `crav1-pr-status/references/output.md` · 1.97.0 | none yet | not yet | |
| Verdict line with counts in a fixed order, points waiting on you first, and a ready or not-ready tail | `crav1-pr-status` | `crav1-pr-status/references/output.md` · 1.97.0 | `v2/crav1_2/review_threads.py` (`review threads`) | not yet | partial: a `Verdict:` line with counts by status and "Waiting on you" first; no test pins the counts line |
| `Ready: yes \| no \| merged` with the reasons (open points, agreed not done, resolved flag, unmerged earlier PR, draft, conflicts, failing check) | `crav1-pr-status` | `crav1-pr-status/references/output.md` · 1.97.0 | `v2/crav1_2/review_threads.py` (`review threads`) | ported (test_review_threads.py::GitHubInside::test_threads_statuses_mode_and_ready_line) | partial: open threads, agreed not done, draft, conflicts, failing check; no resolved-flag or earlier-PR reason |
| Drafted replies in first person, one per thread waiting on you, each with its thread link; messages to others are never sent | `crav1-pr-status` | `crav1-pr-status/references/output.md` · 1.97.0 | `v2/crav1_2/review_threads.py` (`review threads`) | ported (test_review_threads.py::GitHubInside::test_threads_statuses_mode_and_ready_line) | partial: each draft names its thread id, not a link; nothing is posted |
| Run ending: `Run next:` label above the command, `Waiting:` lines with no command, `Uncommitted:` line with `/crav1-finalize-commit commit-push`; check-again label with `/crav1-pr-status pr<n> since-last` alone in a code span | `crav1-pr-status` | `crav1-pr-status/references/output.md` · 1.177.0 | none yet | not yet | never a `Next:` line |
| First Run next names `/crav1-review-pr fix` when threads wait on the author, from `fix_review.py suggest` | `crav1-pr-status` | `crav1-pr-status/references/output.md` · 1.216.0 | `v2/crav1_2/review_threads.py` (`review threads`) | not yet | partial: in `as-author` mode Run next names `fix-plan`, by mode rather than by the threads |
| One closing prompt per run, asked before the ending; signed out asks the sign-in question; headless lists offers as text | `crav1-pr-status` | `crav1-pr-status/references/offers.md` · 1.199.0 | none yet | not yet | |
| Thread status cards: `Set thread <n> back to active?` and `Set thread <n> to fixed?`, one thread per yes | `crav1-pr-status` | `crav1-pr-status/references/offers.md` · 1.97.0 | none yet | not yet | |
| Reply and status in one card: `Post your reply in thread <n> and set it to fixed?` with Post and set fixed, Post only, Leave it | `crav1-pr-status` | `crav1-pr-status/references/offers.md` · 1.199.0 | none yet | not yet | |
| GitHub reply card resolves the thread (`gh_threads.py reply --resolve`) | `crav1-pr-status` | `crav1-pr-status/references/offers.md` · 1.200.0 | none yet | not yet | |
| Follow-up card: `Mark these points as follow-ups for /crav1-ado-sync?`; on yes tags `follow-up` and prints the draft item | `crav1-pr-status` | `crav1-pr-status/references/offers.md` · 1.97.0 | none yet | not yet | |
| Writes the PR record: Points, `Order`, your `Read` line, `Ready`, `State`; no yes needed; never deletes a Point | `crav1-pr-status` | `crav1-pr-status/SKILL.md` · 1.97.0 | none yet | not yet | |
| Drafted replies saved under `## Replies as drafted, <date> (not posted)`, marked `thread <id> posted <date>` after posting | `crav1-pr-status` | `crav1-pr-status/references/output.md` · 1.199.0 | none yet | not yet | |
| Writes the PR note if none exists; old follow-ups note read as `migrated`; runs the notes index generator; no commit | `crav1-pr-status` | `crav1-pr-status/SKILL.md` · 1.97.0 | none yet | not yet | |
| Errors: PR or repo mismatch stops naming both; unreadable host shows the record only, marked `from the record of <date>` | `crav1-pr-status` | `crav1-pr-status/references/output.md` · 1.97.0 | `v2/crav1_2/review_threads.py` (`review threads`), `v2/crav1_2/review.py` | ported (test_review_threads.py::GitHubInside::test_an_unreadable_host_shows_the_recorded_state) | the mismatch refusal: test_review.py::GitHubInside::test_refusals |
| Hard rules: never posts, votes, approves or resolves without that thread's yes; no code edits; no rebase advice | `crav1-pr-status` | `crav1-pr-status/SKILL.md` · 1.97.0 | `v2/skills/crav1-2-review-pr/` | ported (test_review_skill.py::SkillText::test_nothing_is_posted_without_a_yes) | partial: nothing is posted without a yes and no code is edited; threads are never resolved; no rebase line |
| A review thread with no Point yet is offered on one card, **Add these N review threads to the PR record?**, in pr-status and merge-pr | `crav1-pr-status` | `crav1-pr-status/references/offers.md` · 1.219.0 | none yet | not yet | |
| Points marked `to spec` get **Add these N points to the spec?**; on yes the kit writes them and tags each Point `in spec <slug> <date>` | `crav1-pr-status` | `crav1-pr-status/references/offers.md` · 1.219.0 | none yet | not yet | |
| Pull request status replies show the exact text before a post | `crav1-pr-status` | `crav1-pr-status/references/offers.md` · 1.220.0 | none yet | not yet | |
| A follow-up whose fix changes code is also tagged `to spec` on the same yes; the ending names `/crav1-add-to-spec pr<n> candidates` first and `/crav1-ado-sync` second | `crav1-pr-status` | `crav1-pr-status/references/classify.md` · 1.220.0 | none yet | not yet | |
| A reply drafted for other people drops task ids, verify rows, ticks, specs commits and other kit bookkeeping, and keeps what was checked, run results, what changed and links; the check runs before the card | `crav1-pr-status` | `crav1-pr-status/scripts/plain_reply.py` · 1.221.0 | none yet | not yet | `kit-lint` checks the kit's own reply drafts |

### C112: Pick and read a pull request to review

Resolve the pull request, read it read-only from GitHub or Azure DevOps, find its spec repo, and handle branches, other repos and work outside the kit.

1.x skills: `crav1-review-pr`. Status: `partial`. 29 functions.

| Function | 1.x skill | 1.x source | 2.0 home | Status | Note |
| --- | --- | --- | --- | --- | --- |
| Runs only when this turn names an open PR; otherwise asks which one, never picks the newest; a branch name alone is not a PR | `crav1-review-pr` | `crav1-review-pr/SKILL.md` · 1.6.0 | `v2/crav1_2/review.py` (`review pick`) | ported (test_review.py::GitHubInside::test_refusals) | |
| Accepts `123`, `pr82`, `PR 82`, a URL, or `<repo> <n>` as the PR reference, GitHub or Azure DevOps URL forms | `crav1-review-pr` | `crav1-review-pr/references/which-pr.md` · 1.65.0 | `v2/crav1_2/review.py` (`review pick`) | ported (test_review.py::GitHubInside::test_every_reference_form) | also `#82` |
| A URL or `<repo> <n>` must match this remote, a workspace folder, or a `repos.md` row, else stops | `crav1-review-pr` | `crav1-review-pr/references/which-pr.md` · 1.65.0 | `v2/crav1_2/review.py` (`review pick`) | ported (test_review.py::GitHubInside::test_refusals) | partial: this remote or a `sot/repos.json` entry; no workspace folder |
| A bare number resolves from kit records first (`pr_common.py resolve`), `ask` lists candidates | `crav1-review-pr` | `crav1-review-pr/references/which-pr.md` · 1.177.0 | none yet | not yet | |
| With no record and no code checkout, a bare number checks the code repos in `repos.md` read-only | `crav1-review-pr` | `crav1-review-pr/references/which-pr.md` · 1.197.0 | none yet | not yet | |
| Unknown PR or host ends with Run next naming `/crav1-review-pr <pull request URL>`, never a CLI install hint | `crav1-review-pr` | `crav1-review-pr/references/which-pr.md` · 1.197.0 | none yet | not yet | |
| `branch` word reviews a branch with no PR: local diff from its base, verdict in chat only; `branch <repo> <name>` or bare `branch` selects it | `crav1-review-pr` | `crav1-review-pr/references/branch.md` · 1.80.0 | none yet | not yet | |
| Branch base lookup: Match `Branch:` marker, then `Merges into`, then default; shows a `Base:` line; asks or stops headless if none | `crav1-review-pr` | `crav1-review-pr/references/branch.md` · 1.80.0 | none yet | not yet | |
| Branch review skips body, checks, comment record and posting, and says `Skipped: body, checks, comment, no pull request.` | `crav1-review-pr` | `crav1-review-pr/references/branch.md` · 1.80.0 | none yet | not yet | |
| Plain `/crav1-review-pr <pr>` is a re-review when the PR note already holds an earlier review | `crav1-review-pr` | `crav1-review-pr/references/re-review.md` · 1.214.0 | `v2/crav1_2/review_post.py` (`review pick`), `v2/skills/crav1-2-review-pr/` | ported (test_review_post.py::GitHubInside::test_the_rereview_plan) | partial: from your last recorded `review.posted` in the log, not a PR note |
| `full` word forces a fresh full review even with a recorded SHA | `crav1-review-pr` | `crav1-review-pr/references/choice-words.md` · 1.214.0 | `v2/crav1_2/review_post.py` (`review pick`) | ported (test_review_post.py::GitHubInside::test_the_rereview_plan) | |
| `fix` and `fix <pr>` work threads waiting on the author; no number uses the one open PR on the current branch | `crav1-review-pr` | `crav1-review-pr/references/fix.md` · 1.216.0 | `v2/crav1_2/review_threads.py` (`review fix-plan`), `v2/skills/crav1-2-review-pr/` | ported (test_review_threads.py::GitHubInside::test_fix_plan_is_read_only_and_asks) | partial: no number asks which pull request; the current branch's is never used |
| `fetch-pr-branches`, `use-disk`, `stop-pr-review` answer the older-branches question; headless without a word stops | `crav1-review-pr` | `crav1-review-pr/references/azure-devops.md` · 1.80.2 | `v2/crav1_2/review.py` (`review read`) | not yet | partial: a missing or older ref names the fetch and the skill stops until the user fetches; no choice words |
| `comment-posted` runs only the record step, no review | `crav1-review-pr` | `crav1-review-pr/references/choice-words.md` · 1.67.0 | `v2/crav1_2/review_post.py` (`review posted`) | ported (test_review_post.py::GitHubInside::test_review_posted_records_a_hand_post) | partial: records the verdict as `review.posted`; the posted comment is not read from the host |
| `newest-comment` picks the newest match when several posted comments fit; `skip-comment-record` skips the record and reviews on | `crav1-review-pr` | `crav1-review-pr/references/choice-words.md` · 1.67.0 | none yet | not yet | |
| Pick the host read path: `gh` first, then `az`, else say it cannot read the PR | `crav1-review-pr` | `crav1-review-pr/SKILL.md` · 1.158.0 | none yet | not yet | shared steps live in `crav1-docs/reference/pr-common.md` |
| PR must be open (draft counts); any other state stops and is named, never reopened | `crav1-review-pr` | `crav1-review-pr/SKILL.md` | `v2/crav1_2/review.py` (`review pick`) | ported (test_review.py::GitHubInside::test_refusals) | a draft: test_review.py::GitHubInside::test_pick_a_draft_counts_as_open |
| GitHub not signed in: stop, say `gh` is not authenticated, do not use `az`; read uses `gh pr view`, `gh pr diff`, `gh pr checks` | `crav1-review-pr` | `crav1-review-pr/references/github.md` | `v2/crav1_2/review.py` (`review pick`, `review read`), `v2/crav1_2/host_read.py` | ported (test_review.py::GitHubInside::test_refusals) | partial: not signed in refuses, names the CLI sign-in and never tries the other host; the diff is read with git from refs on disk, not `gh pr diff` |
| Azure DevOps read: `az repos pr show` and `policy list` with `--detect false`, status `active`, no login or token; diff by fetch and `git diff <target>...<source>`, no checkout | `crav1-review-pr` | `crav1-review-pr/references/azure-devops.md` | `v2/crav1_2/review.py` (`review read`), `v2/crav1_2/host_read.py` | ported (test_review.py::GitHubInside::test_read_both_hosts_and_the_repo_diff) | partial: the Azure DevOps run is the `AzureInside` subclass; the diff is from refs on disk, the kit never fetches |
| Azure DevOps PR in another repo: diff from a sibling checkout, asks for the path, or stops headless | `crav1-review-pr` | `crav1-review-pr/references/azure-devops.md` · 1.65.0 | `v2/crav1_2/review.py` | not yet | partial: `repo <name>` from `sot/repos.json` reads a repo beside the kit; no path is asked |
| Compares branch copies on disk with the PR's source and target commits; Fetch card offers fetch, use disk, or stop | `crav1-review-pr` | `crav1-review-pr/references/azure-devops.md` · 1.164.0 | `v2/crav1_2/review.py` (`review read`) | ported (test_review.py::GitHubInside::test_read_both_hosts_and_the_repo_diff) | partial: says when the host's head is not here and names the fetch; no Fetch card, the kit never fetches |
| Windows: git path fallback, `az.cmd`, quoted `--query` values, no `az ... > file` | `crav1-review-pr` | `crav1-review-pr/references/windows.md` · 1.198.0 | none yet | not yet | |
| Reads spec, plan and tasks from the PR head, found via head name, body link, `Synced at`, Match `Branch:` or task branch; also the PR body, `verify.md` quote and linter state | `crav1-review-pr` | `crav1-review-pr/references/reading.md` · 1.64.0 | `v2/crav1_2/review.py` (`review read`) | ported (test_review.py::GitHubInside::test_read_both_hosts_and_the_repo_diff) | partial: the slice's files are found from the head branch's `branch.created` record, with the verify rows of its tasks; no PR body or linter state |
| Specs repo vs code repo: same repo, both open, run from specs repo, or sibling specs repo found from the code repo; several spec repos ask or stop headless | `crav1-review-pr` | `crav1-review-pr/references/cross-repo.md` · 1.65.0 | `v2/crav1_2/review.py` | not yet | partial: both setups, the kit inside the code repo or beside it with `repo <name>`; no specs repo search |
| No specs repo found: review still runs and says `Kit record: not saved, no specs repo` | `crav1-review-pr` | `crav1-review-pr/references/cross-repo.md` · 1.65.0 | none yet | not yet | |
| Multi-repo spec: tasks or items for another repo are not a miss; listed in an `I3` info note with merged-branch counts | `crav1-review-pr` | `crav1-review-pr/references/outside-the-kit.md` · 1.65.0 | none yet | not yet | |
| Reads the pipeline's recorded test results for a PR outside the kit, GET only, never runs or queues tests | `crav1-review-pr` | `crav1-review-pr/references/outside-the-kit.md` · 1.28.0 | none yet | not yet | GitHub `gh run` and Azure DevOps `az pipelines` / test-results routes |
| Info notes `I1` (outside the kit) and `I2` (tests ran, passed, changed files no test touches); pasted test output is added as the user's own | `crav1-review-pr` | `crav1-review-pr/references/outside-the-kit.md` · 1.28.0 | none yet | not yet | do not block ship |
| Outside the kit walks Spec, Body, Linter, Secret only; never reports a missing `verify.md` or plan; ends naming `/crav1-refresh-system-notes` for after the merge | `crav1-review-pr` | `crav1-review-pr/references/outside-the-kit.md` · 1.28.0 | none yet | not yet | |

### C113: Review a pull request against its spec, plan and verify report

Check spec, plan, verify, body, linter and secrets, raise bugs, tests and questions, and give a verdict and lane per miss.

1.x skills: `crav1-review-pr`. Status: `partial`. 19 functions.

| Function | 1.x skill | 1.x source | 2.0 home | Status | Note |
| --- | --- | --- | --- | --- | --- |
| First section: Spec, Plan, Verify, Body and Linter checks, one finding each (`F1`, lane, ship, fix or drop) | `crav1-review-pr` | `crav1-review-pr/references/first-section.md` · 1.86.3 | `v2/skills/crav1-2-review-pr/` | not yet | partial: each area is checked against the spec, tasks and verify lines; no numbered findings, lane, Body or Linter check |
| Miss table sets the decision and lane per miss; any fix or drop blocks ship; lane is named, never started; special cases for missing `verify.md`, no spec, no code the plan named | `crav1-review-pr` | `crav1-review-pr/references/first-section.md` | none yet | not yet | |
| Body check: format B body compared task by task, older format A bullet by bullet | `crav1-review-pr` | `crav1-review-pr/references/first-section.md` · 1.98.0 | none yet | not yet | |
| A secret in the diff is a first-section fix finding naming the path, never printing the value | `crav1-review-pr` | `crav1-review-pr/SKILL.md` | `v2/crav1_2/review.py` (`review read`) | ported (test_review.py::GitHubInside::test_a_secret_names_the_path_and_the_kind_never_the_value) | a `Finding (blocker)` line with the path and the kind |
| Second section: style suggestions `S1`, only for practices the repo wrote down, dead code or hiding names; never blocks | `crav1-review-pr` | `crav1-review-pr/references/second-section.md` · 1.95.1 | none yet | not yet | |
| Seven fixed check lines on every run: spec and plan, tests, secrets, infra access per environment, environment parity, spec wording a bug touches, merge order | `crav1-review-pr` | `crav1-review-pr/references/checklist.md` · 1.95.0 | `v2/crav1_2/review.py` (`review areas`) | ported (test_review.py::GitHubInside::test_areas_by_folder_and_the_check_list) | partial: four fixed lines (spec and tasks, tests, secrets, merge order); no infra, parity or spec-wording line |
| Merge-order check reads other open branches, the ready check merge block and `build-progress/`, else says the kit has none | `crav1-review-pr` | `crav1-review-pr/references/checklist.md` · 1.176.0 | `v2/crav1_2/review.py` (`review areas`) | ported (test_review.py::GitHubInside::test_areas_by_folder_and_the_check_list) | partial: the slice's other open branches from the log, else "the kit has none"; no ready check block |
| Bugs `B`, tests to add `T`, questions `Q` raised from the diff, two lines each | `crav1-review-pr` | `crav1-review-pr/references/comment.md` · 1.71.0 | `v2/crav1_2/review_post.py` (`review draft`) | ported (test_review_post.py::Shapes::test_verdict_mapping_and_layout) | the findings file's `bug`, `test` and `question` lines; no ids |
| A choice the description calls deliberate is not raised as a fault unless the repo contradicts it; "might like" items go to follow-ups | `crav1-review-pr` | `crav1-review-pr/references/comment.md` · 1.66.0 | none yet | not yet | |
| Verdict mapping: any Blocker or Bug is Changes needed, tests or a question only is Approve with comments, else Approve | `crav1-review-pr` | `crav1-review-pr/references/ship.md` · 1.158.0 | `v2/crav1_2/review_post.py` (`review draft`) | ported (test_review_post.py::Shapes::test_verdict_mapping_and_layout) | |
| Ship rule: clean first section says ship; kit record ends with the after-merge `/crav1-refresh-system-notes` line | `crav1-review-pr` | `crav1-review-pr/references/ship.md` · 1.158.0 | none yet | not yet | |
| Paste-ready comment layout: opening line, Blockers, Bugs, Tests to add, Question(s), link-first bullets, one soft fix each; nothing to say gives Approve and one plain line | `crav1-review-pr` | `crav1-review-pr/references/comment-layout.md` · 1.66.0 | `v2/crav1_2/review_post.py` (`review draft`) | ported (test_review_post.py::Shapes::test_verdict_mapping_and_layout) | partial: each item is its text, then the link on the second line |
| Comment style: first person, friendly, tool-neutral, no praise, no tail after the fix; block never names the kit, spec or lane and has no table, HTML, closing line or follow-ups | `crav1-review-pr` | `crav1-review-pr/references/comment.md` · 1.44.0 | `v2/crav1_2/review_post.py` (`review draft`), `v2/skills/crav1-2-review-pr/` | ported (test_review_post.py::Shapes::test_verdict_mapping_and_layout) | praise lines refused: test_review_post.py::Shapes::test_findings_refusals |
| Host link forms for file line, range, branch and PR overview; percent-encoding; links on the source branch head | `crav1-review-pr` | `crav1-review-pr/references/comment-layout.md` · 1.66.0 | `v2/crav1_2/review_post.py` (`review draft`) | ported (test_review_post.py::Shapes::test_verdict_mapping_and_layout) | partial: file and line links on the head commit, GitHub and Azure DevOps forms; no range, branch or overview link |
| Merge-order point phrased as a question; behind or conflicting branches advise merging the base in, never rebase | `crav1-review-pr` | `crav1-review-pr/references/comment-layout.md` · 1.66.0 | none yet | not yet | |
| Chat shows only the verdict, the review block, a `Kit record:` line, the lands line and the post offer | `crav1-review-pr` | `crav1-review-pr/references/output.md` · 1.113.0 | none yet | not yet | |
| Outside context (mail, meeting, chat) shapes the review; shown under `Read-only: kit record and context (not for posting)`; also saved as a `-context` file after the personal-data and secrets check | `crav1-review-pr` | `crav1-review-pr/references/output.md` · 1.113.0 | none yet | not yet | |
| Run next suggests `/crav1-review-pr fix` first when `fix_review.py suggest` says threads wait on the author | `crav1-review-pr` | `crav1-review-pr/references/output.md` · 1.216.0 | none yet | not yet | |
| Never edits code, spec, plan, tasks or verify.md, never runs tests, never installs a linter, no checkout, commit, push or branch; never run from open-pr, merge-pr, spark, specify, plan or verify | `crav1-review-pr` | `crav1-review-pr/SKILL.md` | `v2/skills/crav1-2-review-pr/` | ported (test_review_skill.py::SkillText::test_nothing_is_posted_without_a_yes) | partial: no edits, checkout, commit or push in a review; no test-run, linter or caller line |

### C114: Post a review and record what was posted

Offer to post with a vote, compare the posted text with the draft, and keep the comment and kit record in the PR note.

1.x skills: `crav1-review-pr`. Status: `partial`. 23 functions.

| Function | 1.x skill | 1.x source | 2.0 home | Status | Note |
| --- | --- | --- | --- | --- | --- |
| Run ending: `Commit the PR note:` `/crav1-finalize-commit`, then `Then push the specs repo:` `git push`, no `Next:` line | `crav1-review-pr` | `crav1-review-pr/SKILL.md` · 1.171.0 | none yet | not yet | |
| Post offer card: `post`, `I'll post it myself`, `do not post`; names the vote; nothing posts without a yes | `crav1-review-pr` | `crav1-review-pr/references/posting.md` · 1.67.0 | `v2/skills/crav1-2-review-pr/`, `v2/crav1_2/review_post.py` (`review post`) | ported (test_review_skill.py::SkillText::test_nothing_is_posted_without_a_yes) | the engine's preview without yes: test_review_post.py::GitHubInside::test_post_preview_writes_nothing_and_posts_nothing |
| `I'll post it myself` ends by telling the user to say "posted" or run `comment-posted` | `crav1-review-pr` | `crav1-review-pr/references/posting.md` · 1.67.0 | `v2/skills/crav1-2-review-pr/` | ported (test_review_skill.py::SkillText::test_nothing_is_posted_without_a_yes) | the user says "posted", then `review posted` records it |
| A first review posts one comment (GitHub review with event, Azure DevOps one thread) with no inline threads | `crav1-review-pr` | `crav1-review-pr/references/posting.md` · 1.66.0 | `v2/crav1_2/review_post.py` (`review post`) | ported (test_review_post.py::GitHubInside::test_post_with_yes_posts_once_and_records_it) | |
| Vote follows the verdict (Request changes or Wait for author, Comment or Approve with suggestions, Approve); never Reject | `crav1-review-pr` | `crav1-review-pr/references/posting.md` · 1.66.0 | `v2/crav1_2/review_post.py` (`review post`) | ported (test_review_post.py::GitHubInside::test_post_with_yes_posts_once_and_records_it) | partial: GitHub `--approve`, `--comment` or `--request-changes`; on Azure DevOps no vote is set |
| On GitHub, own PR: no Approve or Request changes, posts as `COMMENT` and says so | `crav1-review-pr` | `crav1-review-pr/references/posting.md` · 1.66.0 | `v2/crav1_2/review_post.py` (`review post`) | ported (test_review_post.py::GitHubOwn::test_post_with_yes_posts_once_and_records_it) | posts with `gh pr comment` |
| After posting, compares the posted text with the draft (`ado_threads.py compare`) and saves what the host returned | `crav1-review-pr` | `crav1-review-pr/references/posting.md` · 1.172.0 | `v2/crav1_2/review_post.py` (`review post`) | ported (test_review_post.py::GitHubInside::test_post_with_yes_posts_once_and_records_it) | partial: compared when the host returns the text (Azure DevOps); the returned text is not saved, `review.posted` is |
| Only the review block is posted, never the kit record, follow-ups or context file; a failed post saves nothing and is not retried by another route | `crav1-review-pr` | `crav1-review-pr/references/posting.md` · 1.113.0 | `v2/crav1_2/review_post.py` (`review post`) | ported (test_review_post.py::GitHubInside::test_a_failed_post_appends_nothing) | |
| Never resolves a thread without a yes; after a re-review offers to resolve threads now fixed | `crav1-review-pr` | `crav1-review-pr/references/posting.md` · 1.66.0 | none yet | not yet | |
| Closed, resolved or missing old thread gets a new top-level comment linking the old one; a new line finding gets its own inline thread | `crav1-review-pr` | `crav1-review-pr/references/posting.md` · 1.214.0 | none yet | not yet | `re_review.py post-plan`, `ado_threads.py inline`, `gh_threads.py inline` |
| Re-review confirm card shows every text then `Post it` or `Do not post`; a typed change redrafts it | `crav1-review-pr` | `crav1-review-pr/references/posting.md` · 1.214.0 | `v2/skills/crav1-2-review-pr/` | ported (test_review_skill.py::SkillText::test_nothing_is_posted_without_a_yes) | partial: one re-review block shown, then the same post card as a review |
| Record step before the review when a draft has no posted section: finds the comment on the host, or asks for a paste | `crav1-review-pr` | `crav1-review-pr/references/comment-as-posted.md` · 1.67.0 | none yet | not yet | |
| Picks the posted comment by author, date and a match score; one match asks `save it / not this one / paste it`; headless: one match saves, several stops with the word list | `crav1-review-pr` | `crav1-review-pr/references/comment-as-posted.md` · 1.67.0 | none yet | not yet | |
| Compares draft with posted: as drafted, changed, not in posted, added; prints a count block in chat | `crav1-review-pr` | `crav1-review-pr/references/comment-as-posted.md` · 1.67.0 | `v2/crav1_2/review_post.py` (`review post`) | ported (test_review_post.py::Shapes::test_compare) | |
| Posted text that does not follow the layout is saved as is with a notice | `crav1-review-pr` | `crav1-review-pr/references/comment-as-posted.md` · 1.67.0 | none yet | not yet | |
| An edit on the host becomes a new `, edited` posted section; dated sections are never rewritten | `crav1-review-pr` | `crav1-review-pr/references/comment-as-posted.md` · 1.67.0 | none yet | not yet | |
| Writes the PR note: `kind: pull request`, source key, `## Description as of` only when changed | `crav1-review-pr` | `crav1-review-pr/references/notes.md` · 1.65.0 | none yet | not yet | |
| PR record Points per blocker, bug, test, follow-up and question; State line; merge-safe sorted lines; notes index generator run after, no commit | `crav1-review-pr` | `crav1-review-pr/references/notes.md` · 1.97.0 | none yet | not yet | |
| `- Reviewed: <sha> \| <date> \| <coverage>` line written and replaced in place | `crav1-review-pr` | `crav1-review-pr/references/notes.md` · 1.214.0 | none yet | not yet | `re_review.py record` |
| `## Kit record, <date>` section with check lines, findings, info notes, suggestions and follow-ups | `crav1-review-pr` | `crav1-review-pr/references/notes.md` · 1.113.0 | none yet | not yet | |
| `## Comment as drafted` section in a four-backtick fence; plain heading even on a re-review; record-only runs never add one | `crav1-review-pr` | `crav1-review-pr/references/notes.md` · 1.114.3 | none yet | not yet | |
| Old `review-pr-<n>-follow-ups` note still read as `migrated` Points; points to `/crav1-add-to-spec migrate-formats` | `crav1-review-pr` | `crav1-review-pr/references/notes.md` · 1.97.0 | none yet | not yet | |
| `ado_threads.py` is the one Azure DevOps reader and poster: `list`, `compare`, `post`, `reply`, `inline`, `pr`, `iterations`, `changes`, `set-status`, `since-last`, `set-point` | `crav1-review-pr` | `crav1-review-pr/scripts/ado_threads.py` · 1.172.0 | none yet | not yet | UTF-8 decode of `az` output; org, project and repo from the git remote since 1.182.0 |

### C115: Re-review only what changed since the last review

Read commits since the recorded SHA, mark earlier points done or check it, and reply in the old threads.

1.x skills: `crav1-review-pr`. Status: `partial`. 12 functions.

| Function | 1.x skill | 1.x source | 2.0 home | Status | Note |
| --- | --- | --- | --- | --- | --- |
| Re-review reads only commits since the recorded SHA, plus old files that use the changed names, then a clash pass; merges of the target or `develop` into the branch are left out | `crav1-review-pr` | `crav1-review-pr/references/re-review.md` · 1.214.0 | `v2/crav1_2/review_post.py` (`review pick`), `v2/skills/crav1-2-review-pr/` | ported (test_review_post.py::GitHubInside::test_the_rereview_plan) | partial: the commits since your last review's head and the files they touched; no old-file or clash pass, merges not left out |
| Re-review falls back to a full review with a stated reason (no SHA, SHA not an ancestor, half the files or more, `full`) | `crav1-review-pr` | `crav1-review-pr/references/re-review.md` · 1.214.0 | `v2/crav1_2/review_post.py` (`review pick`) | ported (test_review_post.py::GitHubInside::test_the_rereview_plan) | not an ancestor: test_review_post.py::GitHubInside::test_another_reviewer_and_a_head_that_is_not_an_ancestor |
| Earlier points marked `done <sha>` only when an own commit touched the anchor, else `check it` or still open | `crav1-review-pr` | `crav1-review-pr/references/re-review.md` · 1.214.0 | `v2/crav1_2/review_threads.py` (`review threads`) | not yet | partial: `review threads` gives `done <sha>` by the same anchor rule; nothing is marked in the old threads |
| Re-review recomputes every link line from the current head, never from older drafts | `crav1-review-pr` | `crav1-review-pr/references/re-review.md` · 1.114.1 | `v2/crav1_2/review_post.py` (`review draft`) | not yet | partial: `review draft` builds every link on the head commit it reads; no test pins the re-review case |
| Re-review reply starts `Re-review at <sha>` with `### Since last time`, replies in the old open thread, never edits the old comment | `crav1-review-pr` | `crav1-review-pr/references/re-review.md` · 1.214.0 | `v2/crav1_2/review_post.py` (`review draft`) | not yet | partial: `kind re-review` starts the block `Re-review at <sha>` with `Since last time`, posted as one new comment; no reply in the old thread |
| A new finding matching a `not posted` Point stays out of the comment unless the user says to include it | `crav1-review-pr` | `crav1-review-pr/references/re-review.md` · 1.67.0 | none yet | not yet | |
| `re_review.py` subcommands `sha`, `range`, `touched`, `size`, `points`, `plan`, `record`, `post-plan` | `crav1-review-pr` | `crav1-review-pr/scripts/re_review.py` · 1.214.0 | none yet | not yet | |
| A re-review that finds no new problem and has no question posts no comment and only sets your vote (Approve, or Approve with suggestions for small nits); a still-open earlier finding leaves the vote | `crav1-review-pr` | `crav1-review-pr/references/re-review.md` · 1.221.0 | none yet | not yet | liking the author's reply is optional where the host allows |
| The `- Reviewed:` line can end with `\| reviewer: <id>` (sign-in name, login, else git `user.email`); `re_review.py plan` and `record` take `--reviewer` | `crav1-review-pr` | `crav1-review-pr/references/re-review.md` · 1.228.0 | none yet | not yet | older lines without the field read as before |
| Re-review only when the earlier review was by the same reviewer; another reviewer or no recorded reviewer gets a fresh full review | `crav1-review-pr` | `crav1-review-pr/scripts/re_review.py` · 1.228.0 | `v2/crav1_2/review_post.py` (`review pick`) | ported (test_review_post.py::GitHubInside::test_another_reviewer_and_a_head_that_is_not_an_ancestor) | `full` still forces a full review |
| A full review after another reviewer's says `Earlier review by another reviewer on <date>` once in chat; the postable block is a normal first-review block, with no `Re-review at` line and no `### Since last time` | `crav1-review-pr` | `crav1-review-pr/references/re-review.md` · 1.228.0 | `v2/crav1_2/review_post.py` (`review pick`) | ported (test_review_post.py::GitHubInside::test_another_reviewer_and_a_head_that_is_not_an_ancestor) | |
| A person is named only as the host shows them; a handle is added only for that same person, and the other reviewer's case says `another reviewer` | `crav1-review-pr` | `crav1-review-pr/references/re-review.md` · 1.228.0 | `v2/crav1_2/review_post.py` (`review pick`) | not yet | partial: the other reviewer's case says `another reviewer`; no handle rule |

### C116: Work review threads waiting on the author

Plan fix, skip, pushback or decision per thread, commit each fix, and post replies only after a yes.

1.x skills: `crav1-review-pr`. Status: `partial`. 13 functions.

| Function | 1.x skill | 1.x source | 2.0 home | Status | Note |
| --- | --- | --- | --- | --- | --- |
| `fix`: `fix_review.py plan` gives one row per thread (`fix`, `skip`, `pushback`, `decision`) with a why | `crav1-review-pr` | `crav1-review-pr/references/fix.md` · 1.216.0 | `v2/crav1_2/review_threads.py` (`review fix-plan`) | ported (test_review_threads.py::Statuses::test_fix_plan_rows_and_their_order) | partial: the engine plans `fix`, `decision` and `skip`; a `pushback` row is the user's change to a row |
| `fix` plan stops at an `Apply this fix plan?` card (`Apply the plan`, `Stop`) before any write | `crav1-review-pr` | `crav1-review-pr/references/fix.md` · 1.216.0 | `v2/crav1_2/review_threads.py` (`review fix-plan`), `v2/skills/crav1-2-review-pr/` | ported (test_review_threads.py::GitHubInside::test_fix_plan_is_read_only_and_asks) | |
| `fix` row: each `fix` thread is its own commit on the PR head branch, with a test commit when one was asked, then runs the project tests | `crav1-review-pr` | `crav1-review-pr/references/fix.md` · 1.216.0 | `v2/skills/crav1-2-review-pr/` | ported (test_review_skill.py::SkillText::test_each_word_follows_the_plan) | partial: one `ship commit` per thread, a test when one was asked; the project tests are not run |
| `fix` refuses to commit on a base branch and points to the code-branch rule | `crav1-review-pr` | `crav1-review-pr/references/fix.md` · 1.216.0 | `v2/skills/crav1-2-review-pr/` | ported (test_review_skill.py::SkillText::test_each_word_follows_the_plan) | "Never on a base branch"; `ship commit` guards base branches |
| `pushback` row: a wrong, out-of-scope, left-out, or already-done comment gets a reasoned disagreement, not a code change | `crav1-review-pr` | `crav1-review-pr/references/fix.md` · 1.216.0 | `v2/skills/crav1-2-review-pr/` | not yet | partial: the skill drafts a first-person reply saying why, with no code change; no test pins it |
| `decision` row hands off to `/crav1-add-to-spec pr<n> candidates` or is named as an open question; no spec edit | `crav1-review-pr` | `crav1-review-pr/references/fix.md` · 1.216.0 | `v2/crav1_2/review_threads.py` (`review fix-plan`), `v2/skills/crav1-2-review-pr/` | not yet | partial: a question thread is a `decision` row named as an open question, no spec edit; no add-to-spec hand-off |
| `fix` reply drafts name the fixing commit (fix) or none (pushback); kit-neutral; edit by typing, e.g. drop the second line | `crav1-review-pr` | `crav1-review-pr/references/fix.md` · 1.216.0 | `v2/skills/crav1-2-review-pr/` | not yet | partial: the skill's fix reply names its commit and a pushback reply none; no test pins it |
| `fix` reply posts only after a yes on the latest text, inside the existing thread, one card per thread | `crav1-review-pr` | `crav1-review-pr/references/fix.md` · 1.216.0 | none yet | not yet | |
| `fix` note write: `## Fix record, <date>` and `- Fix:` lines; fixed Points become `done <sha>` | `crav1-review-pr` | `crav1-review-pr/references/fix.md` · 1.216.0 | none yet | not yet | `fix_review.py note --yes` |
| `fix` push asks once after commits, never forces, a rejected push is fixed by merging the remote in | `crav1-review-pr` | `crav1-review-pr/references/fix.md` · 1.216.0 | `v2/skills/crav1-2-review-pr/`, `v2/crav1_2/ship_git.py` (`ship push`) | ported (test_review_skill.py::SkillText::test_each_word_follows_the_plan) | partial: one `ship push` after one yes; never forcing and a rejected push are `ship push` rules |
| `gh_threads.py` replies in a GitHub review thread, optionally resolves it, and posts an inline comment | `crav1-review-pr` | `crav1-review-pr/scripts/gh_threads.py` · 1.200.0 | none yet | not yet | |
| In author mode, `fix_review.py suggest` counts a Point that is `agreed` and not yet `done` as waiting on you, on both the `--note` and `--threads` path; callers pass `--role` | `crav1-review-pr` | `crav1-review-pr/scripts/fix_review.py` · 1.228.0 | `v2/crav1_2/review_threads.py` (`review fix-plan`) | not yet | partial: `review fix-plan` rows an agreed, not done thread as `fix`; `review threads` as-author does not list it as waiting on you |
| An agreed point that is also a spec or decision candidate makes Run next name `/crav1-add-to-spec pr<n> candidates` first, then `/crav1-review-pr fix pr<n>` | `crav1-review-pr` | `crav1-review-pr/references/fix.md` · 1.228.0 | none yet | not yet | named, never run |

### C117: Merge a named pull request with a merge commit

Merge only a named, open pull request whose required checks and PR record pass, on GitHub or Azure DevOps, never squash, rebase or bypass.

1.x skills: `crav1-merge-pr`. Status: `partial`. 30 functions.

| Function | 1.x skill | 1.x source | 2.0 home | Status | Note |
| --- | --- | --- | --- | --- | --- |
| Merge is always a merge commit, never squash or rebase, and the skill says "Kit 2.0 merges never use squash." | `crav1-merge-pr` | `crav1-merge-pr/SKILL.md` · 1.0.0 | `v2/crav1_2/host_write.py` | ported (test_ship_pr.py::GitHubInside::test_merge_with_a_merge_commit_when_all_are_green) | GitHub `--merge`, Azure DevOps `--squash false`; no code path builds a squash or rebase (test_ship_pr.py::NoSquashAnywhere::test_no_ship_code_path_can_build_a_squash_or_rebase, test_host_write.py::AllowList::test_no_code_path_builds_a_squash_or_rebase_merge); `crav1-2-ship` says there is no squash and no rebase |
| Runs only when this turn explicitly asks to merge a named PR; open-pr, build loops, review-pr or an earlier turn is not the ask | `crav1-merge-pr` | `crav1-merge-pr/SKILL.md` · 1.0.0 | none yet | not yet | |
| No PR named: asks which one and merges nothing; a branch name is never a PR; never picks the newest | `crav1-merge-pr` | `crav1-merge-pr/SKILL.md` · 1.0.0 | `v2/crav1_2/ship_pr.py` | ported (test_merge_rules.py::Inside::test_merge_with_two_open_prs_asks) | 2.0.0-alpha.28: `merge-pr` takes `pr <n>`; with one open pull request of the spec it names it, with two or more it lists them, asks and merges nothing |
| Bare number resolved from kit records (`pr_common.py resolve`); a URL for another repo stops naming both | `crav1-merge-pr` | `crav1-merge-pr/SKILL.md` · 1.177.0 | none yet | not yet | |
| `anyway` merges although the PR record says `Ready: no`; host checks, policies and reviews still apply | `crav1-merge-pr` | `crav1-merge-pr/references/pr-record-gate.md` · 1.97.0 | `v2/crav1_2/ship_pr.py` | ported (test_merge_rules.py::Inside::test_changes_needed_by_one_reviewer_blocks) | 2.0.0-alpha.28: the gate is a reviewer's latest changes-needed in the log; `merge-anyway` overrides it with its own yes, and the host checks still apply |
| `keep-branch` keeps the source branch after the merge | `crav1-merge-pr` | `crav1-merge-pr/SKILL.md` · 1.217.0 | `v2/crav1_2/ship_pr.py` | ported (test_merge_rules.py::Inside::test_keep_branch_word) | 2.0.0-alpha.28: the merge passes `delete_branch=False` |
| Host order: GitHub `gh`, then Azure DevOps `az`, then printed commands; never claims a merge without a returned merge commit hash | `crav1-merge-pr` | `crav1-merge-pr/SKILL.md` · 1.0.0 | `v2/crav1_2/host_write.py` | not yet | partial: the host comes from the git remote; a merge is reported with the host's merge commit hash (test_host_write.py::Merge::test_github_merge_commit); no printed-command fallback |
| PR must be open; any other state stops and is named, never reopened | `crav1-merge-pr` | `crav1-merge-pr/SKILL.md` · 1.0.0 | `v2/crav1_2/host_write.py` | ported (test_host_write.py::Merge::test_draft_closed_and_merged_are_refused) | a draft is refused too; the reason names the state |
| Azure DevOps host detection from URL shapes (https, ssh, visualstudio) and `--org --id --detect false` calls | `crav1-merge-pr` | `crav1-merge-pr/references/azure-devops.md` · 1.0.0 | none yet | not yet | |
| Draft PR: marks it ready first (`gh pr ready`, or `az repos pr update --draft false`), then re-reads checks before merging | `crav1-merge-pr` | `crav1-merge-pr/references/azure-devops.md` · 1.0.0 | `v2/crav1_2/host_write.py` | not yet | partial: 2.0 refuses a draft (test_host_write.py::Merge::test_draft_closed_and_merged_are_refused) and does not mark it ready |
| GitHub gate: `mergeStateStatus` CLEAN, review decision, required checks passed; `UNSTABLE` is not a pass; read with `gh pr view` fields and `gh pr checks` | `crav1-merge-pr` | `crav1-merge-pr/references/github.md` · 1.95.1 | `v2/crav1_2/host_read.py` | not yet | partial: `ci-status <pr>` reads `gh pr checks` (and `--required`) and lists each check's state and whether it is required, for example `- fail: CI / lint (required)` (test_host_read.py::Recorded::test_github_pull_request_checks); `ship merge` refuses until every check is pass or skipped (test_ship_pr.py::GitHubInside::test_merge_refuses_until_every_check_is_green); no merge state and no review decision |
| Azure DevOps gate: `mergeStatus` succeeded, required reviewer votes, blocking policies approved or not applicable | `crav1-merge-pr` | `crav1-merge-pr/references/azure-devops.md` · 1.0.0 | `v2/crav1_2/ship_pr.py` | not yet | partial: `ship merge` refuses until every policy `ci-status` reads is green (the Azure classes of test_ship_pr.py::GitHubInside::test_merge_refuses_until_every_check_is_green); no `mergeStatus` or reviewer votes |
| Refuses when a blocking Azure DevOps policy forbids no-fast-forward or requires squash, naming the policy | `crav1-merge-pr` | `crav1-merge-pr/references/azure-devops.md` · 1.0.0 | `v2/crav1_2/host_write.py` | not yet | partial: a merge Azure DevOps refuses for a policy is shown with the host's reason and not retried (test_host_write.py::Merge::test_azure_policy_refusal); no test of a squash-only policy |
| A red required host check stops the merge; a review verdict never clears it; no bypass or admin flags | `crav1-merge-pr` | `crav1-merge-pr/SKILL.md` · 1.0.0 | `v2/crav1_2/ship_pr.py` | ported (test_ship_pr.py::GitHubInside::test_merge_refuses_until_every_check_is_green) | any check that is not green stops it, required or not; a check that cannot be read stops it too; bypass and admin flags never start (test_host_write.py::AllowList::test_refused_flags_and_commands_off_the_list) |
| Behind or conflicting branch: one line says merge the base into the branch, push, then ask again; never a rebase | `crav1-merge-pr` | `crav1-merge-pr/references/github.md` · 1.66.0 | none yet | not yet | |
| Pristine kit copies conflicted by that merge settle with `kit_merge.py settle` and commit with `kit_merge.py commit`; `walk-progress.md` version-only conflicts use `resolve-stamps` | `crav1-merge-pr` | `crav1-merge-pr/references/github.md` · 1.208.0 | none yet | not yet | |
| PR record gate: reads the PR note's `Ready:` line from the specs repo after a fetch; `no` stops with each reason; no record goes on with a hint, a stale `no` still stops, `Ready: merged` is checked against the host | `crav1-merge-pr` | `crav1-merge-pr/references/pr-record-gate.md` · 1.97.0 | none yet | not yet | |
| Pre-merge show block: title, source to target, strategy line, `Branch:` line | `crav1-merge-pr` | `crav1-merge-pr/SKILL.md` · 1.217.0 | none yet | not yet | |
| Names a deploy side effect only when `pipeline_trigger.py check` finds a trigger covering the base | `crav1-merge-pr` | `crav1-merge-pr/scripts/pipeline_trigger.py` · 1.199.0 | none yet | not yet | reads Azure Pipelines YAML and GitHub workflows, read-only |
| Branch check before merging: `pr_common.py branch-check` decides delete or keep, reading open PRs whose base is the source | `crav1-merge-pr` | `crav1-merge-pr/references/source-branch.md` · 1.217.0 | `v2/crav1_2/host_write.py` | ported (test_merge_rules.py::Inside::test_keep_branch_when_shared_base) | 2.0.0-alpha.28: `host_write.prs_into` lists the open pull requests into the source branch; any keeps it, and a list that cannot be read keeps it too |
| Source branch kept when it is a stacked base, a base branch (`main`, `develop`, `release/*`, `Merges into`), `keep-branch`, or the list could not be read | `crav1-merge-pr` | `crav1-merge-pr/references/source-branch.md` · 1.217.0 | none yet | not yet | |
| GitHub merge command `gh pr merge --merge --delete-branch`, with no `--squash`, `--rebase`, `--admin` or `--auto` | `crav1-merge-pr` | `crav1-merge-pr/SKILL.md` · 1.217.0 | `v2/crav1_2/host_write.py` | ported (test_host_write.py::Merge::test_github_merge_commit) | 2.0 adds `--match-head-commit` with the head the checks were read on; the refused flags never start (test_host_write.py::AllowList::test_refused_flags_and_commands_off_the_list) |
| A non-zero exit from `gh` after the merge is checked against PR state before calling it failed | `crav1-merge-pr` | `crav1-merge-pr/references/github.md` · 1.217.0 | none yet | not yet | |
| Azure DevOps complete: `--status completed --squash false --delete-source-branch true`, then re-read for `completed` | `crav1-merge-pr` | `crav1-merge-pr/references/azure-devops.md` · 1.217.0 | `v2/crav1_2/host_write.py` | ported (test_host_write.py::Merge::test_azure_complete_with_no_fast_forward) | `completed` and the merge commit are read from the update's own answer |
| Azure DevOps two-parent check with `git rev-list`, commits API fallback; null `parents` on the PR is not proof | `crav1-merge-pr` | `crav1-merge-pr/references/azure-devops.md` · 1.0.0 | none yet | not yet | |
| Failed merge: show the error and fallback, no retry with another strategy, no claim of a merge | `crav1-merge-pr` | `crav1-merge-pr/SKILL.md` · 1.0.0 | `v2/crav1_2/ship_pr.py` | ported (test_ship_pr.py::GitHubInside::test_a_refused_merge_appends_nothing) | the host's reason is shown, the merge is not retried and nothing is recorded (also test_host_write.py::Merge::test_github_refusals_are_not_retried); the fallback printout is its own row, not yet |
| Fallback printout: GitHub commands and web UI steps, Azure DevOps PATCH bodies and web steps, never run | `crav1-merge-pr` | `crav1-merge-pr/references/fallback.md` · 1.0.0 | none yet | not yet | |
| Auth notes: no `az login`, no token; `AZURE_DEVOPS_EXT_PAT` route for keyring crash and `TF400813` | `crav1-merge-pr` | `crav1-merge-pr/references/fallback.md` · 1.0.0 | none yet | not yet | |
| An empty reviewer list is not a pass when a spec Constraint names an approver, and the run says so | `crav1-merge-pr` | `crav1-docs/reference/gate-skip.md` · 1.219.0 | none yet | not yet | |
| `pr_common.py checks` reads Azure DevOps text safely when it comes as cp1252 | `crav1-merge-pr` | `crav1-open-pr/scripts/pr_common.py` · 1.219.0 | none yet | not yet | |

### C118: Tidy up after a merge

Report the merge, fast-forward the local target, delete or keep the branch, update the PR record, prune claims and report the spec's branches.

1.x skills: `crav1-merge-pr`. Status: `partial`. 10 functions.

| Function | 1.x skill | 1.x source | 2.0 home | Status | Note |
| --- | --- | --- | --- | --- | --- |
| After the merge reports hash, title, source to target and strategy | `crav1-merge-pr` | `crav1-merge-pr/references/after-merge.md` · 1.0.0 | `v2/crav1_2/ship_pr.py` | not yet | partial: `ship merge` reports the merge commit hash (test_ship_pr.py::GitHubInside::test_merge_with_a_merge_commit_when_all_are_green); the result line has no title or source and target |
| Fast-forwards local target branch only on a clean tree after a confirmed merge; never reset, rebase or force | `crav1-merge-pr` | `crav1-merge-pr/references/after-merge.md` · 1.0.0 | `v2/crav1_2/ship_pr.py` | ported (test_ship_pr.py::GitHubInside::test_tidy) | `ship tidy` refuses without a merge in the log, then switches to the base and fast-forwards it from the remote |
| Verifies the branch is really gone with `git ls-remote`, deletes the local branch with `git branch -d` on Azure DevOps | `crav1-merge-pr` | `crav1-merge-pr/references/after-merge.md` · 1.217.0 | `v2/crav1_2/ship_pr.py` | not yet | partial: `ship tidy` deletes the local branch with `git branch -d` only when git confirms it is in the base, on both hosts (test_ship_pr.py::GitHubInside::test_tidy); the remote branch is not checked with `git ls-remote` |
| Ending carries one `Branch:` line: deleted, or kept and why | `crav1-merge-pr` | `crav1-merge-pr/references/after-merge.md` · 1.217.0 | `v2/crav1_2/ship_pr.py` | ported (test_ship_pr.py::GitHubInside::test_tidy) | `ship tidy` says `Deleted the local <branch>.` or `Kept the local <branch>:` with git's reason, in its result line, not a `Branch:` line |
| Writes or reuses the PR note, sets `State: merged` and `Ready: merged`, runs the index generator, never commits; tracker-neutral, so no work-item links or PR title edits | `crav1-merge-pr` | `crav1-merge-pr/references/pr-record-gate.md` · 1.65.0 | `v2/crav1_2/ship_pr.py` | not yet | partial: `ship merge` appends `pr.merged` and `branch.deleted` to the log (test_ship_pr.py::GitHubInside::test_merge_with_a_merge_commit_when_all_are_green); there is no PR note |
| When the build walk opened the skill, no own Run next; the walk prints the ending | `crav1-merge-pr` | `crav1-merge-pr/SKILL.md` · 1.142.0 | none yet | not yet | |
| After a merge, `pipeline_run.py` checks that the pipeline started a run for the merge commit, matching by commit and queue time; a run not started yet or an unreadable host is never a failed check | `crav1-merge-pr` | `crav1-merge-pr/references/pipeline-run.md` · 1.218.0 | none yet | not yet | read-only, existing `az` login, never approves |
| `pipeline_run.py watch` stops on a stage's display name; `approvals` says before any approval card when you are not on the stage's approver list | `crav1-merge-pr` | `crav1-merge-pr/scripts/pipeline_run.py` · 1.218.0 | none yet | not yet | |
| `pipeline_run.py history` filters a run list by commit and/or queue time around the event, sorts by queue time and lists every match, for Azure Pipelines and GitHub Actions; the `--top 1` read is gone | `crav1-merge-pr` | `crav1-merge-pr/scripts/pipeline_run.py` · 1.219.0 | none yet | not yet | used by verify, fix-bug and the Promotion `pipeline-runs` check |
| A merge of a walk branch made with `/crav1-merge-pr` is recorded in the walk itself, with no second question, and the ending points at the walk to tick the verified tasks | `crav1-merge-pr` | `crav1-merge-pr/references/walk-merge.md` · 1.221.0 | none yet | not yet | |

### C119: Choose a Boards sync and find where work items go

Pick one of five syncs by card or word, find the org and project, and record a work item home per repo.

1.x skills: `crav1-ado-sync`, `crav1-docs`. Status: `carried`. 11 functions.

| Function | 1.x skill | 1.x source | 2.0 home | Status | Note |
| --- | --- | --- | --- | --- | --- |
| Opening card chooses one of five syncs; skipped when the message already says which (for example "read back the tasks") | `crav1-ado-sync` | `crav1-ado-sync/SKILL.md` · 1.56.0 | none yet | carried |  |
| Choice words `suggest-features`, `push-features`, `push-tasks`, `pull-tasks`, `pull-spec-changes` for bots; missing choice in a headless run stops and lists them | `crav1-ado-sync` | `crav1-ado-sync/SKILL.md` · 1.56.0 | none yet | carried |  |
| Skips retired specs and `Moved:` pointers; push branches skip a parked spec and say `skipped: <slug> (parked)`; pull branches still read it; notes waiting on a spec are read as notes | `crav1-ado-sync` | `crav1-ado-sync/SKILL.md` · 1.60.0 | none yet | carried |  |
| Check first: org and project from `marks.md` then repos URLs (two different pairs ask which, one option per pair); `az` found including default install paths; Feature type must exist | `crav1-ado-sync` | `crav1-ado-sync/branches/push-features/references/azure-boards.md` · 1.31.0 | none yet | carried |  |
| Failure card `Retry` or `Skip`; skip stops the command and says the calls did not run; never installs, logs in or configures | `crav1-ado-sync` | `crav1-ado-sync/branches/push-features/references/azure-boards.md` · 1.31.0 | none yet | carried |  |
| Work item home per repo from the `Work items go to` column; empty cell asked once per repo, never for the specs repo | `crav1-ado-sync` | `crav1-ado-sync/branches/push-features/references/work-item-homes.md` · 1.50.0 | none yet | carried |  |
| Home card: suggested project, other readable projects, `Same for all <N> new repos`, or typed `ADO: <org>/<project>`; written right after the answer; a headless run uses the two-pass questions file | `crav1-ado-sync` | `crav1-ado-sync/branches/push-features/references/work-item-homes.md` · 1.50.0 | none yet | carried |  |
| A `Jira:` home is reserved and reported as not supported yet | `crav1-ado-sync` | `crav1-ado-sync/branches/push-features/references/work-item-homes.md` · 1.52.0 | none yet | carried |  |
| Comment post body goes through a temp file deleted after the call, with no path or kit name in the text | `crav1-ado-sync` | `crav1-ado-sync/branches/push-features/references/azure-boards.md` · 1.31.0 | none yet | carried |  |
| Older id lines without an `(ADO: ...)` tag are read as the `marks.md` pair; the tag is added at the next write without asking | `crav1-ado-sync` | `crav1-ado-sync/branches/push-features/references/work-item-homes.md` · 1.50.0 | none yet | carried |  |
| Work item homes (`Work items go to` per repo) and `work-item.md` ids with `(ADO: org/project)` | `crav1-docs` | `crav1-docs/concepts/data-layout.md` | none yet | carried |  |

### C120: Suggest Features from the specs, read-only

List candidate Features per milestone or slice, with dates only when the docs state them.

1.x skills: `crav1-ado-sync`. Status: `carried`. 11 functions.

| Function | 1.x skill | 1.x source | 2.0 home | Status | Note |
| --- | --- | --- | --- | --- | --- |
| Suggest Features is read-only: no `az` call, no work item, no spec or `work-item.md` edit | `crav1-ado-sync` | `crav1-ado-sync/branches/suggest-features/BRANCH.md` · 1.31.0 | none yet | carried |  |
| Reads landscape, repos, glossary, specs with plan, tasks and verify, research, sources, notes (including PR-note follow-up points) and each `work-item.md` | `crav1-ado-sync` | `crav1-ado-sync/branches/suggest-features/BRANCH.md` · 1.31.0 | none yet | carried |  |
| Stale research is shown as stale with the mark quoted and path named; the mark is never cleared | `crav1-ado-sync` | `crav1-ado-sync/branches/suggest-features/BRANCH.md` · 1.31.0 | none yet | carried |  |
| One candidate per dated milestone or slice; an undated spec with open work is one candidate | `crav1-ado-sync` | `crav1-ado-sync/branches/suggest-features/BRANCH.md` · 1.31.0 | none yet | carried |  |
| A spec with only open questions is one candidate marked `questions only (<slug>)` with the questions in the description | `crav1-ado-sync` | `crav1-ado-sync/branches/suggest-features/BRANCH.md` · 1.31.0 | none yet | carried |  |
| Items with no spec are candidates marked `no spec yet`; a note, source or research item cited by a spec belongs to that spec, and a note alone is not a candidate | `crav1-ado-sync` | `crav1-ado-sync/branches/suggest-features/BRANCH.md` · 1.31.0 | none yet | carried |  |
| A done or retired spec with nothing open is skipped; an unmerged work branch counts as open | `crav1-ado-sync` | `crav1-ado-sync/branches/suggest-features/BRANCH.md` · 1.64.0 | none yet | carried |  |
| Target date only when the docs state it, with file and heading; never inferred from sync, git or update dates | `crav1-ado-sync` | `crav1-ado-sync/branches/suggest-features/BRANCH.md` · 1.31.0 | none yet | carried |  |
| Shows an already-recorded id by matching the `work-item.md` label (several unmatched lines are named, not picked) or, for `no spec yet`, the landscape row by exact title; no Boards lookup | `crav1-ado-sync` | `crav1-ado-sync/branches/suggest-features/BRANCH.md` · 1.31.0 | none yet | carried |  |
| Output is a numbered table plus one block per row with fixed labels; dated rows first, undated in doc order unranked; open notes that informed nothing are listed after | `crav1-ado-sync` | `crav1-ado-sync/branches/suggest-features/BRANCH.md` · 1.31.0 | none yet | carried |  |
| Writes the list to a file only when asked, asking where when no path is named; empty list says so | `crav1-ado-sync` | `crav1-ado-sync/branches/suggest-features/BRANCH.md` · 1.31.0 | none yet | carried |  |

### C121: Push specs to Azure Boards as Features

Preview each Feature from the spec's acceptance checks, create or update it on a yes, and record its id.

1.x skills: `crav1-ado-sync`. Status: `carried`. 13 functions.

| Function | 1.x skill | 1.x source | 2.0 home | Status | Note |
| --- | --- | --- | --- | --- | --- |
| A spec across several homes gets one Feature per home, each previewed and sent on its own yes | `crav1-ado-sync` | `crav1-ado-sync/branches/push-features/BRANCH.md` · 1.50.0 | none yet | carried |  |
| Cross-home Features are linked `Related` in the same org, or mentioned in plain text across orgs | `crav1-ado-sync` | `crav1-ado-sync/branches/push-features/references/work-item-homes.md` · 1.50.0 | none yet | carried |  |
| Pick candidates on a card with real `All` and `None` options; only picked rows are previewed | `crav1-ado-sync` | `crav1-ado-sync/branches/push-features/BRANCH.md` · 1.31.0 | none yet | carried |  |
| Reads the Feature type's fields once; checks go to Acceptance Criteria when present, otherwise a numbered `Acceptance checks` list in the Description | `crav1-ado-sync` | `crav1-ado-sync/branches/push-features/references/azure-boards.md` · 1.33.0 | none yet | carried |  |
| Preview form: title, State New, default Area, value area Business, blank Iteration and Priority, target date, description, tags (slice name then code repos, never the specs repo) | `crav1-ado-sync` | `crav1-ado-sync/branches/push-features/BRANCH.md` · 1.31.0 | none yet | carried |  |
| Checks come only from the spec's acceptance checks; none are invented and tasks are not copied | `crav1-ado-sync` | `crav1-ado-sync/branches/push-features/BRANCH.md` · 1.31.0 | none yet | carried |  |
| Label is `Create` or `Update #<id>`; an update shows only differing fields and never resets State, Area, Iteration, Priority or Assigned To | `crav1-ado-sync` | `crav1-ado-sync/branches/push-features/BRANCH.md` · 1.31.0 | none yet | carried |  |
| Strips spec paths, source folders, spec references and kit names from everything sent; existing `AB#` commit mentions stay | `crav1-ado-sync` | `crav1-ado-sync/branches/push-features/BRANCH.md` · 1.31.0 | none yet | carried |  |
| Edits never happen in the preview; wording changes go through `crav1-add-to-spec` and the preview is rebuilt | `crav1-ado-sync` | `crav1-ado-sync/branches/push-features/BRANCH.md` · 1.31.0 | none yet | carried |  |
| Send card `Create` or `Update #<id>` for this one, `All reviewed`, `Skip this one`; nothing is sent without it | `crav1-ado-sync` | `crav1-ado-sync/branches/push-features/BRANCH.md` · 1.31.0 | none yet | carried |  |
| After a create appends `Work item: <id> — <label> (ADO: <org>/<project>)` to the spec's `work-item.md`; tags older lines; prints the line if the write fails | `crav1-ado-sync` | `crav1-ado-sync/branches/push-features/BRANCH.md` · 1.50.0 | none yet | carried |  |
| After a create for a spec-less item adds a row to `## No spec yet in ADO` in `landscape.md` (placeholder row replaced); a later spec covering it takes the id by exact title match, several fits ask | `crav1-ado-sync` | `crav1-ado-sync/branches/push-features/BRANCH.md` · 1.33.0 | none yet | carried |  |
| Push-features report lists created and updated items, `repos.md` cells written, duplicate warning, and `Run next` push-tasks when the spec has tasks | `crav1-ado-sync` | `crav1-ado-sync/branches/push-features/BRANCH.md` · 1.122.0 | none yet | carried |  |

### C122: Push tasks to Azure Boards as child items

Create or update one child item per task under its Feature, set only New and done states, and record the ids.

1.x skills: `crav1-ado-sync`. Status: `carried`. 12 functions.

| Function | 1.x skill | 1.x source | 2.0 home | Status | Note |
| --- | --- | --- | --- | --- | --- |
| Push tasks: offers only specs whose `work-item.md` records a Feature id; a spec without one names push-features; several ids ask which Feature | `crav1-ado-sync` | `crav1-ado-sync/branches/push-tasks/BRANCH.md` · 1.45.0 | none yet | carried |  |
| Each task goes to its repo's home with the Feature of that home as parent; no Feature there stops that task | `crav1-ado-sync` | `crav1-ado-sync/branches/push-tasks/BRANCH.md` · 1.50.0 | none yet | carried |  |
| Task in several homes is asked: split through `crav1-add-to-spec` or pick one home; task with no clear repo suggests the main repo | `crav1-ado-sync` | `crav1-ado-sync/branches/push-tasks/BRANCH.md` · 1.50.0 | none yet | carried |  |
| Lists every task numbered `T<n>` with `Update #<id>` for sent ones; pick with `All` and `None`; no `tasks.md` stops naming plan-from-spec | `crav1-ado-sync` | `crav1-ado-sync/branches/push-tasks/BRANCH.md` · 1.45.0 | none yet | carried |  |
| Child type asked once per home with a recommendation from the requirement backlog level; saved as `Azure Boards task type (<project>)` in `marks.md` | `crav1-ado-sync` | `crav1-ado-sync/branches/push-tasks/references/child-type.md` · 1.47.0 | none yet | carried |  |
| Done state read from the `Completed` category and saved as `Azure Boards task done state (<project>)`; none found means only New is sent | `crav1-ado-sync` | `crav1-ado-sync/branches/push-tasks/references/child-type.md` · 1.48.0 | none yet | carried |  |
| Task preview form: home, type, parent, fuller title, State, tags, owner, description with blockers, verify line as acceptance; paths, spec references and kit names stripped | `crav1-ado-sync` | `crav1-ado-sync/branches/push-tasks/BRANCH.md` · 1.45.0 | none yet | carried |  |
| Kit sets only New and the done state; never Active, Resolved or Reason; a ticked box is created as done | `crav1-ado-sync` | `crav1-ado-sync/branches/push-tasks/references/state.md` · 1.48.0 | none yet | carried |  |
| State update table uses `tasks.md` git history to offer `State: <current> to <done>` or `Reopen`; unexplained differences show both sides as a conflict and ask | `crav1-ado-sync` | `crav1-ado-sync/branches/push-tasks/references/state.md` · 1.48.0 | none yet | carried |  |
| Create with parent link; a failed link says it was created without a parent and offers retry of the link only; an update whose parent points elsewhere asks | `crav1-ado-sync` | `crav1-ado-sync/branches/push-tasks/references/child-items.md` · 1.45.0 | none yet | carried |  |
| After a create appends `Work item: <id> — task: T<n> <title> (ADO: ...)` to `work-item.md`; ids never go into `tasks.md` | `crav1-ado-sync` | `crav1-ado-sync/branches/push-tasks/BRANCH.md` · 1.45.0 | none yet | carried |  |
| Push-tasks ending: `Run next: nothing needed now.`, names written files and the duplicate warning, never names pull-tasks | `crav1-ado-sync` | `crav1-ado-sync/branches/push-tasks/BRANCH.md` · 1.122.0 | none yet | carried |  |

### C123: Read Boards changes back into specs and tasks

Show differences in tasks and Features since the push, keep or dismiss each, and post a reply comment on a yes.

1.x skills: `crav1-ado-sync`. Status: `carried`. 16 functions.

| Function | 1.x skill | 1.x source | 2.0 home | Status | Note |
| --- | --- | --- | --- | --- | --- |
| Pull tasks: pick a named slug, `All`, or a spec with task lines; a spec without them names push-tasks | `crav1-ado-sync` | `crav1-ado-sync/branches/pull-tasks/BRANCH.md` · 1.46.0 | none yet | carried |  |
| Reads each recorded task id in its own home; an id not found there is `moved or missing`; searching other projects needs a yes; no title matching | `crav1-ado-sync` | `crav1-ado-sync/branches/pull-tasks/BRANCH.md` · 1.50.0 | none yet | carried |  |
| Children of the Feature with no task line are listed as new under the Feature | `crav1-ado-sync` | `crav1-ado-sync/branches/pull-tasks/BRANCH.md` · 1.46.0 | none yet | carried |  |
| Shows only differences with date and who, or says the name is not in the history; a matching task says it matches | `crav1-ado-sync` | `crav1-ado-sync/branches/pull-tasks/BRANCH.md` · 1.46.0 | none yet | carried |  |
| Keep or dismiss each difference in one batch call, `yes` keeps recommendations; dismissals are not stored; kept change goes through `crav1-add-to-spec` quoted `From ADO <date>. <who>.` | `crav1-ado-sync` | `crav1-ado-sync/branches/pull-tasks/BRANCH.md` · 1.70.0 | none yet | carried |  |
| Done in Boards with an open box asks to tick; reopened with a ticked box asks to untick; in-progress states are not differences | `crav1-ado-sync` | `crav1-ado-sync/branches/pull-tasks/BRANCH.md` · 1.48.0 | none yet | carried |  |
| A new child is added as a task on yes with the next `T<n>` and a `work-item.md` line | `crav1-ado-sync` | `crav1-ado-sync/branches/pull-tasks/BRANCH.md` · 1.46.0 | none yet | carried |  |
| Reply comment card `Post (Recommended)` or `Skip`, text editable; posts only on yes after stripping; no spec answer offers an open question | `crav1-ado-sync` | `crav1-ado-sync/branches/pull-tasks/BRANCH.md` · 1.46.0 | none yet | carried |  |
| Pull spec changes: reads named ids, or every Feature id in `work-item.md` files and the `No spec yet` table; empty set stops, no title search | `crav1-ado-sync` | `crav1-ado-sync/branches/pull-spec-changes/BRANCH.md` · 1.31.0 | none yet | carried |  |
| Reads State, Priority, Target Date, Iteration, Assigned To, comments and history (comments call uses api `7.1-preview`, never `.4`); compares them and the checks, read from Acceptance Criteria or the Description list by field presence, HTML stripped | `crav1-ado-sync` | `crav1-ado-sync/branches/pull-spec-changes/BRANCH.md` · 1.33.0 | none yet | carried |  |
| A `no spec yet` Feature shows what Boards holds and suggests `crav1-spark-to-spec` (or ideas or bundle); no slug or spec is written | `crav1-ado-sync` | `crav1-ado-sync/branches/pull-spec-changes/BRANCH.md` · 1.31.0 | none yet | carried |  |
| Keep or dismiss each Feature difference in one batch; kept change goes to the spec quoted `From ADO <date>. <who>.` | `crav1-ado-sync` | `crav1-ado-sync/branches/pull-spec-changes/BRANCH.md` · 1.70.0 | none yet | carried |  |
| An answer given during the run goes into the spec first, quoted `From the user <date>. Answer to the ADO question.`, before any comment | `crav1-ado-sync` | `crav1-ado-sync/branches/pull-spec-changes/BRANCH.md` · 1.31.0 | none yet | carried |  |
| Reply comment `Post comment on Feature <id>: <text>` card; posted only on yes; no spec answer offers an open question with the `From ADO` label | `crav1-ado-sync` | `crav1-ado-sync/branches/pull-spec-changes/BRANCH.md` · 1.31.0 | none yet | carried |  |
| Pull branches never create or update work items or write a field back, only post an accepted comment; ending is `Run next: nothing needed now.` plus an Uncommitted line when a file changed | `crav1-ado-sync` | `crav1-ado-sync/branches/pull-spec-changes/BRANCH.md` · 1.122.0 | none yet | carried |  |
| Work item comments show the exact text before a post | `crav1-ado-sync` | `crav1-docs/reference/write-destinations.md` · 1.220.0 | none yet | carried |  |

### C124: Read a cloud host's resources, list and show only

Run only when the host is named, use the Azure, AWS or Google Cloud reader, stop on missing CLI or login, and never print secrets.

1.x skills: `crav1-read-environment`. Status: `partial`. 18 functions.

| Function | 1.x skill | 1.x source | 2.0 home | Status | Note |
| --- | --- | --- | --- | --- | --- |
| Listed as one of six startup options; naming the list runs nothing and starts no lane | `crav1-read-environment` | `crav1-read-environment/SKILL.md` · 1.13.0 | none yet | carried |  |
| Runs only when the user names the host in the message; the host is never guessed | `crav1-read-environment` | `crav1-read-environment/SKILL.md` · 1.14.0 | none yet | carried |  |
| No host named: stops and asks with a card `Azure`, `Google Cloud`, `AWS`, `I will name the host` | `crav1-read-environment` | `crav1-read-environment/SKILL.md` · 1.14.0 | none yet | carried |  |
| An environment word alone is not a host; stops and asks for the host | `crav1-read-environment` | `crav1-read-environment/SKILL.md` · 1.18.0 | none yet | carried |  |
| Host plus a non-prod word (for example Azure dev) says once the pass reads every non-prod environment | `crav1-read-environment` | `crav1-read-environment/SKILL.md` · 1.18.0 | none yet | carried |  |
| The user never picks dev or test or names the subscription, account or project | `crav1-read-environment` | `crav1-read-environment/SKILL.md` · 1.18.0 | none yet | carried |  |
| A host with no reader stops; GitHub, CI, Azure DevOps and Azure Pipelines are refused and not treated as Azure | `crav1-read-environment` | `crav1-read-environment/references/reader.md` · 1.14.0 | none yet | carried |  |
| Azure reader: lists resources with `az` for every visible subscription, no environment filter in the query | `crav1-read-environment` | `crav1-read-environment/references/azure.md` · 1.13.0 | none yet | carried |  |
| AWS reader: searches the account-wide aggregator view, groups and tags; one region is not the account | `crav1-read-environment` | `crav1-read-environment/references/aws.md` · 1.14.0 | none yet | carried |  |
| Google Cloud reader: asset search per visible project with paging, no environment query | `crav1-read-environment` | `crav1-read-environment/references/google-cloud.md` · 1.14.0 | none yet | carried |  |
| AWS with no aggregator view stops and says the whole account cannot be read | `crav1-read-environment` | `crav1-read-environment/references/aws.md` · 1.14.0 | none yet | carried |  |
| Google Cloud project whose asset search cannot run stops the read; the project is not skipped or called empty | `crav1-read-environment` | `crav1-read-environment/references/google-cloud.md` · 1.14.0 | none yet | carried |  |
| Missing CLI (`az`, `aws`, `gcloud`) stops before any list, names it and its install page; never installs | `crav1-read-environment` | `crav1-read-environment/references/reader.md` · 1.18.0 | none yet | carried |  |
| Missing login stops and names the login command per host; never logs in | `crav1-read-environment` | `crav1-read-environment/references/reader.md` · 1.18.0 | `v2/crav1_2/env.py` | ported (test_env_read.py::ReadInside::test_signed_out_says_so_and_writes_nothing) | one line per host that is signed out; nothing is written; the ending names `az login` and `gh auth login` |
| Both CLI and login missing names only the CLI | `crav1-read-environment` | `crav1-read-environment/references/reader.md` · 1.18.0 | none yet | carried |  |
| A failed resource list stops the read; a failed optional evidence command only removes that evidence | `crav1-read-environment` | `crav1-read-environment/references/reader.md` · 1.18.0 | none yet | carried |  |
| Cloud commands are list and show only; no create, update, delete, deploy, start, stop or set | `crav1-read-environment` | `crav1-read-environment/SKILL.md` · 1.13.0 | `v2/crav1_2/host_read.py` | ported (test_env_read.py::AllowList::test_secret_reads_refused_by_allow_list) | `READ_ONLY` gains `az account show` and `az group list` only; a write form is refused before anything starts |
| Never prints a secret value, key, password, connection string or payload | `crav1-read-environment` | `crav1-read-environment/SKILL.md` · 1.13.0 | `v2/crav1_2/host_read.py` | ported (test_env_read.py::AllowList::test_secret_reads_refused_by_allow_list) | every listing asks for names alone; a key vault, app settings, storage keys or a variable group is refused even under an allowed prefix |

### C125: Never read production data

Stop on a prod word, read pre-prod, shared and prod-only resources for shape only after one yes, and never open production data.

1.x skills: `crav1-read-environment`, `crav1-docs`. Status: `partial`. 14 functions.

| Function | 1.x skill | 1.x source | 2.0 home | Status | Note |
| --- | --- | --- | --- | --- | --- |
| Naming production, prod, or live stops the environment read | `crav1-docs` | `crav1-docs/reference/standing-rules.md` | none yet | carried |  |
| Production data is never read; pre-prod, shared-with-prod and prod-only resources are shape and connections only, after one yes | `crav1-docs` | `crav1-docs/reference/standing-rules.md` | `v2/crav1_2/env.py` | carried | partial: `env read` reads names only and the guard stops every production name before any data read (`guarded_read`); the shape read after one yes comes with the live reads (alpha.41) |
| Naming production, prod or live stops the read and lists no resource, even beside a non-prod word | `crav1-read-environment` | `crav1-read-environment/SKILL.md` · 1.18.0 | none yet | carried |  |
| Group suggestion card: `Accept every suggestion`, `Accept none`, `I will edit this list`; accepted lines say `marked by the user, suggested by group` | `crav1-read-environment` | `crav1-read-environment/references/grouping.md` · 1.18.0 | none yet | carried |  |
| A group is suggested only when every marked sibling agrees on one class; none on Google Cloud | `crav1-read-environment` | `crav1-read-environment/references/grouping.md` · 1.18.0 | none yet | carried |  |
| Leftovers card for unmarked resources: `Leave every unmarked resource unread and continue`, `Stop the read`, `I'll mark these myself` | `crav1-read-environment` | `crav1-read-environment/references/grouping.md` · 1.18.0 | none yet | carried |  |
| `I'll mark these myself` takes an environment per resource or per group and writes `marked by the user` lines | `crav1-read-environment` | `crav1-read-environment/references/grouping.md` · 1.18.0 | none yet | carried |  |
| Stopping at leftovers skips shape, look inside and sections; already confirmed marks stay | `crav1-read-environment` | `crav1-read-environment/references/grouping.md` · 1.18.0 | none yet | carried |  |
| One yes or no card for pre-prod, shared and prod-only together: read for shape and connections only | `crav1-read-environment` | `crav1-read-environment/references/grouping.md` · 1.22.0 | none yet | carried |  |
| A no lists those resources as not read; a declined prod-only resource stays in Skipped | `crav1-read-environment` | `crav1-read-environment/references/grouping.md` · 1.22.0 | none yet | carried |  |
| Shape means names, types, setting keys, routes, timers, links and secret names; values shown only for resource ids or hostnames | `crav1-read-environment` | `crav1-read-environment/references/grouping.md` · 1.22.0 | none yet | carried |  |
| Shared line is labelled `shared with prod` and shows both sources | `crav1-read-environment` | `crav1-read-environment/references/marks.md` · 1.18.0 | none yet | carried |  |
| Prod-only line says `Seen in <host> prod.`, `prod only` and `Shape and connections only.` | `crav1-read-environment` | `crav1-read-environment/references/sections.md` · 1.22.0 | none yet | carried |  |
| Production data, rows and blobs are never read | `crav1-read-environment` | `crav1-read-environment/SKILL.md` · 1.13.0 | `v2/crav1_2/env.py` | ported (test_env_read.py::ReadInside::test_resource_group_named_prod_stops_before_data_read) | a production name is marked and nothing past it is read; `guarded_read` refuses before the read starts (test_env_guard.py::GuardTest::test_prod_token_stops_before_data_read) |

### C126: Mark which environment each resource belongs to

Mark from names, groups, tags, marks lines and evidence, with whole-word environment tokens and prod-wins rules.

1.x skills: `crav1-read-environment`, `crav1-docs`. Status: `partial`. 17 functions.

| Function | 1.x skill | 1.x source | 2.0 home | Status | Note |
| --- | --- | --- | --- | --- | --- |
| Environment marks line: four fields `resource \| group \| environment \| source` in `docs/environments/marks.md` | `crav1-docs` | `crav1-docs/environments-marks.md` | none yet | carried |  |
| Environment words and aliases (dev, test, stage, uat, pre-prod, prod, live); `#` lines ignored | `crav1-docs` | `crav1-docs/environments-marks.md` | none yet | carried |  |
| Who writes a mark: user group suggestion, user mark, confirmed pipeline stage; existing lines never rewritten | `crav1-docs` | `crav1-docs/environments-marks.md` | none yet | carried |  |
| Azure Boards task type and done-state lines appended once per project | `crav1-docs` | `crav1-docs/environments-marks.md` | none yet | carried |  |
| Marks come from name, group, tag, then a matching line in `docs/environments/marks.md`; neighbours and regions give none | `crav1-read-environment` | `crav1-read-environment/references/marks.md` · 1.18.0 | none yet | carried |  |
| Whole-word token table maps dev, test, stage, uat, qa, preprod, prod and live (`device` is not dev) | `crav1-read-environment` | `crav1-read-environment/references/marks.md` · 1.18.0 | `v2/crav1_2/env.py`, `v2/crav1_2/ship_release.py` | ported (test_env_guard.py::GuardTest::test_whole_word_only) | tokens split on `-`, `_`, `.`, `/` and spaces (`product-api` is not prod); the chain ranks in test_ship_release.py::RankRule::test_names_rank_before_order |
| `pre-prod` splits to the pair `pre` then `prod` and is pre-prod; `pre-production` and `prod-pre` are production | `crav1-read-environment` | `crav1-read-environment/references/marks.md` · 1.18.0 | none yet | carried |  |
| Inside one source a production token wins over a non-prod token | `crav1-read-environment` | `crav1-read-environment/references/marks.md` · 1.18.0 | `v2/crav1_2/env.py` | ported (test_env_guard.py::GuardTest::test_prod_wins_over_test) |  |
| Across sources a resource is prod-only, shared with prod, pre-prod, taken or unmarked | `crav1-read-environment` | `crav1-read-environment/references/marks.md` · 1.22.0 | none yet | carried |  |
| Prod-only means only production marks and no non-prod twin; a similar name elsewhere is not a twin | `crav1-read-environment` | `crav1-read-environment/references/marks.md` · 1.22.0 | none yet | carried |  |
| AWS name is the ARN's last segment and the group is a resource group; Google Cloud has no group | `crav1-read-environment` | `crav1-read-environment/references/aws.md` · 1.14.0 | none yet | carried |  |
| Tags are fetched with a tags-only call when the list omits them; other properties of unmarked resources stay unread | `crav1-read-environment` | `crav1-read-environment/references/azure.md` · 1.18.0 | none yet | carried |  |
| Reads `marks.md` lines: four fields, blank and `#` lines ignored, unparsable or ambiguous lines listed as not used | `crav1-read-environment` | `crav1-read-environment/references/marks.md` · 1.18.0 | none yet | carried |  |
| Evidence 1: a connection from a taken resource (id, hostname, endpoint, VNet or subnet) marks an unmarked one | `crav1-read-environment` | `crav1-read-environment/references/evidence.md` · 1.18.0 | none yet | carried |  |
| Evidence 2: deployment, stack or Deployment Manager name carrying an environment token | `crav1-read-environment` | `crav1-read-environment/references/evidence.md` · 1.18.0 | none yet | carried |  |
| Evidence 3: Bicep, ARM or Terraform in a checked-out repo creating the resource per environment | `crav1-read-environment` | `crav1-read-environment/references/evidence.md` · 1.18.0 | none yet | carried |  |
| Evidence is tried strongest first; a weaker kind saying production makes the resource shared; sources are cited on the line | `crav1-read-environment` | `crav1-read-environment/references/evidence.md` · 1.18.0 | none yet | carried |  |

### C127: Look inside databases and storage for structure only

After a yes, read schemas and storage layout with existing identity, never rows, blobs, counts or keys.

1.x skills: `crav1-read-environment`. Status: `carried`. 19 functions.

| Function | 1.x skill | 1.x source | 2.0 home | Status | Note |
| --- | --- | --- | --- | --- | --- |
| Look inside runs after the shape question and before sections; skipped when leftovers stopped the read | `crav1-read-environment` | `crav1-read-environment/references/look-inside.md` · 1.20.0 | none yet | carried |  |
| SQL and storage reader questions are asked together in one call; a no leaves the resource unopened | `crav1-read-environment` | `crav1-read-environment/references/look-inside.md` · 1.70.0 | none yet | carried |  |
| No clear database environment: says `There are no clear database environments.` and asks if environments share one database (`Yes`, `No`, `Not sure`) | `crav1-read-environment` | `crav1-read-environment/references/sql.md` · 1.20.0 | none yet | carried |  |
| Access check before the SQL question says login, network access and tool as present or missing, management plane only | `crav1-read-environment` | `crav1-read-environment/references/sql.md` · 1.20.0 | none yet | carried |  |
| SQL question: `Yes. Read schema, names, and structure.` or `No. Do not open the database.` | `crav1-read-environment` | `crav1-read-environment/references/sql.md` · 1.20.0 | none yet | carried |  |
| SQL scope covers Azure SQL family, Postgres, MySQL, RDS, Aurora and Cloud SQL; skips Cosmos, Spanner, DynamoDB and system databases | `crav1-read-environment` | `crav1-read-environment/references/sql.md` · 1.20.0 | none yet | carried |  |
| SQL metadata read: schemas, tables, views, columns, keys, procedures, functions, with fixed catalog queries only | `crav1-read-environment` | `crav1-read-environment/references/sql.md` · 1.20.0 | none yet | carried |  |
| SQL never reads a row, counts rows or prints procedure, trigger or job command text | `crav1-read-environment` | `crav1-read-environment/references/sql.md` · 1.20.0 | none yet | carried |  |
| SQL connects with existing identity only (`sqlcmd -G`, IAM token for `psql` and `mysql`); no password; tool missing is named | `crav1-read-environment` | `crav1-read-environment/references/sql.md` · 1.20.0 | none yet | carried |  |
| SQL jobs and triggers are connections (source, target, schedule) read from `msdb`, `cron.job` or MySQL events | `crav1-read-environment` | `crav1-read-environment/references/sql.md` · 1.20.0 | none yet | carried |  |
| Storage question: `Yes. Read structure only.` or `No. Do not open storage.`, after an access check of management and data plane | `crav1-read-environment` | `crav1-read-environment/references/storage.md` · 1.20.0 | none yet | carried |  |
| Storage structure: containers, shares, queues, tables, prefixes to depth 2 (max 100), access, lifecycle, versioning, soft delete | `crav1-read-environment` | `crav1-read-environment/references/storage.md` · 1.20.0 | none yet | carried |  |
| Storage never reads a blob or reports a file count or size; file entries are discarded | `crav1-read-environment` | `crav1-read-environment/references/storage.md` · 1.20.0 | none yet | carried |  |
| Azure storage uses login auth only, never key, SAS or connection string; a missing data-plane role is named | `crav1-read-environment` | `crav1-read-environment/references/storage.md` · 1.20.0 | none yet | carried |  |
| AWS S3 and Google Cloud bucket readers use bounded list calls; no queue, share or table is invented | `crav1-read-environment` | `crav1-read-environment/references/storage.md` · 1.20.0 | none yet | carried |  |
| Storage triggers (Event Grid, function blob trigger, Data Factory event, bucket notifications) are listed as connections | `crav1-read-environment` | `crav1-read-environment/references/storage.md` · 1.20.0 | none yet | carried |  |
| Production databases and storage are never opened, even after a prod-only yes; pre-prod and shared follow the earlier yes | `crav1-read-environment` | `crav1-read-environment/references/look-inside.md` · 1.20.0 | none yet | carried |  |
| Missing look-inside access stops that reader and names the gap; no tool install, login, role, firewall rule, SAS or key is created | `crav1-read-environment` | `crav1-read-environment/references/look-inside.md` · 1.20.0 | none yet | carried |  |
| Schema, table, container or prefix names show an environment only by whole-word token and are cited, never written to `marks.md` | `crav1-read-environment` | `crav1-read-environment/references/look-inside.md` · 1.20.0 | none yet | carried |  |

### C128: Confirm what the environment shows and hand it on

Show Skipped, Seen, Links, System, Architecture, Match and Left out sections, confirm each, and hand lines to the skill that owns them.

1.x skills: `crav1-read-environment`. Status: `carried`. 20 functions.

| Function | 1.x skill | 1.x source | 2.0 home | Status | Note |
| --- | --- | --- | --- | --- | --- |
| Sections shown in fixed order: Skipped, Seen, Links, System, Architecture, Match, Left out; every item listed | `crav1-read-environment` | `crav1-read-environment/references/sections.md` · 1.18.0 | none yet | carried |  |
| Skipped section lists every unread production resource with its mark; card `Keep every resource in this section skipped` or `Nothing was skipped` | `crav1-read-environment` | `crav1-read-environment/references/sections.md` · 1.18.0 | none yet | carried |  |
| Seen section cites resource id, name, group and sources with `Seen in <host> <environment>.`; card `These are seen in these environments`, `None of this section` | `crav1-read-environment` | `crav1-read-environment/references/sections.md` · 1.18.0 | none yet | carried |  |
| Links section shows only connections the environment shows (fields, triggers); card `The environment shows every connection in this section` or `No connection is shown` | `crav1-read-environment` | `crav1-read-environment/references/sections.md` · 1.18.0 | none yet | carried |  |
| Trigger definitions are shown without payload or secret; Azure kinds are Event Grid, function bindings, Data Factory, Logic App, Service Bus and Event Hub | `crav1-read-environment` | `crav1-read-environment/references/azure.md` · 1.18.0 | none yet | carried |  |
| AWS triggers are EventBridge rules, S3 notifications and Lambda event source mappings | `crav1-read-environment` | `crav1-read-environment/references/aws.md` · 1.18.0 | none yet | carried |  |
| Google Cloud triggers are Pub/Sub subscriptions, Scheduler jobs, Eventarc triggers and function event triggers | `crav1-read-environment` | `crav1-read-environment/references/google-cloud.md` · 1.18.0 | none yet | carried |  |
| System, Architecture and Match sections each offer `Add every new line`, `Add none`, `I will edit this section`, with missing-folder, missing-file, no-slice and already-current variants | `crav1-read-environment` | `crav1-read-environment/references/sections.md` · 1.18.0 | none yet | carried |  |
| Left out section lists `docs/architecture/left-out.md` lines the environment now shows; card `Take every shown line off left-out.md`, `Take none off` | `crav1-read-environment` | `crav1-read-environment/references/sections.md` · 1.19.0 | none yet | carried |  |
| Every section's question is asked in one call, one question per section | `crav1-read-environment` | `crav1-read-environment/references/sections.md` · 1.70.0 | none yet | carried |  |
| `I will edit this section` waits for the edited section; struck lines stay out and added unread resources or links stay out | `crav1-read-environment` | `crav1-read-environment/references/sections.md` · 1.18.0 | none yet | carried |  |
| A fact already in its destination file is marked already written and not added again | `crav1-read-environment` | `crav1-read-environment/references/sections.md` · 1.18.0 | none yet | carried |  |
| Appends only user-confirmed lines to `docs/environments/marks.md`; creates it after the first confirmed mark; never rewrites or duplicates a line | `crav1-read-environment` | `crav1-read-environment/references/marks.md` · 1.18.0 | none yet | carried | decision 19: the skill text stands, read-environment writes only `marks.md`; promotion lines come from C129; the 1.x reference page is queued for a fix (see Queued 1.x fixes) |
| System lines handed to `crav1-refresh-system-notes` after confirmation; writes nothing when `docs/system/` is missing | `crav1-read-environment` | `crav1-read-environment/references/sections.md` · 1.134.0 | none yet | carried |  |
| Architecture lines and left-out removals handed to `crav1-existing-to-specs`; spec never created from the environment | `crav1-read-environment` | `crav1-read-environment/references/sections.md` · 1.134.0 | none yet | carried |  |
| Match facts handed to `crav1-add-to-spec` only on a slice Match already owns; no slug created | `crav1-read-environment` | `crav1-read-environment/references/sections.md` · 1.134.0 | none yet | carried |  |
| Skill itself writes no `docs/system`, architecture spec, feature spec or `left-out.md`; facts are seen in an environment, not shown by code | `crav1-read-environment` | `crav1-read-environment/SKILL.md` · 1.13.0 | none yet | carried |  |
| Stop report lists host, reader, counts (seen, shape only, skipped, not read, connections, databases and storage opened) and files written | `crav1-read-environment` | `crav1-read-environment/references/after.md` · 1.13.0 | none yet | carried |  |
| Declined prod-only counts in skipped and in not read; a production database left closed says not opened | `crav1-read-environment` | `crav1-read-environment/references/after.md` · 1.22.0 | none yet | carried |  |
| Ending is `Run next: nothing needed now.` plus an Uncommitted line when a file changed; never commits or starts Specify, Plan or Build | `crav1-read-environment` | `crav1-read-environment/references/after.md` · 1.122.0 | none yet | carried |  |

### C129: Map pipeline stages to environments, read-only

Read Azure DevOps pipeline definitions, propose an environment mark per deployed resource and promotion lines per branch, and append them on a yes.

1.x skills: `crav1-map-pipeline-environments`. Status: `partial`. 36 functions.

| Function | 1.x skill | 1.x source | 2.0 home | Status | Note |
| --- | --- | --- | --- | --- | --- |
| Later skill, not a starter option; cross-cutting and starts no lane | `crav1-map-pipeline-environments` | `crav1-map-pipeline-environments/SKILL.md` · 1.18.0 | none yet | carried |  |
| User names Azure DevOps, org and project; org and project may come from a `dev.azure.com` or `visualstudio.com` URL | `crav1-map-pipeline-environments` | `crav1-map-pipeline-environments/SKILL.md` · 1.19.0 | none yet | carried |  |
| Optional pipeline name reads that one pipeline; no name reads every pipeline in the project | `crav1-map-pipeline-environments` | `crav1-map-pipeline-environments/SKILL.md` · 1.19.0 | none yet | carried |  |
| No host named: card `Azure DevOps` or `I will name the host`; a host that is not Azure DevOps stops | `crav1-map-pipeline-environments` | `crav1-map-pipeline-environments/references/start.md` · 1.86.5 | none yet | carried |  |
| Org missing stops with card `I will name the org`; never read from `az devops configure` or the git remote | `crav1-map-pipeline-environments` | `crav1-map-pipeline-environments/references/start.md` · 1.86.5 | none yet | carried |  |
| Project missing: lists every project of the org as options plus `I will name the project` | `crav1-map-pipeline-environments` | `crav1-map-pipeline-environments/references/start.md` · 1.86.5 | none yet | carried |  |
| A named pipeline that matches nothing lists every pipeline with its kind; a similar name is not a match; duplicates list with ids | `crav1-map-pipeline-environments` | `crav1-map-pipeline-environments/references/start.md` · 1.86.5 | none yet | carried |  |
| CLI checks in order: `az` missing, `azure-devops` extension missing, no login, Azure DevOps rejects the login; never installs or logs in | `crav1-map-pipeline-environments` | `crav1-map-pipeline-environments/references/cli.md` · 1.19.0 | none yet | carried |  |
| Uses `az pipelines` and `az devops` list and show only, `--detect false` on every call; GET only for `devops invoke` | `crav1-map-pipeline-environments` | `crav1-map-pipeline-environments/references/azure-devops.md` · 1.19.0 | none yet | carried |  |
| Never runs, queues, edits, approves or triggers a pipeline; never reads builds, logs, boards or artifacts | `crav1-map-pipeline-environments` | `crav1-map-pipeline-environments/SKILL.md` · 1.18.0 | none yet | carried |  |
| Reads YAML pipelines, classic release stages and classic build definitions; follows `template:` and `extends:` files only | `crav1-map-pipeline-environments` | `crav1-map-pipeline-environments/SKILL.md` · 1.18.0 | `v2/crav1_2/pipeline_map.py` | carried | partial: `env map` reads the YAML pipelines in the repo (GitHub workflows and `azure-pipelines*.yml`) and follows `template:`, `extends:` and local reusable workflows (test_env_map.py::MapInside::test_unresolved_template_listed_not_guessed); classic definitions on the host are not read |
| A missing template means that part is not read and says so; no clone, no other repo files | `crav1-map-pipeline-environments` | `crav1-map-pipeline-environments/SKILL.md` · 1.18.0 | none yet | carried |  |
| Does not read cloud resources; a stage named production is still read as a definition | `crav1-map-pipeline-environments` | `crav1-map-pipeline-environments/SKILL.md` · 1.18.0 | `v2/crav1_2/env.py` | ported (test_env_map.py::MapInside::test_pipeline_with_two_environments_writes_two_lines) | `env map` reads no host at all |
| Stage name gives the environment with the same whole-word table as `crav1-read-environment`; displayName first | `crav1-map-pipeline-environments` | `crav1-map-pipeline-environments/references/naming.md` · 1.18.0 | none yet | carried |  |
| Job or slot names are not the stage name; deployment job `environment:` that disagrees with the stage makes the resource unclear | `crav1-map-pipeline-environments` | `crav1-map-pipeline-environments/references/naming.md` · 1.18.0 | none yet | carried |  |
| Deploy tasks table maps `AzureWebApp`, `AzureFunctionApp`, ARM, container app, static web app and SQL dacpac inputs to resource, group and service connection | `crav1-map-pipeline-environments` | `crav1-map-pipeline-environments/references/azure-devops.md` · 1.19.0 | none yet | carried |  |
| Marks only the resource a deploy step names; a group-only deploy marks nothing and is listed as context | `crav1-map-pipeline-environments` | `crav1-map-pipeline-environments/references/targets.md` · 1.18.0 | none yet | carried |  |
| Records the service connection's subscription id and name as item context, never a fifth marks field or secret | `crav1-map-pipeline-environments` | `crav1-map-pipeline-environments/references/targets.md` · 1.19.0 | none yet | carried |  |
| Follows only plain variables (YAML, parameter defaults, non-secret variable groups); secret, Key Vault, runtime or cyclic ones are unclear | `crav1-map-pipeline-environments` | `crav1-map-pipeline-environments/references/azure-devops.md` · 1.19.0 | `v2/crav1_2/pipeline_map.py` | ported (test_env_map.py::MapInside::test_unresolved_template_listed_not_guessed) | a passed parameter, `with:` input or declared default fills a value; anything else (`${{ }}`, `$( )`, `$[ ]`) is listed as unresolved, as written; variable groups are not read |
| Inline script targets count only as plain values; `scriptPath` files and Bicep, ARM, Terraform files are not opened | `crav1-map-pipeline-environments` | `crav1-map-pipeline-environments/references/targets.md` · 1.19.0 | none yet | carried |  |
| Id and name are the same resource only on matching last segment and group; otherwise listed separately and not merged | `crav1-map-pipeline-environments` | `crav1-map-pipeline-environments/references/targets.md` · 1.18.0 | none yet | carried |  |
| Case One environment: one proposed line per stage, even when non-prod words differ | `crav1-map-pipeline-environments` | `crav1-map-pipeline-environments/references/naming.md` · 1.18.0 | none yet | carried |  |
| Case Shared: a resource deployed to non-prod and production stages gets one line per stage and no `shared` word | `crav1-map-pipeline-environments` | `crav1-map-pipeline-environments/references/naming.md` · 1.18.0 | none yet | carried |  |
| Case Unclear: stage without a token, disagreement or unresolved variable gets no proposed mark and a reason | `crav1-map-pipeline-environments` | `crav1-map-pipeline-environments/references/naming.md` · 1.18.0 | none yet | carried |  |
| Section cards `Append every proposed line in this section`, `Append none of this section`, `I will edit this section`, with empty-section variants | `crav1-map-pipeline-environments` | `crav1-map-pipeline-environments/references/sections.md` · 1.86.5 | none yet | carried |  |
| Unclear section card `Leave every resource in this section unmarked`; an unclear confirm writes no line | `crav1-map-pipeline-environments` | `crav1-map-pipeline-environments/references/sections.md` · 1.86.5 | none yet | carried |  |
| All sections shown together and asked in one call, one question per section | `crav1-map-pipeline-environments` | `crav1-map-pipeline-environments/SKILL.md` · 1.70.0 | none yet | carried |  |
| Appends `marks.md` lines `<resource> \| <group> \| <env> \| pipeline <name>, stage <stage>`; creates the file after the first confirmed line | `crav1-map-pipeline-environments` | `crav1-map-pipeline-environments/references/marks.md` · 1.18.0 | none yet | carried |  |
| Skips a line that already exists (same resource, same environment word); never rewrites an existing line | `crav1-map-pipeline-environments` | `crav1-map-pipeline-environments/references/marks.md` · 1.18.0 | none yet | carried |  |
| A disagreeing existing line is shown and kept; the append adds the new line and says the next read treats it as shared | `crav1-map-pipeline-environments` | `crav1-map-pipeline-environments/references/marks.md` · 1.18.0 | none yet | carried |  |
| Branches section proposes `promotion.md` lines from `trigger:` branch lists, stage `Build.SourceBranch` conditions, classic artifact filters and tag patterns | `crav1-map-pipeline-environments` | `crav1-map-pipeline-environments/references/azure-devops.md` · 1.69.0 | `v2/crav1_2/pipeline_map.py` | carried | partial: `env map` appends `promotion.lined` events from trigger branch lists, stage and job conditions on a branch, and tag patterns (test_env_map.py::MapInside::test_pipeline_with_two_environments_writes_two_lines); classic artifact filters are not read |
| `promotion.md` line shape `<repo> \| <branch or tag pattern> \| <env> \| pipeline <name>, stage <stage>`; excluded branches and unresolved expressions get no line | `crav1-map-pipeline-environments` | `crav1-map-pipeline-environments/references/branches.md` · 1.69.0 | none yet | carried |  |
| Branches section cards `Append every proposed line` and `No pipeline names a branch`; file created only after a confirmed line | `crav1-map-pipeline-environments` | `crav1-map-pipeline-environments/references/sections.md` · 1.69.0 | none yet | carried |  |
| Writes nothing else: no `docs/system`, architecture spec, feature spec or `left-out.md` | `crav1-map-pipeline-environments` | `crav1-map-pipeline-environments/SKILL.md` · 1.18.0 | none yet | carried |  |
| Report lists org, project, pipelines read with kind, counts and whether `marks.md` and `promotion.md` changed | `crav1-map-pipeline-environments` | `crav1-map-pipeline-environments/SKILL.md` · 1.69.0 | none yet | carried |  |
| Ending names `/crav1-read-environment` with the reason that the pipeline read is not a host read, and does not run it; adds Uncommitted line | `crav1-map-pipeline-environments` | `crav1-map-pipeline-environments/SKILL.md` · 1.122.0 | none yet | carried |  |

### C130: Show how far a branch has been promoted through environments

Read `promotion.md` to report which environments a branch has reached, with an optional check of the latest pipeline runs.

1.x skills: `crav1-docs`, `crav1-verify-build-against-spec`, `crav1-help`, `crav1-merge-pr`, `crav1-tasks-ready-to-build`, `crav1-add-to-spec`. Status: `partial`. 14 functions.

| Function | 1.x skill | 1.x source | 2.0 home | Status | Note |
| --- | --- | --- | --- | --- | --- |
| Promotion line from `docs/environments/promotion.md`: branch reach per environment, with optional `pipeline-runs` check | `crav1-add-to-spec` | `crav1-add-to-spec/references/branches.md` · 1.69.0 | `v2/crav1_2/env.py` | ported (test_ship_release.py::GitHubInside::test_show_promotion_says_where_the_branch_stands) | `ship promotion <branch>` (show-promotion) reads the folded promotion lines, not the 1.x file, and always reads the latest runs |
| Promotion lines in `docs/environments/promotion.md`: repo, branch pattern or tag, environment, source | `crav1-docs` | `crav1-docs/environments-promotion.md` · 1.69.0 | none yet | carried |  |
| Promotion chain (dev, test, stage, pre-prod, prod, `(after X)`) and the `Promotion:` status line; branch reach, never "deployed to" | `crav1-docs` | `crav1-docs/environments-promotion.md` · 1.69.0 | none yet | carried |  |
| Release branches and tags in promotion; `not back on <base>` for a release fix | `crav1-docs` | `crav1-docs/environments-promotion.md` | none yet | carried |  |
| Word `pipeline-runs` checks the latest Azure DevOps runs; headless without it says `Pipeline runs not checked` | `crav1-docs` | `crav1-docs/environments-promotion.md` | `v2/crav1_2/host_read.py` | carried | partial: `ci-status branch <name>` reads the latest Azure DevOps pipeline runs (and GitHub workflow runs) for a branch, read-only (test_host_read.py::Recorded::test_azure_branch_runs, ::Recorded::test_github_branch_runs_keep_the_latest_per_workflow); not tied to a promotion line, no `pipeline-runs` word and no `Pipeline runs not checked` line |
| Status `Promotion:` line from `docs/environments/promotion.md`, branch reach only | `crav1-help` | `crav1-help/references/status.md` · 1.69.0 | none yet | carried |  |
| Choice word `pipeline-runs` (card Check pipeline runs / No) checks the latest Azure DevOps runs; headless says `Pipeline runs not checked` | `crav1-help` | `crav1-help/references/status.md` · 1.69.0 | none yet | carried |  |
| `pipeline-runs` checks the latest Azure DevOps pipeline runs behind the Promotion line without asking | `crav1-merge-pr` | `crav1-merge-pr/references/after-merge.md` · 1.69.0 | `v2/crav1_2/ship_pr.py`, `v2/crav1_2/env.py` | ported (test_ship_pr.py::GitHubInside::test_merge_reports_pipeline_runs) | after `merge-pr`, the runs on the base branch of every pipeline mapped to it, on Azure DevOps (the Azure classes run the same test) and GitHub; a failed run names fix-bug (test_ship_pr.py::GitHubInside::test_failed_run_names_fix_bug) |
| `Promotion:` line per repo from `docs/environments/promotion.md`, with the optional pipeline-runs check | `crav1-merge-pr` | `crav1-merge-pr/references/after-merge.md` · 1.69.0 | none yet | carried |  |
| `pipeline-runs` word: run the promotion check against `docs/environments/promotion.md` | `crav1-tasks-ready-to-build` | `crav1-tasks-ready-to-build/references/promotion.md` · 1.69.0 | none yet | carried |  |
| Promotion line from `docs/environments/promotion.md` | `crav1-tasks-ready-to-build` | `crav1-tasks-ready-to-build/references/promotion.md` · 1.69.0 | none yet | carried |  |
| Choice word `pipeline-runs` runs the Azure DevOps pipeline-run check behind the Promotion line without asking | `crav1-verify-build-against-spec` | `crav1-verify-build-against-spec/references/promotion.md` · 1.69.0 | none yet | carried |  |
| `Promotion:` line when `docs/environments/promotion.md` exists: branch reach per environment, unclear words, release fixes not back on base | `crav1-verify-build-against-spec` | `crav1-verify-build-against-spec/references/promotion.md` · 1.69.0 | none yet | carried |  |
| Card `Also check the latest pipeline-runs?` when a pipeline-sourced line is behind; headless gives the git answer plus a hint | `crav1-verify-build-against-spec` | `crav1-verify-build-against-spec/references/promotion.md` · 1.69.0 | none yet | carried |  |

### C131: Change a repo host setting through a checked-in script

Draft an idempotent `apply` and read-only `check` script for a branch policy or pipeline setting, apply it only on a yes, and call it done only when `check` is all ok.

1.x skills: `crav1-host-setup`. Status: `carried`. 30 functions.

| Function | 1.x skill | 1.x source | 2.0 home | Status | Note |
| --- | --- | --- | --- | --- | --- |
| Command-only `/crav1-host-setup` runs only when the turn names a setting; needs no spec; does not hunt for missing settings | `crav1-host-setup` | `crav1-host-setup/SKILL.md` · 1.115.0 | none yet | carried |  |
| Restates the ask in one line (setting, host, org or owner, project, repo, branch) from the message, `repos.md` or the git remote | `crav1-host-setup` | `crav1-host-setup/SKILL.md` · 1.115.0 | none yet | carried |  |
| Asks once, with options, only for what is missing; lists the fitting pipelines and asks rather than guessing one | `crav1-host-setup` | `crav1-host-setup/SKILL.md` · 1.115.0 | none yet | carried |  |
| Something the host reads from the repo (pipeline YAML, templates, infrastructure as code) is code; names the lane and stops | `crav1-host-setup` | `crav1-host-setup/references/host-setup.md` · 1.115.0 | none yet | carried | lanes named: build-tasks, fix-bug, spark-to-spec |
| Move-to-spec question for several related settings: `spec` (Move it to a spec) or `here` (Do it here) | `crav1-host-setup` | `crav1-host-setup/SKILL.md` · 1.115.0 | none yet | carried |  |
| Reads the live setting first when signed in (`az account show`, `gh auth status`) and says what is there now | `crav1-host-setup` | `crav1-host-setup/SKILL.md` · 1.115.0 | none yet | carried |  |
| When the setting already matches, writes no `apply`, offers to commit only the `check` part, stops on no | `crav1-host-setup` | `crav1-host-setup/SKILL.md` · 1.115.0 | none yet | carried |  |
| Not signed in: drafts anyway, says the read was skipped, and does not apply | `crav1-host-setup` | `crav1-host-setup/SKILL.md` · 1.115.0 | none yet | carried |  |
| Settings table mapping each host setting to its `az` command or GitHub equivalent (build validation, reviewers, branch policies, environment checks, variable groups) | `crav1-host-setup` | `crav1-host-setup/references/host-setup.md` · 1.115.0 | none yet | carried |  |
| Checked-in script at `infra/ado/<name>.sh` or `infra/github/<name>.sh`: bash, `set -euo pipefail`, variables at the top, no secret values | `crav1-host-setup` | `crav1-host-setup/references/host-setup.md` · 1.115.0 | none yet | carried |  |
| A what and why comment above every command; text is kit-neutral (no specs, tasks or kit commands) | `crav1-host-setup` | `crav1-host-setup/references/host-setup.md` · 1.115.0 | none yet | carried |  |
| `apply` part is idempotent and updates an existing policy rather than adding a second | `crav1-host-setup` | `crav1-host-setup/references/host-setup.md` · 1.115.0 | none yet | carried |  |
| `check` part only reads and prints `ok: <setting>` or `missing: <setting> (<what differs>)`; exits non-zero on any missing | `crav1-host-setup` | `crav1-host-setup/references/host-setup.md` · 1.115.0 | none yet | carried |  |
| Manual steps are generated from the script's comments, one numbered step per command, and regenerated on change | `crav1-host-setup` | `crav1-host-setup/references/host-setup.md` · 1.115.0 | none yet | carried |  |
| Shows in order: scope line, script, manual steps, what changes for people, then the confirm card; a project-wide scope is bold | `crav1-host-setup` | `crav1-host-setup/SKILL.md` · 1.115.0 | none yet | carried |  |
| Confirm card: `yes (Recommended)` or typed changes on the card; no `Edits` option; nothing runs before yes | `crav1-host-setup` | `crav1-host-setup/references/host-setup.md` · 1.130.0 | none yet | carried |  |
| A typed answer redrafts the script and steps and shows all of it again until yes or stop; `stop` or `no` writes and runs nothing | `crav1-host-setup` | `crav1-host-setup/SKILL.md` · 1.115.0 | none yet | carried |  |
| Choice word `manual`: the user does the steps, and on done the skill runs `check` only | `crav1-host-setup` | `crav1-host-setup/SKILL.md` · 1.115.0 | none yet | carried |  |
| Choice word `check`: only reads the live setting and reports | `crav1-host-setup` | `crav1-host-setup/SKILL.md` · 1.115.0 | none yet | carried |  |
| A headless run never applies: drafts, shows, stops with `Host setup not applied. Run it after a yes.` | `crav1-host-setup` | `crav1-host-setup/references/host-setup.md` · 1.115.0 | none yet | carried |  |
| On yes: guard the branch (offer a work branch such as `chore/<name>` on a base branch), write the script, run `apply`, then `check` | `crav1-host-setup` | `crav1-host-setup/SKILL.md` · 1.115.0 | none yet | carried |  |
| Done only when `check` reads every line `ok` from the live host; any `missing` is not done and offers a redraft | `crav1-host-setup` | `crav1-host-setup/references/host-setup.md` · 1.115.0 | none yet | carried |  |
| A permission or sign-in failure stops, names the missing permission or sign-in, and never retries another way | `crav1-host-setup` | `crav1-host-setup/SKILL.md` · 1.115.0 | none yet | carried |  |
| Service connections and secret variables are always manual; `check` confirms them by name; no secret value is ever handled | `crav1-host-setup` | `crav1-host-setup/references/host-setup.md` · 1.115.0 | none yet | carried |  |
| Commits only the script (and its generated steps) on the work branch with a short message naming the setting; never pushes | `crav1-host-setup` | `crav1-host-setup/SKILL.md` · 1.115.0 | none yet | carried |  |
| When a spec covers the setting, suggests `/crav1-add-to-spec` and does not edit the spec; does not post on a PR thread | `crav1-host-setup` | `crav1-host-setup/SKILL.md` · 1.115.0 | none yet | carried |  |
| No pipeline applies the script; the kit runs it | `crav1-host-setup` | `crav1-host-setup/SKILL.md` · 1.115.0 | none yet | carried |  |
| Output block: setting, scope and prior state; script path and manual steps; applied or not with each `check` line; commit or why none | `crav1-host-setup` | `crav1-host-setup/SKILL.md` · 1.115.0 | none yet | carried |  |
| Ending: Run next `/crav1-open-pr` with the reason that the script is on a work branch and not on a PR; names the thread when one asked; `Uncommitted:` if not committed | `crav1-host-setup` | `crav1-docs/from-host-setup.md` · 1.177.0 | none yet | carried |  |
| Plan route shares the same reference: a `(host setup)` task is written by plan, run after yes by build-tasks, counted verified only on a live `ok` by verify, and closes a PR point in pr-status as `done host` | `crav1-host-setup` | `crav1-host-setup/references/host-setup.md` · 1.115.0 | none yet | carried |  |

### C132: Answer kit questions from the local docs with a source

Explain a skill, a concept, two skills side by side, the skill list or what is new, from local docs only, with a `Source:` line.

1.x skills: `crav1-help`, `crav1-build-walk`, `crav1-glossary`. Status: `not yet`. 26 functions, 1 of them new by decision 20.

| Function | 1.x skill | 1.x source | 2.0 home | Status | Note |
| --- | --- | --- | --- | --- | --- |
| Kit update line `Kit update available: <installed> -> <latest>` once at the start, plus `/crav1-update-kit` in Run next | `crav1-build-walk` | `crav1-build-walk/references/common.md` · 1.198.0 | none yet | not yet | |
| Router: reads only the one `branches/<mode>/BRANCH.md` picked by the word | `crav1-glossary` | `crav1-glossary/SKILL.md` · 1.106.0 | none yet | not yet |  |
| No input shows a usage guide with one example per mode, then the route names from `workflow.yaml` | `crav1-help` | `crav1-help/SKILL.md` · 1.52.0 | `v2/skills/crav1-2-help/` | not yet | partial: 2.0 help is a static list of the six 2.0 skills, no per-mode examples and no routes |
| Skill name: purpose, when to use, reads, writes, steps before and after, what to run next, walkthrough | `crav1-help` | `crav1-help/references/modes.md` · 1.52.0 | `v2/skills/crav1-2-help/` | not yet | partial: one line per 2.0 skill, no lookup, no before and after |
| A merged skill's name also lists its choice words and notes that a word skips the question | `crav1-help` | `crav1-help/references/modes.md` · 1.57.0 | `v2/skills/crav1-2-help/` | not yet | partial: help names words only for a few skills in its static text |
| An old pre-1.56.0 name answers `renamed to <new>, removed in 1.58.0` with the choice word to use | `crav1-help` | `crav1-help/references/modes.md` · 1.56.0 | none yet | dropped (decision 20, 2026-12-02) | the pre-1.56 rename answers are not carried into 2.0; the mechanism is reused for the 1.x-to-2.0 name table (new row below) |
| `renamed` lists the whole renamed-skills table | `crav1-help` | `crav1-help/references/modes.md` · 1.56.0 | none yet | dropped (decision 20, 2026-12-02) | the pre-1.56 renamed-skills table is not carried into 2.0; `renamed` can list the 1.x-to-2.0 name table instead |
| A name that matches no skill says so and lists the closest names; no guessing | `crav1-help` | `crav1-help/references/modes.md` | none yet | not yet |  |
| Concept mode answers from the kit glossary and concept pages, names writer and reader skills, else says the kit doesn't say | `crav1-help` | `crav1-help/references/modes.md` · 1.55.0 | none yet | not yet |  |
| `list` shows every skill by lane and group in `skills.md` order, one line each, six starters marked | `crav1-help` | `crav1-help/references/modes.md` · 1.55.0 | `v2/skills/crav1-2-help/` | not yet | partial: lists the six 2.0 skills only |
| `list <lane>` (specify, plan, build, cross-cutting) shows that lane with its subagents; lanes must match guild routing | `crav1-help` | `crav1-help/references/modes.md` · 1.55.0 | none yet | not yet |  |
| `compare A B` shows two skills side by side, then when to pick which; explain-this-code vs explain-existing-system line | `crav1-help` | `crav1-help/references/modes.md` · 1.55.0 | none yet | not yet |  |
| `whats-new` reads the installed version's changelog section; `whats-new since x.y` lists each later release in the bundled file | `crav1-help` | `crav1-help/references/modes.md` · 1.55.0 | `v2/CHANGELOG.md` | not yet | partial: 2.0 has a changelog file but help cannot read or summarise it |
| A version outside the bundled newest 15 is answered from the last pointer line; never fetched | `crav1-help` | `crav1-help/references/modes.md` · 1.147.0 | none yet | not yet |  |
| A free-form question is answered from the docs, quoted or closely paraphrased; a gap says the kit doesn't say and names the closest page | `crav1-help` | `crav1-help/SKILL.md` · 1.52.0 | none yet | not yet |  |
| Every answer ends with `Source: <file>#<anchor>`; an answer with no source is not given | `crav1-help` | `crav1-help/SKILL.md` · 1.52.0 | none yet | not yet |  |
| Answers stay at five lines plus Source; an action request gets one line `Run /crav1-<skill> <words>` with the reason | `crav1-help` | `crav1-help/SKILL.md` · 1.95.0 | none yet | not yet |  |
| Pushback: re-read the cited file; keep, correct or say the kit doesn't say; a route change needs `workflow.yaml` | `crav1-help` | `crav1-help/SKILL.md` · 1.52.0 | none yet | not yet |  |
| Newer-version notice once per chat from tag names only (`git ls-remote --tags`); names `/crav1-update-kit`, runs nothing | `crav1-help` | `crav1-help/references/modes.md` · 1.53.0 | none yet | not yet |  |
| Local docs only: the docs folder is fixed per host; never fetch from GitHub, never search for the docs | `crav1-help` | `crav1-help/SKILL.md` · 1.96.1 | none yet | not yet |  |
| Read order: `index.yaml` first, then only `reference/skills/<name>.md`; `skills.md` only for `list`; changelog only when asked | `crav1-help` | `crav1-help/SKILL.md` · 1.106.0 | none yet | not yet |  |
| No kit docs installed: answer only from the skill files, say `crav1-docs/` is missing, never guess an order | `crav1-help` | `crav1-help/references/modes.md` · 1.53.0 | none yet | not yet |  |
| Help opens with the answer, never with a line about which docs it used | `crav1-help` | `crav1-help/SKILL.md` · 1.96.1 | none yet | not yet |  |
| Help writes nothing, runs no skill, and adds no lane; it is not explain-existing-system, explain-this-code or explain-tech | `crav1-help` | `crav1-help/SKILL.md` · 1.52.0 | `v2/skills/crav1-2-help/` | folded into crav1-2-help | 2.0 help says it writes nothing; no test |
| Help ends with Run next, never a `Next:` line, then `Waiting:` and `Uncommitted:` only when they apply | `crav1-help` | `crav1-docs/from-help.md` · 1.177.0 | `v2/skills/crav1-2-help/` | not yet | partial: 2.0 help is a list with no ending |
| 1.x-to-2.0 name table: a 1.x skill name answers with its 2.0 name, the 2.0 skill it was folded into, or that it was dropped, per the owner decisions | none (new) | owner decision 20, 2026-12-02 | planned: `v2/skills/crav1-2-help/` | not yet (new by decision 20) | reuses the 1.x rename-answer mechanism |

### C133: Say where a slice is on its route and what runs next

Read a slice's files to name its route step, task counts, branches and the next command, read-only.

1.x skills: `crav1-help`. Status: `not yet`. 15 functions.

| Function | 1.x skill | 1.x source | 2.0 home | Status | Note |
| --- | --- | --- | --- | --- | --- |
| `next` or a situation picks the route in `workflow.yaml`; two fit means ask which; none fits says the kit doesn't say | `crav1-help` | `crav1-help/references/modes.md` · 1.52.0 | none yet | not yet | 2.0 has no routes file |
| Reads slice file state read-only (open questions, approvals, plan, ticks, verify failure, work item) to mark each step | `crav1-help` | `crav1-help/references/modes.md` · 1.52.0 | `v2/skills/crav1-2-ready-check/` | not yet | partial: the 2.0 ready check reads the same slice files, but marks tasks, not route steps |
| Route answer keeps every step including optional ones, marked done, next, skipped or to do, each with one reason | `crav1-help` | `crav1-help/references/modes.md` · 1.52.0 | none yet | not yet |  |
| Names the first step to run and does not run it | `crav1-help` | `crav1-help/references/modes.md` | `v2/skills/crav1-2-help/` | folded into crav1-2-help | 2.0 help runs nothing |
| When the route reaches building, adds the line that the ready check can run any time | `crav1-help` | `crav1-help/references/modes.md` · 1.54.0 | `v2/skills/crav1-2-ready-check/` | not yet | partial: 2.0 help names `/crav1-2-ready-check` but only in its list |
| Review threads waiting on the author make the first Run next `/crav1-review-pr fix`, via `fix_review.py suggest` | `crav1-help` | `crav1-help/references/modes.md` · 1.216.0 | none yet | not yet | no PR skills in 2.0 |
| `status <slug>` or `where am I` reads the slice's files only, never Azure Boards; asks which slice when several | `crav1-help` | `crav1-help/references/status.md` · 1.55.0 | `v2/skills/crav1-2-ready-check/` | superseded by crav1-2-ready-check | ready check reads one slice read-only and reports; no `where am I` form |
| Status counts tasks (ready, waiting, waits in order, blocked, needs verify, done) and says `ready-partial` or `not-ready` | `crav1-help` | `crav1-help/references/status.md` · 1.55.0 | `v2/crav1_2/ready_check.py` | superseded by crav1-2-ready-check | counts and result are tested against 1.x in `test_ready_check.py` |
| Status adds a one-line `/crav1-build-tasks <T#>` hint after Run next | `crav1-help` | `crav1-help/references/status.md` · 1.176.0 | none yet | not yet |  |
| Status names the route and the step the slice is at; a branch with `(PR n)` points to `/crav1-open-pr` | `crav1-help` | `crav1-help/references/status.md` · 1.114.0 | none yet | not yet |  |
| Status ends with the ready check's own Run next block, read-only (`--skip-sync --text`, no build map) | `crav1-help` | `crav1-help/references/status.md` · 1.176.0 | `v2/crav1_2/ready_check.py` | superseded by crav1-2-ready-check | 2.0 ready check prints its own Run next and writes nothing |
| Before `tasks.md` exists, status ends with one Run next entry for the route's step | `crav1-help` | `crav1-help/references/status.md` | none yet | not yet |  |
| Parked specs listed with date, reason and waiting-note count; retired specs and `Moved:` pointers skipped; names `un-park` | `crav1-help` | `crav1-help/references/modes.md` · 1.60.0 | none yet | not yet |  |
| Notes saved for later (`later_for`) are counted as saved for later, never as waiting | `crav1-help` | `crav1-help/references/modes.md` · 1.195.0 | none yet | not yet |  |
| Help quotes the readiness script's counts, never its own | `crav1-help` | `crav1-help/references/status.md` · 1.218.0 | none yet | not yet | |

### C134: Rank what to do next from the records

List the top items for a person, spec, branch or pull request, each with its reason, age and command.

1.x skills: `crav1-help`. Status: `not yet`. 8 functions.

| Function | 1.x skill | 1.x source | 2.0 home | Status | Note |
| --- | --- | --- | --- | --- | --- |
| `todo`, `todo-next` (top 5) and `todo-top N` rank what to do next from records; read-only, nothing stored | `crav1-help` | `crav1-help/references/todo.md` · 1.75.0 | `v2/skills/crav1-2-todo/` | not yet | partial: `crav1-2-todo` lists stored team and personal todos, it does not rank spec records |
| Todo scope: a person, spec, topic, branch or PR (`pr71`, `#71`, `pr <repo> 71`); `todo for <name>` sets who you are | `crav1-help` | `crav1-help/references/todo.md` · 1.75.0 | none yet | not yet |  |
| Todo reads open-question marks, approvals, stale research, `Parked:`, Constraints dates, task readiness, notes indexes and PR record Points; no host read | `crav1-help` | `crav1-help/references/todo.md` | none yet | not yet |  |
| Todo fixed rank: blocking question, answered not resolved, pending draft over 3 days, ask over 7 days, PR point, date within 14 days, stale research, team decision, ready tasks, parked spec | `crav1-help` | `crav1-help/references/todo.md` · 1.75.0 | none yet | not yet | PR rank added in 1.97.0; ties: more tasks unblocked, then older |
| Todo `Yours first` group matches `git config user.name` or `todo for <name>`; an unnamed research mark counts as yours | `crav1-help` | `crav1-help/references/todo.md` · 1.77.0 | none yet | not yet |  |
| Each todo item is three lines: item with reason and age, a plain label, the command alone in its code span; `<m> more: todo-top N` when cut | `crav1-help` | `crav1-help/references/todo.md` · 1.176.0 | none yet | not yet |  |
| Todo item maps to a command by rank: resolve-open-questions, show-or-ask-open-questions, pr-status, build-tasks, retire-spec un-park | `crav1-help` | `crav1-help/references/todo.md` | none yet | not yet |  |
| A `todo` pull-request lookup goes online only after a yes | `crav1-help` | `crav1-help/SKILL.md` · 1.75.0 | none yet | not yet |  |

### C135: Answer what we know about one feature from all its docs

Find one slice from a name or sentence and answer in fixed sections from spec, plan, tasks, notes and research, read-only.

1.x skills: `crav1-what-do-we-know-about-this`. Status: `not yet`. 32 functions, 1 of them new by decision 21.

| Function | 1.x skill | 1.x source | 2.0 home | Status | Note |
| --- | --- | --- | --- | --- | --- |
| Free-form answer about one feature, slice, resource, or not-yet-feature from specs, plan, tasks, Match, open questions | `crav1-what-do-we-know-about-this` | `crav1-what-do-we-know-about-this/SKILL.md` · 1.23.0 | planned: new 2.0 what-do-we-know skill | not yet | decision 21: reads specs and `sot/` together; show-sot stays a quick `sot/`-only viewer whose `about-<topic>` does not read specs, plans, or tasks |
| Read-only: the answer writes nothing in the project | `crav1-what-do-we-know-about-this` | `crav1-what-do-we-know-about-this/SKILL.md` · 1.23.0 | planned: new 2.0 what-do-we-know skill | not yet | decision 21; show-sot is tested read-only (test_add_show.py::Capture::test_show_sot_writes_nothing), but it is not the spec answer |
| Input is a name: exact whole-token match first (slug, title, function, resource), case-sensitive first | `crav1-what-do-we-know-about-this` | `crav1-what-do-we-know-about-this/references/match.md` · 1.23.0 | planned: new 2.0 what-do-we-know skill | not yet | decision 21; show-sot `about-<topic>` is a case-insensitive substring search, no exact-name rank |
| Input is a sentence: pick key words and match on them when the exact name misses | `crav1-what-do-we-know-about-this` | `crav1-what-do-we-know-about-this/references/match.md` · 1.23.0 | planned: new 2.0 what-do-we-know skill | not yet | decision 21; show-sot `about-<topic>` takes one hyphenated word, no key-word extraction, no weighting |
| An `@` pointer keeps the search inside that spec or code folder and says so | `crav1-what-do-we-know-about-this` | `crav1-what-do-we-know-about-this/SKILL.md` · 1.23.0 | planned: new 2.0 what-do-we-know skill | not yet | decision 21 |
| No name, sentence, or `@`: stop and offer only "name the feature" or "@ a folder"; never scan the repo | `crav1-what-do-we-know-about-this` | `crav1-what-do-we-know-about-this/SKILL.md` · 1.23.0 | planned: new 2.0 what-do-we-know skill | not yet | decision 21; show-sot with a bad word prints the valid words (test_add_show.py::Capture::test_show_sot_writes_nothing); no card, different words |
| Pasted minutes or a long dump: do not answer from it, name `/crav1-add-to-spec` and stop | `crav1-what-do-we-know-about-this` | `crav1-what-do-we-know-about-this/references/inputs.md` · 1.71.0 | planned: new 2.0 what-do-we-know skill | not yet | decision 21: the stop names `/crav1-2-add-to-sot`, which captures a dump |
| Focus word "security bits": show Verdict, Source, and security sections only, still run the full read | `crav1-what-do-we-know-about-this` | `crav1-what-do-we-know-about-this/references/focus.md` · 1.104.0 | planned: new 2.0 what-do-we-know skill | not yet | decision 21 |
| Focus word "what is pending": open questions, unchecked tasks, open decision, open work items and PRs | `crav1-what-do-we-know-about-this` | `crav1-what-do-we-know-about-this/references/focus.md` · 1.104.0 | planned: new 2.0 what-do-we-know skill | not yet | decision 21; partial: ready-check lists blocking open questions and unticked tasks for one slice; no open decisions, work items, or PRs |
| `Research marked stale` stays under any focus; a stale mark is quoted with its path and never cleared | `crav1-what-do-we-know-about-this` | `crav1-what-do-we-know-about-this/references/focus.md` · 1.37.0 | planned: new 2.0 what-do-we-know skill | not yet | decision 21 |
| No report word: free-form answer and `reports/` is never opened | `crav1-what-do-we-know-about-this` | `crav1-what-do-we-know-about-this/SKILL.md` · 1.104.0 | planned: new 2.0 what-do-we-know skill | not yet | decision 21: decision-tree loading is kept |
| Match places in order: spec titles, `tasks.md`, Match quotes, `docs/system/`, architecture spec, `docs/environments/marks.md`, one code query | `crav1-what-do-we-know-about-this` | `crav1-what-do-we-know-about-this/references/match.md` · 1.23.0 | planned: new 2.0 what-do-we-know skill | not yet | decision 21 reads specs and `sot/` together; decision 9 keeps `docs/system/`; 2.0 today reads `sot/` only |
| One pass picks the slice; no second search; no `/crav1-pr-status` | `crav1-what-do-we-know-about-this` | `crav1-what-do-we-know-about-this/references/match.md` · 1.23.0 | planned: new 2.0 what-do-we-know skill | not yet | decision 21 |
| Case 1 and 2: one winning slice answers from its spec, plan, tasks, Match, open questions and names `docs/specs/<slug>/` | `crav1-what-do-we-know-about-this` | `crav1-what-do-we-know-about-this/SKILL.md` · 1.23.0 | planned: new 2.0 what-do-we-know skill | not yet | decision 21 |
| Two or more close hits: list each (path and title), ask which, one option per hit, never guess | `crav1-what-do-we-know-about-this` | `crav1-what-do-we-know-about-this/references/match.md` · 1.23.0 | planned: new 2.0 what-do-we-know skill | not yet | decision 21 |
| Case 3, no slice: say so, show what repo, code, and environment notes know, present a candidate slice | `crav1-what-do-we-know-about-this` | `crav1-what-do-we-know-about-this/references/no-slice.md` · 1.23.0 | planned: new 2.0 what-do-we-know skill | not yet | decision 21 |
| No slice: name one start command by what is written (one or two sentences = spark, ideas pile = ideas, several features = bundle); nothing written = name all three | `crav1-what-do-we-know-about-this` | `crav1-what-do-we-know-about-this/references/no-slice.md` · 1.23.0 | planned: new 2.0 what-do-we-know skill | not yet | decision 21 keeps it; the command names follow the 2.0 starters (decision 20 name table) |
| A hit only in code, architecture spec, or marks is case 3; a code-only hit fills **Unexplained** | `crav1-what-do-we-know-about-this` | `crav1-what-do-we-know-about-this/references/answer.md` · 1.23.0 | planned: new 2.0 what-do-we-know skill | not yet | decision 21 |
| Reads the winning slice's `## Research findings` and the linked `docs/research/` note; shows stale marks as stale | `crav1-what-do-we-know-about-this` | `crav1-what-do-we-know-about-this/references/match.md` · 1.37.0 | planned: new 2.0 what-do-we-know skill | not yet | decision 21 |
| Answer section **Verdict**: one line on the state | `crav1-what-do-we-know-about-this` | `crav1-what-do-we-know-about-this/assets/answer.md` · 1.23.0 | planned: new 2.0 what-do-we-know skill | not yet | decision 21; show-sot prints views, no verdict line |
| Answer sections **What it is** and **Why it's in this state**, in the docs' own words | `crav1-what-do-we-know-about-this` | `crav1-what-do-we-know-about-this/references/answer.md` · 1.23.0 | planned: new 2.0 what-do-we-know skill | not yet | decision 21 |
| Answer section **The decision**: where it is open, each written option with one line for and against, own checkbox tasks; options never invented | `crav1-what-do-we-know-about-this` | `crav1-what-do-we-know-about-this/references/answer.md` · 1.23.0 | planned: new 2.0 what-do-we-know skill | not yet | decision 21; show-sot `decisions` lists the decision log with superseded marks; open spec decisions are not read |
| Answer section **Either way**: tasks for any outcome, `Ask <person>` only for people the docs name, last task updates `spec.md` (chat only, no edit) | `crav1-what-do-we-know-about-this` | `crav1-what-do-we-know-about-this/references/answer.md` · 1.23.0 | planned: new 2.0 what-do-we-know skill | not yet | decision 21 |
| Answer section **Do not touch**: guardrails with the note or ADR date, or "date not written" | `crav1-what-do-we-know-about-this` | `crav1-what-do-we-know-about-this/references/answer.md` · 1.23.0 | planned: new 2.0 what-do-we-know skill | not yet | decision 21 |
| Answer section **Seen only live**: a setting or change no doc mentions, tagged `Live read.` | `crav1-what-do-we-know-about-this` | `crav1-what-do-we-know-about-this/references/answer.md` · 1.23.0 | planned: new 2.0 what-do-we-know skill | not yet | decision 21; decision 22: from a saved read-environment read, cited with its date |
| Answer section **Stale notes**: an older note that disagrees with a later one or a live read; say which to trust | `crav1-what-do-we-know-about-this` | `crav1-what-do-we-know-about-this/references/answer.md` · 1.23.0 | planned: new 2.0 what-do-we-know skill | not yet | decision 21; show-sot marks a superseded decision and reports broken pointers; it does not judge disagreement between notes |
| Answer section **Tracked elsewhere**: work items, open PRs, branches; `none` is a real line; left out on Skip | `crav1-what-do-we-know-about-this` | `crav1-what-do-we-know-about-this/references/answer.md` · 1.23.0 | planned: new 2.0 what-do-we-know skill | not yet | decision 21 |
| Answer section **Source**: existing slice, found slice, or no slice, plus files and reads used | `crav1-what-do-we-know-about-this` | `crav1-what-do-we-know-about-this/references/answer.md` · 1.23.0 | planned: new 2.0 what-do-we-know skill | not yet | decision 21; show-sot names note and passage ids but no slice or read list |
| Guess label `(inference, not in the docs)`; people come only from what is written | `crav1-what-do-we-know-about-this` | `crav1-what-do-we-know-about-this/references/answer.md` · 1.23.0 | planned: new 2.0 what-do-we-know skill | not yet | decision 21 |
| A gap matching an open question ends with one Run next line: one match gives `/crav1-show-or-ask-open-questions ask research <words>`, several give the plain command, none gives no line | `crav1-what-do-we-know-about-this` | `crav1-what-do-we-know-about-this/references/answer.md` · 1.78.0 | planned: new 2.0 what-do-we-know skill | not yet | decision 21; ready-check shows an SoT answer already matched to a blocking question; no ask-research line. One line for all matches since 1.122.0 |
| Skip line in **Source**: live checks did not run, and why | `crav1-what-do-we-know-about-this` | `crav1-what-do-we-know-about-this/references/answer.md` · 1.23.0 | planned: new 2.0 what-do-we-know skill | not yet | decision 21; decision 22: says when no saved read was cited and "read live now" was not chosen |
| What-do-we-know reads specs (spec, plan, tasks, Match, open questions) and `sot/` notes together in one answer; `crav1-2-show-sot` stays a quick `sot/`-only viewer | none (new) | owner decision 21, 2026-12-02 | planned: new 2.0 what-do-we-know skill | not yet (new by decision 21) | |

### C136: Add live reads from Azure and Azure DevOps to an answer

Read resource settings, recent changes, work items and pull requests read-only, with a production card and retry or skip.

1.x skills: `crav1-what-do-we-know-about-this`. Status: `folded into the 2.0 read-environment (C124)` (decision 22). 13 functions, 2 of them new by decision 22.

| Function | 1.x skill | 1.x source | 2.0 home | Status | Note |
| --- | --- | --- | --- | --- | --- |
| Live read: find `az` on `PATH`, then default install paths per OS, before saying it is missing; never install | `crav1-what-do-we-know-about-this` | `crav1-what-do-we-know-about-this/references/live-reads.md` · 1.27.0 | planned: 2.0 read-environment (C124) | carried | decision 22: live Azure and Azure DevOps reads move to read-environment |
| Live read: Azure resource settings via `az account show`, `resource list`, `resource show`; list and show only, no subscription switch | `crav1-what-do-we-know-about-this` | `crav1-what-do-we-know-about-this/references/live-reads.md` · 1.23.0 | planned: 2.0 read-environment (C124) | carried | decision 22 |
| Live read: recent changes from the activity log (operation, status, time, caller), no payloads | `crav1-what-do-we-know-about-this` | `crav1-what-do-we-know-about-this/references/live-reads.md` · 1.23.0 | planned: 2.0 read-environment (C124) | carried | decision 22 |
| Live read never shows a secret value or reads logs, metrics, rows, or blobs; a setting value shown only if resource id, hostname, or non-prod | `crav1-what-do-we-know-about-this` | `crav1-what-do-we-know-about-this/references/live-reads.md` · 1.23.0 | planned: 2.0 read-environment (C124) | carried | decision 22 |
| A resource name absent from the question and repo answer: the live read does not apply and is not a failure | `crav1-what-do-we-know-about-this` | `crav1-what-do-we-know-about-this/references/live-reads.md` · 1.23.0 | planned: 2.0 read-environment (C124) | carried | decision 22 |
| Production card: yes (shape and connections only) or no, one answer for every pre-prod, shared, prod-only resource; a no is said in the answer | `crav1-what-do-we-know-about-this` | `crav1-what-do-we-know-about-this/references/live-reads.md` · 1.23.0 | planned: 2.0 read-environment (C124) | carried | decision 22: the read-environment prod rules apply; non-prod resources need no yes |
| Live read: Azure DevOps org and project from the git remote, then `docs/environments/marks.md`, then URLs in `docs/system/repos.md` (all URL shapes); never guessed or typed | `crav1-what-do-we-know-about-this` | `crav1-what-do-we-know-about-this/references/live-reads.md` · 1.27.0 | planned: 2.0 read-environment (C124) | carried | decision 22 |
| Live read: a recorded work item id is read in its own `(ADO: org/project)` home; not found is reported as moved or missing, ask before searching elsewhere | `crav1-what-do-we-know-about-this` | `crav1-what-do-we-know-about-this/references/live-reads.md` · 1.50.0 | planned: 2.0 read-environment (C124) | carried | decision 22 |
| Live read: work items by title, open PRs by title or branch, branches by name, read-only, org passed explicitly | `crav1-what-do-we-know-about-this` | `crav1-what-do-we-know-about-this/references/live-reads.md` · 1.23.0 | planned: 2.0 read-environment (C124) | carried | decision 22 |
| Live read failure: one prompt naming each failure and a fix, options `Retry` or `Skip`; never logs in or installs | `crav1-what-do-we-know-about-this` | `crav1-what-do-we-know-about-this/references/live-reads.md` · 1.23.0 | planned: 2.0 read-environment (C124) | carried | decision 22 |
| `Retry` keeps facts that worked; `Skip` gives the repo-only answer with a one-line note; production question never in the same turn | `crav1-what-do-we-know-about-this` | `crav1-what-do-we-know-about-this/references/live-reads.md` · 1.23.0 | planned: 2.0 read-environment (C124) | carried | decision 22 |
| What-do-we-know cites a saved read-environment read with its date instead of reading live | none (new) | owner decision 22, 2026-12-02 | planned: new 2.0 what-do-we-know skill | not yet (new by decision 22) | |
| Opt-in "read live now" add-on: runs read-environment first (its prod rules apply), then cites that read in the answer | none (new) | owner decision 22, 2026-12-02 | planned: new 2.0 what-do-we-know skill with 2.0 read-environment (C124) | not yet (new by decision 22) | |

### C137: Write a short or full report on a feature, change, build or data model

Write a report file outside the repo with fixed sections, diagrams and labelled live reads.

1.x skills: `crav1-what-do-we-know-about-this`. Status: `carried`. 13 functions.

| Function | 1.x skill | 1.x source | 2.0 home | Status | Note |
| --- | --- | --- | --- | --- | --- |
| `report-feature-short`: one screen with verdict, at-a-glance table, one flowchart, 3 to 6 steps | `crav1-what-do-we-know-about-this` | `crav1-what-do-we-know-about-this/reports/feature-short.md` · 1.104.0 | planned: new 2.0 what-do-we-know skill | carried | decision 21: all report types are kept |
| `report-feature-full`: flows, C4 levels 1 and 2 (3 when described), deployment view, decisions, delivery order, live state | `crav1-what-do-we-know-about-this` | `crav1-what-do-we-know-about-this/reports/feature-full.md` · 1.104.0 | planned: new 2.0 what-do-we-know skill | carried | decision 21; decision 10: C4 with text stays here, and there is no separate `report-c4` |
| `report-change-short`: 30-second version and before-to-after diagram for one PR or branch | `crav1-what-do-we-know-about-this` | `crav1-what-do-we-know-about-this/reports/change-short.md` · 1.104.0 | planned: new 2.0 what-do-we-know skill | carried | decision 21 |
| `report-change-full`: branches, pipelines, change, dated discussion point by point, open decisions; C4 only when architecture changes | `crav1-what-do-we-know-about-this` | `crav1-what-do-we-know-about-this/reports/change-full.md` · 1.104.0 | planned: new 2.0 what-do-we-know skill | carried | decision 21; decision 10: C4 with text stays here |
| `report-build-short`: spec, plan, tasks, open questions status and the next tasks in dependency order | `crav1-what-do-we-know-about-this` | `crav1-what-do-we-know-about-this/reports/build-short.md` · 1.104.0 | planned: new 2.0 what-do-we-know skill | carried | decision 21; partial: ready-check gives ready, waiting, and blocked tasks in dependency order but writes no report file and has no verdict, spec, or plan status |
| `report-build-full`: gaps, unblock order wave by wave, task graph, next task, asks | `crav1-what-do-we-know-about-this` | `crav1-what-do-we-know-about-this/reports/build-full.md` · 1.104.0 | planned: new 2.0 what-do-we-know skill | carried | decision 21; partial: ready-check computes waves and holds; no graph, gap list, or asks |
| `report-data-model-full`: one immutable `report.md` and `report.pdf` snapshot under the saved data model, via `model_run.py report` | `crav1-what-do-we-know-about-this` | `crav1-what-do-we-know-about-this/reports/data-model-full.md` · 1.118.0 | none yet | carried | decision 21 names the feature, change, build and playbook reports, not this one; 2.0 has no data-model skill; the script belongs to `crav1-model-data` |
| Report routing: load only `reports/common.md` and one `<type>-<depth>.md`; a report needs one slice or says no hit and writes nothing | `crav1-what-do-we-know-about-this` | `crav1-what-do-we-know-about-this/reports/common.md` · 1.104.0 | planned: new 2.0 what-do-we-know skill | carried | decision 21: decision-tree loading is kept |
| Report file: `<topic-slug>-report-<type>-<depth>-<date>.md` in Downloads else temp, never in the project, header line with kit version, chat always links it | `crav1-what-do-we-know-about-this` | `crav1-what-do-we-know-about-this/reports/common.md` · 1.104.0 | planned: new 2.0 what-do-we-know skill | carried | decision 21 |
| Report diagrams: Mermaid only where the file lists it, one sentence under each, node names from the docs, invented nodes labelled | `crav1-what-do-we-know-about-this` | `crav1-what-do-we-know-about-this/reports/common.md` · 1.104.0 | planned: new 2.0 what-do-we-know skill | carried | decision 21 |
| Report live reads: ask once with `Allow` or `Skip` for any source needing sign-in; never sign in, mint a token, or install | `crav1-what-do-we-know-about-this` | `crav1-what-do-we-know-about-this/reports/common.md` · 1.104.0 | planned: new 2.0 what-do-we-know skill | carried | decision 21; decision 22: a report cites a saved read-environment read, or runs "read live now" when chosen |
| Report may read a PR thread read-only (tagged `Live read.`) and run a labelled merge trial outside the work tree for a suggested order | `crav1-what-do-we-know-about-this` | `crav1-what-do-we-know-about-this/reports/common.md` · 1.104.0 | planned: new 2.0 what-do-we-know skill | carried | decision 21 |
| Build reports order tasks with the 1.x dependency-order script without running the ready-check skill | `crav1-what-do-we-know-about-this` | `crav1-what-do-we-know-about-this/reports/build-full.md` · 1.104.0 | planned: new 2.0 what-do-we-know skill | carried | decision 21; partial: 2.0 reimplements the dependency order (`slice_read.parse_tasks`, `ready_check.waves`) but not as a report |

### C138: Write a playbook report and walk it with the user

Write a playbook of kept items, answers needed, conflicts and steps, then walk it one item at a time and hand it to apply.

1.x skills: `crav1-what-do-we-know-about-this`. Status: `carried`. 23 functions.

| Function | 1.x skill | 1.x source | 2.0 home | Status | Note |
| --- | --- | --- | --- | --- | --- |
| `report-playbook-short` (preview): Kept, Needs your answer, Compose, merge order, kit steps, order diagram | `crav1-what-do-we-know-about-this` | `crav1-what-do-we-know-about-this/reports/playbook-short.md` · 1.109.0 | planned: new 2.0 what-do-we-know skill | carried | decision 21: the playbook reports are kept |
| `report-playbook-full` (preview): adds where it stands, gaps no skill covers, second diagram, then asks to walk | `crav1-what-do-we-know-about-this` | `crav1-what-do-we-know-about-this/reports/playbook-full.md` · 1.109.0 | planned: new 2.0 what-do-we-know skill | carried | decision 21 |
| `report-playbook-walk`: resume a guided walk at the first unanswered item of an existing playbook | `crav1-what-do-we-know-about-this` | `crav1-what-do-we-know-about-this/references/walk.md` · 1.116.0 | planned: new 2.0 what-do-we-know skill | carried | decision 21 |
| Playbook buckets: Kept (who decided, when), Needs your answer (recommended answer and why, `undecided` or `decided by`), Compose | `crav1-what-do-we-know-about-this` | `crav1-what-do-we-know-about-this/reports/playbook-full.md` · 1.109.0 | planned: new 2.0 what-do-we-know skill | carried | decision 21 |
| Playbook conflicts: every `**Conflict:**` line becomes C1, C2 with decided line, newer quote, recommendation, and recording step | `crav1-what-do-we-know-about-this` | `crav1-what-do-we-know-about-this/reports/playbook-full.md` · 1.112.0 | planned: new 2.0 what-do-we-know skill | carried | decision 21 |
| Playbook item blocks (K, N, C) with `From`, `Where`, `Change:` and an empty `Answer:` line the reader fills in | `crav1-what-do-we-know-about-this` | `crav1-what-do-we-know-about-this/reports/playbook-full.md` · 1.115.1 | planned: new 2.0 what-do-we-know skill | carried | decision 21 |
| Playbook how-to blocks printed above Kept and Needs-your-answer with a real example | `crav1-what-do-we-know-about-this` | `crav1-what-do-we-know-about-this/reports/playbook-full.md` · 1.110.0 | planned: new 2.0 what-do-we-know skill | carried | decision 21 |
| Playbook steps: `Type`, `You should see`, `Done when` per step, `manual:` for uncovered work, kit gaps under Gaps | `crav1-what-do-we-know-about-this` | `crav1-what-do-we-know-about-this/reports/playbook-full.md` · 1.109.0 | planned: new 2.0 what-do-we-know skill | carried | decision 21 |
| Playbook merge order table marked "suggested, can change"; merge commits only; a source's rebase idea named as theirs | `crav1-what-do-we-know-about-this` | `crav1-what-do-we-know-about-this/reports/playbook-full.md` · 1.109.1 | planned: new 2.0 what-do-we-know skill | carried | decision 21; 2.0 README states merges never use squash; no playbook output |
| Playbook Compose bullets from the docs only, each with `Source:`; separate deploys named with their doc | `crav1-what-do-we-know-about-this` | `crav1-what-do-we-know-about-this/reports/playbook-full.md` · 1.109.0 | planned: new 2.0 what-do-we-know skill | carried | decision 21 |
| Playbook plain-language and diagram-syntax rules (no `.md` names in prose, ASCII-only labels, go-live as one fact) | `crav1-what-do-we-know-about-this` | `crav1-what-do-we-know-about-this/reports/playbook-full.md` · 1.109.1 | planned: new 2.0 what-do-we-know skill | carried | decision 21 |
| Live reads outside the playbook goal stay in an **Out of scope** block, never dropped | `crav1-what-do-we-know-about-this` | `crav1-what-do-we-know-about-this/reports/playbook-full.md` · 1.109.0 | planned: new 2.0 what-do-we-know skill | carried | decision 21; decision 22: live reads come from a cited read-environment read |
| After `report-playbook-full`: ask `Walk through it now?`; headless never walks and prints the resume line | `crav1-what-do-we-know-about-this` | `crav1-what-do-we-know-about-this/references/walk.md` · 1.116.0 | planned: new 2.0 what-do-we-know skill | carried | decision 21 |
| Walk finds the playbook (also under `docs/playbooks/`), says where it picks up in words, no item id | `crav1-what-do-we-know-about-this` | `crav1-what-do-we-know-about-this/references/walk.md` · 1.116.0 | planned: new 2.0 what-do-we-know skill | carried | decision 21 |
| Walk speaks in words, never K, N, C ids; `go to N9` or `go to Step 6` still jumps | `crav1-what-do-we-know-about-this` | `crav1-what-do-we-know-about-this/references/walk.md` · 1.117.0 | planned: new 2.0 what-do-we-know skill | carried | decision 21 |
| Walk lists answers that block several steps first and offers to settle them; `skip` takes Steps order | `crav1-what-do-we-know-about-this` | `crav1-what-do-we-know-about-this/references/walk.md` · 1.116.0 | planned: new 2.0 what-do-we-know skill | carried | decision 21 |
| Each walk item: why it matters, the question with a recommended answer, replies `yes`, own answer, `more`, or added facts | `crav1-what-do-we-know-about-this` | `crav1-what-do-we-know-about-this/references/walk.md` · 1.116.0 | planned: new 2.0 what-do-we-know skill | carried | decision 21 |
| Walk reconciles the user's words with the record: one reading, one follow-up at a time, explicit yes before a redraft is written | `crav1-what-do-we-know-about-this` | `crav1-what-do-we-know-about-this/references/walk.md` · 1.116.0 | planned: new 2.0 what-do-we-know skill | carried | decision 21 |
| Walk saves each answer on that item's `Answer:` or `Change:` line at once; edits no spec, plan, tasks, system notes, or code | `crav1-what-do-we-know-about-this` | `crav1-what-do-we-know-about-this/references/walk.md` · 1.116.0 | planned: new 2.0 what-do-we-know skill | carried | decision 21 |
| Walk free flow: answer a question back, redraft on a change of direction, mark moot items `moot: <why>`, never stitch a route | `crav1-what-do-we-know-about-this` | `crav1-what-do-we-know-about-this/references/walk.md` · 1.116.0 | planned: new 2.0 what-do-we-know skill | carried | decision 21 |
| Walk end: summary, findings table, then card `yes (Recommended)` or typed changes; no `Edits` option | `crav1-what-do-we-know-about-this` | `crav1-what-do-we-know-about-this/references/walk.md` · 1.145.0 | planned: new 2.0 what-do-we-know skill | carried | decision 21 |
| On yes, hand over to `/crav1-resolve-open-questions apply <file>`; apply copies a filled playbook to `docs/playbooks/<topic>.md` with `Docs path:` | `crav1-what-do-we-know-about-this` | `crav1-what-do-we-know-about-this/references/walk.md` · 1.120.0 | planned: new 2.0 what-do-we-know skill | carried | decision 21; the one skill this command may start |
| Pause or stop leaves the item open and says where the walk resumes | `crav1-what-do-we-know-about-this` | `crav1-what-do-we-know-about-this/references/walk.md` · 1.116.0 | planned: new 2.0 what-do-we-know skill | carried | decision 21 |

### C139: Answer questions about the system from its notes

Answer from `docs/system/` only, quoting it, go deeper on request, and list slices missing from the picture.

1.x skills: `crav1-explain-existing-system`. Status: `folded into the 2.0 what-do-we-know skill` (decision 23). 16 functions.

| Function | 1.x skill | 1.x source | 2.0 home | Status | Note |
| --- | --- | --- | --- | --- | --- |
| Answer from `docs/system/` notes only, quoting them; no guess, no second document, no teaching, no file written | `crav1-explain-existing-system` | `crav1-explain-existing-system/SKILL.md` · 1.8.0 | planned: whole-system ask of the new 2.0 what-do-we-know skill | not yet | decision 23; decision 9 keeps `docs/system/`; show-sot is read-only and quotes, but over `sot/` notes, not `docs/system/` |
| Notes missing or only the template: stop and name one start command by what the user brought, or all five; never seed `docs/system/` | `crav1-explain-existing-system` | `crav1-explain-existing-system/references/missing.md` · 1.8.0 | planned: whole-system ask of the new 2.0 what-do-we-know skill | not yet | decision 23; decision 9 keeps the `docs/system/` picture, so this stop still applies |
| Whole-system ask: TLDR of the short description; a template sentence is "not written down" | `crav1-explain-existing-system` | `crav1-explain-existing-system/SKILL.md` · 1.8.0 | planned: whole-system ask of the new 2.0 what-do-we-know skill | not yet | decision 23: the whole-system ask; show-sot with no word prints the index of notes, no TLDR |
| One-part ask (heading, file, repo row, slug, diagram node): TLDR of that part only; an empty heading is "not written down" | `crav1-explain-existing-system` | `crav1-explain-existing-system/SKILL.md` · 1.8.0 | planned: whole-system ask of the new 2.0 what-do-we-know skill | not yet | decision 23: the scope is chosen and only that branch loads |
| Can-it ask: `yes`, `no`, or "not written down", each with a pointer to the line; a glossary row or neighbour feature is not a yes | `crav1-explain-existing-system` | `crav1-explain-existing-system/SKILL.md` · 1.8.0 | planned: whole-system ask of the new 2.0 what-do-we-know skill | not yet | decision 23; show-sot `about-<topic>` lists mentions in notes, decisions, assumptions; no yes or no verdict |
| A pointer to something the notes lack: say it is not written down, do not search the repo | `crav1-explain-existing-system` | `crav1-explain-existing-system/SKILL.md` · 1.8.0 | planned: whole-system ask of the new 2.0 what-do-we-know skill | not yet | decision 23 |
| Longer words (`longer`, `more`, `deeper`, `expand`, `go on`) go one level deeper, one heading per reply in a fixed order | `crav1-explain-existing-system` | `crav1-explain-existing-system/SKILL.md` · 1.8.0 | planned: whole-system ask of the new 2.0 what-do-we-know skill | not yet | decision 23; order: picture, v0 vs later, bulk assumptions, feature index, constraints, open questions, `repos.md`, `glossary.md`, ADRs, `security.md` |
| Longer for one part stays inside that part; "as deep as the notes go" when no level is left | `crav1-explain-existing-system` | `crav1-explain-existing-system/SKILL.md` · 1.8.0 | planned: whole-system ask of the new 2.0 what-do-we-know skill | not yet | decision 23; a can-it answer is not a level |
| Picture has nothing on the question: match a slice by whole name only (slug, title, main resource) and quote its spec's first paragraph labelled `From the spec (...)`, naming what-do-we-know | `crav1-explain-existing-system` | `crav1-explain-existing-system/references/missing.md` · 1.8.0 | planned: whole-system ask of the new 2.0 what-do-we-know skill | not yet | decision 23: inside one skill the system ask hands over to the slice ask; the quote is not the picture's answer |
| Several slices match, none match, or the spec has no first paragraph: say which, name what-do-we-know, quote nothing | `crav1-explain-existing-system` | `crav1-explain-existing-system/references/missing.md` · 1.8.0 | planned: whole-system ask of the new 2.0 what-do-we-know skill | not yet | decision 23 |
| Feature-index check on every run (also after `longer`, also when notes are missing but `landscape.md` reads): compare each indexed slug with its diagram node and its connection line | `crav1-explain-existing-system` | `crav1-explain-existing-system/references/picture.md` · 1.26.0 | planned: whole-system ask of the new 2.0 what-do-we-know skill | not yet | decision 23 |
| Whole-name matching only (slug, spec title, repos cell or `Repo:` line); no fuzzy match; `done` and `retired` slices stay in | `crav1-explain-existing-system` | `crav1-explain-existing-system/references/picture.md` · 1.26.0 | planned: whole-system ask of the new 2.0 what-do-we-know skill | not yet | decision 23 |
| Missing-slice list: `<slug> — <status> — missing the diagram node and the connection line` (or one of them), status from Notes or Match | `crav1-explain-existing-system` | `crav1-explain-existing-system/references/picture.md` · 1.26.0 | planned: whole-system ask of the new 2.0 what-do-we-know skill | not yet | decision 23 |
| Research marked stale: on every run that opens a spec, quote each stale mark with its path, never clear it | `crav1-explain-existing-system` | `crav1-explain-existing-system/references/missing.md` · 1.37.0 | planned: whole-system ask of the new 2.0 what-do-we-know skill | not yet | decision 23 |
| Ending: a missing slice gives Run next `/crav1-refresh-system-notes`; otherwise `Run next: nothing needed now.`; an empty list never names refresh | `crav1-explain-existing-system` | `crav1-explain-existing-system/SKILL.md` · 1.122.0 | planned: whole-system ask of the new 2.0 what-do-we-know skill | not yet | decision 23 |
| Never runs start, plan, build, refresh, what-do-we-know, or finalize-commit | `crav1-explain-existing-system` | `crav1-explain-existing-system/SKILL.md` · 1.8.0 | planned: whole-system ask of the new 2.0 what-do-we-know skill | not yet | decision 23: as part of what-do-we-know it runs no other skill |

### C140: Explain a technology where this project uses it

Explain one technology in a short or deeper answer, with every place the specs mention it and who owns it, and save it as a note on a yes.

1.x skills: `crav1-explain-tech`. Status: `carried`. 24 functions.

| Function | 1.x skill | 1.x source | 2.0 home | Status | Note |
| --- | --- | --- | --- | --- | --- |
| Explain one technology in chat, tied to where this project's specs use it; read-only | `crav1-explain-tech` | `crav1-explain-tech/SKILL.md` · 1.192.0 | none yet | carried | 2.0 `crav1-2-show-sot` `about-<topic>` searches `sot/` only; it does not explain a technology |
| Input shape `[deeper] [save] <technology> [in <spec, design topic, or architecture>]` | `crav1-explain-tech` | `crav1-explain-tech/SKILL.md` · 1.192.0 | none yet | carried |  |
| No technology named: ask which and stop; headless stops with the `Missing technology` message | `crav1-explain-tech` | `crav1-explain-tech/SKILL.md` · 1.192.0 | none yet | carried |  |
| Choice word `deeper`: the long answer instead of the short one | `crav1-explain-tech` | `crav1-explain-tech/SKILL.md` · 1.192.0 | none yet | carried |  |
| Choice word `save`: append a note to the spec's notes file | `crav1-explain-tech` | `crav1-explain-tech/SKILL.md` · 1.192.0 | none yet | carried |  |
| `route` command splits the words into technology, scope, `deeper`, `save` | `crav1-explain-tech` | `crav1-explain-tech/scripts/explain_tech.py` · 1.192.0 | none yet | carried |  |
| `find` lists every mention in specs, plans, tasks, notes, architecture spec, ADRs, design topics, system notes, with file, line, section, and link | `crav1-explain-tech` | `crav1-explain-tech/scripts/explain_tech.py` · 1.192.0 | none yet | carried |  |
| Name variants match (`Private Link`, `private-link`, `PrivateLink`); `--alias` adds another name | `crav1-explain-tech` | `crav1-explain-tech/scripts/explain_tech.py` · 1.192.0 | none yet | carried |  |
| A design-topic mention is shown as under discussion, not decided (`decided: false`) | `crav1-explain-tech` | `crav1-explain-tech/SKILL.md` · 1.192.0 | none yet | carried |  |
| `in <spec, topic, architecture>` scope limits the search; an unknown scope is refused with the list of specs and topics | `crav1-explain-tech` | `crav1-explain-tech/scripts/explain_tech.py` · 1.192.0 | none yet | carried |  |
| `find` returns owners (ADR deciders, `Owner:` lines, `## Approval needed` names) and the spec to save to | `crav1-explain-tech` | `crav1-explain-tech/scripts/explain_tech.py` · 1.192.0 | none yet | carried |  |
| Short answer: six bold sections in fixed order, 150 to 250 words, then Run next | `crav1-explain-tech` | `crav1-explain-tech/references/answer.md` · 1.192.0 | none yet | carried |  |
| Where it shows up: links come only from `find`; more than four places shows the four most telling and `and N more` | `crav1-explain-tech` | `crav1-explain-tech/references/answer.md` · 1.192.0 | none yet | carried |  |
| Deeper answer: 300 to 900 words, adds `How it fits with the rest of the spec` before the alternative | `crav1-explain-tech` | `crav1-explain-tech/references/answer.md` · 1.192.0 | none yet | carried |  |
| Technology not in the specs: say so plainly, explain in general terms, never invent a spec link, Run next names research | `crav1-explain-tech` | `crav1-explain-tech/references/answer.md` · 1.192.0 | none yet | carried |  |
| A missing fact is "not written down" and names who has it from `owners`; no owner points to `ask research` | `crav1-explain-tech` | `crav1-explain-tech/references/answer.md` · 1.192.0 | none yet | carried |  |
| `check` tests sections, order, word count, no `Next:` line, a Run next block, and that every link file and section exists | `crav1-explain-tech` | `crav1-explain-tech/scripts/explain_tech.py` · 1.192.0 | none yet | carried |  |
| Three sample answers (short, deeper, not in spec) that kit-lint runs `check` on | `crav1-explain-tech` | `crav1-explain-tech/assets/sample-short.md` · 1.192.0 | none yet | carried |  |
| Save card: `Save it (Recommended)` or `Not now`; offered when the answer is tied to one spec | `crav1-explain-tech` | `crav1-explain-tech/SKILL.md` · 1.192.0 | none yet | carried |  |
| `save` without `--yes` writes nothing and shows the path, entry, and card; with `--yes` appends `### <technology> (date)` under `## Technology notes` in `notes.md`, creating file and section | `crav1-explain-tech` | `crav1-explain-tech/references/save.md` · 1.192.0 | none yet | carried |  |
| `save` refuses a link not in the specs, a second note for the same technology on the same day, an unknown spec, and a design topic | `crav1-explain-tech` | `crav1-explain-tech/scripts/explain_tech.py` · 1.192.0 | none yet | carried | a design topic points to `/crav1-design-architecture note <topic>` |
| Headless run saves only when the invocation says `save` | `crav1-explain-tech` | `crav1-explain-tech/references/save.md` · 1.192.0 | none yet | carried |  |
| `ending` gives Run next by case: short (offer `deeper` and `save`), deeper, not in spec (research), saved (`/crav1-finalize-commit`, Uncommitted 1 file) | `crav1-explain-tech` | `crav1-explain-tech/scripts/explain_tech.py` · 1.192.0 | none yet | carried |  |
| Never changes a spec, plan, task, design topic, or ADR; never tells the user to edit a spec file by hand | `crav1-explain-tech` | `crav1-explain-tech/SKILL.md` · 1.192.0 | none yet | carried |  |

### C141: Explain a file, function or diff in plain words

Walk code in run order, give reasons only from code and docs, or teach the language, with a small flowchart, read-only.

1.x skills: `crav1-explain-this-code`. Status: `carried`. 17 functions.

| Function | 1.x skill | 1.x source | 2.0 home | Status | Note |
| --- | --- | --- | --- | --- | --- |
| Explain a file, function, class, selection, or PR or branch diff in chat; read-only | `crav1-explain-this-code` | `crav1-explain-this-code/SKILL.md` · 1.59.0 | none yet | carried | 2.0 has no code-explain skill |
| Target from words, `@`, the editor selection, or a PR (number, URL, "this PR" with a branch diff) | `crav1-explain-this-code` | `crav1-explain-this-code/SKILL.md` · 1.59.0 | none yet | carried |  |
| No target: ask what to explain and stop; headless stops with the `Missing target` message | `crav1-explain-this-code` | `crav1-explain-this-code/SKILL.md` · 1.59.0 | none yet | carried |  |
| A function name matching several places: list the matches and ask which | `crav1-explain-this-code` | `crav1-explain-this-code/SKILL.md` · 1.59.0 | none yet | carried |  |
| Opening question with `What it does (Recommended)`, `What and why`, `Teach the language`; skipped when the wording already answers | `crav1-explain-this-code` | `crav1-explain-this-code/SKILL.md` · 1.59.0 | none yet | carried |  |
| Choice words `what-it-does`, `what-and-why`, `teach-the-language` taken without asking; headless with none stops and lists them | `crav1-explain-this-code` | `crav1-explain-this-code/SKILL.md` · 1.59.0 | none yet | carried |  |
| Reading: follow calls into workspace code; code outside the workspace is named, not described; unreadable parts say `not read: <what> (<why>)` | `crav1-explain-this-code` | `crav1-explain-this-code/SKILL.md` · 1.59.0 | none yet | carried |  |
| `what-it-does` branch: walk-through in run order with file and line per step (inputs, steps, branches, side effects, returns) | `crav1-explain-this-code` | `crav1-explain-this-code/branches/what/BRANCH.md` · 1.106.0 | none yet | carried |  |
| `what-and-why` branch: reasons only from code, specs, plan decisions, system notes, commits; each names its source; else `no stated reason found` | `crav1-explain-this-code` | `crav1-explain-this-code/branches/why/BRANCH.md` · 1.106.0 | none yet | carried |  |
| `teach-the-language` branch: idiom notes at the line, one-line comparison to a known language (asked once, skipped headless), topics to look up | `crav1-explain-this-code` | `crav1-explain-this-code/branches/teach/BRANCH.md` · 1.106.0 | none yet | carried |  |
| Every answer has a small Mermaid flowchart built only from code that was read; an outside call is one labelled node | `crav1-explain-this-code` | `crav1-explain-this-code/SKILL.md` · 1.59.0 | none yet | carried |  |
| Read-only: no code change, nothing written to `docs/` or the kit layout; `git log`, `git blame`, `git diff` are reads | `crav1-explain-this-code` | `crav1-explain-this-code/SKILL.md` · 1.59.0 | none yet | carried |  |
| `Save as .md` offered at the end; on yes show the full path and confirm it | `crav1-explain-this-code` | `crav1-explain-this-code/SKILL.md` · 1.59.0 | none yet | carried |  |
| Saved file name `explain-this-code-<target>-<date>.md` in Downloads by default, never in the repo unless the user names that path | `crav1-explain-this-code` | `crav1-explain-this-code/SKILL.md` · 1.59.0 | none yet | carried |  |
| Saved file header: Covers (paths and line ranges), Based on `<branch>@<sha>` with `(uncommitted changes)`, Mode, Date | `crav1-explain-this-code` | `crav1-explain-this-code/SKILL.md` · 1.59.0 | none yet | carried |  |
| Headless run saves only when the invocation says `save` and names a path; the kit never reads or indexes the saved file | `crav1-explain-this-code` | `crav1-explain-this-code/SKILL.md` · 1.59.0 | none yet | carried |  |
| Never runs explain-existing-system, what-do-we-know, or any other skill | `crav1-explain-this-code` | `crav1-explain-this-code/SKILL.md` · 1.59.0 | none yet | carried |  |

### C142: List, look up and research glossary terms

Show the glossary or one term with its source, research terms with no meaning (docs first, the web only for public terms), and never rewrite a row that has a meaning.

1.x skills: `crav1-glossary`, `crav1-add-to-spec`, `crav1-docs`. Status: `carried`. 38 functions.

| Function | 1.x skill | 1.x source | 2.0 home | Status | Note |
| --- | --- | --- | --- | --- | --- |
| New glossary term added without asking; an existing row is shown old against new and needs a yes; undefined term is `to be researched` | `crav1-add-to-spec` | `crav1-add-to-spec/references/sources-rare.md` · 1.101.0 | none yet | carried |  |
| Glossary rows: new terms added freely; rewriting an existing row shows old and new and waits for a yes | `crav1-docs` | `crav1-docs/concepts/data-policy.md` | none yet | carried |  |
| No word: shows the whole glossary in chat in file order with a count line `<n> terms, <m> to be researched.`; writes nothing and creates no file | `crav1-glossary` | `crav1-glossary/branches/list/BRANCH.md` · 1.101.0 | none yet | carried |  |
| The list ends with the glossary file as a code span, names `as-file`, and when rows need research names `research` | `crav1-glossary` | `crav1-glossary/branches/list/BRANCH.md` · 1.102.0 | none yet | carried |  |
| `as-file` writes the list to `.crav1/glossary-list.md`, overwriting; chat shows only the count line and the path | `crav1-glossary` | `crav1-glossary/branches/as-file/BRANCH.md` · 1.102.0 | none yet | carried |  |
| `as-file` creates `.crav1/.gitignore` with `*`, never touches the repo `.gitignore`, never stages or commits the file | `crav1-glossary` | `crav1-glossary/branches/as-file/BRANCH.md` · 1.102.0 | none yet | carried |  |
| The mode word is `as-file`, not `file`, so a term named `file` still works as a lookup | `crav1-glossary` | `crav1-glossary/SKILL.md` · 1.102.0 | none yet | carried |  |
| `research` fills each `to be researched` row one at a time in file order; `research <term>` fills only that row | `crav1-glossary` | `crav1-glossary/branches/research/BRANCH.md` · 1.101.0 | none yet | carried |  |
| `research <term>` on a row that already has a meaning says what it says and stops | `crav1-glossary` | `crav1-glossary/branches/research/BRANCH.md` · 1.101.0 | none yet | carried |  |
| `<term>` (any other words) answers one term from its row with its source and `From docs/system/glossary.md`; writes and asks nothing | `crav1-glossary` | `crav1-glossary/branches/term/BRANCH.md` · 1.101.0 | none yet | carried |  |
| `<term>` that is `to be researched` runs the research for that one row | `crav1-glossary` | `crav1-glossary/branches/term/BRANCH.md` · 1.101.0 | none yet | carried |  |
| `<term>` not in the glossary: researches it, answers first, then offers `Add <term> to the glossary?` (`Add (Recommended)`, `Skip`) | `crav1-glossary` | `crav1-glossary/branches/term/BRANCH.md` · 1.101.0 | none yet | carried |  |
| An added row goes in sorted place by term, before the first `to be researched` row when it sorts after them | `crav1-glossary` | `crav1-glossary/branches/term/BRANCH.md` · 1.101.0 | none yet | carried |  |
| A kit word is answered from the kit glossary, labelled `Kit glossary`, and never added to the project glossary | `crav1-glossary` | `crav1-glossary/branches/term/BRANCH.md` · 1.101.0 | none yet | carried |  |
| Terms match case-insensitively, and an abbreviation matches its written-out form when the row gives both | `crav1-glossary` | `crav1-glossary/SKILL.md` · 1.101.0 | none yet | carried |  |
| Missing glossary: says `No glossary yet`; List and Research stop, Term goes on and creates the file from the template after a yes | `crav1-glossary` | `crav1-glossary/SKILL.md` · 1.101.0 | none yet | carried |  |
| docs/ first: searches every file under `docs/` (skipping retired specs, the glossary itself, `_template`) and keeps the first clear definition with path and line | `crav1-glossary` | `crav1-glossary/references/research.md` · 1.101.0 | none yet | carried |  |
| A line counts only when it expands the term or says `X is`, `X means`, or `X:` in a definition; a line that only uses the word is not a meaning | `crav1-glossary` | `crav1-glossary/references/research.md` · 1.101.0 | none yet | carried |  |
| Two docs lines that disagree: keep neither, show both with path and line, treat the term as not found | `crav1-glossary` | `crav1-glossary/references/research.md` · 1.101.0 | none yet | carried |  |
| Source precedence for the first clear line: `docs/system/`, specs, research, architecture, notes, sources | `crav1-glossary` | `crav1-glossary/references/research.md` · 1.101.0 | none yet | carried |  |
| A docs meaning is written into the row at once, no question, as the source's shortened words plus a relative file-and-line link | `crav1-glossary` | `crav1-glossary/branches/research/BRANCH.md` · 1.101.0 | none yet | carried |  |
| Public or internal decided before any web search; the default is internal; the personal-data and secrets check runs on the search words | `crav1-glossary` | `crav1-glossary/references/research.md` · 1.101.0 | none yet | carried |  |
| An internal-only term never goes to the web (no search, no fetch, not reworded) and the summary says `Internal term: not searched on the web.` | `crav1-glossary` | `crav1-glossary/references/research.md` · 1.101.0 | none yet | carried |  |
| Web search for a public term uses `<term> abbreviation` only, no names or project words; keeps a meaning only if the page states it and it fits; records URL and date | `crav1-glossary` | `crav1-glossary/references/research.md` · 1.101.0 | none yet | carried |  |
| A web meaning is shown with its URL and written only on yes (`Add this meaning for <term>?`: `Add (Recommended)`, `Skip`) as `Source: <URL> (web, <date>)` | `crav1-glossary` | `crav1-glossary/branches/research/BRANCH.md` · 1.101.0 | none yet | carried |  |
| Several web meanings in one run are asked in one question, one option per term plus `None` | `crav1-glossary` | `crav1-glossary/branches/research/BRANCH.md` · 1.101.0 | none yet | carried |  |
| Headless or bot run asks nothing: lists web meanings under `Waiting for your yes` and guesses under `Guesses waiting` | `crav1-glossary` | `crav1-glossary/references/not-found.md` · 1.105.0 | none yet | carried |  |
| Found nowhere: offers one short guess labelled `(inference, not in the docs)`, with `Correct` or `Needs research`; no guess offers only `Needs research` | `crav1-glossary` | `crav1-glossary/references/not-found.md` · 1.105.0 | none yet | carried |  |
| `Correct` writes the row as `<guess> Source: confirmed in chat (<date>)`; `Needs research` keeps or adds `to be researched` | `crav1-glossary` | `crav1-glossary/references/not-found.md` · 1.105.0 | none yet | carried |  |
| `Needs research` may draft a research request in chat (Term, Seen in, Guess so far, Who may know, Bring back); nothing is written or sent | `crav1-glossary` | `crav1-glossary/references/not-found.md` · 1.105.0 | none yet | carried |  |
| A gap never becomes an open question, a `Pending:` line or a hand-off to show-or-ask-open-questions, so a word never blocks a plan or build | `crav1-glossary` | `crav1-glossary/references/not-found.md` · 1.105.0 | none yet | carried |  |
| Never rewrites a row that already has a meaning; a different meaning is shown side by side and left to add-to-spec | `crav1-glossary` | `crav1-glossary/SKILL.md` · 1.101.0 | none yet | carried |  |
| Research ends with one summary: written from docs, waiting for a yes, routed, still `to be researched` | `crav1-glossary` | `crav1-glossary/branches/research/BRANCH.md` · 1.101.0 | none yet | carried |  |
| Writes only `docs/system/glossary.md` and, in as-file mode, `.crav1/glossary-list.md`; never commits, pushes or opens a PR | `crav1-glossary` | `crav1-glossary/SKILL.md` · 1.101.0 | none yet | carried |  |
| At most one prompt per run; List and As file ask nothing | `crav1-glossary` | `crav1-glossary/SKILL.md` · 1.105.0 | none yet | carried |  |
| Does not mark research stale from a glossary row | `crav1-glossary` | `crav1-glossary/SKILL.md` · 1.101.0 | none yet | carried |  |
| Cross-cutting, later skill: not a starter option, not run by other skills | `crav1-glossary` | `crav1-glossary/SKILL.md` · 1.101.0 | none yet | carried |  |
| Ending: `Run next: nothing needed now.`, plus `Uncommitted:` when a row changed and is not committed | `crav1-glossary` | `crav1-docs/from-glossary.md` · 1.101.0 | none yet | carried |  |

### C143: Install the kit for Cursor, Claude Code or Codex

Project drop-in, user scope, Cursor plugin and Codex vendor tree, listed with `/crav1` after install.

1.x skills: `crav1-docs`. Status: `partial`. 6 functions.

| Function | 1.x skill | 1.x source | 2.0 home | Status | Note |
| --- | --- | --- | --- | --- | --- |
| Install: skills, agents, project instruction and templates bundled with a compact `crav1-docs/` folder | `crav1-docs` | `crav1-docs/install.md` | `v2/install.py` | not yet | partial: 2.0 installs skills, agents and engine at user level; no docs bundle |
| Project drop-in copy for Cursor and for Claude Code, committed with the repo | `crav1-docs` | `crav1-docs/install.md` | none yet | dropped (decision 24, 2026-12-02) | no project drop-ins in 2.0; 2.0 installs at user level, and the project keeps only a kit version pin |
| User scope for a client project: plugin or `~/.claude`, never committed into the repo | `crav1-docs` | `crav1-docs/install.md` | `v2/install.py` | ported (test_install.py::Install::test_no_1x_installs_and_round_trips) | 2.0 installs `~/.claude/skills/crav1-2-*` and a Cursor local plugin, and leaves `CLAUDE.md` alone |
| Cursor plugin from a team marketplace or a local plugin | `crav1-docs` | `crav1-docs/install.md` | `v2/install.py` | not yet | partial: 2.0 installs a local plugin `crav1-2` only |
| Codex vendor tree with `agents/openai.yaml` and `$crav1-` commands | `crav1-docs` | `crav1-docs/install.md` · 1.203.0 | `v2/install.py` | not yet | decision 25: 2.0 installs Codex at user level with `$crav1-2-` commands (new row under C145); 2.0 skips Codex today |
| Slash commands appear after install; type `/crav1` to list; reload or restart the host | `crav1-docs` | `crav1-docs/install.md` | none yet | not yet |  |

### C144: Update the installed kit to a published release

Overlay a release tag with a three-way merge, keep project files, run migrations, and commit once after a yes.

1.x skills: `crav1-update-kit`, `crav1-docs`. Status: `superseded by the 2.0 updater` (decision 24). 37 functions, 3 of them new by decision 24.

| Function | 1.x skill | 1.x source | 2.0 home | Status | Note |
| --- | --- | --- | --- | --- | --- |
| Keeping the kit updated: `/crav1-update-kit`, first-jump `crav1-update-kit.py` release asset, manual copy table | `crav1-docs` | `crav1-docs/install.md` | `v2/install.py` | not yet | decision 24: the 2.0 updater reruns `v2/install.py` from a release tag; 2.0 install refuses a 1.x older than 1.205.0 (`test_install.py`) |
| Update the installed kit on the current branch to a published release; default is the latest 1.x tag | `crav1-update-kit` | `crav1-update-kit/SKILL.md` · 1.131.0 | planned: 2.0 updater over `v2/install.py` | not yet | decision 24: at user level, not on a branch; partial: `v2/install.py` only installs 2.0 and has no update-in-place or version resolution |
| Optional `to vX.Y.Z`; a 2.0 tag such as `v2.0.0-alpha.1` is not offered as a 1.x target | `crav1-update-kit` | `crav1-update-kit/SKILL.md` · 1.205.0 | planned: 2.0 updater over `v2/install.py` | not yet | decision 24 |
| Target must be a published `vX.Y.Z` tag; `main`, a branch, a commit or an open pull request is refused in one line | `crav1-update-kit` | `crav1-update-kit/scripts/update_kit.py` · 1.131.0 | planned: 2.0 updater over `v2/install.py` | not yet | decision 24: the updater installs from a release tag |
| Not a starter option; moves no lane, never switches branches, a paused walk stays on the branch | `crav1-update-kit` | `crav1-update-kit/SKILL.md` · 1.131.0 | planned: 2.0 updater over `v2/install.py` | not yet | decision 24 |
| `detect` reads the installed version from `plugin.json`, the `Kit version:` line or the changelog heading, and reports the install mode (drop-in, plugin, user scope) | `crav1-update-kit` | `crav1-update-kit/scripts/update_kit.py` · 1.131.0 | planned: 2.0 updater over `v2/install.py` | not yet | decision 24: user level only; the installed version is compared with the project's kit version pin |
| The kit source checkout is refused (no overlay onto itself); no install found is refused | `crav1-update-kit` | `crav1-update-kit/scripts/update_kit.py` · 1.131.0 | none yet | dropped (decision 24, 2026-12-02) | the overlay is not ported, so there is nothing to overlay onto the kit checkout |
| First jump downloads the `crav1-update-kit.py` release asset, with bash and PowerShell 5.1 forms and a Windows interpreter note | `crav1-update-kit` | `crav1-update-kit/references/heads-up.md` · 1.131.0 | planned: 2.0 updater over `v2/install.py` | not yet | decision 24: the first 2.0 install runs `v2/install.py` from a release tag |
| `available` prints `Kit update available: <installed> -> <latest>`, read-only, 5 second timeout; walks show it | `crav1-update-kit` | `crav1-update-kit/scripts/update_kit.py` · 1.198.0 | planned: 2.0 updater over `v2/install.py` | not yet | decision 24; see also the pin mismatch warning (new row below) |
| Heads-up card before any write: branch, only this branch changes, merge the base in (never rebase), uncommitted kit and project files, versions, plan counts, clashes | `crav1-update-kit` | `crav1-update-kit/references/heads-up.md` · 1.131.0 | none yet | dropped (decision 24, 2026-12-02) | overlay heads-up; a user-level install changes no branch and no project kit files |
| Card words `yes, write and commit (Recommended)`, `write only`, `stop`; free text `<path>: keep` or `take` per clash | `crav1-update-kit` | `crav1-update-kit/SKILL.md` · 1.131.0 | none yet | dropped (decision 24, 2026-12-02) | overlay card; a user-level install has no repo writes or clashes to settle |
| Only the user's yes in this run counts; an agent, a bot or an earlier chat does not; `--yes` only after | `crav1-update-kit` | `crav1-update-kit/references/heads-up.md` · 1.131.0 | planned: 2.0 updater over `v2/install.py` | not yet | decision 24 |
| A null card (nothing to commit) says so and stops with no card; no commit option when repo writes are zero | `crav1-update-kit` | `crav1-update-kit/SKILL.md` · 1.208.0 | planned: 2.0 updater over `v2/install.py` | not yet | decision 24: an install that is already current says so and stops |
| Plugin and user-scope installs get advice only (marketplace refresh, local plugin copy, Claude Code copy); no apply and no commit | `crav1-update-kit` | `crav1-update-kit/references/plugin.md` · 1.131.0 | planned: 2.0 updater over `v2/install.py` | not yet | decision 24: the updater installs at user level itself instead of giving advice |
| `fetch` clones a release tag into a short temp folder with long paths on and autocrlf off, and refuses an unclean or incomplete checkout | `crav1-update-kit` | `crav1-update-kit/references/overlay.md` · 1.190.0 | planned: 2.0 updater over `v2/install.py` | not yet | decision 24: the updater fetches the release tag the same way |
| Plan classifies each kit file as update, merge, add, delete, clash, left extra or unchanged; unchanged paths only counted unless `--list-unchanged` | `crav1-update-kit` | `crav1-update-kit/scripts/update_kit.py` · 1.131.0 | none yet | dropped (decision 24, 2026-12-02) | the overlay is not ported |
| Three-way merge of old release, local file and new release; overlapping edits are a clash and refuse to write without `keep` or `take` | `crav1-update-kit` | `crav1-update-kit/references/overlay.md` · 1.131.0 | none yet | dropped (decision 24, 2026-12-02) | the overlay is not ported; no project drop-ins in 2.0 |
| CRLF and LF compare equal; the written file keeps its own line endings or `.gitattributes` eol | `crav1-update-kit` | `crav1-update-kit/references/overlay.md` · 1.132.0 | none yet | dropped (decision 24, 2026-12-02) | part of the overlay, which is not ported |
| Replaces only kit-owned paths per vendor (skill tree, `crav1-` agents, agent assets, project instruction file) from `vendors.json` | `crav1-update-kit` | `crav1-update-kit/references/overlay.md` · 1.201.0 | none yet | dropped (decision 24, 2026-12-02) | part of the overlay; no kit-owned paths live in the project in 2.0 |
| A file the new release dropped is deleted only if the local copy matches the old release; project files added inside kit folders are left and listed | `crav1-update-kit` | `crav1-update-kit/references/overlay.md` · 1.131.0 | none yet | dropped (decision 24, 2026-12-02) | part of the overlay; the user-level install record already keeps a locally edited file (C147) |
| Copied spec and system templates are replaced only when unedited apart from line endings; edited or never-copied templates are left and listed | `crav1-update-kit` | `crav1-update-kit/references/overlay.md` · 1.131.0 | none yet | dropped (decision 24, 2026-12-02) | part of the overlay; no kit copy lives in the project in 2.0 |
| Never writes specs, walk and build progress, plans, tasks, notes, playbooks, environments, research, sources, build map or a product `AGENTS.md` | `crav1-update-kit` | `crav1-update-kit/references/overlay.md` · 1.131.0 | planned: 2.0 updater over `v2/install.py` | not yet | decision 24: the updater writes at user level, and in the project at most the kit version pin |
| Stale saved commit-style rules are rewritten or deleted in the same yes; a hand-edited rule is left and listed in `style_rules_left` | `crav1-update-kit` | `crav1-update-kit/references/overlay.md` · 1.176.0 | none yet | not yet | decision 24 does not say whether 2.0 keeps saved style rules in the project; open |
| Migrations from `migrations.json` are picked by version window, dry-run first, and offered as `apply (Recommended)`, `leave`, `stop` | `crav1-update-kit` | `crav1-update-kit/references/migrations.md` · 1.131.0 | none yet | not yet | decision 24 does not say how a 2.0 update migrates project files; open |
| A migration step touching `walk-progress.md` is blocked; migration edits stay unstaged and out of the kit commit | `crav1-update-kit` | `crav1-update-kit/references/migrations.md` · 1.131.0 | none yet | not yet | decision 24 does not say how a 2.0 update migrates project files; open |
| One commit `Update CRAV1 kit vA to vB` staging only files the release trees ship; project files stay unstaged | `crav1-update-kit` | `crav1-update-kit/references/overlay.md` · 1.205.0 | none yet | not yet | decision 24: the repo holds only the kit version pin; whether the updater commits a pin change is open |
| The script cannot push; a push happens only if the user's own message already asked for it | `crav1-update-kit` | `crav1-update-kit/references/heads-up.md` · 1.131.0 | planned: 2.0 updater over `v2/install.py` | not yet | decision 24 |
| Never switches branches and never rebases; other branches keep the old kit until the base is merged in | `crav1-update-kit` | `crav1-update-kit/SKILL.md` · 1.131.0 | planned: 2.0 updater over `v2/install.py` | not yet | decision 24: the kit no longer lives on a branch; a branch whose pin differs gets the mismatch warning |
| Output report: installed version and source, target tag, branch, files updated, merged, deleted, left and clashed, commit message, reload note | `crav1-update-kit` | `crav1-update-kit/SKILL.md` · 1.131.0 | planned: 2.0 updater over `v2/install.py` | not yet | decision 24 |
| Ending via `update_kit.py ending`: Run next with a `Developer: Reload Window` line, and a resume command for each open design topic | `crav1-update-kit` | `crav1-update-kit/SKILL.md` · 1.178.0 | planned: 2.0 updater over `v2/install.py` | not yet | decision 24 |
| 2.0 updater: reruns `v2/install.py` from a published release tag at user level | none (new) | owner decision 24, 2026-12-02 | planned: 2.0 updater over `v2/install.py` | not yet (new by decision 24) | |
| Kit version pin: the project repo keeps a small file naming the kit version it expects | none (new) | owner decision 24, 2026-12-02 | planned: kit version pin in the project repo | not yet (new by decision 24) | the only kit file in a 2.0 project; partial: `.crav1-2/engine.json` names the engine version of the project, shown by `stamp` and written only with `stamp yes` or by a write from a newer engine (test_stamp.py::StampWord::test_dry_by_default_and_writes_only_with_yes, ::OlderEngine::test_never_writes_and_warns); every writing word from a newer engine raises it, so it records the newest engine that wrote, not a version the project chose |
| The updater and the ready check warn when the installed kit differs from the project's version pin | none (new) | owner decision 24, 2026-12-02 | planned: 2.0 updater and `v2/skills/crav1-2-ready-check/` | not yet (new by decision 24) | the ready check only warns; it stays read-only; partial: the ready check and every other read-only word warn once with the exact command when the engine is newer than the stamp, and write nothing; an older engine warns and never writes (test_stamp.py::Readers::test_read_only_words_warn_once_and_write_nothing, ::OlderEngine::test_never_writes_and_warns); there is no updater |
| `/crav1-update-kit` writes the always-on rule into one marked block of the project's `AGENTS.md`, or `.grok/rules/crav1.md` when the project has `.grok/`; text outside the block is never changed | `crav1-update-kit` | `crav1-update-kit/references/overlay.md` · 1.219.0 | none yet | not yet | `crav1.mdc` stays for the editor |
| `update_kit.py` gives git at most 80 paths, or about 6,000 characters, per call (ignore check, stage, forced stage, unstage) | `crav1-update-kit` | `crav1-update-kit/scripts/update_kit.py` · 1.220.1 | none yet | not yet | Windows command-line limit |
| A failed kit commit refuses with git's reason, says `Nothing was committed`, unstages what it staged and ends with the `Uncommitted:` line | `crav1-update-kit` | `crav1-update-kit/scripts/update_kit.py` · 1.220.1 | none yet | not yet | |
| Plan and apply answers give counts; more than 40 changed paths go to a file; the ending says updated, not installed, when kit 2.0 was already there; `update_kit.py fetch --help` shows its own help | `crav1-update-kit` | `crav1-update-kit/SKILL.md` · 1.221.0 | none yet | not yet | |

### C145: Add or remove a vendor such as Codex

Install or remove one vendor's kit files from the installed release and print its command prefix.

1.x skills: `crav1-update-kit`. Status: `not yet`. 12 functions, 1 of them new by decision 25.

| Function | 1.x skill | 1.x source | 2.0 home | Status | Note |
| --- | --- | --- | --- | --- | --- |
| Vendor table `vendors.json`: Cursor, Claude Code and Codex install; Copilot is listed but not installed; unknown vendor refused in one line | `crav1-update-kit` | `crav1-update-kit/references/vendors.md` · 1.201.0 | planned: user-level vendors in `v2/install.py` | not yet | decision 25: Cursor, Claude Code and Codex at user level |
| `.crav1/kit.json` holds the vendor list; when missing, vendors are inferred from marker files and the same yes writes it | `crav1-update-kit` | `crav1-update-kit/references/vendors.md` · 1.204.0 | planned: user-level vendors in `v2/install.py` | not yet | decision 24: no project drop-in, so where 2.0 keeps the vendor list (install record or project) is open |
| `detect` reports `vendors` and `vendors_from`; `vendors --root .` lists each vendor's folder and skill count and writes nothing | `crav1-update-kit` | `crav1-update-kit/scripts/update_kit.py` · 1.201.0 | planned: user-level vendors in `v2/install.py` | not yet | decision 25 |
| `add <vendor>` (for example `add codex`) plans from the installed release tag, so other vendors are not upgraded | `crav1-update-kit` | `crav1-update-kit/references/vendors.md` · 1.204.0 | planned: user-level vendors in `v2/install.py` | not yet | decision 25 |
| Add card `Add Codex on <branch>?` with the update card words and clash `keep` or `take` | `crav1-update-kit` | `crav1-update-kit/references/vendors.md` · 1.204.0 | planned: user-level vendors in `v2/install.py` | not yet | decision 25; decision 24: a user-level add is not on a branch and has no clash words |
| Add applies only that vendor's files and `.crav1/kit.json`, commits `Add CRAV1 kit vendor codex vX.Y.Z`, and a second apply changes nothing | `crav1-update-kit` | `crav1-update-kit/references/vendors.md` · 1.204.0 | planned: user-level vendors in `v2/install.py` | not yet | decision 25; decision 24: a user-level add makes no project commit |
| `remove <vendor>` deletes kit-owned files that match the installed release; an edited file is a clash; other vendors and `crav1-2-` paths stay | `crav1-update-kit` | `crav1-update-kit/references/vendors.md` · 1.204.0 | planned: user-level vendors in `v2/install.py` | not yet | decision 25 |
| Remove commits `Remove CRAV1 kit vendor codex vX.Y.Z`; add and remove together in one run are refused | `crav1-update-kit` | `crav1-update-kit/references/vendors.md` · 1.204.0 | planned: user-level vendors in `v2/install.py` | not yet | decision 25; decision 24: a user-level remove makes no project commit |
| Vendor changes never write `AGENTS.md`, copilot instructions, specs, plans, tasks or notes | `crav1-update-kit` | `crav1-update-kit/references/vendors.md` · 1.204.0 | planned: user-level vendors in `v2/install.py` | not yet | decision 25 |
| `--vendor codex` prints Run next commands with the `$crav1-` prefix; default stays `/` | `crav1-update-kit` | `crav1-update-kit/scripts/vendor_prefix.py` · 1.201.0 | planned: user-level vendors in `v2/install.py` | not yet | decision 25: 2.0 uses the `$crav1-2-` prefix on Codex |
| Codex add or remove ending adds `Restart Codex so the new skills load.`; Uncommitted line when files were written and not committed | `crav1-update-kit` | `crav1-update-kit/references/vendors.md` · 1.204.0 | planned: user-level vendors in `v2/install.py` | not yet | decision 25 |
| 2.0 installs and removes Codex at user level, like Cursor and Claude Code, with `$crav1-2-` commands | none (new) | owner decision 25, 2026-12-02 | planned: user-level vendors in `v2/install.py` | not yet (new by decision 25) | replaces today's "2.0 install skips Codex" (C147) |

### C146: Turn early-access flags on and off

List, turn on and turn off flags in a local, ignored file.

1.x skills: `crav1-update-kit`. Status: `not yet`. 7 functions, 1 of them new by decision 26.

| Function | 1.x skill | 1.x source | 2.0 home | Status | Note |
| --- | --- | --- | --- | --- | --- |
| `flags-list` shows the flag registry and which flags are on; writes nothing and takes no names | `crav1-update-kit` | `crav1-update-kit/references/flags.md` · 1.206.0 | planned: 2.0 early-access flags | not yet | decision 26: the flag mechanism stays in 2.0 |
| `flags-on <flag>` turns a flag on and `flags-off <flag>` turns it off; one command may name several flags | `crav1-update-kit` | `crav1-update-kit/references/flags.md` · 1.206.0 | planned: 2.0 early-access flags | not yet | decision 26 |
| An unknown flag name is refused in one line naming the known flags; known names still apply; a stored unknown flag is kept and reported | `crav1-update-kit` | `crav1-update-kit/scripts/flags.py` · 1.206.0 | planned: 2.0 early-access flags | not yet | decision 26 |
| Flags write only `.crav1/flags.local.json` and a `flags.local.json` line in `.crav1/.gitignore`; an existing `*` stays; project `.gitignore` untouched | `crav1-update-kit` | `crav1-update-kit/references/flags.md` · 1.206.0 | planned: 2.0 early-access flags | not yet | decision 26 |
| Unreadable flag file gives one plain line and the command continues with no flags | `crav1-update-kit` | `crav1-update-kit/scripts/flags.py` · 1.206.0 | planned: 2.0 early-access flags | not yet | decision 26 |
| Registry entry `kit2` (experimental); with no flag file nothing about kit 2.0 is printed | `crav1-update-kit` | `crav1-update-kit/scripts/flags.py` · 1.206.0 | none yet | not yet | decision 26: `kit2` stays while 1.x and 2.0 ship side by side and is dropped at the 2.0 release |
| General early-access flag mechanism in 2.0: list, turn on and turn off flags for 2.0 features | none (new) | owner decision 26, 2026-12-02 | planned: 2.0 early-access flags | not yet (new by decision 26) | C146 stays in 2.0 after `kit2` goes |

### C147: Install or remove kit 2.0 beside 1.x

With the `kit2` flag, install kit 2.0 at user level, offer to remove it when the flag is off, and protect project data.

1.x skills: `crav1-update-kit`. Status: `partial`. 17 functions.

| Function | 1.x skill | 1.x source | 2.0 home | Status | Note |
| --- | --- | --- | --- | --- | --- |
| The 1.x update never writes, stages or deletes a `crav1-2-` skill or agent, `.crav1-2/` or `sot/` | `crav1-update-kit` | `crav1-update-kit/SKILL.md` · 1.205.0 | `v2/tests/test_onex_regression.py` | ported (test_onex_regression.py::Regression::test_plan_apply_and_remove_leave_v2_bytes) | covers plan, apply and vendor remove; staging in the commit is not asserted |
| `flags-on kit2` records the flag only; the update that follows installs kit 2.0 | `crav1-update-kit` | `crav1-update-kit/references/flags.md` · 1.206.0 | `v2/README.md` | not yet | decision 26: kept while 1.x and 2.0 ship side by side, dropped at the 2.0 release; partial: README describes the path; no 2.0 test covers the flag file |
| Kit 2.0 installs at user level (Cursor local plugin, Claude Code skills and agents, engine copy, install record) through `v2/install.py` | `crav1-update-kit` | `crav1-update-kit/references/flags.md` · 1.206.0 | `v2/install.py` | ported (test_install.py::Install::test_no_1x_installs_and_round_trips) | |
| Kit 2.0 install dry-run reports the 1.x check and writes nothing | `crav1-update-kit` | `crav1-update-kit/references/flags.md` · 1.206.0 | `v2/install.py` | ported (test_install.py::Install::test_no_1x_installs_and_round_trips) | dry-run assertion is the first step of that test |
| Kit 2.0 install is refused when an installed 1.x is older than 1.205.0 and allowed from 1.205.0 | `crav1-update-kit` | `crav1-update-kit/references/flags.md` · 1.206.0 | `v2/install.py` | ported (test_install.py::Install::test_old_1x_is_refused_and_a_current_1x_is_allowed) | |
| Kit 2.0 install skips Codex and says why (1.x Codex lives in the project, not the user folder) | `crav1-update-kit` | `crav1-update-kit/references/flags.md` · 1.206.0 | `v2/install.py` | ported (test_install.py::Install::test_no_1x_installs_and_round_trips) | decision 25 replaces the skip with Codex at user level (new row under C145); this test must change when that lands |
| Kit 2.0 fetched from the newest published `v2.0.0-*` pre-release by the same temp clone as `fetch`; stable `v2.0.0` and `v2.0.1-*` are not matched | `crav1-update-kit` | `crav1-update-kit/scripts/update_kit.py` · 1.210.0 | none yet | not yet | |
| A failed 2.0 lookup or fetch falls back to the bundled tree and the line says a newer 2.0 may exist | `crav1-update-kit` | `crav1-update-kit/references/flags.md` · 1.210.0 | none yet | not yet | |
| `kit2_line` names the version to install and the version installed now; plan dry-runs the install and apply runs it after the kit files | `crav1-update-kit` | `crav1-update-kit/references/overlay.md` · 1.206.0 | `v2/install.py` | not yet | partial: `status` reports installed and changed files but no to-install versus installed line |
| Only a newer kit 2.0 to install gives card `install-kit2 (Recommended)` or `stop`, with no commit; already current gives no card | `crav1-update-kit` | `crav1-update-kit/SKILL.md` · 1.208.0 | none yet | not yet | decision 26: kept while 1.x and 2.0 ship side by side, dropped at the 2.0 release |
| With `kit2` off and kit 2.0 installed, the update offers `uninstall-kit2 (Recommended)` or `keep-kit2` | `crav1-update-kit` | `crav1-update-kit/references/flags.md` · 1.206.0 | none yet | not yet | decision 26: kept while 1.x and 2.0 ship side by side, dropped at the 2.0 release |
| `uninstall-kit2` removes only files listed in the install record and keeps a locally edited one | `crav1-update-kit` | `crav1-update-kit/references/flags.md` · 1.206.0 | `v2/install.py` | ported (test_install.py::Install::test_no_1x_installs_and_round_trips) | tests the 2.0 installer's `uninstall`; the 1.x `uninstall-kit2` word wrapper is not tested here; decision 26: the word is dropped at the 2.0 release |
| Kit 2.0 uninstall never removes project `sot/`, `.crav1-2/events.jsonl` or other protected paths | `crav1-update-kit` | `crav1-update-kit/references/flags.md` · 1.206.0 | `v2/install.py` | ported (test_install.py::Install::test_uninstall_leaves_project_state_and_protected_paths) | |
| `uninstall-kit2` dry-run deletes nothing | `crav1-update-kit` | `crav1-update-kit/references/flags.md` · 1.206.0 | `v2/install.py` | ported (test_install.py::Install::test_dry_run_uninstall_deletes_nothing) | |
| Ending when only kit 2.0 changed says it was installed in the user folder and to reload; when nothing changed says `nothing needed now` | `crav1-update-kit` | `crav1-update-kit/SKILL.md` · 1.190.0 | none yet | not yet | |
| Ending when repo kit and kit 2.0 are both current says nothing to do, with no reload line | `crav1-update-kit` | `crav1-update-kit/SKILL.md` · 1.210.0 | none yet | not yet | |
| After an update the kit 2.0 line says `Now X; was Y` | `crav1-update-kit` | `crav1-update-kit/references/overlay.md` · 1.221.0 | none yet | not yet | |

### C148: Try a kit change on a real project before release

Maintainer dry run of a kit pull request or branch in a temp worktree, with one copyable report.

1.x skills: `crav1-update-kit`. Status: `not yet`. 10 functions, 1 of them new by decision 24.

| Function | 1.x skill | 1.x source | 2.0 home | Status | Note |
| --- | --- | --- | --- | --- | --- |
| Maintainer dry run: try a kit pull request (`--pr N`) or branch (`--branch`) on a real project, shallow-cloned to temp | `crav1-update-kit` | `scripts/kit_dry_run.py` · 1.199.0 | planned: 2.0 PR dry run with a user-level install | not yet | decision 24; hidden maintainer tool, never copied into a project |
| Dry run: runs the kit's own update, then `walk_progress.py start` and `readiness --text` (plus `--extra`) in a detached temp worktree of the project | `crav1-update-kit` | `scripts/kit_dry_run.py` · 1.199.0 | planned: 2.0 PR dry run with a user-level install | not yet | decision 24: installs the PR branch at user level for the test instead of overlaying the project; 2.0 has `compare-1x` on the ready check, not an update dry run |
| Dry run: tries the head as if `origin/main` were merged in; a conflict falls back to the branch and names main-only files, never as deletes | `crav1-update-kit` | `scripts/kit_dry_run.py` · 1.209.0 | planned: 2.0 PR dry run with a user-level install | not yet | decision 24 |
| Dry run: a `--spec` placeholder or a name that matches no spec stops before the update and lists the spec slugs | `crav1-update-kit` | `scripts/kit_dry_run.py` · 1.209.0 | planned: 2.0 PR dry run with a user-level install | not yet | decision 24 |
| Dry run: `--add <vendor>` (repeatable) plans and applies that vendor in the worktree, then lists each vendor's folder and skill count | `crav1-update-kit` | `scripts/kit_dry_run.py` · 1.201.0 | planned: 2.0 PR dry run with a user-level install | not yet | decision 24: the vendor is installed at user level for the test; decision 25 |
| Dry run: prints `Flags: none` or the flags that are on, and dry-runs the kit 2.0 install step | `crav1-update-kit` | `scripts/kit_dry_run.py` · 1.206.0 | planned: 2.0 PR dry run with a user-level install | not yet | decision 24; decision 26 |
| Dry run: a progress line as each step starts, a dot while a long step runs; update detect and plan summarised to counts | `crav1-update-kit` | `scripts/kit_dry_run.py` · 1.205.0 | planned: 2.0 PR dry run with a user-level install | not yet | decision 24 |
| Dry run: one block between `===== COPY FROM HERE =====` and `===== COPY TO HERE =====`, saved in temp and copied to the clipboard when a tool is there | `crav1-update-kit` | `scripts/kit_dry_run.py` · 1.199.0 | planned: 2.0 PR dry run with a user-level install | not yet | decision 24 |
| Dry run: never commits, pushes or fetches into the project; removes the worktree and temp folders in a finally block | `crav1-update-kit` | `scripts/kit_dry_run.py` · 1.199.0 | planned: 2.0 PR dry run with a user-level install | not yet | decision 24 |
| PR dry run installs the kit PR branch at user level for a test, instead of overlaying the project | none (new) | owner decision 24, 2026-12-02 | planned: 2.0 PR dry run with a user-level install | not yet (new by decision 24) | how the released install is restored after the test is open |

### C149: Draft a reply to questions asked of you

Find questions in new information that are addressed to you, draft a reply from the specs and notes with their sources, shown only and never sent, or say what is missing.

1.x skills: `crav1-add-to-spec`. Status: `not yet`. 3 functions.

| Function | 1.x skill | 1.x source | 2.0 home | Status | Note |
| --- | --- | --- | --- | --- | --- |
| `Asked of you:` add-to-spec finds questions in the source addressed to you and lists them in its ending | `crav1-add-to-spec` | `crav1-add-to-spec/references/asked-of-you.md` · 1.220.0 | none yet | not yet | `asked_of_you.py` |
| Each question asked of you gets a card: draft a reply from the specs and notes with their sources, in the source's language, shown only and never sent; or skip it | `crav1-add-to-spec` | `crav1-add-to-spec/references/asked-of-you.md` · 1.220.0 | none yet | not yet | |
| When the specs cannot answer a question asked of you, the run says what is missing and offers an ask draft | `crav1-add-to-spec` | `crav1-add-to-spec/references/asked-of-you.md` · 1.220.0 | none yet | not yet | |

### C150: Guide a manual task step by step with checks

Pause a walk at a manual, secret, host-setup or live task with a guided checklist, check each step read-only, explain a step on request, and tick the task on a later **Done?**.

1.x skills: `crav1-build-walk`, `crav1-plan-from-spec`. Status: `not yet`. 8 functions.

| Function | 1.x skill | 1.x source | 2.0 home | Status | Note |
| --- | --- | --- | --- | --- | --- |
| A build walk that reaches a manual, secret, host-setup or live task pauses with a guided checklist instead of "do this yourself": setup, pre-check, action, wait, verify, resume, each with a what-and-why line and its own copy-ready block | `crav1-build-walk` | `crav1-build-walk/references/manual-step.md` · 1.221.0 | none yet | not yet | |
| The kit runs a read-only check after each guided step and moves on only when it passes; a step with no check is confirmed by eye | `crav1-build-walk` | `crav1-build-walk/scripts/manual_step.py` · 1.221.0 | none yet | not yet | |
| `how <n>` explains a guided step: how to open each tool it names, the folder, the commands in order, and what success and anything else look like, with the next action for each | `crav1-build-walk` | `crav1-build-walk/references/manual-step.md` · 1.221.0 | none yet | not yet | rewritten for beginners in 1.222.0 |
| The walk can write a step-by-step script that asks before every step, show the whole checklist at once, or park the task as waiting on you and go on with the tasks that can start | `crav1-build-walk` | `crav1-build-walk/references/manual-step-write.md` · 1.221.0 | none yet | not yet | |
| The plan writes the guided steps when it creates a manual task | `crav1-plan-from-spec` | `crav1-plan-from-spec/references/manual-steps.md` · 1.221.0 | none yet | not yet | |
| On the next run the walk asks **Done?** first, runs the checks, records verify and ticks the task, or records it as done and waiting on a check that can only pass later; the yes records the steps it never ran with the tick, in one commit | `crav1-build-walk` | `crav1-build-walk/references/manual-step.md` · 1.221.0 | none yet | not yet | one commit added in 1.222.0 |
| Every guided step but the last states its expected result (for a query, which rows and values pass; for an action, what success looks like) and what a different result means; a step without them is refused and `kit-lint` flags one | `crav1-build-walk` | `crav1-build-walk/scripts/manual_step.py` · 1.222.0 | none yet | not yet | |
| A gate check comes before any setup or action, every command names who runs it (you, the kit or the host tool), a read-back check strips carriage returns, and a "no output" action is followed by a read-only verify step; the drafter and `kit-lint` refuse the rest | `crav1-build-walk` | `crav1-build-walk/references/manual-step-write.md` · 1.226.0 | none yet | not yet | |

### C151: Maintain the kit: release headings, skill markers and session reviews

Maintainer tools in the kit repo: one script for the changelog release headings with a lint check, the skill-files marker check, and an opt-in review of a kit session.

1.x skills: `crav1-session-review`, `crav1-docs`. Status: `not yet`. 5 functions.

| Function | 1.x skill | 1.x source | 2.0 home | Status | Note |
| --- | --- | --- | --- | --- | --- |
| Maintainer session review (opt-in): a script turns a Claude Code session into a small anonymised digest of its kit-relevant parts, and a checklist skill reviews it against known issues and writes a short report | `crav1-session-review` | `maintainer/crav1-session-review/SKILL.md` · 1.221.0 | none yet | not yet | a plain install never installs it |
| `session_digest.py` reads `--terms` with `utf-8-sig` and strips U+FEFF, skips a line with `=>` and an empty side with one warning, counts terms matched, and counts section headings against `--budget` | `crav1-session-review` | `maintainer/crav1-session-review/scripts/session_digest.py` · 1.230.0 | none yet | not yet | |
| A skill's `Skill files:` marker and its script's version are bumped together; the skill-docs check fails a skill that changes its files without bumping the marker, or whose marker and script version differ | `crav1-docs` | `scripts/check-skill-docs-touched.py` · 1.227.0 | none yet | not yet | |
| `scripts/changelog.py` owns the release headings of both changelogs: `add`, `edit`, `update --released`/`--unreleased` and `read`, keeping the rest of the file byte for byte; a refusal exits 2 without writing | `crav1-docs` | `scripts/changelog.py` · 1.229.0 | none yet | not yet | |
| Kit lint runs `changelog.py check` on both lines and fails an `(unreleased)` version whose tag exists, an older dated version with no tag, a newest heading that differs from its plugin file, and an out-of-order, duplicate or malformed heading | `crav1-docs` | `scripts/changelog.py` · 1.229.0 | none yet | not yet | |

## Appendix A: per-skill summary

Counts per 1.x skill, by status, after the owner decisions of 2026-12-02, the refresh of 2026-12-13, the alpha.22 marks of 2026-12-15, the alpha.23 marks of 2026-12-16, the alpha.24 run 1 marks (verify) of 2026-12-16 and the alpha.24 run 2 marks (review) of 2026-12-16. 50 skill folders (49 kit skills and the maintainer skill `crav1-session-review`), 2,759 functions, plus 24 new rows that the decisions add with no 1.x skill. The last column names the capabilities that hold the skill's rows.

| 1.x skill | Functions | ported | folded | superseded | dropped | carried | not yet | Capabilities |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| [crav1-add-to-spec](#crav1-add-to-spec) | 212 | 9 | 1 | 26 | 12 | 2 | 162 | C021, C022, C023, C024, C025, C026, C027, C028, C030, C031, C032, C033, C034, C035, C036, C037, C038, C045, C046, C048, C073, C130, C142, C149 |
| [crav1-ado-sync](#crav1-ado-sync) | 62 | 0 | 0 | 0 | 0 | 62 | 0 | C119, C120, C121, C122, C123 |
| [crav1-build-features](#crav1-build-features) | 28 | 0 | 0 | 0 | 0 | 0 | 28 | C048, C088, C089, C090 |
| [crav1-build-tasks](#crav1-build-tasks) | 52 | 3 | 0 | 0 | 0 | 0 | 49 | C046, C086, C087, C089, C090 |
| [crav1-build-walk](#crav1-build-walk) | 128 | 21 | 0 | 0 | 0 | 0 | 107 | C006, C035, C090, C091, C092, C093, C094, C095, C096, C097, C098, C132, C150 |
| [crav1-bundle-to-specs](#crav1-bundle-to-specs) | 46 | 0 | 1 | 1 | 0 | 1 | 43 | C013, C014, C015, C030, C031, C032, C050 |
| [crav1-create-feature-branch](#crav1-create-feature-branch) | 31 | 0 | 0 | 0 | 0 | 0 | 31 | C020, C089, C090 |
| [crav1-design-architecture](#crav1-design-architecture) | 86 | 5 | 0 | 0 | 0 | 0 | 81 | C056, C057, C058, C059, C060 |
| [crav1-design-ui](#crav1-design-ui) | 31 | 0 | 0 | 0 | 0 | 31 | 0 | C063, C064 |
| [crav1-docs](#crav1-docs) | 177 | 26 | 6 | 0 | 2 | 13 | 130 | C001, C002, C003, C004, C005, C006, C007, C008, C023, C028, C030, C031, C032, C033, C034, C046, C055, C073, C086, C089, C119, C125, C126, C130, C142, C143, C144, C151 |
| [crav1-existing-to-specs](#crav1-existing-to-specs) | 78 | 0 | 0 | 1 | 0 | 0 | 77 | C002, C016, C017, C018, C019, C030, C032 |
| [crav1-explain-existing-system](#crav1-explain-existing-system) | 16 | 0 | 0 | 0 | 0 | 0 | 16 | C139 |
| [crav1-explain-tech](#crav1-explain-tech) | 24 | 0 | 0 | 0 | 0 | 24 | 0 | C140 |
| [crav1-explain-this-code](#crav1-explain-this-code) | 17 | 0 | 0 | 0 | 0 | 17 | 0 | C141 |
| [crav1-export-spec](#crav1-export-spec) | 14 | 0 | 0 | 0 | 1 | 13 | 0 | C050 |
| [crav1-finalize-commit](#crav1-finalize-commit) | 73 | 6 | 0 | 0 | 0 | 0 | 67 | C006, C105, C106, C107, C108 |
| [crav1-fix-bug](#crav1-fix-bug) | 31 | 13 | 0 | 0 | 0 | 0 | 18 | C048, C104 |
| [crav1-fix-build-gaps](#crav1-fix-build-gaps) | 25 | 7 | 0 | 0 | 0 | 0 | 18 | C048, C103 |
| [crav1-glossary](#crav1-glossary) | 37 | 0 | 0 | 0 | 0 | 36 | 1 | C132, C142 |
| [crav1-help](#crav1-help) | 50 | 0 | 2 | 3 | 2 | 2 | 41 | C036, C130, C132, C133, C134 |
| [crav1-host-setup](#crav1-host-setup) | 30 | 0 | 0 | 0 | 0 | 30 | 0 | C131 |
| [crav1-ideas-to-spec](#crav1-ideas-to-spec) | 43 | 0 | 0 | 1 | 1 | 8 | 33 | C011, C012, C032, C050 |
| [crav1-map-pipeline-environments](#crav1-map-pipeline-environments) | 36 | 0 | 0 | 0 | 0 | 36 | 0 | C129 |
| [crav1-merge-pr](#crav1-merge-pr) | 46 | 8 | 0 | 0 | 0 | 2 | 36 | C035, C036, C095, C117, C118, C130 |
| [crav1-model-data](#crav1-model-data) | 62 | 0 | 0 | 0 | 0 | 62 | 0 | C065, C066, C067 |
| [crav1-open-pr](#crav1-open-pr) | 42 | 6 | 0 | 0 | 0 | 0 | 36 | C034, C109, C110 |
| [crav1-plan-from-spec](#crav1-plan-from-spec) | 88 | 0 | 0 | 0 | 0 | 8 | 80 | C046, C064, C068, C069, C070, C071, C072, C073, C095, C150 |
| [crav1-pr-status](#crav1-pr-status) | 45 | 10 | 0 | 0 | 0 | 0 | 35 | C035, C111 |
| [crav1-read-environment](#crav1-read-environment) | 83 | 0 | 0 | 0 | 0 | 82 | 1 | C048, C124, C125, C126, C127, C128 |
| [crav1-record-approval](#crav1-record-approval) | 26 | 0 | 0 | 0 | 0 | 0 | 26 | C046 |
| [crav1-refresh-system-notes](#crav1-refresh-system-notes) | 22 | 0 | 0 | 0 | 0 | 0 | 22 | C033, C034, C048 |
| [crav1-resolve-open-questions](#crav1-resolve-open-questions) | 67 | 0 | 0 | 1 | 0 | 19 | 47 | C033, C043, C044, C045, C047, C073 |
| [crav1-retire-spec](#crav1-retire-spec) | 31 | 0 | 0 | 0 | 0 | 23 | 8 | C051, C052 |
| [crav1-review-architecture](#crav1-review-architecture) | 12 | 0 | 0 | 0 | 0 | 0 | 12 | C061 |
| [crav1-review-plan](#crav1-review-plan) | 24 | 0 | 0 | 0 | 0 | 0 | 24 | C074 |
| [crav1-review-pr](#crav1-review-pr) | 97 | 39 | 0 | 0 | 0 | 0 | 58 | C031, C112, C113, C114, C115, C116 |
| [crav1-review-security](#crav1-review-security) | 24 | 0 | 0 | 0 | 0 | 0 | 24 | C062 |
| [crav1-run-exploratory-test](#crav1-run-exploratory-test) | 18 | 0 | 0 | 0 | 0 | 18 | 0 | C102 |
| [crav1-session-review](#crav1-session-review) | 2 | 0 | 0 | 0 | 0 | 0 | 2 | C151 |
| [crav1-show-or-ask-open-questions](#crav1-show-or-ask-open-questions) | 54 | 0 | 0 | 0 | 0 | 5 | 49 | C031, C053, C054, C055 |
| [crav1-spark-to-spec](#crav1-spark-to-spec) | 41 | 0 | 0 | 1 | 0 | 0 | 40 | C009, C010, C032 |
| [crav1-suggest-tests-for-code](#crav1-suggest-tests-for-code) | 22 | 0 | 0 | 0 | 0 | 22 | 0 | C049 |
| [crav1-tasks-ready-to-build](#crav1-tasks-ready-to-build) | 127 | 37 | 14 | 0 | 1 | 2 | 73 | C036, C046, C072, C073, C082, C083, C084, C085, C095, C130 |
| [crav1-tighten-and-plan-ready-to-build](#crav1-tighten-and-plan-ready-to-build) | 114 | 8 | 1 | 0 | 5 | 10 | 90 | C035, C042, C047, C077, C078, C079, C080, C081, C095 |
| [crav1-tighten-plan](#crav1-tighten-plan) | 60 | 0 | 0 | 0 | 0 | 0 | 60 | C075, C076, C080, C095 |
| [crav1-tighten-spec](#crav1-tighten-spec) | 57 | 1 | 0 | 1 | 0 | 0 | 55 | C032, C039, C040, C041, C042 |
| [crav1-update-kit](#crav1-update-kit) | 76 | 8 | 0 | 0 | 9 | 0 | 59 | C144, C145, C146, C147, C148 |
| [crav1-update-specs-from-changes-and-prs](#crav1-update-specs-from-changes-and-prs) | 56 | 1 | 0 | 0 | 0 | 0 | 55 | C029, C035 |
| [crav1-verify-build-against-spec](#crav1-verify-build-against-spec) | 58 | 23 | 0 | 0 | 0 | 3 | 32 | C036, C042, C099, C100, C101, C130 |
| [crav1-what-do-we-know-about-this](#crav1-what-do-we-know-about-this) | 78 | 0 | 0 | 0 | 0 | 47 | 31 | C135, C136, C137, C138 |
| Total, 1.x functions | 2759 | 182 | 25 | 35 | 33 | 578 | 1906 | 151 |
| New by decision (no 1.x skill) | 24 | 2 | 0 | 0 | 0 | 0 | 22 | C030, C031, C037, C048, C077, C080, C084, C095, C132, C135, C136, C144, C145, C146, C148 |
| Total, all rows | 2783 | 184 | 25 | 35 | 33 | 578 | 1928 | 151 |

### crav1-add-to-spec

Sorts new information (a fact, a dump, a mail or chat, a landed code change, a pull request, or a meeting) onto existing specs, writes quoted points and one full note per input after one confirmed sort, and reports whether the system notes, another spec or research has to change.

Capabilities: [C021](#c021-pick-what-kind-of-new-information-to-add-and-route-it), [C022](#c022-add-a-fact-to-a-spec-as-a-quoted-labelled-line), [C023](#c023-link-answers-and-asked-marks-to-open-questions), [C024](#c024-take-hand-offs-from-other-skills-into-a-spec), [C025](#c025-sort-a-pile-of-notes-tickets-and-docs-onto-many-specs), [C026](#c026-turn-meeting-minutes-or-a-transcript-into-spec-items), [C027](#c027-bring-a-commit-branch-or-pull-request-onto-specs), [C028](#c028-read-a-pull-request-and-its-threads-into-a-pr-note), [C030](#c030-keep-an-imported-source-as-its-own-folder), [C031](#c031-check-imported-sources-for-personal-data-and-secrets), [C032](#c032-keep-one-full-note-per-input), [C033](#c033-mark-research-stale-and-clear-it-when-it-is-updated), [C034](#c034-track-which-branch-and-commit-each-spec-was-synced-from), [C035](#c035-take-in-commits-merged-since-the-last-sync), [C036](#c036-report-the-state-of-a-specs-branches), [C037](#c037-migrate-1x-files-to-the-merge-safe-and-month-folder-formats), [C038](#c038-end-an-add-to-spec-run-and-restamp-the-walk), [C045](#c045-settle-conflicting-quotes), [C046](#c046-record-a-persons-yes-on-an-approval-item), [C048](#c048-keep-the-system-picture-current), [C073](#c073-say-which-tasks-each-open-question-holds), [C130](#c130-show-how-far-a-branch-has-been-promoted-through-environments), [C142](#c142-list-look-up-and-research-glossary-terms), [C149](#c149-draft-a-reply-to-questions-asked-of-you).

### crav1-ado-sync

Keeps specs and Azure Boards in step, one direction per run: suggest Feature candidates, push Features, push tasks, pull task changes, or pull spec changes, writing to Azure Boards only after a yes.

Capabilities: [C119](#c119-choose-a-boards-sync-and-find-where-work-items-go), [C120](#c120-suggest-features-from-the-specs-read-only), [C121](#c121-push-specs-to-azure-boards-as-features), [C122](#c122-push-tasks-to-azure-boards-as-child-items), [C123](#c123-read-boards-changes-back-into-specs-and-tasks).

### crav1-build-features

Builds several ready specs one after another in the same checkout, each on its own `feat/<slug>` branch, using the build-tasks worker loop.

Capabilities: [C048](#c048-keep-the-system-picture-current), [C088](#c088-build-several-specs-in-a-row-on-one-board), [C089](#c089-keep-implementation-code-off-base-branches), [C090](#c090-pick-the-right-branch-for-each-task).

### crav1-build-tasks

Builds tasks from `tasks.md` one isolated worker per task (implement, commit, verify, optional fix), for one task, a range, or all unticked tasks, and ends by naming the pull request step.

Capabilities: [C046](#c046-record-a-persons-yes-on-an-approval-item), [C086](#c086-pick-a-spec-and-the-tasks-to-build-and-set-up-the-run), [C087](#c087-build-each-task-in-its-own-worker), [C089](#c089-keep-implementation-code-off-base-branches), [C090](#c090-pick-the-right-branch-for-each-task).

### crav1-build-walk

Walks one work branch from build through verify, commit, pull request, base merge, pull request merge, tick, and the next task, or builds every open task on a named branch in one run that stops before the merge.

Capabilities: [C006](#c006-catch-up-by-merging-with-nothing-lost-never-rebase-or-squash), [C035](#c035-take-in-commits-merged-since-the-last-sync), [C090](#c090-pick-the-right-branch-for-each-task), [C091](#c091-walk-one-task-or-a-whole-branch-with-choice-words-and-resume), [C092](#c092-keep-the-specs-repo-and-code-branch-caught-up-during-a-walk), [C093](#c093-step-the-walk-through-commit-pull-request-merge-and-tick), [C094](#c094-build-on-another-persons-branch), [C095](#c095-claim-tasks-so-two-people-do-not-build-the-same-one), [C096](#c096-run-every-open-task-on-a-branch-in-one-go), [C097](#c097-run-a-live-task-only-after-a-recorded-yes), [C098](#c098-end-a-walk-with-run-next-and-waiting-lines), [C132](#c132-answer-kit-questions-from-the-local-docs-with-a-source), [C150](#c150-guide-a-manual-task-step-by-step-with-checks).

### crav1-bundle-to-specs

Turns mixed intake (notes, diagrams, screenshots, optional code as context) into `docs/system/` plus one spec per confirmed v0 feature, written by isolated slice workers.

Capabilities: [C013](#c013-map-a-pile-of-notes-and-repos-into-features-and-repos), [C014](#c014-write-the-system-notes-for-a-bundle), [C015](#c015-write-one-spec-per-feature-in-parallel-workers), [C030](#c030-keep-an-imported-source-as-its-own-folder), [C031](#c031-check-imported-sources-for-personal-data-and-secrets), [C032](#c032-keep-one-full-note-per-input), [C050](#c050-export-a-spec-to-ears-bdd-openspec-yaml-json-or-bmad).

### crav1-create-feature-branch

Gets work off a base branch: asks for `feat/<slug>` or specify-only `spec/<slug>` (or a task's branch on a build prompt), then creates or checks it out, without pushing or opening a PR.

Capabilities: [C020](#c020-offer-a-spec-or-feature-branch-while-specifying), [C089](#c089-keep-implementation-code-off-base-branches), [C090](#c090-pick-the-right-branch-for-each-task).

### crav1-design-architecture

Works out an architecture change (systems, environments, hosting, data flows, integrations, deployment) with the user one decision at a time in a sandbox under `docs/architecture/designs/<topic>/`, then copies the chosen design into the architecture spec at `go-ahead`.

Capabilities: [C056](#c056-run-an-architecture-design-session-on-a-topic), [C057](#c057-shape-a-design-rival-designs-stages-goal-changes-and-linked-topics), [C058](#c058-decide-design-questions-one-at-a-time-and-settle-them-as-draft-adrs), [C059](#c059-go-ahead-with-the-chosen-design), [C060](#c060-keep-a-design-on-its-own-branch-committed-and-caught-up).

### crav1-design-ui

Designs the user-facing screens of one accepted slice before the plan: writes `ui/design.md`, `ui/experience.md`, one visual, and one `## Approval needed` sign-off item per screen.

Capabilities: [C063](#c063-decide-whether-a-slice-needs-a-ui-and-describe-its-screens), [C064](#c064-get-screens-signed-off-and-plan-only-signed-off-screens).

### crav1-docs

Not a runnable skill: the bundled docs folder that holds the standing rules, run endings, question cards, script rules, shared pull-request steps, routes, concepts and install guides every kit skill follows.

Capabilities: [C001](#c001-keep-specs-as-the-source-of-truth), [C002](#c002-offer-the-six-starters-and-give-next-steps-only-from-the-workflow-order), [C003](#c003-ask-few-questions-on-plain-cards-with-one-closing-yes), [C004](#c004-end-every-run-with-one-next-or-run-next-block), [C005](#c005-run-kit-scripts-the-same-way-on-every-host), [C006](#c006-catch-up-by-merging-with-nothing-lost-never-rebase-or-squash), [C007](#c007-find-and-read-a-pull-request-the-same-way-in-every-pr-skill), [C008](#c008-explain-the-method-layout-and-first-steps-in-the-kit-docs), [C023](#c023-link-answers-and-asked-marks-to-open-questions), [C028](#c028-read-a-pull-request-and-its-threads-into-a-pr-note), [C030](#c030-keep-an-imported-source-as-its-own-folder), [C031](#c031-check-imported-sources-for-personal-data-and-secrets), [C032](#c032-keep-one-full-note-per-input), [C033](#c033-mark-research-stale-and-clear-it-when-it-is-updated), [C034](#c034-track-which-branch-and-commit-each-spec-was-synced-from), [C046](#c046-record-a-persons-yes-on-an-approval-item), [C055](#c055-draft-a-research-request-and-track-it), [C073](#c073-say-which-tasks-each-open-question-holds), [C086](#c086-pick-a-spec-and-the-tasks-to-build-and-set-up-the-run), [C089](#c089-keep-implementation-code-off-base-branches), [C119](#c119-choose-a-boards-sync-and-find-where-work-items-go), [C125](#c125-never-read-production-data), [C126](#c126-mark-which-environment-each-resource-belongs-to), [C130](#c130-show-how-far-a-branch-has-been-promoted-through-environments), [C142](#c142-list-look-up-and-research-glossary-terms), [C143](#c143-install-the-kit-for-cursor-claude-code-or-codex), [C144](#c144-update-the-installed-kit-to-a-published-release), [C151](#c151-maintain-the-kit-release-headings-skill-markers-and-session-reviews).

### crav1-existing-to-specs

Reads repos of a system that already exists and writes specs from what the code shows: one architecture spec (repos only), system notes plus one spec per feature (repos plus a bundle), or a recheck of existing specs against the repos.

Capabilities: [C002](#c002-offer-the-six-starters-and-give-next-steps-only-from-the-workflow-order), [C016](#c016-start-specs-from-existing-repos), [C017](#c017-write-an-architecture-spec-from-repos), [C018](#c018-match-a-dump-against-existing-code-one-spec-per-slice), [C019](#c019-recheck-repos-against-specs), [C030](#c030-keep-an-imported-source-as-its-own-folder), [C032](#c032-keep-one-full-note-per-input).

### crav1-explain-existing-system

Answers "what is the system" or "can it do X" from the `docs/system/` notes with a short TLDR, goes one level deeper on request, and lists slices missing from the picture; read-only.

Capabilities: [C139](#c139-answer-questions-about-the-system-from-its-notes).

### crav1-explain-tech

Explains one technology in chat (what it is, how it works, where the specs use it, why, tradeoff, one alternative), tied to the specs, and saves a dated note only when asked.

Capabilities: [C140](#c140-explain-a-technology-where-this-project-uses-it).

### crav1-explain-this-code

Explains one piece of code (a file, function, selection, or pull request diff) in chat from reading it, with a small flowchart, and saves a Markdown copy only after asking.

Capabilities: [C141](#c141-explain-a-file-function-or-diff-in-plain-words).

### crav1-export-spec

Re-projects an existing `spec.md` into one or more other formats (EARS, BDD, OpenSpec, YAML, JSON, BMAD) under `docs/specs/<slug>/export/`, without changing meaning.

Capabilities: [C050](#c050-export-a-spec-to-ears-bdd-openspec-yaml-json-or-bmad).

### crav1-finalize-commit

Drafts a Summary and Description for the staged or unstaged change, offers commit, copy, change, or stop, commits on request, strips tool trailers, and handles the pull and nothing-lost merge path.

Capabilities: [C006](#c006-catch-up-by-merging-with-nothing-lost-never-rebase-or-squash), [C105](#c105-draft-a-commit-message-in-the-house-style), [C106](#c106-commit-and-push-safely-then-name-the-next-step), [C107](#c107-mention-the-work-item-in-a-commit-message), [C108](#c108-strip-tool-attribution-trailers-from-commits).

### crav1-fix-bug

Takes one real bug the user already named, says where it was seen, what it breaks and which lane (Specify, Plan or Build) owns it, and stops without editing anything.

Capabilities: [C048](#c048-keep-the-system-picture-current), [C104](#c104-classify-a-real-bug-and-name-its-lane).

### crav1-fix-build-gaps

Fixes one verify gap or one live-site gap at a time inside the spec, re-runs that gap's evidence, and logs the fix without editing `spec.md`.

Capabilities: [C048](#c048-keep-the-system-picture-current), [C103](#c103-fix-verify-gaps-one-at-a-time-with-the-smallest-fix).

### crav1-glossary

Shows the project glossary `docs/system/glossary.md`, writes it to an ignored file, answers one term, and fills rows marked `to be researched` from the project's docs and, for public terms only, the web.

Capabilities: [C132](#c132-answer-kit-questions-from-the-local-docs-with-a-source), [C142](#c142-list-look-up-and-research-glossary-terms).

### crav1-help

Answers questions about the kit from its own bundled docs (a skill, what to run next, a concept, a list, a slice status, a comparison, what is new, or a ranked todo), cites a source on every answer, and writes nothing.

Capabilities: [C036](#c036-report-the-state-of-a-specs-branches), [C130](#c130-show-how-far-a-branch-has-been-promoted-through-environments), [C132](#c132-answer-kit-questions-from-the-local-docs-with-a-source), [C133](#c133-say-where-a-slice-is-on-its-route-and-what-runs-next), [C134](#c134-rank-what-to-do-next-from-the-records).

### crav1-host-setup

Changes one Azure DevOps or GitHub setting that lives only on the host (branch policy, required build, reviewers, environment approval, variable group) by drafting a checked-in script, applying it after a yes, reading it back and committing it.

Capabilities: [C131](#c131-change-a-repo-host-setting-through-a-checked-in-script).

### crav1-ideas-to-spec

Turns a free-form pile of product ideas and technical hunches for one feature into a spec, diagrams, ADRs and a chosen export, seeding a thin `docs/system/` when it is missing.

Capabilities: [C011](#c011-turn-a-pile-of-ideas-into-a-v0-with-assumptions), [C012](#c012-write-the-first-spec-system-notes-diagrams-and-adrs-for-an-idea-pile), [C032](#c032-keep-one-full-note-per-input), [C050](#c050-export-a-spec-to-ears-bdd-openspec-yaml-json-or-bmad).

### crav1-map-pipeline-environments

Reads Azure DevOps pipeline definitions for a named org and project, proposes environment marks and branch-to-environment lines, and appends the confirmed lines to `docs/environments/marks.md` and `docs/environments/promotion.md`.

Capabilities: [C129](#c129-map-pipeline-stages-to-environments-read-only).

### crav1-merge-pr

Merges one named pull request with a merge commit after an explicit ask, stops on failing host checks or a not-ready PR record, deletes the source branch unless it is a stacked base, and records the merge.

Capabilities: [C035](#c035-take-in-commits-merged-since-the-last-sync), [C036](#c036-report-the-state-of-a-specs-branches), [C095](#c095-claim-tasks-so-two-people-do-not-build-the-same-one), [C117](#c117-merge-a-named-pull-request-with-a-merge-commit), [C118](#c118-tidy-up-after-a-merge), [C130](#c130-show-how-far-a-branch-has-been-promoted-through-environments).

### crav1-model-data

Builds or revises one data model from the project's specs in `docs/data-model/<model>/`, in a manual flow (confirm each stage) or an auto flow (budgeted run, every result a proposal), through one state-machine script.

Capabilities: [C065](#c065-model-data-for-an-area-with-scope-gap-questions-and-staged-approvals), [C066](#c066-record-data-model-decisions-with-evidence-checks-and-drift), [C067](#c067-model-data-automatically-within-a-time-and-pass-budget).

### crav1-open-pr

Pushes the change branch after an explicit yes and opens one pull request (GitHub or Azure DevOps), or on an existing PR offers a description update or a comment, and never commits or merges.

Capabilities: [C034](#c034-track-which-branch-and-commit-each-spec-was-synced-from), [C109](#c109-draft-a-pull-request-from-the-spec-tasks-and-verify-report), [C110](#c110-push-and-open-the-pull-request-or-update-the-existing-one).

### crav1-plan-from-spec

Turns an accepted spec into a file-level `plan.md` and an independently testable `tasks.md`, after a readiness gate, a UI gate and a built-pieces read, and prints a computed recap.

Capabilities: [C046](#c046-record-a-persons-yes-on-an-approval-item), [C064](#c064-get-screens-signed-off-and-plan-only-signed-off-screens), [C068](#c068-check-that-a-spec-is-ready-to-plan), [C069](#c069-plan-around-pieces-that-are-already-built), [C070](#c070-write-planmd-and-tasksmd-with-a-trace-then-recap), [C071](#c071-choose-the-checks-each-task-needs), [C072](#c072-record-dependencies-between-tasks-and-pull-requests), [C073](#c073-say-which-tasks-each-open-question-holds), [C095](#c095-claim-tasks-so-two-people-do-not-build-the-same-one), [C150](#c150-guide-a-manual-task-step-by-step-with-checks).

### crav1-pr-status

Shows where one named open pull request stands, point by point, who owes the next step, and whether it is ready to merge, and saves that in the PR record.

Capabilities: [C035](#c035-take-in-commits-merged-since-the-last-sync), [C111](#c111-read-a-pull-requests-threads-and-report-where-it-stands).

### crav1-read-environment

Reads every non-prod environment of one named cloud host (Azure, AWS or Google Cloud) read-only, treats pre-prod, shared and prod-only resources as shape and connections after one yes, optionally looks inside SQL metadata and storage structure, and appends confirmed lines to `docs/environments/marks.md`.

Capabilities: [C048](#c048-keep-the-system-picture-current), [C124](#c124-read-a-cloud-hosts-resources-list-and-show-only), [C125](#c125-never-read-production-data), [C126](#c126-mark-which-environment-each-resource-belongs-to), [C127](#c127-look-inside-databases-and-storage-for-structure-only), [C128](#c128-confirm-what-the-environment-shows-and-hand-it-on).

### crav1-record-approval

Records one named person's yes as an `Approved:` line under an `## Approval needed` item in `spec.md`, only after `accept` in the same run.

Capabilities: [C046](#c046-record-a-persons-yes-on-an-approval-item).

### crav1-refresh-system-notes

Catches the `docs/system/` picture (short description, context diagram, how the parts connect) up with what was added, adding only new lines, and checks a stale research note when one was updated.

Capabilities: [C033](#c033-mark-research-stale-and-clear-it-when-it-is-updated), [C034](#c034-track-which-branch-and-commit-each-spec-was-synced-from), [C048](#c048-keep-the-system-picture-current).

### crav1-resolve-open-questions

Walks the open questions, leftover assumptions and `**Conflict:**` lines of a spec one by one, patches only the picked one, and reads back a filled-in playbook report with `apply <file>`.

Capabilities: [C033](#c033-mark-research-stale-and-clear-it-when-it-is-updated), [C043](#c043-walk-open-questions-one-card-at-a-time), [C044](#c044-fold-an-answer-into-the-right-place-in-the-spec), [C045](#c045-settle-conflicting-quotes), [C047](#c047-apply-a-filled-in-playbook-report-back-to-the-specs), [C073](#c073-say-which-tasks-each-open-question-holds).

### crav1-retire-spec

Takes one spec out of the work (retire, merge into another, park, or convert to a note) or brings a parked one back, shows every change first, never deletes, and leaves a one-line pointer where a spec moved from.

Capabilities: [C051](#c051-retire-merge-or-convert-a-spec-without-deleting-it), [C052](#c052-park-a-spec-and-pick-it-up-again).

### crav1-review-architecture

Delegates an independent architecture critique of the current spec, diagrams and ADRs to a subagent and returns numbered `I#` issues for `/crav1-tighten-spec`; it writes nothing.

Capabilities: [C061](#c061-review-architecture-with-an-independent-critic).

### crav1-review-plan

Delegates an independent critique of `plan.md` and `tasks.md` against `spec.md` to a subagent, returns numbered `P#` issues, and writes only the `Reviewed:` line.

Capabilities: [C074](#c074-review-a-plan-with-an-independent-reviewer).

### crav1-review-pr

Reads one named open pull request (GitHub or Azure DevOps), says whether it can ship with a postable review, records the kit view in the PR note, re-reviews from a recorded SHA, and with `fix` works the threads waiting on the author.

Capabilities: [C031](#c031-check-imported-sources-for-personal-data-and-secrets), [C112](#c112-pick-and-read-a-pull-request-to-review), [C113](#c113-review-a-pull-request-against-its-spec-plan-and-verify-report), [C114](#c114-post-a-review-and-record-what-was-posted), [C115](#c115-re-review-only-what-changed-since-the-last-review), [C116](#c116-work-review-threads-waiting-on-the-author).

### crav1-review-security

Asks whether the system, one spec, or the current change is secure once architecture exists, shows numbered risks with a check each, and writes only the findings the user keeps.

Capabilities: [C062](#c062-review-security-for-the-system-a-spec-or-a-change).

### crav1-run-exploratory-test

After a slice is built, uses it once to learn it, then again with random-style actions for about as long, and writes the bugs that broke into `docs/specs/<slug>/explore.md`.

Capabilities: [C102](#c102-run-an-exploratory-test-of-a-built-slice).

### crav1-session-review

A maintainer skill in `maintainer/`, never installed by a plain install: a script turns a Claude Code session into a small anonymised digest of its kit-relevant parts, and a checklist reviews the digest against known issues and writes a short report (1.221.0).

Capabilities: [C151](#c151-maintain-the-kit-release-headings-skill-markers-and-session-reviews).

### crav1-show-or-ask-open-questions

Shows an overview of the open questions across the specs (read-only), or drafts them for a person, spec or topic as a mail, agenda, chat message, meeting questions or PR comment, then records who was asked; nothing is ever sent.

Capabilities: [C031](#c031-check-imported-sources-for-personal-data-and-secrets), [C053](#c053-show-every-open-question-and-its-marks), [C054](#c054-draft-questions-for-a-person-as-a-mail-agenda-or-chat), [C055](#c055-draft-a-research-request-and-track-it).

### crav1-spark-to-spec

Turns a one- or two-sentence idea for one feature into `docs/specs/<slug>/spec.md`, seeding a thin `docs/system/` when it is missing and adding one landscape index row.

Capabilities: [C009](#c009-turn-one-sentence-into-a-small-slice-with-questions), [C010](#c010-write-the-first-spec-and-seed-system-notes-for-a-spark), [C032](#c032-keep-one-full-note-per-input).

### crav1-suggest-tests-for-code

Reads one repo or one area of existing code, suggests unit, browser or integration tests for what that code can actually break, and lets the user keep, leave or dismiss each one against an existing spec.

Capabilities: [C049](#c049-suggest-missing-tests-for-one-piece-of-code).

### crav1-tasks-ready-to-build

Lists which tasks of one spec (or all specs) can be built now and why the others cannot, in dependency order, and rewrites each slice's `build-map.md`.

Capabilities: [C036](#c036-report-the-state-of-a-specs-branches), [C046](#c046-record-a-persons-yes-on-an-approval-item), [C072](#c072-record-dependencies-between-tasks-and-pull-requests), [C073](#c073-say-which-tasks-each-open-question-holds), [C082](#c082-check-which-tasks-are-ready-to-build-and-name-the-next-step), [C083](#c083-decide-each-tasks-state-and-the-ready-result), [C084](#c084-know-which-pull-requests-must-merge-and-in-what-order), [C085](#c085-draw-the-build-map-of-branches-and-waves), [C095](#c095-claim-tasks-so-two-people-do-not-build-the-same-one), [C130](#c130-show-how-far-a-branch-has-been-promoted-through-environments).

### crav1-tighten-and-plan-ready-to-build

Walks one draft spec through architecture review, tighten, open questions, the plan, plan review and tighten, and the ready check, recording each step in `walk-progress.md`, and stops before Build.

Capabilities: [C035](#c035-take-in-commits-merged-since-the-last-sync), [C042](#c042-tick-acceptance-boxes-only-from-passing-verify-rows), [C047](#c047-apply-a-filled-in-playbook-report-back-to-the-specs), [C077](#c077-walk-a-spec-to-ready-to-build-one-step-at-a-time), [C078](#c078-run-review-tighten-resolve-extras-ui-and-plan-inside-the-walk), [C079](#c079-send-a-plan-finding-back-to-the-spec-and-continue), [C080](#c080-record-each-walk-step-and-reopen-only-what-changed), [C081](#c081-end-the-spec-walk-with-the-ready-check), [C095](#c095-claim-tasks-so-two-people-do-not-build-the-same-one).

### crav1-tighten-plan

Walks `plan.md` and `tasks.md` issues one at a time (including `/crav1-review-plan` `P#` findings), offers resolutions and patches only the plan and tasks after a pick; spec findings are sent to the spec skills.

Capabilities: [C075](#c075-walk-plan-findings-one-at-a-time), [C076](#c076-fix-plan-issues-from-a-fixed-catalog-of-patches), [C080](#c080-record-each-walk-step-and-reopen-only-what-changed), [C095](#c095-claim-tasks-so-two-people-do-not-build-the-same-one).

### crav1-tighten-spec

Walks an existing spec one issue at a time (reviewer findings, code disagreements, mushy acceptance), explains the choices, and patches only the picked issue.

Capabilities: [C032](#c032-keep-one-full-note-per-input), [C039](#c039-walk-spec-issues-one-at-a-time), [C040](#c040-check-the-spec-against-the-committed-code), [C041](#c041-fix-spec-issues-from-a-fixed-catalog-of-patches), [C042](#c042-tick-acceptance-boxes-only-from-passing-verify-rows).

### crav1-update-kit

Updates the installed kit on the current branch to a published 1.x release (three-way merge of kit-owned files, one commit after a yes), adds or removes a vendor such as Codex, sets early-access flags, and installs kit 2.0 at user level when `kit2` is on.

Capabilities: [C144](#c144-update-the-installed-kit-to-a-published-release), [C145](#c145-add-or-remove-a-vendor-such-as-codex), [C146](#c146-turn-early-access-flags-on-and-off), [C147](#c147-install-or-remove-kit-20-beside-1x), [C148](#c148-try-a-kit-change-on-a-real-project-before-release).

### crav1-update-specs-from-changes-and-prs

The sweep: finds changed branches and open or recently closed pull requests across the linked repos, with their threads, and feeds each through add-to-spec so notes, `Synced at`, and (after a yes) spec lines catch up.

Capabilities: [C029](#c029-sweep-every-repos-branches-and-pull-requests-into-specs), [C035](#c035-take-in-commits-merged-since-the-last-sync).

### crav1-verify-build-against-spec

Proves the running system or current tree against `spec.md`, writes `verify.md` with a task-first overview and an acceptance matrix, and names the next step without adding features.

Capabilities: [C036](#c036-report-the-state-of-a-specs-branches), [C042](#c042-tick-acceptance-boxes-only-from-passing-verify-rows), [C099](#c099-verify-a-build-against-its-spec-task-by-task), [C100](#c100-prepare-the-live-host-and-test-dependencies-before-verifying), [C101](#c101-reply-after-verify-with-the-next-step), [C130](#c130-show-how-far-a-branch-has-been-promoted-through-environments).

### crav1-what-do-we-know-about-this

Answers "what do we know about this feature, slice, resource, or idea" from the specs first, adds read-only live checks, and writes a fixed report outside the project when a `report-<type>-<depth>` word is given.

Capabilities: [C135](#c135-answer-what-we-know-about-one-feature-from-all-its-docs), [C136](#c136-add-live-reads-from-azure-and-azure-devops-to-an-answer), [C137](#c137-write-a-short-or-full-report-on-a-feature-change-build-or-data-model), [C138](#c138-write-a-playbook-report-and-walk-it-with-the-user).

## Appendix B: open classification questions

These rows were hard to classify when the ledger was seeded. Each one needs an owner answer, or a 2.0 test, before its status changes.

- **Ready rules covered only by the random sweep.** (C073, C072, C095) Risk blocks, `Blocks: whole slice`, an unparsed `Blocks:` value, the inferred wait on the task before, and verified on an unmerged branch are `folded into crav1-2-ready-check`. `test_ready_sweep.py` may draw them, but no named fixture holds them. A named fixture for each would make them `ported`.
- **Ready rules in the engine with no fixture.** (C072, C046, C083) Merge deadlock, release gates, the walk-start offer, the plan review warning, `Holds: none`, and `Cleared:` are in `v2/crav1_2/` and in `v2/docs/ready-check-parity.md`, but no test builds them. They are `folded`.
- **Card rules.** (C003) The `(Recommended)` label is tested, but not that the recommended option comes first. The "no Edits option" rule is tested only as "never says edit the file". Both stay `not yet`.
- **Merge commit, never squash.** (C006, C117, C106) `test_alpha5.py` checks that the docs say it. 2.0 has no merge code, so the merge-pr, finalize-commit and walk rows stay `not yet`.
- **What do we know.** (C135) Settled by decision 21: a new 2.0 what-do-we-know skill reads specs and `sot/` together; `crav1-2-show-sot` stays a quick `sot/`-only viewer.
- **Notes and quoted sources.** (C032, C030) Settled by decisions 5 and 7: one note store in `sot/<date-slug>/note.md`, text copies only in the repo, and `used_by`, `later_for` and `waiting_for` as events. The rows that need those events or the text copies stay `not yet`.
- **Personal data.** (C031) Settled by decision 6: secret redaction always; the per-import card is dropped; the data policy is on by default, opt-out only. A test that 2.0 keeps names (`test_fact_suggestion_has_no_file_and_names_are_not_redacted`) needs a look when the policy lands.
- **System notes.** (C048, C017, C019) Settled by decision 9: `docs/system/` stays, and `v2/crav1_2/paths.py` will let the owning skills write there.
- **Kit 2.0 install.** (C147) `test_install.py` proves `v2/install.py`, but not the 1.x `flags-on kit2` path or the `uninstall-kit2` / `keep-kit2` card that calls it. The installer rows are `ported`; the word and card rows stay `not yet` until decision 26 drops them at the 2.0 release. Decision 25 will change the ported "skips Codex" row.
- **Contradictions in 1.x text.** (C061, C128) Settled by decisions 11 and 19: the skill text stands in both. The two reference pages are listed under [Queued 1.x fixes](#queued-1x-fixes).
- **Tests that prove a behaviour a decision changes.** Some `ported` rows stay `ported` because their test still passes, but a decision changes the behaviour: the original copy in C030 (decision 5), the claim holds in C095 (decision 18), and the Codex skip in C147 (decision 25). Each row's note says so; re-check the status when the change lands.
