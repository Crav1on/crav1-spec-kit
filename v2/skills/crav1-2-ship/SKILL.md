---
name: crav1-2-ship
description: >-
  Ships a change: makes the work branch, catches it up by merging, opens or
  updates the pull request, merges it with a merge commit when every check
  is green, tidies up, opens the release pull request, and shows how far a
  branch has been promoted, and syncs the specs to Azure Boards. Use when
  the user runs /crav1-2-ship with new-branch, catch-up, open-pr, merge-pr,
  tidy-up, release-pr, show-promotion or sync-boards. The engine does the
  exact work; you draft only the words.
---

# Ship

The engine does every exact step: git, the host (`gh` or `az`), and the log. You draft only the words: the pull request title and body. Tasks said in chat go through `/crav1-2-walk edit-task <slug>`. Never run `git`, `gh` or `az` yourself. Never edit a file the engine writes: the events log, `tasks.md`, `status.md`, `verify.md`.

Engine: `python -X utf8 -m crav1_2` with `~/{{PROJECT_DIR}}/engine` on `PYTHONPATH` (in this kit repo, `v2`). Print its text as it is, with at most one lead sentence. Do not pipe or redirect the engine output.

## Words

Take the word that is already in the invocation. Do not ask which word it was. Read exactly one reference for the word, then follow it. Read nothing else.

| Word | Read |
| --- | --- |
| `new-branch`, `catch-up` | `references/branch.md` |
| `open-pr` | `references/pr.md` |
| `release-pr`, `show-promotion` | `references/release.md` |
| `merge-pr`, `tidy-up` | `references/merge.md` |
| `sync-boards` | `references/boards.md` |

`new-branch` takes `from-branch <name>`; `merge-pr` takes `keep-branch`, `merge-anyway`, `on-branch` and `for-release`; `sync-boards` takes `suggest-only`, `with-tasks`, `pick-where` and `pull-changes`. Ship offers no commit and no push: those are `/crav1-2-commit` and `/crav1-2-commit and-push`. Any other word, or none: run `python -X utf8 -m crav1_2 words card ship plain`, print its text, and read nothing yet. Do not guess a word.

## Every word

- **Slice.** The slug follows the word: `/crav1-2-ship open-pr <slug>`. With no slug, take it from the branch name (`feat/<slug>` or `spec/<slug>`); otherwise ask for it once.
- **Two setups.** When the code lives in a repo beside the kit, add `repo <name>` (a name `repos list` prints) to every engine call. The specs and the log stay where the kit lives, in the path the engine prints.
- **Preview, then one yes.** Run the engine word without `yes` first. It writes nothing and prints exactly what it would do. Show that, then ask one closing question: **Yes, do it (Recommended)**, **Change**, **Stop**. Where the host has no cards, the choice words are `yes`, `change`, `stop`. On yes, run the same words with `yes` added at the end. Each write has its own yes: the branch, the pull request, the merge.
- **Refused.** A line that starts with `Refused:` stops the step. Print it and do what it names next. Never work around it, and never retry a refused merge on your own.
- **Ending.** The engine ends with `Run next:`. Print it as it is. Do not run the command it names.
- The owner's yes is the approval: no approval event is written. Merges are merge commits only; there is no squash and no rebase.
