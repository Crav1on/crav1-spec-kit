# link-notes

`/crav1-2-spec link-notes [<slug>]` links unread SoT notes into a 2.0 spec. With no slug, it sorts them onto the 2.0 specs. Shows cards, then writes item lines and events. Does not commit.

The engine refuses a 1.x spec folder (no `slice.created`, or no status line) with a plain reason; print it and stop. Open questions are never spec lines: they are events shown on the spec's generated status page.

## Shared conventions

- **Sources.** A source is kept as its note's flat, redacted text copy in `crav1/sot/<YYYY-MM-DD-slug>/`, written by `/crav1-2-add-to-sot`. A spec line quotes the note's passage and links its fact; it never copies the source.
- **Personal data and secrets.** Every capture runs the personal-data and secrets check before it writes; a secret is redacted in the copy and in the note. link-notes reads only the note's passages that check let through.
- **Questions.** An open question is a `question.opened` event on the status page, never a spec line; `/crav1-2-walk hold-tasks` records what it holds and who it waits for. An answer closes it with `question.answered`, whose `Answered:` line cites the fact. A question a captured source asks of you is an `asked.opened` event until it is closed. A 1.x spec's `Pending:`, `Asked:` and `Answered:` lines are read as they are and never written.
- **Stale marks.** A passage that contradicts a spec line comes up as a conflicting gap card (`prefer-source`, `keep-spec`, `ask-owner`); no stale mark is written into a note. A spec claim the code no longer bears out is a `/crav1-2-what-do-we-know recheck-repos` finding, kept only after a yes.
- **Used by.** Each note a spec now quotes, in a line written into the spec or in an answer that closes one of its questions, gets one `Used by: spec <slug>` mark (`note.marked`), shown on the note's page. A note already marked for that spec gets no second one.

## Option words

Take a word that is already in the invocation. Do not ask which word it was.

| Option | Meaning |
| --- | --- |
| `<slug>` | the 2.0 spec to read the notes against |
| (no slug) | the sort: every note some 2.0 spec has not read, sorted onto the specs with one card |
| `note-<id>` | one note, for example `note-2026-11-25-outbound-channel` |
| `dry-run` | show the cards and the proposed items, write nothing |
| `resume` | carry on a parked run from its session file |
| `park` | stop and keep that run for resume |

Card words: `skip`, `close-all`, `pick-some`, `accept-all`, `change-some`, `add-pointer`, `open-question`, `leave-out`, `prefer-source`, `keep-spec`, `ask-owner`, `use-proposed`, and on the batch and closing cards `apply-all`, `one-by-one`, `not-now`, `yes`, `change-something`. With `resume`, `park` or a card word, go to Cards; otherwise Read.

## Engine

Run `python -X utf8 -m crav1_2 link-to-spec` and the words, with `~/{{PROJECT_DIR}}/engine` on `PYTHONPATH` (`v2` in this kit repo) and one JSON object on stdin. Send `{}` when there is no finder JSON yet. Run `init` once when the engine says `Refused: run init first.` Do not pipe or redirect the output. `plain` prints text.

When this is the first kit 2.0 command in the session, run `todo reminders` first and print its `text` when it is not empty. The ending may carry reminders and one todo pickup card; print them as they are. When the user answers that card, follow skill `crav1-2-misc` (`pickup-todos`).

## Read

1. Run the engine with the words and `{}`. When `needs_finder` is false, print `ending` and stop: no unread note is waiting.
2. When `needs_finder` is true, call `crav1-2-gap-finder-agent` once with `finder_input`, unchanged, as its whole input. Do not open or paste the spec, the tasks or the notes, and do not let the agent open them. With no slug, `finder_input` has `"mode": "sort"` and lists every 2.0 spec; the agent names the `spec` of each item, or `null` when none fits.
3. Run the engine again with the same words and `{"finder": {"items": [...]}}`, the agent's list unchanged. Keep `at` out unless the user named a time. Do not assign `F-`, `G-`, `C-`, `D-`, `A-` or `I-` ids. Do not edit the spec yourself.

## Cards

A card is on screen, or the user said `park` or `resume`. Send the word back with `{}`. Do not call the finder again.

- `park` saves the open run and prints the same card. `resume` prints the waiting card; `resume` plus a card word answers it. An answer word alone, while the run is parked, is refused. `resume dry-run` writes nothing.
- `pick-some` and `change-some` take numbers, for example `pick-some 1 3`.

| Card | Words |
| --- | --- |
| Silent gap | `add-pointer`, `open-question`, `leave-out`, `skip` |
| Conflicting gap | `prefer-source`, `keep-spec`, `ask-owner`, `skip` |
| Vague gap | `use-proposed`, `ask-owner`, `leave-out`, `skip` |
| Assumptions | `accept-all`, `change-some`, `skip` |
| Answers | `close-all`, `pick-some`, `skip` |
| Sort (no slug) | `accept-all`, `pick-some`, `skip` |
| Batch (two or more cards left) | `apply-all`, `one-by-one`, `not-now`; a word of the first card still answers that card |
| Closing yes (after one by one) | `yes`, `change-something <n>`, `not-now` |

A high-impact gap is its own card; low-impact gaps that do not say MUST share one assumption card. Open questions with a matched passage share one card. In the sort, one card covers every item. A recommendation is present only when a fact is cited; otherwise the card names the missing fact and who could give it.

The questions that remain are one prompt: with two or more cards left, the engine prints one batch card, its findings table (Id, Issue, Options, Recommendation) and its `On yes:` line first. `apply-all` is the one closing yes and writes every recommendation. `one-by-one` shows each card, then one closing yes lists every write; nothing is written before it. A gap you already answered is never asked again: the engine prints one `Already settled:` line instead. Print the card text as it is. A card the engine prints opens with `Questions tool not available: reply yes, or type changes.`; with a questions tool, ask the card there and leave that line out.

`open-question` and `ask-owner` open a question on the status page. `close-all` and `pick-some` close the questions in the log with the cited fact. An item no spec fits is left for `new-spec` and is never written into a spec.

## Endings

Print the engine's `ending` first. It starts with `Run next:`. Do not add a `Next:` line or a second step. Do not tell the user to edit a file. When `dry_run` is true, print every entry in `cards`, then `proposed_items` and `for_new_spec`. When `card_text` is set and `wrote` is false, print it and stop. When the ending says the note still has an open question that holds a task, print it and stop. `model_use` is the engine's own count; do not print it.
