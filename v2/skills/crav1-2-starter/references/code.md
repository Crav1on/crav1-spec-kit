# Code

Code is read where it is, never copied. The engine cites each code folder in the manifest with the commit it read, and sets `read_commit` on the note that owns it.

Make one note with kind `fact` that owns the code folders (`"sources": ["src/"]`).

**The folder rule.** A folder that note owns is source as a whole: every text file under it that is not a document (a `.proto`, `.csproj`, `.sln`, `.axaml`, unit file or test fixture) is cited in place in the folder's one manifest row. Markdown and other documents there keep their default and show in the preview; flip one in `outcomes`. A file outside an owned folder keeps its kind's default.

A file whose name the copy refuses (`.editorconfig`, `.gitignore`, a space or a leading dash) is cited in place too, with the commit; the preview refuses `stored` for it. Every cited row says where it is read.

- **A fact** is what the code shows. Make it a passage with `path`, `lines` (`L10-L14`) and `quote`, one line of the code word for word. No `kind` or `who` on a code passage.
- **A guess** is what you think the code is for. Put it in a `know` block with no `cites`. The engine marks it `inferred`, and the preview lists it for you to confirm. Never write a guess as a passage.

Before the preview, run `starter check` with `{"code": [{"path", "lines", "commit"}]}` for every cited span, the commit being the scan's `commit`. Fix or drop any span it names.

Config, sample and fixture files are scanned for secrets and personal data too. A secret is always removed. A personal-data find in code is a flagged item only when a passage quotes it.

## Source binaries

A binary that git tracks, unchanged, in the commit the scan read (`source_binary` in the scan) is part of the source: an icon, image, font, media file or other asset the product uses. It is treated like code. It is read where it is and never copied into `sot/`. The engine records it in the manifest of the note that owns its folder, by path, the commit read and its SHA-256, and sets `read_commit` on that note. It is not converted and not left out. Ask nothing about it.

A tracked PDF or Office file (`unclear` in the scan) is not a source binary by default: it is a document, and `binaries.md` holds its rule and the flip to source.
