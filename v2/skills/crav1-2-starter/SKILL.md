---
name: crav1-2-starter
description: >-
  Start kit 2.0 in a repo that already has code and documents. Use when the
  user runs /crav1-2-starter, optionally with paths. Scans, shows one preview,
  and after one yes writes originals, notes, events and imported decisions.
  Code and committed source binaries are cited in place, never copied.
  Asks nothing first. Does not commit.
---

# Starter

Ask nothing first. One preview, one yes. Never commit.

Engine: `python -X utf8 -m crav1_2` with `~/.crav1-2/engine` on `PYTHONPATH` (in this kit repo, `v2`). Run `init` when `.crav1-2/engine.json` is missing. Do not pipe or redirect the engine output. Print its `text` as it is.

## 1. Scan

Run `starter scan <paths>`; the default path is `.`. Load only the branches its `load` list names, from `references/`:

- `code.md`: code, config, or a binary committed in the source (an icon, image, font or other asset) was found
- `documents.md`: text or diagrams were found
- `binaries.md`: a document binary was found: one from outside the repo or untracked, or a tracked PDF or Office file, which is a document unless the yes flips it to source
- `people-data.md`: personal-data candidates or addresses to check were found
- `rerun.md`: an earlier manifest exists

Load the other two only when they apply:

- `decisions.md`: a passage you read states a pick
- `two-pass.md`: nobody can answer in this run

`to_add_to_sot` lists mail, chat and minutes. Hand each, and any session, pasted text, or ticket or pull request given as pasted or exported text, to `/crav1-2-add-to-sot` with its kind word. Its capture path holds those rules.

## 2. Preview

Build one JSON object and run `starter apply` with it on stdin. It writes nothing.

```json
{"paths": ["."], "notes": [{"slug": "architecture-doc", "title": "Architecture document",
  "kinds": ["document"], "sources": ["docs/architecture.md"],
  "passages": [{"kind": "document", "who": "architecture document", "quote": "One line, word for word."}],
  "know": [{"heading": "One line", "body": "One line", "cites": [0]}]}]}
```

A note's `sources` are the scan paths it owns; the first note owns the rest. Add only the fields a loaded branch names.

## 3. One yes

If the preview shows `Before the yes:`, fix that first: ask the owner to set `git config user.name`; never invent a name.

Print the preview. Ask one card: **Write this plan?** `yes (Recommended)` writes it; `change` takes your edits and the answers to numbered items, then previews again; `stop` writes nothing. Answers to flagged items and address items come in the same reply.

On yes, run `starter apply yes` with the same JSON plus `answers`. It refuses while a flagged item has no answer. Print its summary.

End with one line: `Next: /crav1-2-show-sot`.
