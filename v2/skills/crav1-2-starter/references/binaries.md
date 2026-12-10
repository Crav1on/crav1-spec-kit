# Binaries

This branch is for a document binary: one brought in to read, such as Word, a spreadsheet, slides, a PDF, a screenshot or photo of a diagram, or a pasted image. It is handed in from outside the repo, not tracked by git, or changed since the commit the scan read. A binary that git tracks unchanged in that commit is a source binary, part of the product, and `code.md` holds its rule.

No document binary is stored. Each one is converted faithfully or left out. The preview shows which one each file got; you flip one in the same yes.

A tracked PDF or Office file is listed in the preview as source. When you say it is a document, flip it with `{"rule": "document"}` in `outcomes`, keyed by its path. It then follows this branch.

The engine converts Word, spreadsheets (one CSV per sheet), slides, and PDF text when a PDF tool is installed. For anything else, you decide, and you give the result in `outcomes`, keyed by the scan path:

- **A diagram in an image** that you can view and redraw without loss: Mermaid for flows and sequences, ASCII for small boxes and trees, SVG when layout matters. Write it to a file in the system temp folder, never in the repo, and list every label you read: `{"outcome": "converted", "text_file": "/tmp/.../sketch.mmd", "name": "sketch.mmd", "labels": ["Client", "Gateway"]}`. The engine leaves the file out when a label is missing or an SVG is unsafe.
- **A PDF with no PDF tool:** read it, write its text to a temp file, and give it as `converted` the same way. The word-for-word compare is skipped.
- **A photo or a screen** that would lose part of the picture: `{"outcome": "left-out", "description": "..."}`. The description says what it is. It carries no personal data and no location.
- **An image you cannot view:** leave the engine's default, `[Image left out: <name>, not viewed]`, and tell the user to check it. Never guess at a picture.

A redaction in a converted file is made in its text. When that would break the diagram, the engine leaves the file out.
