# keep-review

`keep-review <topic>` is an option of every review word: `/crav1-2-review <word> keep-review <topic>`. The review text stays in chat; this option is the only way it is written to a file, and only when the user asks. Engine: `critique keep-review <topic> <word>`, with `~/{{PROJECT_DIR}}/engine` on `PYTHONPATH` (`v2` in this kit repo). Do not pipe or redirect the engine output.

1. `<topic>` is a topic slug, such as `gateway-choice`; with none in the invocation, propose one from the review's target and say it. `<word>` is the review word whose text is kept.
2. Run `critique keep-review <topic> <word>` with `{"text": "<the full review text from this chat>"}` on stdin. It writes nothing and names the one file it would write: `crav1/design/<topic>/reviews/<YYYY-MM-DD>-<check>.md`. Ask one yes.
3. On yes, run the same words with `yes` and the same text. The engine redacts secrets and writes that one file and nothing else; a second one the same day gets `-2` and never overwrites the first.

Nothing else is written under `crav1/design/`. Print `text` and the `ending` as they are. Do not add a `Next:` line.
