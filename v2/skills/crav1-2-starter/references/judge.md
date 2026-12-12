# Judge

The scan lists what git tracks, grouped by folder, with counts, sizes and extensions. It judges nothing. You decide what each folder is for and whether a reader of `sot/` needs its words. The engine cites, hashes and stores; it never guesses what a file means.

Open only what you will quote or store. The group lines are enough to judge most folders.

**Cite or store.** Cite by default. Store a file only when a reader of `sot/` needs its words without opening the repo: prose that says what the system is, why it is so, what was decided or what is open. Anything that is run, built, configured or compared against is cited, whatever its folder or extension. When unsure, cite. Give one verdict per folder, and a per-file verdict only where a file differs from its folder, each with a one-line reason.

Record verdicts in `verdicts`:

```json
[{"path": "src/", "verdict": "cite", "reason": "product source"},
 {"path": "docs/", "verdict": "store", "reason": "architecture and decisions"},
 {"path": "docs/drafts/", "verdict": "cite", "reason": "drafts, not for readers"}]
```

- A path ending in `/` is a folder, `./` the root; any other path is one file. The most specific entry wins.
- The words are `cite` (read in place), `store` (a text copy under `sot/originals/`), `convert` (a document binary as text; `binaries.md`) and `leave-out` (nothing written; listed with its reason).
- A reason says what the files are for, in a few words. It never quotes a file and never holds a value: it goes into the manifest.
- A tracked file with no entry is cited. Doing nothing is safe.

The engine checks every `store` the same way at the preview and the yes: committed text, at most 200000 bytes, a name the copy takes. A file that fails is cited instead, and the verdict table says why. Do not argue with it; cite the file or quote the lines you need.

A file outside the repo, or one git does not track that you named in `paths`, has no commit to cite. It is taken as asked: text stored, a document binary converted, an image you cannot view left out. You may give it `leave-out`.

**Where it goes.** One note per thing a reader would look up: a document you store or quote, or an area of the repo you cite. A cited area is a fact note naming its paths. Write a passage only for a line you would defend word for word, with its path and lines. Write anything you inferred as a guess, never as a passage. A decision needs a stated pick and a stated reason; otherwise it is a fact.

A note's `sources` are the paths it owns, folders ending in `/`; the first note owns the rest. A note that owns cited files records the commit it read.

- **A fact from a cited file** is a passage with `path`, `lines` (`L10-L14`, or `L12` for one line) and `quote`, one line of the file word for word. No `kind` or `who` on it.
- **A guess** goes in a `know` block with no `cites`. The engine marks it inferred.

Before the preview, run `starter check` with `{"code": [{"path", "lines", "commit"}]}` for every cited span, the commit being the scan's `commit`. Fix or drop any span it names.

The preview opens with the verdict table and a `Stored:` line. When the stored count is larger than a reader needs, cite more.
