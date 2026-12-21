# Decide

Offer only on the user's clear pick, or when the user types `decide-question`. Fill the fields from the user's words:

```text
**Design session open: <topic>**

That reads as a decision. Record it?

Question: <question>
Chosen: <pick>
Over: <the other options, separated by ;>
Why: <why>
Closes the open question: "<text>"

yes · edit · not yet
```

Leave out the `Closes` line when it answers no open question. `edit`: take the change, show the block again. `not yet`: save nothing.

On `yes`, run `design decide` with one JSON object on stdin, then print its one line:

```json
{"design": "<topic>", "question": "...", "options": ["<pick>", "<other>"], "chosen": "<pick>", "why": "...", "answers": "Q-XXXX"}
```

- One option only: add `"no_alternative": "<why there was none>"`.
- `who` is optional; the date is automatic.
- A new pick on a decided question: add `"replaces": "D-XXXX"`. The old one stays, shown as replaced.
- Same pick, new words: `design decide --reword D-XXXX` with only the new `question`, `options` or `why`.
- A clash line: a decision whose `replaces` names either clashing decision settles it.

A refusal names what is missing. Ask the user for it; do not fill it in yourself.
