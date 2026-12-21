---
name: crav1-2-what-do-we-know
description: >-
  Read crav1/sot/ and answer what we know. Use when the user runs
  /crav1-2-what-do-we-know with show-sot, show-facts, show-decisions,
  show-assumptions, or known-about <topic>. Writes nothing.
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
| `known-about <topic>` | passages and decisions that mention the topic | `show-sot about-<topic>` |

A word in the invocation is taken. Do not ask. With no word, or a word that is not in this table, run `python -X utf8 -m crav1_2 words card what-do-we-know plain`, print its text, and stop. Do this in chat and in a headless run.

Run `python -X utf8 -m crav1_2` and the engine words for the word. `PYTHONPATH` is `~/{{PROJECT_DIR}}/engine`, or `v2` in this kit repo. The project is the working directory. Add `repo <path>` only when it is somewhere else.

Do not pipe or redirect the engine output (`| head`, `| python -c`, `>`). Read it directly. `plain` prints the text instead of JSON.

When this is the first kit 2.0 command in the session, run `todo reminders` first and print its `text` when it is not empty. That command writes nothing either.

Print the `text` field. If it has a broken-pointer section, include it. That section names a missing note file, a passage anchor that is gone, a cite that is not a passage, and a source quote that is gone. Do not add a `Next:` line. Do not tell the user to edit a file. There is no card.
