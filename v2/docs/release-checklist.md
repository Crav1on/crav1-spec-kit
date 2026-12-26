# Release checklist for 2.0.0

The swap-over is the 2.0.0 release: kit 2.0 takes the final names, and kit 1.x moves into `v1/` for fixes only. 2.0.0-alpha.46 rehearsed every step below on scratch copies only. Nothing on the 2.0 branch was renamed by that rehearsal. Fill this list in for the real release, in order, and stop at the first item that is not met.

| # | Step | How | Met when |
| ---: | --- | --- | --- |
| 1 | The dry run | Run `swap-preview` and `swap-over dry-run` in a copy of a 2.0 project and of a project that still has 1.x files. On the kit, run `python3 scripts/swap_over_kit.py`: from 2.0.0-alpha.48 it runs the full scratch suite on the swapped copy and the 2.0 lint on the swapped root. `swap-preview` needs a commit and a clean work tree, and each run copies the whole repo, `.git` included, to a temporary folder and runs git there, so it takes as long as copying the repo. | Nothing is written. The paths the swap-over commit would change are listed. The kit rehearsal passes its install check, the 1.x lint on `v1/`, the root lint with 0 problems, and the full scratch suite with 0 failing modules. |
| 2 | One yes | The person releasing reads the dry run and answers one yes. | That yes is the only one asked. |
| 3 | One commit | Run `swap-over apply yes` in the project. On the kit, the swap is one commit on the release branch. | One commit holds the whole swap, any move from 1.x included. Its `git diff --name-status -M` equals the dry run's list, byte for byte. |
| 4 | The rollback | Run `swap-over rollback yes`, and revert the kit commit. | The tree is back byte for byte, and the history keeps both commits. The only change left is the pin. |
| 5 | The pin | The rollback writes `version_pin` with the release the project was on, and does not commit it. Commit `version_pin` in `settings.json` so the pin holds for everyone. | The project stays on that release until the pin is cleared. |
| 6 | 1.x fix-only in `v1/` | 1.x lives under `v1/`. It takes fixes only, with no new functions. Its `crav1-help` and `crav1-review-pr` folders no longer share a name with a 2.0 skill. | No 1.x folder outside `v1/` has a 2.0 skill's name. The `kit2` flag and the `install-kit2` and `uninstall-kit2` cards are gone (decision 26). |
| 7 | The ledger gate | Run `python3 scripts/kit-lint.py . --gate`. The kit rehearsal (`python3 scripts/swap_over_kit.py`) runs the same gate on the swapped root as its check `gate`. | `kit-lint.py . --gate` exits 0, and the rehearsal's gate check says `met`. Every kept function is ported, folded, superseded, `later` or `dropped` by an owner decision. `kit tooling` rows are outside the gate. `carried` is gone: kit lint refuses it. 2.0.0 needs the gate at 0. |

## 1.x releases around the swap-over (kit 1.231.0)

A 1.x project keeps updating on 1.x after 2.0.0 is out. Its update command offers only `v1.Y.Z` tags and reads a 1.x release from the root of the tag or from `v1/`. These steps keep a 1.x release readable by every 1.x update command, including one older than 1.231.0, which reads only the root.

| # | Step | How | Met when |
| ---: | --- | --- | --- |
| 1.x-a | 1.231.0 before the swap-over | Release 1.231.0 as a normal 1.x release, with the 1.x files at the root, before step 3 above: tag `v1.231.0` on the release merge commit, then `gh release create v1.231.0 --verify-tag --title v1.231.0 --notes-file <section> --latest crav1-update-kit.py`, as CONTRIBUTING says. | The `v1.231.0` release is published with `crav1-update-kit.py` attached. The 1.x docs download the first-jump script from that release, not from `releases/latest`. |
| 1.x-b | 1.x fixes in `v1/` | After the swap-over `main` is 2.0. A 1.x fix is made in `v1/` on `main`, fix-only (step 6), and bumps the version in `v1/plugins/crav1/.cursor-plugin/plugin.json` and adds its section to `v1/CHANGELOG.md`. The swap keeps `.cursor/rules/crav1.mdc` and `.claude/CLAUDE.md` at the root and copies them into `v1/` too, so a release made from `v1/` still ships them. | `v1/` holds the whole 1.x release: `.cursor/`, `.claude/`, `plugins/`, `vendors/`, `docs/`, `CHANGELOG.md`, `README.md`. |
| 1.x-c | A snapshot tag per 1.x fix | Each later 1.x fix release, for example `v1.231.1`, is a tag whose tree is `v1/` of `main`, so the 1.x files are at the root of the tag. Make it with git plumbing, which writes no branch and no work tree: `git fetch origin`, then `commit=$(git commit-tree "$(git rev-parse origin/main:v1)" -p origin/main -m "crav1-spec-kit 1.231.1: the 1.x files from v1/ on main")`, then `git tag -a v1.231.1 "$commit" -m v1.231.1` and `git push origin v1.231.1`. The commit is on no branch; its parent is the `main` commit it came from. | `git ls-tree --name-only v1.231.1` lists `.cursor`, `.claude`, `plugins`, `vendors`, `docs` and `CHANGELOG.md` at the top, and `git show v1.231.1:plugins/crav1/.cursor-plugin/plugin.json` says `1.231.1`. `update_kit.py fetch --tag v1.231.1` prints `layout: root`. |
| 1.x-d | Publish it, not as Latest | Copy `v1/.cursor/skills/crav1/crav1-update-kit/scripts/update_kit.py` to `crav1-update-kit.py`, then `gh release create v1.231.1 --verify-tag --title v1.231.1 --notes-file <section> --latest=false crav1-update-kit.py`, with the `## 1.231.1` section of `v1/CHANGELOG.md` as the notes. Pass `--latest=false` every time: without it `gh` lets GitHub choose Latest by date and version, and a web release has **Set as the latest release** ticked by default, so untick it. If a 1.x release still became Latest, set the 2.0 release back with `gh release edit <2.0 tag> --latest`. `.github/workflows/kit-update-asset.yml` attaches the script if the release has none; it looks at the root first, then in `v1/`, and skips any tag that is not `v1.*`. | `gh release view` with no tag shows the newest 2.0 release. The `v1.231.1` release has `crav1-update-kit.py`. A 1.x project on 1.231.0, and one on 1.205.0 to 1.230.1, gets `v1.231.1` as its target with no version named. |

An update command older than 1.205.0 does not skip 2.x tags, so with no version it would target the newest 2.0 release. The 2.0 readme and release notes tell those projects to use the downloaded 1.231.0 script, or to name the 1.x version.

## Where it stands at 2.0.0-alpha.49

- Items 1 to 6 were rehearsed on scratch copies: `v2/tests/test_swap_over.py`, `v2/tests/test_swap_preview.py` and `scripts/tests/test_swap_over_kit.py`.
- The swap-over refuses to apply or roll back outside a scratch copy. 2.0.0 lifts that.
- Item 7 is not met. The parity ledger is the reconciled file, reconciled again against 2.0.0-alpha.48. The full list of the rows that still block the gate is below, by capability. Kit lint fails when the list is stale. Rebuild it with `python3 scripts/kit-lint.py . --write-gate-block`.
- The token baseline for the release is `token-baseline.md`.
- The project preview of `swap-preview` is capped at 80 lines (`v2/tests/test_swap_preview.py`). The owner approved the 80-line cap on 2026-12-23. It is a cap on the preview's length, not a load-size baseline.

## The rows that block the gate

<!-- ledger gate: start -->

773 `not yet` rows in 86 capabilities, in ledger order. Each row names its line in `parity-ledger.md`, beside this checklist. Generated by `kit-lint.py . --write-gate-block`; kit lint fails when this list is stale.

#### C001: Keep specs as the source of truth (7 rows)

- line 419: Specs, not chat history, are the source of truth; change work under `docs/specs/<change-id>/`
- line 420: Layout always includes `docs/system/`; landscape, glossary and `Synced at` rules live in writing skills
- line 422: Shared conventions: `docs/sources/`, personal-data check, `Pending:`/`Asked:`/`Answered:` lines, stale marks, `Used by <slug>` on notes
- line 424: Short always-loaded rule (`crav1.mdc`, `.claude/CLAUDE.md`) holds the short form; the full text is `standing-rules.md`
- line 425: Instructions, skills and specs are kept apart; do not put a whole spec in always-on instructions
- line 426: Visible kit root `crav1/` (`sot/`, `views/`, `specs/`, `design/`) and machine state in `.crav1/`; the path guard and the folder lint follow the one shape
- line 428: Inside the kit the unit is a spec; outward documents say feature; the reminder "A feature is the capability the product gains, and a spec is the document that describes it." shows in the glossary, help, spec start, status page and next steps

#### C002: Offer the six starters and give next steps only from the workflow order (4 rows)

- line 443: Each starter runs only when the user names its subject (repos, host, a real bug)
- line 444: Call `/crav1-help` and quote its answer with its source before suggesting more than one next step
- line 446: While `/crav1-what-do-we-know-about-this` runs, do not start help
- line 454: Starter option that runs only when the user names repos; startup list stays six commands

#### C003: Ask few questions, on plain cards with one closing yes (16 rows)

- line 466: Never ask what the conversation, files or an earlier answer already settles; say so in one line
- line 467: Where a default is obvious, pick it and state it, for example `Using develop as the base`
- line 470: Batch the remaining questions into one prompt, not one per turn
- line 471: Confirm all writes once at the end with one yes that lists what will be written
- line 481: Never an option that only tells the user to type elsewhere; no `Edits` option
- line 483: Typed changes use the card's free-text answer, with the hint on that option
- line 484: Batch card: findings table (Id, Issue, Options, Recommendation) before the card, `On yes:` line, `batch_offer.py`
- line 485: Card question is short and plain: no brackets, no kit terms
- line 487: Fewer cards: answers you would give together are one card; never re-ask a yes on record
- line 488: One question per card; no option that corrects itself mid-sentence
- line 490: `kit-lint.py` checks `Card:` blocks: brackets, options, Recommended first, two questions
- line 491: Card options name the destination, such as **Yes, write to tasks.md**
- line 492: A confirm card, the closing yes included, always has a second option such as **Change something** or **Not now**; `kit-lint` fails a card with one option and a write or post card that does not say where it lands
- line 493: Cards say outcomes: what each answer does and where it lands, never a script word; a card leads with keeping a promise a posted reply made; `kit-lint` checks those cards
- line 494: A card that asks what you saw has no recommended option; `kit-lint` fails a "What did" card with one
- line 495: When the questions tool is not available, every card a script prints opens with `Questions tool not available: reply yes, or type changes.`

#### C004: End every run with one Next or Run next block (19 rows)

- line 516: Ready branch block: bold branch, description line, open tasks, whole-branch and first-task commands, `---` between blocks
- line 517: Branch description line rules: up to three clean plan sentences, else trimmed note, else heading, else task names
- line 518: `Catch up first` block: verify behind tasks, orphan verify rows, specs repo ahead of origin
- line 519: Not-ready ending starts with `Run next:` naming the first real step; `Fix T#:` for a failed verify
- line 521: Standalone ready check prints a brief reply; the word `full` adds the per-task lists
- line 522: Verify reply shape: result counts, changed since last verify, Run next, Waiting, report path
- line 523: `Waiting:` line names the step and who or what it waits on; a refused permission check is not a missing yes
- line 524: Waiting on someone, then check again: label naming who above the command
- line 525: Trailing `Uncommitted:` line when the run changed files that are not committed
- line 526: Which step stays Next: Conflict line, new information, starter `Left:` line, paused walk, unfinished build-progress, base branch push
- line 528: `--vendor codex` prints `$crav1-` in place of `/crav1-`
- line 529: Ready-check reply names the build map and a `Zoom the map in your browser` label with `open-map`
- line 530: Endings describe a commit by what it did, with the short hash in parentheses at the end
- line 531: Every write or post line says what changes, where it lands and who sees it; chat-only text says `Shown here only, nothing is written`; a local commit says `not pushed`
- line 532: The commit, verify, ready-check, build-walk and update-kit endings end with one `Written:` line listing every place the run wrote
- line 533: Endings, cards and Waiting lines name a build pipeline by its name first, numbers in parentheses; with only a number the kit reads the name from Azure DevOps, read-only
- line 534: One numbered Run next in the order to run it, each step with a one-line reason: blocking step first, then a step that frees held tasks, the work, plan housekeeping, commit and push; "Catch up first" marks only a blocking step
- line 535: A table in chat never has HTML line breaks in a cell; parts are joined with `; ` and a long row moves to a list; `kit-lint` fails one in the kit's text and printed endings
- line 536: An ending never prints the same `Waiting:` line twice, in the ready checks and the build walk

#### C005: Run kit scripts the same way on every host (11 rows)

