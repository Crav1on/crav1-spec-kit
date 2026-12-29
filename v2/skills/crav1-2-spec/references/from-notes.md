# from-notes

`/crav1-2-spec from-notes [<notes>] [repos <name>...]` turns captured notes and named repos into one 2.0 spec per feature. Ideas, a bundle of notes or an existing repo are captured first with `/crav1-2-add-to-sot`; this word starts from what is captured. One card covers the whole bundle, and each spec is written by its own fresh worker. Writes only after one yes. Does not commit. Makes no branch.

## Inputs

- Name the notes by id, or say `all-unread` for every note no spec has read yet. With neither, the engine takes `all-unread`.
- Name each repo to read after `repos`, by its name in the client repo record (`repos list`). A checkout that is not named is never read. When the message does not say, take the notes alone; do not ask whether to add repos.

## Engine

Run `python -X utf8 -m crav1_2 spec from-notes <words>` with `~/{{PROJECT_DIR}}/engine` on `PYTHONPATH` (`v2` in this kit repo). The project is the working directory. Do not pipe or redirect the engine output.

1. **Packet.** With no stdin the engine prints `packet`: each note's passages, a short map of each named repo (its top-level names and README lines), and the specs that exist. It writes nothing.
2. **Proposal.** Read the packet and propose, in one turn:
   - each input labelled `intent` (what the product should do) or `context` (how things are today);
   - the features: a slug, a title, one sentence, `v0` (write it now) or `later` (suggest it only), the passages it comes from (`from`, as `<note id>#p-001`), the repos it touches, and, when repos are named, `code`: `done`, `partial` or `not-in-code`;
   - the bulk assumptions, one line each, and an optional one-line `landscape`.

   Ask a question only for a slug that is mushy (`question`); every other slug needs none. Send the same words with one JSON object on stdin:

   ```json
   {"proposal": {"inputs": [{"note": "2026-12-18-partner-call", "label": "intent"}, {"repo": "app", "label": "context"}],
                 "specs": [{"slug": "feed-intake", "title": "Feed intake", "sentence": "Partner B's weekly file is taken in on Monday.",
                            "release": "v0", "from": ["2026-12-18-partner-call#p-001"], "repos": ["app"], "code": "partial"}],
                 "assumptions": ["Partner B sends one file a week."]}}
   ```

   The engine prints `card_text`: one card for the whole bundle. Show it as it is and ask one yes. Put the user's answer to a mushy slug's question in `answer`; a mushy slug with no answer waits.
3. **Yes.** Run the same words with `yes` at the end and the same JSON. The engine writes one worker packet per v0 slug that has no spec yet, in one run (`run`), and the bundle's system notes page once. That page is the landscape, `crav1/sot/system/landscape.md`: the bundle's inputs, repos, features and assumptions, written through the system notes' one writer; a hand-written `## Confirmed` section in it stays as it is. A `later` slug is suggested and not walked.
4. **Workers.** Launch one fresh worker per packet, all at once where the host allows. Give each worker only its packet. Each worker returns its sections, each line with `from` naming its packet's passages, and a five-field handover (`done:`, `checked:`, `decided:`, `watch:`, `left:`). A worker writes no file and runs no engine word.
5. **Land.** Run `spec from-notes land <run>` with `{"workers": {"<slug>": {"sections": {...}, "handover": "..."}}}` on stdin. The engine checks each handover; a bad one writes nothing for its slug, and the others still land. Each spec is written from the template with every line linked to its source passages. A slug that already has a spec is skipped, so a rerun is safe.

Print `text` as it is: it says which specs were written and what is left (waiting for a worker, suggested for later, waiting for an answer, not written and why). Print the `ending`; do not run what it names. Do not add a `Next:` line.
