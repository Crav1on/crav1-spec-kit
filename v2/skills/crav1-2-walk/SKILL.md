---
name: crav1-2-walk
description: >-
  Walks one spec toward a build. Use when the user runs /crav1-2-walk with a
  spec slug and no word (run the spec's tighten-and-plan parts in order, one
  fresh worker per part), or with ready-check (which tasks are ready, which
  wait and on what), look-ahead (which parts of the flow must rerun) or
  edit-task (add or change the tasks said in chat), each with a spec slug, or with an
  open-questions word: list-questions, settle-questions, hold-tasks,
  record-approval, draft-questions, draft-reply or research-request (a spec
  slug, for-design <topic> or all-open). ready-check, look-ahead,
  list-questions and the drafts write nothing; the other words write after
  one yes; the walk records each part it runs. Does not commit.
---

# Walk

One word, one spec. This skill does not commit and runs no other skill. The same words apply in Cursor, Claude Code, and Codex.

## Words

Take the word that is already in the invocation. Do not ask which word it was. Read exactly one reference for the word, then follow it. Read nothing else.

| Word | Read |
| --- | --- |
| `ready-check <slug>` | `references/ready-check.md` |
| `look-ahead <slug>` | `references/look-ahead.md` |
| `make-plan <slug>` | `references/make-plan.md` |
| `review-plan <slug>` | `references/review-plan.md` |
| `edit-task <slug>` | `references/edit-task.md` |
| `list-questions <slug>`, `for-design <topic>` or `all-open` | `references/questions.md` |
| `settle-questions <slug>`, `for-design <topic>` or `all-open` | `references/questions.md` |
| `hold-tasks <question> scope <scope>` | `references/questions.md` |
| `record-approval <slug>` | `references/questions.md` |
| `draft-questions <slug>`, `for-design <topic>` or `all-open`, then `as-mail`, `as-agenda` or `as-chat` | `references/drafts.md` |
| `draft-reply` | `references/drafts.md` |
| `research-request <question>` | `references/drafts.md` |

With a spec slug and no word, walk the spec: read `references/walk.md` only then, and follow it. The spec parts it runs are in `references/spec-parts.md` (since 2.0.0-alpha.34).

With neither a slug nor a word, or a word that is not in this table, run `python -X utf8 -m crav1_2 words card walk plain`, print its text, and stop. Do not guess a word.

## Every word

- **Engine.** `python -X utf8 -m crav1_2` with `~/{{PROJECT_DIR}}/engine` on `PYTHONPATH` (in this kit repo, `v2`). The project is the working directory. Do not pipe or redirect the engine output.
- **Two setups.** When the code lives in a repo beside the kit, add `repo <name>` (a name `repos list` prints) to `task-add`. The specs and the log stay where the kit lives, in the path the engine prints.
- **Preview, then one yes** (`edit-task` only). The engine word without `yes` writes nothing and prints what it would do. Show that, then ask one closing question: **Yes, do it (Recommended)**, **Change**, **Stop**. Where the host has no cards, the choice words are `yes`, `change`, `stop`. On yes, run the same words with `yes` added at the end.
- **Refused.** A line that starts with `Refused:` stops the step. Print it and do what it names next.
- **Ending.** The engine ends with `Run next:`. Print it as it is. Do not add a `Next:` line, and do not run the command it names.