- line 548: Kit files are changed with the host edit tool; never an inline `python -`, `node -e` or heredoc script
- line 550: Name a local file as a code span, repo first when several repos; never a link, `file://` or absolute path
- line 551: Interpreter: `python` on Windows, `python3` elsewhere, then `py -3`; the Store alias message means not found
- line 552: Set `PYTHONUTF8=1` and `-X utf8`; use the same interpreter for every script in a run
- line 554: Silent Python finder snippet for bash and PowerShell
- line 555: Do not use `/tmp` as a portable path; use the host temp directory
- line 559: A command-only refusal is never a reason to stop; follow the file instead
- line 560: A `Command:` line inside an opened skill is not started again; the opened skill prints no Run next of its own
- line 561: `--get <field>` prints one field, so no pipe is needed: `build_walk.py next`, `repo_sync.py status`, `verify_rows.py set`, `walk_progress.py readiness`, then `branch_run.py`, `repo_sync.py` and `pr_common.py`
- line 563: Set `MSYS_NO_PATHCONV=1` for a `rev:path` argument on Git Bash
- line 564: Long script output is capped and says how to see more; `kit-lint` flags a reference over 6 KB and a skill whose first reads are over 15 KB, and files already over may not grow

#### C007: Find and read a pull request the same way in every PR skill (8 rows)

- line 607: The four pull-request skills share one read-only script and none runs another
- line 609: A bare number resolves from kit records first (`resolve`); several candidates are asked, never picked
- line 610: Host order: `gh`, then `az`, then the no-host step; never ask for a sign-in the resolved host does not need
- line 611: Who opened a PR and whether it merged, read with a short timeout and a stated reason on failure
- line 612: `find` lists open pull requests for a head branch; more than one is asked, never newest
- line 614: PR skills only read `claims.md`; they never write, clear or commit it
- line 616: Never start a browser or device-code sign-in; never print or store a token; secrets and personal data redacted
- line 617: Every host lookup stops at its timeout (10 seconds for Azure CLI, 8 for GitHub CLI); after one lookup gets no answer the run uses the recorded state and says `Host not reached, used the recorded state.`

#### C010: Write the first spec and seed system notes for a spark (19 rows)

- line 688: Seeds `docs/system/landscape.md`: short paragraph, v0 versus later, bulk A#, only constraints the repo or spark shows, one line per stated connection, empty feature index
- line 689: Seeds `docs/system/repos.md`: the repo in front of you, status `exists` or `proposed`, one boundaries line if shown, an empty `## Synced at` section
- line 690: Seeds `docs/system/diagrams.md`: one system-context diagram of what is actually there, no invented services
- line 691: Seeds `docs/system/adr/` only when a cross-cutting choice already had real alternatives
- line 692: Seeds or fills `glossary.md` from the repo, the spark and answers; meaning the source never states is `to be researched`; ordinary English and bare code identifiers are skipped
- line 694: Existing `docs/system/` is not rewritten, except the index row, a repo and ADR row for a new repo, glossary rows, and the picture update
- line 696: Fill rule: goals are outcomes; non-goals matter as much, and brownfield lists "do not replace existing auth" style non-goals
- line 697: Fill rule: journeys include one happy, one failure, one empty or first-run path of this feature
- line 698: Fill rule: each acceptance item is a yes/no checkbox testable by a stranger; unit, system or browser named only when obvious; no test list
- line 699: Fill rule: open questions stay open; remaining assumptions go in a short `## Assumptions` section
- line 700: Brownfield does not respec the product or invent an architecture; only constraints that affect the slice are noted
- line 702: Picture update: adds what this pass added to the short description, the diagram and how the parts connect; never rewrites existing lines; no second turn
- line 703: Slice `Synced at: <repo> <branch>@<short sha>, <date>` line on `spec.md` when only that slice's code was read; `repos.md` Synced at lines stay untouched
- line 704: Closing output: spec path and `docs/system/` paths written, mode, 3 to 5 decisions still worth arguing as a list, not a question
- line 706: On a `spec/<slug>` branch the output says no implement there and does not list the later pull request
- line 707: Last line counts gaps (acceptance not testable) and open questions: `Left: 2 gaps to tighten, 3 open questions. Next: /crav1-tighten-spec <slug>`
- line 708: Last line when nothing is left: `Nothing left to tighten. Next: /crav1-plan-from-spec <slug>`
- line 709: Uncommitted line is added when a file changed; the next step is not run
- line 711: Refuses application code and `plan.md` unless asked; does not invent a company, market or user unless marked an assumption

#### C012: Write the first spec, system notes, diagrams and ADRs for an idea pile (18 rows)

- line 746: Branch first when the repo has commits, through `/crav1-create-feature-branch`; no spec or system files until the branch choice is done or skipped
- line 747: Seeds a thin `docs/system/` when missing: `landscape.md`, `repos.md`, `diagrams.md`, `glossary.md`, and an ADR only for a cross-cutting choice with alternatives
- line 748: Glossary rows only for words the source already uses; unstated meaning is `to be researched`; existing glossary gets only new rows in sorted place
- line 749: A needed new repo gets a landscape ADR and a `repos.md` row before the spec; nothing else in an existing landscape is rewritten
- line 750: When the run read a whole repo, sets that repo's `Synced at` line in `repos.md` (`- <repo> <branch>@<short sha>, <date>`), replacing only that line, adding the section if missing
- line 751: When the run read only one slice, writes or updates `Synced at: <repo> <branch>@<short sha>, <date>` on that slice's `spec.md`; unread repos get no stamp
- line 752: `spec.md` from the template plus `## Constraints` (accepted ones only), `## Assumptions` and `## Trace` (idea cluster to section)
- line 753: Acceptance stays a yes/no checkbox; unit, system or browser named only when obvious from the source; no test list
- line 754: `diagrams.md` with at least a context diagram and a v0 happy-path sequence; state or data model only when needed
- line 755: Diagram type choice: mermaid for graph, sequence, state, entity and deploy views; ASCII for trees, field tables, CLI layouts and a linear pipeline
- line 756: Never the same view as both mermaid and ASCII; class diagrams, every microservice and CI/CD are skipped
- line 757: A diagram that encodes a decision needs an ADR or a `proposed` caption
- line 758: ADRs only for choices with real alternatives; hunches with no alternative become constraints; default status `proposed`
- line 761: One feature-index row on `docs/system/landscape.md` for a new spec folder; no second row for an existing slug
- line 762: Picture update: adds new facts to the short description, diagram and connections; existing lines and glossary rows are not rewritten
- line 763: Closing output: paths written, ADRs captured versus still open, 3 to 5 remaining arguments; no pull request listed on a `spec/<slug>` branch
- line 764: Last line `Left: N gaps to tighten, M open questions. Next: /crav1-tighten-spec <slug>`, or `Nothing left to tighten. Next: /crav1-plan-from-spec <slug>`; Uncommitted line when a file changed
- line 766: Refuses application code, and `plan.md` unless asked

#### C013: Map a pile of notes and repos into features and repos (5 rows)

- line 780: An `@` codebase with no other word defaults to "new system, this code is context"; `extract-as-is` is an explicit override that still partitions into slices
- line 781: Named repos and no intake files, where the job is one architecture spec, goes to `/crav1-existing-to-specs`
- line 785: Map proposes the repo map (1 to N): purpose, create versus exists, what must not cross a boundary; status `proposed` until a URL exists
- line 788: Map stops with no files; confirming the map confirms the bulk assumptions unless edited
- line 790: "Use assumptions" makes a mushy slug ready; leftovers become Open questions in its spec

#### C015: Write one spec per feature in parallel workers (7 rows)

- line 828: Worker writes `spec.md` (with `## Repos`, `## Constraints`, `## Assumptions`, `## Trace`), slice `diagrams.md`, slice ADRs, `export/`, optional `notes.md`
- line 829: Worker copies applicable bulk A# and adds slice-local A# only when intake forces a guess; ungrounded requirements become Open questions
- line 833: Closing output: paths written, ready versus interviewed slugs, landscape versus slice ADRs and open ones, 3 to 5 remaining arguments
- line 834: Last line counted per slug and summed: `Left: N gaps to tighten, M open questions across K specs. Next: /crav1-tighten-spec <first slug>`, or `Nothing left to tighten. Next: /crav1-plan-from-spec <slug>`
- line 835: Does not commit; the Uncommitted line is the reminder; the next step is not run
- line 836: Azure Repos only: one question listing every new spec folder without `work-item.md`; slice workers do not ask
- line 837: Later features are told to use `/crav1-spark-to-spec` or `/crav1-ideas-to-spec` with `@docs/system/` and a new slug; a new repo means landscape ADR, `repos.md` row, spec, index row

#### C018: Match a dump against existing code, one spec per slice (14 rows)

- line 913: Refuse a greenfield input: one line goes to spark, a pile of ideas to ideas or bundle; do not match a brief to empty code
- line 914: Map: per slice a slug, title, repo, first match `done` / `partial` / `not in the code`, evidence paths, code facts vs dump-only facts
- line 915: Map lists code no slice covers on the side (repo, path, one line)
- line 916: Facts treated as accepted go on the map; a fact left off stays inferred
- line 917: Map confirm: findings table then one card, `yes (Recommended)` or typed changes; no `Edits` option; a map edit is the confirmation
- line 918: One branch for the whole dump through create-feature-branch (`feat/<landscape>` or `system`, `spec/…`, stay)
- line 919: Seed `docs/system/` (landscape, repos, diagrams, glossary, ADR only for a real choice) from repos and the confirmed match, no intake interview
- line 920: `## Code with no slice` section in the landscape from the map's uncovered code
- line 921: Existing `docs/system/`: fill gaps only (unlisted repo rows, new ADR, missing diagram, glossary rows in sorted place); never set an existing `Synced at`
- line 923: Done and partial slice spec: Status, What the dump says, In the code (partial names what is missing), three-way Trace, open questions left open
- line 924: `not in the code` slice stays thin: status, dump text, one sentence, empty Trace, open questions
- line 926: One feature-index row per slice on the landscape with the match status in Notes; no duplicate row for a slug
- line 927: Picture update after the index (short description, diagram, connections) without a second turn
- line 928: Bundle-route report: paths written, done / partial / not in the code counts, where the uncovered-code note is, Run next `/crav1-tighten-spec <first slug>`

#### C019: Recheck repos against specs (11 rows)

- line 940: Recheck repos: the named ones, else every row of `docs/system/repos.md`; none: stop (headless message)
- line 941: Recheck optional path scope narrows units and stale-claim checks
- line 944: Recheck reads every spec's `## In the code`, Match status, `Repo:` line, and the architecture spec as coverage
- line 945: Recheck with no spec folders stops and points at `repos-and-bundle`
- line 946: Large repo (over 200 units, no scope): card with pick a path, changed since last read, whole repo anyway
- line 947: What counts as a unit (route, job, module, UI folder, CLI command, flag, migration set) and what is skipped (tests, generated, vendor, build, docs)
- line 950: `broad citation:` flag for a folder citation that covers everything under it
- line 953: Recheck report per repo: gaps with nearest spec, stale claims, unclear and broad, counts, note lines, or the "No gaps" line
- line 954: Per-gap batch card: add to nearest spec, new spec, `Ignore` (dismissed), `Leave`
- line 955: A stale claim gets no choice; the report names `/crav1-tighten-spec` for that spec
- line 957: Recheck ending: Run next names add-to-spec, tighten-spec, spark-to-spec, or nothing, by the first gap

#### C022: Add a fact to a spec as a quoted, labelled line (11 rows)

- line 1013: A file under `docs/research/` with no new quote runs the research clear check, with no slug question
- line 1016: Say what is already in the spec and do not paste a second copy (`**Already there:**`)
- line 1017: Label a drawn connection `**Inferred:**`, never as an accepted fact
- line 1019: Add an acceptance checkbox only for a check a stranger could run; kind left for plan
- line 1021: Signed-off UI screens: say once, above the write card, that the change touches a signed-off screen; Run next is `/crav1-design-ui`
- line 1022: Append one `## Trace` line saying what this pass marked new, already there and inferred (heading not created for that alone)
- line 1023: Sources disagree: the newest source that records a decision wins; otherwise an open question; one conflict pass after a multi-file intake
- line 1024: A plain uncontested fact is applied without asking and listed in the summary; a decision-changing or conflicting fact is asked
- line 1025: Impact check before any other edit: read `docs/system/` and every other spec; if affected, one card Apply the listed edits or Leave the other files alone
- line 1026: Listed `docs/system/` edit to a `repos.md` row keeps the `Synced at` line unset and uncleared
- line 1028: A missing glossary row the new information uses can be one listed edit; meaning only from the source, else `to be researched`

#### C023: Link answers and asked marks to open questions (11 rows)

- line 1040: A clear answer to an open question is linked under it as an `Answered:` line with date, who, kind, quote and source
- line 1043: One item that clearly answers two questions links to both; two items for one question each get their own line
- line 1044: A mail, transcript or chat that shows a question being asked writes `Asked:` with the source date (`Date from <kind> <date>.`)
- line 1045: A quoted-back question takes the date of the earlier mail it quotes; no date, leave the mark as is
- line 1046: `Pending:` and `Asked:` lines: one per person, a later mark replaces the earlier, `Pending:` removed when `Asked:` is written
- line 1047: After a meeting import, questions asked but not answered go back to open; `Pending:` becomes `Asked:`
- line 1048: After an `Answered:` line, list leftover open-state notes and old values; on yes append `Superseded <date> by <decision>.`
- line 1049: Answer that would change a spec line names `/crav1-resolve-open-questions` and does not run it
- line 1050: Dump or code change adds `Answered:` lines and `Asked:` lines after the imported-sources check
- line 1051: `stale_state_lines.py`: list leftover open-state notes and old values after a decision; write only with `--yes`; a quote line is never changed; a question matched by words
- line 1052: Open-question lines `Pending:`, `Asked:`, `Answered:` and `Blocks:` under a spec question

