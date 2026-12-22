---
name: crav1-2-review
description: >-
  Review kit work with one independent agent. Use when the user runs
  /crav1-2-review with check-architecture, check-security, carte-blanche or
  check-plan, or the options strike, bring-back and keep-review. One fresh
  agent judges from a short packet; scripts pick the target and check its
  answer, and the findings are recorded as events after one yes. Does not
  commit. A pull request review is /crav1-2-review-pr, not this skill.
---

# Review

One fresh agent judges; the engine picks the target, builds the agent's packet, checks every field of its answer and records the findings as events. Never review in your own voice. The review text stays in chat; no file is written unless the user asks with `keep-review`. This skill does not commit. The same words apply in Cursor, Claude Code, and Codex.

## Words

Take the word that is already in the invocation. Do not ask which word it was. Read the one reference for the word, then follow it; the four checks also read `references/run.md`. Read nothing else.

| Word | Read |
| --- | --- |
| `check-architecture [<target>]` | `references/check-architecture.md` |
| `check-security [<target>]` | `references/check-security.md` |
| `carte-blanche [<target>]` | `references/carte-blanche.md` |
| `check-plan <slug>` | `references/check-plan.md` |
| `bring-back [<target>]` | `references/bring-back.md` |
| `keep-review <topic>` | `references/keep-review.md` |

The target is the word after the review word: none for the system notes, a 2.0 spec slug, a design topic, a branch, a pull request number or a commit range. The engine picks it; do not ask for it.

Which word, when the user says what they want in plain words:

- The structure of the system, a spec, a design topic or a change: components, boundaries, decisions and hunches: `check-architecture`.
- Trust, data and attack surface: `check-security`.
- An open look with no checklist: `carte-blanche`.
- A spec's plan and tasks against the spec: `check-plan`.
- A finding struck earlier should count again: `bring-back`. The review text should be kept as a file: `keep-review`.
- A finding is wrong or already settled: `strike FN-xxxx why "<why>"`, after any review word (`references/run.md`).

With no word, or a word that is not in this table, run `python -X utf8 -m crav1_2 words card review plain`, print its text, and stop. Do not guess a word.

`PYTHONPATH` is `~/{{PROJECT_DIR}}/engine`, or `v2` in this kit repo. Do not pipe or redirect the engine output.
