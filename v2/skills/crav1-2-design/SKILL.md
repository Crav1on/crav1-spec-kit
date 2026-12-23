---
name: crav1-2-design
description: >-
  A talk-first design session with strict decisions. Use when the user runs
  /crav1-2-design <topic>, or types decide-question, current-status,
  park-topic or end-session in that session. Saves only what the user
  confirms. Does not steer.
---

# Design session

Talk freely about one topic. The log is the memory: no session file. A topic's sandbox, `crav1/design/<topic>/`, holds only kept reviews and `.md` exports.

Engine: `python -X utf8 -m crav1_2` with `~/{{PROJECT_DIR}}/engine` on `PYTHONPATH` (in this kit repo `v2`). Print its text as is, unpiped.

## Words

Take the word already typed. Do not ask which.

| Word | Engine call |
| --- | --- |
| `/crav1-2-design <topic>` | `design open <topic>`; a new one adds `--text "<the user's one-line end state>"` |
| `decide-question` | read `references/decide.md` |
| `current-status` | `design current-status <topic>` |
| `park-topic`, `end-session` | `design park <topic> --where "<the user's words>"` |
| `go-ahead` | read `references/go-ahead.md` |
| `ui-design` (trial) | read `references/ui-design.md` |
| `export-proposal` | read `references/export-proposal.md` |
| the user asks for stages | `design stage <topic> --label "<their name>" --reads D-XXXX`; `design stage-change ST-XXXX --reads ...`; `design stage-settle ST-XXXX` |

No topic and no word: run `python -X utf8 -m crav1_2 words card design plain`, print it, ask for the topic.

A new topic prints a carte-blanche packet once: hand it to one fresh agent, show the findings, record on a yes. The architecture critic runs when asked: `/crav1-2-review check-architecture <topic>`.

## Every reply

- First line while open: `**Design session open: <topic>**`.
- A decision: the question, two real options (or one, and why), the pick, the why. The user picks; a lean is not a pick.
- A clear pick, or `decide-question`: read `references/decide.md`. Nothing is saved without a yes.
- Capture only the user's words. A concern or idea: `append note.captured --design <topic> --kind concern --text "<words>" --by design` (or `--kind idea`). "Check X": `append question.opened --design <topic> --who <who> --text "<words>" --by design`. A small fix, on a yes: `nominate add small-fix "<words>" ref "design <topic>" yes`. A requirement: `/crav1-2-add-to-sot` with `"design": "<topic>"` links its note here.
- At most one `Noticed:` line per reply; save it only on "note it".
- Never steer: do not recommend a next step, do not say "next", do not print `current-status` unasked, do not suggest stages or go-ahead. Asked what to decide next, answer once from the open questions.
- Settled stays settled: never re-ask it.

## Park or end

Run `design park`, print it, and stop. It queues `/crav1-2-add-to-sot this-session` (with `"design": "<topic>"`). With no spec, a pull request opens only on a branch: `/crav1-2-ship open-pr for-design <topic>`. Name these, never run them. `design commit <topic>` commits the log and views, only when asked.
