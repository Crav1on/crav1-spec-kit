# new-spec

`/crav1-2-spec new-spec <slug>` starts a 2.0 spec from one sentence. It captures the sentence and the answers as one SoT note, then writes the spec from the template. Writes only after one yes. Does not commit. Makes no branch.

## One turn

1. Restate the sentence in one line, in the user's words.
2. Propose the smallest spec: a title, and for each section of the template only the lines the sentence and the answers support. Sections: Problem, Goals, Non-goals, Users and journeys, Acceptance checks, Constraints. Leave a section empty rather than invent a line.
3. Ask at most 7 questions, all in this one turn, the ones that shape the spec most. Do not ask what the sentence, the files or an earlier answer already settles. The engine refuses more than 7.
4. With no slug in the invocation, propose one from the sentence: lower-case words joined by `-`.

Do not write open questions, approvals, branches or claims into the spec. They live in the log and show on the generated status page.

## Engine

Run `python -X utf8 -m crav1_2 spec new-spec <slug>` with `~/{{PROJECT_DIR}}/engine` on `PYTHONPATH` (`v2` in this kit repo) and one JSON object on stdin. The project is the working directory. Do not pipe or redirect the engine output.

```json
{"sentence": "Partner B gets the weekly file over the secure channel.",
 "title": "Partner B weekly file",
 "answers": [{"question": "Which window does partner B use?", "answer": "The Monday window."}],
 "sections": {"Goals": [{"text": "Send the weekly file in the Monday window.", "from": [1]}]}}
```

- `answers`: each question you asked and the user's answer, in the user's words, one line each.
- `sections`: each line and `from`, where it comes from: `0` is the sentence, `1` the first answer, and so on. A line may clarify what the passage says. With no Problem line, the sentence is the problem.
- `who` (optional): the speaker; the default is the spec owner.

Without `yes` the engine prints the note and the spec it would write (`spec_text`) and writes nothing. Show the spec and ask one yes. On yes, run the same command with `yes` at the end and the same JSON.

With `yes` the engine:

- refuses more than 7 questions, a bad slug, or a slug that already has a spec;
- captures the sentence and the answers as one note (`p-001` is the sentence, then each answer);
- appends `slice.created`, and writes the spec with each filled line linked to its note passage.

Print `text` as it is: its first line is the reminder that keeps feature and spec apart. It prints once, here; the status page carries it after. Never copy it into the spec, the plan, or text outside the kit.

Print the `ending`. It offers `/crav1-2-ship new-branch <slug>`; do not run it. Do not add a `Next:` line.