#### C026: Turn meeting minutes or a transcript into spec items (3 rows)

- line 1116: Keep a new feature names `/crav1-spark-to-spec`, `/crav1-ideas-to-spec` or `/crav1-bundle-to-specs` (bundle for two or more); never run
- line 1117: Keep a bug names `/crav1-fix-bug`; an unclear keep asks which spec or Treat as a new feature
- line 1119: Save for later writes the slug (or `general`) to the note's `later_for`; listed by help, tighten-spec, show-or-ask and retire-spec

#### C028: Read a pull request and its threads into a PR note (14 rows)

- line 1153: `pr<n> candidates` (or `candidates 1,3`): take only the record's `to spec` and `to decision` Points not yet `in spec`
- line 1154: PR note: one note per pull request, keyed `source: PR <n> <repo URL path>`, filed by created date, never a second note
- line 1155: PR note read again: new `## Description as of <date>` only when the text changed; earlier sections never rewritten
- line 1156: PR description goes through the personal-data and secrets check and the four image options; images saved as `<note>-<n>.webp` or `.md`
- line 1158: `pr<n> all` writes a `## PR updates as of <date>` section: description if changed, one heading per thread, bots skipped, edited comments marked
- line 1159: `pr<n> all` adds an `open` Point for each thread with no Point and updates `host <status>` on those that have one
- line 1160: `pr<n> all`, signed out: ask to sign in, paste the comments, or stop; headless prints `PR <n> comments not read.`
- line 1161: `pr<n> all` ending: Run next names `/crav1-pr-status` for every PR touched
- line 1162: `pr<n> candidates`: stop with `No PR record for PR <n>` when there is none, or `No open candidates in PR <n>.` with a pr-status Run next
- line 1163: Candidates run as one `fact` dump from the PR record; a not-yet-decided `to decision` Point becomes an open question with `Pending:`
- line 1164: `pr_points.py in-spec` and `answered` set `in spec <slug> <date>` or `answered <date>` on one Point, only with `--yes`
- line 1165: PR record lines in the PR note: Order, Point, Read, Ready, Reviewed, State; Point statuses (done, agreed, declined, answered, open, waiting on, needs, follow-up, migrated) and tags
- line 1169: Thread status change (set-status or resolve) only after a yes for that one thread; a host status is a hint, not the verdict
- line 1171: PR note and shared `## PR record` with Order, Point, Read, State lines

#### C030: Keep an imported source as its own folder (27 rows)

- line 1250: Ask once whether a mail and its attachment, or a meeting and its screenshot, are one source or several
- line 1251: Source folder `README.md`: kind, sender or participants, date and time as shown, how converted, where the original lives, left-out list, superseded-by
- line 1252: A pasted mail, transcript or chat with no file is written as a text file; the README says it was pasted
- line 1254: A mail is written as text `mail.md` with a `From`, `To`, `Cc`, `Date`, `Subject`, `Message-ID` header block and the body word for word; the original stays outside the repo
- line 1255: The mail duplicate check matches `Message-ID`, else `Date`, `Subject` and `From`; an old mail file counts
- line 1263: Binary file handed over: four options per file (as-is, compress, convert to text, leave out and name where the original lives)
- line 1265: A `.docx` or PDF transcript is converted to `transcript.md` word for word and checked before use
- line 1267: Extract images into a temp folder outside the repo and delete it at the end, also on failure
- line 1268: An image the kit cannot view is left out as `[Image left out: <name>, not viewed]` and listed for a person to check
- line 1269: Exact duplicate images are stored once; the README lists each place; one question per image
- line 1270: Text under a black box in a PDF is never copied; mark `[redacted in source]`
- line 1271: A `.docx` is read with tracked changes accepted, each change and comment listed in the README; ones that affect a spec become open questions
- line 1272: An ambiguous date (`03/04`) is kept as written with an open question; never guessed
- line 1273: A newer version of an imported document marks the older folder `Superseded by:`; only the newest is read for specs
- line 1274: A `.docx` becomes Markdown with `docx_to_md.py convert` (paragraphs, headings, lists, bold, created date) and is checked word for word with `check`
- line 1276: Several documents get one folder each; after all are read the conflict pass runs; a run with no window uses the two-pass mode
- line 1277: A mail is written as text `mail.md`, the original stays outside the repo, and each embedded image is listed with convert-to-text or compress recommended, asked once before writing
- line 1278: A file that is not an imported source does not get a folder; the worker writes the `Source:` and `Trace:` lines and does not import again
- line 1279: Sources folder `docs/sources/YYYY-MM-DD-<slug>/` with originals and a `README.md`; quotes carry `Source:` and `Trace:` lines
- line 1281: Source rules: superseded versions kept, newest decision wins, ambiguous dates kept as written
- line 1282: Word files accept tracked changes flagged; comments listed; duplicate images stored once
- line 1283: Imported sources: a quoted mail, transcript, chat, or screenshot is stored once under `docs/sources/YYYY-MM-DD-<slug>/` with the personal-data and secrets check before slices
- line 1284: The original stays outside the repo, wherever the user chooses (OneDrive or other); the repo keeps only a text copy, which records file name, date, size and the user-given location so the right file can be found
- line 1285: Text copy by kind: a PDF gets its extracted text with tables as Markdown; an image gets its visible text plus a description, a diagram as mermaid; an unclear part is marked "check the original"
- line 1286: Import re-read: after each import, a clean second read of the original (fresh, not seeing the first result) is compared with the text copy and note; anything missed or different is listed for the user
- line 1287: On-demand re-read: the same second read runs later when asked (for example after a kit improvement) over stored text copies, and over the binary when the user points to it
- line 1288: No `originals/` folder and no binaries: redacted text copies sit in the note folder; readers map old copy paths stored in events

#### C031: Check imported sources for personal data and secrets (8 rows)

- line 1300: Personal data check: flag work and private emails, phones and addresses in text and images, with a recommendation each (keep work contact details, redact private ones)
- line 1310: The "not legal advice" note with the hosted place, shown once above the flagged list
- line 1314: A redaction is noted in the README by kind, says the file is no longer the untouched original; nothing written until every item is answered
- line 1318: Personal-data table: work email, office phone and address kept; private ones redacted; unplaceable ones asked
- line 1321: Import hard cases: temp files outside the repo, unviewable images, headless two-pass, partial extracts, black-boxed text
- line 1322: Personal-data and secrets check on the draft and posted text before saving; secrets always redacted by kind
- line 1323: Personal-data and secrets check runs on the draft; a secret is always removed and never a choice
- line 1324: Transfer data policy is used when it exists, may be written after a yes, and an unplaceable item is asked one at a time

#### C032: Keep one full note per input (10 rows)

- line 1340: Note is never absorbed and never split; no absorb question; `used_by` grows as specs take points
- line 1342: Duplicate check: same source again says `already imported on <date> as <note>`; options Reuse the existing note (Recommended) or Skip
- line 1343: Same point from a different source adds the new note as a second `Full source:`; never repeat the point
- line 1344: Each spec point is followed by `Full source: docs/notes/...`; the slug is added to `used_by`
- line 1345: A parked spec (`Parked:` line) gets nothing written; its slug goes in `waiting_for`; say `saved as a note for <slug> (parked)`
- line 1350: `notes_index.py --check` exits 1 when an index differs from a rebuild
- line 1351: `notes_index.py later --slug <slug or general>` lists notes saved for later
- line 1354: Generated notes indexes (per month and top level); a check fails when stale
- line 1355: Same source again is not written twice: `already imported on <date> as <note>`
- line 1356: Note fields `used_by`, `waiting_for`, `later_for`, `commits`, `pr_note`; older flat notes migrate

#### C035: Take in commits merged since the last sync (6 rows)

- line 1435: `start_check.py state`: `origin/<base>` before a stale local base, one quiet fetch, merged tip found with its merge commit and PR number
- line 1437: Merged-since-sync check with a take-in card, using `--merged <branch>=<merge commit>` after the branch is deleted
- line 1438: Merged-since-sync check before the closing prompt, with a take-in yes card; skipped for a PR with no spec
- line 1439: At the start: merged-since-sync check against each `Synced at:` branch, with one `take-in` card
- line 1440: Merged-since-sync check per spec before its write card: one yes card to take in merged PR commits, then stamp; `not now` writes nothing
- line 1441: Auto flow runs the same check headless and prints its report line when the status is `merged`; writes nothing for it

#### C038: End an add-to-spec run and restamp the walk (5 rows)

- line 1491: Run ending: `The new information is not tightened yet.` with `/crav1-tighten-spec <slug>`; a changed spec with an open walk gets `The new information reopened the walk.` with `/crav1-tighten-and-plan-ready-to-build <slug>`
- line 1492: Run ending when nothing changed: `Run next: nothing needed now.`; a `**Conflict:**` written names `/crav1-resolve-open-questions <slug>`
- line 1493: `ending.py` prints the ending from the shared helper; a checked-out `design/<topic>` branch is a stay card and never offers a switch to the default branch
- line 1496: Stop report: target spec, source folder, note and date, transfer policy written, added and already there, open-question links, impact, research, glossary, picture lines
- line 1497: After add-to-spec adds a spec line, its ending says plainly whether that line creates work

#### C039: Walk spec issues one at a time (20 rows)

- line 1510: Reads `spec.md` and notes `diagrams.md`, `adr/`, `tasks.md`, `export/`
- line 1511: Findings from `crav1-review-architecture-agent` or `crav1-spec-reviewer-agent` already in the chat each become their own issue, split if bundled
- line 1512: Issue list `I1`, `I2` with one defect, ambiguity or misplaced decision each; sources in order: reviewer, code disagreements, fresh read, gone branch, stale mark
- line 1513: Typical issue shapes: acceptance not yes/no, test list or unneeded check kind, missing happy, fail or empty path, mechanism in a requirement, open question cuttable to non-goal, tech gap with no home, diagram or ADR contradicting the spec
- line 1514: Skips nitpicks, merges duplicates, prefers few sharp issues
- line 1515: A stale research mark under `## Research findings` may be one issue; the mark and the research note are not changed
- line 1516: No issues and the tight-enough list passes: offers only to stop and use Plan Mode, or to run `crav1-spec-reviewer-agent`
- line 1517: Index every turn: remaining `I#` titles only, current one marked
- line 1518: Current issue card: finding with the quoted line, why it matters, 2 to 4 options each with a plain name, what changes and impact
- line 1520: A "whether" finding with no deciding source is recommended `ask` or `keep`, never a patch that makes the decision; a patch contradicting a source line quotes it and is never recommended; `ask` or `keep` is always listed
- line 1523: No turn-level `apply-notes` and no menu of workflow modes ("apply the whole review", "full pass")
- line 1524: After a pick: patch only what that resolution allows, recap Added, Removed, Still open, warn if acceptance is still mushy, advance
- line 1525: A patch that makes `diagrams.md`, `adr/` or `export/` contradict the spec is followed by `sync-here` or by that drift as the next issue
- line 1528: An issue whose only work is an `Answered:` line, or that repeats an open question, is not walked: `Left for /crav1-resolve-open-questions: I3, I10.`
- line 1531: Notes saved for later on this spec (`later_for` names the slug) are listed once at the start as `Saved for later: <note>` and are input, not issues
- line 1532: Hard rules: prefer cutting scope, architecture goes to Constraints or ADRs, preserve architecture only when a real codebase exists, never expand v0, no Plan Mode or code
- line 1533: Tight-enough checklist: one primary user, v0 versus later explicit, non-goals, happy, fail and empty paths, every acceptance a yes/no check, open questions listed
- line 1534: Done with open questions left: Run next with reason `Open questions are still listed.` above `/crav1-resolve-open-questions <slug>`; never a `Next:` line
- line 1535: Done with none left: Run next with reason `The spec is tight enough to plan.` above `/crav1-plan-from-spec <slug>`; the spec reviewer is not named
- line 1536: Tighten-spec warns when the spec's pull request notes hold follow-ups not yet in the spec, and names the add-to-spec command

#### C040: Check the spec against the committed code (9 rows)

