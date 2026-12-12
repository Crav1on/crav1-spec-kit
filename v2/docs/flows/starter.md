# The starter (2.0.0-alpha.14; citation-first since 2.0.0-alpha.18)

`/crav1-2-starter` is how a repo that already has code, documents and diagrams starts on kit 2.0. It asks nothing first. It scans, shows one preview, and after one yes writes. It never commits.

Since 2.0.0-alpha.18 the model judges and the scripts do the exact work. The model decides what each folder or file is for, whether a reader of `sot/` needs its words, and whether a suspected secret is real. The scripts list tracked files, hash, cite, store after mechanical checks, find candidates by shape, remove confirmed items, apply the IP lists, build the preview, check, and write. Every tracked file is cited by path, commit and SHA-256 unless a verdict says otherwise, so doing nothing is safe.

## The flow

1. **Scan.** `starter scan .` groups the tracked files by folder and prints one line per group: files, bytes, top extensions, text or binary, new or changed on a rerun with the earlier verdict, and candidate counts. No kind and no judgement.
2. **Judge.** The skill reads the groups, opens only what it will quote or store, and gives one verdict per folder, and per file only where a file differs, each with a one-line reason.
3. **Preview.** `starter apply` builds the plan from a fresh scan and the verdicts. It writes nothing and runs the checks the yes runs.
4. **Yes.** `starter apply yes` writes the notes, the originals, the manifests and the events, re-reads every original, and prints the summary. Then `show-sot`.

## Words

| Word | What it does |
| --- | --- |
| `starter scan <paths...>` | Read-only. Prints the inventory: groups two folder levels below the root (`src/Sample.App/`), root files as `./`, a group over 200 files split one level deeper, at most 120 lines. The JSON keeps every group, the files worth a look (binaries, files not committed, duplicates, files with candidates, new or changed ones), `untracked`, the git-ignored skips, `gone`, and `load` (`judge.md`; `binaries.md` when a document binary or a binary with no commit is there; `rerun.md` after an earlier run). Format facts only: an Office, PDF or image format, and mail or chat to hand on. Never a value. Outside a git work tree it walks the folder and skips dependency and generated-output folders. |
| `starter convert <file> --out <temp file>` | Word to Markdown, a spreadsheet to one CSV per sheet, slides to Markdown, PDF text when a PDF tool is installed (else `converted: false`, exit 0). The output stays outside the repo. |
| `starter check` | Reads JSON (or `--labels FILE DIAGRAM`, `--svg FILE`, `--docx DOCX MD`): quotes at their cited lines, converted Word text word for word, image labels present in the converted diagram, SVG well-formed with no script and no outside link, code citations (commit, path, line span), two decisions on one question, a date that reads two ways. One line may be written `L58` (2.0.0-alpha.18). |
| `starter apply` | Reads one JSON object (`paths`, `verdicts` and what the skill filled in) and prints the plan: the verdict table, `Stored: <n> files, <bytes>`, each note with its rows, the items to answer, `Removed, always`, the addresses to check and `Before the yes:`. Writes nothing. Returns `load` for the second stage: `candidates.md` when items wait, `addresses.md` when addresses do. |
| `starter apply yes` | Writes each note through the add-to-sot write path, its originals and `MANIFEST.tsv` under `sot/originals/<note id>/`, `read_commit` on a note that cites files, one `decision.made` per confirmed decision, the questions and the policy, then the views. Re-reads every original. A passage the engine finds word for word is verified and gets one `fact.cited`. In a git repo with commits and no position yet, it also writes the starting position for [import-source-changes.md](import-source-changes.md). `events` is the number of lines it appended to the log. |
| `starter apply two-pass` / `starter apply yes from <folder>` | Pass 1 leaves the plan and the questions in a new folder in the system temp folder; pass 2 reads the answers there and finishes. A gone folder means the questions are asked again. |

## Verdicts

`verdicts` is a list of `{"path", "verdict", "reason"}`. A path ending in `/` is a folder (`./` is the root); any other path is one file. The most specific entry wins. The words:

| Verdict | What the yes does |
| --- | --- |
| `cite` (the default) | Writes nothing but a manifest row: per folder verdict, else per top folder, with the commit read; a file with its own verdict, or changed since the commit, gets its own row with its SHA-256. |
| `store` | Copies the text into `sot/originals/` when one check passes, the same at the preview and the yes: committed text, at most 200000 bytes, a name the copy takes. Otherwise the file is cited and the table says why (`store, cited instead: name cannot be copied`). |
| `convert` | Converts a document binary (Word, spreadsheet, slides, PDF) to text, or takes the model's own text from `outcomes`. A tracked file that cannot be converted is cited instead. |
| `leave-out` | Writes nothing; the preview lists the file with its reason. |

A reason is one line and never holds a quote or a value. `outcomes` holds only a convert's result (`converted` with `text_file` and `labels`, or `left-out` with `description`). A file with no commit to cite (from outside the repo, or untracked and named in `paths`) cannot be cited: it keeps the alpha.17 defaults (text stored, a document binary converted, an image the run cannot view left out as `[Image left out: <name>, not viewed]`). Mail, chat, minutes, sessions, pasted text, tickets and pull requests as pasted or exported text go to `/crav1-2-add-to-sot`. An untracked file a folder walk finds is listed apart, never written.

`sot/originals/` holds text only; the path guard refuses a binary there. Two sources with one name in one note get a numbered prefix (`README.md`, `02-README.md`); the preview shows `<source path>: stored as <final name>`, and the manifest, the note, the write and the summary use the same names. A file from outside the repo is named, never located.

