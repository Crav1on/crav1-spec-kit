# add-scenarios

`/crav1-2-spec add-scenarios <slug>` checks a spec's acceptance scenarios and offers to turn old 1.x acceptance checks into Given/When/Then scenarios. Writes spec.md only after the card's yes. Does not commit.

Behaviour checks in a 2.0 spec are Given/When/Then scenarios with stable ids (`AC1`, `AC2`, …). MUST rules and non-functional limits stay plain bullets. This word lists a spec's scenarios, runs the scenario lint, and offers one card that converts old acceptance checks (plain bullets, such as the ones `new-spec` writes) into scenarios. It writes only after that card's yes. It does not commit.

It works only on a 2.0 spec. The engine refuses a 1.x spec folder (no `slice.created`, or no status line) with a plain reason; print it and stop.

## Option words

Take a word that is already in the invocation. Do not ask which word it was.

| Option | Meaning |
| --- | --- |
| `<spec-slug>` | the spec under `crav1/specs/<spec-slug>/` |
| `dry-run` | show the card and the proposed scenarios, write nothing |
| `convert-all` | replace every listed check with its scenario |
| `pick-some` and numbers | replace only the numbered checks, for example `pick-some 2` |
| `skip` | leave the old checks as they are |

## Engine

Run `python -X utf8 -m crav1_2 scenarios <spec-slug>` with `~/{{PROJECT_DIR}}/engine` on `PYTHONPATH` (`v2` in this kit repo). The project is the working directory. Add `repo <path>` only when it is somewhere else. Do not pipe or redirect the engine output. Read it directly.

1. Run it with `{}` on stdin. Print `text`: the scenarios, the plain statements that stay, the old behaviour checks, and any lint finding.
2. When `needs_proposal` is false, print the `ending` and stop.
3. When `needs_proposal` is true, draft one scenario for each numbered old behaviour check. Keep what the check means. Do not add behaviour. Write the steps in the spec's own language, with the keywords Given, When, Then in English. A check that varies only in data becomes one scenario: name a column as `<column>` in a step and give `examples` with a `header` and `rows`. Send the drafts on stdin as `{"proposals":[{"check":1,"name":"...","given":["..."],"when":["..."],"then":["..."]}]}`.
4. Print `card_text` and stop. The card has no recommendation, because only the spec owner knows whether each scenario says what the check meant. The card names that missing fact.
5. On the user's word, run the same command with that word, the same `proposals`, and the `spec_hash` the card returned. The engine refuses when the spec changed since the card. Run step 1 again then.

A MUST rule or a limit is never a proposal. The engine refuses one.

When this is the first kit 2.0 command in the session, run `todo reminders` first and print its `text` when it is not empty. The ending may carry reminders. Print them as they are.

Print the engine's `ending` when it is present. It starts with `Run next:` and has at most one `Also recorded:` line. Do not add a `Next:` line. Do not tell the user to edit a file: the engine writes the scenarios on yes.

`python -X utf8 -m crav1_2 spec-template` prints the 2.0 spec template. `python -X utf8 -m crav1_2 lint` includes the scenario lint: a duplicate id, a missing id, a missing Then, steps out of order, a malformed or non-English step keyword, a step that names an id the spec does not have, a MUST inside a scenario, and an example table that does not match its steps. Each finding carries its line.

`/crav1-2-walk ready-check <slug>` lists the slice's scenarios without a test and the same scenario findings. It writes nothing.
