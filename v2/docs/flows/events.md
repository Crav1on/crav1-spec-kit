# Part events and part states

The walk record tracks parts, not only steps. Three event kinds are added to `.crav1-2/events.jsonl`. The log stays append-only and stays schema 1. An old log still loads. Since 2.0.0-alpha.11 an older engine skips an event type or a field it does not know, with one warning per run, and reads the rest (see [the events log](#the-events-log) below).

| Kind | Data |
| --- | --- |
| `part.started` | `flow`, `spec`, `part` |
| `part.finished` | `flow`, `spec`, `part`, `inputs`, `outputs` |
| `part.reopened` | `flow`, `spec`, `part`, `reason`, optional `finding` |

`inputs` and `outputs` map an input code (`spec:constraints`, `tasks:all`, `sot:all`) to its fingerprint when the part finished. `outputs` is never empty. `finding` is `{"part": ..., "what": <input code>}`.

## Words that write

- `part-finish <flow> <slug> <part>` appends one `part.finished` with the fingerprints of what the part reads and writes now.
- `part-reopen <flow> <slug> <part> <what>` appends one `part.reopened` with the finding. `because <reason>` adds or replaces the reason.

Both refuse an unknown flow, slice, or part, and need `init`. No skill runs them in this alpha. `part.started` has no word yet.

## State

A part's state on one spec comes from its events only, in the fold order (time, then id): `started`, `finished`, or `reopened`. A part with no event is "not run yet". `finished` keeps the fingerprints. `reopened` keeps the last finish's fingerprints and the reason. Two logs merged in any order fold to the same states. Two events written in the same second keep the order they were written in.

`parts <slug>` prints each part of each shipped flow with its state. A part the log names but no shipped flow has is listed as a problem. The generated `sot/` pages do not change.
