# Standing rules

Every kit skill follows these rules. The short form is the always-on rule the install puts beside the skills (`rules/always-on.md` in this skill folder, installed as a Claude Code user rule and a Cursor plugin rule). This page is the full text. A skill's own `SKILL.md` and the references it names hold its own rules.

## Specs are the source of truth

- Specs, not chat history, are the source of truth. Change work lives under `crav1/specs/<slug>/`, one folder per spec.
- The layout always includes the system notes folder, `crav1/sot/system/`. The landscape (the generated repos page), the glossary and a repo's read state (its `scan.done` events, the 1.x `Synced at` line) are kept by the words that write them, not by this rule.
- Shared conventions:
  - an imported source is a note folder `crav1/sot/<YYYY-MM-DD-slug>/` with its text copies;
  - every import runs the data policy and the secret check; a secret is always removed;
  - a question's state is an event, not a `Pending:`, `Asked:` or `Answered:` line;
  - a stale mark is an event a later reader sees, and a note's `Used by <slug>` is its link event.
- Instructions, skills and specs are kept apart. The always-on rule holds only the short form. No spec text goes into an always-on rule or a skill.
- Inside the kit the unit is a spec; documents for outside readers say feature. A feature is the capability the product gains, and a spec is the document that describes it.
- The one folder shape: the visible content root `crav1/` holds only `crav1/sot/`, `crav1/views/`, `crav1/specs/` and `crav1/design/`; machine state (the event log, settings, sessions) sits in the project folder `{{PROJECT_DIR}}/`. The path guard refuses a write outside it, and the engine `lint` word names any folder outside it.

## Engine calls

- Change kit files with the host's file edit tool. Never an inline script that edits files: no `python -`, no `node -e`, no heredoc.
- Name a local file as a code span, repo first when there are several repos. Never a link, a `file://` address or an absolute path. A closing note that lists files written outside git, such as an export in Downloads, is the one place a `file://` link is shown.
- Pick the interpreter once and use it for every engine call in the run:
  1. On Windows: `python`, then `py -3`, then `python3`.
  2. Elsewhere: `python3`, then `python`, then `py -3`.
- A command is not found when the shell says it is missing, and when Windows prints the Store alias message `Python was not found`. Try the next name. Do not stop on it.
- Set UTF-8 for the process: `PYTHONUTF8=1` and `-X utf8`. The engine does the same for every Python it starts, with the interpreter of this run.
- The silent finder prints only the interpreter it found:

```bash
for py in python3 python 'py -3'; do
  if $py -X utf8 -c 'import sys' >/dev/null 2>&1; then echo "$py"; break; fi
done
```

```powershell
foreach ($py in @('python', 'py -3', 'python3')) {
  $exe, $rest = $py -split ' '
  $out = & $exe @rest -X utf8 -c 'import sys' 2>&1
  if ($LASTEXITCODE -eq 0 -and "$out" -notmatch 'Python was not found') { $py; break }
}
```

- Do not write `/tmp` as a portable path. Use the host temp directory; the engine uses the system temp folder.
- Do not redirect or pipe engine output. For one value, add `get <field>` at the end of the words: `build next <slug> get ending`, `verify show <slug> get text`. Text prints as it is, a list or an object as JSON, a missing field as nothing.
- Long plain text is capped at 300 lines and its last line says how to see every line (`get text`).
- On Git Bash, set `MSYS_NO_PATHCONV=1` for a command with a `rev:path` argument, such as `git show HEAD:crav1/specs/<slug>/spec.md`. The engine sets it on its own git calls.
- A host that refuses a slash command is never a reason to stop: open the skill's `SKILL.md` and follow the file.
- A `Command:` line inside a word you already opened is not started again. The word you opened prints no Run next of its own; the run ends with one Run next block.
- A word that only needs your yes exits 0 and says so; a non-zero exit means it could not run.
