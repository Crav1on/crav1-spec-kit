# The design session

`/crav1-2-design <topic>` is a free talk about one design topic with strict decisions (2.0.0-alpha.13). The log is the memory: there is no session file, no queue and no stored state. Everything the session shows is rebuilt from `.crav1-2/events.jsonl`.

## Words

| Word | Engine | Writes |
| --- | --- | --- |
| `/crav1-2-design <topic>` | `design open <topic> [--text "<end state in one line>"]` | `design.opened` for a new topic (its end state in the user's words); nothing for a known one, which prints the recap |
| `decide` | `design decide` (JSON on stdin), `design decide --reword <decision>` | `decision.made`, plus `decision.superseded` when it replaces one |
| `current-status` | `design current-status <topic>` | nothing |
| `park`, `end` | `design park <topic> --where "<the user's words>"` | `design.parked` |
| (typed by the user) | `design commit <topic>` | one git commit with the log and the design views, then (2.0.0-alpha.15) a record commit with its `commit.created` line |

Notes and questions go through `append note.captured --design <topic> --kind concern|idea --text ... --by design` and `append question.opened --design <topic> --who <who> --text ... --by design`.

## A decision

A decision needs the question, at least two real options (or one with the reason there was no alternative), the pick, which is one of the options, and the why. `who` and `replaces` are optional; the date is the event's time. The engine refuses anything less, in one sentence that names the missing field. Anything missing stays talk or an open question.

- Offer and confirm: on the user's clear pick the session shows the fields and asks `yes · edit · not yet`. Typing `decide` does the same. Nothing is saved without a yes. A lean or a recommendation is not a pick.
- A decision is never edited or deleted. A new pick is a new `decision.made` with `replaces`; the old one stays and shows as replaced ("changed <date>, was ..."). A wording fix (`--reword`) keeps the pick and shows "reworded <date>". There is no undo: a mistake is fixed by a replacing decision.
- Settled stays settled: a decided question is cited, never asked again, and a second decision on the same question without `replaces` is refused.

## What the session captures

Only the user's own words, never reworded or invented: a concern or an idea is a `note.captured`; "check X" is an open question with who and since when. At most one `Noticed:` line per reply, for something the session spotted itself, saved only when the user says "note it". On park, `add-to-sot this-session` is queued as the one next step; it saves only after a yes, and its note carries the topic, so the captured notes count as swept.

## What is derived, never stored

- The recap on open: where we were (the last park line), what is decided, what is open, and that decided questions are not asked again.
- `current-status`: the session status line, decisions with what changed, open questions with who and since when, the park line, and the notes not yet swept. No step to run and no suggestion; it shows only when asked.
- Open or parked: parked when the topic's last event is its park line.
- A clash between branches (see [events.md](events.md)), shown as one open question.
- `sot/designs.md`, one section per topic ([views.md](views.md)).

The session does not steer: it never recommends a next decision, never prints the status on its own, and never suggests stages or go-ahead (those come in a later alpha).

## Branches

Design lines behave like code: they stay on the branch until it merges. The union merge keeps both branches' lines, and a clash becomes an open question. Another branch does not see this branch's decisions until the merge, and an abandoned branch drops its decisions unless they were saved first.
