# Changelog

Notable changes to **CRAV1 Spec Kit** (`crav1`). Version matches `plugins/crav1/.cursor-plugin/plugin.json`.

## 1.216.0 (2026-12-01)

`/crav1-review-pr fix` works the review threads that are waiting on the author, and a thread where the reviewer promised code.

- **The plan.** `/crav1-review-pr fix` or `fix <pr>` reads the PR note and the open threads waiting on you. `scripts/fix_review.py plan` prints one row per thread: `fix`, `skip`, `pushback` or `decision`, plus a one-line why. It stops for a yes. Nothing is committed, posted, or written before that yes.
- **On yes.** Each `fix` is its own commit on the pull request branch. When the comment asks for a test, the commit adds one, and the project's tests are run. Nothing is pushed without a yes. A `skip` changes nothing.
- **Replies.** One reply per `fix` or `pushback` thread names the fixing commit. The exact text is shown. A typed edit such as "drop the second line" redrafts it, and the same card is shown again. It is posted only on a yes to the latest text, inside the existing thread, the same confirm pattern as an `/crav1-open-pr` comment. Someone else's comment is not edited. The text is kit-neutral.
- **Decisions.** A decision is not a silent code change. It goes to `/crav1-add-to-spec` when the point is already a spec or decision candidate, or it is named as an open question.
- **Pushback.** A comment that is wrong or out of scope gets a reasoned disagreement instead of a code change, shown for a yes like the other replies. Catching the branch up says merge develop into the branch.
- **The note.** `## Fix record, <date>` on the PR note records what was fixed and replied. Every write or post line names what changes, where it lands, and who sees it.
- **Endings.** `/crav1-help`, `/crav1-pr-status`, and a review name `fix` when threads wait on the author. `scripts/fix_review.py suggest` prints that line. They do not run it.

Tests: `scripts/tests/test_kit_1216.py`.

## 1.215.0 (2026-11-30)

Six fixes to `/crav1-update-specs-from-changes-and-prs` (the sweep) and its walk check, from a manual-flow sweep. Behaviour fixes only; no new skill.

- **Lines before the write card.** The write card could say `Write P1, P3 and P4 as shown` when no lines were shown. `sweep_progress.py write-card --vendor copilot` now prints the exact planned spec lines (the In the code quote, the Match `Branch:` line, `Synced at`, the Trace line), each under its heading, and then the card, which says `the lines above`. With no lines it refuses, so the card is never asked without them.
- **Trace no longer reopens the walk.** A pure code sync reopened tighten-spec, plan-from-spec, review-and-tighten-plan and tasks-ready-to-build, because the Trace line it writes counted as a requirement. `## Trace` and a `## Synced at` section now join Match and In the code: the walk check says `restamp_only` and no step reopens.
- **The ending sees the walk.** The sweep said `Run next: nothing needed now.` right after the walk check reopened steps. The ending now runs the walk check on every slice the sweep wrote. A reopened walk is Run next, naming the steps, with `/crav1-tighten-and-plan-ready-to-build <slug>`; stamps that are only behind get the Restamp card first. It counts the uncommitted `docs/` files with `git status`, so `Uncommitted` names `/crav1-finalize-commit` even when no count was passed.
- **No open pull requests.** `note-fetch --open -` was refused. `-`, or an empty value, now records no open pull requests, and the sweep's rules say so.
- **Ending order.** A long summary came before the script's Run next block. `run-ending.md` now says it plainly under **A script's ending comes first**: the script's lines first, as-is, then at most a short summary. The sweep's skill, rules and walkthrough say the same.
- **No `--help` calls.** The sweep's `common.md` lists every `sweep_progress.py --vendor copilot` subcommand with its arguments, so nothing needs `--help` first.

Tests: `scripts/tests/test_kit_1215.py`.

## 1.214.0 (2026-12-01)

`/crav1-review-pr` re-checks a pull request that was already reviewed, from the commit that review recorded.