- line 1548: Committed-code read, step 1: a spec with no code behind it (`not in the code`, no `## In the code`) skips the read
- line 1549: Committed-code read, step 2: a partial spec or one naming paths but no readable repo is too thin; stops and names `/crav1-add-to-spec` or `/crav1-existing-to-specs`
- line 1550: Committed-code read, step 3: reads the code on the repo and branch the spec names, not the open checkout
- line 1551: Repo and branch come from the Match repo line, a `Synced at` line or another spec line, never from `docs/system/repos.md` or the open checkout
- line 1553: Several work branches are read without checkout (`git show`, `git diff`) from refs on disk, never fetched; each piece names its branch; an unmerged-only piece is `only on <branch>, not merged`; remote copy age is named
- line 1554: A stub (placeholder such as `.gitkeep` on main) is not the code; stop and say so
- line 1555: Spec names no branch: stop and ask which branch has the code, options being the listed branches; main is never assumed
- line 1557: A written branch that split off another listed branch asks "<branch> split off <parent>. Does it merge into <parent>?"; yes writes `(into <parent>)` and `(spec branch)`; headless asks nothing
- line 1561: A listed work branch that is gone and not merged is one issue with `mark-dropped`, `to-open-question` and `keep`; a gone but merged branch shows `merged, branch deleted` with no offer; a rewritten branch is only reported

#### C041: Fix spec issues from a fixed catalog of patches (7 rows)

- line 1573: `make-testable`: rewrites a SHALL or acceptance into one yes/no check, no extra features, no test list
- line 1574: `cut-from-v0`: moves the capability to non-goals or later and shrinks dependent journeys and acceptance
- line 1575: `to-constraint`: removes the mechanism from requirements and records it under `## Constraints`
- line 1577: `to-open-question`: adds or keeps a numbered open question instead of guessing
- line 1579: `add-missing-path`: writes the absent happy, fail or empty path with a matching yes/no acceptance line
- line 1580: `keep`: accepts the current text and says the cost; no disk change
- line 1581: `ask`: at most 3 questions about this issue, no edits, the issue is retried next turn

#### C042: Tick acceptance boxes only from passing verify rows (2 rows)

- line 1597: `tickable` adds `recheck item N (verify A#)` to the verify note of a later open task that touches the evidence files; only failing or unmatched rows become carded issues
- line 1600: Proof line from task `covers` shown in `verify.md` and the status page

#### C043: Walk open questions one card at a time (15 rows)

- line 1612: Short question list by default; `detailed` shows blocks, why, known so far, who can answer, asked status, sources, suggested answer
- line 1614: The architecture spec `docs/architecture/spec.md` can be picked; `docs/architecture/designs/` is never read
- line 1615: One named question (`Q2`, `orders Q3`, matching words) is walked alone and the run stops after it
- line 1616: Ending after one question lists the still-open titles and `Run next` names `/crav1-resolve-open-questions <slug>`
- line 1617: List includes every open-question bullet (older numbered items too) and unresolved assumptions A1, A2 not already a question
- line 1618: `Q#` numbers are display only, never written; a `Q#: letter` answer is mapped back to the question by its words
- line 1620: Index every turn: remaining `Q#` titles only, current one marked
- line 1621: Current question card: quotes the spec line, says what is undecided, why it is still open, 2 to 4 options each with impact
- line 1622: Question with an `Answered:` line quotes that answer and its source and offers it as first option
- line 1623: `Asked:` and `Pending:` lines are shown in the `detailed` entry only
- line 1625: Always at least two substantive answers besides keep open, unless the only honest choice is keep versus cut
- line 1629: Recap after each patch: Added, Removed, Still open for that question
- line 1630: List done and new gaps appeared: `Run next` names `/crav1-tighten-spec <slug>`
- line 1632: Only kept-open items remain: `Run next: nothing needed now.`; export and architecture review are not named
- line 1633: Refuses to write application code and to start Plan Mode until the user is done

#### C044: Fold an answer into the right place in the spec (13 rows)

- line 1645: Answer option folds the decision into a requirement, journey, acceptance, `## Constraints`, non-goals or an ADR and removes the question with its `Asked:`, `Pending:`, `Answered:` lines
- line 1646: When the question had an `Answered:` line, its quote and source stay with the folded decision
- line 1648: Cut from v0 (`cut-from-v0`) moves the item to non-goals or later and removes the question
- line 1650: Decide via ADR (`to-adr`) writes or updates `adr/NNNN` as proposed or accepted and removes the question
- line 1651: Narrow first (`ask`) asks at most 3 multiple-choice questions about this question and edits no file
- line 1652: Sync this artifact (`sync-here`) updates the diagram or ADR an answer invalidates; only with an answer
- line 1653: If an answer makes a named diagram or ADR wrong, the next item is that drift; it is not skipped silently
- line 1654: An acceptance line added by an answer is yes/no and names unit, system or browser only when obvious
- line 1655: Never removes an `Approved:` line and does not walk `## Approval needed`
- line 1656: Stale-state check after Answer or Cut from v0: `stale_state_lines.py` lists notes still saying `Possible answer`, `Waiting for`, `stands until`, `**Conflict:**` and lines with the old value
- line 1657: One card `Mark N notes superseded and update M lines?` with the diff; yes runs the script with `--yes` and appends `Superseded <date> by <decision>.`
- line 1658: Stale-state check never changes a blockquote, an `Answered:` line, or an old value only inside quotes
- line 1659: Stale-state check finds the question by its words or stable id; a bare `Q#` is refused; `--changed <C#>` for a constraint

#### C045: Settle conflicting quotes (5 rows)

- line 1672: Every `**Conflict:**` line is listed after the questions as `C1`, `C2` with no choice word
- line 1674: Conflict options: take the new quote, keep the decided line, answer in my words, keep it open; recommendation first with the newer owner source preferred
- line 1675: Settling a conflict keeps the decided line's source and adds the new note as a second source, removes the Conflict line
- line 1676: Settling a conflict adds a trace to the note named in `Full source:` and rebuilds the notes index
- line 1677: Headless or bot run lists the conflicts and settles none

#### C046: Record a person's yes on an approval item (15 rows)

- line 1689: A yes for an `## Approval needed` item is not `Answered:`; name `/crav1-record-approval`, never write `Approved:`
- line 1690: `needs_yes` is waiting, not blocked: offer the Approval needed item card `write the item` or `leave it`
- line 1692: After `needs_yes`, Waiting names the person's yes; Run next is the draft request or `/crav1-record-approval`
- line 1694: A constraint where a named person gives a yes before something becomes an `## Approval needed` item with `Person:` and `Holds:` listing the tasks that do that work
- line 1695: `approval_needed.py` `gates` suggests the `holds` list; no second item for the same person and what; no match asks once which tasks; never `Approved:`
- line 1702: The line shape: `Approved: <person>, <source date>, <source>, "<quote>" (accepted by <recorder> <date>)`, with both dates kept
- line 1703: Refuse a source date or accepted date that is not `YYYY-MM-DD`, and a quote that holds a double quote
- line 1704: Show the constraint from `## Constraints` that names this person next to the quote; with none, say so and still ask
- line 1705: Check the quote for personal data and secrets before the write; a secret is removed and is never a choice
- line 1711: A `Cleared: <date>, material change: <why>` mark voids the `Approved:` lines above it, and the new line goes below it even when its words match
- line 1716: A live `apply` still needs the user's own yes in that build run; the task stays unticked until then
- line 1717: Ending: the line, who it is for, the tasks it unblocks, Run next `/crav1-build-tasks <T#>` with the reason "that approval is on record and the task can start"
- line 1719: `Uncommitted:` line after the spec changed, pointing to `/crav1-finalize-commit`
- line 1725: Approval gates: a test-only, docs-only or chore-only change is an implied approval, said as `Approval implied: <kind> change (T<n>)`
- line 1726: Any other gated change gets one card, **Wait for the approval** or **Skip it, with a reason**; the reason is recorded in the spec Trace and on the merge line, and a recorded skip releases the hold on its tasks; never a silent skip

#### C048: Keep the system picture current (19 rows)

- line 1778: Picture offer once at the end of a read-environment or suggest-tests handoff: "Run `/crav1-refresh-system-notes`?" yes or no, never run
- line 1779: Picture offer once per board when a slug is `done` or a slice is retired: `Run /crav1-refresh-system-notes?` yes or no
- line 1780: Picture offer: when the bug changes which part talks to which, asks once `The system picture may now be out of date. Run /crav1-refresh-system-notes?` (yes or no) and does not run it; no connection change, no question
- line 1781: Picture offer after a live fix that changes how parts connect: `Run /crav1-refresh-system-notes?` yes or no
- line 1782: Picture offer after one or more marks lines are added: `The system picture may now be out of date. Run /crav1-refresh-system-notes?`
- line 1783: Add what is new to the three picture places and rewrite nothing already there
- line 1784: Run alone: the source is each `docs/specs/<slug>/spec.md`, skipping `_template` and sentences marked inferred
- line 1785: Run alone with no spec folders: say so, write nothing, do not invent a picture from the repo
- line 1786: Run from a caller (spark, ideas, intake, match, match-dump, add-to-spec): only what that pass added is new; no interview, no scan of other specs
- line 1787: `docs/system/` missing: stop and name one command by what the user brought (five-way list), or name all five; never seed the folder
- line 1788: A part or connection the source does not state is not new; never infer from code; a "does not" line counts as a connection
- line 1789: Short description: replace the template sentence; otherwise keep every sentence and add one sentence per new part at the end
- line 1790: Diagram: replace the sample fence with stated parts, else append new nodes and edges; never rename or redraw; one fence only
- line 1791: Write a missing `diagrams.md` from the asset when `docs/system/` exists
- line 1792: `## How the parts connect`: add the heading and intro line when missing, then one bullet per new connection, never edit an old bullet
- line 1793: Nothing new: write nothing and say the picture is current
- line 1795: Handoff from read-environment: add lines marked `Seen in <host> <environment>.`, keep `shared with prod` and `prod only` labels, add a connection only if the section says it is shown; nothing when `docs/system/` is missing
- line 1796: Report: what was added (file and line), the `Synced at` line written or none, the research summary, `Run next: nothing needed now.`, Uncommitted line
- line 1797: Never commits, plans, or runs explain, plan-from-spec, spark, or finalize-commit; never clears a research mark except through the research note path

#### C049: Suggest missing tests for one piece of code (12 rows)

- line 1814: Spec choice: the named spec, the only spec, or options only (`docs/specs/<slug>/` with title) when several; skips `_template`
- line 1815: No existing spec stops, names the fitting starter without running it, writes nothing; never creates a slug or folder
- line 1816: Reads only the pointed code, its existing tests, and that spec
- line 1817: Skips breaks already covered by tests, checks already on the spec as acceptance, and lines under `## Dismissed test suggestions`
- line 1820: When nothing can break uncovered, says so and invents no suggestion
- line 1822: Every later turn repeats the full list with `kept`, `left` or `dismissed` marks; nothing dropped to keep it short
- line 1825: Batch words like `C1 keep, C2 leave` apply only to named suggestions in order; silence is not dismiss
- line 1826: `Keep` opens the add-to-spec suggest-tests handoff, which adds one `**New:**` acceptance checkbox quoting the suggestion; does not start `/crav1-add-to-spec`
- line 1827: `Leave` writes nothing; suggestion stays listed and is offered again by a later run
- line 1829: After each answer recaps that one suggestion and asks the next; after the last, repeats the full list with marks
- line 1831: Ending: kept but not yet in the spec names `/crav1-add-to-spec` alone with its reason; nothing kept is `Run next: nothing needed now.`; no mention of plan; Uncommitted line
- line 1832: Kept and dismissed test suggestions as events; a dismissed one can be brought back

#### C052: Park a spec and pick it up again (5 rows)

- line 1915: While parked, plan, build and the ado-sync push branches skip it with `skipped: <slug> (parked)`
- line 1916: While parked, help and show-or-ask list it as parked with the count of waiting notes; add-to-spec saves matching input as a note waiting for it
- line 1918: Un-park finds notes with the slug in `waiting_for` (or an old `Waiting for <slug> (parked)` line) and lists `later_for` notes as `saved for later` that stay put
- line 1919: Un-park reads each waiting note in full and suggests what fits now, saying when another active spec is the better fit
- line 1920: Un-park summary, then on yes: remove `Parked:`, add the chosen points by the add-to-spec rules, move the slug from `waiting_for` to `used_by`, run the notes index generator

#### C053: Show every open question and its marks (7 rows)

- line 1940: Show: an answered question still waiting for resolve is listed under `Answered, not resolved`
- line 1941: Show ends with counts (open, asked, pending, not asked, answered not resolved) and a per-person tally
- line 1943: Show ending: not-asked questions name `/crav1-show-or-ask-open-questions ask`; all answered name `/crav1-resolve-open-questions`; otherwise nothing needed now
- line 1944: Show reads `## Open questions` in `docs/architecture/spec.md` too; their marks go under that question in that file
- line 1945: Retired specs and `Moved:` pointers are skipped
- line 1946: A parked spec is still listed with its heading marked `(parked)` and can still be asked
- line 1947: A note waiting for a parked slug is shown as `waiting for parked <slug>`; a note with `later_for` is shown as `saved for later`; neither counts as open

#### C055: Draft a research request and track it (4 rows)

