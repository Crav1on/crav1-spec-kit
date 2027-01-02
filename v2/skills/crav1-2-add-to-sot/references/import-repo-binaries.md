# Binaries

A binary git tracks (an icon, a PDF, an Office file) is cited by default, like any tracked file. Convert one only when a reader of `crav1/sot/` needs its words: give it the verdict `convert` with a one-line reason. When unsure, cite it. No binary is ever stored.

The engine converts Word, spreadsheets (one CSV per sheet), slides, and PDF text when a PDF tool is installed. A tracked file it cannot convert is cited instead, and the verdict table says why.

A binary with no commit to cite (from outside the repo, or untracked and named in `paths`) is converted when the engine can, and an image is left out with `[Image left out: <name>, not viewed]`.

For what the engine cannot convert, give your own result in `outcomes`, keyed by the scan path. `outcomes` holds only a convert's result:

- **A diagram in an image** that you can view and redraw without loss: Mermaid for flows and sequences, ASCII for small boxes and trees, SVG when layout matters. Write it to a file in the system temp folder, never in the repo, and list every label you read: `{"outcome": "converted", "text_file": "<system temp folder>/.../sketch.mmd", "name": "sketch.mmd", "labels": ["Client", "Gateway"]}`. The engine leaves the file out when a label is missing or an SVG is unsafe.
- **A PDF with no PDF tool:** read it, write its text to a temp file, and give it as `converted` the same way. The word-for-word compare is skipped.
- **A photo or a screen** that would lose part of the picture: `{"outcome": "left-out", "description": "..."}`. The description says what it is. It carries no personal data and no location.
- **An image you cannot view:** keep the default and tell the user to check it. Never guess at a picture.

A tracked file needs the verdict `convert` before `outcomes` applies to it. A redaction in a converted file is made in its text; when that would break the diagram, the engine leaves the file out.
