# Standing rules, in full

The always-on rule keeps only the rules every session needs, in short form. Install writes it for Cursor into the kit plugin's `rules/` folder (applied always) and for Claude Code into your user rules folder, `~/.claude/rules/` (loaded in every session); uninstall removes both. This page is its full text, installed beside the engine as `docs/standing-rules.md`; the help skill's `ask-kit` word quotes it with its file and line. A skill's own `SKILL.md` and the references it names still hold that skill's rules.

The rules hold in a project that uses kit 2.0: one with a `crav1/` folder or a `.crav1-2/` folder. In another project they do not apply.

## Specs are the source of truth

Specs, not chat history, are the source of truth. Chat is steering: what the user says in a session counts once it is captured as a note in the Source of Truth and linked into a spec. Change work lives in its spec folder, `crav1/specs/<slug>/`: the spec, the plan, the tasks and the spec's own `manual/`, `adr/` and `ui/` files. When the result is wrong, fix the spec or the plan and build again.

A 1.x spec folder is still read: the engine reads its lines and its 1.x marks as they are. Kit 2.0 never writes one; `/crav1-2-misc move-from-1x` moves it into `crav1/specs/<slug>/`.

## The layout and the system notes

The layout always includes the system notes, `crav1/sot/system/`: the system picture, the landscape, the glossary, the generated repos page and the architecture page with its decision records. They have one writer in the engine, and nothing writes system notes anywhere else. The rules for each page live in the skill that writes it:

- the system picture: `/crav1-2-add-to-sot system-picture` (`references/system-picture.md`);
- the landscape page: `/crav1-2-spec from-notes` (`references/from-notes.md`);
- the glossary: `/crav1-2-what-do-we-know` `look-up` and `research-terms` (`references/glossary.md`);
- a repo's read state, the 1.x `Synced at` line: `/crav1-2-add-to-sot import-repo` and `import-changes` (`references/import-repo.md`, `references/import-changes.md`). Kit 2.0 records it as `scan.done` events and writes no `Synced at` line.

## The folder shape

The visible kit root is `crav1/`, with four parts and nothing else: `sot/` (the Source of Truth: one folder per note with its flat redacted copies, `system/`, `ai-notes/` and the rollup pages), `views/` (the generated work-state pages), `specs/` (one folder per spec) and `design/` (one folder per design topic). Machine state (the event log, the settings, the sessions and the repo record) is in the project folder, `.crav1-2/` in this alpha.

The path guard refuses every write outside that shape. `python -X utf8 -m crav1_2 lint` runs the folder lint beside the other checks: it flags a 1.x content folder, a Source of Truth folder at the project root, any other folder or file directly in `crav1/`, and any `originals` folder in it. The lint only reads.

## Instructions, skills and specs are kept apart

Three things steer the agent, and they are not collapsed into one:

- the always-on rule: standing constraints every session needs. Short, stable, and rarely changed;
- the skills: playbooks loaded when they are relevant, each with its own `SKILL.md` and references;
- the specs and plans: one change's contract, in its own folder. They change with the work and are retired when it is done.

Never put a whole spec in always-on instructions. It wastes the context of every session, and the agent treats yesterday's feature as today's law. Name the spec's folder instead, and let the skill that needs it read it.

## Changing kit files and naming local files

Change a kit file with the host's file edit tool. Never change one with an inline script: no `python -`, no `node -e` and no heredoc. The engine writes its own files through its path guard.

Name a local file as a code span, such as `crav1/specs/orders/spec.md`. When the work spans several repos, put the repo first, as in `orders-api/src/orders.py`. Never name a local file as a link, a `file://` address or an absolute path. How kit scripts run on every host, the interpreter, UTF-8, the temp folder and one field of the output: `docs/running-scripts.md`.

## Shared conventions

The conventions every writing skill shares are carried by `/crav1-2-spec link-notes` (`references/link-notes.md`): the sources a note keeps, the personal-data and secrets check, how a question is asked and answered, how a contradicted line is shown, and the `Used by` mark on a note a spec quotes.

## Spec and feature

Inside the kit the unit is a spec. Documents for people outside the kit, such as proposals, estimates, reports, backlogs and Azure Boards items, say feature. A feature is the capability the product gains, and a spec is the document that describes it.
