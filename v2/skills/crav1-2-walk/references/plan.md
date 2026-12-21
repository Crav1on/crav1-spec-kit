# Branch: plan

The invocation starts with a spec slug, the folder under `crav1/specs/`.

Run:

```text
python -X utf8 -m crav1_2 flow plan tighten-and-plan <slug>
```

Add the words the invocation has, after the slug:

- `finding <part> <what>`: a finding names the part and what it touched, as in `finding tighten-constraints Constraints`. The part is its id or its readable form.
- `changed <input> ...`: one or more inputs that changed, as in `changed Constraints Acceptance checks`. An input is a section heading, a code such as `spec:constraints`, `questions`, `tasks`, a task id such as `T3`, a spec id such as `AC1`, `sot`, or `decisions`.

With no extra word, the engine compares what each part read when it last finished with the slice now, by content.

The text lists the parts to rerun, in order, and the parts skipped as untouched, each with a one-line reason. A part is named by its plain name first and its id in parentheses.
