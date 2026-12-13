# crav1-add-to-spec: a Blocks line for every added open question (1.222.0)

Read only when this run adds an open question to a spec. Pick the interpreter as `crav1-docs/reference/running-scripts.md` says.

First step: `scripts/added_questions.py check --root <spec folder> --input <file with the input text>`, after the question is written and before the run's closing yes.

An open question with no `Blocks:` line holds the tasks its text names, or the whole slice, so a branch run reads it as a hold and stops. Every question this run adds gets its `Blocks:` line in the same run.

## Ask once per added question

`check` lists the added questions that have no `Blocks:` line (`questions`) and one `card` for each. Put the input text in a scratch file outside the repos and pass it as `--input`: when the same input says the work goes ahead without waiting for the answers (`go_ahead`), each card's recommended option is **None, the work goes ahead** and `default` is `none`. A question that names tasks recommends holding those tasks. A question that names none, with no go-ahead in the input, is asked with no recommended option. `none` is always a valid answer.

Ask each card as given, one question per card, in the same batch as the run's other questions. Never ask again what the input already settles: with `go_ahead` true, list `Blocks: none` under each added question among the changes the run's closing yes shows, ask no separate card, and write it on that yes.

## Write the line

On the answer, run `scripts/added_questions.py write --root <spec folder> --question "<first words>" --blocks <none|T2,T4|whole slice> --yes`. It writes or replaces the one `- Blocks:` line under that question in `spec.md` and prints its `line`. Without `--yes` it writes nothing. The format is the one in [open-questions.md](open-questions.md).

The run's summary names each question with its `Blocks:` line, for example `Should T1 also retry on 503 answers? Blocks: none (the work goes ahead).`
