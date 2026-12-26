---
description: crav1 kit 2.0 standing rules, short form. The full text is the help skill's references/standing-rules.md.
alwaysApply: true
---

# crav1 kit 2.0

Specs, not chat history, are the source of truth. Change work lives under `crav1/specs/<slug>/`; the layout always includes the system notes folder `crav1/sot/system/`. One folder shape: `crav1/` holds only `crav1/sot/`, `crav1/views/`, `crav1/specs/` and `crav1/design/`, and machine state sits in `{{PROJECT_DIR}}/`.

Instructions, skills and specs are kept apart: this rule holds only the short form, and no spec text goes into it. Inside the kit the unit is a spec; outside documents say feature. A feature is the capability the product gains, and a spec is the document that describes it.

Standing rules for every kit skill. The full text is the help skill's `references/standing-rules.md`.

- The running skill's own `SKILL.md`, and the references it names, hold its rules. A refused slash command is never a reason to stop: follow the file.
- Change kit files with the host's file edit tool, never an inline script. Name a local file as a code span, never a link or an absolute path.
- Engine calls: on Windows `python`, then `py -3`, then `python3`; elsewhere `python3`, then `python`, then `py -3`. `Python was not found` means not found. Use `PYTHONUTF8=1` and `-X utf8`, one interpreter for the whole run, and the host temp directory, never `/tmp`.
- Never pipe engine output: add `get <field>` for one value. Set `MSYS_NO_PATHCONV=1` for a `rev:path` argument on Git Bash.
- Ask few questions on plain cards, and confirm all writes once at the end, as the help skill's `references/question-cards.md` says.
- A run ends with one Run next block. A `Command:` line inside a word you opened is not started again.
