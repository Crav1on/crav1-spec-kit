# The spec lifecycle

`/crav1-2-spec park-spec <slug>`, `resume-spec <slug>`, `retire-spec <slug>`, `merge-specs <from> into <to>` and `convert-spec <slug>` change where a 2.0 spec stands: active, parked or retired. Each writes one event to the log after one yes; `convert-spec` also writes its one note. Nothing is deleted or moved: a retired spec keeps its folder and its files where they are. `split-steps <slug>` writes the spec's steps. Does not commit.

## The words

| Word | Engine | What it does |
| --- | --- | --- |
| `park-spec <slug>` | `spec park <slug>` | The spec waits. The feature list shows it parked, after the active ones; the ready view, the ready check, build, verify and link-notes skip it and name `resume-spec`. Option `why`. |
| `resume-spec <slug>` | `spec resume <slug>` | A parked spec is active again. Lists the notes marked as waiting for it and offers them to `link-notes`; they are never folded in without a card. |
| `retire-spec <slug>` | `spec retire <slug>` | The spec is no longer wanted. Lists the links in other specs and notes that still point at it ("links to fix") and edits none of them. Option `why`. |

| `merge-specs <from> into <to>` | `spec merge <from> into <to>` | The first spec is retired as merged into the second. Both histories stay: the merged spec's events and files are untouched, and the status page of the second lists it under "Merged from". Lists the links to fix. Option `why`. |
| `convert-spec <slug>` | `spec convert <slug>` | The spec becomes one Source of Truth note through the capture path, one passage per filled line of its sections, and is retired as converted. The spec folder stays. |
| `split-steps <slug>` | `spec split-steps <slug>` | Writes the spec's Steps section: one line per step, `- S1: <outcome>`, each id stable. A plan groups its tasks by these ids. |

A retired spec stays retired: it is not parked, resumed, merged or converted again.

## split-steps

Propose the steps from the spec's goals, journeys and acceptance checks: each one an outcome a person can check, in one line. Split a part that holds two outcomes, merge parts that only make sense together, and leave out a part that is not a step. Send one JSON object on stdin:

```json
{"steps": [{"id": "S1", "outcome": "Partner B's file arrives in the Monday window."},
           {"outcome": "A late file is reported the same day.", "from": ["S2"]},
           {"outcome": "Each file is kept for a week."}]}
```

- `id` keeps an existing step with this outcome. A step left out of the list is removed.
- `from` names the existing steps a new step comes from: one id for a split (two new steps name it), several for a merge.
- A new step gets the next free id from the engine; an id never moves to another step.

The engine shows one card with the steps and what changed, and writes nothing. On yes it writes the Steps section through the guarded spec write: only the step lines change, every other line stays as it is.

## Engine

Run `python -X utf8 -m crav1_2 <engine words>` with `~/{{PROJECT_DIR}}/engine` on `PYTHONPATH` (`v2` in this kit repo). The project is the working directory. Do not pipe or redirect the engine output.

- With `why`, put the reason after it as one quoted line: `spec park feed-intake why "Waiting for partner A"`. Take the reason from the invocation or the conversation; do not ask for one when none was given.
- Without `yes` the engine prints what it would append, the links to fix or the waiting notes, and writes nothing. Show it and ask one yes. On yes, run the same words with `yes` at the end.

Print `text` as it is. Print the `ending`; do not run what it names. Do not add a `Next:` line.
