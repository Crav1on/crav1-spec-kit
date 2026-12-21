# Documents

A stored file is copied as it is: its bytes are the source's (a byte-order mark and CRLF stay), except what the yes removes at an exact place. A diagram that is already text (Mermaid, PlantUML, SVG) is kept as it is. The preview shows each line the yes changes as it will be written, and the summary counts each removal by kind.

Choose the quotes that matter: what was decided, what must hold, what is open. Each passage is one line of the source, word for word, with `kind` `document` and `who` naming the document (`architecture document`). Names stay as written. A quote is checked for candidates like stored text.

Run `starter check` with `{"quotes": [{"path", "lines", "quote"}]}` before the preview. Drop or fix any quote it names.

- **Word tracked changes** are accepted in the converted text. The preview says how many. Mention the count in the note's `know` when a change matters.
- **Word comments** come with author and date in the convert output. A comment that bears on a spec becomes an entry in `questions` (`{"text": "...", "where": "overview.docx comment 2"}`).
- **Black-boxed PDF text** is never copied. Write `[redacted in source]` where it was.
- **A date that reads two ways** (`03/04`): run `starter check` with `dates`. A flagged date is a question unless the locale or a weekday next to it settles it.
- **Sources that disagree:** the newest source that records a decision wins; give each its `original_date` and the engine marks the older one replaced. With no date to order them, the engine opens a question. A plain fact no one contests is applied and listed in the summary.
