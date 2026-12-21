# The rerun planner

`flow plan <name> <slug>`, the engine word under `/crav1-2-walk look-ahead <slug>`, reads `crav1/specs/<slug>/` and `.crav1-2/events.jsonl`. It prints the parts that must rerun, in flow order, and the parts skipped as untouched, each with one reason. It writes nothing.

## When a part reruns

The first rule that holds gives the reason:

1. The finding names it: `the finding names it: it touched Constraints (spec:constraints)`.
2. It has not finished on this spec yet. On a first run every part runs, in order.
3. It was reopened (`part.reopened`) and has not finished since.
4. It started again and has not finished.
5. It reads an input named with `changed`: `it reads Constraints (spec:constraints), which changed`.
6. Something it reads has a different fingerprint now than when it last finished.
7. An earlier rerun part writes something it reads: `it reads Approach (plan:approach), which Plan the approach and risks (plan-approach) writes`.

Otherwise it is skipped: `nothing it reads changed since it finished (2026-11-27)`.

A rerun part is expected to change everything it writes. When a finding (or a reopen with a finding) names one of its outputs, only that output is expected to change, so only that output's readers follow it.

## Words

- `finding <part> <what>`: the part is its id, its plain name, or `Plain name (id)`. `<what>` is one input the part reads or writes. Anything else is refused.
- `changed <input> ...`: one or more inputs. A word may be a heading (`Constraints`, `Acceptance checks`), a code (`spec:constraints`), `questions`, `tasks`, a task id (`T3`), a spec id (`AC1`), `sot`, `decisions`, or a decision or note id. The longest run of words that names an input wins.

Both words may be used together. The fingerprint check always runs as well.

## Fingerprints

A fingerprint is the first 16 hex characters of SHA-256 over the input's text, or `absent`. It is taken by content, never by file time:

- CRLF and LF give the same fingerprint. Trailing spaces and blank lines at the edges do not count.
- A section is the text under its `##` heading, up to the next `#` or `##` heading. A heading inside a fenced block is text.
- A spec id is its labelled line and the lines indented under it, or a `###` scenario up to the next heading of its level.
- `tasks` is every task row and its indented lines. Prose in `tasks.md` does not count.
- `sot` and `decisions` are the folded notes and decisions, as canonical JSON.

Touching a file, or changing a section no part reads, reruns nothing.

A spec id and the spec section that holds it in the slice count as the same input for `changed`, a finding, and an earlier rerun part.
