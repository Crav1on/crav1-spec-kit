# release-pr, show-promotion

Both words are about branches, not a spec: no slug. In a code repo beside the kit, add `repo <name>`.

## Where the pair comes from

The release pair comes from the promotion lines in the log: which branch each pipeline takes to which environment, in which order. `/crav1-2-add-to-sot map-cicd` writes them from the pipeline files. The branch of the environment just below the last one is released into the branch of the last one, for example `develop` into `main`. Environments rank by their name (dev, test, stage, pre-prod, prod) when every name says a step, else by the stage order. A pattern such as `release/*`, a tag line and an unresolved value are never a pair.

## release-pr

Preview first: `ship release` (or `ship release <source> into <target>`). It prints the commits and the recorded pull requests that go in, the title and the body, built from the record and plain: one line per merged pull request, then what changes by plain label, then the merges with nothing recorded. No task handles. You write no body. The body passes the same plain-text check as every pull request; see `references/pr.md` for the outside-words rule.

- **No promotion lines yet.** The engine says to map the pipelines first and its ending names `/crav1-2-add-to-sot map-cicd`. Name it; do not run it. The user may instead name both branches.
- **No single pair.** When the engine asks "Which branch is released into which?", ask the user that one plain question and run `ship release <source> into <target>` with the answer.
- **Named branches that differ.** When the user names branches that differ from the promotion lines, the engine says so; show it.

Then the one closing question: **Yes, do it (Recommended)**, **Change**, **Stop**. On yes, run the same words with `yes`. It opens the release pull request, or updates the open one: never a duplicate.

## show-promotion

`ship promotion <branch>` writes nothing and takes no yes. For each environment in the promotion lines it says whether that environment's branch has the commits of `<branch>`, whether the environment is production (from the environment marks; `not marked` when none), and the latest run of its pipeline. Unresolved values are listed as written. With no promotion lines it names `map-cicd`. When the commits are in the branch just below the last environment but not in the last one, the ending names `release-pr`. Print it as it is.