- **One command.** Plain `/crav1-review-pr <pr>` is a re-review when the PR note already holds an earlier review. No extra word. The word `full` forces a fresh full review of the whole pull request. `/crav1-pr-status` stays the thread-only check.
- **Where it starts.** The PR note records the exact commit as `- Reviewed: <full sha> | <date> | <what was covered>`. The next run starts there. A note with no full SHA falls back to a full review.
- **What it reads.** The new commits since that SHA, in full, plus the old files they touch. `scripts/re_review.py` searches the checkout for the changed names (callers, tests, config). It then takes a short look over the whole pull request for clashes: duplicated logic, contradicting settings, tests that no longer cover. A merge of the target branch, or of `develop`, into the pull request branch is left out.
- **When it widens.** The run falls back to a full review, and says why, when the old SHA is no longer reachable or the touched area is about half the pull request or more. The note says what was covered: `re-reviewed from <old sha> to <new sha>, plus N touched old files`.
- **The comment.** The old review comment is never edited. The reply starts with `Re-review at <sha>`, in the old review's thread: earlier points done or still open, then the new findings. A closed, resolved, or missing thread gets a new comment that links the old one. A new finding on a line gets its own thread on that line. The exact text is shown first and posted only on a yes, on Azure DevOps and on GitHub. Only the PR note on disk is updated before that yes. Every write or post line names where it lands and who sees it.

Tests: `scripts/tests/test_kit_1214.py`.

## 1.212.0 (2026-11-29)

Nine build-walk and related fixes from project-repo sessions. Behaviour fixes only; no new skill.

- **Stale-state check.** It matched notes by a question's place in the list, so after a removal it flagged another question's notes. It now matches by the question's words or stable id (`--question`). A bare `Q#` is refused; a removed question is listed under `gone`.
- **Open-questions draft.** A spec on the command keeps the draft to that spec, even with a person or topic named. Other specs come in only with no spec named, or `all-specs`.
- **English output.** A branch's summary line was copied from a plan step in the project's language. Such a step is no longer copied (`Builds the open tasks below.`). Kit output stays in English.
- **Same-branch tasks.** A task pushed and verified on the same branch now counts as done for `(after:)`. Only a dependency on another branch, or not verified yet, waits for the merge.
- **Claimed edits.** `claims.py preserve` put back an edit made between release and re-claim. `--approved <T#>` keeps an edit approved on a card; the safe flow is release, edit, preserve, re-claim.
- **Risks in the PR.** `/crav1-open-pr` adds `### Risks / before merge` from `pr_common.py risks`: plan.md's Risks for the branch, release gates, and the walk's before-merge notes.
- **Task route.** `next --task` offered start-task for a task already pushed. `walk_start` now reads the branch's progress file first, so it agrees with `next --branch` (I8).
- **Tick loop.** The walk offered `Tick T#` that `tick_only.py` refused. A merged task with open verify checks is now `wait-verify`, in the Waiting line only.
- **Merged outside the walk.** When the progress file ends before merge-pr and names a PR, the walk reads its host state (read-only) and offers one yes card to record the merge (`progress record-merge`).

Tests: `scripts/tests/test_kit_1212.py`.

## 1.211.0 (2026-11-28)

A UI design step before the plan, signed off one screen at a time through the existing approval flow.

