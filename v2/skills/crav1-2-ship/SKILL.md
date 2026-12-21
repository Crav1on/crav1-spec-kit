---
name: crav1-2-ship
description: >-
  Ships a change: commits the named files, pushes, catches up by merging,
  opens or updates the pull request, merges it with a merge commit when every
  check is green, tidies up, and opens the release pull request. Use when
  the user runs /crav1-2-ship with commit, pr, release or merge (branch, push
  and catch-up go with commit, tidy with merge). The engine does the exact work; you draft only the words.
---

# Ship

The engine does every exact step: git, the host (`gh` or `az`), and the log. You draft only the words: the commit message and the pull request title and body. Tasks said in chat go through `/crav1-2-walk edit-task <slug>`. Never run `git`, `gh` or `az` yourself. Never edit a file the engine writes: the events log, `tasks.md`, `status.md`, `verify.md`.

Engine: `python -X utf8 -m crav1_2` with `~/{{PROJECT_DIR}}/engine` on `PYTHONPATH` (in this kit repo, `v2`). Print its text as it is, with at most one lead sentence. Do not pipe or redirect the engine output.

## First word

Read exactly one reference for the first word, then follow it. Read nothing else.

| First word | Read |
| --- | --- |
| `commit`, `branch`, `push`, `catch-up` | `references/commit.md` |
| `pr`, `release` | `references/pr.md` |
| `merge`, `tidy` | `references/merge.md` |

Any other first word, or none: run `python -X utf8 -m crav1_2 words card ship plain`, print its text, and read nothing yet.

## Every word

- **Slice.** The slug follows the word: `/crav1-2-ship commit <slug>`. With no slug, take it from the branch name (`feat/<slug>` or `spec/<slug>`); otherwise ask for it once.
- **Two setups.** When the code lives in a repo beside the kit, add `repo <name>` (a name `repos list` prints) to every engine call. The specs and the log stay where the kit lives, in the path the engine prints.
- **Preview, then one yes.** Run the engine word without `yes` first. It writes nothing and prints exactly what it would do. Show that, then ask one closing question: **Yes, do it (Recommended)**, **Change**, **Stop**. Where the host has no cards, the choice words are `yes`, `change`, `stop`. On yes, run the same words with `yes` added at the end. Each write has its own yes: the commit, the push, the pull request, the merge.
- **Refused.** A line that starts with `Refused:` stops the step. Print it and do what it names next. Never work around it, and never retry a refused merge on your own.
- **Ending.** The engine ends with `Run next:`. Print it as it is. Do not run the command it names.
- The owner's yes is the approval: no approval event is written. Merges are merge commits only; there is no squash and no rebase.
