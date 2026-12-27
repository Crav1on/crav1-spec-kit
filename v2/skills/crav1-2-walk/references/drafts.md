# Drafts: questions, a reply, a research request

Three words draft text for a person outside the kit (since 2.0.0-alpha.35). The draft is printed in chat. **Nothing is sent and no file is written.** The user sends it.

Every draft is plain. It says "feature", and has no kit word, no task handle and no kit path. The engine runs the shared posted-text check on it before it prints it. A draft that fails the check is refused and nothing is shown. Do not add kit words when you pass a draft on: print it as the engine gives it.

Before that, the engine runs the personal-data and secrets check on the draft. A secret is always removed and is never a choice. Under the data policy (on unless `settings data-policy off` turned it off), a private phone number, mail address or postal address is removed, and so is one it cannot place as work or private; a work one stays. Nothing is asked about an item: the lines under the draft name each removal by kind and line, never the value. Print them with the draft. Do not put a removed value back.

## draft-questions

`/crav1-2-walk draft-questions <slug> | for-design <topic> | all-open as-mail | as-agenda | as-chat [to <person>]`

Run `question draft <target> <form> [to <person>]`.

- It gathers every open question of the target for one person into one draft.
- `as-mail` gives a subject line and a short mail. `as-agenda` gives a numbered agenda for a meeting. `as-chat` gives a short chat message.
- When the questions are for more than one person and no `to` is said, the engine prints a card that names each person and how many questions they have. Ask it, then run the same words with `to <person>`.

When the answers come back, capture them (`/crav1-2-add-to-sot`), then settle them with `settle-questions`.

## draft-reply

`/crav1-2-walk draft-reply [to <person>]`

1. Run `question reply [to <person>]`. It lists every open question a captured source asked of you, then drafts one plain reply to one person.
2. Draft the answers from what the specs and notes say, and name where each comes from in the answer's own words. When something is not known, leave the blank and say what is missing. Pass the answers on stdin, keyed by the asked handle:

   `{"answers": {"AQ-1A2B": "..."}}`

3. Print the reply. Nothing is sent.
4. Only after the user says it was sent: run `question reply to <person> sent` (or `sent AQ-1A2B ...` for some of them). Show what it would close, ask one closing yes, then run the same words with `yes`. It appends `asked.closed` (`how: answered`) for each one.

## research-request

`/crav1-2-walk research-request <question> [role <role>]`

1. Run `question research <Q> [role <role>]`. It prints a self-contained research request for that one open question: the background, what we need to know, and what to bring back.
2. Ask one closing yes to track it. On yes, run the same words with `yes`. The request is tracked as one open question on the same spec or design topic, for the role (`research` unless you say one). No file is written.
3. When the finding comes back, capture it as one note. `link-notes` then matches it to the question.
