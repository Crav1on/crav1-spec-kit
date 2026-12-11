# Session screen (1.227.0)

**Scope: session output only.** A kit skill that runs a session (saved state, park and reopen words; in 1.x only `/crav1-design-architecture`) starts every session result with one bold session status line, before Run next. Every other output keeps Run next first ([How a run ends](run-ending.md)). The skill's script prints the screen from one renderer; give its text as-is.

## Slots, in order

1. **Status line.** `**Design session <open|parked|ended>: <topic>** · design/<topic>` in bold, always the first line. Never a command, never the next decision.
2. **Checkpoint.** Only on an ending after a move: `Checkpoint: Settled <decision>.`
3. **Run next.** The one next action: one label, one command, no reason line.
4. **Other commands.** Once each, same layout: open questions when there are any, and Park while open (1.228.0); typed `proposal` and `stages` still work. Left out when there is none.
5. **Status block.** `Decisions: <n> open, next: <decision>` (or `every decision is settled`), `Last worked on: <decision> (<state>)` only when it differs from the next decision, one waiting question in full (`Waiting: <party>, asked <date>:` and a bullet), or for more than one ``Waiting: <n> open questions, see `questions`.`` and, on the screen only, `Next waiting:` with the first, then `Uncommitted:`, `Ahead:` when the branch has unpushed commits (1.230.0), and `Proposal:`.

Each fact once: no command and no decision name sits on two lines of one result.

## Slots by state

| Slot | Open or reopened | Parked | Ended |
| --- | --- | --- | --- |
| Run next | Next decision | Open the session: `reopen` | Reopen the topic |
| Other commands | questions, Park | questions, proposal, stages; no Park | none |
| Decisions | yes | yes | only if any is open |
| Last worked on | if different from next | if different from next | no |

No topic, or an unknown one: no session, no status line; Run next comes first.

## Samples

Open or reopened:

```text
**Design session open: sample-topic** · `design/sample-topic`

Run next:
Next decision:
`/crav1-design-architecture sample-topic next`

Other commands:
Show open questions:
`/crav1-design-architecture sample-topic questions`

Park:
`/crav1-design-architecture sample-topic park`

Decisions: 2 open, next: Where the API gateway runs
Last worked on: Resilience level (settled)
Waiting: Platform owner, asked 2026-12-09:
- How long must gateway access logs be kept?
Uncommitted: none.
Proposal: none.
```

Parked:

```text
**Design session parked: sample-topic** · `design/sample-topic`

Run next:
Open the session:
`/crav1-design-architecture sample-topic reopen`
```

Ended (no other commands):

```text
**Design session ended: sample-topic** · `design/sample-topic`

Run next:
Reopen the topic:
`/crav1-design-architecture sample-topic reopen`
```

An open-session ending after a move puts the checkpoint between the status line and Run next:

```text
**Design session open: sample-topic** · `design/sample-topic`

Checkpoint: Settled Resilience level.

Run next:
```
