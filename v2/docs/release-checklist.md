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

1,712 `not yet` rows in 134 capabilities, in ledger order. Each row names its line in `parity-ledger.md`, beside this checklist. Generated by `kit-lint.py . --write-gate-block`; kit lint fails when this list is stale.

#### C001: Keep specs as the source of truth (11 rows)

- line 415: Specs, not chat history, are the source of truth; change work under `docs/specs/<change-id>/`
- line 416: Layout always includes `docs/system/`; landscape, glossary and `Synced at` rules live in writing skills
- line 417: Kit output stays in English; only a requested draft and quoted names keep their language
- line 418: Shared conventions: `docs/sources/`, personal-data check, `Pending:`/`Asked:`/`Answered:` lines, stale marks, `Used by <slug>` on notes
- line 419: Do not scaffold an application unless asked; prefer editing the spec or plan when implementation drifts
- line 420: Short always-loaded rule (`crav1.mdc`, `.claude/CLAUDE.md`) holds the short form; the full text is `standing-rules.md`
- line 421: Instructions, skills and specs are kept apart; do not put a whole spec in always-on instructions
- line 422: Visible kit root `crav1/` (`sot/`, `views/`, `specs/`, `design/`) and machine state in `.crav1/`; the path guard and the folder lint follow the one shape
- line 423: Every event carries the user who made it (`for`) and host identity where relevant; the engine refuses an append with no user, and readers never act on another user's event
- line 424: Inside the kit the unit is a spec; outward documents say feature; the reminder "A feature is the capability the product gains, and a spec is the document that describes it." shows in the glossary, help, spec start, status page and next steps
- line 425: Text posted or exported outside the kit is plain language with no kit words and no kit bookkeeping; the user is told instead

#### C002: Offer the six starters and give next steps only from the workflow order (10 rows)

- line 439: Each starter runs only when the user names its subject (repos, host, a real bug)
- line 440: Call `/crav1-help` and quote its answer with its source before suggesting more than one next step
- line 442: While `/crav1-what-do-we-know-about-this` runs, do not start help
- line 443: One written source for the order of commands: `workflow.yaml`, with generated `workflow.md` and a CI drift check
- line 444: Route New slice: starter, optional branch, tighten, resolve, plan, review, tighten-plan, build, verify, commit, PR, merge
- line 445: Route New information on an existing slice: add, tighten, resolve, plan, build, verify, commit
- line 446: Routes Bug, Before a pull request, Outside pull request, Azure Boards sync, Repos vs specs
- line 447: Optional steps: the step before names both the optional step and the next required one; `loop_to`, `then`, `also_next`, `override`
- line 449: Build skills verify each task inside the worker, then go to open-pr; build-walk gives one Next while it runs
- line 450: Starter option that runs only when the user names repos; startup list stays six commands

#### C003: Ask few questions, on plain cards with one closing yes (20 rows)

- line 462: Never ask what the conversation, files or an earlier answer already settles; say so in one line
- line 463: Where a default is obvious, pick it and state it, for example `Using develop as the base`
- line 466: Batch the remaining questions into one prompt, not one per turn
- line 467: Confirm all writes once at the end with one yes that lists what will be written
- line 468: Prompt budget: most prompts per run, closing yes included, is `prompt_budget` in `skills.yaml`
- line 473: A recommended option is listed first and labelled `(Recommended)`
- line 477: Never an option that only tells the user to type elsewhere; no `Edits` option
- line 479: Typed changes use the card's free-text answer, with the hint on that option
- line 480: Batch card: findings table (Id, Issue, Options, Recommendation) before the card, `On yes:` line, `batch_offer.py`
- line 481: Card question is short and plain: no brackets, no kit terms
- line 483: Fewer cards: answers you would give together are one card; never re-ask a yes on record
- line 484: One question per card; no option that corrects itself mid-sentence
- line 485: Walk card rules: plain labels, `suggest` only for wording findings, `On yes:` only when it adds a fact
- line 486: `kit-lint.py` checks `Card:` blocks: brackets, options, Recommended first, two questions
- line 487: Card options name the destination, such as **Yes, write to tasks.md**
- line 488: A confirm card, the closing yes included, always has a second option such as **Change something** or **Not now**; `kit-lint` fails a card with one option and a write or post card that does not say where it lands
- line 489: Cards say outcomes: what each answer does and where it lands, never a script word; a card leads with keeping a promise a posted reply made; `kit-lint` checks those cards
- line 490: A card that asks what you saw has no recommended option; `kit-lint` fails a "What did" card with one
- line 491: When the questions tool is not available, every card a script prints opens with `Questions tool not available: reply yes, or type changes.`
- line 492: Command words are two words joined by a hyphen; one words table drives every card, `list-skills`, `name-table` and `Run next:` strings

#### C004: End every run with one Next or Run next block (24 rows)

- line 504: A run ends with one `Next:` line
- line 505: Ready checks and the build walk end with the `Run next:` block first and no `Next:` line
- line 506: A skill names the next step and does not run it unless it already runs it
- line 512: Ready branch block: bold branch, description line, open tasks, whole-branch and first-task commands, `---` between blocks
- line 513: Branch description line rules: up to three clean plan sentences, else trimmed note, else heading, else task names
- line 514: `Catch up first` block: verify behind tasks, orphan verify rows, specs repo ahead of origin
- line 515: Not-ready ending starts with `Run next:` naming the first real step; `Fix T#:` for a failed verify
- line 516: Held, Branch runs, Built on, Left and Waiting lines follow Run next in a fixed order
- line 517: Standalone ready check prints a brief reply; the word `full` adds the per-task lists
- line 518: Verify reply shape: result counts, changed since last verify, Run next, Waiting, report path
- line 519: `Waiting:` line names the step and who or what it waits on; a refused permission check is not a missing yes
- line 520: Waiting on someone, then check again: label naming who above the command
- line 521: Trailing `Uncommitted:` line when the run changed files that are not committed
- line 522: Which step stays Next: Conflict line, new information, starter `Left:` line, paused walk, unfinished build-progress, base branch push
- line 523: Four pull-request skills never print a `Next:` line
- line 524: `--vendor codex` prints `$crav1-` in place of `/crav1-`
- line 525: Ready-check reply names the build map and a `Zoom the map in your browser` label with `open-map`
- line 526: Endings describe a commit by what it did, with the short hash in parentheses at the end
- line 527: Every write or post line says what changes, where it lands and who sees it; chat-only text says `Shown here only, nothing is written`; a local commit says `not pushed`
- line 528: The commit, verify, ready-check, build-walk and update-kit endings end with one `Written:` line listing every place the run wrote
- line 529: Endings, cards and Waiting lines name a build pipeline by its name first, numbers in parentheses; with only a number the kit reads the name from Azure DevOps, read-only
- line 530: One numbered Run next in the order to run it, each step with a one-line reason: blocking step first, then a step that frees held tasks, the work, plan housekeeping, commit and push; "Catch up first" marks only a blocking step
- line 531: A table in chat never has HTML line breaks in a cell; parts are joined with `; ` and a long row moves to a list; `kit-lint` fails one in the kit's text and printed endings
- line 532: An ending never prints the same `Waiting:` line twice, in the ready checks and the build walk

#### C005: Run kit scripts the same way on every host (15 rows)

- line 544: Kit files are changed with the host edit tool; never an inline `python -`, `node -e` or heredoc script
- line 546: Name a local file as a code span, repo first when several repos; never a link, `file://` or absolute path
- line 547: Interpreter: `python` on Windows, `python3` elsewhere, then `py -3`; the Store alias message means not found
- line 548: Set `PYTHONUTF8=1` and `-X utf8`; use the same interpreter for every script in a run
- line 550: Silent Python finder snippet for bash and PowerShell
- line 551: Do not use `/tmp` as a portable path; use the host temp directory
- line 552: Named script forms: `resolve_spec.py --root`, `build_map.py --recommend`, `open_build_map.py [--export]`, `walk_progress.py readiness --write-map`
- line 553: `build_map.py` needs a spec folder; a file path prints `A spec folder is required`; first line is the branch
- line 554: Open another kit skill by reading its sibling `SKILL.md` file, never by starting a slash command
- line 555: A command-only refusal is never a reason to stop; follow the file instead
- line 556: A `Command:` line inside an opened skill is not started again; the opened skill prints no Run next of its own
- line 557: `--get <field>` prints one field, so no pipe is needed: `build_walk.py next`, `repo_sync.py status`, `verify_rows.py set`, `walk_progress.py readiness`, then `branch_run.py`, `repo_sync.py` and `pr_common.py`
- line 558: A script that only needs your yes exits 0 and says so in its JSON
- line 559: Set `MSYS_NO_PATHCONV=1` for a `rev:path` argument on Git Bash
- line 560: Long script output is capped and says how to see more; `kit-lint` flags a reference over 6 KB and a skill whose first reads are over 15 KB, and files already over may not grow

#### C006: Catch up by merging with nothing lost, never rebase or squash (1 row)

- line 591: Automatic catch-up (merge, never rebase or squash) before every push, stopping only on real conflicts

#### C007: Find and read a pull request the same way in every PR skill (10 rows)

- line 603: The four pull-request skills share one read-only script and none runs another
- line 604: Which pull request: number forms and three URL shapes; `parse` stops on a repo mismatch; a branch name is not a PR
- line 605: A bare number resolves from kit records first (`resolve`); several candidates are asked, never picked
- line 606: Host order: `gh`, then `az`, then the no-host step; never ask for a sign-in the resolved host does not need
- line 607: Who opened a PR and whether it merged, read with a short timeout and a stated reason on failure
- line 608: `find` lists open pull requests for a head branch; more than one is asked, never newest
- line 610: PR skills only read `claims.md`; they never write, clear or commit it
- line 611: `branch-check` deletes the source branch after merge unless another open PR uses it as base
- line 612: Never start a browser or device-code sign-in; never print or store a token; secrets and personal data redacted
- line 613: Every host lookup stops at its timeout (10 seconds for Azure CLI, 8 for GitHub CLI); after one lookup gets no answer the run uses the recorded state and says `Host not reached, used the recorded state.`

#### C008: Explain the method, layout and first steps in the kit docs (20 rows)

- line 625: Skills list by lane and group, six starters marked, with subagents, generated from `skills.yaml`
- line 626: `index.yaml`: one entry per skill with lane, starter flag, page and purpose; help reads it first
- line 627: Guild routing: lanes, skills and subagents per lane, with a choice-words list for bots
- line 628: Readiness marks `Reviewed:`, `(after: T#)`, `(after: PR n)`, `(step:)`, `(map:)`, claims, release gates
- line 629: All marks table generated from `marks.yaml`: parked, moved, UI, walk, build, claim and note marks
- line 630: Spec sections the kit reads: Acceptance criteria, Open questions, Match, In the code, Trace, Linter
- line 631: `.crav1/` files: `kit.json` vendors, `flags.local.json`, `glossary-list.md`, `.gitignore`
- line 632: The method: four phases (specify, plan, tasks, implement), working loop A to E, human gates between phases
- line 633: A shipping or outside bug is `/crav1-fix-bug`, not a spec loop
- line 634: Six starting points with first prompts: spark, ideas, bundle, existing repos, later dump, code change
- line 635: Setup steps: short instructions, spec layout in git, skills, verification, template families, day-to-day
- line 637: Minimal `plan.md` and `tasks.md` templates with `## Linter`, `## Trace`, `(verify:)` and `(spec:)`
- line 638: Best practices: small testable tasks, context hygiene, verify against the spec, repair the spec on drift
- line 639: Kit glossary: abbreviations table (SDD, ADR, ADO, PR, EARS, BDD) and kit words
- line 640: First 15 minutes: pick an install path, open the repo, type `/crav1`, spark, tighten, plan, one task
- line 641: Walkthrough from one sentence: greenfield and brownfield first prompts, branch prompt `feat/<slug>` or `spec/<slug>`
- line 642: Walkthrough from one sentence: why the old first prompt is wrong, and the turn-by-turn table
- line 643: Docs index: where next, by type, by reader, and the renamed-skills table
- line 644: Bundled `crav1-docs/` is a compact edition; nine rule files copied byte for byte; each page ends with a `human:` link
- line 645: Bundled `CHANGELOG.md` keeps the newest 15 releases and ends with a line to the full file

#### C009: Turn one sentence into a small slice with questions (13 rows)

- line 657: Greenfield mode: no application to change, or the user said greenfield; thin landscape is seeded after the answers
- line 658: Brownfield mode: a real codebase is in context; the spark is a feature, v0 is this feature, not a rewrite
- line 659: Mode when an existing `docs/specs/<old>/spec.md` is `@`-mentioned: still a spark, new slug unless the user says `extend`
- line 660: Later feature on an existing `docs/system/`: new slug, constraints from the landscape then the app
- line 661: A dump, many files, or several features or repos stops and points to `/crav1-bundle-to-specs`
- line 662: A pile of ideas plus hunches for one feature points to `/crav1-ideas-to-spec`
- line 663: Named repos with no feature sentence, where the job is the architecture the code shows, points to `/crav1-existing-to-specs`
- line 664: First response restates the spark in one sentence, names the mode, and says what this turn will write to `docs/system/`
- line 665: Proposes the smallest useful slice (what ships now versus later)
- line 667: Greenfield picks no stack the user did not name; brownfield proposes no new stack or host
- line 668: Lists numbered assumptions A1, A2 to use if a question is skipped; brownfield assumes the existing architecture is preserved
- line 670: Questions, assumptions and branch prompt are one prompt answered in one reply; the branch prompt is asked alone only when the reply skipped it
- line 672: Branch first when the repo has commits, through `/crav1-create-feature-branch`

#### C010: Write the first spec and seed system notes for a spark (21 rows)

- line 684: Seeds `docs/system/landscape.md`: short paragraph, v0 versus later, bulk A#, only constraints the repo or spark shows, one line per stated connection, empty feature index
- line 685: Seeds `docs/system/repos.md`: the repo in front of you, status `exists` or `proposed`, one boundaries line if shown, an empty `## Synced at` section
- line 686: Seeds `docs/system/diagrams.md`: one system-context diagram of what is actually there, no invented services
- line 687: Seeds `docs/system/adr/` only when a cross-cutting choice already had real alternatives
- line 688: Seeds or fills `glossary.md` from the repo, the spark and answers; meaning the source never states is `to be researched`; ordinary English and bare code identifiers are skipped
- line 689: Existing `glossary.md`: only new words are appended, in sorted place; existing rows and filled meanings are never edited
- line 690: Existing `docs/system/` is not rewritten, except the index row, a repo and ADR row for a new repo, glossary rows, and the picture update
- line 692: Fill rule: goals are outcomes; non-goals matter as much, and brownfield lists "do not replace existing auth" style non-goals
- line 693: Fill rule: journeys include one happy, one failure, one empty or first-run path of this feature
- line 694: Fill rule: each acceptance item is a yes/no checkbox testable by a stranger; unit, system or browser named only when obvious; no test list
- line 695: Fill rule: open questions stay open; remaining assumptions go in a short `## Assumptions` section
- line 696: Brownfield does not respec the product or invent an architecture; only constraints that affect the slice are noted
- line 698: Picture update: adds what this pass added to the short description, the diagram and how the parts connect; never rewrites existing lines; no second turn
- line 699: Slice `Synced at: <repo> <branch>@<short sha>, <date>` line on `spec.md` when only that slice's code was read; `repos.md` Synced at lines stay untouched
- line 700: Closing output: spec path and `docs/system/` paths written, mode, 3 to 5 decisions still worth arguing as a list, not a question
- line 702: On a `spec/<slug>` branch the output says no implement there and does not list the later pull request
- line 703: Last line counts gaps (acceptance not testable) and open questions: `Left: 2 gaps to tighten, 3 open questions. Next: /crav1-tighten-spec <slug>`
- line 704: Last line when nothing is left: `Nothing left to tighten. Next: /crav1-plan-from-spec <slug>`
- line 705: Uncommitted line is added when a file changed; the next step is not run
- line 706: After a new spec folder on Azure Repos only, offers once to write `work-item.md`; no question on GitHub or other hosts
- line 707: Refuses application code and `plan.md` unless asked; does not invent a company, market or user unless marked an assumption

#### C011: Turn a pile of ideas into a v0 with assumptions (10 rows)

- line 719: Whole message and every `@` file is the bundle; the user is never asked to label `Format:`, `Bundle:` or bullets; headings are honored when present
- line 720: Two or more v0 feature slices or two or more repos writes nothing and sends the user to `/crav1-bundle-to-specs` with the same `@` refs
- line 721: Named repos and no idea pile, where the job is the architecture the code shows, goes to `/crav1-existing-to-specs`
- line 722: Capture restates intent (who, job, outcome, UX), hunches (stack, shape, constraints) and undecided items, quoting the user's phrases
- line 723: Clusters ideas and marks duplicates and contradictions (two claims that cannot both be v0)
- line 725: Asks at most 5 product questions when journeys, non-goals or done are mushy; a clear v0 skips them
- line 727: First response writes no files and does not start the architecture interview until the user answers or says "use assumptions and continue"
- line 728: Architecture interview: at most 7 technical questions (boundary, data, control flow, auth, failure, stated constraints, what must not change) as options
- line 729: Offers 2 to 3 architecture options at one abstraction level, each with a shape, one good and one bad; picks no winner unless the user did
- line 730: Lists which hunches would become ADRs and which stay implementation details outside requirements; stops again

#### C012: Write the first spec, system notes, diagrams and ADRs for an idea pile (21 rows)

- line 742: Branch first when the repo has commits, through `/crav1-create-feature-branch`; no spec or system files until the branch choice is done or skipped
- line 743: Seeds a thin `docs/system/` when missing: `landscape.md`, `repos.md`, `diagrams.md`, `glossary.md`, and an ADR only for a cross-cutting choice with alternatives
- line 744: Glossary rows only for words the source already uses; unstated meaning is `to be researched`; existing glossary gets only new rows in sorted place
- line 745: A needed new repo gets a landscape ADR and a `repos.md` row before the spec; nothing else in an existing landscape is rewritten
- line 746: When the run read a whole repo, sets that repo's `Synced at` line in `repos.md` (`- <repo> <branch>@<short sha>, <date>`), replacing only that line, adding the section if missing
- line 747: When the run read only one slice, writes or updates `Synced at: <repo> <branch>@<short sha>, <date>` on that slice's `spec.md`; unread repos get no stamp
- line 748: `spec.md` from the template plus `## Constraints` (accepted ones only), `## Assumptions` and `## Trace` (idea cluster to section)
- line 749: Acceptance stays a yes/no checkbox; unit, system or browser named only when obvious from the source; no test list
- line 750: `diagrams.md` with at least a context diagram and a v0 happy-path sequence; state or data model only when needed
- line 751: Diagram type choice: mermaid for graph, sequence, state, entity and deploy views; ASCII for trees, field tables, CLI layouts and a linear pipeline
- line 752: Never the same view as both mermaid and ASCII; class diagrams, every microservice and CI/CD are skipped
- line 753: A diagram that encodes a decision needs an ADR or a `proposed` caption
- line 754: ADRs only for choices with real alternatives; hunches with no alternative become constraints; default status `proposed`
- line 755: Exports are projections; if they conflict with `spec.md`, the spec wins and the export is fixed
- line 756: Optional short `notes.md` in the spec folder so the raw pile is not lost
- line 757: One feature-index row on `docs/system/landscape.md` for a new spec folder; no second row for an existing slug
- line 758: Picture update: adds new facts to the short description, diagram and connections; existing lines and glossary rows are not rewritten
- line 759: Closing output: paths written, ADRs captured versus still open, 3 to 5 remaining arguments; no pull request listed on a `spec/<slug>` branch
- line 760: Last line `Left: N gaps to tighten, M open questions. Next: /crav1-tighten-spec <slug>`, or `Nothing left to tighten. Next: /crav1-plan-from-spec <slug>`; Uncommitted line when a file changed
- line 761: Azure Repos only: one optional offer to write `work-item.md` for a new spec folder
- line 762: Refuses application code, and `plan.md` unless asked

#### C013: Map a pile of notes and repos into features and repos (9 rows)

- line 774: Intake is everything after the command and every `@`; the user is not asked to label intent versus context
- line 775: Intent versus context: notes, briefs, screenshots, diagrams, PDFs, chat are intent; existing code and other repos are context, not a second product spec
- line 776: An `@` codebase with no other word defaults to "new system, this code is context"; `extract-as-is` is an explicit override that still partitions into slices
- line 777: Named repos and no intake files, where the job is one architecture spec, goes to `/crav1-existing-to-specs`
- line 778: A one-liner with no files goes to `/crav1-spark-to-spec`; one pile for one feature and one repo is fine for `/crav1-ideas-to-spec` but may continue here
- line 781: Map proposes the repo map (1 to N): purpose, create versus exists, what must not cross a boundary; status `proposed` until a URL exists
- line 784: Map stops with no files; confirming the map confirms the bulk assumptions unless edited
- line 785: Mushy interview: parent only, only mushy slugs, at most 5 questions per slug, landscape questions never re-asked
- line 786: "Use assumptions" makes a mushy slug ready; leftovers become Open questions in its spec

#### C014: Write the system notes for a bundle (12 rows)

- line 798: Branch first when the repo has commits; intake uses one branch for the whole dump (landscape kebab or `system`)
- line 799: Writes `docs/system/landscape.md` with v0 versus later, bulk A#, connections, and a feature index filled after the workers return
- line 800: Writes `repos.md` for 1 to N repos with an empty `## Synced at` section and the `Work items go to` column left empty
- line 801: Writes `docs/system/diagrams.md` with a system-context flowchart across repos; slice sequences stay in the slice; ASCII for trees; no duplicate views
- line 802: Writes cross-cutting ADRs only; hunches with no alternative become constraints on `landscape.md`; status `proposed` until accepted
- line 803: Writes or fills `glossary.md` in the same pass; unstated meaning is `to be researched`; existing glossary gets only new sorted rows
- line 804: Existing `docs/system/` is not rewritten except Synced at lines of repos read whole, glossary rows, the index and the picture
- line 805: Whole repo read: sets that repo's `Synced at` line in `repos.md`, touching only repos read; notes alone are not a repo read
- line 806: Slice-only read: workers get repo, branch, sha and date and write the slice `Synced at:` line on `spec.md`; workers never invent one
- line 807: No `tasks.md`, no `git init`, no remotes and no code unless the user explicitly asked to create repos
- line 808: Index step: after workers return, fills the landscape feature index (slug, spec path, repos); slice specs are not rewritten
- line 809: Picture update after the index; workers never touch it; existing lines and glossary rows stay

#### C015: Write one spec per feature in parallel workers (11 rows)

- line 823: Worker input is exactly: slug and cluster, `docs/system/` paths, refs, bulk A#, mushy answers, formats, repos, optional Synced at, optional source folders, template paths
- line 824: Worker writes `spec.md` (with `## Repos`, `## Constraints`, `## Assumptions`, `## Trace`), slice `diagrams.md`, slice ADRs, `export/`, optional `notes.md`
- line 825: Worker copies applicable bulk A# and adds slice-local A# only when intake forces a guess; ungrounded requirements become Open questions
- line 826: Worker must not interview, edit another slug, rewrite `docs/system/`, write code, `plan.md`, `tasks.md`, `work-item.md`, `docs/sources/`, or commit
- line 828: One feature and one repo after Map: the parent writes that slug itself and still writes a thin `docs/system/`
- line 829: Closing output: paths written, ready versus interviewed slugs, landscape versus slice ADRs and open ones, 3 to 5 remaining arguments
- line 830: Last line counted per slug and summed: `Left: N gaps to tighten, M open questions across K specs. Next: /crav1-tighten-spec <first slug>`, or `Nothing left to tighten. Next: /crav1-plan-from-spec <slug>`
- line 831: Does not commit; the Uncommitted line is the reminder; the next step is not run
- line 832: Azure Repos only: one question listing every new spec folder without `work-item.md`; slice workers do not ask
- line 833: Later features are told to use `/crav1-spark-to-spec` or `/crav1-ideas-to-spec` with `@docs/system/` and a new slug; a new repo means landscape ADR, `repos.md` row, spec, index row
- line 834: Refuses application code and `plan.md` unless asked; does not specify in its own voice for more than one slug

#### C016: Start specs from existing repos (8 rows)

- line 846: Opening question 1: `repos-only` or `repos-and-bundle`
- line 847: Opening question 2: `one-spec` or `spec-per-feature`
- line 848: Skip an opening question the message already answers (no files = repos only, a dump = bundle)
- line 849: Route table: four answer pairs pick repos-only or repos-and-bundle branch; bundle with one spec is context only
- line 850: Choice words taken as given for a person, bot, or headless run
- line 851: Headless run with a missing choice stops and lists the valid words
- line 853: Named repo means a checkout, a path, or "this repo"; a bare URL is refused, no clone
- line 854: `recheck` / `repos-vs-specs` skips the opening questions and loads only the recheck branch

#### C017: Write an architecture spec from repos (30 rows)

