# import-repo

`/crav1-2-add-to-sot import-repo [<paths>]` starts kit 2.0 in a repo that already has code and documents. It scans, shows one preview, and after one yes writes notes, events, imported decisions and the copies you judged worth storing. Code and files are cited in place, at the commit read, unless judged worth storing.

Ask nothing first. One preview, one yes. Never commit.

Engine: `python -X utf8 -m crav1_2` with `~/{{PROJECT_DIR}}/engine` on `PYTHONPATH` (in this kit repo, `v2`). Run `init` when `{{PROJECT_DIR}}/engine.json` is missing. Do not pipe or redirect the engine output. Print its `text` as it is.

Follow one path. Load a reference only on the line that applies. The engine's load list names a file without its prefix: `judge.md` is the tree's `import-repo-judge.md`, and every name it lists takes the same `import-repo-` prefix.

```
scan    -> starter scan <paths> (default .); read the inventory, its repo lines and load list
judge   -> references/import-repo-judge.md             (always, after the scan)
then, only if it applies:
  you will store, convert or quote a document        -> references/import-repo-documents.md
  a document binary is in play (Office, PDF, image)  -> references/import-repo-binaries.md
  the scan says Since the last run                   -> references/import-repo-rerun.md
  a passage you read states a pick with its reason   -> references/import-repo-decisions.md
  the run says to answer the yes yourself            -> references/import-repo-owner.md
  nobody can answer and nobody is named to           -> references/import-repo-two-pass.md
preview -> starter apply plain (the JSON on stdin): the text only, its last
           lines say Load next; drop plain only to read one field
  items to answer (secrets, personal data)           -> references/import-repo-candidates.md
  public addresses to check                          -> references/import-repo-addresses.md
yes     -> starter apply yes; then repos list and show-sot
```

`to_add_to_sot` lists mail, chat and minutes. Hand each, and any session, pasted text, or ticket or pull request given as pasted or exported text, to `/crav1-2-add-to-sot` with its kind word.

## Preview

Build one JSON object and run `starter apply` with it on stdin. It writes nothing. Add only the fields a loaded reference names.

```json
{"paths": ["."], "verdicts": [{"path": "docs/", "verdict": "store", "reason": "architecture and decisions"}],
 "notes": [{"slug": "architecture-doc", "title": "Architecture document", "kinds": ["document"],
  "passages": [{"kind": "document", "who": "architecture document", "quote": "One line."}]}]}
```

## One yes

If the preview shows `Before the yes:`, fix that first: ask the owner to set `git config user.name`; never invent a name.

Print the preview. Ask one card: **Write this plan?** `yes (Recommended)` writes it; `change` takes your edits and the answers to numbered items, then previews again; `stop` writes nothing. Answers come in the same reply.

On yes, run `starter apply yes` with the same JSON plus `answers`. Print its summary. When the log has no `scan.done` yet, the same yes records the repo's starting position as one `scan.done`, the 2.0 form of a 1.x `Synced at` line; `import-changes` imports only what comes after it. No `Synced at` line is written.

End with one line: `Next: /crav1-2-what-do-we-know show-sot`.
