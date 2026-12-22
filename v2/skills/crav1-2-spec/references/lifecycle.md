# The spec lifecycle

`/crav1-2-spec park-spec <slug>`, `resume-spec <slug>` and `retire-spec <slug>` change where a 2.0 spec stands: active, parked or retired. Each writes one event to the log after one yes and nothing else. Nothing is deleted or moved: a retired spec keeps its folder and its files where they are. Does not commit.

## The words

| Word | Engine | What it does |
| --- | --- | --- |
| `park-spec <slug>` | `spec park <slug>` | The spec waits. The feature list shows it parked, after the active ones; the ready view, the ready check, build, verify and link-notes skip it and name `resume-spec`. Option `why`. |
| `resume-spec <slug>` | `spec resume <slug>` | A parked spec is active again. Lists the notes marked as waiting for it and offers them to `link-notes`; they are never folded in without a card. |
| `retire-spec <slug>` | `spec retire <slug>` | The spec is no longer wanted. Lists the links in other specs and notes that still point at it ("links to fix") and edits none of them. Option `why`. |

A retired spec stays retired: it is not parked or resumed again.

## Engine

Run `python -X utf8 -m crav1_2 <engine words>` with `~/{{PROJECT_DIR}}/engine` on `PYTHONPATH` (`v2` in this kit repo). The project is the working directory. Do not pipe or redirect the engine output.

- With `why`, put the reason after it as one quoted line: `spec park feed-intake why "Waiting for partner A"`. Take the reason from the invocation or the conversation; do not ask for one when none was given.
- Without `yes` the engine prints what it would append, the links to fix or the waiting notes, and writes nothing. Show it and ask one yes. On yes, run the same words with `yes` at the end.

Print `text` as it is. Print the `ending`; do not run what it names. Do not add a `Next:` line.