- line 866: Name the pass before reading: first write, missing architecture spec, or later re-read
- line 867: A real note vs the untouched template (template sentence, sample diagram) decides what "already there" means
- line 868: Several named repos: ask where the files go (one option per repo, or a new clean repo) before the read
- line 869: `A new clean repo`: `git init`, no remote, named from the code or `architecture`, created only when about to write
- line 870: Confirm the read in four kinds of section (each repo, inferred, links, left out), all in one questions call; nothing written between answers
- line 871: Named-repo section: confirmed facts with a path each; card `Write every fact`, `Write none`, `I will edit this section`
- line 872: Inferred section: guesses stay out until accepted; card `Accept none`, `Accept every guess`, edit
- line 873: Links section: only code that reaches another named repo; one repo says "Only one repo was named."; none found says so; no option accepts a guessed link
- line 874: Left-out section card: keep every line, accept every line, dismiss every line, or edit
- line 875: `I will edit this section`: wait for the edit, take it as the answer; struck facts and unproven additions stay out; per-line accept, keep, or dismiss marks
- line 876: Every item stays listed in its section; already-written facts and links are marked as already written
- line 877: Each re-read checks every `left-out.md` line against the code; a shown fact or link graduates and leaves the file
- line 878: Branch step in the destination repo through create-feature-branch: `feat/architecture`, `spec/architecture`, stay; typed name accepted
- line 879: Skip writing when every confirmed fact is already a line: say the files are current
- line 880: Write `docs/architecture/spec.md` (locked path, outside `docs/system` and `docs/specs`) from the skill's spec template
- line 881: Spec fill: Confirmed with paths, Accepted from a guess labelled, How the repos connect lines, Open questions; no Left out heading
- line 882: Write `docs/architecture/left-out.md`: Left out, Dismissed, and removal rules; every line says the code does not show it
- line 883: First write also fills `landscape.md` (paragraph, connection lines, v0, bulk assumptions, constraints, one feature-index row `architecture`)
- line 884: First write fills `repos.md` rows (status, URL, boundaries only when shown) and adds an empty `Work items go to` column
- line 885: First write draws one context diagram: nodes are the named repos, an edge only when the code shows it
- line 886: `glossary.md` from code terms only; `to be researched` when the code gives no meaning; written even with no rows
- line 887: ADR only where the code shows a real choice with real alternatives
- line 888: Missing-architecture-spec pass: write spec and left-out file; leave existing system notes untouched except a `Synced at` line
- line 889: Later re-read adds only new lines to the spec and each system note; never rewrites, reorders, or deletes an existing line
- line 890: Re-read per-file rules: short description sentence, connection bullets, diagram nodes and edges, repo rows, glossary rows in sorted place, ADR, index row
- line 891: Re-read moves parts of a `Decided, not built yet` block up to Confirmed when the code now shows them; never reads `docs/architecture/designs/`
- line 892: `Synced at` line per repo and branch in `repos.md`: `- repo branch@sha7, date`, replaced in place, sorted, only for repos read
- line 893: Handoff from read-environment: add new architecture lines marked `Seen in <host> <environment>.`, keep `shared with prod` or `prod only` labels, write nothing when the spec is missing
- line 894: Handoff from read-environment: a left-out line the environment now shows comes off `left-out.md`
- line 895: Repos-only report: pass name, paths written, counts (confirmed, accepted, left out, dismissed), link found or not, `Run next: nothing needed now.`, Uncommitted line

#### C018: Match a dump against existing code, one spec per slice (16 rows)

- line 907: Where specs go (bundle route): options per `@`-mentioned repo plus `A new clean repo`; no typed path; no files; bundle-only repos not offered
- line 908: Bundle route created clean repo named from the dump or `system`, only after the map is confirmed
- line 909: Refuse a greenfield input: one line goes to spark, a pile of ideas to ideas or bundle; do not match a brief to empty code
- line 910: Map: per slice a slug, title, repo, first match `done` / `partial` / `not in the code`, evidence paths, code facts vs dump-only facts
- line 911: Map lists code no slice covers on the side (repo, path, one line)
- line 912: Facts treated as accepted go on the map; a fact left off stays inferred
- line 913: Map confirm: findings table then one card, `yes (Recommended)` or typed changes; no `Edits` option; a map edit is the confirmation
- line 914: One branch for the whole dump through create-feature-branch (`feat/<landscape>` or `system`, `spec/…`, stay)
- line 915: Seed `docs/system/` (landscape, repos, diagrams, glossary, ADR only for a real choice) from repos and the confirmed match, no intake interview
- line 916: `## Code with no slice` section in the landscape from the map's uncovered code
- line 917: Existing `docs/system/`: fill gaps only (unlisted repo rows, new ADR, missing diagram, glossary rows in sorted place); never set an existing `Synced at`
- line 919: Done and partial slice spec: Status, What the dump says, In the code (partial names what is missing), three-way Trace, open questions left open
- line 920: `not in the code` slice stays thin: status, dump text, one sentence, empty Trace, open questions
- line 922: One feature-index row per slice on the landscape with the match status in Notes; no duplicate row for a slug
- line 923: Picture update after the index (short description, diagram, connections) without a second turn
- line 924: Bundle-route report: paths written, done / partial / not in the code counts, where the uncovered-code note is, Run next `/crav1-tighten-spec <first slug>`

#### C019: Recheck repos against specs (13 rows)

- line 936: Recheck repos: the named ones, else every row of `docs/system/repos.md`; none: stop (headless message)
- line 937: Recheck optional path scope narrows units and stale-claim checks
- line 939: Recheck reads each repo from its sibling checkout `../<repo>`; asks or stops on a missing path; never fetches, pulls, or writes there
- line 940: Recheck reads every spec's `## In the code`, Match status, `Repo:` line, and the architecture spec as coverage
- line 941: Recheck with no spec folders stops and points at `repos-and-bundle`
- line 942: Large repo (over 200 units, no scope): card with pick a path, changed since last read, whole repo anyway
- line 943: What counts as a unit (route, job, module, UI folder, CLI command, flag, migration set) and what is skipped (tests, generated, vendor, build, docs)
- line 945: Stale claims: a cited path that is gone; a done or partial slice whose paths are all gone is a stale slice
- line 946: `broad citation:` flag for a folder citation that covers everything under it
- line 949: Recheck report per repo: gaps with nearest spec, stale claims, unclear and broad, counts, note lines, or the "No gaps" line
- line 950: Per-gap batch card: add to nearest spec, new spec, `Ignore` (dismissed), `Leave`
- line 951: A stale claim gets no choice; the report names `/crav1-tighten-spec` for that spec
- line 953: Recheck ending: Run next names add-to-spec, tighten-spec, spark-to-spec, or nothing, by the first gap

#### C020: Offer a spec or feature branch while specifying (1 row)

- line 973: Build started on `spec/<slug>` stops with three options: wait for merge, convert to `feat/<slug>`, or stay and specify

#### C021: Pick what kind of new information to add and route it (6 rows)

- line 989: Choice word in the invocation is taken without asking (`fact`, `dump`, `code-change`, `meeting`, `mail`, `chat`)
- line 991: `mail` and `chat` words run the dump path; "this mail" or "this chat" picks the word
- line 993: Code not in any spec, no change named: name `/crav1-existing-to-specs recheck` and stop
- line 994: A tighten-only message (no new information) names `/crav1-tighten-spec` and edits nothing
- line 995: No spec folders exist: stop, point at the four starters, create no slug and seed no `docs/system/`
- line 996: Headless run in two passes: questions written to a temp file, then answers applied from it

#### C022: Add a fact to a spec as a quoted, labelled line (12 rows)

- line 1009: A file under `docs/research/` with no new quote runs the research clear check, with no slug question
- line 1012: Say what is already in the spec and do not paste a second copy (`**Already there:**`)
- line 1013: Label a drawn connection `**Inferred:**`, never as an accepted fact
- line 1014: A thin spec stays thin: no Problem, Goals or Acceptance headings added, no `## In the code` unless named
- line 1015: Add an acceptance checkbox only for a check a stranger could run; kind left for plan
- line 1017: Signed-off UI screens: say once, above the write card, that the change touches a signed-off screen; Run next is `/crav1-design-ui`
- line 1018: Append one `## Trace` line saying what this pass marked new, already there and inferred (heading not created for that alone)
- line 1019: Sources disagree: the newest source that records a decision wins; otherwise an open question; one conflict pass after a multi-file intake
- line 1020: A plain uncontested fact is applied without asking and listed in the summary; a decision-changing or conflicting fact is asked
- line 1021: Impact check before any other edit: read `docs/system/` and every other spec; if affected, one card Apply the listed edits or Leave the other files alone
- line 1022: Listed `docs/system/` edit to a `repos.md` row keeps the `Synced at` line unset and uncleared
- line 1024: A missing glossary row the new information uses can be one listed edit; meaning only from the source, else `to be researched`

#### C023: Link answers and asked marks to open questions (11 rows)

- line 1036: A clear answer to an open question is linked under it as an `Answered:` line with date, who, kind, quote and source
- line 1039: One item that clearly answers two questions links to both; two items for one question each get their own line
- line 1040: A mail, transcript or chat that shows a question being asked writes `Asked:` with the source date (`Date from <kind> <date>.`)
- line 1041: A quoted-back question takes the date of the earlier mail it quotes; no date, leave the mark as is
- line 1042: `Pending:` and `Asked:` lines: one per person, a later mark replaces the earlier, `Pending:` removed when `Asked:` is written
- line 1043: After a meeting import, questions asked but not answered go back to open; `Pending:` becomes `Asked:`
- line 1044: After an `Answered:` line, list leftover open-state notes and old values; on yes append `Superseded <date> by <decision>.`
- line 1045: Answer that would change a spec line names `/crav1-resolve-open-questions` and does not run it
- line 1046: Dump or code change adds `Answered:` lines and `Asked:` lines after the imported-sources check
- line 1047: `stale_state_lines.py`: list leftover open-state notes and old values after a decision; write only with `--yes`; a quote line is never changed; a question matched by words
- line 1048: Open-question lines `Pending:`, `Asked:`, `Answered:` and `Blocks:` under a spec question

#### C025: Sort a pile of notes, tickets and docs onto many specs (7 rows)

- line 1079: Dump sort lines for answers: `Answers: "<question>"`, `Possible answer to:`, and `Asked in this dump` (not a pile)
- line 1080: Greeting, scheduling and thanks are dropped as noise and are not on a pile
- line 1081: A passage partly new and partly there is split; every fact treated as accepted is on the sort
- line 1084: Dump: one note per separate source, never split one source
- line 1086: Dump glossary: create `glossary.md` only when `docs/system/` exists; append only new rows in sorted place; `to be researched` when undefined
- line 1087: Dump picture update: add what the confirmed quotes add to the description, diagram and connections; never rewrite existing lines
- line 1088: In the dump sort each kept fact says where it lands (Constraint, Note or Plan) in a Where column; a fix's design, cost and turned-down alternatives go to the full note or the plan's Approach, not Constraints

#### C026: Turn meeting minutes or a transcript into spec items (3 rows)

- line 1112: Keep a new feature names `/crav1-spark-to-spec`, `/crav1-ideas-to-spec` or `/crav1-bundle-to-specs` (bundle for two or more); never run
- line 1113: Keep a bug names `/crav1-fix-bug`; an unclear keep asks which spec or Treat as a new feature
- line 1115: Save for later writes the slug (or `general`) to the note's `later_for`; listed by help, tighten-spec, show-or-ask and retire-spec

#### C027: Bring a commit, branch or pull request onto specs (5 rows)

- line 1131: `code-change` word: a commit, range, branch diff or pull request onto specs
- line 1132: Code change pointer: a commit, range, branch diff (from its fork point) or a pull request; if none named, options of recent commits or the branch diff
- line 1133: Branch pointer also finds its pull request on the host; one PR writes a PR note, else `no PR note: <why>`
- line 1135: Code-change sort: belongs, already described there, fits none; the same confirm card as the dump
- line 1136: Code-change note: `kind: code change`, `commits:` oldest first, a commit line per commit, full messages, files and diff hunks; `pr_note:` when from a PR

#### C028: Read a pull request and its threads into a PR note (17 rows)

- line 1149: `pr<n> candidates` (or `candidates 1,3`): take only the record's `to spec` and `to decision` Points not yet `in spec`
- line 1150: PR note: one note per pull request, keyed `source: PR <n> <repo URL path>`, filed by created date, never a second note
- line 1151: PR note read again: new `## Description as of <date>` only when the text changed; earlier sections never rewritten
- line 1152: PR description goes through the personal-data and secrets check and the four image options; images saved as `<note>-<n>.webp` or `.md`
- line 1154: `pr<n> all` writes a `## PR updates as of <date>` section: description if changed, one heading per thread, bots skipped, edited comments marked
- line 1155: `pr<n> all` adds an `open` Point for each thread with no Point and updates `host <status>` on those that have one
- line 1156: `pr<n> all`, signed out: ask to sign in, paste the comments, or stop; headless prints `PR <n> comments not read.`
- line 1157: `pr<n> all` ending: Run next names `/crav1-pr-status` for every PR touched
- line 1158: `pr<n> candidates`: stop with `No PR record for PR <n>` when there is none, or `No open candidates in PR <n>.` with a pr-status Run next
- line 1159: Candidates run as one `fact` dump from the PR record; a not-yet-decided `to decision` Point becomes an open question with `Pending:`
- line 1160: `pr_points.py in-spec` and `answered` set `in spec <slug> <date>` or `answered <date>` on one Point, only with `--yes`
- line 1161: PR record lines in the PR note: Order, Point, Read, Ready, Reviewed, State; Point statuses (done, agreed, declined, answered, open, waiting on, needs, follow-up, migrated) and tags
- line 1162: Record merge-safety: change only your own line, found by thread id or anchor and words; new line in sorted place; never delete a Point
- line 1163: Reading the record: `Ready` stale after a newer push or comment; `resolved, code unchanged` flag; an old follow-ups note read as `migrated` Points
- line 1165: Thread status change (set-status or resolve) only after a yes for that one thread; a host status is a hint, not the verdict
- line 1166: Pushes after a comment: check the point's lines in today's diff against the pushes after the settling reply
- line 1167: PR note and shared `## PR record` with Order, Point, Read, State lines

#### C030: Keep an imported source as its own folder (34 rows)

- line 1244: Flags a question in the source that is addressed to the user and offers a sourced draft reply
- line 1246: Ask once whether a mail and its attachment, or a meeting and its screenshot, are one source or several
- line 1247: Source folder `README.md`: kind, sender or participants, date and time as shown, how converted, where the original lives, left-out list, superseded-by
- line 1248: A pasted mail, transcript or chat with no file is written as a text file; the README says it was pasted
- line 1250: A mail is written as text `mail.md` with a `From`, `To`, `Cc`, `Date`, `Subject`, `Message-ID` header block and the body word for word; the original stays outside the repo
- line 1251: The mail duplicate check matches `Message-ID`, else `Date`, `Subject` and `From`; an old mail file counts
- line 1253: Every image in a mail is listed and numbered (inline or attached) with what it shows and a recommendation
- line 1254: One images card: accept all recommendations, or go one by one; free-text flips such as `convert 2, compress 4`
- line 1255: Four image options: commit as-is, compress, convert to text (`<name>.md`), leave out, each with its placeholder in `mail.md`
- line 1256: Image recommendation: convert to text for a diagram, table or reproducible text; compress otherwise; leave out above about 10 MB
- line 1257: A secret readable in an image bars commit as-is for that image
- line 1259: Binary file handed over: four options per file (as-is, compress, convert to text, leave out and name where the original lives)
- line 1261: A `.docx` or PDF transcript is converted to `transcript.md` word for word and checked before use
- line 1262: Git LFS is a note only, never an option
- line 1263: Extract images into a temp folder outside the repo and delete it at the end, also on failure
- line 1264: An image the kit cannot view is left out as `[Image left out: <name>, not viewed]` and listed for a person to check
- line 1265: Exact duplicate images are stored once; the README lists each place; one question per image
- line 1266: Text under a black box in a PDF is never copied; mark `[redacted in source]`
- line 1267: A `.docx` is read with tracked changes accepted, each change and comment listed in the README; ones that affect a spec become open questions
- line 1268: An ambiguous date (`03/04`) is kept as written with an open question; never guessed
- line 1269: A newer version of an imported document marks the older folder `Superseded by:`; only the newest is read for specs
- line 1270: A `.docx` becomes Markdown with `docx_to_md.py convert` (paragraphs, headings, lists, bold, created date) and is checked word for word with `check`
- line 1272: Several documents get one folder each; after all are read the conflict pass runs; a run with no window uses the two-pass mode
- line 1273: A mail is written as text `mail.md`, the original stays outside the repo, and each embedded image is listed with convert-to-text or compress recommended, asked once before writing
- line 1274: A file that is not an imported source does not get a folder; the worker writes the `Source:` and `Trace:` lines and does not import again
- line 1275: Sources folder `docs/sources/YYYY-MM-DD-<slug>/` with originals and a `README.md`; quotes carry `Source:` and `Trace:` lines
- line 1277: Source rules: superseded versions kept, newest decision wins, ambiguous dates kept as written
- line 1278: Word files accept tracked changes flagged; comments listed; duplicate images stored once
- line 1279: Imported sources: a quoted mail, transcript, chat, or screenshot is stored once under `docs/sources/YYYY-MM-DD-<slug>/` with the personal-data and secrets check before slices
- line 1280: The original stays outside the repo, wherever the user chooses (OneDrive or other); the repo keeps only a text copy, which records file name, date, size and the user-given location so the right file can be found
- line 1281: Text copy by kind: a PDF gets its extracted text with tables as Markdown; an image gets its visible text plus a description, a diagram as mermaid; an unclear part is marked "check the original"
- line 1282: Import re-read: after each import, a clean second read of the original (fresh, not seeing the first result) is compared with the text copy and note; anything missed or different is listed for the user
- line 1283: On-demand re-read: the same second read runs later when asked (for example after a kit improvement) over stored text copies, and over the binary when the user points to it
- line 1284: No `originals/` folder and no binaries: redacted text copies sit in the note folder; readers map old copy paths stored in events

#### C031: Check imported sources for personal data and secrets (17 rows)

- line 1296: Personal data check: flag work and private emails, phones and addresses in text and images, with a recommendation each (keep work contact details, redact private ones)
- line 1297: Secrets (connection strings, SAS tokens, API keys, passwords, private keys, VPN configs) are always redacted, listed by kind, never by value
- line 1299: A secret in a `from-sources` quote stops the run and the source is not rewritten
- line 1300: Transfer data policy rule file, two host copies (`.cursor/rules/...mdc`, `.claude/rules/...md`); read the running host's copy, write the other from it
- line 1301: When both rule copies exist and differ, say so and ask which wins; never merge
- line 1302: Rule present with types, `auto-accept` or `review`, and hosted line: apply it, show one line naming it, ask no setup question
- line 1303: Rule incomplete: say what is missing, ask setup for this run, rewrite only after a yes
- line 1305: Nothing flagged and no secret: say so in one line and continue
- line 1306: The "not legal advice" note with the hosted place, shown once above the flagged list
- line 1310: A redaction is noted in the README by kind, says the file is no longer the untouched original; nothing written until every item is answered
- line 1312: Personal-data and secrets check on imported sources, with one question for flagged items and a transfer data policy that may be written after a yes
- line 1314: Personal-data table: work email, office phone and address kept; private ones redacted; unplaceable ones asked
- line 1315: Once-per-repo transfer data policy: four questions, saved as a project rule file
- line 1317: Import hard cases: temp files outside the repo, unviewable images, headless two-pass, partial extracts, black-boxed text
- line 1318: Personal-data and secrets check on the draft and posted text before saving; secrets always redacted by kind
- line 1319: Personal-data and secrets check runs on the draft; a secret is always removed and never a choice
- line 1320: Transfer data policy is used when it exists, may be written after a yes, and an unplaceable item is asked one at a time

#### C032: Keep one full note per input (13 rows)

- line 1336: Note is never absorbed and never split; no absorb question; `used_by` grows as specs take points
- line 1338: Duplicate check: same source again says `already imported on <date> as <note>`; options Reuse the existing note (Recommended) or Skip
- line 1339: Same point from a different source adds the new note as a second `Full source:`; never repeat the point
- line 1340: Each spec point is followed by `Full source: docs/notes/...`; the slug is added to `used_by`
- line 1341: A parked spec (`Parked:` line) gets nothing written; its slug goes in `waiting_for`; say `saved as a note for <slug> (parked)`
- line 1342: Skip `docs/specs/retired/` and `Moved:` pointers as targets
- line 1343: Notes saved for later: `later_for: [<slug> or general]`; never `waiting_for`
- line 1344: Converted-spec note says `Converted from spec, no research owner`; shown stale, no revisit offered
- line 1346: `notes_index.py --check` exits 1 when an index differs from a rebuild
- line 1347: `notes_index.py later --slug <slug or general>` lists notes saved for later
- line 1350: Generated notes indexes (per month and top level); a check fails when stale
- line 1351: Same source again is not written twice: `already imported on <date> as <note>`
- line 1352: Note fields `used_by`, `waiting_for`, `later_for`, `commits`, `pr_note`; older flat notes migrate

#### C035: Take in commits merged since the last sync (6 rows)

- line 1431: `start_check.py state`: `origin/<base>` before a stale local base, one quiet fetch, merged tip found with its merge commit and PR number
- line 1433: Merged-since-sync check with a take-in card, using `--merged <branch>=<merge commit>` after the branch is deleted
- line 1434: Merged-since-sync check before the closing prompt, with a take-in yes card; skipped for a PR with no spec
- line 1435: At the start: merged-since-sync check against each `Synced at:` branch, with one `take-in` card
- line 1436: Merged-since-sync check per spec before its write card: one yes card to take in merged PR commits, then stamp; `not now` writes nothing
- line 1437: Auto flow runs the same check headless and prints its report line when the status is `merged`; writes nothing for it

#### C038: End an add-to-spec run and restamp the walk (5 rows)

- line 1487: Run ending: `The new information is not tightened yet.` with `/crav1-tighten-spec <slug>`; a changed spec with an open walk gets `The new information reopened the walk.` with `/crav1-tighten-and-plan-ready-to-build <slug>`
- line 1488: Run ending when nothing changed: `Run next: nothing needed now.`; a `**Conflict:**` written names `/crav1-resolve-open-questions <slug>`
- line 1489: `ending.py` prints the ending from the shared helper; a checked-out `design/<topic>` branch is a stay card and never offers a switch to the default branch
- line 1492: Stop report: target spec, source folder, note and date, transfer policy written, added and already there, open-question links, impact, research, glossary, picture lines
- line 1493: After add-to-spec adds a spec line, its ending says plainly whether that line creates work

#### C039: Walk spec issues one at a time (28 rows)

- line 1505: Spec is the `@`-mentioned one, else the latest edited under `docs/specs/` (not `_template/`); several candidates ask which slug
- line 1506: Reads `spec.md` and notes `diagrams.md`, `adr/`, `tasks.md`, `export/`
- line 1507: Findings from `crav1-review-architecture-agent` or `crav1-spec-reviewer-agent` already in the chat each become their own issue, split if bundled
- line 1508: Issue list `I1`, `I2` with one defect, ambiguity or misplaced decision each; sources in order: reviewer, code disagreements, fresh read, gone branch, stale mark
- line 1509: Typical issue shapes: acceptance not yes/no, test list or unneeded check kind, missing happy, fail or empty path, mechanism in a requirement, open question cuttable to non-goal, tech gap with no home, diagram or ADR contradicting the spec
- line 1510: Skips nitpicks, merges duplicates, prefers few sharp issues
- line 1511: A stale research mark under `## Research findings` may be one issue; the mark and the research note are not changed
- line 1512: No issues and the tight-enough list passes: offers only to stop and use Plan Mode, or to run `crav1-spec-reviewer-agent`
- line 1513: Index every turn: remaining `I#` titles only, current one marked
- line 1514: Current issue card: finding with the quoted line, why it matters, 2 to 4 options each with a plain name, what changes and impact
- line 1515: No option letters or catalog ids on the card; evidence in a bullet above; ends with an `On yes:` line
- line 1516: A "whether" finding with no deciding source is recommended `ask` or `keep`, never a patch that makes the decision; a patch contradicting a source line quotes it and is never recommended; `ask` or `keep` is always listed
- line 1517: Answer by letter for this issue, or a batch `I1 A, I3 C, I4 D`; an issue already answered with a patch letter skips the menu
- line 1518: `suggest` (wording findings only): names the letter it would pick and why, re-offers the same menu with that one first and `(Recommended)`, at most one alternate; never patches
- line 1519: No turn-level `apply-notes` and no menu of workflow modes ("apply the whole review", "full pass")
- line 1520: After a pick: patch only what that resolution allows, recap Added, Removed, Still open, warn if acceptance is still mushy, advance
- line 1521: A patch that makes `diagrams.md`, `adr/` or `export/` contradict the spec is followed by `sync-here` or by that drift as the next issue
- line 1522: Batch for 8 or fewer issues: one card after a findings table (Id, Issue, Options, Recommendation); `yes (Recommended)` applies all; unmentioned items keep their recommendation
- line 1523: Batch card hint names the item, `Type your changes, e.g. Login page (I1) keep`; table printed by `batch_offer.py --title ... --items <file>`
- line 1524: An issue whose only work is an `Answered:` line, or that repeats an open question, is not walked: `Left for /crav1-resolve-open-questions: I3, I10.`
- line 1525: More than 8 issues: one count line (issues to fix, open questions, small wording) first, full list not printed
- line 1526: Large batch asks each time: next one (Recommended), a small group of at most 4 ids, or stop; the whole list is never offered
- line 1527: Notes saved for later on this spec (`later_for` names the slug) are listed once at the start as `Saved for later: <note>` and are input, not issues
- line 1528: Hard rules: prefer cutting scope, architecture goes to Constraints or ADRs, preserve architecture only when a real codebase exists, never expand v0, no Plan Mode or code
- line 1529: Tight-enough checklist: one primary user, v0 versus later explicit, non-goals, happy, fail and empty paths, every acceptance a yes/no check, open questions listed
- line 1530: Done with open questions left: Run next with reason `Open questions are still listed.` above `/crav1-resolve-open-questions <slug>`; never a `Next:` line
- line 1531: Done with none left: Run next with reason `The spec is tight enough to plan.` above `/crav1-plan-from-spec <slug>`; the spec reviewer is not named
- line 1532: Tighten-spec warns when the spec's pull request notes hold follow-ups not yet in the spec, and names the add-to-spec command

