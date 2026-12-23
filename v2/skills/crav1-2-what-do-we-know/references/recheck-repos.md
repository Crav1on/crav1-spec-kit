# Recheck the repos against the specs

Use this path for `recheck-repos [<repo>] [changed-since <ref>]` (C019). It runs the walk's code-check part over every active 2.0 spec and finds two things:

- code no spec covers: a tracked code file that no spec or plan names by its path, its folder, its file name or its stem;
- spec claims the code no longer bears out: a path, or a `name()`, quoted in a spec's acceptance checks or constraints or in a plan's files likely touched, that the code no longer has.

## Run

Run `recheck`, with `repo <name>` when the invocation names a repo beside the kit, and `changed-since <ref>` when it has one. `changed-since` limits both checks to the files changed since that commit. It prints numbered findings and writes nothing.

Show the numbered findings as the engine prints them. Kept findings from earlier runs are listed by handle; dismissed ones are only counted.

## Keep or dismiss

Ask one closing question: **Keep all (Recommended)**, **Keep some** (the numbers), **Dismiss one** (its number and why), **Stop**.

- Keep: run `recheck keep <numbers>` (or `keep all`) with the same `repo` and `changed-since` words. It previews; on yes, run the same words with `yes` at the end. Each kept finding is one `finding.recorded` with `kind: recheck`.
- Dismiss: run `recheck dismiss <number or FN handle> why "<why>"`, then the same words with `yes`. A dismissal is the same record, struck, with its why.
- Bring back: `recheck bring-back` lists the dismissed ones; `recheck bring-back <FN handles>` keeps them again after a yes.

It writes no repo note: no `landscape.md` and no `repos.md`; `repos.md` stays generated from the repo record. It writes no spec and no plan. Fix a kept finding in the spec or in the code, as its own step.

Print the engine's text. Do not add a `Next:` line.
