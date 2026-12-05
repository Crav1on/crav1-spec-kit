# Read notes and ask the gap finder

Run the engine with the invocation words and `{}` on stdin.

When `needs_finder` is false, print `ending` and stop. No unread note is waiting.

When `needs_finder` is true, call `crav1-2-gap-finder-agent` once. Give it `finder_input` from the reply, unchanged, as its whole input. The engine already read the notes, the spec, the plan, the tasks, and the decisions with its parser; `finder_input` holds the counts, the ids, the quoted lines, and the reason for each candidate line.

Do not open or paste the spec, the tasks, or the notes, and do not let the agent open them. `notes` in the reply is the list of note ids only.

The agent returns one JSON object and no other text. Do not assign `F-`, `G-`, `C-`, `D-`, `A-`, or `I-` ids. Do not edit the spec yourself.

Call the engine again with the same words and this object on stdin:

```json
{"finder": {"items": []}}
```

`items` is the agent's list, unchanged. Keep `at` out unless the user named a time.

Then:

- `ending` set: print it first. When `cards` is empty, stop. Nothing was written.
- `dry_run` true: print every card, then `proposed_items`. Stop. Nothing was written.
- `card_text` set: print that card and stop.

`model_use` on each reply is the engine's own count; do not print it.
