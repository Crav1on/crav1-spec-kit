---
name: crav1-2-spec
description: >-
  Work on 2.0 specs. Use when the user runs /crav1-2-spec with new-spec
  (start a spec from one sentence), from-notes (captured notes and named
  repos become one spec per feature), link-notes (link unread SoT notes into
  a spec, or sort them onto the specs, card by card), add-scenarios
  (turn old acceptance checks into scenarios), park-spec, resume-spec,
  retire-spec, merge-specs and convert-spec (the spec lifecycle), or
  split-steps (steps a plan groups tasks by), or export-spec (a spec's
  requirement lines in another format, to Downloads). Writes only after a yes.
  Does not commit.
---

# Spec

Specs, not chat history, are the source of truth: change work lives in its spec folder, `crav1/specs/<slug>/`. The kit writes only 2.0 specs: a spec that `new-spec` started, with its status line. A 1.x spec folder is refused. This skill does not commit. The same words apply in Cursor, Claude Code, and Codex.

## Words

Take the word that is already in the invocation. Do not ask which word it was. Read exactly one reference for the word, then follow it. Read nothing else.

| Word | Read |
| --- | --- |
| `new-spec <slug>` | `references/new-spec.md` |
| `from-notes [<notes>] [repos <name>...]` | `references/from-notes.md` |
| `link-notes [<slug>]` | `references/link-notes.md` |
| `add-scenarios <slug>` | `references/add-scenarios.md` |
| `park-spec <slug>` | `references/lifecycle.md` |
| `resume-spec <slug>` | `references/lifecycle.md` |
| `retire-spec <slug>` | `references/lifecycle.md` |
| `merge-specs <from> into <to>` | `references/lifecycle.md` |
| `convert-spec <slug>` | `references/lifecycle.md` |
| `split-steps <slug>` | `references/lifecycle.md` |
| `export-spec <slug>` | `references/export-spec.md` |

Which word, when the user says what they want in plain words:

- One sentence about something new the product should do, and no spec for it yet: `new-spec`.
- A pile of captured ideas, a bundle of notes, or existing repos that should become specs, one per feature: `from-notes`.
- Notes in the Source of Truth that a spec has not read: `link-notes` with the slug; with no slug the notes are sorted onto the 2.0 specs.
- A spec whose acceptance checks are plain lines that describe behaviour: `add-scenarios`.
- A spec that waits, comes back, or is no longer wanted: `park-spec`, `resume-spec` or `retire-spec`.
- Two specs that describe one feature: `merge-specs`. A spec that should only be kept as a source: `convert-spec`.
- A spec whose parts should become steps a plan can group tasks by: `split-steps`.
- A spec someone outside the kit should read, as EARS, OpenSpec, YAML, JSON, BMAD, or a document: `export-spec`. Only when asked.

With no word, or a word that is not in this table, run `python -X utf8 -m crav1_2 words card spec plain`, print its text, and stop. Do not guess a word.

`PYTHONPATH` is `~/{{PROJECT_DIR}}/engine`, or `v2` in this kit repo. Do not pipe or redirect the engine output.
