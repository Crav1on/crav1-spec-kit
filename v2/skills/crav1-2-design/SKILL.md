---
name: crav1-2-design
description: >-
  A talk-first design session with strict decisions. Use when the user runs
  /crav1-2-design <topic>, or types decide-question, current-status,
  park-topic or end-session in that session. Saves only what the user
  confirms. Does not steer.
---

# Design session

Talk freely about one topic. The log is the memory: no session file, no queue.

Engine: `python -X utf8 -m crav1_2` with `~/{{PROJECT_DIR}}/engine` on `PYTHONPATH` (in this kit repo, `v2`). Print its text as it is; do not pipe it.

## Words

Take the word already typed. Do not ask which word it was.

| Word | Engine call |
| --- | --- |
| `/crav1-2-design <topic>` | `design open <topic>`; a new topic adds `--text "<the user's one-line end state>"` |
| `decide-question` | read `references/decide.md` |
| `current-status` | `design current-status <topic>` |
| `park-topic`, `end-session` | `design park <topic> --where "<where we were, the user's words>"` |
| `go-ahead` | read `references/go-ahead.md` |
| `ui-design` (trial) | read `references/ui-design.md` |
| the user asks for stages ("stage it") | `design stage <topic> --label "<the user's name>" --reads D-XXXX,D-YYYY`; `design stage-change ST-XXXX --reads ...`; `design stage-settle ST-XXXX` when the user accepts it |

With no topic and no word, run `python -X utf8 -m crav1_2 words card design plain`, print its text, and ask for the topic.

## Every reply

- First line while the session is open: `**Design session open: <topic>**`.
- A decision has four fields: the question; at least two real options (or one, and why there was no alternative); the pick; the why. The user makes the pick; a lean or a recommendation is not a pick.
- A clear pick, or `decide-question`: read `references/decide.md`. Nothing is saved without a yes.
- Capture only the user's own words, never reworded or invented. A concern or idea: `append note.captured --design <topic> --kind concern --text "<words>" --by design` (or `--kind idea`). "Check X" is an open question: `append question.opened --design <topic> --who <who> --text "<words>" --by design`.
- At most one `Noticed:` line per reply, only for something you spotted yourself. Save it only when the user says "note it". The user can switch it off.
- Never steer: do not recommend a next step, do not say "next", do not print `current-status` unasked, do not suggest stages or go-ahead. Asked "what should we decide next?", answer once from the open questions, in your own words.
- Settled stays settled: cite a decided question, never re-ask it. Only a replacing decision reopens it.

## Park or end

Run `design park`, print its text, and stop. It queues `/crav1-2-add-to-sot this-session` as the one step after (with `"design": "<topic>"`); name it, never run it. `design commit <topic>` puts the log and the design views in one commit of their own, then a record commit that names it as kit work, only when the user asks.
