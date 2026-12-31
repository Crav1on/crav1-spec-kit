# import-changes

`/crav1-2-add-to-sot import-changes` imports committed changes made in the source outside the kit, such as code, build, test and CI/CD files, config and dependency files, documents in the source tree and product binaries, and records each one as an entry in the SoT that points at its commit. It links the entries to specs and flags disagreements as questions.

Started by hand. One preview, one yes. Never edit a spec. Never commit.

**What is imported:** committed changes in the source, meaning the commits the event log does not name as kit work (`commit.created`), with the files they changed.

**How it is stored:** one SoT entry per change, a note under `crav1/sot/` with the commit, author, date, branch and files changed. No source file is copied; the entry points at its commit.

**Read state:** how far the source is read, the 1.x `Synced at` line, is the `scan.done` events in the log. Each `source apply yes` appends one with the branch tips it read, and never rewrites an earlier one; the commits they cover stay out of later imports. No `Synced at` line is written in a spec, a note or the repos page.

Engine: `python -X utf8 -m crav1_2` with `~/{{PROJECT_DIR}}/engine` on `PYTHONPATH` (in this kit repo, `v2`). Do not pipe or redirect the engine output. Print its `text` as it is.

Every branch below is a file in `references/` with the `import-changes-` prefix: `compare.md` is `references/import-changes-compare.md`. The engine's `load` list names them without the prefix.

## 1. Pick the branch

- The user names a file or folder to add: load `include.md` and follow only it.
- The user wants only a check, or a timer or flow runs this: load `signal.md` and follow only it.
- Otherwise, import: go on.

## 2. Plan

Run `source apply` with nothing on stdin. It writes nothing. Load only the branches its `load` list names:

- `start.md`: no starting position yet
- `guess.md`: a branch not named feature, fix or bug, with no recorded link
- `compare.md`: a change is linked to a spec
- `no-plan.md`: a linked spec has no plan yet
- `no-spec.md`: a change has no spec yet
- `rewritten.md`: history was rewritten

## 3. Preview

Build one JSON object from what the loaded branches give (`branches`, `links`, `disagreements`, `summaries`, `skip`) and run `source apply` with it on stdin. Print the preview.

## 4. One yes

Ask one card: **Import these changes?** `yes (Recommended)` writes them; `change` takes your answers and edits, then previews again; `stop` writes nothing. The guesses and disagreement choices are answered in the same reply.

On yes, run `source apply yes` with the same JSON. It refuses while a guess has no answer. Print its text.

End with one line: `Next: /crav1-2-what-do-we-know show-sot`.
