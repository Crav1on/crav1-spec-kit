---
name: crav1-2-show-sot
description: >-
  Read crav1/sot/ and answer what we know. Use when the user runs
  /crav1-2-show-sot with no word, none, facts, decisions, assumptions,
  or about-<topic>. Writes nothing.
---

# Show SoT

Read-only. This skill writes nothing and does not commit. The same words apply in Cursor, Claude Code, and Codex.

| Word | What it shows |
| --- | --- |
| (none) or `none` | the index, newest first |
| `facts` | cited facts and their quotes |
| `decisions` | the decision log, superseded entries marked |
| `assumptions` | open and closed assumptions |
| `about-<topic>` | passages and decisions that mention the topic |

A word in the invocation is taken. Do not ask. If the word is not one of these, run the engine anyway. It stops and lists the valid words. Print that list and stop. Do this in chat and in a headless run.

Run `python -X utf8 -m crav1_2 show-sot` and the word. `PYTHONPATH` is `~/{{PROJECT_DIR}}/engine`, or `v2` in this kit repo. The project is the working directory. Add `repo <path>` only when it is somewhere else.

Do not pipe or redirect the engine output (`| head`, `| python -c`, `>`). Read it directly. `plain` prints the text instead of JSON.

When this is the first kit 2.0 command in the session, run `todo reminders` first and print its `text` when it is not empty. That command writes nothing either.

Print the `text` field. If it has a broken-pointer section, include it. That section names a missing note file, a passage anchor that is gone, a cite that is not a passage, and a source quote that is gone. Do not add a `Next:` line. Do not tell the user to edit a file. There is no card.
