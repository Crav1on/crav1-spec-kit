# Explain a technology

Use this path for `explain-tech <technology>` (C140). It explains one technology where this project uses it.

## Run

Run `known read <technology> lens explain-tech`, with the options as typed (`references/known.md`). Code and the specs are read first: every place the code uses it and every place a spec mentions it. When they hold fewer than two hits, the answer widens across the other areas and says so.

## Answer

Give a short answer first: what the technology is for in this project, where it is used, and who owns it when a note or a spec says so. Name each source as the packet does. A deeper answer only when the user asks. What the technology is in general may come from your own knowledge; say which parts are general and which come from this project.

## keep-note

Only when the invocation has `keep-note`. Nothing is kept without it.

1. Run `known keep-note <technology>` (add `in <slug>` when the invocation has it), with the answer you gave as `{"text": "..."}` on stdin. It previews the note path, the link and writes nothing.
2. Ask one closing question: **Yes, keep it (Recommended)**, **Change**, **Stop**.
3. On yes, run the same words with `yes` at the end and the same stdin.

The note is one file under `crav1/sot/ai-notes/`, marked `ai-summary`: an AI explanation, not a source. Secrets are removed from the text, and the note lists where the project uses the technology. Kept AI notes are only in that folder. With `in <slug>`, one `note.marked` event (used_by `spec <slug>`) links the note to that 2.0 spec. Nothing else is written, and nothing is committed.

Print the engine's text. Do not add a `Next:` line.