#### C040: Check the spec against the committed code (14 rows)

- line 1544: Committed-code read, step 1: a spec with no code behind it (`not in the code`, no `## In the code`) skips the read
- line 1545: Committed-code read, step 2: a partial spec or one naming paths but no readable repo is too thin; stops and names `/crav1-add-to-spec` or `/crav1-existing-to-specs`
- line 1546: Committed-code read, step 3: reads the code on the repo and branch the spec names, not the open checkout
- line 1547: Repo and branch come from the Match repo line, a `Synced at` line or another spec line, never from `docs/system/repos.md` or the open checkout
- line 1548: Another repo is read from the sibling `../<repo>`; a missing checkout asks for the path with options, or a headless run stops with `No checkout found for <repo>. Name its path.`
- line 1549: Several work branches are read without checkout (`git show`, `git diff`) from refs on disk, never fetched; each piece names its branch; an unmerged-only piece is `only on <branch>, not merged`; remote copy age is named
- line 1550: A stub (placeholder such as `.gitkeep` on main) is not the code; stop and say so
- line 1551: Spec names no branch: stop and ask which branch has the code, options being the listed branches; main is never assumed
- line 1552: After that answer, a yes/no question in the same batch writes `Branch: <name>` onto the spec (under `## Match` or after the title), in sorted place, never replacing or joining lines; repo-prefixed when the spec spans repos
- line 1553: A written branch that split off another listed branch asks "<branch> split off <parent>. Does it merge into <parent>?"; yes writes `(into <parent>)` and `(spec branch)`; headless asks nothing
- line 1554: Only committed files count; an uncommitted edit is not the fact
- line 1555: One issue per disagreement between spec and code, quoting both sides; the spec is not rewritten to match the code
- line 1556: Finish the gap, add a verify test and leave it are not offered here; they belong to `/crav1-plan-from-spec`
- line 1557: A listed work branch that is gone and not merged is one issue with `mark-dropped`, `to-open-question` and `keep`; a gone but merged branch shows `merged, branch deleted` with no offer; a rewritten branch is only reported

#### C041: Fix spec issues from a fixed catalog of patches (11 rows)

- line 1569: `make-testable`: rewrites a SHALL or acceptance into one yes/no check, no extra features, no test list
- line 1570: `cut-from-v0`: moves the capability to non-goals or later and shrinks dependent journeys and acceptance
- line 1571: `to-constraint`: removes the mechanism from requirements and records it under `## Constraints`
- line 1572: `to-adr`: writes or fixes `adr/NNNN`, status `proposed` unless already decided
- line 1573: `to-open-question`: adds or keeps a numbered open question instead of guessing
- line 1574: `mark-dropped`: ends the gone branch's `Synced at` line with ` (dropped)`
- line 1575: `add-missing-path`: writes the absent happy, fail or empty path with a matching yes/no acceptance line
- line 1576: `keep`: accepts the current text and says the cost; no disk change
- line 1577: `ask`: at most 3 questions about this issue, no edits, the issue is retried next turn
- line 1578: `tick-from-verify`: ticks one acceptance box only when `verify.md` has a passing row on the base branch, quoting task, status and evidence
- line 1579: `sync-here`: updates the named diagram, ADR or export to match the spec; may be a second letter on the same issue

#### C042: Tick acceptance boxes only from passing verify rows (4 rows)

- line 1591: At the start: `tickable --write` ticks acceptance items a passing verify row proves, with no card for clear evidence
- line 1592: Clear acceptance ticks need no card: `walk_progress.py tickable --root <spec-folder> --write` ticks items whose verify row passed on the base, with evidence, and prints one `Ticked N acceptance items from verify` line
- line 1593: `tickable` adds `recheck item N (verify A#)` to the verify note of a later open task that touches the evidence files; only failing or unmatched rows become carded issues
- line 1596: Proof line from task `covers` shown in `verify.md` and the status page

#### C043: Walk open questions one card at a time (20 rows)

- line 1608: Short question list by default; `detailed` shows blocks, why, known so far, who can answer, asked status, sources, suggested answer
- line 1609: Spec is picked by @-mention, branch, pull request (`pr71`, `#71`), topic words, or the latest edited spec; several specs ask which
- line 1610: The architecture spec `docs/architecture/spec.md` can be picked; `docs/architecture/designs/` is never read
- line 1611: One named question (`Q2`, `orders Q3`, matching words) is walked alone and the run stops after it
- line 1612: Ending after one question lists the still-open titles and `Run next` names `/crav1-resolve-open-questions <slug>`
- line 1613: List includes every open-question bullet (older numbered items too) and unresolved assumptions A1, A2 not already a question
- line 1614: `Q#` numbers are display only, never written; a `Q#: letter` answer is mapped back to the question by its words
- line 1615: Empty list says so and points to Plan Mode with `spec.md` attached, not to this skill
- line 1616: Index every turn: remaining `Q#` titles only, current one marked
- line 1617: Current question card: quotes the spec line, says what is undecided, why it is still open, 2 to 4 options each with impact
- line 1618: Question with an `Answered:` line quotes that answer and its source and offers it as first option
- line 1619: `Asked:` and `Pending:` lines are shown in the `detailed` entry only
- line 1621: Always at least two substantive answers besides keep open, unless the only honest choice is keep versus cut
- line 1622: No turn-level "answer all with assumptions"; guessing is `ask` or keep open
- line 1624: Batch answer on one card with a findings table first, `yes (Recommended)` for all, typed changes such as `Q1 A, Q2 keep`
- line 1625: Recap after each patch: Added, Removed, Still open for that question
- line 1626: List done and new gaps appeared: `Run next` names `/crav1-tighten-spec <slug>`
- line 1627: List done and no new gaps, or empty list: `Run next` names `/crav1-plan-from-spec <slug>`
- line 1628: Only kept-open items remain: `Run next: nothing needed now.`; export and architecture review are not named
- line 1629: Refuses to write application code and to start Plan Mode until the user is done

#### C044: Fold an answer into the right place in the spec (13 rows)

- line 1641: Answer option folds the decision into a requirement, journey, acceptance, `## Constraints`, non-goals or an ADR and removes the question with its `Asked:`, `Pending:`, `Answered:` lines
- line 1642: When the question had an `Answered:` line, its quote and source stay with the folded decision
- line 1644: Cut from v0 (`cut-from-v0`) moves the item to non-goals or later and removes the question
- line 1646: Decide via ADR (`to-adr`) writes or updates `adr/NNNN` as proposed or accepted and removes the question
- line 1647: Narrow first (`ask`) asks at most 3 multiple-choice questions about this question and edits no file
- line 1648: Sync this artifact (`sync-here`) updates the diagram or ADR an answer invalidates; only with an answer
- line 1649: If an answer makes a named diagram or ADR wrong, the next item is that drift; it is not skipped silently
- line 1650: An acceptance line added by an answer is yes/no and names unit, system or browser only when obvious
- line 1651: Never removes an `Approved:` line and does not walk `## Approval needed`
- line 1652: Stale-state check after Answer or Cut from v0: `stale_state_lines.py` lists notes still saying `Possible answer`, `Waiting for`, `stands until`, `**Conflict:**` and lines with the old value
- line 1653: One card `Mark N notes superseded and update M lines?` with the diff; yes runs the script with `--yes` and appends `Superseded <date> by <decision>.`
- line 1654: Stale-state check never changes a blockquote, an `Answered:` line, or an old value only inside quotes
- line 1655: Stale-state check finds the question by its words or stable id; a bare `Q#` is refused; `--changed <C#>` for a constraint

#### C045: Settle conflicting quotes (5 rows)

- line 1668: Every `**Conflict:**` line is listed after the questions as `C1`, `C2` with no choice word
- line 1670: Conflict options: take the new quote, keep the decided line, answer in my words, keep it open; recommendation first with the newer owner source preferred
- line 1671: Settling a conflict keeps the decided line's source and adds the new note as a second source, removes the Conflict line
- line 1672: Settling a conflict adds a trace to the note named in `Full source:` and rebuilds the notes index
- line 1673: Headless or bot run lists the conflicts and settles none

#### C046: Record a person's yes on an approval item (29 rows)

- line 1685: A yes for an `## Approval needed` item is not `Answered:`; name `/crav1-record-approval`, never write `Approved:`
- line 1686: `needs_yes` is waiting, not blocked: offer the Approval needed item card `write the item` or `leave it`
- line 1687: Approval item written with `approval_needed.py add-item`; headless writes it; `Approved:` is never written here
- line 1688: After `needs_yes`, Waiting names the person's yes; Run next is the draft request or `/crav1-record-approval`
- line 1690: A constraint where a named person gives a yes before something becomes an `## Approval needed` item with `Person:` and `Holds:` listing the tasks that do that work
- line 1691: `approval_needed.py` `gates` suggests the `holds` list; no second item for the same person and what; no match asks once which tasks; never `Approved:`
- line 1693: Find the spec with `resolve_spec.py` when no folder was given; several matches are listed and the run stops
- line 1694: `show`: print the `Approved:` line, the matching constraint, and the tasks it unblocks; writes nothing
- line 1695: Choice word `accept` (Recommended): write the line, only after the line was shown in this run
- line 1696: Choice word `stop`: write nothing
- line 1697: A headless run without `accept` stops with `Missing choice. Use: accept.` and writes nothing
- line 1698: The line shape: `Approved: <person>, <source date>, <source>, "<quote>" (accepted by <recorder> <date>)`, with both dates kept
- line 1699: Refuse a source date or accepted date that is not `YYYY-MM-DD`, and a quote that holds a double quote
- line 1700: Show the constraint from `## Constraints` that names this person next to the quote; with none, say so and still ask
- line 1701: Check the quote for personal data and secrets before the write; a secret is removed and is never a choice
- line 1702: No item, or two items, matches: stop and list them; never invent an item
- line 1703: `--item "UI screen <name> (S<n>)"` picks one item when the person has several
- line 1704: `write --yes`: append the `Approved:` line under the item; keep the item, `Person:`, `Holds:`, `Asked:`, `Pending:`, and the constraint
- line 1705: The same line already under the item is left as it is (`already`)
- line 1706: The write keeps the file's line endings
- line 1707: A `Cleared: <date>, material change: <why>` mark voids the `Approved:` lines above it, and the new line goes below it even when its words match
- line 1710: `approval_needed.py <spec> [tasks.md]` prints items, holds, constraints, and gates as JSON
- line 1711: Edits no `plan.md`, `tasks.md`, `verify.md`, or `docs/system/`; sends, applies, ticks, and commits nothing
- line 1712: A live `apply` still needs the user's own yes in that build run; the task stays unticked until then
- line 1713: Ending: the line, who it is for, the tasks it unblocks, Run next `/crav1-build-tasks <T#>` with the reason "that approval is on record and the task can start"
- line 1714: Ending for a UI screen item: Run next `/crav1-plan-from-spec <slug>` with the reason "that screen is signed off and the plan can cover it"
- line 1715: `Uncommitted:` line after the spec changed, pointing to `/crav1-finalize-commit`
- line 1721: Approval gates: a test-only, docs-only or chore-only change is an implied approval, said as `Approval implied: <kind> change (T<n>)`
- line 1722: Any other gated change gets one card, **Wait for the approval** or **Skip it, with a reason**; the reason is recorded in the spec Trace and on the merge line, and a recorded skip releases the hold on its tasks; never a silent skip

#### C048: Keep the system picture current (20 rows)

- line 1774: Picture offer once at the end of a read-environment or suggest-tests handoff: "Run `/crav1-refresh-system-notes`?" yes or no, never run
- line 1775: Picture offer once per board when a slug is `done` or a slice is retired: `Run /crav1-refresh-system-notes?` yes or no
- line 1776: Picture offer: when the bug changes which part talks to which, asks once `The system picture may now be out of date. Run /crav1-refresh-system-notes?` (yes or no) and does not run it; no connection change, no question
- line 1777: Picture offer after a live fix that changes how parts connect: `Run /crav1-refresh-system-notes?` yes or no
- line 1778: Picture offer after one or more marks lines are added: `The system picture may now be out of date. Run /crav1-refresh-system-notes?`
- line 1779: Add what is new to the three picture places and rewrite nothing already there
- line 1780: Run alone: the source is each `docs/specs/<slug>/spec.md`, skipping `_template` and sentences marked inferred
- line 1781: Run alone with no spec folders: say so, write nothing, do not invent a picture from the repo
- line 1782: Run from a caller (spark, ideas, intake, match, match-dump, add-to-spec): only what that pass added is new; no interview, no scan of other specs
- line 1783: `docs/system/` missing: stop and name one command by what the user brought (five-way list), or name all five; never seed the folder
- line 1784: A part or connection the source does not state is not new; never infer from code; a "does not" line counts as a connection
- line 1785: Short description: replace the template sentence; otherwise keep every sentence and add one sentence per new part at the end
- line 1786: Diagram: replace the sample fence with stated parts, else append new nodes and edges; never rename or redraw; one fence only
- line 1787: Write a missing `diagrams.md` from the asset when `docs/system/` exists
- line 1788: `## How the parts connect`: add the heading and intro line when missing, then one bullet per new connection, never edit an old bullet
- line 1789: Nothing new: write nothing and say the picture is current
- line 1790: Never writes glossary rows, a feature-index row, spec, plan, tasks, `repos.md` content, ADRs, or code
- line 1791: Handoff from read-environment: add lines marked `Seen in <host> <environment>.`, keep `shared with prod` and `prod only` labels, add a connection only if the section says it is shown; nothing when `docs/system/` is missing
- line 1792: Report: what was added (file and line), the `Synced at` line written or none, the research summary, `Run next: nothing needed now.`, Uncommitted line
- line 1793: Never commits, plans, or runs explain, plan-from-spec, spark, or finalize-commit; never clears a research mark except through the research note path

#### C049: Suggest missing tests for one piece of code (21 rows)

