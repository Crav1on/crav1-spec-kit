# Judge

The scan lists what each repo tracks, grouped by folder, with counts, sizes and extensions. It judges nothing. You decide what each folder is for and whether a reader of `crav1/sot/` needs its words. The engine cites, hashes and stores; it never guesses what a file means.

Open only what you will quote or store. The group lines are enough to judge most folders.

**Cite or store.** Store prose that explains the system: what it is, why it is built so, what was decided, what was researched, what is open. That includes architecture and design documents, research notes, decision records, and READMEs that explain rather than only list commands. Cite what is run, built, configured or compared against. When unsure about prose, store it. When unsure about anything run, built or configured, cite it. Give one verdict per folder and a per-file verdict only where a file differs, each with a one-line reason.

Record verdicts in `verdicts`:

```json
[{"path": "src/", "verdict": "cite", "reason": "product source"},
 {"path": "docs/", "verdict": "store", "reason": "architecture and decisions"},
 {"path": "docs/drafts/", "verdict": "cite", "reason": "drafts, not for readers"}]
```

- A path ending in `/` is a folder and holds its whole subtree; `./` holds the files directly in the root only; any other path is one file. The most specific entry wins.
- The words are `cite` (read in place), `store` (a text copy flat in its note's folder under `crav1/sot/`), `convert` (a document binary as text; `import-repo-binaries.md`) and `leave-out` (nothing written; listed with its reason).
- A reason says what the files are for, in a few words. It never quotes a file and never holds a value: it goes into the starter's record.
- A tracked file with no entry is cited. Doing nothing is safe.
- With more than one repo scanned, give each entry `repo`, the name the scan printed. Paths are relative to that repo's root.

The engine checks every `store` the same way at the preview and the yes: committed text, at most 200000 bytes, a name the copy takes. A file that fails is cited instead, and the verdict table says why. Do not argue with it; cite the file or quote the lines you need.

A file no repo tracks (outside any git repo, or untracked and named in `paths`) has nothing to cite. It is taken as asked: text stored, a document binary converted, an image you cannot view left out. You may give it `leave-out`.

**The repos.** Each path is read from its own repo, whether the kit lives inside it or beside it (`starter scan ../sample`). The scan prints each repo's name, location and commit; the yes records them. Run `repos list` to read the record. Never open or edit `{{PROJECT_DIR}}/repos.json` or `{{PROJECT_DIR}}/starter.json`; the engine owns both, and `crav1/sot/system/repos.md` is generated from the first.

**Where it goes.** One note per thing a reader would look up. A note holds knowledge: passages, `know` blocks and the decisions its passages state. It owns no files. A repo with nothing to say needs no note: its files are cited all the same, and the verdict table shows them. A stored copy is written with the note that quotes it. Write a passage only for a line you would defend word for word. Write anything you inferred as a guess, never as a passage. A decision needs a stated pick and a stated reason; otherwise it is a fact.

The fields:

- **`kinds`**: one or more of `document`, `fact`, `meeting`, `mail`, `chat`, `session`. A note of stored or read documents is `document`; a note whose passages are all cited code or config is `fact`.

- **A cited passage**: `{"repo": the repo name, "path": relative to the repo root, "lines": "L10-L14" or "L12", "quote": one line word for word}`. Leave `repo` out when one repo is scanned. No `kind` or `who`. The engine adds the commit read; never type one.
- **A stored-document passage**: `{"kind": "document", "who": a name for the document, "quote": one line word for word}`. No `path`: the engine finds the quote in the stored copy and links it.
- A passage with `kind` and a passage with `path` are different shapes. Never mix them.
- **A `know` block**: `{"heading": one line, "body": one line, "cites": [passage indexes, counting from 0]}`. `cites` is optional; with none, the block is a guess and the engine marks it inferred.

Before the preview, run `starter check` with `{"quotes": [{"path", "lines", "quote"}]}` for every cited passage; it takes `path`, `lines` and `quote`. For a repo beside the kit, put its location in front of the path (`../sample/src/...`). It exits 1 when it names a problem; fix or drop any quote it names.

The preview opens with the repo lines, the verdict table and a `Stored:` line. When the stored count is larger than a reader needs, cite more.