- line 2005: `ask research`: one question picked by topic words or `<spec> Q#`; the researcher is a typed name, else `git config user.name`, else nobody
- line 2006: Research request has Question, Why it matters (spec line, `Blocks:` tasks, deadline), Known so far, Sources, Who decides, Bring back (a research note under `docs/research/`)
- line 2007: Research mark: `Pending: drafted <date> for <who>, research.` written without asking; no confirm and no Asked? card
- line 2008: Returning research note goes through `/crav1-add-to-spec`; `/crav1-help todo` ranks the mark under Yours first

#### C057: Shape a design: rival designs, stages, goal changes and linked topics (2 rows)

- line 2062: `change-goal` rewrites an open topic's goal in place; old and new shown side by side before any write
- line 2065: A settled or leaning decision the goal change touches is marked reopened (`needs another look`)

#### C058: Decide design questions one at a time and settle them as draft ADRs (10 rows)

- line 2083: Read step: architecture spec, `left-out.md`, system notes, environment docs, research notes with stale marks, slice specs, data models, code
- line 2084: Plans, tasks and build maps of touched slices are read; planned work is named as planned, never proposed again; options list `Overlaps`
- line 2085: Missing `docs/architecture/spec.md` is said once and `/crav1-existing-to-specs repos-only one-spec` offered
- line 2086: Facts versus ideas: confirmed specs, code, config are facts; a user-supplied file stays an idea until supported
- line 2091: The user's own idea is its own option, `Your idea`, scored on the same drivers, never folded in
- line 2095: `to-research` records a research question; ending may name `/crav1-show-or-ask-open-questions ask research <topic>`
- line 2100: `settle` updates the end state, adds a draft diagram with planned parts dashed and labelled `planned`
- line 2102: Reversing an accepted ADR, constraint, approval item or environment fact is a revisit and needs `--revisit-yes` after a separate yes
- line 2105: When a slice needs a UI design and an architecture design, `/crav1-design-ui` runs first
- line 2107: After a decision the session does not recommend going on or stopping; it shows the session screen and waits; `discuss` with no text asks "What do you want to talk through?"

#### C059: Go ahead with the chosen design (2 rows)

- line 2124: Go-ahead copies end state and stages as one block under `## Decided, not built yet`, never under `## Confirmed`
- line 2127: Go-ahead adds planned diagrams and small fixes list; marks the chosen design `chosen`, others `rejected`

#### C068: Check that a spec is ready to plan (5 rows)

- line 2379: Spec is the `@`-mentioned one, else the latest edited under `docs/specs/` (not `_template/`); several candidates ask which slug
- line 2380: Reads `spec.md` plus `diagrams.md`, `adr/`, `export/`; the spec is the source of truth and a contradicting export or diagram stops with a pointer to tighten-spec or export-spec
- line 2383: Ready with leftovers: each kept-open question that does not block a first demo becomes its own entry under `## Risks`; no question about parking, keeping or answering it
- line 2387: Refuses application code (no feature files, refactors or scaffolds); a request to build is told to start a new chat with the plan
- line 2388: Does not use the host plan UI as a substitute for the files, does not invent endpoints, entities, screens or a performance goal, and does not run review-security, review-pr or suggest-tests

#### C069: Plan around pieces that are already built (6 rows)

- line 2403: A different open repo, an unlisted branch or a stub stops the read and names the right ones; the open tree is not read
- line 2404: Spec names no branch: stop and ask which branch has the code (options are the listed branches); the branch is not written onto the spec
- line 2405: A spec too thin for the read (partial, `done`, or `## In the code` without repo or paths) stops and names add-to-spec or existing-to-specs; no task is written
- line 2406: A built piece that already matches v0 is marked `already there`, is not a choice, and gets no rebuild task
- line 2409: Built piece choice C `Leave it`: no task; one `Left as committed: <piece>.` line under `## Left as committed`; a later run does not offer it again unless asked
- line 2410: A spec-versus-code disagreement is its own line with the same three choices, before any task; answers may be one line or a batch (`auth A, export C`); unanswered lines block writing

#### C070: Write `plan.md` and `tasks.md` with a trace, then recap (10 rows)

- line 2425: `plan.md` Files likely touched: real paths when a repo exists, else proposed paths marked `(proposed)`
- line 2427: `plan.md` Risks (one per kept-open question and stale finding), Out of scope (non-goals) and Left as committed
- line 2436: Recap command `plan_check.py recap --root --branch <current branch> --facts <file> [--uncommitted <n>]` prints every recap line as-is; the agent adds no line and no second `Next`
- line 2437: Recap facts file JSON: `built_pieces` (piece, choice), `branch_read`, `security_unmapped`, `stale_checked`
- line 2440: Recap lines for each built piece with its choice, the branch read, verify notes with no kind, kept security checks with no task (must be none)
- line 2441: Recap lists kept-open questions parked as risks with their `Blocks:` lines, each approval item, and each stale research finding or that none was stale
- line 2442: Recap states that the named checks are gated by `/crav1-verify-build-against-spec`, which is not run here, and prints the linter line
- line 2443: Run next on a `spec/<slug>` branch: `Open the pull request, since this specify-only branch is not on the default branch yet:` above `/crav1-open-pr <slug>`
- line 2445: Uncommitted line is added when files changed and are not committed
- line 2446: Plan Constraints and Risks name the spec line by its label or first words and say only what the plan does about it; the plan lint flags a plan line that copies most of a spec constraint

#### C071: Choose the checks each task needs (11 rows)

- line 2462: No linter: stop before Build, the user adds one or chooses to go on without; nothing is installed; build commands are not named
- line 2463: Verify kinds always available: `unit`, `system`, `browser`, `integration` (only when an edge exists); a kind is one check or many, not one test per kind
- line 2464: Verify kinds only when needed: `contract`, `load` or `speed` (only with a spec-stated limit, quoted), `accessibility` (with a browser check), `ui`, `golden` or `property`
- line 2465: An algorithm in the spec gets several named checks including corner cases of stated behaviour
- line 2466: Touching behaviour that already works gets regression checks; two parts meeting get an integration check
- line 2467: Kept security checks (`docs/system/security.md`, a `## Security` section) map to a task or `covered by T#` on the Trace row; a clash with a non-goal goes to tighten-spec
- line 2468: A kept suggestion from suggest-tests that is already an acceptance line maps to a task and keeps its named kind; a line under `## Dismissed test suggestions` is not planned
- line 2469: Smoke after deploy, chaos and fuzzing for its own sake stay out; a property check for an algorithm stays
- line 2470: Prod verify rule: a prod check may only read (health, version, config, existence); a prod write is its own task marked `prod-write` with `owner:`, the user's yes and a Risks line naming its T#
- line 2471: `plan_check.py lint --root <spec-folder>` flags prod verify with a write, a prod-write task missing owner or Risks line, and ends with `Lint: N problems.`
- line 2472: Lint reads each `;` item and flags only a prod target that writes; `main.prod.bicepparam`, `PROD-like`, `unit`, `contract` and local compile items are never flagged; a manual prod task that drops or changes data needs `owner:` and a Risks line

#### C072: Record dependencies between tasks and pull requests (1 row)

- line 2496: An `(after: T9)` that names no task is Blocked, `after: T9 names no task (recorded)`

#### C074: Review a plan with an independent reviewer (8 rows)

- line 2562: Spec folder is the `@`-mentioned one, else the latest edited under `docs/specs/` (not `_template/`); several candidates ask which slug
- line 2566: Quick mode: the packet says so, only the packet's tasks are reviewed and at most 5 findings are given
- line 2567: Subagent follows the check rules in `crav1-plan-from-spec` `references/checks.md`, including Linter before Build
- line 2568: A stale research finding left out of Risks is a plan issue; stale research does not block the plan
- line 2569: A plan that never says whether the repo has a linter is incomplete; a plan that already says none is complete on that point and gets no `P#`
- line 2573: Review shape: See, Scope drift, Task quality, Trace, Files, Risks, then numbered issues
- line 2581: When `## Linter` says none, Build commands are not named; the user decides to add one or go on without; nothing is installed
- line 2583: The plan review packet caps each spec section to the lines around the match and stays under 64 KB, with a section index instead of the text when it would be larger

#### C075: Walk plan findings one at a time (17 rows)

- line 2596: Spec folder is the `@`-mentioned one, else the latest edited under `docs/specs/`; several candidates ask which slug; needs `spec.md`, `plan.md`, `tasks.md` or stops at `/crav1-plan-from-spec`
- line 2597: Reads the three files, plus `diagrams.md`, `adr/`, `export/openspec/`, `docs/system/security.md` and a spec Security section when present
- line 2599: Issue list `P1`, `P2`... one plan or task defect each; fresh read adds only what the reviewer missed, starting from what `order` printed
- line 2600: Typical plan shapes: oversized task, missing verify kind or checks or `(spec:)`, algorithm without corner cases, no regression check, no integration check, unmapped security check, invented speed goal, smoke or chaos or test code, invented behaviour, trace gaps, wrong files, missing Linter, kept-open question treated as decided
- line 2601: Acceptance with no task is compared by meaning first: a reworded line a task already covers is a `fix-trace`, not a new task
- line 2605: `plan_check.py order --root <spec-folder>` prints dependency waves, loops, `after:` naming no task, inferred-only waits, task lines with no verify kind or no `(spec: …)`
- line 2606: Each problem `order` prints is a candidate `P#`; only the agent decides whether it is a real issue
- line 2607: `Branch loop:` line is a `P#` with the `fix-loop` option and its recommended fix, applied on the batch yes like a `fix-trace`
- line 2609: `plan_check.py queue --items <file> --root <spec-folder>` prints the index (remaining `P#` titles, current marked, plan or spec) and the finding counts
- line 2610: `queue` flags `--went-on-without-linter` (chosen this turn) and `--uncommitted <n>` change the empty-queue ending
- line 2616: After a pick: patch only `plan.md` and `tasks.md`, never `spec.md`; recap Added, Removed, Still open; update `export/openspec/design.md` and `tasks.md` to match when tasks changed
- line 2623: Housekeeping rows (trace rows for cited constraints, missing marks, merged-state wording, merged-PR risks, stale Linter line, build-map refresh) are applied with no card; `batch` prints `Applying with no card (housekeeping): P7 …`
- line 2624: `plan_check.py lint` runs before the review findings are walked; each `Prod verify:` line becomes a finding that moves the check to DEV or TEST and keeps only a read-only prod check
- line 2625: Moving a prod write into its own task changes tasks, so it gets its own card; a lint line judged false is dropped silently
- line 2632: With uncommitted files that Run next first offers `Commit the <n> changed spec files:` above `/crav1-finalize-commit`
- line 2633: Empty queue with no linter and no go-on: `Nothing needed now.` and no Build command named; nothing is installed
- line 2637: For a plan fix that adds, removes or reorders tasks, each choice is tried on a copy of `tasks.md`; a choice that makes branches wait for each other is left out with one `Branch loop:` line, and the card keeps at least two options

#### C076: Fix plan issues from a fixed catalog of patches (3 rows)

- line 2652: `add-regression`: checks that would fail if behaviour that already works broke
- line 2655: `drop-scope`: removes the step or task that is not in the spec, or moves it to Out of scope
- line 2660: `park-risk`: removes a decision the plan took from a kept-open question out of tasks and lists it under Risks

#### C077: Walk a spec to ready-to-build, one step at a time (1 row)

- line 2683: Fetch the specs repo before any step; behind or diverged stops with Run next `git pull --no-rebase`

#### C078: Run review, tighten, resolve, extras, UI and plan inside the walk (10 rows)

- line 2699: Step 3: tighten-spec one issue at a time; an issue that only repeats an open question goes to step 4 as `Left for /crav1-resolve-open-questions: I3, I10.`
- line 2706: Extra: `/crav1-design-architecture` is named, not opened, when an architecture change is undecided
- line 2707: Extra: `/crav1-suggest-tests-for-code` when the spec names existing code and the acceptance lines name no checks
- line 2708: A finished extra is recorded as `- Extra: <name>` with the yes that ran it; earlier steps stay done
- line 2709: `cover --yes`: count a write made outside the walk as part of it, naming no extra
- line 2712: Step 5: plan-from-spec writes `plan.md`, `tasks.md`, and an `## Approval needed` item; the walk writes none of them
- line 2716: Step 6, spec behind the code: one add-to-spec card before the plan review, from a `code-drift` recheck
- line 2717: `review-packet`: scoped plan-reviewer input (changed tasks, their spec sections by line range, Risks) written outside the repo; `quick` for a small delta
- line 2719: Tighten-plan batch card with a findings table printed first; never the words `table above` without the table
- line 2721: Plan-from-spec housekeeping (Risks wording, Trace shas, header lines) applied with no card and one summary line

#### C079: Send a plan finding back to the spec and continue (2 rows)

- line 2735: `spec-finding` already fixed: re-reads `spec.md` and `Synced at:` lines and records `already-done` with no card
- line 2737: `spec-finding` same-or-new card for a close reword (`same recorded finding` or `this is new`); `--match-key`, `--new`, `--topic`

#### C081: End the spec walk with the ready check (19 rows)

