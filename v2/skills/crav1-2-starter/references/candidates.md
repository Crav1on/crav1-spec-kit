# Candidates

The preview lists items to answer, by number, kind and place, never the value. They come only from text the yes writes or quotes: stored and converted files, passages and know blocks. A cited file is never read for them; the preview counts its candidates in one `Not checked, nothing is copied` line. This runs before anything is written: the log is append-only and committed, so a removal after a push means rewriting history.

**A suspected secret.** The engine lists candidates in text you will store or quote, by kind and place, never the value. Read each in its line and answer `secret` (a credential or key that could work) or `not-secret` (a name, a placeholder, code that reads a secret, prose about secrets). If you cannot tell, give no answer. The engine removes confirmed secrets only; a stored file with an unanswered candidate is cited instead, and the preview says so. Never write a secret value anywhere, including a reason or a quote.

An exact secret shape (a private key, an access key, a token, a signature, a password in a URL) is removed without a question and listed as `Removed, always`. It is never a choice.

**Personal data.** The engine finds what has a shape (email, phone, bank account, card, ID number, birth date) and lists each as an item. Place each email or phone item in `place`: `{"3": "work"}` keeps it, `{"3": "private"}` recommends redact. One you cannot place stays with no recommendation and is asked. ID numbers, bank accounts, cards and birth dates are recommended redact, never keep. The yes waits until each personal-data item in written text has an answer.

**What has no shape.** Read what you store or quote for personal data no pattern finds: special-category data (health, union membership, religion, ethnicity, sexual orientation, biometric), account handles, device ids, an exact location. Record each in `flags`, with the exact words in `find`: `{"kind": "special-category", "where": "docs/team.md L12", "source": "docs/team.md", "find": "..."}`. The engine redacts `find` on a redact answer and never prints it. When unsure whether it points at a person, flag it; the default for special-category data is redact. Names stay as written; a name next to a special-category fact is one item.

Example addresses (`example.com`, `.example`, `.test`, `.invalid`, `.localhost`) and git `index` lines are never items.

**Answers.** Give them in `answers`, by number, in the same reply as the yes:

- a `secret?` item: `secret` (removed at its place), `not-secret` (kept as written, counted apart) or `leave-out` (the whole file);
- a personal-data item: `keep`, `redact`, `leave-out` (the whole file) or `not-personal` (a false find: kept as written, no place needed, counted apart).

An item in a passage or know block has no file to leave out: answer the other words.

**The policy, once per repo.** When the preview says there is no policy in the log, ask three questions in the same card as the yes: which types to check, auto-accept or review, and where the repo is hosted (the user's words). Give them as `policy`: `{"types": "personal data", "mode": "review", "hosted": "..."}`. The engine writes one `policy.set` event; the latest wins. With `auto-accept`, items with a recommendation are answered by it; the rest are still asked, and a `secret?` item is never answered for you. A 1.x policy file (`.cursor/rules/crav1-transfer-data-policy.mdc` or `.claude/rules/crav1-transfer-data-policy.md`) is read where it is as the starting answer. Never write it.

The engine prints the not-legal-advice line once per run.
