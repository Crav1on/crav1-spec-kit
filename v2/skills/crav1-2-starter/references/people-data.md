# Personal data

The engine finds what has a shape (email, phone, IBAN, card, ID-number shapes, birth dates) and lists each as a numbered item by kind and place, never the value. You place each find and find what has no shape. This runs before anything is written: the log is append-only and committed, so a removal after a push means rewriting history.

**Placing.** For each email or phone item, give `place`: `{"3": "work"}` or `{"3": "private"}`. Work contact details are kept; private ones are redacted. One you cannot place stays with no recommendation and is asked. The engine recommends redact for ID numbers, bank accounts, cards and birth dates, never keep.

**What has no shape.** Add an item to `flags` for each: special-category data (health, union membership, religion, ethnicity, sexual orientation, biometric), account handles and usernames, device ids, an exact location, a face in an image, personal data in sample, config or fixture files. `{"kind": "special-category", "where": "docs/team.md L12", "source": "docs/team.md", "find": "<the exact words>"}`. The engine redacts `find` on a redact answer and never prints it. Default for special-category: redact.

**Names** stay as written. A name next to a special-category fact is one item.

**Not flagged.** Example addresses (`example.com`, `.example`, `.test`, `.invalid`, `.localhost`) and git `index` lines.

**Answers.** Each item is answered by number: `keep`, `redact`, `leave-out` (the whole file), or `not-personal` (a false find: kept as written, no place needed, counted apart). Put them in `answers`.

**IP addresses** are kept by default and follow the project's allow list and redact list. Never shown: loopback, link-local, documentation ranges, and an address on the allow list. Private addresses are kept and not shown. A redact-list address is removed whole, its `/24` with it, without a question. The preview lists each public address on neither list under `Check these addresses`, as `A1`, `A2` with its places and the exact range. Answer in `answers`, in the same reply as the yes: `keep once` (kept, shown again next run), `allow address`, `allow range <range>` (the range shown), or `redact` (removed now and added to the redact list). No answer keeps it. Only the yes adds to the lists, after every other check; a preview, `change` or `stop` leaves them as they were.

To view, add or remove entries later, run `ip-list list`, `ip-list add allow <address>`, `ip-list add redact <address>`, `ip-list add allow range <address>`, `ip-list add redact range <address>`, `ip-list remove allow <entry>` or `ip-list remove redact <entry>`. Never edit `crav1-kit-settings.json` by hand.

**The policy, once per repo.** When the preview says there is no policy in the log, ask three questions in the same card as the yes: which types to check, auto-accept or review, and where the repo is hosted (the user's words). Give them as `policy`: `{"types": "personal data", "mode": "review", "hosted": "..."}`. The engine writes one `policy.set` event; the latest wins. With `auto-accept`, items with a recommendation are answered by it; the rest are still asked. A 1.x policy file (`.cursor/rules/crav1-transfer-data-policy.mdc` or `.claude/rules/crav1-transfer-data-policy.md`) is read where it is as the starting answer. Never write it.

The engine prints the not-legal-advice line once per run.
