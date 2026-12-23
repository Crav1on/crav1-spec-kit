# export-proposal

Only when the user types `export-proposal`. It turns the topic into two proposals for people outside the kit:

- a **short** one for decision makers outside the team;
- a **technical** one for the people who build it.

Each says what, why, and what it mitigates or enables, from the log only: the end state, the decisions that stand, the stages and the open questions. To change a line, reword its decision first; never edit the exports by hand.

1. Run `export proposal <topic>`. Print its text: the six files it would write. It writes nothing.
2. Ask one yes for all six. On the yes, run `export proposal <topic> yes` and print its text as is.

Where they go:

- `crav1/design/<topic>/exports/<YYYY-MM-DD>-short.md` and `-technical.md`: the only export kept in git. Not staged, and `design commit <topic>` does not take them: when the user wants them committed, name `/crav1-2-commit` with the two files.
- The `.pdf` and `.docx` of each: the user's Downloads folder, never the repo.

The closing note lists every file as a `file://` link and its plain path. Show it unchanged. Both proposals say "feature", use no kit words, task handles or kit paths, and pass `review plain feature`; a line that would not is left out and counted in the note.

An edited copy comes back only through `/crav1-2-add-to-sot import-file <file>`, never as a hand edit of the design.
