# The shared slice parser

Kit 2.0.0-alpha.9. `crav1_2/slice_parse.py` is the one reader of a slice's lines. The rules on this page are the shared contract: every engine reader uses them, and a port (Fuku) mirrors them. When a rule changes, this page, the module, and `tests/test_slice_parse.py` change together.

The parser reads; it never writes a file, calls git, or asks a host. Its output is plain data that serialises to short JSON (`parse_slice(spec, plan, tasks)`, and `to_dict()` on each row, section, and question).

## Text

- CRLF, CR, and LF read the same. A leading byte-order mark is dropped. A final newline adds no empty line.
- A line inside a code fence (```` ``` ```` or `~~~`, fence lines included) is never a task row and never starts or ends a section.
- An HTML comment, such as the 2.0 owned mark `<!-- crav1-2:item I-0004 -->`, is not part of a mark's value.

## Task rows (`tasks.md`)

- A row is `- [ ]`, `- [x]`, or `- [X]`, any leading indent, then one or more spaces or tabs, then `T<n>` as a word, then an optional `:` or `.`. `- [ ]  T2: ...` (two spaces) is a row. `* [ ] T2`, `- [ ] **T2**`, and `T2` without a box are not.
- `text` is everything after the id. The same id on two rows gives two rows; the reader that uses them decides which wins.
- `(after: ...)`: the first such mark. Its task ids are the row's waits (`after`), and `after_recorded` says a mark was there. `PR n` inside it, and the prose `after PR n merges`, are `after_prs`.
- `(PR n)`, `(PR #n)`, `(PR n, merged)`: the row's pull-request notes. `pr` is the last note. `(PR n, merged)` and `(PR n) merged` are the merge mark.
- `(verify: ...)` (nested brackets kept), `(branch: ...)`, and `(map: ...)` are kept as written.

## Pull-request numbers

A number counts only from the record's own field, never from text elsewhere.

- A task row: its `(PR n)` notes only. `Close what PR 12 left open` names no pull request for that row. The same as 1.x since 1.220.0.
- A walk record (`build-progress/<branch>.md`): a `PR: <n>` header line; else the first number in the last `open-pr` step's `Result:`; else the last number in the last `merge-pr`, `comment`, or `wait-merge` step's `Result:`. The `Tasks:` line, task titles, and free text never count, so a record without such a field has no pull request. The same as 1.x `task_state.pr_of` since 1.222.0.
- One field value (a `Result:` value, or the text of a todo, which is the todo's own record): `PR 12`, `PR #12`, `pull request 12`, or a `/pull/12` link.

## Sections (`spec.md`, `plan.md`)

- A section is a `## ` heading and the lines under it, up to the next level one or level two heading. A `### ` heading stays inside it.
- A name matches a heading case-insensitively, with spaces collapsed. An exact title wins; otherwise a title with a trailing note matches: `## Risks (from review)`, `## Risks: rollout`, `## Risks — rollout`. `## Risks of rollout` does not match `Risks`.
- `Reviewed: ..., P# open: <n>` in `plan.md` is the review line; no such line means the review is unknown.

## Open questions (`spec.md`)

- A question is a top-level `- ` bullet under `## Open questions`.
- Its marks are the indented lines under it: a sub-bullet (`  - Blocks: T2`), or an indented `Blocks:` or `Answered:` line without a dash. A blockquote right under the bullet, before any mark, is the quoted question and stays apart from the text.
- A question with an `Answered:` mark is answered. An answered question takes no new answer and holds nothing.
- The last `Blocks:` mark decides. Its kind is `tasks` (`T1, T2`, any spacing around the comma), `none` (`none` or `none (reason)`), `whole` (`whole slice`, `the whole slice`), or `unparsed` (anything else). No `Blocks:` line is kind `missing`, and is reported as such.
- What a question holds: `tasks` holds those tasks; `none` holds none; `whole` and `unparsed` hold every open task; `missing` holds a task id named in the question text while that task is open. The ready check adds its own rule for `missing` (it may block the slice until resolve-open-questions is recorded).

## Cross checks

`missing` in `parse_slice` lists every `(after: T9)` and every open question's `Blocks: T9` that names a task `tasks.md` does not have. With no `tasks.md`, nothing is checked.

## Where the engine reads through it

`slice_read` (the ready check's task, question, section, review, and walk-record readings), `ready_check` (release gates, pull-request notes, open-PR holds), `holds`, `questions`, `refs.task_names`, `parts` (section and task fingerprints), `spec_edit` (the section a write goes into, and the task a `Waits on` line goes under), `todos`, `branch_map`, and `link_to_spec` (the gap finder's input).

## Where it differs from the old readers

Each difference has a test in `tests/test_slice_parse.py` (`Disagreements`) that names the old reading and shows the new one:

- two spaces after the box is a task (the old ready-check reader skipped it);
- a number in task prose or in `(after: PR n)` is not the task's pull request, and a walk record with no PR field names none (the old reader took the last number in the file);
- `Blocks: the whole slice` holds every open task, and `(after: T1)` on an open row does not make ticked `T1` open (the old hold reader);
- an answered question takes no answer and holds nothing (the old add-to-sot and hold readers);
- the engine's own `Blocks: T2 <!-- crav1-2:item ... -->` holds `T2`, not the whole slice (the old ready-check reader saw an unparsed line);
- an indented `Blocks:` line without a dash is read (the old ready-check reader missed it);
- `## Risks (from review)` is the risk section and `### Risks` under another section is not (the old readers split on the literal `## Risks`, or matched only the exact heading);
- a star bullet or a row inside a code fence is not a task; a level one heading ends a section.
