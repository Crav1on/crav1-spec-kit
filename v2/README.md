# CRAV1 kit 2.0 (alpha)

This folder is the kit 2.0 skeleton on `main`, next to 1.x. The latest release is the newest dated heading in [CHANGELOG.md](CHANGELOG.md); every version from 2.0.0-alpha.4 on is released once its heading has a date, and 2.0.0-alpha.1 through 2.0.0-alpha.3 stay unreleased. The 1.x doc check skips this folder so a 2.0 file is not treated as a 1.x workflow copy. A repo turns it on with `flags-on kit2`.

The engine is Python 3.10 or newer, standard library only. It appends `.crav1-2/events.jsonl`, folds that log into state, and rebuilds `crav1/sot/index.md`, `facts.md`, `decisions.md`, and `assumptions.md`. A note page (`crav1/sot/<YYYY-MM-DD-slug>/note.md`) is rendered with passage anchors when the log carries the passage text. The engine does not commit.

Phase 1 is complete in this alpha: add-to-sot, show-sot, and link-to-spec. Phase 2, released as 2.0.0-alpha.6, adds readable references, scenarios, and todos. Phase 3 adds a read-only ready check that owns a slice's state. Phase 4, part 1, adds granular parts and the read-only tighten-and-plan flow. 2.0.0-alpha.9 starts "scripts before the LLM": one shared parser for slice files, and a script result for the gap finder. 2.0.0-alpha.10 keeps the engine stamp in `.crav1-2/engine.json` current. 2.0.0-alpha.11 builds the events log layer: one append command, stable ids, chain order, and the event types for branches, pull requests, tasks, questions, claims, todos and designs. 2.0.0-alpha.25 puts every readable file in `crav1/` ("Folder shape I: the content root"). 2.0.0-alpha.26 is "Folder shape II: machine state, one settings file, JSONL todos and the per-user event envelope". 2.0.0-alpha.27 is "Words I: the words table, the roster skeleton and 2.0 endings". 2.0.0-alpha.28 is "Words II and the shipping rules". 2.0.0-alpha.29 is "Capture: add-to-sot as settled". 2.0.0-alpha.30 is "Environment capture and release lines". 2.0.0-alpha.31 is "Specs I: new-spec, link-notes, add-scenarios". 2.0.0-alpha.32 is "Specs II: from-notes and the spec lifecycle". 2.0.0-alpha.33 is "Review: one review skill, fresh agents that judge and scripts that check". 2.0.0-alpha.34 is "Walk I: the walk runs a spec part by part, and the ready check reads the event log only". 2.0.0-alpha.35 is "Walk II: the open questions get their words". 2.0.0-alpha.36 is "Walk III: the plan (Gate A)". 2.0.0-alpha.37 is "Build I: fixes and nominations". 2.0.0-alpha.38 is "Build II and verify". 2.0.0-alpha.39 is "PR review". 2.0.0-alpha.40 is "Design finish". 2.0.0-alpha.41 is "Find out what is known I". 2.0.0-alpha.42 is "Find out what is known II". 2.0.0-alpha.43 is "Help and misc". 2.0.0-alpha.44 is "Export and import". 2.0.0-alpha.45 is "Azure Boards sync, redesigned". 2.0.0-alpha.46 is "Swap-over rehearsal". 2.0.0-alpha.47 is "Command-word rule, engine correctness and safety fixes". 2.0.0-alpha.48 is "Cutover safety, the 1.x-to-2.0 move, swapped-root paths and synthetic test names". This build is 2.0.0-alpha.49, "Parity ledger reconciliation, the enforced ledger gate and the pre-2.0.0 docs pass".

## Still on 1.x

