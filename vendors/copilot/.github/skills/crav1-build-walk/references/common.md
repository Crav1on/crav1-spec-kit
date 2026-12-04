# Build walk, shared rules

Read this once, when `route` lists it. A step file does not repeat it. Everything else is in the file for the point you are at (1.222.0).

First step: print only `lead`, then `ending`, from `scripts/build_walk.py next --root <spec folder> --branch <branch> --vendor copilot`, as is.

## The ending

`Run next:` is first, each command alone in a code span, then `Waiting:` and `Uncommitted:` when they apply. The ending has no `Next:` line (1.157.0). Your own prose has no `Next:` line either (1.198.0). Never add a line of your own, and never print a step skill's own suggestion, such as `/crav1-open-pr` after a commit. Label and layout details: [ending.md](ending.md), only when an ending needs explaining.

On a walk branch the merge is always `/crav1-build-walk <slug> <branch>`, never `/crav1-merge-pr` (1.221.0).

**Written (1.221.0, 1.222.0).** `next` and `branch_run.py ending` work out the `Written:` line from git: a local commit or a push since the walk's start commit, and each uncommitted file in the spec folder. Pass `--written <kind>:<target>` only for what git cannot see, for example `--written comment:71`; never `commit:`, `push:` or `file:`.

**Own files (1.221.0).** When `next` (or `branch_run.py ending`) returns `commit_own`, the files this walk wrote are not committed (progress files, `claims.md`, `verify.md`, a `spec.md` whose only change is its `Synced at:` line, the pull request's note). Show its card:

Card: Commit the 3 files this walk wrote?
- **Commit them on this branch (Recommended)** (`yes`): a local commit in the specs repo (not pushed, only you), then the ending says what was written.
- **Leave them uncommitted for now** (`not-now`): nothing is committed and the ending keeps its Uncommitted line.

On yes run `build_walk.py commit-own --root <spec folder> --branch <branch> --yes --vendor copilot` and print its `written` line.

A step skill is opened by its sibling path, for example `../crav1-build-tasks/SKILL.md` (`crav1-docs/reference/open-skill-file.md`), never as a slash command. A gap found mid-walk: read `crav1-docs/reference/gap-path.md` then, not before. Never rebase.
