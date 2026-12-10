# Code

Code is read where it is, never copied. The engine cites each code folder in the manifest with the commit it read, and sets `read_commit` on the note that owns it.

Make one note with kind `fact` that owns the code folders (`"sources": ["src/"]`).

- **A fact** is what the code shows. Make it a passage with `path`, `lines` (`L10-L14`) and `quote`, one line of the code word for word. No `kind` or `who` on a code passage.
- **A guess** is what you think the code is for. Put it in a `know` block with no `cites`. The engine marks it `inferred`, and the preview lists it for you to confirm. Never write a guess as a passage.

Before the preview, run `starter check` with `{"code": [{"path", "lines", "commit"}]}` for every cited span, the commit being the scan's `commit`. Fix or drop any span it names.

Config, sample and fixture files are scanned for secrets and personal data too. A secret is always removed. A personal-data find in code is a flagged item only when a passage quotes it.