A project on 1.x can stay there. Once 2.0.0 is released, 1.x lives in `v1/` on `main` and takes fixes only, and each 1.x fix is its own 1.x release: the newest release whose tag starts with `v1.` on the [releases page](https://github.com/Crav1on/crav1-spec-kit/releases). The 1.x update command, `/crav1-update-kit`, moves a project only to a newer 1.x release, never to 2.0, also when the project missed 1.231.0. It reads a 1.x release whether its files are at the root of the tag or in `v1/`.

A project on 1.205.0 or later runs `/crav1-update-kit` as before. A project on an older 1.x release, or one without the command yet, downloads the 1.x update script from a 1.x release, not from `releases/latest`, which is the newest release of any line and so 2.0:

```bash
curl -fsSL -o crav1-update-kit.py https://github.com/Crav1on/crav1-spec-kit/releases/download/v1.231.0/crav1-update-kit.py
PYTHONUTF8=1 python3 -X utf8 crav1-update-kit.py detect
```

On Windows PowerShell 5.1: `Invoke-WebRequest -Uri https://github.com/Crav1on/crav1-spec-kit/releases/download/v1.231.0/crav1-update-kit.py -OutFile crav1-update-kit.py`, then `python -X utf8 crav1-update-kit.py detect`. An update command older than 1.205.0 takes the newest release of any line, which is 2.0, so use this script or name the 1.x version (`to v1.231.0`).

## Layout

Since 2.0.0-alpha.25 every readable file the engine reads or writes sits in one visible folder at the project root, `crav1/`:

| Folder | Holds |
| --- | --- |
| `crav1/sot/` | The Source of Truth, Markdown only: one folder per note (`<YYYY-MM-DD-slug>/`, with `note.md` and flat, secret-redacted text copies of its sources), `system/` (`architecture.md`, `glossary.md`, `adr/`, ...), `ai-notes/`, the pages `index.md`, `facts.md`, `decisions.md`, `assumptions.md`, and the generated `system/repos.md` (from `.crav1-2/repos.json`, 2.0.0-alpha.26) |
| `crav1/views/` | Generated work-state pages: `claims.md`, `ready.md`, `designs.md` (no `todos.md` since 2.0.0-alpha.26), and `build-map.md` only once `build map <slug> yes` wrote it (2.0.0-alpha.34) |
| `crav1/specs/<slug>/` | One folder per spec: `spec.md`, `plan.md`, `manual/`, `adr/`, `ui/`, and the generated `tasks.md`, `verify.md`, `status.md` |
| `crav1/design/<topic>/` | The design sandbox (`reviews/`, `exports/`), with or without a branch: only kept reviews and exports, and exports keep only `.md` in git (2.0.0-alpha.40; a `.pdf` or `.docx` goes to the Downloads folder, never into git) |

The machine side stays in the project folder `.crav1-2/`: the event log, sessions, and (2.0.0-alpha.26) the script-owned records `repos.json` and `starter.json`, the team and personal todos (`todos.jsonl`, `todos.local.jsonl`), and one settings file. `settings.json` is committed, sorted JSON with the keys `ip_allow`, `ip_redact`, `version_pin`, `commit_style` (default `house`) and `chain` (`method` must be `merge`); an unknown key is refused by name. The git-ignored `settings.local.json` takes only the personal key `commit_style`. A project from an earlier alpha moves its `crav1-kit-settings.json` once with `python -m crav1_2 settings move yes`; until then every reader stops with one line naming that word. The engine refuses writes to `docs/system/`, `docs/specs/`, `docs/architecture/`, `docs/notes/`, `docs/sources/`, a root `sot/`, and any `originals` folder; it reads the 1.x `docs/sources/` where 1.x keeps them. Since 2.0.0-alpha.30 the release pair comes from the promotion lines in the event log, and the 1.x promotion file is not read.

## Events log

`.crav1-2/events.jsonl` is the one record per repo. Only the engine appends to it:

```text
python -m crav1_2 append task.ticked --task task_01KC... --by walk
```

The engine fills the event `id`, `after` (the last event the writer saw), `at` (UTC with `Z`) and `for` (git `user.name`), checks the line, and appends it. `--by` names the writing tool: engine, walk, chain, fuku, hand, or design. An unknown type or field is refused with a plain message; an id already in the log with the same content changes nothing.

- Items have stable ids with a kind prefix (`task_`, `branch_`, `pr_`, `slice_`, `question_`, ...), never counting ids. Labels can change with `item.renamed`; links never break. Counting ids from earlier alphas map once, on read.
- The order is the `after` chain, not the clock. Between events that did not see each other the order falls back to UTC time, then id. The union merge rule stays, and a merged log folds the same in either line order.
- A reader skips an event type or field it does not know, with one warning, and reads the rest. `v` changes only when a type changes meaning or a key is removed.
- Facts from outside carry `seen` (git, host, walk, user); a merge seen twice keeps both.
- Every new line names its user (2.0.0-alpha.26): `for` is required and non-empty. With no git `user.name` the append is refused before anything is written ("Refused: git has no user.name here. Set it with `git config user.name "Your Name"` and run again."). Older lines with `for` null or left out still load. `pr.opened`, `pr.merged`, `pr.closed`, `claim.taken` and `claim.released` written by a ship, build or claim word also carry the signed-in host `login` when there is one. The gates that read another person's event (the re-review base, the own-claim checks, "started by" in `build next`) go through `repo.by_user`.
- The log is never rewritten. `.crav1-2/snapshot.json` is a gitignored, rebuildable cache that keeps reads fast. `python -m crav1_2 log` prints the log in true order with repeated lines skipped.

The line format, the rules and every event type are in [docs/flows/events.md](docs/flows/events.md#the-events-log).

## Generated views

`python -m crav1_2 view` builds the files people read from the log. Each starts with `<!-- generated from .crav1-2/events.jsonl, edits are picked up. Rebuild: python -m crav1_2 view -->`.

- Per spec, in `crav1/specs/<slug>/`: `tasks.md`, `verify.md`, and `status.md` (branches and pull requests, open questions with answers, approvals, claims). `spec.md` holds intent only and links to `status.md`, so a merge, a tick or a claim never changes it. `status.md` is the branch-state report; since 2.0.0-alpha.31 its first line under the title is the reminder "A feature is the capability the product gains, and a spec is the document that describes it." Since 2.0.0-alpha.45 `work-item.md` is a view too, written once the spec has a feature on Azure Boards: its first line is `Work item: <id>`, then the tasks' child items (see [Azure Boards sync](#azure-boards-sync)).
- Repo-wide, in `crav1/views/`: `build-map.md`, `claims.md`, `ready.md`, `designs.md`, and `features.md` (2.0.0-alpha.31: one row per 2.0 spec with the feature in one line, the slug, the spec and status links, and its state), linked from `crav1/sot/index.md`. Cross-spec lists show `slice › feature › item`, such as `Feed intake › feed-intake › T3 Write the runbook`.
- Committed: the per-spec views, `crav1/sot/facts.md`, `decisions.md`, `assumptions.md`, `crav1/views/designs.md` and `features.md`, the generated `crav1/sot/system/repos.md`, and the team todos `.crav1-2/todos.jsonl`. Gitignored (`crav1/views/.gitignore`) and rebuilt on every engine command: `claims.md`, `ready.md`, `build-map.md`, the snapshot cache, and the personal log `.crav1-2/events.local.jsonl`. A merge conflict in a view is rebuilt from the merged log, never resolved by hand.
- Hand edits: tick a box or change a label and the next engine command records it `by: hand`, with a one-line undo command. Deleting, adding, moving or merging lines raises one card: keep the edits (`hand-edits record`) or drop them (`hand-edits undo`). Undo appends a reverse event; the log is never rewritten.
- One-time import: `python -m crav1_2 import-1x` shows what it would do; `import-1x yes` turns the 1.x record files (build-progress, walk-progress, claims, team and personal todos) into events, removes them, and commits both in one commit, followed (2.0.0-alpha.15) by a record commit that holds only its `commit.created` line. A second run finds nothing to do.

Details: [docs/flows/views.md](docs/flows/views.md).

## One parser for slice files

Task rows, plan and spec sections, open questions with their `Blocks:` line, and pull-request numbers are read by one module, `crav1_2/slice_parse.py`. Every engine reader uses it. A pull-request number counts only from the record's own field: a task row's `(PR n)` note, or a walk record's `PR:` line and step results. The rules are the shared contract, in [docs/slice-parse.md](docs/slice-parse.md).

Every 1.x function and where it lives in 2.0, grouped into capabilities: [docs/parity-ledger.md](docs/parity-ledger.md).

## Readable references

Every card and text the engine prints names a coded item by its plain name first and its code after it, in parentheses: `Add login page (T3) waits on Approval from person A (C2)`. A tight line uses a short name and the code, never a code on its own. Task names come from `tasks.md`, labelled lines (`- C2: ...`, `### AC1: ...`) from `spec.md`, and facts, decisions, assumptions, items, cards, passages, and notes from the event log. An item with no known name shows its kind, such as `Unnamed task (T9)`. Codes stay searchable and typeable: input takes `T3` or `Add login page (T3)`. The formatting is one helper, `crav1_2/refs.py`.

## Skills and words

Since 2.0.0-alpha.27 one table, `crav1_2/words.py`, holds the 13 final skills and every word: its option words, a one-line description, the engine call it runs, the alpha that built it, and whether its name is final. Since 2.0.0-alpha.28 every word is final, and twelve skill folders ship: `add-to-sot`, `spec`, `walk`, `design`, `build`, `verify`, `ship`, `commit`, `review-pr`, `what-do-we-know`, `help` and `misc`; `review` arrives in 2.0.0-alpha.33. A skill run with no word prints the table's card (`python -m crav1_2 words card <skill>`); `words list` prints every skill with its built words, and the help skill shows the same list. Every `Run next:` names only built words; a 1.x step with no built 2.0 word yet names the final skill with the spec, for example `/crav1-2-walk <slug>`. The earlier skills fold in: starter is `add-to-sot import-repo`, import-source-changes is `add-to-sot import-changes`, link-to-spec is `spec link-notes`, scenarios is `spec add-scenarios`, ready-check is `walk ready-check`, flow-plan is `walk look-ahead`, show-sot is `what-do-we-know show-sot`, and todo is `misc`. An install removes the retired folders that its previous install record names.

## /crav1-2-add-to-sot

Capture one source as one note. Words: `from-mail`, `from-chat`, `from-meeting`, `from-session`, `from-document`, `add-fact` (2.0.0-alpha.27; the single words of earlier alphas are refused), `this-session`, `from-pr`, `pick-word` and `system-picture` (2.0.0-alpha.29), `import-repo` and `import-changes`, with `dry-run`, and `read-environment` and `map-cicd` (2.0.0-alpha.30, below). Capture words combine into one note; each records the note kind it names (`from-mail` records `mail`). A word in the invocation is taken as given.

Since 2.0.0-alpha.29 the script picks the word when none is given (`intake.pick_word`, also `add-to-sot pick-word <source>`, which writes nothing): an `.eml` file or mail headers are `from-mail`, timestamped speaker lines `from-chat`, meeting notes or a transcript `from-meeting`, this session `from-session`, a document file type `from-document`, one sentence `add-fact`, a GitHub or Azure DevOps pull request URL or number `from-pr`, and a repo folder `import-repo`. The preview and the ending say `Captured as from-mail (picked from the input).` When the input does not plainly show one word, the table's card appears once. `from-pr <pr>` reads the pull request read-only (`gh api graphql`, or `az devops invoke` with GET) and keeps the existing kinds: the description becomes `document` passages and the comment threads `chat` passages, with a flat text copy `pr-<number>.md`; the pull request record and thread status stay events. A passage the extractor marks `asked` becomes an `asked.opened` event, listed in the SoT index under "Asked of you" until an `asked.closed` (answered or skipped). A passage marked `contradicts` (a note id, `#`, a passage id) opens exactly one question that names both passages. The payload's `marks` (`used_by`, `later_for`, `waiting_for`) are `note.marked` events, shown on the note page. The data policy is on by default: phone numbers and mail addresses become `[redacted: personal data]` in quotes and copies, names stay, and every capture ending says so in one line with how to turn it off (`settings data-policy off`, the shared settings key `data_policy`). `system-picture` writes `crav1/sot/system/picture.md` from a JSON picture (components, links, an optional Mermaid block) and appends one note pointing at it; every system notes page, also `repos.md` and go-ahead's, goes through one writer, `crav1_2/system_notes.py`, which refuses any path outside `crav1/sot/system/` and keeps a hand-written `## Confirmed` section.

The engine checks the source-extractor JSON, assigns passage ids (`p-001` upward), copies the sources flat into the note folder `crav1/sot/<note id>/` after secret redaction (the value is dropped, the kind is kept; text only, so a Word, spreadsheet, slide or PDF file is converted and any other binary is refused), appends one `note.added` event, and rebuilds the views. A mail file passed as `source` (or as a `.eml` word) is copied the same way, so the note points back at it. A relative path resolves under the project. An absolute path is used as given. The engine does not try a second directory. A passage time may be `HH:MM` or `YYYY-MM-DD HH:MM` with an optional zone, and the note shows that full value. A mail passage takes the date of the message that contains the quote, not the import date and not the thread's first date. The field table is in the capture reference. The Added line uses the engine's clock and `git config user.name` (or the name the skill passes), never a speaker and never a placeholder such as person A. Quotes keep the names in the source; secret values are removed, IP addresses on the project's redact list (2.0.0-alpha.17), and, under the data policy, phone numbers and mail addresses (2.0.0-alpha.29). A public address on neither list is asked about first, with the starter's four answers (`ip_answers`); `headless` keeps it. A signature, boilerplate line, or empty quote is dropped. The default JSON omits the note body and the events. `verbose` keeps them. `plain` prints text. Do not pipe the output. `dry-run` writes nothing. When the note does not already hold a matched answer, the ending suggests `/crav1-2-spec link-notes <slug>` and does not run it. `from-sources` retired in 2.0.0-alpha.27.

A mail goes through one parser, `crav1_2/mail_parse.py`. The read-only word `mail-messages <file>` prints one object per message (`n`, `who`, `when`, `paragraphs`) with headers, signatures, boilerplate, quoted history, and secret values left out, and the skill hands that list to the extractor instead of the raw mail. On capture the same parser stamps each mail passage with its message's date (the script's date wins) and drops a quote that is only a signature or boilerplate. A quote in a message with no date gets no time, and a quote the parser cannot find is marked not checked; both are listed in the `mail` report and `mail_text`. CRLF and LF mails give the same result.

### this-session

`/crav1-2-add-to-sot this-session` reads the current chat. The skill text is the same in Cursor, Claude Code, and Codex. One card (`keep-all`, `pick-some`, `stop`) comes before anything is written. `keep-all` is recommended only when a quote was checked against a session file.

Where a session file exists, each quote is checked and a miss is marked unverified. Claude Code reads `~/.claude/projects/<encoded-repo>/*.jsonl`. Codex reads `~/.codex/sessions/` and `~/.codex/archived_sessions/` when the file names this repo. Cursor has no readable session file, and the note says the quotes were not checked.

An answer is matched to an open question by the question's words and recorded as `answer.matched`. The question stays open. A second run with the same session id adds only new passages (`note.extended`). A parked run resumes from `.crav1-2/sessions/<id>.json`.

### import-repo

The way a repo that already has code and documents starts on kit 2.0 (2.0.0-alpha.14). It asks nothing first: it scans, shows one preview, and after your one yes writes notes, events, one decision per imported decision you confirmed, and text copies of the files judged worth storing. It never commits. Since 2.0.0-alpha.18 it is citation-first: the scan groups what git tracks by folder and judges nothing; the skill gives a verdict per folder, and per file where one differs, with a one-line reason (`cite`, `store`, `convert` or `leave-out`); every tracked file without one is cited in place at the commit read. Since 2.0.0-alpha.19 prose that explains the system is stored and what is run, built or configured is cited; the client repo is read as an outside repo whether the kit lives inside it or in its own repo (`starter scan ../sample`), and `.crav1-2/repos.json` (read with `repos list`) records each repo's location and the commit imported. Notes own no files: the starter's own record, `.crav1-2/starter.json`, keeps the verdicts and stored copies. The yes is all or nothing, the preview refuses what the yes would, and citations in `show-sot` are links. A store passes one check at the preview and the yes (committed text, at most 200000 bytes, a name the copy takes) or is cited instead, and the preview's verdict table says why. Secrets and personal data are looked for only in what is written or quoted: exact secret shapes are removed always, a suspected secret is an item you answer `secret` or `not-secret`, and a stored file with an unanswered one is cited instead; candidates in cited files are only counted. No binary is stored; a document binary is converted when you say so. IP addresses are kept by default and follow the project's allow list and redact list (the settings file `settings.json` in the project folder since 2.0.0-alpha.26, shared with `/crav1-2-add-to-sot`, kept with `ip-list`); only the yes changes the lists. A rerun reuses the earlier verdicts and writes only what is new or changed. Since 2.0.0-alpha.20 a rerun adds to the note it wrote before (a changed know block, a copy stored after a verdict change or a late answer) instead of planning a second one, and says any answer it cannot apply; a stored copy holding an address that joined the redact list is rewritten; `Bearer authentication` is prose, not a token, here and in `/crav1-2-add-to-sot`. In a git repo its first yes also records the starting position for `/crav1-2-add-to-sot import-changes` (one `scan.done`). Details: [docs/flows/starter.md](docs/flows/starter.md).

### read-environment and map-cicd

`read-environment` (engine word `env read [repo <name>]`, 2.0.0-alpha.30) lists environments read-only, names only: the signed-in Azure subscription and its resource groups (`az account show`, `az group list`, each asked for names alone), and the repo host's environments (Azure DevOps through `az devops invoke` GET, GitHub through `gh api graphql`). The production guard (`env guard <name>`) runs on every name as it arrives: whole-word tokens on `-`, `_`, `.`, `/` and spaces, `prod`, `production`, `prd` and `live` mark production, and prod wins (`test-prod` is production, `product-api` is not). A production environment is marked and nothing past its name is read; every later data read goes through the guard's one door. A secret store (key vault, app settings, storage keys, a variable group) is refused even under an allowed command. With `yes` it appends one `env.marked` per new or changed mark; signed out, it says so and writes nothing. A request that names production, prod or live (`env read for test and prod`) stops before any host is asked and lists no resource. Pre-prod, shared-with-prod and prod-only resources are never read in full: one yes or no card covers all three, `env read shape` reads them for shape and connections only (names, types, setting keys, routes, timers, links and secret names; a value only when it is a resource id or a hostname), and `env read no-shape` lists them as not read, a prod-only resource in Skipped.

`map-cicd` (engine word `env map [repo <name>]`) reads the pipeline YAML with the engine's own line parser and no host: `.github/workflows/*.yml|yaml`, the root `azure-pipelines*.yml`, and the reusable workflows and templates they name. For each job that deploys to an environment it takes the environment, the branches that run it, and the stage order from `needs` or `dependsOn`, and with `yes` appends one `promotion.lined` per new or changed pipeline, environment and branch; a rerun with nothing changed appends nothing. A value given through an expression is filled in only from a plain value the files pass, else kept as written and listed as unresolved, never guessed. Both words rebuild `crav1/sot/environments.md` from the log: environment, branch, pipeline, order, production and last seen, and one line per unresolved value.

### import-changes

Brings in work committed by hand, outside the kit (2.0.0-alpha.15). You start it. What is imported: committed changes in the source, meaning the commits the event log does not name as kit work (`commit.created`), with the files they changed: code, build, test and CI/CD files, config and dependency files, documents in the source tree and product binaries. Ignored, untracked and uncommitted files and the kit's own folders are left out; a committed path the scan left out can be added to the include list. How it is stored: each change becomes one SoT note with the commit, author, date, branch and files changed, pointing at the commit; no source file is copied, and a binary is listed like any other file. The scan reads every visible branch, local and fetched, once per commit, from one position per repo, and compares by content when history was rewritten. A feature, fix or bug branch names its spec; another branch uses its recorded link or a guess the skill confirms. Each change is linked to every spec it touches, and disagreements open questions that recommend that the implementation takes precedence; when you answer that the spec takes precedence, the ending names `/crav1-2-build fix-item <slug>` for the code (2.0.0-alpha.29), and the change is nominated for it (2.0.0-alpha.37). One preview, one yes; it never edits a spec and never commits. The scripts ask nothing, so a timer or flow can call them later. Details: [docs/flows/import-source-changes.md](docs/flows/import-source-changes.md).

## /crav1-2-spec

Since 2.0.0-alpha.31 the kit writes only 2.0 specs. A 2.0 spec is one `new-spec` started: the log has a `slice.created` for its slug and its `spec.md` keeps the template's status line (`spec_new.is_2_0_spec`). `link-notes` and `add-scenarios` refuse a 1.x spec folder with a plain reason, and only `new-spec` and (2.0.0-alpha.32) `from-notes` create a `spec.md` (`paths.guarded_spec_create`: a missing file in a missing or empty folder).

### new-spec

`/crav1-2-spec new-spec <slug>` (engine word `spec new-spec <slug> [yes]`) starts a spec from one sentence. The skill restates the sentence, proposes the smallest spec and asks at most 7 questions in one turn; the engine refuses an 8th, a bad slug and a slug that already has a spec. Without `yes` it prints the note and the spec it would write. With `yes` it captures the sentence and the answers as one SoT note (kind `session`, through the add-to-sot capture path: the sentence is `p-001`, each answer the next passage with its question), appends `slice.created`, and writes `crav1/specs/<slug>/spec.md` from the template, each filled line linked to its passage (`../../sot/<note>/note.md#p-002`). It prints the reminder once, then offers `/crav1-2-ship new-branch <slug>` and never runs it.

### from-notes

`/crav1-2-spec from-notes [<notes>] [repos <name>...]` (engine word `spec from-notes`, 2.0.0-alpha.32) turns captured notes and named repos into one 2.0 spec per feature, each written by one fresh worker. Ideas, bundles and existing repos are captured first with `/crav1-2-add-to-sot`. With no stdin the engine prints one packet: the passages of the named notes (or, with `all-unread` or no note named, every note no spec has read) and a short map of each repo named after `repos` (its top-level names and README lines). A checkout the words do not name is never read. The skill's proposal labels each input intent or context and proposes the feature slugs, v0 or later, the repo map, where each feature stands in the code (`done`, `partial`, `not-in-code`) and the bulk assumptions; the engine checks it and shows one card for the whole bundle, with a question only on a slug marked mushy. With `yes` it writes one worker packet per v0 slug that has no spec yet, in one session run, and the bundle's landscape page under the system notes once (`system_notes.write_system_page`). `spec from-notes land <run>` takes each worker's sections and five-field handover: the handover is checked with `handover.check`, and each spec is written through `spec_new` with every line linked to its source passages and a `note.marked` `used_by` per source note. A bad handover writes nothing for its slug and the others land; a slug that already has a spec is skipped, so a rerun is safe. The ending reports what is left: specs waiting for a worker or an answer, specs suggested for later and not walked, specs not written and why.

### The spec lifecycle

A 2.0 spec is active, parked or retired (2.0.0-alpha.32, `crav1_2/spec_lifecycle.py`), folded from `slice.parked`, `slice.resumed` and `slice.retired`; every reader asks `spec_lifecycle.is_active`. Each word shows one preview and writes after one yes, events only:

- `park-spec <slug>` (`spec park`, option `why`): `features.md` shows the spec parked and sorts it after the active ones; `ready.md` skips it; the ready check answers "parked" with the resume word and reads no spec file; build, verify and link-notes refuse it and name `/crav1-2-spec resume-spec <slug>`; its status page says so at the top.
- `resume-spec <slug>` (`spec resume`): the spec is active again. The notes marked `waiting_for` it are listed and offered to `link-notes`; none is folded in without a card.
- `retire-spec <slug>` (`spec retire`, option `why`): lists the links in other specs and SoT notes that still point into the spec folder ("links to fix") and edits none of them. Nothing is deleted or moved; there is no `retired/` folder.
- `merge-specs <from> into <to>` (`spec merge`): `slice.retired` with `how` merged and `into` the target slice. Both histories stay, and the target's status page lists "Merged from".
- `convert-spec <slug>` (`spec convert`): the spec becomes one SoT note through the capture path, one passage per filled line of its sections, then `slice.retired` with `how` converted and the note id.

A retired spec stays retired: it is not parked, resumed, merged or converted again.

### split-steps

`/crav1-2-spec split-steps <slug>` (engine word `spec split-steps <slug> [yes]`, 2.0.0-alpha.32) reads the proposed steps on stdin and shows one card. On yes it writes the spec's `## Steps` section through the guarded spec write: one line per step, `- S1: <the outcome in one line>`, each id stable. A kept id keeps its number, a step split or merged from others names them (`(from S2)`), and a new step takes the next number after the highest the section has held, so an id never moves to another step. Only the kit's owned lines change; every other line stays byte for byte. `spec_steps.steps` is the parser a plan groups its tasks by (`make-plan`, 2.0.0-alpha.36). The spec template has the section, before Constraints.

### link-notes

Link notes that have not been read against a 2.0 spec. Words: a slug, or none for the sort, `note-<id>` (one note, for example `note-2026-11-25-outbound-channel`), `dry-run`, `resume`, and `park`. With no slug the engine hands the finder every 2.0 spec (`finder_input` with `"mode": "sort"`), the finder names the `spec` of each item or `null` when none fits, and one card (`accept-all`, `pick-some`, `skip`) covers the whole sort. An item no spec fits is left for `new-spec` and never forced into a spec; a rerun reads only the notes some spec has not read.

The engine reads the notes, the spec, the plan, the tasks, and the decisions with the shared parser and returns `finder_input`, a short JSON result: counts, the note passages, the section titles, the open questions with what they block, the open tasks, related decisions, and for each passage the spec lines that share its words, quoted, with the reason. The gap-finder agent gets that result and no file, and returns JSON. Each reply carries `model_use` next to `wrote`: `script_result`, `raw_files`, `echo`, and `judgment`, estimated as characters / 4 (see `crav1_2/measure.py`). A finder item's `note` is the id `YYYY-MM-DD-slug`; a `note-` prefix is accepted and dropped. The engine checks the JSON, builds the cards, and ranks them. Each affected item is `covered`, `silent`, `conflicting`, or `vague`, with cited passages, impact and uncertainty from 1 to 3, what it holds, and proposed text. A high-impact gap is its own card. Low-impact gaps that do not say MUST share one assumption card (`accept-all`, `change-some`, `skip`). MUST is never written as an assumption. Questions that `answer.matched` already recorded share one card: "These N open questions have answers in the SoT", with `close-all`, `pick-some`, or `skip`. An open question is a `question.opened` event shown on the status page, never a spec line; `open-question` and `ask-owner` open one, and the tasks it holds stay in the decision. Closing a question appends `question.answered` with the cited fact.

Each card has 2 to 4 hyphen-only options. Each option names its impact and its undo, and `skip` is always available. A recommendation is present only when a fact is cited. Otherwise the card names the missing fact and who could give it.

Write-back adds only `crav1-2:item` lines, each with one origin tag (`[src:]`, `[dec:]`, or `[asm:]`) and a pointer. No 1.x line is edited. `dry-run` prints the cards and the proposed items and writes nothing. When every item is covered and there is no card, the ending is `Run next: nothing needed; the spec already covers this note.`, including on `dry-run`. When the note still speaks to an open question that holds a task, that ending instead names `/crav1-2-spec link-notes` and the read is not recorded. `park` and `resume` use the session file, including from a fresh chat. The ending starts with `Run next:` and has at most one `Also recorded:` line.

### add-scenarios

Behaviour checks are Given/When/Then scenarios with stable ids:

```text
### AC1: Person A signs in with a work account
Given a work account for person A
When person A signs in
Then the start page shows person A's name
```

MUST rules and non-functional limits stay plain bullets in the same acceptance section. A data variation is one scenario whose steps name a `<column>`, followed by an `Examples:` table. The keywords Given, When, Then, And, But, and Examples stay English, even in a Swedish spec. The kit assumes no language and no test framework: a scenario is plain spec text. `spec-template` prints the 2.0 spec template (`crav1_2/templates/spec.md`).

`/crav1-2-spec add-scenarios <slug>` lists a 2.0 spec's scenarios and plain statements, and runs the scenario lint; a 1.x spec is refused. When old acceptance checks (plain bullets, such as the ones `new-spec` writes) describe behaviour, the agent drafts one scenario for each, and the engine shows one card: `convert-all`, `pick-some`, or `skip`, with no recommendation (only the spec owner knows whether a scenario says what the check meant). On yes the engine replaces those lines and keeps every other line. An id the old check had stays. A MUST rule or a limit is never converted. `dry-run` writes nothing. The write is refused when the spec changed since the card.

`lint` checks every spec's scenarios: duplicate and missing ids, a missing Then, steps out of order, a malformed keyword (`given`, `Then:`, a keyword with no text) or one in another language, a step that names an id (`AC`, `C`, `Q`, `S`) the spec does not have, a MUST inside a scenario, and an example table that does not match its steps. Each finding carries its own line, sorted by line, and `lint` prints them as JSON and as `text`. `scenario_report` in `crav1_2/scenarios.py` returns the parsed scenarios (each step with its keyword, text, and line) and the findings as plain data. CRLF and LF specs give the same report. `scenarios.scenarios_without_tests` lists each scenario `ready_check_rows` parsed whose test is empty, and the scenario findings for that spec; since 2.0.0-alpha.34 the ready check reads the event log only and does not list them. This build does not look for a covering test.

## /crav1-2-walk

### the walk

`/crav1-2-walk <slug>` (a slug and no word, 2.0.0-alpha.34) runs a 2.0 spec through the tighten-and-plan flow part by part, one fresh worker per part, and only through `flow next`:

```bash
PYTHONPATH=v2 python -m crav1_2 flow next tighten-and-plan <slug> plain
PYTHONPATH=v2 python -m crav1_2 part-start tighten-and-plan <slug> <part>
PYTHONPATH=v2 python -m crav1_2 part-finish tighten-and-plan <slug> <part> handover-file <path>
```

`flow next` writes nothing. It names the next part (the first one you have not finished, or one reopened by a changed input, `part-reopen` or a kept architecture finding whose `where` names it) and the short packet for its worker: what it reads and writes, and the previous part's handover. The first card of a walk runs the architecture check and offers the security check once; a new spec's walk runs carte-blanche too. `part-start` writes `part.started`; `part-finish ... handover-file` stores the worker's handover (secret-redacted, at most 2,000 characters) on `part.finished`. An edit to one section reruns only the parts that read it. Resume reads only your own part events, so another user's finish never skips your part. With neither a slug nor a word the skill shows the words card. The spec parts are `tighten` (sharp issues, one at a time), `code-check` (the spec against committed code, `repo <name>` beside the kit) and `patch-catalog` (a fixed list of spec patches): `skills/crav1-2-walk/references/spec-parts.md`.

### ready-check

Read-only. It says which tasks of one 2.0 spec are ready, which wait and on what, and which are held or blocked. It writes nothing.

```bash
PYTHONPATH=v2 python -m crav1_2 ready-check <slug> plain
```

Words: the slug (required), `user <name>` (whose claims count as yours; default `git config user.name`; claims are matched through the events written for that user), `plain`, and `repo <path>` last. Options are words, not flags.

Since 2.0.0-alpha.34 the engine reads **only** `.crav1-2/events.jsonl`, folded. Each task's state comes from `view_model.task_states`, the one task-state function the walk, `crav1/views/ready.md` and `build next` share, so the three give one Run next. It reads `task.*`, `claim.*`, `approval.*`, `verify.recorded`, `pr.*`, `branch.created` (its `base` gives the merge order), kept findings that block the plan and (2.0.0-alpha.35) the live question holds: a task is held by a question only when a `question.held` scope covers it, and **a question with no hold blocks nothing**. A task with no `after` waits on nothing; no wait is inferred from order or position. The rules that stay from the 1.x reader: merge waits, merge order (a merge deadlock and a branch loop block), release gates (an approval with the role `release`), approvals and their recorded yes, and claims. The JSON has `result` (`ready`, `ready-partial`, `not-ready`), `counts`, `tasks` in dependency order (each with its bucket, reason, and who it waits for), `can_start`, `held`, `findings`, `problems`, `not_checked` and `read`. `text` is the plain reply, ending with one `Run next:` block. Tasks are named plain name first, id in parentheses, as in `Add the refund route (T2)`.

A broken event log is listed as a problem. Scenarios without a test are listed by the spec words (`add-scenarios`, `lint`), not here: the ready check reads no spec file. Notes on the event-log check are in `docs/ready-check-parity.md`.

### look-ahead

`/crav1-2-walk look-ahead <slug>` prints the rerun plan of the tighten-and-plan flow; `look-ahead show`, `look-ahead check` and `look-ahead parts <slug>` show the flow, check it, and list each part's state. It writes nothing. See Parts and flows below.

### edit-task

`/crav1-2-walk edit-task <slug>` adds the tasks you say in chat to a slice through the engine word `task-add <slug> "<label>" [after <task|S#>...] [step <S#>] [covers <ids>] [checks <words>] [files <globs>]`, which appends `task.created` (and `slice.created` for a new slice) and rebuilds its `tasks.md`. `after S1` waits on every task of an earlier spec step. Each task shows a preview and waits for one yes.

### make-plan and review-plan: the plan

Since 2.0.0-alpha.36 (Walk III, Gate A) the walk writes the plan and cuts the tasks, through the engine word `plan`:

```bash
PYTHONPATH=v2 python -m crav1_2 plan check <slug> plain     # stops on a missing primary user, v0 or non-goals
PYTHONPATH=v2 python -m crav1_2 plan missed <slug> plain    # what the plan may miss, before any task is cut
PYTHONPATH=v2 python -m crav1_2 plan write <slug> plain     # one JSON object on stdin; one recap card, then yes
PYTHONPATH=v2 python -m crav1_2 plan review <slug> plain    # the plan review's next finding, one at a time
PYTHONPATH=v2 python -m crav1_2 plan patch <slug> <FN> split-task|add-verify|add-wait|fix-covers ... [yes]
```

- **plan.md is reasoning only.** It holds the build constraints, the approach, the files likely touched (from the code-check part), the built pieces the plan works around (read from the spec's work branches on the log, never changed) and the risks. No task, check box or acceptance line goes in. `plan check` stops first when the spec has no primary user, no v0 or no non-goals, is parked or retired, or has a question that holds planning.
- **Tasks are events.** `plan write ... yes` cuts the tasks as `task.created` events with `step`, `covers` (the acceptance ids or step ids a task proves), `checks` and `files` (path globs in the code repo). The cut is grouped by spec step. A task waits only on what its `after` names (a task, an earlier task of the cut, or an earlier step); no wait is ever inferred. The trace from spec to task reads `covers` only, and verify reads `covers` first, then the refs a label names.
- **Kinds are checks values.** There is no kind field. `manual` in a task's checks makes it a guided task, and the cut writes its steps file at `crav1/specs/<slug>/manual/<task>.md`. `host-setup` makes it a host-setup task. Any other task is a build task, and it names the linter (`lint`) and at least one verify kind (`unit`, `integration` or `e2e`). The guided and host-setup runs come later; this alpha only plans them.
- **The review, one finding at a time.** The `review-plan` part runs `/crav1-2-review check-plan <slug>`, then takes its findings one card at a time. A finding about the plan is fixed from the fixed patch catalog (split a task, add a verify kind, add a wait on a real dependency, fix what a task covers) or struck with a why. A finding whose `where` starts with `spec.md` goes back to the spec part that writes that section, through `part-reopen`. A finding with `blocks: plan` holds the plan through its question's hold until the question is answered.

**Gate A, in plain steps** (one sentence to a merged pull request, on 2.0 alone):

1. `/crav1-2-spec new-spec <slug>` with one sentence; then `/crav1-2-spec split-steps <slug>`.
2. `/crav1-2-walk <slug>`: the gates first, then each part in one fresh worker. `plan-approach` runs `make-plan`, `cut-tasks` checks the cut, and `review-plan` walks the findings. The walk ends with `/crav1-2-walk ready-check <slug>`.
3. `/crav1-2-ship new-branch <slug>`, then `/crav1-2-build build-task <slug> <T>` for each ready task.
4. `/crav1-2-verify verify-tasks <slug>`.
5. `/crav1-2-commit and-push <slug>`, `/crav1-2-ship open-pr <slug>`, then `/crav1-2-review-pr review-pr <pr>`.
6. `/crav1-2-ship merge-pr <slug>` once every check is green: a merge commit, never squash.

`tests/test_gate_a_flow.py` replays these steps on synthetic data in both setups, with every host call replayed from `tests/host_fixtures/`.

### open questions and holds

Since 2.0.0-alpha.35 (A11 D6, A2 D12, decision 42) the open questions live on the event log only: a question is `question.opened` minus `question.answered`, and no reader opens `spec.md` to find one. Holds are events with a scope. `question.held` with scope `full` holds every task of the spec, and with a step (`S2`) only the tasks whose `step` is S2; `question.unheld` (`answered`, `met` or `lifted`) lifts them. **A question with no hold blocks nothing.** A finding that blocks planning opens a question held `full`; `merge-pr ... for-release` lifts a hold whose `waits_for` names the merged pull request's number, its branch or its target branch; since 2.0.0-alpha.47 the bare word release meets nothing, and `question.unheld` carries the `scope` it lifts, so a hold of the same question the merge did not meet stays.

Seven words share one engine word, `question`. Each that reads questions takes a spec slug, `for-design <topic>` (one design topic's questions) or `all-open` (every open question):

| Word | What it does |
| --- | --- |
| `list-questions` | The open questions with their holds and matches, what is asked of you, the notes that may answer them, waiting approvals and a count per person. Writes nothing. |
| `settle-questions` | One card per open question. The answer goes into the right spec section through the guarded spec write; a contradicted line gets a `**Conflict:**` line that names both sources instead. Then `question.answered`, and `question.unheld` when it was held. |
| `hold-tasks <question> scope full\|S2` | Shows which tasks the hold covers, then appends `question.held` after one yes; `waits-for <text>` names what it waits for. |
| `record-approval <slug>` | Lists the approvals, requests one (`request <role> holds <T>...`) or records the named person's yes for its role. One role's yes never clears another role's approval. |
| `draft-questions ... as-mail\|as-agenda\|as-chat` | Every fitting open question for one person, in one plain draft. |
| `draft-reply` | Lists every open question asked of you and drafts one plain reply; after you sent it, `sent yes` closes them. |
| `research-request <question>` | A self-contained research request, tracked as one open question for the role. |

A draft says "feature", names no kit word, task handle or kit path, and passes the shared posted-text check. It is printed in chat; nothing is sent and no file is written. The references are `skills/crav1-2-walk/references/questions.md` and `drafts.md`.

## /crav1-2-design

A talk about one design topic that saves only what you confirm (2.0.0-alpha.13). `/crav1-2-design <topic>` opens it; a new topic takes its end state in one line. A decision needs the question, at least two options, your pick and the reason; the session offers it on a clear pick (`yes`, `edit`, `not yet`) or when you type `decide-question` (2.0.0-alpha.28). Your concerns and ideas are saved in your own words; a check becomes an open question with who and since when. The session never recommends a next step. `current-status` shows the picture, `park-topic` (or `end-session`) saves where you were and queues `/crav1-2-add-to-sot this-session`, and `design commit <topic>` puts the log and the design views in one commit (2.0.0-alpha.15: then a record commit with its `commit.created` line). `crav1/views/designs.md` is the record. Since 2.0.0-alpha.16 you can ask for stages you name (each reads decisions and shows "needs another look" only when one of them gets a different pick), and say `go-ahead` to copy a finished design into `crav1/sot/system/architecture.md` under "Decided, not built yet", with one decision record per live decision, after one review card. The session never suggests either. Details: [docs/flows/design.md](docs/flows/design.md).

Since 2.0.0-alpha.40 ("Design finish"): each topic works in its own sandbox, `crav1/design/<topic>/`, with or without a branch; its state is the log, so it gives the same files on `main` and on a branch, and only kept reviews and `.md` exports are written there (exports keep only `.md` in git; a `.pdf` or `.docx` goes to the Downloads folder). No word or no topic shows the topic list. A new topic runs carte blanche once, on the topic and the spec it links (`--spec`), never at go-ahead; the architecture critic runs whenever you ask, and go-ahead shows its kept findings. Go-ahead links open questions instead of copying them, previews the draft ADRs read-only, stores diagrams drawn in chat, and writes only `crav1/sot/system/` and a spec's `adr/`. A small fix becomes a `small-fix` nomination; a requirement goes through capture and its note is linked into the design. A topic with no spec opens its pull request only on a branch, with `/crav1-2-ship open-pr for-design <topic>`, which records `design.pr`. `ui-design <slug>` is a trial word: no UI, unclear, or the screens, stored under `crav1/specs/<slug>/ui/` only after a yes.

Since 2.0.0-alpha.44, `export-proposal <topic>` writes the design as a short and a technical proposal: `.md` in the topic's `exports/`, `.pdf` and `.docx` in your Downloads folder (see [Export and import](#export-and-import)).

## /crav1-2-build

Builds the tasks of a slice (2.0.0-alpha.23; final words 2.0.0-alpha.28). `build-task` builds one task and `build-branch` builds every open task of a branch, one after another; the walk runs on your own computer and starts a fresh worker, the `crav1-2-build-task-agent` agent, for each task. The walk never builds a task in its own chat: it passes each worker only the slug, the task, the branch, the repo name and the handovers that task depends on, and keeps one status line per task. The worker builds, checks quietly, commits through `commit ... handover-file`, and returns a status and a five-field handover of at most about 12 lines; a worker that runs out of room stops (`overrun`) and the task is split, never compacted. `launch-build` (optional) runs the same walk on the build machine through the launcher (`CRAV1_RUN_LAUNCHER`, 120 minutes), and `launch-result` records what it made. `fix-item` takes the fix queue one item at a time, `fix-bug` names the lane of one bug you name (`seen-in-ci` and the other `seen-in-` words say where it was seen), and `build-change` builds one change under a spec. The engine words under it are `claim`, `nominate` and `build` (`next`, `map`, `handover`, `stop`, `split`, `brief`, `launch`, `status`, `result`, `tick`, `live`, `cause`, `change`, `guided`, `host-setup`). A live task waits for its recorded live yes (`build live`); `CRAV1_CONTEXT_TOKENS` sets the context floor. Each write shows a preview and waits for one yes; nothing writes to a host. Details: [docs/build.md](docs/build.md).

### The four ways in (2.0.0-alpha.37)

Building starts in one of four ways, and every fix goes through one shared root-cause page:

1. **Tasks**: `build-task` and `build-branch`. `build next` picks the branch per task from the log; a task on another person's branch, or under their claim, waits and offers two ways: switch to their branch and work with them, or build other tasks on your own branch. Their claim is never acted on. `build handover show` prints one **task card** per task first: the handle, `covers`, `checks`, `files`, the tasks it waits on and the spec lines it covers, plus the root-cause line for a task cut from a bug. A guided or host-setup task is a `checks` value (`manual` or `host-setup`), never a kind field; see below (2.0.0-alpha.38).
2. **`fix-bug`**: names the lane of one bug. The Build lane and the new CI check lane (`seen-in-ci`) go on to the root-cause page; a bug seen in a meeting or a captured note comes here too.
3. **`build-change <slug> "<change>"`**: a change under an existing spec becomes one task of it; with no spec yet, a one-sentence spec is written first through `spec new-spec`.
4. **Nominated items**: `fix-item` is one fix word for verify gaps and nominations. Its queue: failed tasks, tasks claimed done but unverified, stopped tasks, then the open nominations, oldest first. The rule is the smallest change that removes the confirmed cause, one fresh worker per item.

**The root-cause gate.** `build cause <slug> "<bug>"` confirms a bug first: reproduce it or cite the evidence, name the cause in one line, record it. A bug with no confirmed cause never reaches the fix options. Then one card offers **full** (remove the cause and add a regression test, recommended), **now** (a stopgap; the nomination stays open with `fix now` and tracks the leftover cause) or **in steps** (tasks cut through `task-add`, each linked to the nomination).

**Nominations** are events: `nomination.recorded` (kind `bug`, `change`, `finding`, `thread` or `small-fix`) and `nomination.closed`. `nominate list|add|dismiss` is the engine word, and `import-changes` nominates the change when you answer that the spec takes precedence. Build endings carry one line, `N items nominated: /crav1-2-build fix-item <slug>`. `nominate dismiss` is the only user word that closes one; a fixed nomination closes only through the shared close-check, once it is both verified and merged.

### Builds verify themselves (2.0.0-alpha.38)

- **Ticking at verify.** A task ticks done when it is verified: `verify record ... verified` appends `task.ticked` with `seen: verify` in the same yes. A failed or unverified row on a done task whose branch is not merged unticks it. `merge-pr` keeps its tick as the safety net: after the merge, `build tick` ticks the merged branch's tasks that are still unticked.
- **The automatic verify.** After the last task, a range or spec build (`build-branch`, `launch-result`) verifies the tasks it just built, with no card, then runs `/crav1-2-commit and-push` and `/crav1-2-ship open-pr` under the one start yes. A single-task build (`build-task`) verifies its task the same way and ticks it when verified; the push and the pull request keep their own yes. `verify after-build <slug> [branch <name>] [task <T>]` (read-only) lists what is left to verify and each task's proof line from its `covers`. A failed task informs, suggests `/crav1-2-build fix-item`, and does not stop the build; the pull request stays a normal one, never a draft.
- **The shared close-check** (`crav1_2/close_check.py`). One function runs after `merge-pr` (an engine merge or a merge seen on the host) and after `verify record`. It closes each kept security finding (`finding.closed how: verified-and-merged`) and each full-fix bug nomination (`nomination.closed how: fixed`) once every task that links it is both verified and merged. It reads only the current user's verify rows and merges (`repo.by_user`) and is idempotent; nothing else writes those closes. A fix task names what it fixes with `task-add <slug> <T> links FN-xxxx|NM-xxxx`.
- **Guided tasks** (`checks: manual`). Steps a person follows, in `crav1/specs/<slug>/manual/<T>.md`, each with its read-only check. `build guided <slug> <T>` shows them; `build guided <slug> <T> done how "<evidence>"` records one verified row and ticks it (`seen: user`), with no pull request. The build stops at a guided task without counting it as a failure.
- **Host-setup tasks** (`checks: host-setup`). The worker drafts an idempotent apply and a read-only check under `infra/github/<slug>/` or `infra/ado/<slug>/` in the code repo. `build host-setup <slug> <T> apply` is refused until the live yes is recorded (`build live`); verify runs the check only (`build host-setup ... check`). A script that sets or holds a secret is refused: secrets stay manual.

## /crav1-2-verify

Checks a built slice task by task against its spec (2.0.0-alpha.24). `verify-tasks` (or a bare slug) runs `verify deps` first (podman, then docker; a dependency that is down gets `start`, `skip` or `stop`), then one fresh worker per task, which runs the task's evidence and returns a status and a five-field handover; the skill records each row with `verify record` after one yes for the batch, ticks acceptance boxes only from passing rows (`verify tick-acceptance`), and replies with `verify next`. From 2.0.0-alpha.28 the fix queue (failed, claimed done unverified, stopped) and a bug's lane are `/crav1-2-build fix-item` and `fix-bug`. Status words: verified, failed, claimed done unverified, stopped, not built, waiting. `verify record` appends `verify.recorded`, and a verified row ticks its task (2.0.0-alpha.38); nothing writes to a host. Since 2.0.0-alpha.38, `suggest-tests` keeps or dismisses the tests a fresh worker suggests (`verify suggest`, `suggestion.recorded`; the latest record wins and `bring-back` brings a dismissed one back; add-scenarios and make-plan show the kept ones), and `explore-test` runs an exploratory pass of a built spec whose real bugs become `nomination.recorded` (kind bug) for `fix-bug` (`verify explore`). Details: [docs/verify.md](docs/verify.md).

## /crav1-2-ship

Takes a change from a work branch to a merged pull request (2.0.0-alpha.22; final words 2.0.0-alpha.28). `new-branch` makes the work branch (`from-branch <name>` stacks it on another), `catch-up` merges its remote copy and its recorded base in, `open-pr` opens or updates the branch's pull request with a plain body the engine builds, `merge-pr` merges it with a merge commit only when every check is green (`pr <n>` picks one, it asks when two or more are open; `keep-branch` keeps the source branch, which also stays while another pull request goes into it; a reviewer's changes-needed blocks until `merge-anyway`; tasks tick when verified, and the merge ticks what is still unticked as the safety net, then runs the shared close-check), `tidy-up` switches back to the base branch and removes the merged branch, and `release-pr` opens the release pull request, its pair from the promotion lines `map-cicd` writes (2.0.0-alpha.30). After a merge the ending lists the latest run on the base branch of each pipeline mapped to it, read-only, and a failed run names `/crav1-2-build fix-bug <spec> "<what fails>" seen-in-ci`. `show-promotion <branch>` says, read-only, where a branch's commits stand in each environment; tasks said in chat go through `/crav1-2-walk edit-task` (2.0.0-alpha.27). The model drafts the pull request title and a few plain lines; the engine does the exact work through the `ship` word. Everything posted outside the kit passes one plain-text check, `review plain`. Each write shows a preview and waits for one yes. Base branches are refused, nothing is forced, rebased or squashed, and a host that cannot be reached writes nothing. With the kit in its own repo, `repo <name>` picks the code repo from `.crav1-2/repos.json`. Details: [docs/ship.md](docs/ship.md).

## /crav1-2-commit

Commits the files you name (2.0.0-alpha.28), in the commit style from the settings (`commit_style`, default `house`), with or without a spec: on any work branch a commit needs none, and on `feat/<slug>`, `spec/<slug>` or `fix/<slug>` of a recorded spec it takes the spec's work item mention, read from the spec's `work-item.md` (since 2.0.0-alpha.45 the generated view of its `workitem.linked`): `#<id>` on Azure DevOps, `AB#<id>` on GitHub. `main`, `master`, `develop` and `release/*` stay refused, with the branch named, and a task commit on `spec/<slug>` is refused. `and-push` commits, then pushes; every push catches up first by merging (the remote's copy of the branch, then its recorded base), rebuilds a conflict only in generated views from the merged log, and stops on any other conflict with the files listed. Ship no longer offers commit or push. Engine word: `commit [<slug>] files <path>... message "<text>" [and-push]`. Details: [docs/ship.md](docs/ship.md).

## /crav1-2-review

Reviews kit work with one fresh, read-only agent (2.0.0-alpha.33, A4 D1 to D4, A5 D6). Words: `check-architecture`, `check-security`, `carte-blanche` (an open critic run with no checklist) and `check-plan <slug>`, each with an optional target after it: none for the system notes, a 2.0 spec slug (a parked or retired spec, or a 1.x spec folder, is refused), a design topic, or a change (a branch, a pull request the log knows, or a commit range; `repo <name>` for a code repo beside the kit). A word that names more than one target shows one card. The engine word is `critique`; `review` stays the pull request review.

The engine builds the agent's packet (`critique packet`): the checklist, what the target holds, and the findings already recorded. The agent (`crav1-2-architecture-critic-agent`, also for carte blanche, `crav1-2-security-review-agent` or `crav1-2-plan-review-agent`) reads only that packet and returns one JSON answer. `critique record` checks every field by script: one missing or bad field refuses the whole answer and nothing is written. After one yes it appends `review.ran` and one `finding.recorded` per finding, numbered and kept, each with an `FN` handle; a finding that blocks planning opens one question that names its handle (the hold comes in 2.0.0-alpha.35). `strike FN-xxxx why "..."` strikes one, and `bring-back` lists the struck findings on a target and keeps the picked ones again; the latest record wins. `check-plan` with no plan says no plan exists yet and builds nothing.

Kept security findings are listed on the generated page `crav1/sot/system/security.md`, open first, then closed, each with its handle, severity, target and day. A kept security finding closes only through the shared close-check (2.0.0-alpha.38), once every task that links it is both verified and merged; the page then moves it to its Closed table. The review text stays in chat; nothing is written under `crav1/design/` unless you ask with `keep-review <topic>`, which writes the text, secret-redacted, to `crav1/design/<topic>/reviews/<YYYY-MM-DD>-<check>.md` and nothing else. The architecture ending never names the security review; every ending names words from the table. Details: [docs/review.md](docs/review.md#kit-review-not-pull-request-review-200-alpha33).

## /crav1-2-review-pr

Reviews a pull request (2.0.0-alpha.24; final words 2.0.0-alpha.28). `review-pr` (or a bare pull request) picks it, reads its state, checks, threads and the diff from the refs on disk, reviews each area against the spec, the tasks and the verify report (and says when no plan exists yet), drafts the review block, and asks one question before anything is posted: post, I'll post it myself, or do not post. `re-review` reads only the commits and files since your last recorded review (`full-review` reads all of it). `pr-status` says where the pull request stands and writes nothing. `answer-threads` works the threads waiting on you as the author, one commit per thread; you post the drafted replies, each checked with `review plain` first. Engine word: `review pick|read|areas|threads|fix-plan|draft|record|post|posted <pr>`, and `review plain` (text on stdin); only `post` and `posted` write, each appending `review.posted` after `yes`.

Since 2.0.0-alpha.39 the review records what it finds as events and never repeats a point. `review draft` reads every comment and review already on the pull request and skips each point already raised, saying which and where; nothing new posts nothing. `review findings` records the findings (`finding.recorded` kind `pr`, with `FN` handles that `strike` and `bring-back` keep), `review thread` records a thread as the script read it (`thread.recorded`, with the signed-in login), and `review nominate` puts the thread fixes in the fix queue for `fix-item`. A thread reply is never a review, the recorded head is the head read on disk (a moved head is refused and names `re-review`), the re-review base is your own latest review, and one reviewer's review never clears another's changes needed. The open security findings show in one chat line that is never posted. `ship release [<source>] [into <target>]` opens or updates the release pull request (for example `develop` into `main`, from the `promotion.lined` events in the log) with a body from the record. Details: [docs/review.md](docs/review.md), [docs/ship.md](docs/ship.md).

## /crav1-2-what-do-we-know

Show words: `show-sot` (the index), `show-facts`, `show-decisions` and `show-assumptions`; the engine words are `show-sot`, `show-sot facts|decisions|assumptions|about-<topic>`. They are the quick SoT viewers and write nothing. A broken pointer is reported in the reply, not written into the view. That includes a missing note file, a missing passage anchor, a cite that is not a passage, and a fact that points at a missing note. An `about-` header keeps an acronym the notes use, so `about-api` renders as `# About API` when the notes say API. Since 2.0.0-alpha.27 `show-sot` and `show-state` never rebuild views or record hand edits, so with views on they write nothing.

Since 2.0.0-alpha.41 ("Find out what is known I"), one shared read answers the rest: `known read` reads the SoT notes, the specs, the system notes, the glossary, code (the kit's own repo, or a code repo beside it with `repo <name>`), the event log and the saved environments page in one pass with a size cap, and every hit names its source (a file and line, or an item's handle). Command words are starting lenses, not narrow walls (decision 54): `known-about <topic>` reads the SoT notes first, `where-we-stand <slug>` one spec's headings and its questions, holds and tasks, `explain-system [<question>]` the system notes and glossary, `explain-tech <technology>` code and the specs, and `explain-code <file|function|diff>` walks the code in run order. When the first area holds little (fewer than two hits), the answer widens across the other areas, says so, and names the areas each part came from. With no word, a question or a target is answered widely across every area; the card shows only when there is neither. `focus-security` puts kept security findings and `security.md` first, `focus-pending` open questions, holds and unverified tasks, and `only-mine` keeps what the log says was written for you (`repo.by_user`). Nothing is read live without `read-live-now`: it runs read-environment first, with the production guard on every name (a production resource stops at its name), and only then cites `crav1/sot/environments.md` with each row's date; the first run previews, and its yes saves only what read-environment saves. `explain-tech <technology> keep-note` keeps the answer as one AI note under `crav1/sot/ai-notes/`, marked `ai-summary`, after a yes; with `in <slug>` one `note.marked` (used_by `spec <slug>`) links it to that spec. Kept AI notes are only in that folder.

Since 2.0.0-alpha.42 ("Find out what is known II") three more kinds of word sit on the same shared read, each a starting lens that widens. The glossary lives in the system notes at `crav1/sot/system/glossary.md`, one row per term in sorted place, each with its meaning and the source that states it; a meaning no source states is marked "to be researched", and the page is written only through the system notes' one writer. `look-up [<term>]` shows the glossary, or one term with its sources, and widens to the notes, specs, system notes and code when the glossary has no row; with `as-file` it writes only the working copy `glossary-list.md` in the project folder, which git ignores. `research-terms [<terms>]` captures a meaning found in chat or on the web as a note first, through add-to-sot, and only then adds it to the glossary with that note as its source. A glossary gap never becomes a question: no word opens one. `recheck-repos [<repo>] [changed-since <ref>]` runs the walk's code-check part over the specs and numbers what it finds, code no spec covers and spec claims the code no longer bears out; the ones you keep are review findings (`kind: recheck`), a dismissal is the same finding struck with its why, and `bring-back` keeps it again. It writes no repo note: `repos.md` stays generated from the repo record. The six report words `report-feature-short`, `report-feature-full`, `report-change-short`, `report-change-full`, `report-build-short` and `report-build-full` are written for people outside the kit: they say "feature", never "spec", carry no kit words, task handles, kit paths or kit bookkeeping, and pass `review plain feature`, the posted-text check with its new positive check that the text says feature where it names the capability. The full feature report draws C4 levels 1 and 2 with text, and level 3 when the plan describes the built pieces. A report is printed in chat and nothing is written in git; `save-copy` puts one copy outside the repository. The data-model and playbook reports come later. Apart from these and a kept AI note, the skill writes nothing.

## /crav1-2-help

Since 2.0.0-alpha.43 (C002, C005, C008, C132 to C134) the help skill has five words, each read-only (engine word `guide`); every answer ends with the reminder sentence (decision 35).

- `ask-kit <question>` (`guide ask`, `crav1_2/help_ask.py`) answers from the kit docs in a fixed order: the words table, this README, `v2/docs/` (not the parity ledger), then the skill files. Every answer line cites a file and line. Install copies this README, the changelog and the docs beside the engine, so it works at user level too.
- `next-step [only-mine] [with-designs]` (`guide next`, `crav1_2/help_rank.py`) ranks the open work by one fixed rule from the event log: held questions, kept security findings (counted as work), failed or unverified tasks, ready tasks (the walk's own task states), then open nominations; `with-designs` adds the open design topics. An item shows once, at its highest rank. `only-mine` keeps the items the events written for you name (`repo.by_user`). It gives the walk's route position (the next part of the tighten-and-plan flow) for the first item's spec, and its Run next is the first item's command. With nothing open it lists the starters from the workflow order.
- `list-skills` (`guide skills`) is the words table with the six starters and the one engine call every host runs, `python -X utf8 -m crav1_2 <words>`.
- `name-table` (`guide names`) is every 1.x command and every skill an earlier alpha built, with its new name, the skill and word it was folded into, or why it is later or dropped (`words.ONE_X`, `ONE_X_ELSEWHERE`, `BUILT_TO_FINAL`).
- `whats-new [<version>]` (`guide news`) reads `CHANGELOG.md`: the summary of the newest section, or of one version, with its line. Since 2.0.0-alpha.47 `whats-new since <version>` (`guide news since <version>`) lists every newer section, newest first, each with its summary and its line. It takes `x.y`, `x.y.z` or a full pre-release such as `2.0.0-alpha.44` and compares them in release order. A malformed version is refused, and when nothing is newer it says so.

Command words (2.0.0-alpha.47): a word is a hyphenated multi-word name, two or more lowercase words joined by hyphens, with digits allowed (`move-from-1x`). It always has one hyphen at least, so it is never read as prose. A new word goes into the words table (`crav1_2/words.py`) first; the cards, the `Run next:` lines and the skill text come from it. The split (2.0.0-alpha.49): the words a user types after a skill live in the words table; the engine sub-words they run (`report <what> short|full <target>`, `import-1x`) live in the engine's usage text (`crav1_2/cli.py`) and the table's engine column. This alpha restored the briefed names, with no alias for the shortened ones: `where-we-stand <slug>`, `move-from-1x`, and the six report words `report-feature-short`, `report-feature-full`, `report-change-short`, `report-change-full`, `report-build-short` and `report-build-full`.

## /crav1-2-misc

Upkeep since 2.0.0-alpha.43 (C037, C143 to C146), next to the todo words:

- `update-kit [to-version <v>]` (`update kit`, `crav1_2/update.py`) lists the `v2.0.0-*` release tags of the kit source the install record names (the origin of the kit checkout you installed from), takes the newest or the one you name, clones that tag into a temporary folder outside every project, and reruns its `install.py` at user level with your vendors kept. After the same yes it writes `version_pin` into the project's `settings.json` (not committed). It never fetches into, commits or pushes the project. A pin that differs from the engine that runs is a warning in `update-kit` and in `/crav1-2-walk ready-check`.
- `add-vendor codex` and `remove-vendor codex` (`update add-vendor|remove-vendor codex`; `install.py add-vendor|remove-vendor codex`) install Codex at user level, the skills only, under `~/.codex/skills/` with `$crav1-2-` commands until the swap-over (decision 25). Claude Code and Cursor are always installed. The install record lists the vendors (`vendors`) and the kit source (`source`), and a later install keeps the vendor list.
- `list-flags`, `flag-on <flag>` and `flag-off <flag>` (`update flags|flag-on|flag-off`) keep the early-access flags you turn on in the personal settings key `flags`, in the git-ignored `settings.local.json`; the shared file refuses it. The 1.x `kit2` flag is not touched (C147, at 2.0.0).
- `move-from-1x` runs the engine word `import-1x [with-designs] [yes]`, which since 2.0.0-alpha.43 is the whole move (`crav1_2/move_1x.py`): one preview, one yes, one import commit, then the kit's record commit that names it. It brings in the 1.x record files and authored `tasks.md` from both spec folders (a task with no `(after:)` waited on the one before it, written as an explicit `after_tasks`), the 1.x specs, plans and spec parts into `crav1/specs/` with their open questions, `Blocks:` holds (`question.held`, scope full), approvals, verify rows, `Synced at` lines (`scan.done`) and pull request notes as events, notes, sources and research as notes with flat secret-redacted text copies (never a binary), the system notes, the environment marks and promotion lines as `env.marked` and `promotion.lined` where a line names what 2.0 needs (both files are kept as a note), design topics with `with-designs`, `.crav1/kit.json`, `flags.local.json` and `chain.json` merged into the settings files and cleared, and the Markdown todos converted to JSONL. Every event carries the importing user. The 1.x files are removed once carried over, so no 1.x file that 2.0 reads is left. The 1.x paths are import-only constants in `names.py`; there is no runtime path map.

Since 2.0.0-alpha.26 todos are script-owned JSONL in the project folder. Team todos are in `.crav1-2/todos.jsonl` and are committed. Personal todos are in `.crav1-2/todos.local.jsonl`, which `.crav1-2/.gitignore` lists. Personal is the default, also for every auto-captured todo. Words: `add-todo` (or `add-todo team-list`), `list-todos` (`team-list`, `personal-list`), `show-reminders`, `close-todo`, `reopen-todo`, `set-reminder`, `move-todo`, `pickup-todos`, `sweep-done`, and `convert-todos`; the engine words are `todo add|list|reminders|close|reopen|remind|move|pickup|sweep|convert`. A todo's code looks like `td-ab12cd`. There is no generated todos view; `list-todos` shows them.

Both files are append-only and safe for parallel sessions: each line is one JSON object, one change, written with one append, and the newest line for a todo wins. `.crav1-2/.gitattributes` gets `todos.jsonl merge=union`, so a git merge keeps both sides. The Markdown todos of an earlier version (`.crav1/todos.md`, `.crav1/todos.local.md`) are not read: `todo convert` counts them and `todo convert yes` writes them as JSONL, folds both forms, and removes the Markdown only when they are identical. A mismatch changes nothing and says what differed. It never commits. The team file never holds a customer's or a person's name: an e-mail address, an @handle, and any name the project already knows (SoT speakers, git authors, the git user) are refused there.

The kit cannot fire on its own. Reminders show at session start (each 2.0 skill runs `todo reminders` first, which writes nothing) and under every engine ending. When a run finds todo candidates (a passage labelled `todo` or `open`, or an open question it wrote), its ending ends with one card that proposes them. Nothing is added until the answer.

A todo is done when its task is ticked in `tasks.md`, its pull request is merged (`Merge pull request #N`), or its `## Approval needed` item has an `Approved:` line. Lists show that without writing. `sweep` and every todo write record the close line. A todo is not a task: when one names a spec and reads like work, `list-todos` offers `move-todo`, which closes it as moved and names `/crav1-2-add-to-sot add-fact` with `/crav1-2-spec link-notes`, or `/crav1-2-walk <slug>` for the plan. It does not edit the spec.

## Export and import

Since 2.0.0-alpha.44 ("Export and import", C050, A11 D7, decisions 10 and 48) one engine word, `export`, turns a spec, a plan or a design into files for people outside the kit. **`.md` in git, `.pdf`/`.docx` in Downloads**:

- A `.md` export is kept in git only in a design topic's `crav1/design/<topic>/exports/`, through the path guard, and never staged.
- A `.pdf` or `.docx` is rendered to your Downloads folder (`~/Downloads`, made only when it is missing, and the note says so). It never goes into the repo. A spec folder has no `exports/`, so every spec export goes to Downloads.
- Before the ending the engine reads `git status`; a non-`.md` export path there refuses the run. The renderers are standard library only: a minimal WordprocessingML package and a minimal text-layout PDF. The text is secret-redacted first.

The words:

- `/crav1-2-design export-proposal <topic>` writes a short proposal for decision makers outside the team and a technical one. Each says what, why, and what it mitigates or enables. They go to `exports/<YYYY-MM-DD>-short.md` and `-technical.md`, and each also as `.pdf` and `.docx` in Downloads.
- `/crav1-2-spec export-spec <slug>` with `as-ears`, `as-openspec`, `as-yaml`, `as-json` or `as-bmad` writes only the requirement lines, each with a stable id (its own `AC<n>` or `REQ-<nnn>`, else `REQ-001` and on, in spec order). `as-md`, `as-docx` and `as-pdf` export the whole spec. There is no BDD export: the scenarios stay in the spec (`add-scenarios`).
- `/crav1-2-add-to-sot import-file <file>` brings a filled or edited export back through capture as one `from-document` note. Only the lines the export did not have become passages, with a flat redacted text copy; the file itself stays outside git. It offers `/crav1-2-spec link-notes` and never edits a spec.

Every export says "feature", names no kit word, task handle or kit path, and passes `review plain feature`. A line that would not is left out and counted. The closing note lists each written file as a clickable link, a `file://` URI and then the plain path, and says that the binaries are outside git on purpose:

```text
Wrote 3 files:
- [2026-12-23-short.md](file:///home/person-a/work/sample-repo/crav1/design/sample-topic/exports/2026-12-23-short.md) · `crav1/design/sample-topic/exports/2026-12-23-short.md` (in git, not staged)
- [sample-topic-2026-12-23-short.pdf](file:///home/person-a/Downloads/sample-topic-2026-12-23-short.pdf) · `/home/person-a/Downloads/sample-topic-2026-12-23-short.pdf` (Downloads, outside git)
- [sample-topic-2026-12-23-short.docx](file:///home/person-a/Downloads/sample-topic-2026-12-23-short.docx) · `/home/person-a/Downloads/sample-topic-2026-12-23-short.docx` (Downloads, outside git)
The .pdf and .docx files are in the Downloads folder, outside git on purpose: only .md exports are kept in the repository.
git shows no binary export. Nothing was staged or committed.
```

Without `yes` each word shows what it would write and writes nothing. An export appends no event. A test run sets `CRAV1_2_DOWNLOADS_FOR_TESTS` (`names.py`) instead of the home Downloads folder; `tests/scratch_run.py` sets it. More: [docs/design.md](docs/design.md).

## Azure Boards sync

Since 2.0.0-alpha.45 ("Azure Boards sync, redesigned", C119 to C123, A11 D8) `/crav1-2-ship sync-boards [<slug>]` sends the specs to Azure Boards as plain features, built on the shared export of 2.0.0-alpha.44. Engine word: `boards where|suggest|push|pull`.

- `pick-where` (`boards where`): the organisation and project come from the client repo record (`repos.json`, the repo's Azure DevOps remote); the areas and iterations from a read-only `az boards` listing. The pick is recorded after a yes in the shared settings under `boards` (`area`, `iteration`, `child_type`, default User Story).
- `suggest-only` (`boards suggest`): one feature per active spec from its plain export text, and what the board already holds. Reads only.
- No option, or `with-tasks` (`boards push [<slug>] [with-tasks]`): a preview of each feature (and with `with-tasks` each task's child item), then one yes. An item with no link is created with `az boards work-item create` and its id recorded as the event `workitem.linked`; an item with a link is updated with `az boards work-item update`. **A re-run updates and never duplicates.** A new child item is put under its feature.
- `pull-changes` (`boards pull`): the board's title, description, state and comments, read-only. What the kit did not send becomes one captured `from-document` note with a flat redacted text copy, and the ending offers `/crav1-2-spec link-notes`. It never edits a spec or a task; a child item done on the board is shown, never ticked.

Everything written to Azure DevOps says "feature", names no kit word, task handle or kit path, carries no kit bookkeeping (no verify line, no event id), and passes `review plain`; a text that would not is refused before anything is sent. Nothing is written to the board without your yes. The ids live in the log: `crav1/specs/<slug>/work-item.md` is their generated view, and the commit mention reads it. The `az boards` commands run as argument lists with a timeout, only those on the read and write allowlists (`host_read.READ_ONLY`, `host_write.WRITE`); any other `az boards` write is refused.

## CI status and review threads

Two read-only engine words read the host, so the model never opens a CI log or a pull-request page:

- `ci-status <pr-number or pr-url>` and `ci-status branch <name>` list the checks: name, state (`pass`, `fail`, `pending`, `cancelled`, `skipped`), required or not, and link. On GitHub a pull request's checks come from `gh pr checks` (required ones from `--required`) and a branch's from the latest `gh run list` run per workflow. On Azure DevOps a pull request's checks are its policies (`az repos pr policy list`; required means blocking) and a branch's are the latest pipeline runs (`az pipelines runs list`). A branch has no required flag (`null`).
- `pr-threads <pr-number or pr-url>` lists the review threads: id, author, file and line, the first line of the body, and resolved or not, open ones first. GitHub uses a GraphQL query through `gh api graphql` (a read, no mutation); Azure DevOps uses `az devops invoke` with `--http-method GET` on `pullRequestThreads`. System comments are skipped.

The host comes from a pull-request URL, or else from the git remote (the only remote, or `origin`), on GitHub or Azure DevOps. Only the read-only subcommands above run, as argument lists, never through a shell, with a timeout (`CRAV1_HOST_TIMEOUT`, else 8 s for `gh` and 10 s for `az`, as 1.x). `CRAV1_NO_HOST_LOOKUP=1` turns host reads off. When the host cannot be read (no known host, the CLI missing, not signed in, no answer in time, output that is not JSON), `read` is `host-unreadable` with the reason in plain words and no check listed. That is never a failed check: the word exits 0. `from-file <json>` reads a recorded result instead of the host (the `host`, the remote, and the raw CLI output under the call's name, or an `error`); the tests use it, and so can an offline run. Both words print short JSON, `text`, and one `Run next:` block, and write nothing. They are not wired into the ready check, which still reads local files only.

## Parts and flows

A step is split into small parts. Each part declares what it reads and writes, in a flow file. The first flow, `tighten-and-plan`, has nine parts, from the sharp issues, the code check and the patch catalog (2.0.0-alpha.34) to cutting the tasks. The rerun plan comes from those declarations and from content fingerprints, not from file times: after one section changes, only the parts that read it rerun, plus the parts that read what those parts write. A finding names one part, and only that part and its dependents rerun. Part events (`part.started`, `part.finished`, `part.reopened`) record the walk by part. This alpha is read-only: it does not write `spec.md`, `plan.md`, or `tasks.md`.

`/crav1-2-walk look-ahead <slug>` prints the rerun plan. Engine words: `flow show <name>`, `flow check <name|path>`, `flow plan <name> <slug>` with `finding <part> <what>` or `changed <input> ...`, and `parts <slug>`. They print text and write nothing. `part-finish` and `part-reopen` each append one event, for the later phase 4 parts. The format, the planner rules, and the event kinds are in [docs/flows.md](docs/flows.md).

## Engine stamp

`.crav1-2/engine.json` says which engine version last used the repo. `init` writes it. Versions compare in semantic-versioning order, numbers as numbers, so 2.0.0-alpha.10 is newer than 2.0.0-alpha.9.

- A word that writes into the repo (append, add-to-sot, link-to-spec, scenarios, todo, the session words, `rebuild-views`, `part-finish`, `part-reopen`) brings a stale stamp up to the running engine in the same run. Only the version value changes, and the ending says so in one line: `Engine stamp: 2.0.0-alpha.3 to 2.0.0-alpha.10 (one line in .crav1-2/engine.json).` A word that lists its written files lists the stamp too, so the change shows before commit.
- A word that writes nothing (the ready check, show-sot, the flow words, a dry run) prints one warning line with the command: `python -m crav1_2 stamp yes`.
- `stamp` shows the one-line change and writes nothing. `stamp yes` writes it. The option is a word, not a flag.
- An engine older than the stamp never writes it. The ending says an older engine ran.
- The stamp keeps its line endings: a CRLF file stays CRLF and an LF file stays LF. A new stamp follows the repo-root `.gitattributes` `eol`, else the event log's endings, else the platform's. The write goes through a temporary file and a rename and keeps the other fields in their order. A stamp the engine cannot read is refused with a plain message and never overwritten; a word that would write stops before it writes anything.

## Swap-over rehearsal

2.0.0-alpha.46 rehearses the 2.0.0 swap-over on scratch copies only. Nothing real is renamed: this build still uses `.crav1-2/`, the `/crav1-2-` commands and the `crav1-2` plugin, and the 1.x folders stay where they are. The real swap is 2.0.0. Its steps are in [docs/release-checklist.md](docs/release-checklist.md).

- `swap-preview` lists every rename the swap-over makes: the project folder, the skill folders and command words, the agent files, the user-level paths (Codex included), the plugin id, the words-table renames and the generated views (`work-item.md` among them). The kit-side moves are the kit's own (`scripts/swap_over_kit.py preview`, 2.0.0-alpha.48). In a project with a commit and a clean work tree, it also lists the paths the swap-over commit would change, as `git diff --name-status -M` prints them. It works them out on a throwaway copy, so the list is the real rename, byte for byte.
- `swap-over dry-run` shows the steps and those paths, and writes nothing. `swap-over apply yes` makes one commit. If 1.x files remain, it moves them first, with `move-from-1x` and no commit of its own. It refreshes the engine stamp and runs `lint`. Then it moves `.crav1-2/` to `.crav1/` with `git mv` and fixes every line that names the folder. The event log is moved, never rewritten.
- To roll back, run `swap-over rollback yes`. It reverts that commit with a new commit, so history is kept. It puts back the ignored files the apply moved or removed, and it pins the release the project was on (`version_pin`, not committed). The tree is then back byte for byte, apart from the pin. Commit `version_pin` in `settings.json` so the pin holds for everyone.
- The 1.x folder and the 2.0.0 project folder share the name `.crav1/` (2.0.0-alpha.48). The swap-over tells them apart by what the folder holds, never by its name: a 1.x `.crav1/` holds 1.x record files and no engine stamp or event log. It parks a confirmed 1.x `.crav1/` as `.crav1x/`, runs `move-from-1x` from there, and removes `.crav1x/` in the same one commit. If the move fails, nothing is committed, `.crav1x/` stays and the refusal names it; `swap-over rollback yes` puts it back as `.crav1/` byte for byte. At user level, a `crav1` Cursor plugin is 1.x when its version is `1.*`, or when it has no readable version and no install record names it; the install parks a confirmed one as `crav1x` once the 2.0 plugin takes the name.
- `move-from-1x` checks every target before it writes anything, and refuses with the full list when one exists or cannot be written. Its preview lists what the move does not keep, with the file and line. An answered 1.x question arrives as `question.opened` and `question.answered`, with the item ids of a `See also:` line under it as the answer's refs.
- In this build, `apply` and `rollback` refuse outside a scratch copy. A scratch copy is one whose git folder holds the rehearsal's marker. 2.0.0 lifts this.
- The kit side is maintainer tooling, `scripts/swap_over_kit.py`, which is never installed. It works on a temporary copy of the kit repo. It moves 1.x into `v1/` and `v2/` to the root. Because 1.x is out of the way, its `crav1-help` and `crav1-review-pr` folders no longer share a name with the 2.0 skills. It renames the project folder, the prefix and the plugin id in the copy, so the user-level paths follow them, rebuilds the token baseline, and drops the `kit2` flag and cards (decision 26). The 2.0 tooling (`kit-lint.py`, `kit_dry_run.py`, `session_review.py`, `swap_over_kit.py` and their tests) stays at the root `scripts/`; a file that serves both lines stays in `v1/scripts/` too. Then it runs `install.py install dry-run`, the 1.x kit lint on `v1/`, the 2.0 lint on the swapped root and the full scratch suite, one process per module under one time limit (`modules` runs a subset), and rolls back (2.0.0-alpha.48). `python3 scripts/swap_over_kit.py preview` lists the kit-side moves and the root tooling and copies nothing.
- `python -m crav1_2.measure baseline write` (from `v2/`) records the token baseline per skill in [docs/token-baseline.md](docs/token-baseline.md). `scripts/kit-lint.py` prints the cutover gate: the parity ledger's `not yet` rows, by capability. On this branch the gate is a report, not a failure.

## Merges

Kit 2.0 merges never use squash. `/crav1-finalize-commit`, the build walk, and `/crav1-merge-pr` use a merge commit.

## Try it

On a project that already has kit 1.x, this is the path:

```text
/crav1-update-kit flags-on kit2
```

Then update the kit. The update installs kit 2.0 at user level from that same release. `flags-list` shows the flag. `flags-off kit2` turns it off. When kit 2.0 is installed, the update offers `uninstall-kit2` (listed files only) or `keep-kit2`.

The scratch commands below try the engine in a temp project. `--home` is a test hook, not a product option. The update runs this install script. `flags-on kit2` only records the flag.

```bash
mkdir -p /tmp/crav1-2-home /tmp/scratch-repo/crav1/specs/partner-b-feed
python v2/install.py --home /tmp/crav1-2-home install
PYTHONPATH=v2 python -m crav1_2 init repo /tmp/scratch-repo
cat > /tmp/scratch-repo/crav1/specs/partner-b-feed/spec.md <<'MD'
# Partner B feed

## Constraints
- The feed to partner B runs over the existing secure channel.

## Open questions
- Who gets the certificate-expiry alert, and how early?
  - Blocks: none
MD
PYTHONPATH=v2 python -m crav1_2 add-to-sot add-fact repo /tmp/scratch-repo <<'JSON'
{"title":"Outbound channel","slug":"outbound-channel","date":"2026-11-25","extractor":{"passages":[{"kind":"fact","who":"person A","quote":"Agreed long term, likely before go-live, not in this slice."}]}}
JSON
PYTHONPATH=v2 python -m crav1_2 link-to-spec partner-b-feed dry-run repo /tmp/scratch-repo <<'JSON'
{"finder":{"items":[{"status":"silent","note":"2026-11-25-outbound-channel","passages":["p-001"],"impact":2,"uncertainty":1,"holds":[],"section":"Constraints","text":"The outbound messaging channel is agreed long term and is not built in this slice.","who":"person A"}]}}
JSON
PYTHONPATH=v2 python -m crav1_2 show-sot repo /tmp/scratch-repo
python v2/install.py --home /tmp/crav1-2-home status
python v2/install.py --home /tmp/crav1-2-home uninstall
```

`dry-run` prints the card and the proposed item and writes nothing. Drop `dry-run` to open the card, then send the card word (`add-pointer`, `skip`, and the rest) with `{}` on stdin. `add-to-sot this-session` records answers without closing questions. `link-to-spec` then offers `close-all`, `pick-some`, or `skip`.

`append` reads one JSON object, or one object per line, from stdin. `rebuild-views` rewrites the generated pages. `stamp` shows the engine-stamp change and `stamp yes` writes it. `lint` checks ids, pointers, a single origin kind, MUST on an assumption item, and every spec's scenarios. `check-lines before after` reports whether a shared spec's 1.x lines changed. `ready-check <slug>` is the read-only phase 3 check. `mail-messages <file>` is the read-only mail split for the extractor. `ci-status` and `pr-threads` are read-only host reads. `spec-template` prints the 2.0 spec template. `scenarios <slug>` and `todo <word>` back the two phase 2 skills. `flow` and `parts` back `/crav1-2-flow-plan`. `swap-preview` lists what the swap-over would rename (project folder, skills and command words, install paths, plugin id, `{{PROJECT_DIR}}` tokens, the words table and the generated views) and the paths the swap-over commit would change, and writes nothing ([Swap-over rehearsal](#swap-over-rehearsal)). `task-add <slug> "<label>" [after <task>...]` adds one task; `ship branch|commit|push|catch-up|pr|merge|tidy <slug>` does one ship step. Both print a preview and write nothing until `yes` is the last word ([docs/ship.md](docs/ship.md)). `claim take|release|prune|list <slug>` records who builds which tasks of a branch; `build next|map|handover|stop|split|brief|launch|status|result|tick|live|cause|change|guided|host-setup <slug>` plans, records and finishes the build walk ([docs/build.md](docs/build.md)); `verify show|record|next|deps|tick-acceptance|fix|bug|after-build|suggest|explore <slug>` checks a built slice against its spec ([docs/verify.md](docs/verify.md)); the write words among them also preview first.

User-level files:

- Cursor plugin id `crav1-2`: `~/.cursor/plugins/local/crav1-2/`
- Claude Code: `~/.claude/skills/crav1-2-*/` and `~/.claude/agents/crav1-2-*.md` (never `CLAUDE.md`)
- Agents: `crav1-2-gap-finder-agent`, `crav1-2-source-extractor-agent` and `crav1-2-build-task-agent` (the build worker), in both the Cursor plugin's `agents/` and `~/.claude/agents/`
- Engine: `~/.crav1-2/engine/`
- Record: `~/.crav1-2/installed.json`

These names, the project folder `.crav1-2`, the skill prefix and the engine package all live in one module, `crav1_2/names.py` (2.0.0-alpha.21), with the rename table for the later swap-over; the engine and `install.py` read them from there, and kit lint fails on an old name spelled anywhere else in engine code. Skill text names the project folder as `{{PROJECT_DIR}}`, which install fills in.

Codex is skipped. 1.x 1.204.0 installs Codex into the project `.agents/skills/` tree and has no matching user-level path.

Install refuses when an installed 1.x kit is older than 1.205.0. If no 1.x install is found, install continues and says so. Uninstall deletes only listed files whose bytes still match. A changed file is listed and left in place. A project's `crav1/`, `.crav1-2/` event log, and `.crav1/` todo files are never part of that list.

## Tests

From the repository root:

```bash
python -m unittest discover -s v2/tests -v
python v2/tests/scratch_run.py .kit-scratch
```

The second line runs the same suite with the project folder named `.kit-scratch` (the test-only `CRAV1_2_PROJECT_DIR_FOR_TESTS`) and fails if anything makes a folder with today's name. Test module names after it (`python v2/tests/scratch_run.py .kit-scratch -q test_swap_over`) run only those modules, so the scratch run can be split across processes.

The ready-check parity tests run the 1.x `walk_progress.py` from this checkout. `CRAV1_2_SWEEP=200 python -m unittest discover -s v2/tests -p test_ready_sweep.py` runs a longer random sweep; `CRAV1_2_SWEEP_FROM` sets the first seed.