- **`/crav1-design-ui`.** For a slice with a user-facing UI, after `spec.md` is accepted and before `/crav1-plan-from-spec`. A slice that clearly has no UI skips it. When the spec names a screen and there is no `ui/` folder, it asks once: design the UI, or skip with a `UI: none (<reason>)` line in `spec.md`. It sits in Specify next to plan-from-spec. The six starter options are unchanged.
- **Two files.** `docs/specs/<slug>/ui/design.md` holds the look, the layout per screen, colours, fonts, and the tokens (colours, typography, spacing, radius) in one DESIGN.md-style `yaml` block. There is no separate tokens file. `ui/experience.md` holds the screens and windows (`### <name> (S<n>)`), at least the empty, loading, error and full-of-data states, the interactions that apply, and yes/no UI checks such as `(S1-C1)`. Templates are in `docs/specs/_template/ui/` and the skill's `assets/`. The written Markdown wins over any picture.
- **One visual, always.** The kit suggests one type with a one-line reason: a throwaway HTML mock under `ui/mock/` when zoom, docking, motion or a clickable flow matter (never shipped, not a plan input), PlantUML Salt for a static layout, Mermaid for flows and states. Text art only when none can be rendered. `with-mock` and `skip-mock` take that choice without asking.
- **Sign-off per screen.** `ui_screens.py sync --yes` adds one `## Approval needed` item per screen through the same `add_item` code in `approval_needed.py`, with `Holds: none (...)` and a `Screen:` mark of per-screen hashes. The yes is an `Approved:` line from `/crav1-record-approval`; the design step never writes one. A new screen gets its own item, so earlier screens stay approved.
- **Material or not.** A change to a signed-off screen's layout, states, interactions, checks, name or path clears its yes with `Cleared: <date>, material change: <why>`. An `Approved:` line above that mark stays and no longer counts. A typo, a case or punctuation change, or a non-UI edit keeps the yes. The kit says which kind it found and why. `/crav1-add-to-spec` and the walk warn when a change touches a signed-off screen.
- **Plan gate.** `/crav1-plan-from-spec`, and the walk's plan step, stop before `plan.md` and `tasks.md` in a UI slice with no signed-off screen, and name `/crav1-design-ui` and `/crav1-record-approval` as Run next. Otherwise the plan covers only signed-off screens and traces each UI check into `tasks.md` as `(verify: ui — <named check>) (spec: ui/experience.md S1-C1)`. `ui` is a verify kind. `/crav1-review-plan` treats a plan that ignores the approved UI files as a finding. `/crav1-verify-build-against-spec` checks the written lines, with no screenshot or pixel comparison.
- **Screenshots.** A screenshot attached with feedback is looked at only to understand it. What it shows is written as text in `ui/experience.md` or `ui/design.md`. No binary file is written under `docs/specs/`, and `sync` and the plan gate refuse while one is under `ui/`.
- **The walk.** `/crav1-tighten-and-plan-ready-to-build` opens `/crav1-design-ui` on its own before the plan when the slice has a UI and records `- Extra: design-ui`. `/crav1-design-architecture` gains one line: when both apply, the UI design runs first.

Decided in this release: screen ids are `S<n>` and check ids `S<n>-C<n>`, in the kit's plain-name-then-code style. Material versus minor is decided from per-part hashes of a spelling-tolerant word key, so the check needs no stored copy of the approved text; a doubt counts as material. A clear is a `Cleared:` mark under the item, because the `Approved:` line is never removed. When it is unclear whether a slice has a UI, the plan gate stops and the design step asks.

Docs and tests: `docs/from-design-ui.md`, the spec-to-plan, tighten-and-plan, record-approval, add, verify and design-architecture walkthroughs, the method, glossary, data layout, marks, and `scripts/tests/test_kit_1211.py`.

## 1.210.0 (2026-11-27)

Kit 2.0 follows the newest published pre-release, and an update plan stays small.

- **Kit 2.0 pre-release.** When `kit2` is on, plan and apply install kit 2.0 from the newest published `v2.0.0-*` tag. The fetch uses the same short temp folder, `core.longpaths=true`, `core.autocrlf=false`, and clean check as `fetch`. When that lookup or fetch fails, the run uses the bundled tree and `kit2_line` says a newer 2.0 may exist. The line names the version that will be installed and the version installed now.
- **Already current.** When the installed `~/.crav1-2` engine already equals that version and `repo_writes` is 0, `card` is null. There is no install card. The ending says the repo kit is current and kit 2.0 is current, with nothing to do and no reload line.
- **Compact plan.** `files` carries the counts plus the changed lists (`update`, `merge`, `add`, `delete`, `clash`, `left_extra`). The unchanged list is omitted unless `--list-unchanged`. A plan where nothing changes stays under about 20 KB.
- **Script output.** Next to plan and apply, the update skill repeats the rule: never pipe or redirect the script output (`| python -c`, `| head`, `>`). Read it directly.

Docs and tests: update-kit walkthrough, glossary, data layout, and `scripts/tests/test_kit_1210.py`.

## 1.209.0 (2026-11-27)

Findings keep a topic, a held task quotes the question, and a dry run of a branch behind main does not pretend main-only files were deleted.

