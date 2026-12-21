# The starter (2.0.0-alpha.14; citation-first since 2.0.0-alpha.18; notes own no files since 2.0.0-alpha.19; reruns add to notes since 2.0.0-alpha.20)

`/crav1-2-add-to-sot import-repo` (the starter; its own skill until 2.0.0-alpha.27) is how a repo that already has code, documents and diagrams starts on kit 2.0. It asks nothing first. It scans, shows one preview, and after one yes writes. It never commits.

Since 2.0.0-alpha.18 the model judges and the scripts do the exact work. The model decides what each folder or file is for, whether a reader of `crav1/sot/` needs its words, and whether a suspected secret is real. The scripts list tracked files, hash, cite, store after mechanical checks, find candidates by shape, remove confirmed items, apply the IP lists, build the preview, check, and write. Every tracked file is cited in place, at the commit read, unless a verdict says otherwise, so doing nothing is safe. Prose that explains the system is stored; what is run, built or configured is cited (2.0.0-alpha.19).

## The client repo, wherever the kit lives (2.0.0-alpha.19)

The kit treats the client repo as an outside repo, whether the kit lives inside it or in its own repo. The project root (where the project folder and `crav1/` live) and the client repo are two things even when they are one folder. Each path given to `starter scan` is read through git from its own repo root; nothing is written into the client repo but, when the kit lives inside it, the kit's own `crav1/` and project folder, which a scan never reads.

- **Kit inside the source repo:** `starter scan .`; the record's `location` is `.`.
- **Kit in its own repo:** `starter scan ../sample`; the `location` is `../sample`. The tracked files of a git repo outside the project are cited with that repo's commit.
- **Several repos in one run:** one entry each; a verdict names its `repo`, and paths are relative to that repo's root.
- **A folder with no git:** an entry with no commit; a rerun compares content hashes.

A file no repo tracks (outside any git repo, or untracked and named in `paths`) is stored, converted or left out, never cited.

## The flow

1. **Scan.** `starter scan .` groups the tracked files by folder and prints one line per group: files, bytes, top extensions, text or binary, new or changed on a rerun with the earlier verdict, and candidate counts. No kind and no judgement.
2. **Judge.** The skill reads the groups, opens only what it will quote or store, and gives one verdict per folder, and per file only where a file differs, each with a one-line reason.
3. **Preview.** `starter apply` builds the plan from a fresh scan and the verdicts. It writes nothing and runs the checks the yes runs.
4. **Yes.** `starter apply yes` builds everything in memory and checks it, then writes the notes, the stored copies, the two records, the views and, last, the events, and prints the summary. Then `repos list` and `show-sot`.

## Words

| Word | What it does |
| --- | --- |
| `starter scan <paths...>` | Read-only. Prints the inventory: groups two folder levels below the root (`src/Sample.App/`), root files as `./`, a group over 200 files split one level deeper, at most 120 lines. The JSON keeps every group, the files worth a look (binaries, files not committed, duplicates, files with candidates, new or changed ones), `untracked`, the git-ignored skips, `gone`, and `load` (`judge.md`; `binaries.md` when a document binary or a binary with no commit is there; `rerun.md` after an earlier run). Format facts only: an Office, PDF or image format, and mail or chat to hand on. Never a value. Outside a git work tree it walks the folder and skips dependency and generated-output folders. |
| `starter convert <file> --out <temp file>` | Word to Markdown, a spreadsheet to one CSV per sheet, slides to Markdown, PDF text when a PDF tool is installed (else `converted: false`, exit 0). The output stays outside the repo. |
| `starter check` | Reads JSON (or `--labels FILE DIAGRAM`, `--svg FILE`, `--docx DOCX MD`): quotes at their cited lines, converted Word text word for word, image labels present in the converted diagram, SVG well-formed with no script and no outside link, code citations (commit, path, line span), two decisions on one question, a date that reads two ways. One line may be written `L58` (2.0.0-alpha.18). Since 2.0.0-alpha.20 it also names a decision whose pick is not one of its options, says a quote span past the end of the file with the file's line count, and exits 1 when it names a problem. |
| `starter apply` | Reads one JSON object (`paths`, `verdicts` and what the skill filled in) and prints the plan: the repo entries, the verdict table, `Stored: <n> files, <bytes>`, `Cited in place: <n> files in <repo> at <commit>`, each note with its copies, the items to answer, `Removed, always`, each line the yes changes as it writes it (at most 20, the value never shown), the addresses to check, `Already recorded` and `Before the yes:`. Writes nothing. It stages the same write as the yes, so a plan the yes would refuse is refused here with the same words. Returns `load`: `candidates.md` when items wait, `addresses.md` when addresses do; the text ends with the same list as `Load next:`, so `starter apply plain` (the text only) is enough for a large repo (2.0.0-alpha.20). |
| `starter apply yes` | Builds every note (through the add-to-sot validation), stored copy, record, IP-list change, view and event in memory and checks them, then puts them in place with the event append last. If a step fails, everything placed is undone and the refusal says what was written, that it was undone, and the log's line count before and after. A passage the engine finds word for word gets one `fact.cited`. In a git repo with commits and no position yet, it also writes the starting position for [import-source-changes.md](import-source-changes.md). `events` is the number of lines it appended. |
| `repos list`, `repos check`, `repos remove <repo>` | The client repo record: list prints `<repo>  <location>  <url or ->  <commit or ->` (read only), check validates it, remove drops an entry no passage cites. There is no add: the yes writes each entry from what its scan read. |
| `starter apply two-pass` / `starter apply yes from <folder>` | Pass 1 leaves the plan and the questions in a new folder in the system temp folder; pass 2 reads the answers there and finishes. A gone folder means the questions are asked again. |