- line 1806: Pointer is one repo or one area (folder, file, module, page); everything after the command and every `@` is the pointer
- line 1807: Whole system, several repos, or `docs/system/` as code stops with no list and nothing invented
- line 1808: Several named areas ask with options only, one per area already named; no whole-system option
- line 1809: No code pointed at stops and asks for one repo or area; does not scan the repo to pick one
- line 1810: Spec choice: the named spec, the only spec, or options only (`docs/specs/<slug>/` with title) when several; skips `_template`
- line 1811: No existing spec stops, names the fitting starter without running it, writes nothing; never creates a slug or folder
- line 1812: Reads only the pointed code, its existing tests, and that spec
- line 1813: Skips breaks already covered by tests, checks already on the spec as acceptance, and lines under `## Dismissed test suggestions`
- line 1814: Kind follows the code: a function gets `unit` checks (one per real way to break), a page `browser`, a boundary `integration`
- line 1815: One kind per thing: never a unit, browser and integration check on the same function
- line 1816: When nothing can break uncovered, says so and invents no suggestion
- line 1817: Suggestion list `C1`, `C2` (continuing the chat's highest `C#`) with kind, what can break, check, where; all shown before the first question
- line 1818: Every later turn repeats the full list with `kept`, `left` or `dismissed` marks; nothing dropped to keep it short
- line 1819: One batch question call: one question per suggestion, each with `Keep`, `Leave`, `Dismiss`, and a single yes takes each recommendation
- line 1820: Findings table printed in the same reply right before the batch card; card names each item and recommendation; never `table above` without it
- line 1821: Batch words like `C1 keep, C2 leave` apply only to named suggestions in order; silence is not dismiss
- line 1822: `Keep` opens the add-to-spec suggest-tests handoff, which adds one `**New:**` acceptance checkbox quoting the suggestion; does not start `/crav1-add-to-spec`
- line 1823: `Leave` writes nothing; suggestion stays listed and is offered again by a later run
- line 1825: After each answer recaps that one suggestion and asks the next; after the last, repeats the full list with marks
- line 1827: Ending: kept but not yet in the spec names `/crav1-add-to-spec` alone with its reason; nothing kept is `Run next: nothing needed now.`; no mention of plan; Uncommitted line
- line 1828: Kept and dismissed test suggestions as events; a dismissed one can be brought back

#### C050: Export a spec to EARS, BDD, OpenSpec, YAML, JSON or BMAD (8 rows)

- line 1840: Asks output formats unless named in intake; `EARS` is the default; never every format
- line 1841: Find the spec: the user's @-mention, else the most recently edited spec, skipping `_template`
- line 1842: Ask which format when none was named
- line 1851: Anything the target format cannot express goes under `open_questions` or Open Questions, and is said so
- line 1852: A spec too vague to export stops the run and names `/crav1-tighten-spec`
- line 1855: Export format word (`EARS`, `BDD`, `OpenSpec`, `YAML`, `JSON`, `BMAD`) named anywhere in the blob counts as chosen
- line 1856: No format named: asks once, multiple choice
- line 1857: "Use your default" exports EARS plus diagrams plus ADRs; never every format

#### C051: Retire, merge or convert a spec without deleting it (19 rows)

- line 1875: Name the spec as a folder under `docs/specs/<slug>/` or an @-mention; skip `_template` and `retired/`; no spec or several matches asks with one option per folder
- line 1876: Headless run with no spec stops: `Missing spec. Name docs/specs/<slug>/.`
- line 1877: Opening question: Retire (Recommended), Merge, Park, Convert to note
- line 1878: Skip the opening question when wording answers it ("retire", "done", "merge into", "park", "not now", "just reference")
- line 1879: Choice words `retire`, `merge`, `park`, `convert-to-note` are taken without asking; headless with none stops and lists them
- line 1880: Ask for a one-line reason when none was given; headless writes `reason not given`
- line 1883: Retire: move the folder to `docs/specs/retired/<slug>/` and add `Retired: <date>, <reason>` as its first line
- line 1884: Retire removes the slug's row from `## Feature index` in `docs/system/landscape.md`
- line 1886: Every spec-scanning skill skips `docs/specs/retired/`
- line 1887: Merge target: use the named one; otherwise suggest only real fits with a reason each (feature area, overlapping requirements, same landscape line, links), best first
- line 1888: No merge fit says `no good merge fit found` and offers park, retire or convert; headless lists the fits or says so
- line 1889: Merge moves content, open questions with their lines, and decisions into the target, each marked `(from <slug>)`; the target's own lines are not rewritten
- line 1890: A requirement already in the target is not copied again; the summary lists it as `already in target`
- line 1893: Convert adds one landscape line under `## How the parts connect` (`<title>: reference only, see <note path>`), append only
- line 1894: Convert regenerates the notes index, removes the feature-index row, moves the rest to `docs/specs/retired/<slug>/` and leaves the pointer
- line 1895: A converted note has no research owner: `Converted from spec, no research owner`; no revisit request is offered
- line 1896: Closing message: what was done with each path written, `link to fix:` lines or `no links found`, and for park how to un-park (`/crav1-retire-spec un-park docs/specs/<slug>/`)
- line 1897: Edit no spec but the named one (and the merge target); run no other skill; do not commit
- line 1898: `split-steps`: split, merge or remove parts of a spec to make spec steps; a spec can be suggested without walking it

#### C052: Park a spec and pick it up again (7 rows)

- line 1911: While parked, plan, build and the ado-sync push branches skip it with `skipped: <slug> (parked)`
- line 1912: While parked, help and show-or-ask list it as parked with the count of waiting notes; add-to-spec saves matching input as a note waiting for it
- line 1913: Un-park (words un-park, unpark, resume, pick up again; spec has `Parked:`): skips the opening question
- line 1914: Un-park finds notes with the slug in `waiting_for` (or an old `Waiting for <slug> (parked)` line) and lists `later_for` notes as `saved for later` that stay put
- line 1915: Un-park reads each waiting note in full and suggests what fits now, saying when another active spec is the better fit
- line 1916: Un-park summary, then on yes: remove `Parked:`, add the chosen points by the add-to-spec rules, move the slug from `waiting_for` to `used_by`, run the notes index generator
- line 1918: Park, resume and retire as `slice.*` events

#### C053: Show every open question and its marks (11 rows)

- line 1930: Opening question asks Show or Ask; skipped when the message already says which
- line 1931: Choice word `show` takes the overview branch without asking
- line 1932: Choice word `ask` takes the drafting branch without asking
- line 1933: Headless or bot run with no choice stops and says `Missing choice. Use one of: show, ask.`
- line 1936: Show: an answered question still waiting for resolve is listed under `Answered, not resolved`
- line 1937: Show ends with counts (open, asked, pending, not asked, answered not resolved) and a per-person tally
- line 1939: Show ending: not-asked questions name `/crav1-show-or-ask-open-questions ask`; all answered name `/crav1-resolve-open-questions`; otherwise nothing needed now
- line 1940: Show reads `## Open questions` in `docs/architecture/spec.md` too; their marks go under that question in that file
- line 1941: Retired specs and `Moved:` pointers are skipped
- line 1942: A parked spec is still listed with its heading marked `(parked)` and can still be asked
- line 1943: A note waiting for a parked slug is shown as `waiting for parked <slug>`; a note with `later_for` is shown as `saved for later`; neither counts as open

#### C054: Draft questions for a person as a mail, agenda or chat (26 rows)

- line 1955: Ask input is a person or group, a spec, or a topic; a question routed via a person ("Finance via person A") is that person's
- line 1957: Branch and pull request (`pr71`, `#71`) can scope the question set
- line 1958: Pending first: questions with a `Pending:` line are shown before any new question, one line per draft (`Drafted for person A on <date> (mail), not marked as sent yet. 5 questions.`)
- line 1959: Pending card, `Mark as sent`: writes `Asked:` with the date the user gives or today
- line 1960: Pending card, `Keep pending`: the mark stays and is shown again next run
- line 1961: Pending card, `Drop the mark`: the pending mark is removed and the questions are open as before
- line 1962: Pending questions are never mixed silently into a new draft; the user says so to include them
- line 1963: Gather every question that fits; nothing dropped to keep the list short; the same question on two specs is one question, both specs get the mark
- line 1964: Gathered list shown numbered with each spec path, for the user only (not in the draft)
- line 1965: Skips questions with a clear `Answered:` line and says how many and why
- line 1966: Skips questions already asked of this person unless asked again, and says how many and when
- line 1967: Gathers each `## Approval needed` item with no `Approved:` line; draft names `Person:` and what to approve, never `Holds:`, slug or task id
- line 1971: Output kind `Meeting questions`: every selected question as a numbered list to ask out loud, no agenda layout; unanswered ones go back to open
- line 1972: Output kind `PR comment`, only when the draft has an Approval needed item; text to paste, channel recorded as `PR comment`
- line 1973: Draft rules: numbered across the whole draft, grouped by topic in plain words, each question self-contained with context, one ask per question
- line 1975: A question marked as a decision is phrased as a choice with the options the spec names; no added or answered questions
- line 1976: Draft language is English by default or the language named; gathered list, summary lines and ending stay English
- line 1978: `Asked?` card after the draft, option `Yes, asked`: writes `Asked:` under each question with today's date, kind and who
- line 1979: `Asked?` card, option `No`: nothing is written
- line 1980: `Asked?` card, option `Pending`: writes `Pending:` under each question; next run shows it first
- line 1981: A question asked of the same person again replaces the earlier line for that person; a later import that shows the ask replaces the date
- line 1982: Marks are written only under the questions in the draft and only in `spec.md` or the architecture spec; question text and other lines are untouched
- line 1983: Asking the owner of a gap: `ask-owner` writes a `Waits on:` line and a `Blocks:` mark, no draft
- line 1985: Ending summary: draft kind, language and audience; question count and specs; skipped and why; marks written or none
- line 1986: Ending: `Run next: nothing needed now.` and `Waiting: /crav1-add-to-spec, after the answers come back.` (left out when nothing was drafted)
- line 1987: Uncommitted line is added when a mark was written; the next step is not run

#### C055: Draft a research request and track it (5 rows)

- line 1999: Researcher's note goes to `docs/research/` with a line under `## Research findings`
- line 2001: `ask research`: one question picked by topic words or `<spec> Q#`; the researcher is a typed name, else `git config user.name`, else nobody
- line 2002: Research request has Question, Why it matters (spec line, `Blocks:` tasks, deadline), Known so far, Sources, Who decides, Bring back (a research note under `docs/research/`)
- line 2003: Research mark: `Pending: drafted <date> for <who>, research.` written without asking; no confirm and no Asked? card
- line 2004: Returning research note goes through `/crav1-add-to-spec`; `/crav1-help todo` ranks the mark under Yours first

#### C056: Run an architecture design session on a topic (9 rows)

- line 2016: Idea text starts a new design topic; framing reply then one yes card
- line 2019: `park` saves unsaved talk as a note, then prints `Session parked` and the plain command
- line 2020: `end` or `close` ends the session, prints `Session ended`; `reopen` opens it again
- line 2021: `status` shows topics, designs, settled and open decisions, stages, questions; links shown both ways; writes nothing
- line 2024: `note` saves a scan, vision, scope list, answers or goal talk into the topic's `notes.md`; allowed in prepare
- line 2031: `/crav1-explain-tech` lists design mentions read-only and calls them not decided
- line 2032: Every design-session result starts with one bold status line `**Design session <open\|parked\|ended>: <topic>** · design/<topic>`
- line 2041: Each design topic has its own sandbox folder `crav1/design/<topic>/`, with or without a branch
- line 2042: Design proposal export: short and technical `.md` in `crav1/design/<topic>/exports/`; `.pdf`/`.docx` saved to Downloads with a note and links

#### C057: Shape a design: rival designs, stages, goal changes and linked topics (5 rows)

- line 2055: `stage-it` suggests a split of the end state into stages; the user names and divides them; staging optional
- line 2056: A stage can wait on an open question naming who decides
- line 2058: `change-goal` rewrites an open topic's goal in place; old and new shown side by side before any write
- line 2061: A settled or leaning decision the goal change touches is marked reopened (`needs another look`)
- line 2067: `settle` marks stages "needs another look" only when the end-state text or chosen option really differs; a context-only correction marks nothing; a stage move keeps saved stages' marks

#### C058: Decide design questions one at a time and settle them as draft ADRs (12 rows)

- line 2079: Read step: architecture spec, `left-out.md`, system notes, environment docs, research notes with stale marks, slice specs, data models, code
- line 2080: Plans, tasks and build maps of touched slices are read; planned work is named as planned, never proposed again; options list `Overlaps`
- line 2081: Missing `docs/architecture/spec.md` is said once and `/crav1-existing-to-specs repos-only one-spec` offered
- line 2082: Facts versus ideas: confirmed specs, code, config are facts; a user-supplied file stays an idea until supported
- line 2087: The user's own idea is its own option, `Your idea`, scored on the same drivers, never folded in
- line 2091: `to-research` records a research question; ending may name `/crav1-show-or-ask-open-questions ask research <topic>`
- line 2095: `settle` on a `choose-*` word writes a draft ADR (status `draft`, all options under Considered options)
- line 2096: `settle` updates the end state, adds a draft diagram with planned parts dashed and labelled `planned`
- line 2098: Reversing an accepted ADR, constraint, approval item or environment fact is a revisit and needs `--revisit-yes` after a separate yes
- line 2101: When a slice needs a UI design and an architecture design, `/crav1-design-ui` runs first
- line 2103: After a decision the session does not recommend going on or stopping; it shows the session screen and waits; `discuss` with no text asks "What do you want to talk through?"
- line 2105: One draft ADR per decision: settling again rewrites it, a changed title renames the file and removes the old one (`adr_replaced`), and a settle that would overwrite another decision's ADR is refused

#### C059: Go ahead with the chosen design (2 rows)

- line 2120: Go-ahead copies end state and stages as one block under `## Decided, not built yet`, never under `## Confirmed`
- line 2123: Go-ahead adds planned diagrams and small fixes list; marks the chosen design `chosen`, others `rejected`

#### C060: Keep a design on its own branch, committed and caught up (1 row)

- line 2140: Commit card before the ending: `commit --topic <t> --yes` commits the topic folder as `Design <topic>: <message>`

#### C061: Review architecture with an independent critic (2 rows)

- line 2171: Review runs and kept or struck findings as `review.ran`, `finding.recorded`, `finding.closed`; option `bring-back`
- line 2172: Carte blanche runs by default at a design topic's first run and at the start of a new spec's walk, and on request anywhere

#### C063: Decide whether a slice needs a UI and describe its screens (22 rows)

- line 2219: `with-mock` word also writes a throwaway clickable HTML mock under `ui/mock/`
- line 2220: `skip-mock` word: no HTML mock; visual stays in the Markdown (Salt, Mermaid, text art)
- line 2221: A run with no person in the chat writes nothing, prints status and stops; names `with-mock` and `skip-mock` when no word
- line 2222: Spec found from an @-mention or `resolve_spec.py`; several matches listed and stop; no name asks for the slug
- line 2223: `status` route: `ui` value `no`, `unclear` or `yes` read from `spec.md` and `ui/` files; writes nothing
- line 2225: `unclear` card: `design` (recommended) or `no-ui` when the spec names a screen but has no `ui/` files and no `UI: none` line
- line 2226: `no-ui` writes one `UI: none (<reason>)` line under the spec title after a yes; the only write on that path
- line 2227: `yes` route lists each screen with state `approved`, `waiting`, `changed`, `new` or `removed` and why
- line 2228: Binary file already under `ui/` (image, PDF, design-tool file): named, stop before any write; user removes it, never the skill
- line 2229: Reads spec, `docs/system/` UI patterns, existing `ui/` files and, from `## In the code` paths, existing screens, components, theme
- line 2230: A requirement the spec does not state is named and routed to `/crav1-add-to-spec <slug> <text>`, not designed
- line 2231: Screens as `### <name> (S<n>)` with path or window; ids stable across renames, never reused
- line 2232: Per screen at least empty, loading, error, full-of-data states plus the slice's own; applicable interactions
- line 2233: UI acceptance checks as yes/no lines with ids `(S<n>-C<n>)`; each state and interaction gets a check
- line 2234: `ui/design.md` holds look, tokens as one `yaml` block (colors, typography, spacing, radius), visual choice, layout per screen
- line 2235: Markdown is the source of truth; a disagreeing picture, Salt, Mermaid or mock is fixed to match and the disagreement is said
- line 2236: Visual card: suggest HTML mock, PlantUML Salt or Mermaid with a one-line reason; user confirms, changes or adds
- line 2237: HTML mock rules: self-contained, no build, no network assets, token CSS variables; throwaway, never shipped, not a plan input
- line 2238: Screenshot feedback is read only to understand; what it shows is written as text; never stored in the repo
- line 2239: Walk opens design-ui before the plan when the slice has a UI and records `- Extra: design-ui`
- line 2240: Refuses application code; no binary under `docs/specs/`; no screenshot or pixel comparison; no commit
- line 2241: Runs before `/crav1-design-architecture` when a slice needs both

#### C068: Check that a spec is ready to plan (5 rows)

- line 2375: Spec is the `@`-mentioned one, else the latest edited under `docs/specs/` (not `_template/`); several candidates ask which slug
- line 2376: Reads `spec.md` plus `diagrams.md`, `adr/`, `export/`; the spec is the source of truth and a contradicting export or diagram stops with a pointer to tighten-spec or export-spec
- line 2379: Ready with leftovers: each kept-open question that does not block a first demo becomes its own entry under `## Risks`; no question about parking, keeping or answering it
- line 2383: Refuses application code (no feature files, refactors or scaffolds); a request to build is told to start a new chat with the plan
- line 2384: Does not use the host plan UI as a substitute for the files, does not invent endpoints, entities, screens or a performance goal, and does not run review-security, review-pr or suggest-tests

#### C069: Plan around pieces that are already built (8 rows)

- line 2396: Built pieces step is skipped when the spec has no code behind it
- line 2397: Built pieces uses the same repo and branch test as tighten-spec: the spec's Match, `Synced at` or other line, never the open checkout or `repos.md`
- line 2399: A different open repo, an unlisted branch or a stub stops the read and names the right ones; the open tree is not read
- line 2400: Spec names no branch: stop and ask which branch has the code (options are the listed branches); the branch is not written onto the spec
- line 2401: A spec too thin for the read (partial, `done`, or `## In the code` without repo or paths) stops and names add-to-spec or existing-to-specs; no task is written
- line 2402: A built piece that already matches v0 is marked `already there`, is not a choice, and gets no rebuild task
- line 2405: Built piece choice C `Leave it`: no task; one `Left as committed: <piece>.` line under `## Left as committed`; a later run does not offer it again unless asked
- line 2406: A spec-versus-code disagreement is its own line with the same three choices, before any task; answers may be one line or a batch (`auth A, export C`); unanswered lines block writing

#### C070: Write `plan.md` and `tasks.md` with a trace, then recap (14 rows)

- line 2421: `plan.md` Files likely touched: real paths when a repo exists, else proposed paths marked `(proposed)`
- line 2423: `plan.md` Risks (one per kept-open question and stale finding), Out of scope (non-goals) and Left as committed
- line 2431: Rerun housekeeping (Risks wording for a merged PR, Trace shas, code-read header lines, stale Linter line, build-map refresh) is applied with no card and one line
- line 2432: Recap command `plan_check.py recap --root --branch <current branch> --facts <file> [--uncommitted <n>]` prints every recap line as-is; the agent adds no line and no second `Next`
- line 2433: Recap facts file JSON: `built_pieces` (piece, choice), `branch_read`, `security_unmapped`, `stale_checked`
- line 2436: Recap lines for each built piece with its choice, the branch read, verify notes with no kind, kept security checks with no task (must be none)
- line 2437: Recap lists kept-open questions parked as risks with their `Blocks:` lines, each approval item, and each stale research finding or that none was stale
- line 2438: Recap states that the named checks are gated by `/crav1-verify-build-against-spec`, which is not run here, and prints the linter line
- line 2439: Run next on a `spec/<slug>` branch: `Open the pull request, since this specify-only branch is not on the default branch yet:` above `/crav1-open-pr <slug>`
- line 2440: Run next on any other branch: `Review the plan, which is written and not reviewed yet:` above `/crav1-review-plan <slug>`; with no linter, build is not named
- line 2441: Uncommitted line is added when files changed and are not committed
- line 2442: Plan Constraints and Risks name the spec line by its label or first words and say only what the plan does about it; the plan lint flags a plan line that copies most of a spec constraint
- line 2444: Tasks carry `covers`, `checks` and `files`; only real waits; two kinds, build and guided manual steps
- line 2445: What-have-I-missed check before tasks are cut

#### C071: Choose the checks each task needs (11 rows)

- line 2458: No linter: stop before Build, the user adds one or chooses to go on without; nothing is installed; build commands are not named
- line 2459: Verify kinds always available: `unit`, `system`, `browser`, `integration` (only when an edge exists); a kind is one check or many, not one test per kind
- line 2460: Verify kinds only when needed: `contract`, `load` or `speed` (only with a spec-stated limit, quoted), `accessibility` (with a browser check), `ui`, `golden` or `property`
- line 2461: An algorithm in the spec gets several named checks including corner cases of stated behaviour
- line 2462: Touching behaviour that already works gets regression checks; two parts meeting get an integration check
- line 2463: Kept security checks (`docs/system/security.md`, a `## Security` section) map to a task or `covered by T#` on the Trace row; a clash with a non-goal goes to tighten-spec
- line 2464: A kept suggestion from suggest-tests that is already an acceptance line maps to a task and keeps its named kind; a line under `## Dismissed test suggestions` is not planned
- line 2465: Smoke after deploy, chaos and fuzzing for its own sake stay out; a property check for an algorithm stays
- line 2466: Prod verify rule: a prod check may only read (health, version, config, existence); a prod write is its own task marked `prod-write` with `owner:`, the user's yes and a Risks line naming its T#
- line 2467: `plan_check.py lint --root <spec-folder>` flags prod verify with a write, a prod-write task missing owner or Risks line, and ends with `Lint: N problems.`
- line 2468: Lint reads each `;` item and flags only a prod target that writes; `main.prod.bicepparam`, `PROD-like`, `unit`, `contract` and local compile items are never flagged; a manual prod task that drops or changes data needs `owner:` and a Risks line

#### C072: Record dependencies between tasks and pull requests (5 rows)

- line 2481: `plan_check.py order` flags a dependency loop and an `after:` that names no task, to be fixed before the recap
- line 2482: `plan_check.py order` prints the dependency waves, tasks whose wait is only inferred, and task lines with no verify kind or no `(spec: …)` mark
- line 2492: An `(after: T9)` that names no task is Blocked, `after: T9 names no task (recorded)`
- line 2503: The missing-mark check for `after PR N merges` skips a ticked task and a task whose own pull request is recorded merged; writing the marks leaves those lines alone
- line 2504: The mark card names which done tasks were skipped and which pull requests already merged (`Done, so not checked: …`)

#### C073: Say which tasks each open question holds (1 row)

- line 2545: Hold events with a scope (whole spec or a named part); a question with no hold blocks nothing

#### C074: Review a plan with an independent reviewer (19 rows)

- line 2557: Parent immediately starts the `crav1-plan-reviewer-agent` subagent in the foreground and never reviews in its own voice
- line 2558: Spec folder is the `@`-mentioned one, else the latest edited under `docs/specs/` (not `_template/`); several candidates ask which slug
- line 2561: A review packet written by the spec walk is passed when it exists; the subagent never reads `spec.md` whole and reads more only by line range or grep
- line 2562: Quick mode: the packet says so, only the packet's tasks are reviewed and at most 5 findings are given
- line 2563: Subagent follows the check rules in `crav1-plan-from-spec` `references/checks.md`, including Linter before Build
- line 2564: A stale research finding left out of Risks is a plan issue; stale research does not block the plan
- line 2565: A plan that never says whether the repo has a linter is incomplete; a plan that already says none is complete on that point and gets no `P#`
- line 2566: A piece marked `already there` or `left as committed` is not a missing task; a rebuild task for it is a finding
- line 2567: Signed-off UI: when the slice has `ui/`, the parent runs `ui_screens.py trace --root <spec-folder>` and passes its lines plus `ui/design.md` and `ui/experience.md`
- line 2568: UI plan findings: a signed-off check with no task, a task for a screen with no yes, a UI check with no `(verify: ui — …)` or `browser` kind, the mock under `ui/mock/` used as input; no screenshot or pixel comparison asked
- line 2569: Review shape: See, Scope drift, Task quality, Trace, Files, Risks, then numbered issues
- line 2570: Final section `Issues for /crav1-tighten-plan`: `P1`, `P2`... one finding each, quoting the line, tagged plan or spec; no single global patch recommendation
- line 2571: A spec-tagged finding is flagged as a spec defect and not pretended to be fixable in the plan; open product questions are flagged, not answered
- line 2575: Shows the subagent's review, then Run next with the label `Walk the plan findings, which aren't walked yet:` above `/crav1-tighten-plan <slug>`; spec-tagged findings are not named as a second step
- line 2576: Tighten is not started in the same turn unless the user already asked
- line 2577: When `## Linter` says none, Build commands are not named; the user decides to add one or go on without; nothing is installed
- line 2578: Writes no code, answers no product question, does not run `/crav1-review-pr`, does not commit
- line 2579: The plan review packet caps each spec section to the lines around the match and stays under 64 KB, with a section index instead of the text when it would be larger
- line 2580: The plan reviewer's reply ends with its findings, with no `Next:` line of its own; the review's Run next is the only one

#### C075: Walk plan findings one at a time (38 rows)

- line 2592: Spec folder is the `@`-mentioned one, else the latest edited under `docs/specs/`; several candidates ask which slug; needs `spec.md`, `plan.md`, `tasks.md` or stops at `/crav1-plan-from-spec`
- line 2593: Reads the three files, plus `diagrams.md`, `adr/`, `export/openspec/`, `docs/system/security.md` and a spec Security section when present
- line 2595: Issue list `P1`, `P2`... one plan or task defect each; fresh read adds only what the reviewer missed, starting from what `order` printed
- line 2596: Typical plan shapes: oversized task, missing verify kind or checks or `(spec:)`, algorithm without corner cases, no regression check, no integration check, unmapped security check, invented speed goal, smoke or chaos or test code, invented behaviour, trace gaps, wrong files, missing Linter, kept-open question treated as decided
- line 2597: Acceptance with no task is compared by meaning first: a reworded line a task already covers is a `fix-trace`, not a new task
- line 2598: Spec tag: the plan is fine or cannot be honest until `spec.md` changes; product behaviour is never written into the plan to fix it
- line 2600: Computed output rule: index, counts, waves, batch card, empty-queue `Next` and Reviewed line come from `plan_check.py`; stdout is printed as-is and no second `Next` line is written
- line 2601: `plan_check.py order --root <spec-folder>` prints dependency waves, loops, `after:` naming no task, inferred-only waits, task lines with no verify kind or no `(spec: …)`
- line 2602: Each problem `order` prints is a candidate `P#`; only the agent decides whether it is a real issue
- line 2603: `Branch loop:` line is a `P#` with the `fix-loop` option and its recommended fix, applied on the batch yes like a `fix-trace`
- line 2604: A line saying `after PR 87 merges` with no `(after: PR 87)` is a candidate `P#`; on yes `plan_check.py after-pr --root <spec-folder> --yes` writes the mark
- line 2605: `plan_check.py queue --items <file> --root <spec-folder>` prints the index (remaining `P#` titles, current marked, plan or spec) and the finding counts
- line 2606: `queue` flags `--went-on-without-linter` (chosen this turn) and `--uncommitted <n>` change the empty-queue ending
- line 2607: Items file is JSON, one object per `P#`: `id`, `issue`, `tag`, `status` (open, patched, dropped, kept, skipped), `kind` for a spec finding (defect or question), `options`, `recommendation`, `current`, `changes_tasks`, `housekeeping`
- line 2609: Answer by letter or a batch `P1 A, P3 C`; an issue already answered with a patch letter skips the menu; unmentioned issues stay for later
- line 2610: `suggest` (wording findings only): names the letter it would pick, re-offers the same letters with it first and `(Recommended)`, at most one alternate; never patches
- line 2611: No whole-review `apply-notes` option and no single "fix the whole review" menu
- line 2612: After a pick: patch only `plan.md` and `tasks.md`, never `spec.md`; recap Added, Removed, Still open; update `export/openspec/design.md` and `tasks.md` to match when tasks changed
- line 2613: `plan_check.py batch --items <file> [--title]` prints the findings table (Id, Issue, Options, Recommendation) and its `Card:` line together; no open plan `P#`, no card
- line 2614: `batch_offer.py --title ... --items <file>` builds the card line only from the table it just printed; no rows, no card
- line 2615: Batch card: `yes (Recommended)` applies every recommendation; free text hint `Type your changes, e.g. Retry path (P1) keep`; unmentioned items keep their recommendation
- line 2616: A batch card holds at most 8 findings; with more, the first 8 are printed and the rest named for the next card, paced as tighten-spec does
- line 2618: Plain card labels: `batch` maps catalog ids (`park-risk`, `add-regression`) to words; one background bullet per item above the card; a short question with an `On yes:` line
- line 2619: Housekeeping rows (trace rows for cited constraints, missing marks, merged-state wording, merged-PR risks, stale Linter line, build-map refresh) are applied with no card; `batch` prints `Applying with no card (housekeeping): P7 …`
- line 2620: `plan_check.py lint` runs before the review findings are walked; each `Prod verify:` line becomes a finding that moves the check to DEV or TEST and keeps only a read-only prod check
- line 2621: Moving a prod write into its own task changes tasks, so it gets its own card; a lint line judged false is dropped silently
- line 2622: `plan_check.py reviewed --root <spec-folder> --items <file> --write` lowers `P# open` on the `Reviewed:` line to the open plan `P#`s in the items file, keeping the date
- line 2623: `reviewed` never adds a `Reviewed:` line when there is none; housekeeping rows never count as open; a hand-counted `--open <n>` is not the path
- line 2624: Empty queue with an open spec defect: Run next `Fix the spec finding, which is a spec defect:` above `/crav1-tighten-spec <slug>`
- line 2625: Empty queue with an open spec question: Run next `Resolve the spec finding, which is an open question:` above `/crav1-resolve-open-questions <slug>`
- line 2626: A spec finding already patched, dropped or kept is settled and sends nobody back
- line 2627: Empty queue with a named linter or a chosen go-on: Run next `Check what can be built, since the plan issues are done:` above `/crav1-tasks-ready-to-build <slug>`, never `/crav1-build-tasks`
- line 2628: With uncommitted files that Run next first offers `Commit the <n> changed spec files:` above `/crav1-finalize-commit`
- line 2629: Empty queue with no linter and no go-on: `Nothing needed now.` and no Build command named; nothing is installed
- line 2630: Never edits `spec.md`, diagrams or ADRs; never writes application code; never resolves an open question by encoding an answer in a task
- line 2631: Does not start implementation in the chat unless asked after the issues; does not run `/crav1-review-pr`
- line 2632: The batch card's question names the findings (`apply both recommendations (P4 and P7)?`), options with capitalised labels, **Yes, apply both (Recommended)** first, then **Not now**
- line 2633: For a plan fix that adds, removes or reorders tasks, each choice is tried on a copy of `tasks.md`; a choice that makes branches wait for each other is left out with one `Branch loop:` line, and the card keeps at least two options

#### C076: Fix plan issues from a fixed catalog of patches (10 rows)

- line 2647: `add-cases`: several checks including corner cases for an algorithm the spec describes
- line 2648: `add-regression`: checks that would fail if behaviour that already works broke
- line 2649: `add-integration`: an integration test for the edge where two parts meet; a system test does not replace it
- line 2650: `cover-security`: maps a kept security check to a task or marks it `covered by T#`
- line 2651: `drop-scope`: removes the step or task that is not in the spec, or moves it to Out of scope
- line 2654: `retarget-files`: corrects Files likely touched, marking `(proposed)` when there is no repo
- line 2655: `name-linter`: searches the repo and names tool and command under `## Linter`, or writes that there is none; installs nothing
- line 2656: `park-risk`: removes a decision the plan took from a kept-open question out of tasks and lists it under Risks
- line 2658: `keep`: accepts the cost, no disk change
- line 2659: `ask`: at most 3 questions about this issue, no edits, retried next turn

#### C077: Walk a spec to ready-to-build, one step at a time (9 rows)

- line 2671: Start the walk with an optional playbook path (`docs/playbooks/<topic>.md` is accepted); no playbook skips step 1
- line 2672: Guided only: a headless or bot run stops before any step; there is no automatic mode
- line 2673: The walk never starts Build and never runs `/crav1-build-tasks`, `/crav1-build-walk`, `/crav1-build-features`, verify, or fix-build-gaps
- line 2674: `walk_progress.py start --root <folder-or-slug>`: resolve the spec (slug, title, playbook name), sync the specs repo, return resume and playbook status in one call
- line 2675: `start` returns `topics_line` once for findings that had no topic, after deriving and writing the topic
- line 2676: `start` and `resume` return `read`: the one reference the next step needs, so only that file is opened
- line 2679: Fetch the specs repo before any step; behind or diverged stops with Run next `git pull --no-rebase`
- line 2680: At the start: `code-drift` counts only commits the spec has not recorded and offers add-to-spec before the plan review
- line 2681: At the start: a signed-off UI screen with a material change since its yes is named in one line

#### C078: Run review, tighten, resolve, extras, UI and plan inside the walk (23 rows)

- line 2695: Step 3: tighten-spec one issue at a time; an issue that only repeats an open question goes to step 4 as `Left for /crav1-resolve-open-questions: I3, I10.`
- line 2696: Step 4: resolve-open-questions; nothing to settle is said in one line
- line 2697: One multi-select extras card after step 4, with `None, go to plan` always present, at most three extras
- line 2698: Extra: `/crav1-show-or-ask-open-questions` when a kept question is for someone else
- line 2699: Extra: `/crav1-review-security` when the spec touches trust, access, or personal data
- line 2700: Extra: `/crav1-model-data` when the spec is about stored data with no saved model
- line 2701: Extra: research helper (flag a question that needs a technology or scaling choice); no slash command
- line 2702: Extra: `/crav1-design-architecture` is named, not opened, when an architecture change is undecided
- line 2703: Extra: `/crav1-suggest-tests-for-code` when the spec names existing code and the acceptance lines name no checks
- line 2704: A finished extra is recorded as `- Extra: <name>` with the yes that ran it; earlier steps stay done
- line 2705: `cover --yes`: count a write made outside the walk as part of it, naming no extra
- line 2706: UI step before the plan: `ui_screens.py status` decides, then `/crav1-design-ui` runs inside the walk and records `- Extra: design-ui`
- line 2707: When the plan's UI gate has no signed-off screen the walk pauses with `Paused at plan-from-spec.` and names `/crav1-design-ui` and `/crav1-record-approval`
- line 2708: Step 5: plan-from-spec writes `plan.md`, `tasks.md`, and an `## Approval needed` item; the walk writes none of them
- line 2709: After the plan, `unlinked` lists kept-open questions with no `Blocks:` line; none says so and records the plan step
- line 2710: Card `Set which tasks each kept-open question holds`: `one batch` (Recommended) or `one by one`
- line 2711: The batch writes `Blocks: T#`, `Blocks: none (reason)`, or `Blocks: whole slice` and the matching Risk wording (`kept open; blocks T2, T4 until resolved.`)
- line 2712: Step 6, spec behind the code: one add-to-spec card before the plan review, from a `code-drift` recheck
- line 2713: `review-packet`: scoped plan-reviewer input (changed tasks, their spec sections by line range, Risks) written outside the repo; `quick` for a small delta
- line 2714: Step 6: review-plan then tighten-plan; review writes the `Reviewed:` line, the open count comes from `plan_check.py open-count`
- line 2715: Tighten-plan batch card with a findings table printed first; never the words `table above` without the table
- line 2716: Cards describe a change as proposed (`would update the plan's Risks`) and say it was done only after the yes
- line 2717: Plan-from-spec housekeeping (Risks wording, Trace shas, header lines) applied with no card and one summary line

#### C079: Send a plan finding back to the spec and continue (8 rows)

- line 2730: `spec-finding` picks the owner skill: `--kind code-drift` goes to add-to-spec, `--kind spec-text` to tighten-spec, unclear stays tighten-spec
- line 2731: `spec-finding` already fixed: re-reads `spec.md` and `Synced at:` lines and records `already-done` with no card
- line 2732: `spec-finding --kind stale-wording`: leftover wording is patched through `stale_state_lines.py` after a short card, not a full jump back
- line 2733: `spec-finding` same-or-new card for a close reword (`same recorded finding` or `this is new`); `--match-key`, `--new`, `--topic`
- line 2734: `spec-finding --notes-only` and `--no-scope-drift`: a notes-only patch with no scope drift covers the plan steps
- line 2736: A jump back records `- Jump-back: P#` (Result jumped, `Continue:`, `Key:`, `Topic:`, `Alias:`); a return records `- Open point: P#`
- line 2737: After a jump back: rerun plan-from-spec for the changed parts, review, tighten, then the ready check, with no pause
- line 2738: The walk edits no spec, plan, or tasks file on a jump back and never writes `Reviewed:` or `verify.md`

#### C080: Record each walk step and reopen only what changed (18 rows)

- line 2751: The save rides on the step's last yes; a step with no card gets one fallback card `Save it` or `Not now`
- line 2752: Result words: `done`, `nothing-to-do` (keeps an earlier done), `skipped`, `applied`, `reapplied`, `ready`, `ready-partial`, `not-ready`
- line 2753: A step with nothing to do says so in one line and records `nothing-to-do` with its versions
- line 2755: Progress marks do not count: checkbox, `(PR n)`, `(PR n, merged)`, a trailing `(done)` or `merged`, and line endings
- line 2759: `## Match`, `## In the code`, `## Trace`, a `Synced at:` line or section, `## Approval needed`, and an already answered question reopen nothing (`restamp_only`)
- line 2760: A plan or tasks change reopens the plan review and ready check; a `verify.md` change reopens nothing
- line 2761: Reopen card per reopened step: plain question, `nothing new` or `rerun`, `card` token, never folded into another card
- line 2762: `clear --step <id> --card <token> --yes` refreshes one reopened step; without the token it refuses with `ask the reopen card first`; `still-reopened` when nothing cleared
- line 2763: `readiness --covered <step>`: a reopen caused only by a fact this walk just recorded gets no card, `auto_clear` and one line
- line 2764: `readiness --stale-seen` (or a `Stale since` research line dated on or after the last walk Done) makes reopen cards recommend `rerun`
- line 2768: `branch-status` writes a `## Branch runs` line per whole-branch run; `resume` returns `branch_runs`; a file with only those lines is not a paused walk
- line 2769: Paused: `Paused at <step>.` then Run next with the continue command, `continues from <step>`, and `Uncommitted:`
- line 2773: The tasks stamp ignores a `(live yes: …)` note, as it ignores a checkbox and `(PR n)`; one function owns what the stamp ignores
- line 2774: Tighten-plan refreshes the walk's tasks fingerprint when it finishes (`walk_progress.py tasks-stamp`); ticks and live-yes notes leave it, a real task change moves it
- line 2775: The kit's own writes to `tasks.md` (guided-steps block, ticks, claim markers) do not reopen the plan review; a real edit to a task's text, order or size does, and the reason names the tasks
- line 2776: Every way out of a tighten-plan run that patched `plan.md` or `tasks.md`, a stop part-way included, refreshes both fingerprints of the walk's plan review step
- line 2777: A `(PR n, merged)` or `merged` mark in the `Branches` paragraph of `tasks.md` is ignored by the fingerprint, as on task lines and Match `Branch:` lines
- line 2778: A reopened step's card recommends Redo only when something besides the reopen keeps the slice from being ready, or the walk saw something stale; otherwise it recommends keeping the step

#### C081: End the spec walk with the ready check (22 rows)

- line 2790: Reopened steps found by the stamps block ready; 2.0 only names them under `compare-1x`
- line 2791: Ready check: `readiness --root <folder>` builds the rows from the spec folder; `--json <file>` takes a rows file
- line 2792: Ready check output modes: brief (default), `--full` JSON, `--text` reply only
- line 2793: `--write-map` writes `build-map.md` during the ready check
- line 2794: `--user` and `--branch`: whose claim counts as yours, and only on the branch being walked
- line 2796: `ready-partial` result is not a `not-ready` mark and the walk records `Result: ready-partial`
- line 2798: A held task with a whole-slice question reads `Holds the whole slice.`
- line 2799: Print the script's `reply` word for word, with `Source:`, `Build map:` and the zoom lines, once, never the raw output
- line 2800: `question_aliases`: `Same question: "<text>" kept as "<matched>". Say this is new to split it.` and `--new-question <key>`
- line 2801: A reopened step blocks ready, except resolve-open-questions alone when something can start, and the ready check's own old record
- line 2802: Not-ready while tasks can start: Run next names the first real step (`T5 waits until the reopened /crav1-tighten-plan step finishes:`), `because`
- line 2803: `Not ready: T12 is blocked (<reason>). T3 and T4 can start once that is cleared.` line (`hard_hit`)
- line 2804: Jump-back offer only on rows with `can_jump_back`: jump back (Recommended), `nothing new`, or stop
- line 2805: Only waiting rows and not-ready: no jump back, `Waiting: <n> tasks wait on open questions (<who>).` and `/crav1-show-or-ask-open-questions <slug>`
- line 2806: `Resume the walk when the answers from person A and the project team arrive:` only when held questions exist; a repeated question reads `same question as T26`
- line 2807: Record after the ready check: `Result: ready`, `ready-partial`, or `not-ready` with `Verify version:`, one `record` call
- line 2808: `record_unchanged` skips the card and the write; `record_quiet` (`Recorded: not-ready (was ready-partial).`) records with no card
- line 2810: `Continue the build walk on <branch>:` Run next when a branch run in `walk-progress.md` is unmerged and its log is not at `comment`, `wait-merge`, or `merge-pr`
- line 2811: Label `Commit the updated build map:` when the only uncommitted file is `build-map.md`; `Uncommitted:` line when `walk-progress.md` is not committed
- line 2813: `unlinked --root`: list kept-open questions with no `Blocks:` line; writes nothing
- line 2815: `pr-author --root --pr --name --branch` and `code-repo --root --pr --repo --branch` record answers in the PR's build-progress file
- line 2816: Shared ending and fetch wrappers `walk_ending.py` and `repo_sync.py` in this skill

#### C082: Check which tasks are ready to build and name the next step (26 rows)

- line 2828: Run with no word: the brief reply (header, counts row, `Result:`, ending, `Source:`, `Build map:`)
- line 2829: `full` word: long form with per-task lists and the Order line
- line 2830: `build-map` word: show only the short map summary (each wave, its Overlap lines)
- line 2832: Scope by a loose name: hyphen and space forms (`orders 1.0`), playbook basename, spec title, work-item name, or an ordered token subsequence (`cc 1.0`)
- line 2833: Several scope matches: list them and stop; no match: list the nearest slugs
- line 2834: No slug: check every folder under `docs/specs/` that has `tasks.md`, skipping `_template`
- line 2836: Fetch the specs repo first; behind or diverged stops with Run next `git pull --no-rebase`; ahead adds a push Waiting line; offline is said once
- line 2837: Run next: one block per ready branch (bold branch, plan-step sentence, open tasks in walk order, `Run the whole branch:`, `Run only T#, the first task:`, or `Run T#:` for one task, `---` between blocks)
- line 2839: Not-ready ending starts with the first real next step; question blocks the first task names `/crav1-resolve-open-questions <slug>`
- line 2840: Only Needs verify left: Run next `/crav1-verify-build-against-spec <slug>`; nothing left to build or verify: `nothing needed now.` with no Run next block
- line 2841: Held block: each held task on its own line under its branch, wave shown, question cut to its first sentence (about 100 characters)
- line 2842: `Waiting: <n> tasks wait on open questions (<who>)` and the open-questions entry `/crav1-show-or-ask-open-questions <slug>`
- line 2843: `**Catch up first**` block leads Run next: verify.md behind tasks.md, with `/crav1-verify-build-against-spec <slug>`
- line 2844: Orphan verify.md row (a T# not in `tasks.md`) and a specs repo ahead of origin (`Push the specs repo (<n> commits ahead):`, `git push`) join the Catch up first block
- line 2845: A built task whose verify failed: `T6 failed verify: <reason>.` with `Fix T6:` and `/crav1-fix-build-gaps <slug> T6`, reason cut to about 200 characters
- line 2846: A stale `Next:` line in `verify.md` is stale only for a ticked task whose row is not current; a fresh verify is never behind
- line 2847: Work item line: task states in Azure Boards are not read here; `/crav1-ado-sync` brings them back
- line 2848: Shared ending builder `walk_ending.py --json` (also `--verify`) used by the ready check and the walks
- line 2849: `run_ending.py guard`: check an ending against the Run next rules before printing
- line 2850: Fetch wrapper `repo_sync.py status --repo <specs-repo>`
- line 2851: When the specs repo is behind only with other slices' commits, the ready check pulls them and says one line; a stopped ready check prints no counts row of zeros
- line 2852: A waiting line names the task's own pull request, or its branch with `(no pull request yet)`, and never a pull request already recorded as merged
- line 2853: Held entries show the task id and a short title; the full text stays in `tasks.md`; plural verbs for several tasks
- line 2854: The ready check lists a branch only when it has a task that can start; your own built branch with an open pull request is a Waiting line with its number
- line 2855: Held lists only branches with nothing to run; a branch with a block in Run next shows its waiting tasks' reasons there, including an open question and who has it
- line 2856: When the plan review reopens, Run next names the full walk `/crav1-tighten-and-plan-ready-to-build <slug>`, never standalone `/crav1-tighten-plan`

#### C083: Decide each task's state and the ready result (3 rows)

- line 2878: `task_state.py clean-name`: drop a leading word like `Admin` and a trailing `(...)` tag from owner names
- line 2879: `task_state.py commit-check`: finalize-commit decision for a task recorded merged but not ticked
- line 2883: `task_invariants.py` checker: counts add up, a Blocked row is named, a ticked task is never ready, merge list order, deadlock Blocked, no `Next:` line, clean owner names, offered walk tasks can start (I1 to I8)

#### C084: Know which pull requests must merge, and in what order (13 rows)

- line 2902: Merge list: `Merge these PRs, in this order:` with owner and what each merge ticks; a PR whose branch has a task waiting on another PR reads `not ready to merge: T46 waits on T8 (PR 73)`
- line 2903: `Merge your PRs 71 and 73 first:` and `Ask the PR owners to merge, in this order:` Run next leads
- line 2904: Host lookup: ask `gh` or `az` whether a waiting pull request merged and record the merge in build-progress
- line 2905: A pull request closed without merging: `Waiting: PR <n> was closed without merging; its tasks are not done.`
- line 2906: Repo first: `code repo not recorded` card, offer `docs/system/repos.md` rows, `walk_progress.py code-repo --repo` writes `Code repo:`
- line 2907: Owner of a pull request from the host, recorded as `PR author:` (`walk_progress.py pr-author`)
- line 2908: Owner question offering known names (claims, PR notes, build-progress, question waiters) and `Don't know`; the answer goes to the right build-progress file by branch
- line 2909: Host not reached: reason and fix under Catch up first (`az login`, `az extension add --name azure-devops`), `host_unread`, `ask_first`
- line 2910: The walk and PR skills record a merged pull request and its owner as events; the ready check reads them and does no host lookup of its own
- line 2911: Opt-in live host lookup for the ready check (`gh`, `az`), only when chosen: the live result shows in that run and is flagged when it differs from the recorded events; nothing is written
- line 2912: A met wait (its pull request or branch already merged) does not hold the task, and the ready check offers on a yes card to clear the stale wait (`walk_progress.py clear-wait`)
- line 2913: An `(after: <branch>)` wait counts as merged without `--code-repo`; the repo is found on its own, and you are asked only when no repo has that branch
- line 2914: A walk record's pull request comes only from its own fields (a `PR:` line or a step result), never a task title; asking the walk about one task holds it on an open pull request exactly as the ready check does, and a disagreement names the record

#### C085: Draw the build map of branches and waves (14 rows)

- line 2926: `open-map` word: open the map as a zoomable page in the browser (`open_build_map.py`, vendored Mermaid and marked, `--no-open`); the reply offers it under `Build map:` as `Zoom the map in your browser:`
- line 2927: `export-map` word: write one offline HTML file with the libraries inlined, in Downloads, never inside the repo (`--out` there is refused)
- line 2929: Map groups tasks onto branches: `(map:)`, then `(branch:)`, then a Branches paragraph name, then a `feat/…` name in the sentence, then the plan step name
- line 2931: Map fallbacks: plan with no steps, or steps that name no task, gives one branch per task, with a note in the file
- line 2932: Open task is never placed under a branch git proves merged or a done sibling's branch
- line 2933: Map row has five fields: Branch, Tasks (nested `T#` plus short name), Waits for, Question, Ready now
- line 2934: Tasks field takes the short name from the `task: T# <title>` line in `work-item.md`
- line 2935: Done task stays struck through with `✓ done (PR n)`; a fully done wave folds into `<details>`; wave headings read `N branches, M can start now, K done`
- line 2936: Mermaid flowchart with waves as subgraphs; box colours green, amber, red, blue with a legend
- line 2937: `Overlap:` line under a wave for two branches sharing a `(spec: …)` requirement or a backtick path
- line 2938: `build_map.py` options: `--chat`, `--stdout`, `--root` with `--scope` for several slices
- line 2939: `build_map.py --recommend T#`: the branch to build a task on, with `source:`, `from:`, `because:`, `checkout:` lines; checked in the task's code repo (repo prefix, Match `Branch: <repo>`, `Repo:` line, `--code-repo`)
- line 2940: A build-map rewrite that changed only generated text is put back, so there is nothing to commit
- line 2941: When `build-map.md` exists, writing an `(after: PR N)` mark rebuilds it, and so do the plan-from-spec recap and the end of tighten-plan when a plan edit changed an `(after: …)` mark

#### C086: Pick a spec and the tasks to build, and set up the run (6 rows)

- line 2959: Choice word `new-branch` creates `feat/<slug>` from the into branch; without it a headless run on a base branch stops before code
- line 2960: A headless run with a missing choice stops and names `one-task`, `range`, `all-tasks`
- line 2961: A picked task blocked by a cycle or an `(after:)` naming no task: say why, ask build anyway or pick another
- line 2964: Persist the commit style once: `onward` or `log-onward` writes the rule file; an existing rule is used without asking
- line 2965: Style question only when no rule exists, and this turn is style only; workers never ask style
- line 2970: Range and `T1, T2, T5` queues: inclusive ids that exist, in dependency order; ticked skipped; unknown ids listed; empty queue stops

#### C087: Build each task in its own worker (20 rows)

- line 2986: Each task runs in its own `crav1-build-task-agent` worker; the parent chat never implements or commits
- line 2987: Worker gate: stop on an unanswered parked risk question, a spec non-goal, or a playbook-only workspace
- line 2988: Worker restates the task in one sentence, writes the named tests first, changes only files this task needs
- line 2989: Worker runs the live-host refresh and the dependency preflight before verify; skipped tests are not a pass
- line 2990: Pass: tick `[x]` in `tasks.md` (and `export/openspec/tasks.md` when present); fail: leave `[ ]`, recap, no silent next task
- line 2991: Linter rule: keep the plan's named linter green; a plan `## Linter` saying none stops code until the user chooses
- line 2992: Host-setup task: write the script, show commands, run `apply` only on the user's own yes, tick only when `check` prints `ok`
- line 2993: Worker never edits `spec.md`; a wrong spec stops with `/crav1-tighten-spec`
- line 2994: Loop-commit after each phase using the persisted style and no commit menu; clean tree skips; never pushes
- line 2995: Worker returns a STATUS block: `done`, `blocked`, `needs_yes`, `permission_refused`, `needs_fix`, `needs_ready`, `needs_dependency`, `failed`
- line 2996: `needs_fix`: ask `fix` or `stop`; `fix` relaunches the same task with `resume: fix`
- line 2997: `needs_ready`: ask the user to refresh the live host, then `ready` or `stop`
- line 2998: `needs_dependency`: show the `BLOCKER:` line, ask `start`, `skip`, or `stop`; headless uses the two-pass questions file
- line 2999: `permission_refused`: a recorded yes that the permission check refused is not a missing yes; `permission_block.py` prints the lines
- line 3000: `sh_eol.py` notes a new `.sh` file without `eol=lf`; accept runs `resume: eol` and adds only `*.sh text eol=lf`
- line 3001: Batch runs one worker at a time with a short board (queued, running, done, blocked)
- line 3002: Batch ends at the first `blocked` or `failed` task; a task is skipped only when the user says skip
- line 3003: After one task: `T#` done or blocked, files changed, verify command and result, one labelled Run next entry
- line 3004: After the batch: TL;DR of done, blocked, not started, and commits; one sentence that the slice is demoable when all selected are done
- line 3005: Ending names `/crav1-open-pr` with a reason, or the update-PR wording when a pull request is open; never runs it; the walk suppresses it

#### C088: Build several specs in a row on one board (21 rows)

- line 3018: Queue from named or comma-separated slugs, or every ready slug in `docs/specs/` order when none or "all"
- line 3019: A ready slug has `spec.md`, `plan.md`, `tasks.md` and an open `- [ ]` row, and is not `_template/` or `docs/system/`
- line 3020: Spec files must exist on the default branch; a slug only on `spec/<slug>` or a dirty tree is skipped with a reason
- line 3022: Zero slugs stops; exactly one slug stops and names `/crav1-build-tasks`; unknown names are listed and skipped
- line 3023: Overlap warning from the union of `Files likely touched`; the queue still runs in order unless the user says drop or skip
- line 3024: Persist the commit style once for the whole board
- line 3025: Starting the board is consent to `feat/<slug>` per slug; one `continue` or `stop` confirm when on the default or an unrelated branch
- line 3027: Switch to a slug: checkout existing `feat/<slug>`, else `git switch -c feat/<slug>` from the into branch, never from the previous feature
- line 3028: A failed checkout blocks that slug and the next starts only if the user skips
- line 3029: Board table of slug, branch, T#s, status with `queued`, `running`, `needs_fix`, `needs_ready`, `needs_dependency`, `done`, `blocked`, `skipped`
- line 3030: A finished slug with unmerged work branches shows `done (2 branches not merged)`; a shared branch counts once; report only
- line 3031: Per slug, run the build-tasks task loop in dependency order with the held-task gate before each task
- line 3032: `needs_fix`: ask `fix`, `skip-slug`, or `stop`
- line 3033: `needs_ready`: ask the user to refresh the host, then `ready`, `skip-slug`, or `stop`
- line 3034: `needs_dependency`: show the blocker and ask `start`, `skip`, `skip-slug`, or `stop`
- line 3035: `blocked` or `failed` ends the board; a blocked slug is skipped only with `skip-slug`
- line 3036: Choice word `skip-slug` marks the slug skipped and moves to the next
- line 3037: Choice word `stop` ends the board
- line 3038: After the board: TL;DR of done, blocked, skipped, not started, branch tips left on, and commits
- line 3039: Ending names `/crav1-open-pr` with a reason, one pull request per `feat/<slug>`; no push or pull request here
- line 3040: Serial only: never two workers, never parallel worktrees, no product edits or commits in the parent chat

#### C089: Keep implementation code off base branches (18 rows)

- line 3052: On `spec/<anything>` stop with no workers and follow Build on a spec-only branch
- line 3053: Dirty tree (except `agent-tools/`) means no checkout; on a base offer to carry changes with `git switch -c`; never stash
- line 3054: On `spec/<slug>` stop with no worker and follow Build on a spec-only branch
- line 3055: Base guard: the worker returns `blocked` with `on base branch <b>` before any edit or commit on a base
- line 3056: A recommended branch that is a base branch is `blocked: branch X is a base branch`; another repo's name is blocked with `belongs to <repo>`
- line 3057: Build prompt: `Create feat/<slug> from <into> (Recommended)`, `Use an existing branch`, `Stop`; no Stay on a base; no `spec/` offer
- line 3058: On a non-base branch (`chore/x`, detached HEAD) the build prompt adds `Stay on <current>`
- line 3059: Implementation code is never written or committed on a base branch; spec and doc writes and the specs repo are exempt
- line 3060: Base set: `Merges into`, default, `main`, `master`, `develop`, `development`, `dev`, `integration`, `release/*`; work-branch prefixes include `hotfix/`
- line 3061: Existing `feat/<slug>` is offered as `Check out feat/<slug>`; `/crav1-fix-build-gaps` offers `fix/<slug>`; on `release/<x>` creates `fix/<slug>` and writes `(into release/<x>)`
- line 3062: `Use an existing branch` lists branches outside the base set, spec branches first; a typed base name is refused, a missing name is created from the into branch
- line 3063: A picked branch the spec does not list is written to the Match `Branch:` list with `(into <into>)`, uncommitted
- line 3064: Creating from a base: `git switch -c` carries uncommitted changes only when HEAD is the into branch, else needs a clean tree; never stashes or sends a dirty base tree to commit
- line 3065: Headless on a base branch stops with `Stopped: on base branch <b>`; the word `new-branch` answers with option 1
- line 3066: Worker checks before its first edit and every commit; returns `STATUS: blocked` on a base branch
- line 3067: Task on a base branch is `blocked: branch X is a base branch`, no switch
- line 3068: Implementation code is never written or committed on a base branch; offer a work branch, never Stay
- line 3069: Specs and docs, and the specs repo, are exempt from the base-branch rule

#### C090: Pick the right branch for each task (18 rows)

- line 3081: Task branches inside a slug follow `build_map.py --recommend T#`; `(map:)` beats `(branch:)`; switch on a clean tree
- line 3082: Task-branch cases: merged or deleted not used, a base is `blocked`, a name that exists nowhere gets the task-branch card once, another repo is blocked
- line 3083: Branch question is its own card; a typed branch name is the answer; the permissions card comes after
- line 3084: `ask_order.py branch` and `ask_order.py permissions` say `ok` or `re-ask` so an answer on the wrong card is asked again
- line 3085: Task branch is the first line of `build_map.py --recommend T#`; the task line beats the plan step; a different pick is written `(map: <picked>)`
- line 3086: Task branch only on origin is checked out with no card; a merged or deleted branch is not offered
- line 3087: A range or all run is consent to each task's recommended branch; switch only on a clean tree, a dirty tree stops before the switch
- line 3088: Branch offer through `build_map.py --recommend`; a merged or deleted branch is never offered
- line 3089: A task-line branch that exists only on origin, or heads an open pull request, is checked out with no card (`checkout:` line)
- line 3090: Task prompt: first option is the branch `build_map.py --recommend T#` prints, with a source description and a `because:` sentence
- line 3091: Recommended-name order: task line `(map:)`, then `(branch:)`, then a `feat/…` name in the sentence, then `committed later on`, then the plan step, then a new name
- line 3092: `from <base>` after a task-line branch names the base to create from
- line 3093: A merged or deleted branch is not offered; a remote-only branch or open-PR head is checked out with no card (`checkout: <name>`)
- line 3094: Branch checked in the code repo (repo prefix, Match `Branch:` repo, `Repo:` line, sibling checkout); another repo's branch is not built here
- line 3095: Missing sub-branch offered as `Create <name> from <spec branch> (Recommended)`; `(into …)` written after the yes
- line 3096: A pick other than the recommended name writes `(map: <picked>)` on the task in `tasks.md`, uncommitted
- line 3097: A range or all-tasks run switches to each task's recommended branch without asking when it exists; `new-branch` only leaves the base
- line 3098: A missing or `continue` / `click` / `stop` answer on the branch card is asked again via `ask_order.py`

#### C091: Walk one task or a whole branch, with choice words and resume (11 rows)

- line 3110: `/crav1-build-walk` with no branch lists each ready branch as its own Run next entry
- line 3111: Slug, `T#`, or branch argument picks task mode, branch mode, or a pick (`branch_run.py parse`)
- line 3114: A headless or bot run stops before any step and names the valid words
- line 3116: Choice word `stop` writes nothing further and still offers the settle-and-push card
- line 3117: `next --task T#` decides `start` or `cannot-start` from the same answer the ready check uses
- line 3119: `next --root --branch` builds the walk state from files: phase, owner, pull request, task names, Uncommitted line
- line 3120: `next --json` accepts task strings or `{id, title}` objects; `T3` and `3` are the same; bad input returns `{"ok": false, "code", "line"}`
- line 3121: Task name in labels is the first outcome sentence, at most 120 characters, without `fix/x from develop` or parenthesised marks
- line 3122: Cannot-start card for a named task (held, claimed, or not in `tasks.md`): `check-ready` or `stop`
- line 3123: `walk_progress.py readiness --branch` gives what can start on that branch and a lead line about it alone
- line 3124: A build walk starts with one command that reads only the spec folder and lists the reference files this run needs now, each with its first step, and the rest with when they are read

#### C092: Keep the specs repo and code branch caught up during a walk (13 rows)

- line 3136: Fetch the specs repo before reading; behind or diverged stops with `git pull --no-rebase` as Run next
- line 3137: Ahead, no upstream, offline, or no git repo: say it once and continue from the local copy
- line 3138: Code-branch check before the build: behind origin offers `fast-forward` or `stop`; diverged stops
- line 3139: Local base branch behind origin: card `Update local develop` fast-forwards locally, pushes nothing
- line 3140: Check whether the branch is really behind its base before saying so; not behind skips to the merge
- line 3141: A pull request merged outside the walk: read its state from the host and offer one `record-merge` card
- line 3142: Merge-base step: `yes` runs `git merge <base>`, never a rebase; a branch not behind records `nothing-to-do`
- line 3143: Settle-and-push card at the end or on `stop`: one yes commits the walk's files and pushes the specs repo
- line 3144: Files the walk did not write are listed and left uncommitted (`repo_sync.py settle --written`)
- line 3146: When the specs repo is behind only with commits to other slices, the walk pulls them (`git pull --no-rebase`) and says one line of what came in; it stops only for changes to this slice
- line 3147: `/crav1-build-walk merge-base <branch>` shows the incoming commits; one yes merges the base in with a merge commit, runs the plan's `Checks:` line (`skip-checks` leaves it out), stops before the push when a check fails, pushes, records the step and offers to switch back
- line 3149: `repo_sync.py code-behind --branch` compares the named branch
- line 3150: A walk branch behind its base merges the base in, never a rebase, before the walk opens its pull request, and checks again before the merge when the base moved

#### C093: Step the walk through commit, pull request, merge and tick (13 rows)

- line 3168: Phase `wait-verify`: a merged task with open verify checks is only a Waiting line naming the checks
- line 3169: `progress init` writes the header: walk, slice, branch, owner, tasks, cut from, merge list
- line 3170: `progress record` adds steps with `Done`, `Result`, and normalized stamps; several steps, `--pr`, and `build T47` for a second task are accepted
- line 3171: A `nothing-to-do`, `skipped`, or `not needed` result moves the walk on like `done`
- line 3172: `progress start-task` claims an open task on a waiting branch, adds it to the header, records `start T#`
- line 3173: `progress record-merge` writes a `merge-pr` step for a merge made outside the walk
- line 3174: Recording a step commits `build-progress/<branch>.md` after yes, in the step's own commit when it has one
- line 3175: `resolve-stamps` settles a progress-file merge conflict when every hunk is only hash lines
- line 3176: Older progress files that record a second task only in the result are read the same way and fixed on the next write
- line 3181: `record` refreshes the `## Run` section in place and keeps the header and every `- Step:` block
- line 3182: The record commit holds only the progress file, this branch's status line in `walk-progress.md` and this task's verify row; other uncommitted or staged edits stay out
- line 3184: Recording a merge also writes `(PR n, merged)` on the spec's Match `Branch:` line and that branch's task lines, from the record alone; nothing in the `Branches` paragraph, a second run writes nothing, nothing reopens
- line 3186: Merge ticks only what belongs to the merge, with a safety-net tick of finished but unticked tasks

#### C094: Build on another person's branch (10 rows)

- line 3198: Choice word `switch` builds on the other person's branch in other-owner mode
- line 3199: Choice word `own` keeps the branch as ours and does not switch
- line 3200: Choice word `edit-description` lets the run change another owner's pull request description
- line 3201: Read the pull request author and commit authors; an unnamed current user is not a switch (`build_walk.py owner`)
- line 3202: Other-owner card: one sentence naming the owner, then `switch`, `own`, or `stop`
- line 3203: Other-owner mode never opens a pull request, merges the base in, or merges or completes the pull request
- line 3204: Other-owner push gets one pull request comment after `yes`; the description stays unless `edit-description`
- line 3205: Other-owner ticks wait until their pull request merges, with a plain Waiting line
- line 3206: Take-in task on another person's branch may merge the base with its own yes (`git merge --no-ff`), then suite, push, one comment
- line 3207: Other-owner verify row after a push is `Implemented, verified, tick pending`, never `Not implemented`

#### C095: Claim tasks so two people do not build the same one (16 rows)

- line 3224: A claim older than three days or `Claim max age: N days` warns and names `release-claim`, never cleared on its own
- line 3225: Claim clears when the branch is merged or ticked, on `stop` when done, or on `release-claim`; a mid-walk stop keeps it
- line 3226: `claims.py prune` clears finished claims with no card and prints `Cleared N finished claims`
- line 3227: `claims.py preserve` keeps claimed task lines as written; `--approved T#` keeps one edit the user saw on a card
- line 3228: Claims prune after a confirmed merge clears finished claims silently (`claims.py prune`)
- line 3229: A task listed in `claims.md` as `In progress:` is left unchanged (no renumber, reorder, rewrite, removal)
- line 3230: `claims.py preserve --before <old> --after tasks.md --root <spec-folder> --write [--approved <T#>]` keeps those lines and says once which claimed tasks were kept
- line 3234: A claim older than three days or the file's `Claim max age:` gets a warning and is never cleared on its own
- line 3235: `Continue the build walk on <branch>:` only when the walk's claim user matches the current user; another user's walk is a Waiting line
- line 3236: Claimed tasks in `claims.md` are left unchanged: no renumber, reorder, rewrite, or removal
- line 3237: After writing `tasks.md`, `claims.py preserve --before --after --write [--approved T#]` keeps claims and says once which were kept
- line 3238: A claim older than three days gets a warning and is never cleared on its own
- line 3239: At the start: `claims.py prune` clears claims whose tasks are ticked or whose branch merged and says one summary line
- line 3240: A claimed `In progress:` task line in `tasks.md` is left unchanged; `claims.py preserve --before --after --root --write [--approved <T#>]` keeps it and says once which were kept
- line 3243: A claim that is verified and only waits for its merge gets one short line instead of the over-3-days warning
- line 3244: A claim older than three days whose branch walk waits for its merge, or was stopped before merge with its pull request open, is not called stale; the ready check says it waits for that pull request

#### C096: Run every open task on a branch in one go (14 rows)

- line 3256: Whole-branch start card: `Build every open task on <branch>, in this order?` with `yes` and `stop`
- line 3257: Stacking: a task needing unmerged code is cut from that branch (`Cut from:`) and an ordered merge list is shown
- line 3259: Whole-branch `start --yes` writes one claim line for every task, the `## Run` section, and the branch's `walk-progress.md` line, then commits and pushes
- line 3260: Before each task: fetch and merge origin in when behind, never rebase; a conflict is a stop
- line 3261: `guard` before each task stops when someone else claimed or changed one of the run's tasks
- line 3262: `after` decides fix, continue, or stop; a fair try is three attempts
- line 3263: `record` writes the built task, commits progress, claims, `walk-progress.md` and `verify.md` in one specs commit, pushes both repos
- line 3264: One progress line per task such as `T9 done, tests green, starting T10`, and a fresh-session hint every N tasks (default 3)
- line 3266: Real stops of a branch run: tests or lint red after a fair try, out-of-scope change, rejected push, sync conflict
- line 3267: A branch run always stops before the pull request merge; the merge is the next run through the merge card
- line 3269: After the last task, open or update the pull request through the open-pr skill under the start yes
- line 3270: `walk-progress.md` keeps one `- Branch run:` line per branch (`running`, `stopped at T#`, `stopped before merge`, `merged`) via `branch_run.py status`
- line 3271: `branch_run.py ending` reads the progress file and prints `Before the merge:` notes from `--note`
- line 3272: A late record does not turn a branch line that says `stopped before merge, PR open`, or `merged`, back into running; the branch's line goes in the same commit as the progress update

#### C097: Run a live task only after a recorded yes (3 rows)

- line 3286: An unapproved Approval needed item holds a Runs-live task; Run next is the draft request or the record command
- line 3287: An `Approved:` line clears the hold but never replaces the user's own live yes
- line 3288: A recorded live yes that the assistant's permission check refused is not a missing yes; print the `permission_block.py` lines

#### C098: End a walk with Run next and Waiting lines (16 rows)

- line 3304: Ending is the script's `ending` as-is: Run next first, then Built and Left, Waiting, Uncommitted, no `Next:` line
- line 3305: Run next label follows the step the branch is on (`Merge PR 71 for T5:`, `Tick T5, now that PR 71 is merged:`)
- line 3306: One lead sentence before Run next, such as `T5 is pushed to PR 71 and waits for its merge.`
- line 3308: In `wait-merge` the current branch is not a Run next entry; other ready branches are
- line 3310: Each other ready branch is its own Run next block, with the next task and the whole-branch entry
- line 3311: `**Catch up first**` block leads Run next when the specs repo is ahead or behind
- line 3312: With no work branch left, Run next is `/crav1-verify-build-against-spec`
- line 3313: Pausing prints `Paused at <step>.` then the settle card and the ending
- line 3314: Walk prints its own ending and suppresses the step skill's Next, such as `/crav1-open-pr` after a commit
- line 3315: The lead line puts the verb with the task list (`PR 5 is open for T21 and T19`)
- line 3316: The walk ending names where the run stands now, never an earlier task or old stop text; after a merge it names the tick; task text cut at 120 characters, each task once
- line 3317: When the walk wrote files it did not commit (progress files, `Synced at`, the pull request note), one card offers to commit them
- line 3318: An ending calls a task done only when it is ticked; a built and merged task waiting on its tick is named as waiting, with the check it waits on
- line 3319: The walk's `Written:` line says from git whether the run's commits are pushed or local and which files are uncommitted, and lists every task the run ticked, manual tasks too
- line 3320: `Written:` and `Uncommitted:` are read from each repo when the ending runs (`--code-repo` adds the code repo, `--written` only for what git cannot see), one short group per repo, the repo named first
- line 3321: A walk stopped before the merge states the pull request once (`Merge pull request N into <base>, after your yes:`)

#### C099: Verify a build against its spec, task by task (3 rows)

- line 3334: Read only `spec.md`, `plan.md`, `tasks.md`, the previous `verify.md`, a named reference, and the tests the plan names
- line 3342: Status `Claimed done, unverified`, including a ticked task whose `(branch: X)` is not checked out
- line 3356: Hard rules: no new acceptance, no pass without evidence, no spec edit to match code, no app scaffold, no review-pr or fix-bug run

#### C100: Prepare the live host and test dependencies before verifying (4 rows)

- line 3380: A worker runs only the tests that do not need the missing dependency and never waits on a full run
- line 3381: Headless two-pass questions file and a `BLOCKER:` line at the top of the summary
- line 3382: A test skipped for a missing dependency blocks `verified` unless the user chose skip; then `Skipped tests` lists it with the date
- line 3383: A skip message in test output that the preflight missed is treated the same and the dependency is named in `verify.md`

#### C101: Reply after verify with the next step (5 rows)

- line 3395: Brief chat reply from `walk_ending.py --verify <state file>`: Result line, changed-since-last-verify lines, Run next, report path
- line 3396: Reply state fields: `steps`, `plan_notes`, `waiting`, `full`, `walk`
- line 3397: `**Catch up first**` block for an uncommitted `verify.md` or a plan note, with commit and push entries
- line 3400: Next step, acceptance with no task: `Plan a task for A3:` with `/crav1-plan-from-spec <slug>`
- line 3401: Next step, acceptance that should not stay: `/crav1-tighten-spec <slug>`, never a hand edit

#### C102: Run an exploratory test of a built slice (15 rows)

- line 3419: No build, or nothing to open, run or click: stops, writes nothing, does not start Build or name a lane
- line 3420: Slice choice: the named `docs/specs/<slug>/`, the only built slice, or options only (slug and title) when several are built
- line 3421: Reads `spec.md`, `plan.md`, `tasks.md` to know the slice and keep the plan's checks out of the file
- line 3422: Does not run, copy or mark pass or fail the checks the plan already named
- line 3423: Pass one: use the slice once, each step following what the last action showed; counts every action
- line 3424: A bug found in pass one is written before the next action
- line 3425: Pass two: no longer careful, does not replay pass one or the plan's checks; each action follows what is on screen or the last response
- line 3426: Pass two adds randomness: double-click, hover back and forth, repeating an action, reusing the same control; screen-only ones skipped for non-screen slices
- line 3427: Pass two length is the pass-one action count; user never sets a clock, minutes or timer
- line 3428: Stop named `matched the first pass` when the action count is reached
- line 3429: Stop named `the user said stop` when the user stops sooner; pass two is skipped if said in pass one; written bugs stay
- line 3430: Bug record: what broke, what was done, what the last action showed, which pass; written when it happens
- line 3432: No bug writes `Bugs: none` and still writes the stop
- line 3434: Bugs are not sent to `/crav1-fix-bug` unless the user says so in that turn; then `/crav1-fix-bug` rules apply for that bug without starting its lane
- line 3435: Output block: slice, file written, stop name, bugs written or `Bugs: none`; ending `Run next: nothing needed now.` plus Uncommitted line

#### C103: Fix verify gaps one at a time with the smallest fix (6 rows)

- line 3450: `verify.md` missing and no live gap named: stop with Run next `Check the build against the spec:` and the verify command
- line 3462: Verify the fix in the same turn: live-host refresh, dependency preflight, rerun the same evidence, rerun repo tests
- line 3467: Short chat reply: one lead sentence with before and after, tests, files changed, remaining `F#` ids
- line 3468: Ending: `**Catch up first**` for an uncommitted or unpushed fix with `/crav1-finalize-commit` and `/crav1-open-pr pr<n>`
- line 3469: Ending: `Fix the next gap:` when the queue has an id, else `Check the fix against the spec:` with the verify command
- line 3470: Hard rules: spec frozen, one item per turn unless a shared cause is named, no success without rerunning the evidence, no fix-bug run

#### C104: Classify a real bug and name its lane (6 rows)

- line 3485: Not started automatically: spark, ideas, bundle, existing, specify, plan and verify do not run it, and other skills do not run it
- line 3487: Work counts as shipping when the user says it shipped, it is in production, or the failure is on the default branch after the change merged
- line 3503: Runs no other kit skill and does not open their files; a refusal because a skill is command-only is expected
- line 3504: Run next for a spec miss: reason `the bug is a spec miss` above `/crav1-tighten-spec`
- line 3507: Run next for a host setting: reason `the bug is a host setting` above `/crav1-host-setup`; not a real bug ends with `Run next: nothing needed now.`
- line 3513: Nominations as events and one shared root-cause page, used by fix-bug, fix-item, PR review and review findings that are bugs

#### C105: Draft a commit message in the house style (6 rows)

- line 3528: Choice word `commit-now` (or `commit` typed in the invocation): draft, show, then commit with no choice question
- line 3529: Choice word `commit-push`: commit, then one plain `git push` after the fetch check says nothing was lost; no force push
- line 3530: Choice word `pull`: fetch, then the pull path or the nothing-lost check, with no commit first
- line 3534: CRAV1 style: one-line sentence-case Summary starting with a verb, `(T#)` when a task row completes, no Conventional Commits
- line 3535: CRAV1 style Description: hyphen bullets starting with a verb, no file list, no work-item mention in the body
- line 3546: Commit style is a setting in `.crav1/settings.json`, house style by default

#### C106: Commit and push safely, then name the next step (6 rows)

- line 3558: Choice word `new-branch` answers the base-branch prompt by creating `feat/<slug>` from the into branch
- line 3559: Commit staged files; an empty index asks whether to `git add` the intended set, never build output
- line 3560: Commit with Summary as subject and Description as body; add no trailer; compare `git log -1` with the draft; show hash and status
- line 3561: A failed commit shows the error, keeps the blocks, offers the choices again, and has no Run next
- line 3564: Base-branch card options: create `feat/<slug>` from into, use an existing branch, typed branch name, `stop`; `release/<x>` gives `fix/<slug>`
- line 3565: Changes move over with `git switch -c` from the into branch; otherwise only when git keeps them; never stash

#### C107: Mention the work item in a commit message (9 rows)

- line 3587: Slug comes from `feat/<slug>` or `spec/<slug>`, else the one spec folder in the commit; otherwise no mention
- line 3589: Several Feature lines and no matching slice: `work_item_pick.py` asks one card, up to 4 options plus a typed Other and `No mention`
- line 3590: Task lines in `work-item.md` add a task mention only when exactly one task is clearly implemented; unclear asks `Feature only`
- line 3591: Work-item lines honour the `(ADO: org/project)` home of the code repo
- line 3592: No-mention hints after the blocks: optional-file hint on Azure Repos, no usable line, mixed remotes; a missing file never blocks
- line 3593: Work-item offer for new spec folders on Azure Repos: one optional card, an id typed writes `work-item.md`, skip writes nothing
- line 3594: The work item mention follows Task, then Feature, then Spec: the Feature on every commit plus the task's own item; it asks only when ambiguous and remembers the answer (`Work item answer:` in the progress file)
- line 3595: `work_item_pick.py --remember` with `--task` saves the pick and uses it in the same call
- line 3596: Commits in the specs repo mention the work item in the style `work-item.md` and the specs repo use (for example `AB#52`), never a guessed `#52`; a bare id with no clear host gets no mention

#### C109: Draft a pull request from the spec, tasks and verify report (7 rows)

- line 3628: Runs only when the user invoked it or clearly asked to open a PR; other skills may only name it
- line 3633: Pre-draft checks: not a git repo, detached HEAD, dirty tree (points to `/crav1-finalize-commit`), no commits ahead, no local head, head is the base
- line 3634: Ambiguous base or head makes that turn the question only: no title, body or push menu
- line 3635: No remote or several: asks which, or drafts and stops with no push claim
- line 3641: Missing rollback on an infra, pipeline or PROD change is said in chat only, not in the body
- line 3642: Draft shown first with base, head, remote, title, body; then a card with `push` first, `open`, `stop`; edits redraft and re-offer
- line 3647: What-have-I-missed points are told to the user and never added to the pull request text

#### C110: Push and open the pull request, or update the existing one (10 rows)

- line 3666: Azure DevOps 4,000-character guard: `pr_common.py fit` shortens task lines and adds `Task lines were shortened to fit.`
- line 3669: Existing PR for head and base: no second PR; shows PR number, author, URL and the commits added since the description
- line 3670: Existing PR choices `update`, `comment`, `push-only`, `stop`, ordered by whether the PR is yours
- line 3671: Someone else's up-to-date PR: stops after one host read and names `/crav1-pr-status pr<n>`
- line 3672: Update description: rewrites to format B, keeps human edits, shows the full text and a `Changed:` list
- line 3673: Add as comment: one opening line, link-first bullets at the new head, tool-neutral wording
- line 3674: Post card `Post this comment on PR <n>?` with `Post it (Recommended)`; typed changes redraft; a yes before a redraft does not count
- line 3675: Posts the description with `gh pr edit` or `az repos pr update`, the comment with `gh pr comment` or an Azure DevOps thread; never edits title, reviewers or state
- line 3676: One-thread reply card on an existing PR review comment: `Post your reply in thread <n> and set it to resolved?`
- line 3680: Hard rules: no commit, stash, checkout or new branch; no repo settings; no reviewers or auto-complete; not run from the build worker

#### C111: Read a pull request's threads and report where it stands (32 rows)

- line 3692: Runs when this turn names a PR; with none named and one open PR on the current branch, uses it and says so; else asks
- line 3693: PR reference words `pr<n>`, `pr <n>`, `#<n>`, `pr <repo> <n>`, URL; bare number resolved from kit records first
- line 3695: Mode picked from signed-in user vs PR author (GitHub login, Azure DevOps unique name, PAT fallback); guessed without asking when unreadable
- line 3696: Mode changes who is "you", what is listed first, what is drafted, which status changes are offered, and the readiness rule
- line 3697: `since-last` prints only what changed since your last run; with no Read line prints everything and says so
- line 3698: `since-last` lists new pushes, new or edited comments, new threads, changed statuses, Order and Ready changes; nothing new prints `Nothing new since your last run` and `Run next: nothing needed now.`
- line 3700: Reads every thread with every comment, pushes with their commits and changed files, and the signed-in user; skips system and bot threads
- line 3702: Six point statuses: `done <sha>`, `agreed`, `declined`, `open`, `waiting on <name>`, `needs <name>`
- line 3703: Last relevant reply decides the status unless a later push settles it; unclear text stays `open` with the words quoted
- line 3704: Never guess `done`: needs a commit after the request that changed the anchored lines; moved lines followed by text
- line 3705: Changed but not clearly as asked stays `agreed` with `changed in <sha>, check it`
- line 3708: Flags: `resolved, code unchanged`, `done, thread still active`, `outdated` anchor
- line 3709: Reads the PR description: format B task lines are the tasks carried; format A Merge order, Questions and Not in this PR sections still read
- line 3710: `Order` lines come from the ready check merge list and `build-progress/`, else `Order: not known from the kit's records.`
- line 3711: Open spec questions holding a task this PR carries become points tagged `asked; from spec <date>`
- line 3712: Spec and decision candidates tagged `to spec` or `to decision`; chosen by `pr_common.py candidates`
- line 3713: Candidates are only named: `/crav1-add-to-spec pr<n> candidates`, never run or asked
- line 3715: Output order: heading, Verdict line, waiting on you, other points by status, flags, candidates, follow-ups, order, drafted replies, run ending, Ready, record line; local files named as a code span with the repo first, never a link or absolute path
- line 3716: Verdict line with counts in a fixed order, points waiting on you first, and a ready or not-ready tail
- line 3717: `Ready: yes \| no \| merged` with the reasons (open points, agreed not done, resolved flag, unmerged earlier PR, draft, conflicts, failing check)
- line 3718: Drafted replies in first person, one per thread waiting on you, each with its thread link; messages to others are never sent
- line 3720: First Run next names `/crav1-review-pr fix` when threads wait on the author, from `fix_review.py suggest`
- line 3721: One closing prompt per run, asked before the ending; signed out asks the sign-in question; headless lists offers as text
- line 3722: Thread status cards: `Set thread <n> back to active?` and `Set thread <n> to fixed?`, one thread per yes
- line 3723: Reply and status in one card: `Post your reply in thread <n> and set it to fixed?` with Post and set fixed, Post only, Leave it
- line 3724: GitHub reply card resolves the thread (`gh_threads.py reply --resolve`)
- line 3726: Writes the PR record: Points, `Order`, your `Read` line, `Ready`, `State`; no yes needed; never deletes a Point
- line 3730: Hard rules: never posts, votes, approves or resolves without that thread's yes; no code edits; no rebase advice
- line 3732: Points marked `to spec` get **Add these N points to the spec?**; on yes the kit writes them and tags each Point `in spec <slug> <date>`
- line 3733: Pull request status replies show the exact text before a post
- line 3735: A reply drafted for other people drops task ids, verify rows, ticks, specs commits and other kit bookkeeping, and keeps what was checked, run results, what changed and links; the check runs before the card
- line 3736: Thread status recorded as `thread.recorded` events

#### C112: Pick and read a pull request to review (15 rows)

- line 3750: A URL or `<repo> <n>` must match this remote, a workspace folder, or a `repos.md` row, else stops
- line 3751: A bare number resolves from kit records first (`pr_common.py resolve`), `ask` lists candidates
- line 3752: With no record and no code checkout, a bare number checks the code repos in `repos.md` read-only
- line 3753: Unknown PR or host ends with Run next naming `/crav1-review-pr <pull request URL>`, never a CLI install hint
- line 3757: Plain `/crav1-review-pr <pr>` is a re-review when the PR note already holds an earlier review
- line 3759: `fix` and `fix <pr>` work threads waiting on the author; no number uses the one open PR on the current branch
- line 3761: `comment-posted` runs only the record step, no review
- line 3763: Pick the host read path: `gh` first, then `az`, else say it cannot read the PR
- line 3765: GitHub not signed in: stop, say `gh` is not authenticated, do not use `az`; read uses `gh pr view`, `gh pr diff`, `gh pr checks`
- line 3766: Azure DevOps read: `az repos pr show` and `policy list` with `--detect false`, status `active`, no login or token; diff by fetch and `git diff <target>...<source>`, no checkout
- line 3767: Azure DevOps PR in another repo: diff from a sibling checkout, asks for the path, or stops headless
- line 3768: Compares branch copies on disk with the PR's source and target commits; Fetch card offers fetch, use disk, or stop
- line 3770: Reads spec, plan and tasks from the PR head, found via head name, body link, `Synced at`, Match `Branch:` or task branch; also the PR body, `verify.md` quote and linter state
- line 3771: Specs repo vs code repo: same repo, both open, run from specs repo, or sibling specs repo found from the code repo; several spec repos ask or stop headless
- line 3776: Outside the kit walks Spec, Body, Linter, Secret only; never reports a missing `verify.md` or plan; ends naming `/crav1-refresh-system-notes` for after the merge

#### C113: Review a pull request against its spec, plan and verify report (10 rows)

- line 3788: First section: Spec, Plan, Verify, Body and Linter checks, one finding each (`F1`, lane, ship, fix or drop)
- line 3790: Body check: format B body compared task by task, older format A bullet by bullet
- line 3793: Seven fixed check lines on every run: spec and plan, tests, secrets, infra access per environment, environment parity, spec wording a bug touches, merge order
- line 3794: Merge-order check reads other open branches, the ready check merge block and `build-progress/`, else says the kit has none
- line 3796: A choice the description calls deliberate is not raised as a fault unless the repo contradicts it; "might like" items go to follow-ups
- line 3799: Paste-ready comment layout: opening line, Blockers, Bugs, Tests to add, Question(s), link-first bullets, one soft fix each; nothing to say gives Approve and one plain line
- line 3801: Host link forms for file line, range, branch and PR overview; percent-encoding; links on the source branch head
- line 3802: Merge-order point phrased as a question; behind or conflicting branches advise merging the base in, never rebase
- line 3805: Run next suggests `/crav1-review-pr fix` first when `fix_review.py suggest` says threads wait on the author
- line 3806: Never edits code, spec, plan, tasks or verify.md, never runs tests, never installs a linter, no checkout, commit, push or branch; never run from open-pr, merge-pr, spark, specify, plan or verify

#### C114: Post a review and record what was posted (5 rows)

- line 3822: Vote follows the verdict (Request changes or Wait for author, Comment or Approve with suggestions, Approve); never Reject
- line 3824: After posting, compares the posted text with the draft (`ado_threads.py compare`) and saves what the host returned
- line 3826: Never resolves a thread without a yes; after a re-review offers to resolve threads now fixed
- line 3828: Re-review confirm card shows every text then `Post it` or `Do not post`; a typed change redrafts it
- line 3841: Never post a point already raised in existing comments or reviews

#### C115: Re-review only what changed since the last review (6 rows)

- line 3853: Re-review reads only commits since the recorded SHA, plus old files that use the changed names, then a clash pass; merges of the target or `develop` into the branch are left out
- line 3855: Earlier points marked `done <sha>` only when an own commit touched the anchor, else `check it` or still open
- line 3856: Re-review recomputes every link line from the current head, never from older drafts
- line 3857: Re-review reply starts `Re-review at <sha>` with `### Since last time`, replies in the old open thread, never edits the old comment
- line 3860: A re-review that finds no new problem and has no question posts no comment and only sets your vote (Approve, or Approve with suggestions for small nits); a still-open earlier finding leaves the vote
- line 3864: A person is named only as the host shows them; a handle is added only for that same person, and the other reviewer's case says `another reviewer`

#### C116: Work review threads waiting on the author (10 rows)

- line 3876: `fix`: `fix_review.py plan` gives one row per thread (`fix`, `skip`, `pushback`, `decision`) with a why
- line 3878: `fix` row: each `fix` thread is its own commit on the PR head branch, with a test commit when one was asked, then runs the project tests
- line 3880: `pushback` row: a wrong, out-of-scope, left-out, or already-done comment gets a reasoned disagreement, not a code change
- line 3881: `decision` row hands off to `/crav1-add-to-spec pr<n> candidates` or is named as an open question; no spec edit
- line 3882: `fix` reply drafts name the fixing commit (fix) or none (pushback); kit-neutral; edit by typing, e.g. drop the second line
- line 3883: `fix` reply posts only after a yes on the latest text, inside the existing thread, one card per thread
- line 3885: `fix` push asks once after commits, never forces, a rejected push is fixed by merging the remote in
- line 3886: `gh_threads.py` replies in a GitHub review thread, optionally resolves it, and posts an inline comment
- line 3887: In author mode, `fix_review.py suggest` counts a Point that is `agreed` and not yet `done` as waiting on you, on both the `--note` and `--threads` path; callers pass `--role`
- line 3888: An agreed point that is also a spec or decision candidate makes Run next name `/crav1-add-to-spec pr<n> candidates` first, then `/crav1-review-pr fix pr<n>`

#### C117: Merge a named pull request with a merge commit (16 rows)

- line 3901: Runs only when this turn explicitly asks to merge a named PR; open-pr, build loops, review-pr or an earlier turn is not the ask
- line 3903: Bare number resolved from kit records (`pr_common.py resolve`); a URL for another repo stops naming both
- line 3906: Host order: GitHub `gh`, then Azure DevOps `az`, then printed commands; never claims a merge without a returned merge commit hash
- line 3908: Azure DevOps host detection from URL shapes (https, ssh, visualstudio) and `--org --id --detect false` calls
- line 3909: Draft PR: marks it ready first (`gh pr ready`, or `az repos pr update --draft false`), then re-reads checks before merging
- line 3910: GitHub gate: `mergeStateStatus` CLEAN, review decision, required checks passed; `UNSTABLE` is not a pass; read with `gh pr view` fields and `gh pr checks`
- line 3911: Azure DevOps gate: `mergeStatus` succeeded, required reviewer votes, blocking policies approved or not applicable
- line 3912: Refuses when a blocking Azure DevOps policy forbids no-fast-forward or requires squash, naming the policy
- line 3914: Behind or conflicting branch: one line says merge the base into the branch, push, then ask again; never a rebase
- line 3917: Pre-merge show block: title, source to target, strategy line, `Branch:` line
- line 3918: Names a deploy side effect only when `pipeline_trigger.py check` finds a trigger covering the base
- line 3920: Source branch kept when it is a stacked base, a base branch (`main`, `develop`, `release/*`, `Merges into`), `keep-branch`, or the list could not be read
- line 3922: A non-zero exit from `gh` after the merge is checked against PR state before calling it failed
- line 3924: Azure DevOps two-parent check with `git rev-list`, commits API fallback; null `parents` on the PR is not proof
- line 3927: Auth notes: no `az login`, no token; `AZURE_DEVOPS_EXT_PAT` route for keyring crash and `TF400813`
- line 3929: `pr_common.py checks` reads Azure DevOps text safely when it comes as cp1252

#### C118: Tidy up after a merge (5 rows)

- line 3941: After the merge reports hash, title, source to target and strategy
- line 3943: Verifies the branch is really gone with `git ls-remote`, deletes the local branch with `git branch -d` on Azure DevOps
- line 3947: After a merge, `pipeline_run.py` checks that the pipeline started a run for the merge commit, matching by commit and queue time; a run not started yet or an unreadable host is never a failed check
- line 3948: `pipeline_run.py watch` stops on a stage's display name; `approvals` says before any approval card when you are not on the stage's approver list
- line 3949: `pipeline_run.py history` filters a run list by commit and/or queue time around the event, sorts by queue time and lists every match, for Azure Pipelines and GitHub Actions; the `--top 1` read is gone

#### C119: Choose a Boards sync and find where work items go (9 rows)

- line 3962: Opening card chooses one of five syncs; skipped when the message already says which (for example "read back the tasks")
- line 3963: Choice words `suggest-features`, `push-features`, `push-tasks`, `pull-tasks`, `pull-spec-changes` for bots; missing choice in a headless run stops and lists them
- line 3964: Skips retired specs and `Moved:` pointers; push branches skip a parked spec and say `skipped: <slug> (parked)`; pull branches still read it; notes waiting on a spec are read as notes
- line 3966: Failure card `Retry` or `Skip`; skip stops the command and says the calls did not run; never installs, logs in or configures
- line 3967: Work item home per repo from the `Work items go to` column; empty cell asked once per repo, never for the specs repo
- line 3968: Home card: suggested project, other readable projects, `Same for all <N> new repos`, or typed `ADO: <org>/<project>`; written right after the answer; a headless run uses the two-pass questions file
- line 3969: A `Jira:` home is reserved and reported as not supported yet
- line 3970: Comment post body goes through a temp file deleted after the call, with no path or kit name in the text
- line 3971: Older id lines without an `(ADO: ...)` tag are read as the `marks.md` pair; the tag is added at the next write without asking

#### C120: Suggest Features from the specs, read-only (9 rows)

- line 3985: Reads landscape, repos, glossary, specs with plan, tasks and verify, research, sources, notes (including PR-note follow-up points) and each `work-item.md`
- line 3986: Stale research is shown as stale with the mark quoted and path named; the mark is never cleared
- line 3987: One candidate per dated milestone or slice; an undated spec with open work is one candidate
- line 3988: A spec with only open questions is one candidate marked `questions only (<slug>)` with the questions in the description
- line 3989: Items with no spec are candidates marked `no spec yet`; a note, source or research item cited by a spec belongs to that spec, and a note alone is not a candidate
- line 3990: A done or retired spec with nothing open is skipped; an unmerged work branch counts as open
- line 3991: Target date only when the docs state it, with file and heading; never inferred from sync, git or update dates
- line 3993: Output is a numbered table plus one block per row with fixed labels; dated rows first, undated in doc order unranked; open notes that informed nothing are listed after
- line 3994: Writes the list to a file only when asked, asking where when no path is named; empty list says so

#### C121: Push specs to Azure Boards as Features (9 rows)

- line 4006: A spec across several homes gets one Feature per home, each previewed and sent on its own yes
- line 4007: Cross-home Features are linked `Related` in the same org, or mentioned in plain text across orgs
- line 4008: Pick candidates on a card with real `All` and `None` options; only picked rows are previewed
- line 4009: Reads the Feature type's fields once; checks go to Acceptance Criteria when present, otherwise a numbered `Acceptance checks` list in the Description
- line 4010: Preview form: title, State New, default Area, value area Business, blank Iteration and Priority, target date, description, tags (slice name then code repos, never the specs repo)
- line 4011: Checks come only from the spec's acceptance checks; none are invented and tasks are not copied
- line 4014: Edits never happen in the preview; wording changes go through `crav1-add-to-spec` and the preview is rebuilt
- line 4017: After a create for a spec-less item adds a row to `## No spec yet in ADO` in `landscape.md` (placeholder row replaced); a later spec covering it takes the id by exact title match, several fits ask
- line 4018: Push-features report lists created and updated items, `repos.md` cells written, duplicate warning, and `Run next` push-tasks when the spec has tasks

#### C122: Push tasks to Azure Boards as child items (11 rows)

- line 4030: Push tasks: offers only specs whose `work-item.md` records a Feature id; a spec without one names push-features; several ids ask which Feature
- line 4031: Each task goes to its repo's home with the Feature of that home as parent; no Feature there stops that task
- line 4032: Task in several homes is asked: split through `crav1-add-to-spec` or pick one home; task with no clear repo suggests the main repo
- line 4033: Lists every task numbered `T<n>` with `Update #<id>` for sent ones; pick with `All` and `None`; no `tasks.md` stops naming plan-from-spec
- line 4034: Child type asked once per home with a recommendation from the requirement backlog level; saved as `Azure Boards task type (<project>)` in `marks.md`
- line 4035: Done state read from the `Completed` category and saved as `Azure Boards task done state (<project>)`; none found means only New is sent
- line 4036: Task preview form: home, type, parent, fuller title, State, tags, owner, description with blockers, verify line as acceptance; paths, spec references and kit names stripped
- line 4037: Kit sets only New and the done state; never Active, Resolved or Reason; a ticked box is created as done
- line 4038: State update table uses `tasks.md` git history to offer `State: <current> to <done>` or `Reopen`; unexplained differences show both sides as a conflict and ask
- line 4039: Create with parent link; a failed link says it was created without a parent and offers retry of the link only; an update whose parent points elsewhere asks
- line 4041: Push-tasks ending: `Run next: nothing needed now.`, names written files and the duplicate warning, never names pull-tasks

#### C123: Read Boards changes back into specs and tasks (13 rows)

- line 4053: Pull tasks: pick a named slug, `All`, or a spec with task lines; a spec without them names push-tasks
- line 4054: Reads each recorded task id in its own home; an id not found there is `moved or missing`; searching other projects needs a yes; no title matching
- line 4055: Children of the Feature with no task line are listed as new under the Feature
- line 4056: Shows only differences with date and who, or says the name is not in the history; a matching task says it matches
- line 4057: Keep or dismiss each difference in one batch call, `yes` keeps recommendations; dismissals are not stored; kept change goes through `crav1-add-to-spec` quoted `From ADO <date>. <who>.`
- line 4059: A new child is added as a task on yes with the next `T<n>` and a `work-item.md` line
- line 4060: Reply comment card `Post (Recommended)` or `Skip`, text editable; posts only on yes after stripping; no spec answer offers an open question
- line 4061: Pull spec changes: reads named ids, or every Feature id in `work-item.md` files and the `No spec yet` table; empty set stops, no title search
- line 4062: Reads State, Priority, Target Date, Iteration, Assigned To, comments and history (comments call uses api `7.1-preview`, never `.4`); compares them and the checks, read from Acceptance Criteria or the Description list by field presence, HTML stripped
- line 4063: A `no spec yet` Feature shows what Boards holds and suggests `crav1-spark-to-spec` (or ideas or bundle); no slug or spec is written
- line 4065: An answer given during the run goes into the spec first, quoted `From the user <date>. Answer to the ADO question.`, before any comment
- line 4066: Reply comment `Post comment on Feature <id>: <text>` card; posted only on yes; no spec answer offers an open question with the `From ADO` label
- line 4068: Work item comments show the exact text before a post

#### C124: Read a cloud host's resources, list and show only (14 rows)

- line 4081: Runs only when the user names the host in the message; the host is never guessed
- line 4082: No host named: stops and asks with a card `Azure`, `Google Cloud`, `AWS`, `I will name the host`
- line 4083: An environment word alone is not a host; stops and asks for the host
- line 4084: Host plus a non-prod word (for example Azure dev) says once the pass reads every non-prod environment
- line 4085: The user never picks dev or test or names the subscription, account or project
- line 4086: A host with no reader stops; GitHub, CI, Azure DevOps and Azure Pipelines are refused and not treated as Azure
- line 4087: Azure reader: lists resources with `az` for every visible subscription, no environment filter in the query
- line 4088: AWS reader: searches the account-wide aggregator view, groups and tags; one region is not the account
- line 4089: Google Cloud reader: asset search per visible project with paging, no environment query
- line 4090: AWS with no aggregator view stops and says the whole account cannot be read
- line 4091: Google Cloud project whose asset search cannot run stops the read; the project is not skipped or called empty
- line 4092: Missing CLI (`az`, `aws`, `gcloud`) stops before any list, names it and its install page; never installs
- line 4094: Both CLI and login missing names only the CLI
- line 4095: A failed resource list stops the read; a failed optional evidence command only removes that evidence

#### C125: Never read production data (13 rows)

- line 4110: Naming production, prod, or live stops the environment read
- line 4111: Production data is never read; pre-prod, shared-with-prod and prod-only resources are shape and connections only, after one yes
- line 4112: Naming production, prod or live stops the read and lists no resource, even beside a non-prod word
- line 4113: Group suggestion card: `Accept every suggestion`, `Accept none`, `I will edit this list`; accepted lines say `marked by the user, suggested by group`
- line 4114: A group is suggested only when every marked sibling agrees on one class; none on Google Cloud
- line 4115: Leftovers card for unmarked resources: `Leave every unmarked resource unread and continue`, `Stop the read`, `I'll mark these myself`
- line 4116: `I'll mark these myself` takes an environment per resource or per group and writes `marked by the user` lines
- line 4117: Stopping at leftovers skips shape, look inside and sections; already confirmed marks stay
- line 4118: One yes or no card for pre-prod, shared and prod-only together: read for shape and connections only
- line 4119: A no lists those resources as not read; a declined prod-only resource stays in Skipped
- line 4120: Shape means names, types, setting keys, routes, timers, links and secret names; values shown only for resource ids or hostnames
- line 4121: Shared line is labelled `shared with prod` and shows both sources
- line 4122: Prod-only line says `Seen in <host> prod.`, `prod only` and `Shape and connections only.`

#### C126: Mark which environment each resource belongs to (15 rows)

- line 4135: Environment marks line: four fields `resource \| group \| environment \| source` in `docs/environments/marks.md`
- line 4136: Environment words and aliases (dev, test, stage, uat, pre-prod, prod, live); `#` lines ignored
- line 4137: Who writes a mark: user group suggestion, user mark, confirmed pipeline stage; existing lines never rewritten
- line 4138: Azure Boards task type and done-state lines appended once per project
- line 4139: Marks come from name, group, tag, then a matching line in `docs/environments/marks.md`; neighbours and regions give none
- line 4141: `pre-prod` splits to the pair `pre` then `prod` and is pre-prod; `pre-production` and `prod-pre` are production
- line 4143: Across sources a resource is prod-only, shared with prod, pre-prod, taken or unmarked
- line 4144: Prod-only means only production marks and no non-prod twin; a similar name elsewhere is not a twin
- line 4145: AWS name is the ARN's last segment and the group is a resource group; Google Cloud has no group
- line 4146: Tags are fetched with a tags-only call when the list omits them; other properties of unmarked resources stay unread
- line 4147: Reads `marks.md` lines: four fields, blank and `#` lines ignored, unparsable or ambiguous lines listed as not used
- line 4148: Evidence 1: a connection from a taken resource (id, hostname, endpoint, VNet or subnet) marks an unmarked one
- line 4149: Evidence 2: deployment, stack or Deployment Manager name carrying an environment token
- line 4150: Evidence 3: Bicep, ARM or Terraform in a checked-out repo creating the resource per environment
- line 4151: Evidence is tried strongest first; a weaker kind saying production makes the resource shared; sources are cited on the line

#### C127: Look inside databases and storage for structure only (19 rows)

- line 4163: Look inside runs after the shape question and before sections; skipped when leftovers stopped the read
- line 4164: SQL and storage reader questions are asked together in one call; a no leaves the resource unopened
- line 4165: No clear database environment: says `There are no clear database environments.` and asks if environments share one database (`Yes`, `No`, `Not sure`)
- line 4166: Access check before the SQL question says login, network access and tool as present or missing, management plane only
- line 4167: SQL question: `Yes. Read schema, names, and structure.` or `No. Do not open the database.`
- line 4168: SQL scope covers Azure SQL family, Postgres, MySQL, RDS, Aurora and Cloud SQL; skips Cosmos, Spanner, DynamoDB and system databases
- line 4169: SQL metadata read: schemas, tables, views, columns, keys, procedures, functions, with fixed catalog queries only
- line 4170: SQL never reads a row, counts rows or prints procedure, trigger or job command text
- line 4171: SQL connects with existing identity only (`sqlcmd -G`, IAM token for `psql` and `mysql`); no password; tool missing is named
- line 4172: SQL jobs and triggers are connections (source, target, schedule) read from `msdb`, `cron.job` or MySQL events
- line 4173: Storage question: `Yes. Read structure only.` or `No. Do not open storage.`, after an access check of management and data plane
- line 4174: Storage structure: containers, shares, queues, tables, prefixes to depth 2 (max 100), access, lifecycle, versioning, soft delete
- line 4175: Storage never reads a blob or reports a file count or size; file entries are discarded
- line 4176: Azure storage uses login auth only, never key, SAS or connection string; a missing data-plane role is named
- line 4177: AWS S3 and Google Cloud bucket readers use bounded list calls; no queue, share or table is invented
- line 4178: Storage triggers (Event Grid, function blob trigger, Data Factory event, bucket notifications) are listed as connections
- line 4179: Production databases and storage are never opened, even after a prod-only yes; pre-prod and shared follow the earlier yes
- line 4180: Missing look-inside access stops that reader and names the gap; no tool install, login, role, firewall rule, SAS or key is created
- line 4181: Schema, table, container or prefix names show an environment only by whole-word token and are cited, never written to `marks.md`

#### C128: Confirm what the environment shows and hand it on (19 rows)

- line 4193: Sections shown in fixed order: Skipped, Seen, Links, System, Architecture, Match, Left out; every item listed
- line 4194: Skipped section lists every unread production resource with its mark; card `Keep every resource in this section skipped` or `Nothing was skipped`
- line 4195: Seen section cites resource id, name, group and sources with `Seen in <host> <environment>.`; card `These are seen in these environments`, `None of this section`
- line 4196: Links section shows only connections the environment shows (fields, triggers); card `The environment shows every connection in this section` or `No connection is shown`
- line 4197: Trigger definitions are shown without payload or secret; Azure kinds are Event Grid, function bindings, Data Factory, Logic App, Service Bus and Event Hub
- line 4198: AWS triggers are EventBridge rules, S3 notifications and Lambda event source mappings
- line 4199: Google Cloud triggers are Pub/Sub subscriptions, Scheduler jobs, Eventarc triggers and function event triggers
- line 4200: System, Architecture and Match sections each offer `Add every new line`, `Add none`, `I will edit this section`, with missing-folder, missing-file, no-slice and already-current variants
- line 4201: Left out section lists `docs/architecture/left-out.md` lines the environment now shows; card `Take every shown line off left-out.md`, `Take none off`
- line 4202: Every section's question is asked in one call, one question per section
- line 4203: `I will edit this section` waits for the edited section; struck lines stay out and added unread resources or links stay out
- line 4204: A fact already in its destination file is marked already written and not added again
- line 4206: System lines handed to `crav1-refresh-system-notes` after confirmation; writes nothing when `docs/system/` is missing
- line 4207: Architecture lines and left-out removals handed to `crav1-existing-to-specs`; spec never created from the environment
- line 4208: Match facts handed to `crav1-add-to-spec` only on a slice Match already owns; no slug created
- line 4209: Skill itself writes no `docs/system`, architecture spec, feature spec or `left-out.md`; facts are seen in an environment, not shown by code
- line 4210: Stop report lists host, reader, counts (seen, shape only, skipped, not read, connections, databases and storage opened) and files written
- line 4211: Declined prod-only counts in skipped and in not read; a production database left closed says not opened
- line 4212: Ending is `Run next: nothing needed now.` plus an Uncommitted line when a file changed; never commits or starts Specify, Plan or Build

#### C129: Map pipeline stages to environments, read-only (34 rows)

- line 4224: Later skill, not a starter option; cross-cutting and starts no lane
- line 4225: User names Azure DevOps, org and project; org and project may come from a `dev.azure.com` or `visualstudio.com` URL
- line 4226: Optional pipeline name reads that one pipeline; no name reads every pipeline in the project
- line 4227: No host named: card `Azure DevOps` or `I will name the host`; a host that is not Azure DevOps stops
- line 4228: Org missing stops with card `I will name the org`; never read from `az devops configure` or the git remote
- line 4229: Project missing: lists every project of the org as options plus `I will name the project`
- line 4230: A named pipeline that matches nothing lists every pipeline with its kind; a similar name is not a match; duplicates list with ids
- line 4231: CLI checks in order: `az` missing, `azure-devops` extension missing, no login, Azure DevOps rejects the login; never installs or logs in
- line 4232: Uses `az pipelines` and `az devops` list and show only, `--detect false` on every call; GET only for `devops invoke`
- line 4233: Never runs, queues, edits, approves or triggers a pipeline; never reads builds, logs, boards or artifacts
- line 4234: Reads YAML pipelines, classic release stages and classic build definitions; follows `template:` and `extends:` files only
- line 4235: A missing template means that part is not read and says so; no clone, no other repo files
- line 4237: Stage name gives the environment with the same whole-word table as `crav1-read-environment`; displayName first
- line 4238: Job or slot names are not the stage name; deployment job `environment:` that disagrees with the stage makes the resource unclear
- line 4239: Deploy tasks table maps `AzureWebApp`, `AzureFunctionApp`, ARM, container app, static web app and SQL dacpac inputs to resource, group and service connection
- line 4240: Marks only the resource a deploy step names; a group-only deploy marks nothing and is listed as context
- line 4241: Records the service connection's subscription id and name as item context, never a fifth marks field or secret
- line 4243: Inline script targets count only as plain values; `scriptPath` files and Bicep, ARM, Terraform files are not opened
- line 4244: Id and name are the same resource only on matching last segment and group; otherwise listed separately and not merged
- line 4245: Case One environment: one proposed line per stage, even when non-prod words differ
- line 4246: Case Shared: a resource deployed to non-prod and production stages gets one line per stage and no `shared` word
- line 4247: Case Unclear: stage without a token, disagreement or unresolved variable gets no proposed mark and a reason
- line 4248: Section cards `Append every proposed line in this section`, `Append none of this section`, `I will edit this section`, with empty-section variants
- line 4249: Unclear section card `Leave every resource in this section unmarked`; an unclear confirm writes no line
- line 4250: All sections shown together and asked in one call, one question per section
- line 4251: Appends `marks.md` lines `<resource> \| <group> \| <env> \| pipeline <name>, stage <stage>`; creates the file after the first confirmed line
- line 4252: Skips a line that already exists (same resource, same environment word); never rewrites an existing line
- line 4253: A disagreeing existing line is shown and kept; the append adds the new line and says the next read treats it as shared
- line 4254: Branches section proposes `promotion.md` lines from `trigger:` branch lists, stage `Build.SourceBranch` conditions, classic artifact filters and tag patterns
- line 4255: `promotion.md` line shape `<repo> \| <branch or tag pattern> \| <env> \| pipeline <name>, stage <stage>`; excluded branches and unresolved expressions get no line
- line 4256: Branches section cards `Append every proposed line` and `No pipeline names a branch`; file created only after a confirmed line
- line 4257: Writes nothing else: no `docs/system`, architecture spec, feature spec or `left-out.md`
- line 4258: Report lists org, project, pipelines read with kind, counts and whether `marks.md` and `promotion.md` changed
- line 4259: Ending names `/crav1-read-environment` with the reason that the pipeline read is not a host read, and does not run it; adds Uncommitted line

#### C130: Show how far a branch has been promoted through environments (12 rows)

- line 4272: Promotion lines in `docs/environments/promotion.md`: repo, branch pattern or tag, environment, source
- line 4273: Promotion chain (dev, test, stage, pre-prod, prod, `(after X)`) and the `Promotion:` status line; branch reach, never "deployed to"
- line 4274: Release branches and tags in promotion; `not back on <base>` for a release fix
- line 4275: Word `pipeline-runs` checks the latest Azure DevOps runs; headless without it says `Pipeline runs not checked`
- line 4276: Status `Promotion:` line from `docs/environments/promotion.md`, branch reach only
- line 4277: Choice word `pipeline-runs` (card Check pipeline runs / No) checks the latest Azure DevOps runs; headless says `Pipeline runs not checked`
- line 4279: `Promotion:` line per repo from `docs/environments/promotion.md`, with the optional pipeline-runs check
- line 4280: `pipeline-runs` word: run the promotion check against `docs/environments/promotion.md`
- line 4281: Promotion line from `docs/environments/promotion.md`
- line 4282: Choice word `pipeline-runs` runs the Azure DevOps pipeline-run check behind the Promotion line without asking
- line 4283: `Promotion:` line when `docs/environments/promotion.md` exists: branch reach per environment, unclear words, release fixes not back on base
- line 4284: Card `Also check the latest pipeline-runs?` when a pipeline-sourced line is behind; headless gives the git answer plus a hint

#### C131: Change a repo host setting through a checked-in script (28 rows)

- line 4296: Command-only `/crav1-host-setup` runs only when the turn names a setting; needs no spec; does not hunt for missing settings
- line 4297: Restates the ask in one line (setting, host, org or owner, project, repo, branch) from the message, `repos.md` or the git remote
- line 4298: Asks once, with options, only for what is missing; lists the fitting pipelines and asks rather than guessing one
- line 4299: Something the host reads from the repo (pipeline YAML, templates, infrastructure as code) is code; names the lane and stops
- line 4300: Move-to-spec question for several related settings: `spec` (Move it to a spec) or `here` (Do it here)
- line 4301: Reads the live setting first when signed in (`az account show`, `gh auth status`) and says what is there now
- line 4302: When the setting already matches, writes no `apply`, offers to commit only the `check` part, stops on no
- line 4303: Not signed in: drafts anyway, says the read was skipped, and does not apply
- line 4304: Settings table mapping each host setting to its `az` command or GitHub equivalent (build validation, reviewers, branch policies, environment checks, variable groups)
- line 4305: Checked-in script at `infra/ado/<name>.sh` or `infra/github/<name>.sh`: bash, `set -euo pipefail`, variables at the top, no secret values
- line 4306: A what and why comment above every command; text is kit-neutral (no specs, tasks or kit commands)
- line 4308: `check` part only reads and prints `ok: <setting>` or `missing: <setting> (<what differs>)`; exits non-zero on any missing
- line 4309: Manual steps are generated from the script's comments, one numbered step per command, and regenerated on change
- line 4310: Shows in order: scope line, script, manual steps, what changes for people, then the confirm card; a project-wide scope is bold
- line 4311: Confirm card: `yes (Recommended)` or typed changes on the card; no `Edits` option; nothing runs before yes
- line 4312: A typed answer redrafts the script and steps and shows all of it again until yes or stop; `stop` or `no` writes and runs nothing
- line 4313: Choice word `manual`: the user does the steps, and on done the skill runs `check` only
- line 4315: A headless run never applies: drafts, shows, stops with `Host setup not applied. Run it after a yes.`
- line 4316: On yes: guard the branch (offer a work branch such as `chore/<name>` on a base branch), write the script, run `apply`, then `check`
- line 4317: Done only when `check` reads every line `ok` from the live host; any `missing` is not done and offers a redraft
- line 4318: A permission or sign-in failure stops, names the missing permission or sign-in, and never retries another way
- line 4320: Commits only the script (and its generated steps) on the work branch with a short message naming the setting; never pushes
- line 4321: When a spec covers the setting, suggests `/crav1-add-to-spec` and does not edit the spec; does not post on a PR thread
- line 4322: No pipeline applies the script; the kit runs it
- line 4323: Output block: setting, scope and prior state; script path and manual steps; applied or not with each `check` line; commit or why none
- line 4324: Ending: Run next `/crav1-open-pr` with the reason that the script is on a work branch and not on a PR; names the thread when one asked; `Uncommitted:` if not committed
- line 4325: Plan route shares the same reference: a `(host setup)` task is written by plan, run after yes by build-tasks, counted verified only on a live `ok` by verify, and closes a PR point in pr-status as `done host`
- line 4326: Host setup is a build task kind: idempotent `apply` after a live yes, read-only `check` run by verify

#### C132: Answer kit questions from the local docs with a source (19 rows)

- line 4338: Kit update line `Kit update available: <installed> -> <latest>` once at the start, plus `/crav1-update-kit` in Run next
- line 4339: Router: reads only the one `branches/<mode>/BRANCH.md` picked by the word
- line 4340: No input shows a usage guide with one example per mode, then the route names from `workflow.yaml`
- line 4341: Skill name: purpose, when to use, reads, writes, steps before and after, what to run next, walkthrough
- line 4342: A merged skill's name also lists its choice words and notes that a word skips the question
- line 4345: A name that matches no skill says so and lists the closest names; no guessing
- line 4346: Concept mode answers from the kit glossary and concept pages, names writer and reader skills, else says the kit doesn't say
- line 4347: `list` shows every skill by lane and group in `skills.md` order, one line each, six starters marked
- line 4348: `list <lane>` (specify, plan, build, cross-cutting) shows that lane with its subagents; lanes must match guild routing
- line 4349: `compare A B` shows two skills side by side, then when to pick which; explain-this-code vs explain-existing-system line
- line 4351: A version outside the bundled newest 15 is answered from the last pointer line; never fetched
- line 4354: Answers stay at five lines plus Source; an action request gets one line `Run /crav1-<skill> <words>` with the reason
- line 4355: Pushback: re-read the cited file; keep, correct or say the kit doesn't say; a route change needs `workflow.yaml`
- line 4356: Newer-version notice once per chat from tag names only (`git ls-remote --tags`); names `/crav1-update-kit`, runs nothing
- line 4357: Local docs only: the docs folder is fixed per host; never fetch from GitHub, never search for the docs
- line 4358: Read order: `index.yaml` first, then only `reference/skills/<name>.md`; `skills.md` only for `list`; changelog only when asked
- line 4359: No kit docs installed: answer only from the skill files, say `crav1-docs/` is missing, never guess an order
- line 4360: Help opens with the answer, never with a line about which docs it used
- line 4362: Help ends with Run next, never a `Next:` line, then `Waiting:` and `Uncommitted:` only when they apply

#### C133: Say where a slice is on its route and what runs next (10 rows)

- line 4375: `next` or a situation picks the route in `workflow.yaml`; two fit means ask which; none fits says the kit doesn't say
- line 4376: Reads slice file state read-only (open questions, approvals, plan, ticks, verify failure, work item) to mark each step
- line 4377: Route answer keeps every step including optional ones, marked done, next, skipped or to do, each with one reason
- line 4379: When the route reaches building, adds the line that the ready check can run any time
- line 4380: Review threads waiting on the author make the first Run next `/crav1-review-pr fix`, via `fix_review.py suggest`
- line 4383: Status adds a one-line `/crav1-build-tasks <T#>` hint after Run next
- line 4386: Before `tasks.md` exists, status ends with one Run next entry for the route's step
- line 4387: Parked specs listed with date, reason and waiting-note count; retired specs and `Moved:` pointers skipped; names `un-park`
- line 4388: Notes saved for later (`later_for`) are counted as saved for later, never as waiting
- line 4389: Help quotes the readiness script's counts, never its own

#### C134: Rank what to do next from the records (6 rows)

- line 4401: `todo`, `todo-next` (top 5) and `todo-top N` rank what to do next from records; read-only, nothing stored
- line 4402: Todo scope: a person, spec, topic, branch or PR (`pr71`, `#71`, `pr <repo> 71`); `todo for <name>` sets who you are
- line 4403: Todo reads open-question marks, approvals, stale research, `Parked:`, Constraints dates, task readiness, notes indexes and PR record Points; no host read
- line 4406: Each todo item is three lines: item with reason and age, a plain label, the command alone in its code span; `<m> more: todo-top N` when cut
- line 4407: Todo item maps to a command by rank: resolve-open-questions, show-or-ask-open-questions, pr-status, build-tasks, retire-spec un-park
- line 4408: A `todo` pull-request lookup goes online only after a yes

#### C135: Answer what we know about one feature from all its docs (25 rows)

- line 4422: Input is a name: exact whole-token match first (slug, title, function, resource), case-sensitive first
- line 4424: An `@` pointer keeps the search inside that spec or code folder and says so
- line 4426: Pasted minutes or a long dump: do not answer from it, name `/crav1-add-to-spec` and stop
- line 4429: `Research marked stale` stays under any focus; a stale mark is quoted with its path and never cleared
- line 4430: No report word: free-form answer and `reports/` is never opened
- line 4431: Match places in order: spec titles, `tasks.md`, Match quotes, `docs/system/`, architecture spec, `docs/environments/marks.md`, one code query
- line 4432: One pass picks the slice; no second search; no `/crav1-pr-status`
- line 4433: Case 1 and 2: one winning slice answers from its spec, plan, tasks, Match, open questions and names `docs/specs/<slug>/`
- line 4434: Two or more close hits: list each (path and title), ask which, one option per hit, never guess
- line 4435: Case 3, no slice: say so, show what repo, code, and environment notes know, present a candidate slice
- line 4436: No slice: name one start command by what is written (one or two sentences = spark, ideas pile = ideas, several features = bundle); nothing written = name all three
- line 4437: A hit only in code, architecture spec, or marks is case 3; a code-only hit fills **Unexplained**
- line 4438: Reads the winning slice's `## Research findings` and the linked `docs/research/` note; shows stale marks as stale
- line 4439: Answer section **Verdict**: one line on the state
- line 4440: Answer sections **What it is** and **Why it's in this state**, in the docs' own words
- line 4441: Answer section **The decision**: where it is open, each written option with one line for and against, own checkbox tasks; options never invented
- line 4442: Answer section **Either way**: tasks for any outcome, `Ask <person>` only for people the docs name, last task updates `spec.md` (chat only, no edit)
- line 4443: Answer section **Do not touch**: guardrails with the note or ADR date, or "date not written"
- line 4444: Answer section **Seen only live**: a setting or change no doc mentions, tagged `Live read.`
- line 4445: Answer section **Stale notes**: an older note that disagrees with a later one or a live read; say which to trust
- line 4446: Answer section **Tracked elsewhere**: work items, open PRs, branches; `none` is a real line; left out on Skip
- line 4448: Guess label `(inference, not in the docs)`; people come only from what is written
- line 4449: A gap matching an open question ends with one Run next line: one match gives `/crav1-show-or-ask-open-questions ask research <words>`, several give the plain command, none gives no line
- line 4450: Skip line in **Source**: live checks did not run, and why
- line 4452: Command words are starting lenses that widen across areas and live reads; no word gives a wide answer

#### C136: Add live reads from Azure and Azure DevOps to an answer (10 rows)

- line 4464: Live read: find `az` on `PATH`, then default install paths per OS, before saying it is missing; never install
- line 4465: Live read: Azure resource settings via `az account show`, `resource list`, `resource show`; list and show only, no subscription switch
- line 4466: Live read: recent changes from the activity log (operation, status, time, caller), no payloads
- line 4467: Live read never shows a secret value or reads logs, metrics, rows, or blobs; a setting value shown only if resource id, hostname, or non-prod
- line 4468: A resource name absent from the question and repo answer: the live read does not apply and is not a failure
- line 4470: Live read: Azure DevOps org and project from the git remote, then `docs/environments/marks.md`, then URLs in `docs/system/repos.md` (all URL shapes); never guessed or typed
- line 4471: Live read: a recorded work item id is read in its own `(ADO: org/project)` home; not found is reported as moved or missing, ask before searching elsewhere
- line 4472: Live read: work items by title, open PRs by title or branch, branches by name, read-only, org passed explicitly
- line 4473: Live read failure: one prompt naming each failure and a fix, options `Retry` or `Skip`; never logs in or installs
- line 4474: `Retry` keeps facts that worked; `Skip` gives the repo-only answer with a one-line note; production question never in the same turn

#### C137: Write a short or full report on a feature, change, build or data model (3 rows)

- line 4495: Report routing: load only `reports/common.md` and one `<type>-<depth>.md`; a report needs one slice or says no hit and writes nothing
- line 4498: Report live reads: ask once with `Allow` or `Skip` for any source needing sign-in; never sign in, mint a token, or install
- line 4499: Report may read a PR thread read-only (tagged `Live read.`) and run a labelled merge trial outside the work tree for a suggested order

#### C139: Answer questions about the system from its notes (13 rows)

- line 4547: Notes missing or only the template: stop and name one start command by what the user brought, or all five; never seed `docs/system/`
- line 4549: One-part ask (heading, file, repo row, slug, diagram node): TLDR of that part only; an empty heading is "not written down"
- line 4550: Can-it ask: `yes`, `no`, or "not written down", each with a pointer to the line; a glossary row or neighbour feature is not a yes
- line 4551: A pointer to something the notes lack: say it is not written down, do not search the repo
- line 4552: Longer words (`longer`, `more`, `deeper`, `expand`, `go on`) go one level deeper, one heading per reply in a fixed order
- line 4553: Longer for one part stays inside that part; "as deep as the notes go" when no level is left
- line 4554: Picture has nothing on the question: match a slice by whole name only (slug, title, main resource) and quote its spec's first paragraph labelled `From the spec (...)`, naming what-do-we-know
- line 4555: Several slices match, none match, or the spec has no first paragraph: say which, name what-do-we-know, quote nothing
- line 4556: Feature-index check on every run (also after `longer`, also when notes are missing but `landscape.md` reads): compare each indexed slug with its diagram node and its connection line
- line 4557: Whole-name matching only (slug, spec title, repos cell or `Repo:` line); no fuzzy match; `done` and `retired` slices stay in
- line 4559: Research marked stale: on every run that opens a spec, quote each stale mark with its path, never clear it
- line 4560: Ending: a missing slice gives Run next `/crav1-refresh-system-notes`; otherwise `Run next: nothing needed now.`; an empty list never names refresh
- line 4561: Never runs start, plan, build, refresh, what-do-we-know, or finalize-commit

#### C140: Explain a technology where this project uses it (23 rows)

- line 4574: Input shape `[deeper] [save] <technology> [in <spec, design topic, or architecture>]`
- line 4575: No technology named: ask which and stop; headless stops with the `Missing technology` message
- line 4576: Choice word `deeper`: the long answer instead of the short one
- line 4577: Choice word `save`: append a note to the spec's notes file
- line 4578: `route` command splits the words into technology, scope, `deeper`, `save`
- line 4579: `find` lists every mention in specs, plans, tasks, notes, architecture spec, ADRs, design topics, system notes, with file, line, section, and link
- line 4580: Name variants match (`Private Link`, `private-link`, `PrivateLink`); `--alias` adds another name
- line 4581: A design-topic mention is shown as under discussion, not decided (`decided: false`)
- line 4582: `in <spec, topic, architecture>` scope limits the search; an unknown scope is refused with the list of specs and topics
- line 4583: `find` returns owners (ADR deciders, `Owner:` lines, `## Approval needed` names) and the spec to save to
- line 4584: Short answer: six bold sections in fixed order, 150 to 250 words, then Run next
- line 4585: Where it shows up: links come only from `find`; more than four places shows the four most telling and `and N more`
- line 4586: Deeper answer: 300 to 900 words, adds `How it fits with the rest of the spec` before the alternative
- line 4587: Technology not in the specs: say so plainly, explain in general terms, never invent a spec link, Run next names research
- line 4588: A missing fact is "not written down" and names who has it from `owners`; no owner points to `ask research`
- line 4589: `check` tests sections, order, word count, no `Next:` line, a Run next block, and that every link file and section exists
- line 4590: Three sample answers (short, deeper, not in spec) that kit-lint runs `check` on
- line 4591: Save card: `Save it (Recommended)` or `Not now`; offered when the answer is tied to one spec
- line 4592: `save` without `--yes` writes nothing and shows the path, entry, and card; with `--yes` appends `### <technology> (date)` under `## Technology notes` in `notes.md`, creating file and section
- line 4593: `save` refuses a link not in the specs, a second note for the same technology on the same day, an unknown spec, and a design topic
- line 4594: Headless run saves only when the invocation says `save`
- line 4595: `ending` gives Run next by case: short (offer `deeper` and `save`), deeper, not in spec (research), saved (`/crav1-finalize-commit`, Uncommitted 1 file)
- line 4596: Never changes a spec, plan, task, design topic, or ADR; never tells the user to edit a spec file by hand

#### C141: Explain a file, function or diff in plain words (14 rows)

- line 4610: Target from words, `@`, the editor selection, or a PR (number, URL, "this PR" with a branch diff)
- line 4611: No target: ask what to explain and stop; headless stops with the `Missing target` message
- line 4612: A function name matching several places: list the matches and ask which
- line 4613: Opening question with `What it does (Recommended)`, `What and why`, `Teach the language`; skipped when the wording already answers
- line 4614: Choice words `what-it-does`, `what-and-why`, `teach-the-language` taken without asking; headless with none stops and lists them
- line 4615: Reading: follow calls into workspace code; code outside the workspace is named, not described; unreadable parts say `not read: <what> (<why>)`
- line 4617: `what-and-why` branch: reasons only from code, specs, plan decisions, system notes, commits; each names its source; else `no stated reason found`
- line 4618: `teach-the-language` branch: idiom notes at the line, one-line comparison to a known language (asked once, skipped headless), topics to look up
- line 4619: Every answer has a small Mermaid flowchart built only from code that was read; an outside call is one labelled node
- line 4621: `Save as .md` offered at the end; on yes show the full path and confirm it
- line 4622: Saved file name `explain-this-code-<target>-<date>.md` in Downloads by default, never in the repo unless the user names that path
- line 4623: Saved file header: Covers (paths and line ranges), Based on `<branch>@<sha>` with `(uncommitted changes)`, Mode, Date
- line 4624: Headless run saves only when the invocation says `save` and names a path; the kit never reads or indexes the saved file
- line 4625: Never runs explain-existing-system, what-do-we-know, or any other skill

#### C142: List, look up and research glossary terms (29 rows)

- line 4637: New glossary term added without asking; an existing row is shown old against new and needs a yes; undefined term is `to be researched`
- line 4638: Glossary rows: new terms added freely; rewriting an existing row shows old and new and waits for a yes
- line 4640: The list ends with the glossary file as a code span, names `as-file`, and when rows need research names `research`
- line 4644: `research` fills each `to be researched` row one at a time in file order; `research <term>` fills only that row
- line 4647: `<term>` that is `to be researched` runs the research for that one row
- line 4648: `<term>` not in the glossary: researches it, answers first, then offers `Add <term> to the glossary?` (`Add (Recommended)`, `Skip`)
- line 4650: A kit word is answered from the kit glossary, labelled `Kit glossary`, and never added to the project glossary
- line 4651: Terms match case-insensitively, and an abbreviation matches its written-out form when the row gives both
- line 4652: Missing glossary: says `No glossary yet`; List and Research stop, Term goes on and creates the file from the template after a yes
- line 4653: docs/ first: searches every file under `docs/` (skipping retired specs, the glossary itself, `_template`) and keeps the first clear definition with path and line
- line 4654: A line counts only when it expands the term or says `X is`, `X means`, or `X:` in a definition; a line that only uses the word is not a meaning
- line 4655: Two docs lines that disagree: keep neither, show both with path and line, treat the term as not found
- line 4656: Source precedence for the first clear line: `docs/system/`, specs, research, architecture, notes, sources
- line 4657: A docs meaning is written into the row at once, no question, as the source's shortened words plus a relative file-and-line link
- line 4658: Public or internal decided before any web search; the default is internal; the personal-data and secrets check runs on the search words
- line 4659: An internal-only term never goes to the web (no search, no fetch, not reworded) and the summary says `Internal term: not searched on the web.`
- line 4660: Web search for a public term uses `<term> abbreviation` only, no names or project words; keeps a meaning only if the page states it and it fits; records URL and date
- line 4661: A web meaning is shown with its URL and written only on yes (`Add this meaning for <term>?`: `Add (Recommended)`, `Skip`) as `Source: <URL> (web, <date>)`
- line 4662: Several web meanings in one run are asked in one question, one option per term plus `None`
- line 4663: Headless or bot run asks nothing: lists web meanings under `Waiting for your yes` and guesses under `Guesses waiting`
- line 4664: Found nowhere: offers one short guess labelled `(inference, not in the docs)`, with `Correct` or `Needs research`; no guess offers only `Needs research`
- line 4665: `Correct` writes the row as `<guess> Source: confirmed in chat (<date>)`; `Needs research` keeps or adds `to be researched`
- line 4666: `Needs research` may draft a research request in chat (Term, Seen in, Guess so far, Who may know, Bring back); nothing is written or sent
- line 4668: Never rewrites a row that already has a meaning; a different meaning is shown side by side and left to add-to-spec
- line 4669: Research ends with one summary: written from docs, waiting for a yes, routed, still `to be researched`
- line 4671: At most one prompt per run; List and As file ask nothing
- line 4672: Does not mark research stale from a glossary row
- line 4673: Cross-cutting, later skill: not a starter option, not run by other skills
- line 4674: Ending: `Run next: nothing needed now.`, plus `Uncommitted:` when a row changed and is not committed

#### C143: Install the kit for Cursor, Claude Code or Codex (4 rows)

- line 4686: Install: skills, agents, project instruction and templates bundled with a compact `crav1-docs/` folder
- line 4689: Cursor plugin from a team marketplace or a local plugin
- line 4690: Codex vendor tree with `agents/openai.yaml` and `$crav1-` commands
- line 4691: Slash commands appear after install; type `/crav1` to list; reload or restart the host

#### C144: Update the installed kit to a published release (22 rows)

- line 4704: Keeping the kit updated: `/crav1-update-kit`, first-jump `crav1-update-kit.py` release asset, manual copy table
- line 4705: Update the installed kit on the current branch to a published release; default is the latest 1.x tag
- line 4706: Optional `to vX.Y.Z`; a 2.0 tag such as `v2.0.0-alpha.1` is not offered as a 1.x target
- line 4708: Not a starter option; moves no lane, never switches branches, a paused walk stays on the branch
- line 4709: `detect` reads the installed version from `plugin.json`, the `Kit version:` line or the changelog heading, and reports the install mode (drop-in, plugin, user scope)
- line 4711: First jump downloads the `crav1-update-kit.py` release asset, with bash and PowerShell 5.1 forms and a Windows interpreter note
- line 4712: `available` prints `Kit update available: <installed> -> <latest>`, read-only, 5 second timeout; walks show it
- line 4715: Only the user's yes in this run counts; an agent, a bot or an earlier chat does not; `--yes` only after
- line 4716: A null card (nothing to commit) says so and stops with no card; no commit option when repo writes are zero
- line 4717: Plugin and user-scope installs get advice only (marketplace refresh, local plugin copy, Claude Code copy); no apply and no commit
- line 4725: Never writes specs, walk and build progress, plans, tasks, notes, playbooks, environments, research, sources, build map or a product `AGENTS.md`
- line 4726: Stale saved commit-style rules are rewritten or deleted in the same yes; a hand-edited rule is left and listed in `style_rules_left`
- line 4727: Migrations from `migrations.json` are picked by version window, dry-run first, and offered as `apply (Recommended)`, `leave`, `stop`
- line 4728: A migration step touching `walk-progress.md` is blocked; migration edits stay unstaged and out of the kit commit
- line 4729: One commit `Update CRAV1 kit vA to vB` staging only files the release trees ship; project files stay unstaged
- line 4731: Never switches branches and never rebases; other branches keep the old kit until the base is merged in
- line 4732: Output report: installed version and source, target tag, branch, files updated, merged, deleted, left and clashed, commit message, reload note
- line 4733: Ending via `update_kit.py ending`: Run next with a `Developer: Reload Window` line, and a resume command for each open design topic
- line 4737: `/crav1-update-kit` writes the always-on rule into one marked block of the project's `AGENTS.md`, or `.grok/rules/crav1.md` when the project has `.grok/`; text outside the block is never changed
- line 4738: `update_kit.py` gives git at most 80 paths, or about 6,000 characters, per call (ignore check, stage, forced stage, unstage)
- line 4739: A failed kit commit refuses with git's reason, says `Nothing was committed`, unstages what it staged and ends with the `Uncommitted:` line
- line 4740: Plan and apply answers give counts; more than 40 changed paths go to a file; the ending says updated, not installed, when kit 2.0 was already there; `update_kit.py fetch --help` shows its own help

#### C145: Add or remove a vendor such as Codex (10 rows)

- line 4752: Vendor table `vendors.json`: Cursor, Claude Code and Codex install; Copilot is listed but not installed; unknown vendor refused in one line
- line 4753: `.crav1/kit.json` holds the vendor list; when missing, vendors are inferred from marker files and the same yes writes it
- line 4754: `detect` reports `vendors` and `vendors_from`; `vendors --root .` lists each vendor's folder and skill count and writes nothing
- line 4755: `add <vendor>` (for example `add codex`) plans from the installed release tag, so other vendors are not upgraded
- line 4756: Add card `Add Codex on <branch>?` with the update card words and clash `keep` or `take`
- line 4757: Add applies only that vendor's files and `.crav1/kit.json`, commits `Add CRAV1 kit vendor codex vX.Y.Z`, and a second apply changes nothing
- line 4758: `remove <vendor>` deletes kit-owned files that match the installed release; an edited file is a clash; other vendors and `crav1-2-` paths stay
- line 4759: Remove commits `Remove CRAV1 kit vendor codex vX.Y.Z`; add and remove together in one run are refused
- line 4760: Vendor changes never write `AGENTS.md`, copilot instructions, specs, plans, tasks or notes
- line 4762: Codex add or remove ending adds `Restart Codex so the new skills load.`; Uncommitted line when files were written and not committed

#### C146: Turn early-access flags on and off (4 rows)

- line 4776: `flags-on <flag>` turns a flag on and `flags-off <flag>` turns it off; one command may name several flags
- line 4777: An unknown flag name is refused in one line naming the known flags; known names still apply; a stored unknown flag is kept and reported
- line 4778: Flags write only `.crav1/flags.local.json` and a `flags.local.json` line in `.crav1/.gitignore`; an existing `*` stays; project `.gitignore` untouched
- line 4779: Unreadable flag file gives one plain line and the command continues with no flags

#### C149: Draft a reply to questions asked of you (2 rows)

- line 4844: When the specs cannot answer a question asked of you, the run says what is missing and offers an ask draft
- line 4845: Questions asked of the user recorded with two new event types (asked, closed as answered or skipped)

#### C150: Guide a manual task step by step with checks (5 rows)

- line 4859: `how <n>` explains a guided step: how to open each tool it names, the folder, the commands in order, and what success and anything else look like, with the next action for each
- line 4860: The walk can write a step-by-step script that asks before every step, show the whole checklist at once, or park the task as waiting on you and go on with the tasks that can start
- line 4863: Every guided step but the last states its expected result (for a query, which rows and values pass; for an action, what success looks like) and what a different result means; a step without them is refused and `kit-lint` flags one
- line 4864: A gate check comes before any setup or action, every command names who runs it (you, the kit or the host tool), a read-back check strips carriage returns, and a "no output" action is followed by a read-only verify step; the drafter and `kit-lint` refuse the rest
- line 4865: Guided manual steps file `crav1/specs/<slug>/manual/<task>.md`; done is a verified row ticked by the user, no pull request

<!-- ledger gate: end -->
