---
name: crav1-2-spec
description: >-
  Work on one spec. Use when the user runs /crav1-2-spec with link-notes
  (link unread SoT notes into a spec, card by card) or add-scenarios (check
  a spec's scenarios and turn old acceptance checks into scenarios), each
  with a spec slug. Writes only after a card's yes. Does not commit.
---

# Spec

One word, one spec. This skill does not commit. The same words apply in Cursor, Claude Code, and Codex.

## Words

Take the word that is already in the invocation. Do not ask which word it was. Read exactly one reference for the word, then follow it. Read nothing else.

| Word | Read |
| --- | --- |
| `link-notes <slug>` | `references/link-notes.md` |
| `add-scenarios <slug>` | `references/add-scenarios.md` |

With no word, or a word that is not in this table, run `python -X utf8 -m crav1_2 words card spec plain`, print its text, and stop. Do not guess a word.

`PYTHONPATH` is `~/{{PROJECT_DIR}}/engine`, or `v2` in this kit repo. Do not pipe or redirect the engine output.