## Verdicts

`verdicts` is a list of `{"repo", "path", "verdict", "reason"}`; `repo` may be left out when one repo is scanned. A path ending in `/` is a folder and holds its subtree; `./` holds the root's own files only (2.0.0-alpha.19); any other path is one file. The most specific entry wins. The words:

| Verdict | What the yes does |
| --- | --- |
| `cite` (the default) | Writes nothing per file: the file is read in place at the commit in `.crav1-2/repos.json`. A verdict entry given for it is kept in `.crav1-2/starter.json`. |
| `store` | Copies the text into a note folder when one check passes, the same at the preview and the yes: committed text, at most 200000 bytes, a name the copy takes. Otherwise the file is cited and the table says why (`store, cited instead: name cannot be copied`). |
| `convert` | Converts a document binary (Word, spreadsheet, slides, PDF) to text, or takes the model's own text from `outcomes`. A tracked file that cannot be converted is cited instead. |
| `leave-out` | Writes nothing; the preview lists the file with its reason. |

A reason is one line and never holds a quote or a value. `outcomes` holds only a convert's result (`converted` with `text_file` and `labels`, or `left-out` with `description`). A file with no commit to cite (from outside the repo, or untracked and named in `paths`) cannot be cited: it keeps the alpha.17 defaults (text stored, a document binary converted, an image the run cannot view left out as `[Image left out: <name>, not viewed]`). Mail, chat, minutes, sessions, pasted text, tickets and pull requests as pasted or exported text go to `/crav1-2-add-to-sot`. An untracked file a folder walk finds is listed apart, never written.

A note folder holds `note.md` and flat text copies only; the path guard refuses a binary and a nested path there. Two sources with one name in one note get a numbered prefix (`README.md`, `02-README.md`); the preview shows `<source path>: stored as <full stored path>` (the folder too since 2.0.0-alpha.20), and the record, the note, the write and the summary use the same names. A file from outside the repo is named, never located.

## Notes own no files (2.0.0-alpha.19)

A note holds knowledge: passages, `know` blocks and the decisions its passages state. It has no `sources`, and the starter's record, not the note, keeps the stored copies; a repo with nothing to say has no note, and its files are cited all the same. A cited passage gives `repo`, `path` (relative to that repo's root), `lines` and `quote`; the engine copies the commit read from the record into the note's `located` field, so a link stays true after the repo moves on. A stored copy is written flat into the note folder `crav1/sot/<note id>/`, beside `note.md`, of the first note with a document passage that quotes it, else of the note that cites the file (2.0.0-alpha.20), else of the run's first note, which the preview then says; that passage points at the copy and its line. A document passage whose file ends up cited instead (a `secret?` item with no answer, or a store the check refused) keeps its location like any cited passage: repo, path, line and commit, a link and its `fact.cited` (2.0.0-alpha.20). A stored text keeps its bytes (a byte-order mark and CRLF stay), except what the yes removes at an exact place.