- line 2794: Reopened steps found by the stamps block ready; 2.0 only names them under `compare-1x`
- line 2795: Ready check: `readiness --root <folder>` builds the rows from the spec folder; `--json <file>` takes a rows file
- line 2796: Ready check output modes: brief (default), `--full` JSON, `--text` reply only
- line 2797: `--write-map` writes `build-map.md` during the ready check
- line 2798: `--user` and `--branch`: whose claim counts as yours, and only on the branch being walked
- line 2802: A held task with a whole-slice question reads `Holds the whole slice.`
- line 2803: Print the script's `reply` word for word, with `Source:`, `Build map:` and the zoom lines, once, never the raw output
- line 2804: `question_aliases`: `Same question: "<text>" kept as "<matched>". Say this is new to split it.` and `--new-question <key>`
- line 2805: A reopened step blocks ready, except resolve-open-questions alone when something can start, and the ready check's own old record
- line 2806: Not-ready while tasks can start: Run next names the first real step (`T5 waits until the reopened /crav1-tighten-plan step finishes:`), `because`
- line 2807: `Not ready: T12 is blocked (<reason>). T3 and T4 can start once that is cleared.` line (`hard_hit`)
- line 2808: Jump-back offer only on rows with `can_jump_back`: jump back (Recommended), `nothing new`, or stop
- line 2809: Only waiting rows and not-ready: no jump back, `Waiting: <n> tasks wait on open questions (<who>).` and `/crav1-show-or-ask-open-questions <slug>`
- line 2810: `Resume the walk when the answers from person A and the project team arrive:` only when held questions exist; a repeated question reads `same question as T26`
- line 2814: `Continue the build walk on <branch>:` Run next when a branch run in `walk-progress.md` is unmerged and its log is not at `comment`, `wait-merge`, or `merge-pr`
- line 2815: Label `Commit the updated build map:` when the only uncommitted file is `build-map.md`; `Uncommitted:` line when `walk-progress.md` is not committed
- line 2817: `unlinked --root`: list kept-open questions with no `Blocks:` line; writes nothing
- line 2819: `pr-author --root --pr --name --branch` and `code-repo --root --pr --repo --branch` record answers in the PR's build-progress file
- line 2820: Shared ending and fetch wrappers `walk_ending.py` and `repo_sync.py` in this skill

#### C082: Check which tasks are ready to build and name the next step (23 rows)