## MANIFEST.tsv

```text
source	sha256	outcome	note	verdict	reason
docs/architecture.md	9f2c…e1	stored		store	architecture and decisions
docs/overview.docx	41ab…07	converted	to overview.md; word-for-word check passed	convert	the overview as text
docs/old notes.md	5d1e…8c	cited	cited instead: name cannot be copied; commit 3f9a1c2	store	architecture and decisions
scan-0042.pdf	77b0…a9	left-out	outside the repo; a photo of a handwritten sheet	leave-out
src/	-	cited	commit 3f9a1c2	cite	product source
```

The `verdict` and `reason` columns are appended (2.0.0-alpha.18), so an alpha.17 reader finds the first four where it expects them, and an alpha.17 manifest with four columns still reads. A stored text original keeps its bytes: a UTF-8 byte-order mark and CRLF line endings stay. A stored row with a removal says so in its note (`redacted: personal data 2, secret 1`). The result check at the yes re-reads every original: an unredacted one must have its source's SHA-256, a redacted or converted one must equal the planned text.

A rerun reads every manifest. An unchanged file keeps its earlier verdict and is not written again; a changed one starts from its earlier verdict, and the table shows `(was: ...)` when a verdict changes. A note whose sources are all unchanged and whose passages are already in the log is skipped (`Unchanged, skipped`); with nothing new, the yes writes nothing. A changed source goes into a new dated folder; the older one stays.

## Secrets and personal data

Candidates are looked for only in what the yes writes or quotes: stored and converted text, passages and know blocks. Never to decide cite or store, and never in a cited file; the preview counts those in one line, `Not checked, nothing is copied: <n> secret and <m> personal candidates in <k> cited files.`

- An exact secret shape (a private key, an access key, a token, a signature, a password in a URL) is removed without a question and listed as `Removed, always: <kind> at <place> L<line>`.
- A heuristic hit (a word such as `password` or `token` before something that looks like a value) is a numbered `secret?` item, answered `secret` (removed at its exact place), `not-secret` (kept byte for byte, counted apart) or `leave-out` (the whole file). A stored or converted file with an unanswered `secret?` item is cited instead; a passage waits for the answer.
- Personal data keeps the alpha.17 rules: emails, phones, IBANs (checksum), card numbers (Luhn), ID-number shapes and birth dates are items, the skill places each email and phone as work or private and adds what has no shape; answers are `keep`, `redact`, `leave-out` or `not-personal`, and the yes waits for each one in written text. Example domains and git `index` lines are never items.

Confirmed items are removed at their exact place, so nothing else changes. `redact_text`, `secret_kinds` and `secret_finds` stay as they were for `/crav1-2-add-to-sot`; the starter uses `redact_sure`, `secret_candidates` and `redact_spans` beside them. The preview is the gate: the log is append-only and committed, so a removal after a push means rewriting history.

## IP addresses

An IP address is never redacted by default (2.0.0-alpha.17). The starter checks addresses only in stored, converted and quoted text (2.0.0-alpha.18). The project's allow list and redact list live in `crav1-kit-settings.json` in the 2.0 project folder, committed and shared; the starter, `/crav1-2-add-to-sot` and the import of source changes read the same file through one rule in `redact.py`. In order: never flagged are loopback, link-local, unspecified, multicast and reserved addresses (broadcast included), the documentation ranges (RFC 5737, RFC 3849) and any address on the allow list, alone or in an allowed range; redacted, with no question, is an address on the redact list, as a whole token with its prefix length; kept and not shown are private ranges, shared address space and unique-local IPv6; kept and shown under `Check these addresses` is every other (public) address. An address written with a prefix is classified by its address.

The preview numbers the public addresses `A1` upward, each with its places and the four answers: `keep once` (kept, shown again the next time that text is read), `allow address`, `allow range <range>` (the engine's range: the whole private block for a private address, else the surrounding /24 or /64) and `redact` (removed now and added to the redact list). No answer keeps the address. Answers come with the yes; the preview never writes the settings, and the yes adds to them last, after the result check, so a stop, a second preview or a yes that fails leaves them as they were. The summary names each entry added and counts the addresses kept and redacted.

| Word | What it does |
| --- | --- |
| `ip-list list` | Prints both lists, one entry per line, sorted; `(none)` for an empty one. Reads only. |
| `ip-list add allow <address>`, `ip-list add redact <address>` | Adds one address, stored normalised. A duplicate writes nothing and says so; a value that is not an address is refused. |
| `ip-list add allow range <address>`, `ip-list add redact range <address>` | Adds the range the engine works out and says which rule applied. |
| `ip-list remove allow <entry>`, `ip-list remove redact <entry>` | Removes one entry as listed; one that is not there is refused, naming the list. |

The file has sorted keys (`ip_allow`, `ip_redact`) and sorted arrays, one entry per line, UTF-8, LF and one trailing newline. A missing file means both lists are empty. A file that is not valid JSON, has another key, or holds a value that is not an address or a range in network form is refused by name and never overwritten. Nothing commits it.

The repo's policy (types, auto-accept or review, where it is hosted) is one `policy.set` event; the latest wins. A 1.x policy file is read where it is and never written.

## Imported decisions

A decision is a stated pick with its reason. A pick with no reason stays a fact. Each confirmed decision is one `decision.made` with no design, its `original_date` when the source gives one, and `source`, the note passage it came from. The newest source wins; with no date to settle two sources, a question opens. Event details: [events.md](events.md).