## The records

Both are committed, written only by the yes (and `repos remove`), sorted keys, one entry per line, checked at the preview and the yes; a file that fails the check is a refusal naming the entry, never a silent rewrite. The skill reads them through `repos list` and the scan's `was:`, never by opening them.

```json
{
  "repos": [
    {"commit": "3f9a1c2…", "location": "../sample", "repo": "sample", "url": "https://git.example.com/org/sample"}
  ],
  "v": 1
}
```

`.crav1-2/repos.json` holds, per scanned repo, its name (a slug from the remote's last segment, else the folder; `-2` on a clash), its location relative to the project root, the `origin` URL without credentials, and the commit read when it is a git repo. `.crav1-2/starter.json` holds the verdicts as given (`{repo, path, verdict, reason}`), each stored copy (`{repo, path, sha256, copy}`), and for a repo with no git each listed file's hash (`{repo, path, sha256}`).

A rerun compares a git repo's recorded commit with its working tree, and a repo with no git file by file by hash. An unchanged file keeps its earlier verdict and is not written again; a changed one starts from its earlier verdict, and the table shows `(was: ...)` when a verdict changes. A note is skipped (`Unchanged, skipped`) when its passages are in the log, the files it cites are unchanged and it has no copy to write; with nothing new, the yes writes nothing. A decision whose note is skipped is still written against the note in the log, unless it is `Already recorded`. A changed copy goes into a new dated folder; the older one stays.

Since 2.0.0-alpha.20 a rerun drops nothing in silence. A plan note resolves to the note in the log of the same slug that holds all its passages, and the yes adds to that note with one `note.extended` instead of planning it again: a new or changed `know` block (checked as a new note's are, so a malformed one is refused; a changed block replaces the earlier one of the same heading), and a copy stored now of a file it quotes or cites, written into that note's folder, with its passages pointing at the copy. A verdict changed from `cite` to `store` and a late answer to a `secret?` item both take this path; a file judged worth storing with no stored copy yet is planned again, so its item is asked again. A note whose cited or stored file changed is still a new note. An answer with no item in the plan is listed under `Not applied`. The preview shows such a note as `Note <id> (in the log; the yes adds to it)`.

A rerun reads the starter's record only; per-note manifests are not read since 2.0.0-alpha.25.

## Secrets and personal data

Candidates are looked for only in what the yes writes or quotes: stored and converted text, passages and know blocks. Never to decide cite or store, and never in a cited file; the preview counts those in one line, `Not checked, nothing is copied: <n> secret and <m> personal candidates in <k> cited files.`

- An exact secret shape (a private key, an access key, a token, a signature, a password in a URL) is removed without a question and listed as `Removed, always: <kind> at <place> L<line>`. `Bearer` counts only before a value that looks like a token, 16 characters or more with letters and digits (2.0.0-alpha.20); `Bearer authentication` is prose and stays, here and in `/crav1-2-add-to-sot`, and a value that is neither is a `secret?` item.
- A heuristic hit (a word such as `password` or `token` before something that looks like a value) is a numbered `secret?` item, answered `secret` (removed at its exact place), `not-secret` (kept byte for byte, counted apart) or `leave-out` (the whole file). A stored or converted file with an unanswered `secret?` item is cited instead; a passage waits for the answer.
- Personal data keeps the alpha.17 rules: emails, phones, IBANs (checksum), card numbers (Luhn), ID-number shapes and birth dates are items, the skill places each email and phone as work or private and adds what has no shape; answers are `keep`, `redact`, `leave-out` or `not-personal`, and the yes waits for each one in written text. Example domains and git `index` lines are never items.

Confirmed items are removed at their exact place, so nothing else changes. `redact_text`, `secret_kinds` and `secret_finds` stay as they were for `/crav1-2-add-to-sot`; the starter uses `redact_sure`, `secret_candidates` and `redact_spans` beside them. The preview is the gate: the log is append-only and committed, so a removal after a push means rewriting history.

## IP addresses

An IP address is never redacted by default (2.0.0-alpha.17). The starter checks addresses only in stored, converted and quoted text (2.0.0-alpha.18). The project's allow list and redact list live in the settings file, `settings.json` in the 2.0 project folder (2.0.0-alpha.26; `crav1-kit-settings.json` before, moved once with `settings move yes`), committed and shared; the starter, `/crav1-2-add-to-sot` and the import of source changes read it through `settings.py` and one address rule in `redact.py`. In order: never flagged are loopback, link-local, unspecified, multicast and reserved addresses (broadcast included), the documentation ranges (RFC 5737, RFC 3849) and any address on the allow list, alone or in an allowed range; redacted, with no question, is an address on the redact list, as a whole token with its prefix length; kept and not shown are private ranges, shared address space and unique-local IPv6; kept and shown under `Check these addresses` is every other (public) address. An address written with a prefix is classified by its address. A four-part version number (the value of an attribute, element or key whose name holds `version`, or one after `version` or `v`) is not an address (2.0.0-alpha.19); a real address elsewhere on the line still is. The preview asks about addresses in what earlier runs stored or quoted too, so `keep once` returns on every rerun. When an address joins the redact list later (or is answered `redact` on a rerun), the yes rewrites each copy stored earlier that holds it and records one `copy.redacted` per copy; the preview lists them under `Stored copies the yes rewrites`, and lists apart the passages already in the log, which stay as written (2.0.0-alpha.20). A cited quote the yes would change (an address on the redact list, an item answered `redact` or `secret`) is refused before the yes in plain words: the note and passage, the file and lines, and the address or item.

The preview numbers the public addresses `A1` upward, each with its places and the four answers: `keep once` (kept, shown again the next time that text is read), `allow address`, `allow range <range>` (the engine's range: the whole private block for a private address, else the surrounding /24 or /64) and `redact` (removed now and added to the redact list). No answer keeps the address. Answers come with the yes; the preview never writes the settings, and the yes adds to them last, after the result check, so a stop, a second preview or a yes that fails leaves them as they were. The summary names each entry added and counts the addresses kept and redacted.

| Word | What it does |
| --- | --- |
| `ip-list list` | Prints both lists, one entry per line, sorted; `(none)` for an empty one. Reads only. |
| `ip-list add allow <address>`, `ip-list add redact <address>` | Adds one address, stored normalised. A duplicate writes nothing and says so; a value that is not an address is refused. |
| `ip-list add allow range <address>`, `ip-list add redact range <address>` | Adds the range the engine works out and says which rule applied. |
| `ip-list remove allow <entry>`, `ip-list remove redact <entry>` | Removes one entry as listed; one that is not there is refused, naming the list. |

The file has sorted keys (`ip_allow`, `ip_redact`) and sorted arrays, one entry per line, UTF-8, LF and one trailing newline. A missing file means both lists are empty. A file that is not valid JSON, has another key, or holds a value that is not an address or a range in network form is refused by name and never overwritten. Nothing commits it.

The repo's policy (types, auto-accept or review, where it is hosted) is one `policy.set` event; the latest wins. A 1.x policy file is read where it is and never written.

## Clickable citations (2.0.0-alpha.19)

In `crav1/sot/facts.md`, `decisions.md` and each note page, a cited passage is a link: a permalink to the commit for a repo with a GitHub, GitLab, Azure DevOps or Bitbucket web URL (SSH remotes converted); a link relative to the page for a repo with no URL or no commit (`../../../sample/src/…#L10` from `crav1/sot/facts.md`); a link to the stored copy and its line for a document. An unknown host, or a missing or invalid record, gives plain text. Older passages render as before. A relative Markdown link inside a quote (copied from the source) points at the same target in the cited repo, by permalink or the repo's location, or becomes its text; an image becomes its alt text and an absolute link stays. The log keeps the quote word for word (2.0.0-alpha.20).

## Imported decisions

A decision is a stated pick with its reason. A pick with no reason stays a fact. Each confirmed decision is one `decision.made` with no design, its `original_date` when the source gives one, and `source`, the note passage it came from. The newest source wins; with no date to settle two sources, a question opens. Event details: [events.md](events.md).