- line 2832: Run with no word: the brief reply (header, counts row, `Result:`, ending, `Source:`, `Build map:`)
- line 2833: `full` word: long form with per-task lists and the Order line
- line 2834: `build-map` word: show only the short map summary (each wave, its Overlap lines)
- line 2836: Scope by a loose name: hyphen and space forms (`orders 1.0`), playbook basename, spec title, work-item name, or an ordered token subsequence (`cc 1.0`)
- line 2837: Several scope matches: list them and stop; no match: list the nearest slugs
- line 2838: No slug: check every folder under `docs/specs/` that has `tasks.md`, skipping `_template`
- line 2841: Run next: one block per ready branch (bold branch, plan-step sentence, open tasks in walk order, `Run the whole branch:`, `Run only T#, the first task:`, or `Run T#:` for one task, `---` between blocks)
- line 2843: Not-ready ending starts with the first real next step; question blocks the first task names `/crav1-resolve-open-questions <slug>`
- line 2844: Only Needs verify left: Run next `/crav1-verify-build-against-spec <slug>`; nothing left to build or verify: `nothing needed now.` with no Run next block
- line 2845: Held block: each held task on its own line under its branch, wave shown, question cut to its first sentence (about 100 characters)
- line 2846: `Waiting: <n> tasks wait on open questions (<who>)` and the open-questions entry `/crav1-show-or-ask-open-questions <slug>`
- line 2847: `**Catch up first**` block leads Run next: verify.md behind tasks.md, with `/crav1-verify-build-against-spec <slug>`
- line 2848: Orphan verify.md row (a T# not in `tasks.md`) and a specs repo ahead of origin (`Push the specs repo (<n> commits ahead):`, `git push`) join the Catch up first block
- line 2849: A built task whose verify failed: `T6 failed verify: <reason>.` with `Fix T6:` and `/crav1-fix-build-gaps <slug> T6`, reason cut to about 200 characters
- line 2850: A stale `Next:` line in `verify.md` is stale only for a ticked task whose row is not current; a fresh verify is never behind
- line 2851: Work item line: task states in Azure Boards are not read here; `/crav1-ado-sync` brings them back
- line 2852: Shared ending builder `walk_ending.py --json` (also `--verify`) used by the ready check and the walks
- line 2853: `run_ending.py guard`: check an ending against the Run next rules before printing
- line 2856: A waiting line names the task's own pull request, or its branch with `(no pull request yet)`, and never a pull request already recorded as merged
- line 2857: Held entries show the task id and a short title; the full text stays in `tasks.md`; plural verbs for several tasks
- line 2858: The ready check lists a branch only when it has a task that can start; your own built branch with an open pull request is a Waiting line with its number
- line 2859: Held lists only branches with nothing to run; a branch with a block in Run next shows its waiting tasks' reasons there, including an open question and who has it
- line 2860: When the plan review reopens, Run next names the full walk `/crav1-tighten-and-plan-ready-to-build <slug>`, never standalone `/crav1-tighten-plan`

#### C083: Decide each task's state and the ready result (1 row)

- line 2883: `task_state.py commit-check`: finalize-commit decision for a task recorded merged but not ticked

#### C084: Know which pull requests must merge, and in what order (9 rows)

- line 2906: Merge list: `Merge these PRs, in this order:` with owner and what each merge ticks; a PR whose branch has a task waiting on another PR reads `not ready to merge: T46 waits on T8 (PR 73)`
- line 2907: `Merge your PRs 71 and 73 first:` and `Ask the PR owners to merge, in this order:` Run next leads
- line 2909: A pull request closed without merging: `Waiting: PR <n> was closed without merging; its tasks are not done.`
- line 2913: Host not reached: reason and fix under Catch up first (`az login`, `az extension add --name azure-devops`), `host_unread`, `ask_first`
- line 2914: The walk and PR skills record a merged pull request and its owner as events; the ready check reads them and does no host lookup of its own
- line 2915: Opt-in live host lookup for the ready check (`gh`, `az`), only when chosen: the live result shows in that run and is flagged when it differs from the recorded events; nothing is written
- line 2916: A met wait (its pull request or branch already merged) does not hold the task, and the ready check offers on a yes card to clear the stale wait (`walk_progress.py clear-wait`)
- line 2917: An `(after: <branch>)` wait counts as merged without `--code-repo`; the repo is found on its own, and you are asked only when no repo has that branch
- line 2918: A walk record's pull request comes only from its own fields (a `PR:` line or a step result), never a task title; asking the walk about one task holds it on an open pull request exactly as the ready check does, and a disagreement names the record

#### C085: Draw the build map of branches and waves (3 rows)

- line 2937: Map row has five fields: Branch, Tasks (nested `T#` plus short name), Waits for, Question, Ready now
- line 2938: Tasks field takes the short name from the `task: T# <title>` line in `work-item.md`
- line 2941: `Overlap:` line under a wave for two branches sharing a `(spec: …)` requirement or a backtick path

#### C086: Pick a spec and the tasks to build, and set up the run (4 rows)

- line 2963: Choice word `new-branch` creates `feat/<slug>` from the into branch; without it a headless run on a base branch stops before code
- line 2964: A headless run with a missing choice stops and names `one-task`, `range`, `all-tasks`
- line 2965: A picked task blocked by a cycle or an `(after:)` naming no task: say why, ask build anyway or pick another
- line 2974: Range and `T1, T2, T5` queues: inclusive ids that exist, in dependency order; ticked skipped; unknown ids listed; empty queue stops

#### C087: Build each task in its own worker (14 rows)

- line 2991: Worker gate: stop on an unanswered parked risk question, a spec non-goal, or a playbook-only workspace
- line 2992: Worker restates the task in one sentence, writes the named tests first, changes only files this task needs
- line 2993: Worker runs the live-host refresh and the dependency preflight before verify; skipped tests are not a pass
- line 2994: Pass: tick `[x]` in `tasks.md` (and `export/openspec/tasks.md` when present); fail: leave `[ ]`, recap, no silent next task
- line 2996: Host-setup task: write the script, show commands, run `apply` only on the user's own yes, tick only when `check` prints `ok`
- line 2997: Worker never edits `spec.md`; a wrong spec stops with `/crav1-tighten-spec`
- line 2998: Loop-commit after each phase using the persisted style and no commit menu; clean tree skips; never pushes
- line 3001: `needs_ready`: ask the user to refresh the live host, then `ready` or `stop`
- line 3002: `needs_dependency`: show the `BLOCKER:` line, ask `start`, `skip`, or `stop`; headless uses the two-pass questions file
- line 3003: `permission_refused`: a recorded yes that the permission check refused is not a missing yes; `permission_block.py` prints the lines
- line 3005: Batch runs one worker at a time with a short board (queued, running, done, blocked)
- line 3007: After one task: `T#` done or blocked, files changed, verify command and result, one labelled Run next entry
- line 3008: After the batch: TL;DR of done, blocked, not started, and commits; one sentence that the slice is demoable when all selected are done
- line 3009: Ending names `/crav1-open-pr` with a reason, or the update-PR wording when a pull request is open; never runs it; the walk suppresses it

#### C089: Keep implementation code off base branches (14 rows)

- line 3056: On `spec/<anything>` stop with no workers and follow Build on a spec-only branch
- line 3057: Dirty tree (except `agent-tools/`) means no checkout; on a base offer to carry changes with `git switch -c`; never stash
- line 3058: On `spec/<slug>` stop with no worker and follow Build on a spec-only branch
- line 3060: A recommended branch that is a base branch is `blocked: branch X is a base branch`; another repo's name is blocked with `belongs to <repo>`
- line 3061: Build prompt: `Create feat/<slug> from <into> (Recommended)`, `Use an existing branch`, `Stop`; no Stay on a base; no `spec/` offer
- line 3062: On a non-base branch (`chore/x`, detached HEAD) the build prompt adds `Stay on <current>`
- line 3063: Implementation code is never written or committed on a base branch; spec and doc writes and the specs repo are exempt
- line 3064: Base set: `Merges into`, default, `main`, `master`, `develop`, `development`, `dev`, `integration`, `release/*`; work-branch prefixes include `hotfix/`
- line 3065: Existing `feat/<slug>` is offered as `Check out feat/<slug>`; `/crav1-fix-build-gaps` offers `fix/<slug>`; on `release/<x>` creates `fix/<slug>` and writes `(into release/<x>)`
- line 3066: `Use an existing branch` lists branches outside the base set, spec branches first; a typed base name is refused, a missing name is created from the into branch
- line 3067: A picked branch the spec does not list is written to the Match `Branch:` list with `(into <into>)`, uncommitted
- line 3068: Creating from a base: `git switch -c` carries uncommitted changes only when HEAD is the into branch, else needs a clean tree; never stashes or sends a dirty base tree to commit
- line 3069: Headless on a base branch stops with `Stopped: on base branch <b>`; the word `new-branch` answers with option 1
- line 3073: Specs and docs, and the specs repo, are exempt from the base-branch rule

#### C090: Pick the right branch for each task (16 rows)

- line 3085: Task branches inside a slug follow `build_map.py --recommend T#`; `(map:)` beats `(branch:)`; switch on a clean tree
- line 3086: Task-branch cases: merged or deleted not used, a base is `blocked`, a name that exists nowhere gets the task-branch card once, another repo is blocked
- line 3087: Branch question is its own card; a typed branch name is the answer; the permissions card comes after
- line 3089: Task branch is the first line of `build_map.py --recommend T#`; the task line beats the plan step; a different pick is written `(map: <picked>)`
- line 3090: Task branch only on origin is checked out with no card; a merged or deleted branch is not offered
- line 3091: A range or all run is consent to each task's recommended branch; switch only on a clean tree, a dirty tree stops before the switch
- line 3092: Branch offer through `build_map.py --recommend`; a merged or deleted branch is never offered
- line 3093: A task-line branch that exists only on origin, or heads an open pull request, is checked out with no card (`checkout:` line)
- line 3094: Task prompt: first option is the branch `build_map.py --recommend T#` prints, with a source description and a `because:` sentence
- line 3095: Recommended-name order: task line `(map:)`, then `(branch:)`, then a `feat/…` name in the sentence, then `committed later on`, then the plan step, then a new name
- line 3096: `from <base>` after a task-line branch names the base to create from
- line 3097: A merged or deleted branch is not offered; a remote-only branch or open-PR head is checked out with no card (`checkout: <name>`)
- line 3098: Branch checked in the code repo (repo prefix, Match `Branch:` repo, `Repo:` line, sibling checkout); another repo's branch is not built here
- line 3099: Missing sub-branch offered as `Create <name> from <spec branch> (Recommended)`; `(into …)` written after the yes
- line 3100: A pick other than the recommended name writes `(map: <picked>)` on the task in `tasks.md`, uncommitted
- line 3101: A range or all-tasks run switches to each task's recommended branch without asking when it exists; `new-branch` only leaves the base

#### C091: Walk one task or a whole branch, with choice words and resume (7 rows)

- line 3114: `/crav1-build-walk` with no branch lists each ready branch as its own Run next entry
- line 3120: Choice word `stop` writes nothing further and still offers the settle-and-push card
- line 3121: `next --task T#` decides `start` or `cannot-start` from the same answer the ready check uses
- line 3123: `next --root --branch` builds the walk state from files: phase, owner, pull request, task names, Uncommitted line
- line 3125: Task name in labels is the first outcome sentence, at most 120 characters, without `fix/x from develop` or parenthesised marks
- line 3126: Cannot-start card for a named task (held, claimed, or not in `tasks.md`): `check-ready` or `stop`
- line 3127: `walk_progress.py readiness --branch` gives what can start on that branch and a lead line about it alone

#### C092: Keep the specs repo and code branch caught up during a walk (8 rows)

- line 3140: Fetch the specs repo before reading; behind or diverged stops with `git pull --no-rebase` as Run next
- line 3141: Ahead, no upstream, offline, or no git repo: say it once and continue from the local copy
- line 3142: Code-branch check before the build: behind origin offers `fast-forward` or `stop`; diverged stops
- line 3143: Local base branch behind origin: card `Update local develop` fast-forwards locally, pushes nothing
- line 3146: Merge-base step: `yes` runs `git merge <base>`, never a rebase; a branch not behind records `nothing-to-do`
- line 3148: Files the walk did not write are listed and left uncommitted (`repo_sync.py settle --written`)
- line 3151: `/crav1-build-walk merge-base <branch>` shows the incoming commits; one yes merges the base in with a merge commit, runs the plan's `Checks:` line (`skip-checks` leaves it out), stops before the push when a check fails, pushes, records the step and offers to switch back
- line 3154: A walk branch behind its base merges the base in, never a rebase, before the walk opens its pull request, and checks again before the merge when the base moved

#### C093: Step the walk through commit, pull request, merge and tick (2 rows)

- line 3172: Phase `wait-verify`: a merged task with open verify checks is only a Waiting line naming the checks
- line 3175: A `nothing-to-do`, `skipped`, or `not needed` result moves the walk on like `done`

#### C095: Claim tasks so two people do not build the same one (12 rows)

- line 3228: A claim older than three days or `Claim max age: N days` warns and names `release-claim`, never cleared on its own
- line 3229: Claim clears when the branch is merged or ticked, on `stop` when done, or on `release-claim`; a mid-walk stop keeps it
- line 3230: `claims.py prune` clears finished claims with no card and prints `Cleared N finished claims`
- line 3232: Claims prune after a confirmed merge clears finished claims silently (`claims.py prune`)
- line 3233: A task listed in `claims.md` as `In progress:` is left unchanged (no renumber, reorder, rewrite, removal)
- line 3238: A claim older than three days or the file's `Claim max age:` gets a warning and is never cleared on its own
- line 3240: Claimed tasks in `claims.md` are left unchanged: no renumber, reorder, rewrite, or removal
- line 3242: A claim older than three days gets a warning and is never cleared on its own
- line 3243: At the start: `claims.py prune` clears claims whose tasks are ticked or whose branch merged and says one summary line
- line 3244: A claimed `In progress:` task line in `tasks.md` is left unchanged; `claims.py preserve --before --after --root --write [--approved <T#>]` keeps it and says once which were kept
- line 3247: A claim that is verified and only waits for its merge gets one short line instead of the over-3-days warning
- line 3248: A claim older than three days whose branch walk waits for its merge, or was stopped before merge with its pull request open, is not called stale; the ready check says it waits for that pull request

#### C096: Run every open task on a branch in one go (6 rows)

- line 3261: Stacking: a task needing unmerged code is cut from that branch (`Cut from:`) and an ordered merge list is shown
- line 3263: Whole-branch `start --yes` writes one claim line for every task, the `## Run` section, and the branch's `walk-progress.md` line, then commits and pushes
- line 3264: Before each task: fetch and merge origin in when behind, never rebase; a conflict is a stop
- line 3265: `guard` before each task stops when someone else claimed or changed one of the run's tasks
- line 3266: `after` decides fix, continue, or stop; a fair try is three attempts
- line 3270: Real stops of a branch run: tests or lint red after a fair try, out-of-scope change, rejected push, sync conflict

#### C097: Run a live task only after a recorded yes (2 rows)

- line 3290: An unapproved Approval needed item holds a Runs-live task; Run next is the draft request or the record command
- line 3291: An `Approved:` line clears the hold but never replaces the user's own live yes

#### C101: Reply after verify with the next step (4 rows)

- line 3399: Brief chat reply from `walk_ending.py --verify <state file>`: Result line, changed-since-last-verify lines, Run next, report path
- line 3401: `**Catch up first**` block for an uncommitted `verify.md` or a plan note, with commit and push entries
- line 3404: Next step, acceptance with no task: `Plan a task for A3:` with `/crav1-plan-from-spec <slug>`
- line 3405: Next step, acceptance that should not stay: `/crav1-tighten-spec <slug>`, never a hand edit

#### C103: Fix verify gaps one at a time with the smallest fix (6 rows)

- line 3454: `verify.md` missing and no live gap named: stop with Run next `Check the build against the spec:` and the verify command
- line 3466: Verify the fix in the same turn: live-host refresh, dependency preflight, rerun the same evidence, rerun repo tests
- line 3471: Short chat reply: one lead sentence with before and after, tests, files changed, remaining `F#` ids
- line 3472: Ending: `**Catch up first**` for an uncommitted or unpushed fix with `/crav1-finalize-commit` and `/crav1-open-pr pr<n>`
- line 3473: Ending: `Fix the next gap:` when the queue has an id, else `Check the fix against the spec:` with the verify command
- line 3474: Hard rules: spec frozen, one item per turn unless a shared cause is named, no success without rerunning the evidence, no fix-bug run

#### C104: Classify a real bug and name its lane (6 rows)

- line 3489: Not started automatically: spark, ideas, bundle, existing, specify, plan and verify do not run it, and other skills do not run it
- line 3491: Work counts as shipping when the user says it shipped, it is in production, or the failure is on the default branch after the change merged
- line 3507: Runs no other kit skill and does not open their files; a refusal because a skill is command-only is expected
- line 3508: Run next for a spec miss: reason `the bug is a spec miss` above `/crav1-tighten-spec`
- line 3511: Run next for a host setting: reason `the bug is a host setting` above `/crav1-host-setup`; not a real bug ends with `Run next: nothing needed now.`
- line 3517: Nominations as events and one shared root-cause page, used by fix-bug, fix-item, PR review and review findings that are bugs

#### C106: Commit and push safely, then name the next step (3 rows)

- line 3563: Commit staged files; an empty index asks whether to `git add` the intended set, never build output
- line 3564: Commit with Summary as subject and Description as body; add no trailer; compare `git log -1` with the draft; show hash and status
- line 3568: Base-branch card options: create `feat/<slug>` from into, use an existing branch, typed branch name, `stop`; `release/<x>` gives `fix/<slug>`

#### C109: Draft a pull request from the spec, tasks and verify report (4 rows)

- line 3637: Pre-draft checks: not a git repo, detached HEAD, dirty tree (points to `/crav1-finalize-commit`), no commits ahead, no local head, head is the base
- line 3638: Ambiguous base or head makes that turn the question only: no title, body or push menu
- line 3639: No remote or several: asks which, or drafts and stops with no push claim
- line 3645: Missing rollback on an infra, pipeline or PROD change is said in chat only, not in the body

#### C110: Push and open the pull request, or update the existing one (8 rows)

- line 3670: Azure DevOps 4,000-character guard: `pr_common.py fit` shortens task lines and adds `Task lines were shortened to fit.`
- line 3673: Existing PR for head and base: no second PR; shows PR number, author, URL and the commits added since the description
- line 3675: Someone else's up-to-date PR: stops after one host read and names `/crav1-pr-status pr<n>`
- line 3677: Add as comment: one opening line, link-first bullets at the new head, tool-neutral wording
- line 3678: Post card `Post this comment on PR <n>?` with `Post it (Recommended)`; typed changes redraft; a yes before a redraft does not count
- line 3679: Posts the description with `gh pr edit` or `az repos pr update`, the comment with `gh pr comment` or an Azure DevOps thread; never edits title, reviewers or state
- line 3680: One-thread reply card on an existing PR review comment: `Post your reply in thread <n> and set it to resolved?`
- line 3684: Hard rules: no commit, stash, checkout or new branch; no repo settings; no reviewers or auto-complete; not run from the build worker

#### C111: Read a pull request's threads and report where it stands (31 rows)

- line 3696: Runs when this turn names a PR; with none named and one open PR on the current branch, uses it and says so; else asks
- line 3697: PR reference words `pr<n>`, `pr <n>`, `#<n>`, `pr <repo> <n>`, URL; bare number resolved from kit records first
- line 3699: Mode picked from signed-in user vs PR author (GitHub login, Azure DevOps unique name, PAT fallback); guessed without asking when unreadable
- line 3700: Mode changes who is "you", what is listed first, what is drafted, which status changes are offered, and the readiness rule
- line 3701: `since-last` prints only what changed since your last run; with no Read line prints everything and says so
- line 3702: `since-last` lists new pushes, new or edited comments, new threads, changed statuses, Order and Ready changes; nothing new prints `Nothing new since your last run` and `Run next: nothing needed now.`
- line 3704: Reads every thread with every comment, pushes with their commits and changed files, and the signed-in user; skips system and bot threads
- line 3706: Six point statuses: `done <sha>`, `agreed`, `declined`, `open`, `waiting on <name>`, `needs <name>`
- line 3707: Last relevant reply decides the status unless a later push settles it; unclear text stays `open` with the words quoted
- line 3708: Never guess `done`: needs a commit after the request that changed the anchored lines; moved lines followed by text
- line 3709: Changed but not clearly as asked stays `agreed` with `changed in <sha>, check it`
- line 3712: Flags: `resolved, code unchanged`, `done, thread still active`, `outdated` anchor
- line 3713: Reads the PR description: format B task lines are the tasks carried; format A Merge order, Questions and Not in this PR sections still read
- line 3714: `Order` lines come from the ready check merge list and `build-progress/`, else `Order: not known from the kit's records.`
- line 3715: Open spec questions holding a task this PR carries become points tagged `asked; from spec <date>`
- line 3716: Spec and decision candidates tagged `to spec` or `to decision`; chosen by `pr_common.py candidates`
- line 3717: Candidates are only named: `/crav1-add-to-spec pr<n> candidates`, never run or asked
- line 3719: Output order: heading, Verdict line, waiting on you, other points by status, flags, candidates, follow-ups, order, drafted replies, run ending, Ready, record line; local files named as a code span with the repo first, never a link or absolute path
- line 3720: Verdict line with counts in a fixed order, points waiting on you first, and a ready or not-ready tail
- line 3721: `Ready: yes \| no \| merged` with the reasons (open points, agreed not done, resolved flag, unmerged earlier PR, draft, conflicts, failing check)
- line 3722: Drafted replies in first person, one per thread waiting on you, each with its thread link; messages to others are never sent
- line 3724: First Run next names `/crav1-review-pr fix` when threads wait on the author, from `fix_review.py suggest`
- line 3725: One closing prompt per run, asked before the ending; signed out asks the sign-in question; headless lists offers as text
- line 3726: Thread status cards: `Set thread <n> back to active?` and `Set thread <n> to fixed?`, one thread per yes
- line 3727: Reply and status in one card: `Post your reply in thread <n> and set it to fixed?` with Post and set fixed, Post only, Leave it
- line 3728: GitHub reply card resolves the thread (`gh_threads.py reply --resolve`)
- line 3730: Writes the PR record: Points, `Order`, your `Read` line, `Ready`, `State`; no yes needed; never deletes a Point
- line 3734: Hard rules: never posts, votes, approves or resolves without that thread's yes; no code edits; no rebase advice
- line 3736: Points marked `to spec` get **Add these N points to the spec?**; on yes the kit writes them and tags each Point `in spec <slug> <date>`
- line 3737: Pull request status replies show the exact text before a post
- line 3739: A reply drafted for other people drops task ids, verify rows, ticks, specs commits and other kit bookkeeping, and keeps what was checked, run results, what changed and links; the check runs before the card

#### C112: Pick and read a pull request to review (4 rows)

- line 3754: A URL or `<repo> <n>` must match this remote, a workspace folder, or a `repos.md` row, else stops
- line 3755: A bare number resolves from kit records first (`pr_common.py resolve`), `ask` lists candidates
- line 3756: With no record and no code checkout, a bare number checks the code repos in `repos.md` read-only
- line 3757: Unknown PR or host ends with Run next naming `/crav1-review-pr <pull request URL>`, never a CLI install hint

#### C113: Review a pull request against its spec, plan and verify report (8 rows)

- line 3792: First section: Spec, Plan, Verify, Body and Linter checks, one finding each (`F1`, lane, ship, fix or drop)
- line 3797: Seven fixed check lines on every run: spec and plan, tests, secrets, infra access per environment, environment parity, spec wording a bug touches, merge order
- line 3798: Merge-order check reads other open branches, the ready check merge block and `build-progress/`, else says the kit has none
- line 3800: A choice the description calls deliberate is not raised as a fault unless the repo contradicts it; "might like" items go to follow-ups
- line 3803: Paste-ready comment layout: opening line, Blockers, Bugs, Tests to add, Question(s), link-first bullets, one soft fix each; nothing to say gives Approve and one plain line
- line 3806: Merge-order point phrased as a question; behind or conflicting branches advise merging the base in, never rebase
- line 3809: Run next suggests `/crav1-review-pr fix` first when `fix_review.py suggest` says threads wait on the author
- line 3810: Never edits code, spec, plan, tasks or verify.md, never runs tests, never installs a linter, no checkout, commit, push or branch; never run from open-pr, merge-pr, spark, specify, plan or verify

#### C117: Merge a named pull request with a merge commit (10 rows)

- line 3907: Bare number resolved from kit records (`pr_common.py resolve`); a URL for another repo stops naming both
- line 3910: Host order: GitHub `gh`, then Azure DevOps `az`, then printed commands; never claims a merge without a returned merge commit hash
- line 3913: Draft PR: marks it ready first (`gh pr ready`, or `az repos pr update --draft false`), then re-reads checks before merging
- line 3914: GitHub gate: `mergeStateStatus` CLEAN, review decision, required checks passed; `UNSTABLE` is not a pass; read with `gh pr view` fields and `gh pr checks`
- line 3918: Behind or conflicting branch: one line says merge the base into the branch, push, then ask again; never a rebase
- line 3921: Pre-merge show block: title, source to target, strategy line, `Branch:` line
- line 3922: Names a deploy side effect only when `pipeline_trigger.py check` finds a trigger covering the base
- line 3926: A non-zero exit from `gh` after the merge is checked against PR state before calling it failed
- line 3931: Auth notes: no `az login`, no token; `AZURE_DEVOPS_EXT_PAT` route for keyring crash and `TF400813`
- line 3933: `pr_common.py checks` reads Azure DevOps text safely when it comes as cp1252

#### C122: Push tasks to Azure Boards as child items (3 rows)

- line 4039: Done state read from the `Completed` category and saved as `Azure Boards task done state (<project>)`; none found means only New is sent
- line 4041: Kit sets only New and the done state; never Active, Resolved or Reason; a ticked box is created as done
- line 4042: State update table uses `tasks.md` git history to offer `State: <current> to <done>` or `Reopen`; unexplained differences show both sides as a conflict and ask

#### C124: Read a cloud host's resources, list and show only (7 rows)

- line 4085: Runs only when the user names the host in the message; the host is never guessed
- line 4086: No host named: stops and asks with a card `Azure`, `Google Cloud`, `AWS`, `I will name the host`
- line 4087: An environment word alone is not a host; stops and asks for the host
- line 4089: The user never picks dev or test or names the subscription, account or project
- line 4090: A host with no reader stops; GitHub, CI, Azure DevOps and Azure Pipelines are refused and not treated as Azure
- line 4096: Missing CLI (`az`, `aws`, `gcloud`) stops before any list, names it and its install page; never installs
- line 4098: Both CLI and login missing names only the CLI

#### C125: Never read production data (8 rows)

- line 4114: Naming production, prod, or live stops the environment read
- line 4115: Production data is never read; pre-prod, shared-with-prod and prod-only resources are shape and connections only, after one yes
- line 4116: Naming production, prod or live stops the read and lists no resource, even beside a non-prod word
- line 4122: One yes or no card for pre-prod, shared and prod-only together: read for shape and connections only
- line 4123: A no lists those resources as not read; a declined prod-only resource stays in Skipped
- line 4124: Shape means names, types, setting keys, routes, timers, links and secret names; values shown only for resource ids or hostnames
- line 4125: Shared line is labelled `shared with prod` and shows both sources
- line 4126: Prod-only line says `Seen in <host> prod.`, `prod only` and `Shape and connections only.`

#### C126: Mark which environment each resource belongs to (5 rows)

- line 4140: Environment words and aliases (dev, test, stage, uat, pre-prod, prod, live); `#` lines ignored
- line 4142: Azure Boards task type and done-state lines appended once per project
- line 4145: `pre-prod` splits to the pair `pre` then `prod` and is pre-prod; `pre-production` and `prod-pre` are production
- line 4147: Across sources a resource is prod-only, shared with prod, pre-prod, taken or unmarked
- line 4148: Prod-only means only production marks and no non-prod twin; a similar name elsewhere is not a twin

#### C128: Confirm what the environment shows and hand it on (15 rows)

- line 4197: Sections shown in fixed order: Skipped, Seen, Links, System, Architecture, Match, Left out; every item listed
- line 4198: Skipped section lists every unread production resource with its mark; card `Keep every resource in this section skipped` or `Nothing was skipped`
- line 4199: Seen section cites resource id, name, group and sources with `Seen in <host> <environment>.`; card `These are seen in these environments`, `None of this section`
- line 4200: Links section shows only connections the environment shows (fields, triggers); card `The environment shows every connection in this section` or `No connection is shown`
- line 4201: Trigger definitions are shown without payload or secret; Azure kinds are Event Grid, function bindings, Data Factory, Logic App, Service Bus and Event Hub
- line 4202: AWS triggers are EventBridge rules, S3 notifications and Lambda event source mappings
- line 4203: Google Cloud triggers are Pub/Sub subscriptions, Scheduler jobs, Eventarc triggers and function event triggers
- line 4204: System, Architecture and Match sections each offer `Add every new line`, `Add none`, `I will edit this section`, with missing-folder, missing-file, no-slice and already-current variants
- line 4205: Left out section lists `docs/architecture/left-out.md` lines the environment now shows; card `Take every shown line off left-out.md`, `Take none off`
- line 4206: Every section's question is asked in one call, one question per section
- line 4207: `I will edit this section` waits for the edited section; struck lines stay out and added unread resources or links stay out
- line 4208: A fact already in its destination file is marked already written and not added again
- line 4214: Stop report lists host, reader, counts (seen, shape only, skipped, not read, connections, databases and storage opened) and files written
- line 4215: Declined prod-only counts in skipped and in not read; a production database left closed says not opened
- line 4216: Ending is `Run next: nothing needed now.` plus an Uncommitted line when a file changed; never commits or starts Specify, Plan or Build

#### C130: Show how far a branch has been promoted through environments (7 rows)

- line 4276: Promotion lines in `docs/environments/promotion.md`: repo, branch pattern or tag, environment, source
- line 4277: Promotion chain (dev, test, stage, pre-prod, prod, `(after X)`) and the `Promotion:` status line; branch reach, never "deployed to"
- line 4278: Release branches and tags in promotion; `not back on <base>` for a release fix
- line 4280: Status `Promotion:` line from `docs/environments/promotion.md`, branch reach only
- line 4283: `Promotion:` line per repo from `docs/environments/promotion.md`, with the optional pipeline-runs check
- line 4285: Promotion line from `docs/environments/promotion.md`
- line 4287: `Promotion:` line when `docs/environments/promotion.md` exists: branch reach per environment, unclear words, release fixes not back on base

#### C131: Change a repo host setting through a checked-in script (15 rows)

- line 4307: Not signed in: drafts anyway, says the read was skipped, and does not apply
- line 4308: Settings table mapping each host setting to its `az` command or GitHub equivalent (build validation, reviewers, branch policies, environment checks, variable groups)
- line 4309: Checked-in script at `infra/ado/<name>.sh` or `infra/github/<name>.sh`: bash, `set -euo pipefail`, variables at the top, no secret values
- line 4310: A what and why comment above every command; text is kit-neutral (no specs, tasks or kit commands)
- line 4312: `check` part only reads and prints `ok: <setting>` or `missing: <setting> (<what differs>)`; exits non-zero on any missing
- line 4315: Confirm card: `yes (Recommended)` or typed changes on the card; no `Edits` option; nothing runs before yes
- line 4319: A headless run never applies: drafts, shows, stops with `Host setup not applied. Run it after a yes.`
- line 4320: On yes: guard the branch (offer a work branch such as `chore/<name>` on a base branch), write the script, run `apply`, then `check`
- line 4321: Done only when `check` reads every line `ok` from the live host; any `missing` is not done and offers a redraft
- line 4322: A permission or sign-in failure stops, names the missing permission or sign-in, and never retries another way
- line 4324: Commits only the script (and its generated steps) on the work branch with a short message naming the setting; never pushes
- line 4325: When a spec covers the setting, suggests `/crav1-add-to-spec` and does not edit the spec; does not post on a PR thread
- line 4327: Output block: setting, scope and prior state; script path and manual steps; applied or not with each `check` line; commit or why none
- line 4328: Ending: Run next `/crav1-open-pr` with the reason that the script is on a work branch and not on a PR; names the thread when one asked; `Uncommitted:` if not committed
- line 4329: Plan route shares the same reference: a `(host setup)` task is written by plan, run after yes by build-tasks, counted verified only on a live `ok` by verify, and closes a PR point in pr-status as `done host`

#### C132: Answer kit questions from the local docs with a source (11 rows)

- line 4342: Kit update line `Kit update available: <installed> -> <latest>` once at the start, plus `/crav1-update-kit` in Run next
- line 4344: No input shows a usage guide with one example per mode, then the route names from `workflow.yaml`
- line 4345: Skill name: purpose, when to use, reads, writes, steps before and after, what to run next, walkthrough
- line 4346: A merged skill's name also lists its choice words and notes that a word skips the question
- line 4349: A name that matches no skill says so and lists the closest names; no guessing
- line 4350: Concept mode answers from the kit glossary and concept pages, names writer and reader skills, else says the kit doesn't say
- line 4351: `list` shows every skill by lane and group in `skills.md` order, one line each, six starters marked
- line 4358: Answers stay at five lines plus Source; an action request gets one line `Run /crav1-<skill> <words>` with the reason
- line 4360: Newer-version notice once per chat from tag names only (`git ls-remote --tags`); names `/crav1-update-kit`, runs nothing
- line 4363: No kit docs installed: answer only from the skill files, say `crav1-docs/` is missing, never guess an order
- line 4366: Help ends with Run next, never a `Next:` line, then `Waiting:` and `Uncommitted:` only when they apply

#### C133: Say where a slice is on its route and what runs next (7 rows)

- line 4380: Reads slice file state read-only (open questions, approvals, plan, ticks, verify failure, work item) to mark each step
- line 4383: When the route reaches building, adds the line that the ready check can run any time
- line 4384: Review threads waiting on the author make the first Run next `/crav1-review-pr fix`, via `fix_review.py suggest`
- line 4387: Status adds a one-line `/crav1-build-tasks <T#>` hint after Run next
- line 4390: Before `tasks.md` exists, status ends with one Run next entry for the route's step
- line 4391: Parked specs listed with date, reason and waiting-note count; retired specs and `Moved:` pointers skipped; names `un-park`
- line 4392: Notes saved for later (`later_for`) are counted as saved for later, never as waiting

#### C141: Explain a file, function or diff in plain words (5 rows)

- line 4616: A function name matching several places: list the matches and ask which
- line 4619: Reading: follow calls into workspace code; code outside the workspace is named, not described; unreadable parts say `not read: <what> (<why>)`
- line 4621: `what-and-why` branch: reasons only from code, specs, plan decisions, system notes, commits; each names its source; else `no stated reason found`
- line 4622: `teach-the-language` branch: idiom notes at the line, one-line comparison to a known language (asked once, skipped headless), topics to look up
- line 4623: Every answer has a small Mermaid flowchart built only from code that was read; an outside call is one labelled node

#### C142: List, look up and research glossary terms (8 rows)

- line 4641: New glossary term added without asking; an existing row is shown old against new and needs a yes; undefined term is `to be researched`
- line 4642: Glossary rows: new terms added freely; rewriting an existing row shows old and new and waits for a yes
- line 4644: The list ends with the glossary file as a code span, names `as-file`, and when rows need research names `research`
- line 4651: `<term>` that is `to be researched` runs the research for that one row
- line 4654: A kit word is answered from the kit glossary, labelled `Kit glossary`, and never added to the project glossary
- line 4656: Missing glossary: says `No glossary yet`; List and Research stop, Term goes on and creates the file from the template after a yes
- line 4673: Research ends with one summary: written from docs, waiting for a yes, routed, still `to be researched`
- line 4678: Ending: `Run next: nothing needed now.`, plus `Uncommitted:` when a row changed and is not committed

#### C149: Draft a reply to questions asked of you (1 row)

- line 4848: When the specs cannot answer a question asked of you, the run says what is missing and offers an ask draft

#### C150: Guide a manual task step by step with checks (2 rows)

- line 4867: Every guided step but the last states its expected result (for a query, which rows and values pass; for an action, what success looks like) and what a different result means; a step without them is refused and `kit-lint` flags one
- line 4868: A gate check comes before any setup or action, every command names who runs it (you, the kit or the host tool), a read-back check strips carriage returns, and a "no output" action is followed by a read-only verify step; the drafter and `kit-lint` refuse the rest

<!-- ledger gate: end -->
