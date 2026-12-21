# open-pr, release-pr

## What have I missed

Before a pull request opens, ask this once. Read what exists for the slice: `crav1/specs/<slug>/spec.md`, `crav1/specs/<slug>/tasks.md` and `crav1/specs/<slug>/verify.md`. Then name, in one short list, what looks missing: a task with no tick, a task with no verify result, an open question, an acceptance check nothing covers. Ask: "Anything else this pull request should say or do first?"

When there is no spec for the slice yet, say so plainly: "There is no spec for <slug> yet. The pull request names its tasks and the change." Then ask the same question once.

Do not ask again on a re-run that only updates the pull request.

## Draft the words

- **Title:** one line, at most 72 characters, saying what the change does.
- **Body:** what changes and why, in a few short lines; the tasks it does (`T1 Add the nightly import`, from `tasks.md`); a `Verified:` line from `verify.md` when it has results, else `Verified: not yet`; risks, when there are any; the work item mention (`AB#<id>` on GitHub, `#<id>` on Azure DevOps) when `crav1/specs/<slug>/work-item.md` names one.
- There is no plan yet, so name the tasks and the change. Never invent a result.

Write the body to a temporary file outside the repo, then preview:

`ship pr <slug> title "<title>" body-file <temporary file> [draft]`

Add `draft` when the owner wants a draft. The preview says whether it opens a new pull request or updates the open one for this branch; a re-run updates and never opens a second one. Show it, ask for the one yes, then run the same words with `yes`.

## What the engine does

It finds the pull request by branch on the repo's host, opens it when there is none, and updates its title and body when there is one. It records `branch.created` when the branch has no record yet and `pr.opened` once per pull request; in a code repo beside the kit, both carry the repo name.

It refuses a pull request from a base branch, into a base the remote does not have, and before the branch is pushed as it is here (the step is then `/crav1-2-commit and-push <slug>`). When the host cannot be reached or the CLI is not signed in, it says so in plain words and writes nothing. Print that and stop.

## release-pr

`release-pr` is about branches, not a slice: no slug. The pair comes from the repo's promotion lines (the 1.x file, read only): the branch of the environment just below the last one is released into the branch of the last one, for example `develop` into `main`.

Preview first: `ship release` (or `ship release <source> into <target>`). It prints the commits and the recorded pull requests that go in, the title and the body, built from the record: one line per merged pull request with its tasks, then the tasks, then "nothing recorded" for a merge the log does not know. You write no body.

When the engine asks "Which branch is released into which?", ask the user that one plain question and run `ship release <source> into <target>` with the answer. When the user names branches that differ from the promotion lines, the engine says so; show it.

Then the one closing question: **Yes, do it (Recommended)**, **Change**, **Stop**. On yes, run the same words with `yes`. It opens the release pull request, or updates the open one: never a duplicate.

