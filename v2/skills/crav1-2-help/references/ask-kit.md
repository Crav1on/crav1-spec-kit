# ask-kit, list-skills, name-table and whats-new

Read only when the word is `ask-kit`, `list-skills`, `name-table` or `whats-new`.

## ask-kit <question>

Run `python -X utf8 -m crav1_2 guide ask <question> plain` with the user's question as words. The engine reads the kit docs in a fixed order and stops at nothing: the words table (`crav1_2/words.py`), the kit `README.md`, the kit `docs/` (not the parity ledger), then each skill's `SKILL.md` and `references/`. It prints the best lines of each source, at most three per source, each with its file and line in a code span.

Print the engine text as it is. Answer from those lines only, and keep each citation next to the sentence it supports. When the engine says no kit file answers it, say so and offer `list-skills`; never answer from memory.

## list-skills

`guide skills plain`: every skill and its words from the words table, the six starters from the workflow order (spark, ideas and bundle start a spec, the existing repo starts with `import-repo`, `read-environment`, and `fix-bug`), and the one engine call every host runs.

## name-table

`guide names plain`: every 1.x command and every skill an earlier alpha built, and what it is now. "new name" is the final skill alone; "folded in" names the skill and word; "later" and "dropped" give the reason.

## whats-new [<version>]

`guide news plain` prints the summary of the newest changelog section with its file and line; `guide news <version> plain` prints one version's.

`whats-new since <version>` runs `guide news since <version> plain`: every section newer than that version, newest first, each with its summary and its file and line. The version is `x.y`, `x.y.z` or a full pre-release such as `2.0.0-alpha.44`, compared in release order (a pre-release comes before its release). A malformed version is refused. When nothing is newer, the answer says so.

Every answer ends with the reminder sentence. None of these words writes anything.
