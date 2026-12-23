---
name: crav1-2-what-do-we-know
description: >-
  Answer what we know from crav1/sot/, the specs, the system notes, the
  glossary, code and the event log. Use when the user runs
  /crav1-2-what-do-we-know with show-sot, show-facts, show-decisions,
  show-assumptions, known-about <topic> or where-stand <slug>, or with a
  question or a target and no word. A word is a starting lens: with little
  there the answer widens. Writes nothing.
---

# What do we know

Read-only. This skill writes nothing and does not commit. The same words apply in Cursor, Claude Code, and Codex.

## Words

| Word | What it shows | Engine |
| --- | --- | --- |
| `show-sot` | the index, newest first | `show-sot` |
| `show-facts` | cited facts and their quotes | `show-sot facts` |
| `show-decisions` | the decision log, superseded entries marked | `show-sot decisions` |
| `show-assumptions` | open and closed assumptions | `show-sot assumptions` |
| `known-about <topic>` | the SoT notes first, widened when they hold little | `known read <topic> lens known-about` |
| `where-stand <slug>` | one spec's headings, questions, holds and tasks first, widened when they hold little | `known read <slug> lens where-stand` |

The options `focus-security`, `focus-pending`, `only-mine` and `read-live-now` go after a lens word or a question. For the lenses, widening and the options, read `references/known.md`. Nothing is read live without `read-live-now`.

## Pick the path

A word in the invocation is taken. Do not ask.

- A word from the table: run its engine words.
- No word, but a question or a target (a slug, a topic, a file): answer directly and widely. Run `known read <the question or target as typed>` and answer from its packet, as `references/known.md` says.
- No word, no question and no target: run `python -X utf8 -m crav1_2 words card what-do-we-know plain`, print its text, and stop. Only then. Do this in chat and in a headless run.

Run `python -X utf8 -m crav1_2` and the engine words. `PYTHONPATH` is `~/{{PROJECT_DIR}}/engine`, or `v2` in this kit repo. The project is the working directory. Add `repo <path>` only when it is somewhere else; add `repo <name>` to read the code of a repo beside the kit.

Do not pipe or redirect the engine output (`| head`, `| python -c`, `>`). Read it directly. `plain` prints the text instead of JSON.

When this is the first kit 2.0 command in the session, run `todo reminders` first and print its `text` when it is not empty. That command writes nothing either.

## The show words

Print the `text` field. If it has a broken-pointer section, include it. That section names a missing note file, a passage anchor that is gone, a cite that is not a passage, and a source quote that is gone. Do not tell the user to edit a file.

Do not add a `Next:` line. There is no card after an answer.