- **Finding topics.** On the next walk start, a finding recorded with no topic gets one, derived the same way a new finding does, and that topic is written back. The start says it in one line, `Filled finding topics: Static-IP notes (P9).` A later start says nothing.
- **The question itself.** A held task quotes the question's own `Q` or `question` line. A statement or a reply on the same item is not the question.
- **Waits-on lists.** A waits-on list is T numbers only, for example `waits on T3, T5`. The task itself stays `Name (T#)`. A pull-request wait is unchanged.
- **Who owns the answer.** The ready check uses the question's `Ask` or `owner` line. The runner is the fallback only when none is recorded. With neither, the line still says nobody is named.
- **Dry run onto main.** The maintainer dry run tries the pull request as if `origin/main` were merged in, in a scratch worktree. A conflict keeps the branch and says `branch is behind main by N commits; these files come only from main: ...`, and those files are never reported as deletes. A `--spec` placeholder, or a name that matches no spec, stops and lists the spec slugs. See CONTRIBUTING.md.

Docs and tests: the tighten-and-plan and tasks-ready walkthroughs, glossary, data layout, and `scripts/tests/test_kit_1209.py`.

## 1.208.0 (2026-11-27)

Parallel kit updates settle on their own, a merge message stays clean, and an update ending says what changed.

- **Kit copies.** When a merge conflicts in installed kit copies and both sides are pristine published releases, `kit_merge.py settle` writes the newer release, including a file that release adds or deletes, checks the tree matches, runs the nothing-lost check, stages those paths, and says so in one line. A kit file that was edited by hand is named and left. The same command applies when `/crav1-open-pr` or `/crav1-merge-pr` says to merge the base in.
- **Merge message.** A merge the kit finishes is `kit_merge.py commit`: `git commit --no-edit --cleanup=strip`, so git's `# Conflicts:` list does not stay in the message.
- **Update ending.** The ending names what changed. A user-level kit 2.0 install with no repo files changed says kit 2.0 was installed in the user folder. The yes card does not offer a commit when the repo has nothing to commit.

Docs and tests: commit and update-kit walkthroughs, glossary, data layout, and `scripts/tests/test_kit_1208.py`.

## 1.207.0 (2026-11-27)

Decisions are written back through the spec, leftover wording is a patch, and cards name the item.

- **Decisions written back.** After an answer or a settled conflict, a check lists notes that still say the choice is open (`Possible answer`, `Waiting for`, `stands until`, `not a settlement`, a conflict line) and other lines that still carry the old date or the old option. A verbatim quote is left as it is. One card asks to mark the notes superseded and update the other lines, and shows the diff first.
- **Stale wording is a patch.** A plan-review finding that only restates old wording offers to update that wording, or to keep it as an open point. Yes patches those lines and confirms the diff. It does not rerun the whole spec skill. When only notes or question context changed and the reviewer reported no scope drift, the plan is not reviewed again. A finding about an open question's wording goes to the open-questions step.
- **Readable names.** A task, constraint, question, finding, or batch row is the plain name first and the code in parentheses, for example `Static-IP notes (P9)` or `Add login page (T3)`. A tight header uses a short name plus the code. The code stays searchable and typeable. A card does not repeat an On yes line that only restates the option. The background sentence is chat text before the card.
- **No silent clear.** Clearing a reopened step needs the token from that step's own reopen card. The clear is not folded into another step's card. A stale-research mark written since the last walk record counts as stale seen.
- **The right next step after a commit.** When the spec walk still has a reopened or unfinished step, the ending resumes that walk. Otherwise it resumes the build walk on the working branch, and it does not name main or master unless that branch is the one checked out.

Docs and tests: question cards, the tighten-and-plan walkthrough, glossary, and `scripts/tests/test_kit_1207.py`.

## 1.206.0 (2026-11-27)

Early-access flags for one repo, kept out of git. With no flag file, an update matches 1.205.0.

- **Flag file.** `.crav1/flags.local.json`, for example `{"kit2": true}`. `.crav1/.gitignore` lists `flags.local.json`. The project's `.gitignore` is not changed. An unknown flag in the file is kept and reported. A file that cannot be read is one plain line, and the update continues with no flags.
- **Words.** `flags-list`, `flags-on <flag> [<flag> ...]`, and `flags-off <flag> [<flag> ...]`. `flags-on kit2` turns kit 2.0 on for this repo. A name that is not known is refused in one line that names the known flags. Known names in the same command are still applied.
- **kit2.** When the flag is on, the update also installs kit 2.0, or updates it, at user level from the release it is applying, through `v2/install.py`. When the flag is off and `~/.crav1-2/installed.json` exists, the update offers `uninstall-kit2`, which removes only the listed files, or `keep-kit2`. The result is one line. The update, add, and unchanged counts stay the same. With no flag file, nothing about kit 2.0 is printed.
- **Registry.** Known flags live in the update-kit flags module. Each entry has a one-line description and a status of `experimental` or `beta`. `kit2` is the first entry (`experimental`).
- **Dry run.** The maintainer dry run prints `Flags: none` or `Flags:` plus the flags that are on, and dry-runs the kit 2.0 step. With no flag file, the copy block is unchanged.

