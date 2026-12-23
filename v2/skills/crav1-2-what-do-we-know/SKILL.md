---
name: crav1-2-what-do-we-know
description: >-
  Answer what we know from crav1/sot/, the specs, the system notes, the
  glossary, code and the event log, and the glossary. Use when the user runs
  /crav1-2-what-do-we-know with show-sot, show-facts, show-decisions,
  show-assumptions, known-about <topic>, where-we-stand <slug>,
  explain-system, explain-tech <technology>, explain-code
  <file|function|diff>, look-up, research-terms, recheck-repos, or a report
  word (report-feature-short, report-feature-full, report-change-short,
  report-change-full, report-build-short, report-build-full), or with a
  question or a target and no word. A word is a
  starting lens: with little there the answer widens. Writes only a kept AI
  note, the glossary and recheck findings, after a yes.
---

# What do we know

This skill reads. It writes only a kept AI note under `crav1/sot/ai-notes/`, the glossary with its notes, and the recheck findings you keep or dismiss, after a yes, and the glossary's git-ignored working copy when asked. It does not commit. The same words apply in Cursor, Claude Code, and Codex.

## Words

| Word | What it shows | Read |
| --- | --- | --- |
| `show-sot` | the index, newest first | engine `show-sot` |
| `show-facts` | cited facts and their quotes | engine `show-sot facts` |
| `show-decisions` | the decision log, superseded entries marked | engine `show-sot decisions` |
| `show-assumptions` | open and closed assumptions | engine `show-sot assumptions` |
| `known-about <topic>` | the SoT notes first, widened when they hold little | `references/known.md` |
| `where-we-stand <slug>` | one spec's headings, questions, holds and tasks first, widened when they hold little | `references/known.md` |
| `explain-system [<question>]` | the system notes and glossary first | `references/explain-system.md` |
| `explain-tech <technology>` | where this project uses it; `keep-note` keeps the answer | `references/explain-tech.md` |
| `explain-code <target>` | a file, a function or a diff, walked in run order | `references/explain-code.md` |
| `look-up [<term>]` | the glossary, or one term with its sources; `as-file` writes the working copy | `references/glossary.md` |
| `research-terms [<terms>]` | what is known about each term; a meaning found is kept as a note, then added | `references/glossary.md` |
| `recheck-repos [<repo>]` | code no spec covers, and spec claims the code no longer bears out, as numbered findings | `references/recheck-repos.md` |
| `report-feature-short <slug>`, `report-feature-full <slug>` | one feature for people outside the kit | `references/reports.md` |
| `report-change-short <change>`, `report-change-full <change>` | one change: a branch, a pull request or a commit range | `references/reports.md` |
| `report-build-short <slug>`, `report-build-full <slug>` | one feature's build, in dependency order | `references/reports.md` |

The options `focus-security`, `focus-pending`, `only-mine` and `read-live-now` go after a lens word or a question; they are in `references/known.md`. Nothing is read live without `read-live-now`.

## Pick the path

A word in the invocation is taken. Do not ask. Read only the reference its row names, and `references/known.md` for every lens and option.

- A show word: run its engine words.
- No word, but a question or a target (a slug, a topic, a file): answer directly and widely. Run `known read <the question or target as typed>` and answer from its packet, as `references/known.md` says.
- No word, no question and no target: run `python -X utf8 -m crav1_2 words card what-do-we-know plain`, print its text, and stop. Only then. Do this in chat and in a headless run.

Run `python -X utf8 -m crav1_2` and the engine words. `PYTHONPATH` is `~/{{PROJECT_DIR}}/engine`, or `v2` in this kit repo. The project is the working directory. Add `repo <path>` only when it is somewhere else; add `repo <name>` to read the code of a repo beside the kit.

Do not pipe or redirect the engine output (`| head`, `| python -c`, `>`). Read it directly. `plain` prints the text instead of JSON.

When this is the first kit 2.0 command in the session, run `todo reminders` first and print its `text` when it is not empty. That command writes nothing either.

## The show words

Print the `text` field. If it has a broken-pointer section, include it. That section names a missing note file, a passage anchor that is gone, a cite that is not a passage, and a source quote that is gone. Do not tell the user to edit a file.

Do not add a `Next:` line. There is no card after an answer.
