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
| the user asks for stages (2.0.0-alpha.16) | `design stage <topic> --label "<name>" --reads <ids>`, `design stage-change <stage> --reads <ids>`, `design stage-settle <stage>` | `stage.defined`, `stage.changed`, `stage.settled` |
| `go-ahead` (2.0.0-alpha.16) | `design go-ahead <topic> review [--slice <slug>] [--diagram-file <path>]...`; then `design go-ahead <topic> [--slice <slug>] [--diagram-file <path>]... [--accept-findings "<words>"]...` | nothing for `review`; then the spec block, the decision records, the diagrams page and `design.went_ahead` |
| `ui-design` (2.0.0-alpha.40, a trial word) | `design ui-design <slug> no\|unclear\|screens [yes]` (the screens as JSON on stdin) | nothing for `no` and `unclear`; with `screens yes`, one page per screen under `crav1/specs/<slug>/ui/` |
| (no word, or no topic; 2.0.0-alpha.40) | `design`, `design open`, `design current-status`, ... | nothing: the topic list (and, with no word, the word card) instead of a refusal |

Notes and questions go through `append note.captured --design <topic> --kind concern|idea --text ... --by design` and `append question.opened --design <topic> --who <who> --text ... --by design`. Since 2.0.0-alpha.40 a small fix found in the talk is a nomination, `nominate add small-fix "<words>" ref "design <topic>" yes`, and a requirement goes through capture (`/crav1-2-add-to-sot`, any capture word) with `"design": "<topic>"`: the note stays in the Source of Truth and is linked into the design, and only a `this-session` note sweeps the topic's captured notes. `current-status` lists both.

## The sandbox (2.0.0-alpha.40)

Each topic owns `crav1/design/<topic>/`, with or without a branch. Its state stays events, so the same topic gives the same files on `main` and on a branch. Nothing is written there except kept reviews (`reviews/`, through `keep-review`) and exports (`exports/`). Exports keep only `.md` in git: the guard refuses any other suffix under `reviews/` and `exports/` in one line, and a `.pdf` or `.docx` goes to the Downloads folder, never into git. (The export word itself arrives in 2.0.0-alpha.44.)

A design topic with no spec opens its pull request with `/crav1-2-ship open-pr for-design <topic>` (`ship pr for-design <topic> title "<text>" [body-file <path>]`), and only on a branch: on a base branch it refuses and the design goes on in the log. It records `design.pr` (the topic, the pull request number, the branch and the signed-in login). The body says "feature" and passes `review plain`.

## Critics (2.0.0-alpha.40)

- Carte blanche at the first run (A4 D8, decision 46). When `design open` creates a topic it prints a carte-blanche packet (`critique packet carte-blanche design <topic>`) on the topic and the spec it links with `--spec <slug>`. One fresh agent reads it; its answer goes through `critique record carte-blanche design <topic> yes`. It runs once: a reopen, a new end state and go-ahead never print it again.
- The architecture critic (`/crav1-2-review check-architecture <topic>`) runs at any time in a session. Its kept findings show in the go-ahead review as findings to fix or accept.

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
- `crav1/views/designs.md`, one section per topic ([views.md](views.md)).

The session does not steer: it never recommends a next decision, never prints the status on its own, and never suggests stages or go-ahead.

## Stages (2.0.0-alpha.16)

End state first: a new topic starts with its end state in one line, and a stage is a slice of reaching it, never a replacement for it. Stages exist only when the user asks ("stage it", "make this two stages") and names them; the session never suggests one and never writes one on its own.

- `design stage` defines a stage with the decisions it reads. It refuses a stage with no `reads`, an unknown topic, and a replaced decision (the refusal names the live one). `design stage-change` changes what a stage reads; the stage is then open until it is settled again. `design stage-settle` is the user accepting it; it refuses while a decision it reads is missing from the log here or replaced.
- The state is derived on read, never written: `open` (not settled), `settled`, or `needs-look` ("needs another look"), when a decision it reads has a different pick after the settle, or the topic's end state really changed (case and spaces ignored). A rename or a wording fix does not reopen a stage. The state names the decisions that changed.
- `current-status` and `crav1/views/designs.md` show a Stages section, one line per stage in the order they were defined, only when the topic has stages.

## Go-ahead (2.0.0-alpha.16)

Go-ahead is the one step that writes outside the log and the generated views, and it runs only when the user says go-ahead.

1. `design go-ahead <topic> review` prints the findings the log shows, and writes nothing: open questions (with who), stages that need another look, a new pick on a decision an earlier go-ahead accepted (a reversal needs its own yes), clashes, notes not yet swept, and (2.0.0-alpha.40) the architecture critic's kept findings on the topic. The session runs the architecture critic first. Since 2.0.0-alpha.40 the review also shows, read-only, the draft ADRs go-ahead would write (with `--slice` for a spec's `adr/`) and the diagrams drawn in chat it would store.
2. With findings, one card: *What should happen with these findings?* **Fix them first (Recommended)** copies nothing; **Accept and copy** goes on. A topic with no findings skips the card.
3. `design go-ahead <topic>` writes, with `--slice <slug>` when the design is for one spec (its folder must exist) and `--accept-findings "<the user's words>"` once per accepted finding. While the log shows findings and none is accepted, it writes nothing. It writes:
   - the topic's end state and its stages as one block under `## Decided, not built yet` in `crav1/sot/system/architecture.md`, with a "Designed in" link to `crav1/views/designs.md#<topic>` and links to the decision records. A second go-ahead replaces the block. It never writes under `## Confirmed`, and it refuses when the block sits there;
   - the topic's still-open questions under that file's `## Open questions`, linked, not copied (2.0.0-alpha.40, A3 D9): each line names the question's handle and who has the fact or decides, and links `crav1/views/designs.md#<topic>`, where its text lives; a question linked before is not linked again;
   - (2.0.0-alpha.40) each `--diagram-file` drawn in chat, in `crav1/sot/system/diagrams/<topic>.md`, linked from the block;
   - one decision record per live decision into `crav1/sot/system/adr/` (or `crav1/specs/<slug>/adr/`), numbered after the records already there, marked `accepted`, with a "Designed in" link. The template is `crav1_2/templates/adr.md`, the MADR shape of 1.x trimmed to what the log holds (question, options, pick and why, who, the decision id). A wording fix keeps its record. A new pick gets a new record, and the record of the decision it replaced is marked `superseded by` the new one. A replaced decision gets no record;
   - one `design.went_ahead` event with the paths it wrote and the accepted findings. `current-status` and `crav1/views/designs.md` then show `went ahead <date>`.

Go-ahead writes only `crav1/sot/system/` and per-spec `adr/`; `architecture.md` stays in `crav1/sot/system/`. It does not commit, push, open a pull request, merge, tag or release, and never runs carte blanche. Its ending names pushing the branch first, then opening its pull request (`open-pr <slug>` with `--slice`, else `open-pr for-design <topic>`), and no planning step: planning starts after that pull request is merged. A competing design is its own topic with its own go-ahead; going ahead on one does not touch another. Not in 2.0 yet: choosing among several designs, comparison scores, linked topics and proposal exports (2.0.0-alpha.44).

## Branches

Design lines behave like code: they stay on the branch until it merges. The union merge keeps both branches' lines, and a clash becomes an open question. Another branch does not see this branch's decisions until the merge, and an abandoned branch drops its decisions unless they were saved first.