Docs and tests: update-kit walkthrough, glossary, data layout, and `scripts/tests/test_kit_1206.py`.

## 1.205.0 (2026-11-25)

Kit 1.x leaves a side-by-side kit 2.0 alone, and a 1.x update is never offered a 2.0 tag.

- **Update commit.** The kit commit stages the files the release ships. A `crav1-` name pattern is not the list, so a `crav1-2-` skill is not swept into `Update CRAV1 kit`. The command takes the release trees (`--old` and `--new`, or `--new` on add and `--old` on remove).
- **Left alone.** A skill or agent named `crav1-2-`, a `.crav1-2/` folder, and `sot/` are not written, staged, or deleted. `remove` already deletes only files in the release list. That list still leaves those paths in place for Cursor, Claude Code, Codex, and Copilot.
- **Lint and sync.** Kit-lint and the generators that used to match `crav1-*` now match `crav1-[a-z]`, so a `crav1-2-` name is not treated as a 1.x skill or agent.
- **Tags.** The latest tag is the newest published 1.x release. `v2.0.0` and `v2.0.0-alpha.1` are ignored.
- **Dry run.** The maintainer dry run prints a progress line on the console as each step starts, and a dot every few seconds when a step runs long. The copy block is unchanged.

Docs and tests: update-kit walkthrough, glossary, data layout, and `scripts/tests/test_kit_1205.py`.

## 1.204.0 (2026-11-25)

Codex installs into a consumer project. Copilot stays generated and is not installed.

- **Codex.** `/crav1-update-kit add codex` copies `vendors/codex/` into `.agents/skills/`, including `agents/openai.yaml` on each command-only skill. Commands in that copy are `$crav1-`. Each skill's first line reads `../crav1-docs/reference/kit-rules.md`. The project's `AGENTS.md` is not written.
- **Vendor list.** `.crav1/kit.json` holds `schema` 1 and the vendor names. The installer writes it. `add` and `remove` change it. A missing file is inferred from the marker files, and the same yes writes it. `detect` reports `vendors_from` as `kit.json` or `inferred`. An unknown name is refused.
- **Remove.** `/crav1-update-kit remove codex` deletes kit-owned files that still match the installed release. A local edit is a clash, with the same `keep` or `take` as any other tree. A file the release does not contain stays. Other vendors' folders stay.
- **Plan.** Counts come first, then at most 10 sample paths, and every clash. A second apply that finds the same files changes nothing. A normal update of Cursor and Claude Code does not write Codex when Codex is not listed.

Docs and tests: install, update-kit walkthrough, glossary, data layout, and `scripts/tests/test_kit_1204.py`.

## 1.203.0 (2026-11-24)

The installed docs bundle is a compact edition for the kit's skills. The human pages stay in `docs/`.

- **Compact `crav1-docs`.** `scripts/gen-compact-docs.py` writes the bundle from the same sources as the human pages: `skills.yaml` for each skill page, the skills list, and guild routing; `marks.yaml` for the mark lines; the human Markdown for walkthroughs and concepts. Version-led history stamps (`1.123.0:`) are dropped. Commands, choices, writes, thresholds, and card steps stay. Each compact page ends with a `human:` link to the matching page at the installed tag.
- **Unchanged rule files.** These nine are copied byte for byte: `running-scripts.md`, `run-ending.md`, `question-cards.md`, `open-skill-file.md`, `pr-common.md`, `workflow.md`, `standing-rules.md`, `workflow.yaml`, and `index.yaml`.
- **Left out of the bundle.** `skills.yaml` and `marks.yaml` (generator sources), and `proposals/`, `specs/`, `system/`, and `notes/` (no skill reads them from the bundle). Paths a skill cites stay.
- **`llms.txt`.** A repo-root index of the human `docs/` pages for tools outside the kit, generated with the bundle. It is not inside `crav1-docs`.
- **Plan shift.** The Codex install step in `docs/proposals/multi-vendor.md` moves from 1.203.0 to 1.204.0. Copilot moves to 1.205.0 and the bootstrap install to 1.206.0.

