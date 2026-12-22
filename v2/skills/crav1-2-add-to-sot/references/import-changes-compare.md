# Compare

Each change is linked to its main spec and to every other spec whose files it touches. Compare it with each linked spec separately.

Read the change with `git show <commit>` and the spec's `spec.md`, `plan.md` and `tasks.md`. A disagreement is the code doing something the spec says otherwise: a behaviour, a rule, data, an interface, a limit. Work the spec has not reached yet, style and naming are not disagreements.

Give each disagreement in `disagreements`, with the commit, the spec slug and one line that says what each side says:

```json
{"commit": "7c0e2b8a1f00", "spec": "login", "text": "The code posts to /v1; the spec says /v2.", "answer": "open"}
```

Each one opens a `question.opened` that names the change's SoT entry. Ask the choice in the yes card, always with the engine's warning:

- `implementation (Recommended)`: the implementation takes precedence; the spec is updated later, after confirmation (`/crav1-2-spec link-notes <slug>`)
- `spec`: the spec takes precedence; the code must change (the ending then names `/crav1-2-build fix-item <slug>`)
- `open`: the question stays open

An `implementation` or `spec` answer also writes `question.answered`. This run never edits a spec and never changes code. After a `spec` answer, print the engine's `ending` as it is; it names the build fix word for the code. Do not run it.

Give one line per change in `summaries`: what the change does, in your words. It is stored as an inferred know-about block, not as a fact.
