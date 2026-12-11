# The starter (2.0.0-alpha.14)

`/crav1-2-starter` is how a repo that already has code, documents and diagrams starts on kit 2.0. It asks nothing first. It scans, shows one preview, and after one yes writes. It never commits.

## Words

| Word | What it does |
| --- | --- |
| `starter scan <paths...>` | Read-only JSON: each file's kind (extension, then magic bytes), size, SHA-256, text or binary, duplicates (same bytes listed once, every place named), skips with their reason (generated output, dependencies, lock files, minified or vendored, test fixtures, git-ignored), secret kinds, personal-data candidates by kind and line, the lines with a public IP address on neither project list (`addresses`, 2.0.0-alpha.17), and for each binary whether it is a source binary (`source_binary`: tracked unchanged in the commit read, not a PDF or Office file) and, for a tracked unchanged PDF or Office file, `unclear` (a document by default, flippable to source). Never a value. Git-aware (an untracked file is listed in `untracked`, not as a file); a walk outside git. With an earlier manifest each file is `new`, `changed` or `unchanged`, and a missing source is `gone`. |
| `starter convert <file> --out <temp file>` | Word to Markdown, a spreadsheet to one CSV per sheet, slides to Markdown, PDF text when a PDF tool is installed (else `converted: false`, exit 0). The output stays outside the repo. |
| `starter check` | Reads JSON (or `--labels FILE DIAGRAM`, `--svg FILE`, `--docx DOCX MD`): quotes at their cited lines, converted Word text word for word, image labels present in the converted diagram, SVG well-formed with no script and no outside link, code citations (commit, path, line span), two decisions on one question, a date that reads two ways. |
| `starter apply` | Reads one JSON object (`paths` and what the skill filled in) and prints the full plan. Writes nothing. It runs the checks the yes runs (2.0.0-alpha.17): a text file whose name the copy refuses (`.editorconfig`) is cited in place, a converted file gets a flat name, and a git `user.name` that is missing, a placeholder or a speaker shows under `Before the yes:` (the plan's `blockers`). |
| `starter apply yes` | Refuses while a flagged item has no answer; an address item with no answer is kept. Writes each note through the add-to-sot write path, its originals and `MANIFEST.tsv` under `sot/originals/<note id>/`, `read_commit` on a note that cites code, one `decision.made` per confirmed decision, the questions and the policy, then the views. Re-reads every original and prints the summary. A passage the engine finds word for word (a code passage at its path and lines, a document passage in the note's stored or converted text) is verified and gets one `fact.cited`, so `show-sot facts` lists it (2.0.0-alpha.17); a passage that is a decision's source, or labelled `decision`, `open` or `todo`, is not a fact. In a git repo with commits and no position yet, it also writes the starting position for [import-source-changes.md](import-source-changes.md): one `scan.done` with the visible branch tips and `imported` 0 (2.0.0-alpha.15). The preview names it. |
| `starter apply two-pass` / `starter apply yes from <folder>` | Pass 1 leaves the plan and the questions in a new folder in the system temp folder; pass 2 reads the answers there and finishes. A gone folder means the questions are asked again. |

## Where inputs land

| Input | Lands as |
| --- | --- |
| Source code and config | Not copied. Cited per folder a note owns, else per top folder, with the commit read; a code fact is a passage with path and line span. |
| Any other text file under a folder a code note owns (`"sources": ["src/"]`): a `.proto`, project or solution file, UI view, unit file, test fixture | Not copied: cited in place in that folder's one manifest row, like code (2.0.0-alpha.17). Documents there (Markdown, text diagrams) keep their default; `outcomes` can flip one. |
| A source binary: tracked by git, unchanged, in the commit read (an icon, image, font, media file or other asset the product uses) | Not copied and not converted. Cited by path, the commit read and its SHA-256 in the manifest of the note that owns its folder, which gets `read_commit`. No question is asked. |
| A tracked PDF or Office file (Word, spreadsheet, slides, legacy Office, PDF, mail binary), unchanged in the commit read | A document binary by default, as the owner decided on 2026-12-11: converted faithfully or left out, never stored. The preview lists it; the one yes can flip it to source with `{"rule": "source"}`, and it is then cited in place like a source binary. |
| Text and text diagrams | Stored as they are. Text above about 1 MB is cited, not copied. |
| A document binary (from outside the repo, untracked, changed since the commit, or a tracked PDF or Office file) that converts faithfully | The converted text is stored; the binary is not. |
| Any other document binary | Left out: name and a description only. An image the run cannot view: `[Image left out: <name>, not viewed]`. |
| A git-ignored file | Skipped, as before. |
| An untracked file a folder walk finds in a git work tree (not in the index, not ignored) | Listed apart under `Untracked files, not stored` (up to 50 and a count), with no outcome, note or flag (2.0.0-alpha.17). A file named directly in `paths` is taken as asked; outside a git work tree the walk lists everything, as before. |
| Mail, chat, minutes, sessions, pasted text, tickets and pull requests as pasted or exported text | Handed to `/crav1-2-add-to-sot`. |

`sot/originals/` holds text only; the path guard refuses a binary there. A source binary is never copied, so that rule stays. Two sources with one name in one note get a numbered prefix (`README.md`, `02-README.md`); the plan fixes these final names before the preview (2.0.0-alpha.17), which shows `<source path>: stored as <final name>`, and the manifest, the note's `Originals:` line, the write and the summary (`- sot/originals/<note id>/<name> from <source path>`, up to 100) use the same names. A file from outside the repo is named, never located.

## MANIFEST.tsv

```text
source	sha256	outcome	note
docs/architecture.md	9f2c…e1	stored	
docs/overview.docx	41ab…07	converted	to overview.md; word-for-word check passed
docs/network-sketch.png	c0de…55	converted	to network-sketch.mmd; all 9 labels present
scan-0042.pdf	77b0…a9	left-out	outside the repo; a photo of a handwritten sheet
src/	-	cited	commit 3f9a1c2
src/assets/logo.png	5d1e…8c	cited	commit 3f9a1c2
src/help/datasheet.pdf	a4f0…3b	cited	commit 3f9a1c2
```

`src/help/datasheet.pdf` is a tracked PDF the yes flipped to source; `docs/overview.docx` kept the document default.

A stored text original keeps its bytes: a UTF-8 byte-order mark and CRLF line endings stay (2.0.0-alpha.17). A stored row with a redaction says so in its note, counting places (`redacted: personal data 2, secret 1`). The result check at the yes re-reads every original: an unredacted one must have its source's SHA-256 (the manifest hash), a redacted or converted one must equal the planned text; a mismatch is refused and says `differs from its source` or `differs from the plan`.

A rerun reads every manifest and writes only new or changed sources, into a new dated folder. The older folder stays.

## Personal data

The scan finds what has a shape: emails, phones, IBANs (checksum), card numbers (Luhn), ID-number shapes, birth dates. The skill places each email and phone as work (kept) or private (redacted) and adds what has no shape (special categories, account handles, an exact location, a face). ID, bank, card, birth date and special-category items are recommended for redaction. Names stay as written. Not flagged (2.0.0-alpha.17): example domains and the reserved top-level names; git `index` lines. Each item is answered `keep`, `redact`, `leave-out` or `not-personal`; the last keeps the text, needs no place, and the summary counts it apart. The preview is the gate: the log is append-only and committed, so a removal after a push means rewriting history.

## IP addresses

An IP address is never redacted by default (2.0.0-alpha.17). The project's allow list and redact list live in `crav1-kit-settings.json` in the 2.0 project folder, committed and shared; the starter, `/crav1-2-add-to-sot` and the import of source changes read the same file through one rule in `redact.py`. In order: never flagged are loopback, link-local, unspecified, multicast and reserved addresses (broadcast included), the documentation ranges (RFC 5737, RFC 3849) and any address on the allow list, alone or in an allowed range; redacted, with no question, is an address on the redact list, as a whole token with its prefix length; kept and not shown are private ranges, shared address space and unique-local IPv6; kept and shown under `Check these addresses` is every other (public) address. An address written with a prefix is classified by its address.

The preview numbers the public addresses `A1` upward, each with its places and the four answers: `keep once` (kept, shown again the next time that text is read), `allow address`, `allow range <range>` (the engine's range: the whole private block for a private address, else the surrounding /24 or /64) and `redact` (removed now and added to the redact list). No answer keeps the address. Answers come with the yes; the preview never writes the settings, and the yes adds to them last, after the result check, so a stop, a second preview or a yes that fails leaves them as they were. The summary names each entry added and counts the addresses kept and redacted.

| Word | What it does |
| --- | --- |
| `ip-list list` | Prints both lists, one entry per line, sorted; `(none)` for an empty one. Reads only. |
| `ip-list add allow <address>`, `ip-list add redact <address>` | Adds one address, stored normalised. A duplicate writes nothing and says so; a value that is not an address is refused. |
| `ip-list add allow range <address>`, `ip-list add redact range <address>` | Adds the range the engine works out and says which rule applied. |
| `ip-list remove allow <entry>`, `ip-list remove redact <entry>` | Removes one entry as listed; one that is not there is refused, naming the list. |

The file has sorted keys (`ip_allow`, `ip_redact`) and sorted arrays, one entry per line, UTF-8, LF and one trailing newline. A missing file means both lists are empty. A file that is not valid JSON, has another key, or holds a value that is not an address or a range in network form is refused by name and never overwritten. Nothing commits it.

Secrets are always removed, never a choice. The preview lists each removal as `- <kind> at <path or converted name> L<line>` (or a note passage), up to 50 lines, never the value. A word such as `token:` or `password =` counts only before something that looks like a value: a quoted string or one unbroken token that is not Markdown, a shell substitution, a call, or (after a space) an ordinary lowercase word (2.0.0-alpha.17, the same rule in `/crav1-2-add-to-sot`).

The repo's policy (types, auto-accept or review, where it is hosted) is one `policy.set` event; the latest wins. A 1.x policy file is read where it is and never written.

## Imported decisions

A decision is a stated pick with its reason. A pick with no reason stays a fact. Each confirmed decision is one `decision.made` with no design, its `original_date` when the source gives one, and `source`, the note passage it came from. The newest source wins; with no date to settle two sources, a question opens. Event details: [events.md](events.md).
