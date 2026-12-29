# The glossary: look-up and research-terms

Use this path for `look-up [<term>]` and `research-terms [<terms>]` (C142). The glossary is one system notes page, `crav1/sot/system/glossary.md`: one row per term in sorted place, each with its meaning and the source that states it. A meaning no source states is marked **to be researched**. A missing glossary page is written on the first yes, through the system notes' one writer, and a row whose meaning a source states is never rewritten.

A glossary gap is never a question. Do not open one, do not draft one, and do not offer the question words for it. Offer `research-terms` instead.

## look-up

Run `glossary look-up <term>` as typed, or `glossary look-up` with no term for the whole glossary.

- A row: give its meaning and its source, then the other places that use the term, each with its source, as the packet shows.
- No row: the answer widens to the notes, specs, system notes and code, and the first line says so and names the areas. Answer from those hits only and name each source. When nothing mentions the term, say so in one line.
- `as-file`: add it to the same words. It writes the working copy `{{PROJECT_DIR}}/glossary-list.md` (git-ignored) and nothing else. Name the file; do not paste it again.

Without `as-file` nothing is written.

## research-terms

Terms are split by commas, as in `research-terms retry window, cutoff`. With no term, it takes every row marked to be researched.

1. Run `glossary research <terms>`. It shows what the notes, specs, system notes and code already say about each term. It writes nothing.
2. Look for each meaning in this chat first. Search the web only for a general term, and only after the user says yes to a web search. Never invent a meaning.
3. Run the same words with the meanings on stdin: `{"meanings": [{"term": "...", "meaning": "...", "from": "chat" or "web", "source": "<who said it, or the page address>", "quote": "<the words as found>"}]}`. It previews and writes nothing.
4. Ask one closing question: **Yes, keep them (Recommended)**, **Change**, **Stop**.
5. On yes, run the same words with `yes` at the end and the same stdin.

With yes, each meaning is captured as a note first, through add-to-sot (`from-chat` for chat, `from-document` for a web page), and only then added to the glossary with that note as its source. A term with no meaning found gets a new row marked to be researched. Nothing else is written, and nothing is committed.

Print the engine's text. Do not add a `Next:` line.