Docs and tests: install, help walkthrough, glossary, data layout, and `scripts/tests/test_compact_docs_1203.py`.

## 1.202.0 (2026-11-24)

Generated Codex and Copilot trees, plus three ready-check and plan-count fixes. Nothing here is installed.

- **Vendor trees.** `scripts/sync-crav1-vendors.py` writes `vendors/codex/` (`.agents/skills/`) and `vendors/copilot/` (`.github/skills/` plus `.github/instructions/crav1.instructions.md`). Each generated skill opens with the kit-rules line. Codex commands are `$crav1-` and its Run next script calls pass `--vendor codex`. Copilot keeps `/crav1-` and passes `--vendor copilot`. Command-only Codex skills get `agents/openai.yaml`. The project's `AGENTS.md` is not written. CI fails when a committed tree drifts, and kit-lint checks the per-vendor rules. Update still installs only Cursor and Claude Code.
- **Held list.** A task whose only wait is an `(after:)` on a task that is not built yet is listed under Held, with the reason on that line. An own pull-request wait is on the held line too. The same sentence is not printed again underneath.
- **Open count.** `plan_check.py open-count --review <file> --vendor copilot` prints `open: <n>` from the reviewer's `P#` lines. The walk uses that value. `reviewed --items` recomputes the Reviewed line from the items file.

Docs and tests: tighten-and-plan and spec-to-plan walkthroughs, glossary, data layout, and `scripts/tests/test_kit_1202.py`.

## 1.201.1 (2026-11-24)

Fixes for the design screen and the ready check. The rules were already the ones below; the scripts now follow them.

- **Design screen.** Run next comes first, with one reason line. A topic that exists only on `design/<topic>` offers the switch card. `resume --json` leaves the files unchanged, including a parked Status. Dated proposal pages under `docs/architecture/proposals/` count. Waiting lines name each person once, with the date recorded on the question, and stay near 120 characters. When every open decision is waiting on named people, Run next names the open-questions command and the proposal. A parked screen has no Park command. An ended screen's one command is `reopen`. Run `scripts/design_run.py --vendor copilot` from the repo root.
- **Script output.** Do not pipe a script's output, in bash or in PowerShell. A pipe such as `| head` can cut an ending off at a lone `{`.
- **Task names.** A `from <base>` clause and parenthesised marks such as `(manual, secret, …)` are not the task name. The name is the outcome after that clause.
- **Claims.** `claims.py add` leaves `claims.md` unchanged until `--yes`. A second start on the same claim keeps the original since time.
- **Ready check.** A `--text` read that does not pass `--write-map` does not add a `PR author` line. A merged pull request is still recorded, as in 1.177.2. A free-text mention such as `(PR 12)` or `(PR 7 merged into develop)` does not mark a task done; only a tick or the kit mark `(PR n, merged)` or `(PR n) merged` does. A task with `(after: T#)` stays held while T#'s pull request is open, and the held line says `waits for PR <n> to merge`. A task that says `(after: PR 87)`, or whose text says `after PR 87 merges`, stays held the same way until the host says PR 87 is merged. The ready check, the build map and the walk ending all say `waits for PR 87 to merge`. When the code repo is not recorded, the check uses the same one-time repo question as 1.177.2. `/crav1-plan-from-spec` and `/crav1-tighten-plan` write `(after: PR N)` for that prose: `plan_check.py order --vendor copilot` names the line, and `plan_check.py after-pr --yes --vendor copilot` writes the mark. A pull request the host says is merged is cleared with `/crav1-build-walk <slug> T#`. A blocked line names only the tasks that wait on that block. Claude Code sends one question per question-tool call.

Docs and tests: design, build-walk and ready-check walkthroughs, data layout, question cards, install, running scripts, and `scripts/tests/test_kit_12011.py`.

The newest 15 releases are above. The full changelog is https://github.com/Crav1on/crav1-spec-kit/blob/main/CHANGELOG.md.
