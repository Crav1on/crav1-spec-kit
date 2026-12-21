# open-pr, release-pr

## What have I missed

Before a pull request opens, ask this once. Read what exists for the slice: `crav1/specs/<slug>/spec.md`, `crav1/specs/<slug>/tasks.md` and `crav1/specs/<slug>/verify.md`. Then name, in one short list, what looks missing: a task with no tick, a task with no verify result, an open question, an acceptance check nothing covers. Ask: "Anything else this pull request should say or do first?" These findings are for the user only: they never go into the pull request.

When there is no spec for the slice yet, say so plainly to the user, then ask the same question once.

Do not ask again on a re-run that only updates the pull request.

## Outside words are plain

The title and the body are read outside the kit. They say "feature", and name no kit word (a skill or command word, spec, SoT, handover, slice), no task handle such as `T3`, no id such as `task_...`, and no kit path. Check any text with `review plain` (the text on stdin) before you show it; the engine runs the same check on every pull request, release body, review and reply, and refuses text that fails it.

## Draft the words

- **Title:** one line, at most 72 characters, saying what the feature does.
- **About:** a few short lines on what the feature changes and why, and risks when there are any, in plain words. Never a verify line, never a task list: the engine adds what changes from the record, by plain label.

Write the about lines to a temporary file outside the repo, then preview:

`ship pr <slug> title "<title>" [body-file <temporary file>]`

The preview prints the whole body the engine built, and whether it opens a new pull request or updates the open one for this branch; a re-run updates and never opens a second one. Show it, ask for the one yes, then run the same words with `yes`. Add `draft` only when the user asks for a draft.

## A task that failed

A task on the branch that failed or stopped does not hold the pull request back and does not make it a draft. The engine leaves it out of the body, opens a normal pull request, and prints `Told:` lines with suggestions. Show those to the user and go on; never put them in the pull request.

## What the engine does

It finds the pull request by branch on the repo's host, opens it when there is none, and updates its title and body when there is one. It never rewrites another person's pull request: when the open one was opened by someone else, it refuses and changes nothing. It records `branch.created` when the branch has no record yet and `pr.opened` once per pull request; in a code repo beside the kit, both carry the repo name.

It refuses a pull request from a base branch, into a base the remote does not have, and before the branch is pushed as it is here (the step is then `/crav1-2-commit and-push <slug>`). When the host cannot be reached or the CLI is not signed in, it says so in plain words and writes nothing. Print that and stop.

## release-pr

`release-pr` is about branches, not a slice: no slug. The pair comes from the repo's promotion lines (the 1.x file, read only): the branch of the environment just below the last one is released into the branch of the last one, for example `develop` into `main`.

Preview first: `ship release` (or `ship release <source> into <target>`). It prints the commits and the recorded pull requests that go in, the title and the body, built from the record and plain: one line per merged pull request, then what changes by plain label, then the merges with nothing recorded. No task handles. You write no body.

When the engine asks "Which branch is released into which?", ask the user that one plain question and run `ship release <source> into <target>` with the answer. When the user names branches that differ from the promotion lines, the engine says so; show it.

Then the one closing question: **Yes, do it (Recommended)**, **Change**, **Stop**. On yes, run the same words with `yes`. It opens the release pull request, or updates the open one: never a duplicate.

