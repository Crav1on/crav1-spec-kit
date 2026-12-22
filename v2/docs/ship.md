# Ship: from edited files to a merged pull request (2.0.0-alpha.22; release, 2.0.0-alpha.24; words II, 2.0.0-alpha.28; release lines, 2.0.0-alpha.30)

`/crav1-2-commit` and `/crav1-2-ship` take a change from "files edited" to "merged pull request". From 2.0.0-alpha.28 the skill words are `/crav1-2-commit` (with `and-push`) and `/crav1-2-ship new-branch`, `catch-up`, `open-pr`, `merge-pr`, `tidy-up` and `release-pr`; the engine words below stay. The engine does the exact work: git, the host, the log. The model drafts only the words: the commit message, the pull request title and body, task labels. The skill never runs `git`, `gh` or `az` itself and never edits a file the engine writes.

## Preview, then yes

Every word below, given without `yes`, prints a short plain preview of exactly what it would do and writes nothing: no file, no commit, no push, no host write, no event. The same words with `yes` at the end do it. The owner's one closing yes per write (commit, push, pull request, merge) is the approval, so no `approval.*` event is written. A refusal starts with `Refused:` and says what to do next. Every result ends with the engine's `Run next:` naming the next step. The result is short JSON; `plain` prints text.

## The words

| Word | What it does | Appends |
| --- | --- | --- |
| `task-add <slug> "<label>" [after <task>...]` | Adds one task to the slice and rebuilds its `tasks.md` from the log. `after` names tasks of the same slice by handle (`T1`) or id. | `slice.created` (new slice only), `task.created` |
| `ship branch <slug> [spec] [from-branch <name>]` | Makes `feat/<slug>` (or `spec/<slug>`, specify only) from the base branch, or from the named branch, which is then its recorded base, and switches to it. | `slice.created` (new slice only), `branch.created` |
| `commit [<slug>] files <path>... message "<text>" [item <id>] [tasks <task>...] [and-push]` (2.0.0-alpha.28; was `ship commit`) | Needs no spec: the slug, said or given by the branch name, brings the spec's work item mention. Refused on `main`, `master`, `develop`, the default branch and `release/*`, and with `tasks` on `spec/<slug>`. The preview names the commit style from the settings. Stages only the named files and commits them with the repo's own identity. Strips tool attribution lines (a tool's `Co-authored-by`, "Generated with"); a real person's lines stay. `item` adds the work item mention as the last line: `AB#<id>` on GitHub, `#<id>` on Azure DevOps. | `commit.created`, through the same record function as `source commit-created`, so the source-change import skips the commit |
| `commit [<slug>] and-push` (was `ship push`) | Catches up first (as `ship catch-up` does), then a plain push of the current branch; sets the upstream on the first push. A remote that moved is merged in, never refused and never forced. | nothing |
| `ship catch-up <slug>` | Fetches, then merges the remote's copy of the branch and the base recorded on its `branch.created` (the default branch when there is none). Never rebases, never squashes. The event log merges by its union rule; a conflict only in generated views is rebuilt from the merged log and committed; any other conflict stops, lists the files and leaves the merge. | nothing |
| `ship pr <slug> title "<text>" [body-file <path>] [draft]` | Builds the body: the about lines from the file, then what changes by plain label; no task handles, no verify line. Title and body pass the posted-text check. Finds the pull request by branch on the repo's host; opens it when there is none, updates its title and body when there is one, never another person's. A re-run never opens a second one. A failed task stays out of the body; the pull request still opens as a normal one and the user is told. | `branch.created` (when the branch has no record), `pr.opened` (once per pull request) |
| `ship merge <slug> [pr <n>] [keep-branch] [merge-anyway] [on-branch] [for-release]` | Takes `pr <n>`; with one open pull request it names it, with two or more it asks. A reviewer's latest changes-needed blocks unless `merge-anyway`. Reads the checks through the `ci-status` read; merges with a merge commit, the checked head commit pinned. The host deletes the source branch unless `keep-branch` or another open pull request goes into it. A pull request merged or closed on the host is recorded, not refused. Ticks the merged tasks, with finished unticked tasks as the safety net. | `pr.merged` (`seen: host`) or `pr.closed`, `branch.deleted` when the host deleted the branch, `task.ticked` |
| `ship tidy <slug>` | Switches to the base branch, fast-forwards it from the remote, and deletes the merged local branch. | nothing |
| `ship release [<source>] [into <target>] [draft]` (2.0.0-alpha.24) | Opens the release pull request from one long-lived branch into the next, or updates the open one. No slug. | `branch.created` (the source, when it has no record), `pr.opened` with `release: true` |
| `ship promotion <branch>` (2.0.0-alpha.30) | Where the branch's commits stand per environment, from the marks, the promotion lines and the latest runs. Read-only, no yes. | nothing |

The skill words map onto these: `/crav1-2-commit` and `and-push` onto `commit`; `new-branch` onto `ship branch`; `catch-up`; `open-pr` and `release-pr` onto `ship pr` and `ship release`; `merge-pr` and `tidy-up` onto `ship merge` and `ship tidy`; `show-promotion` onto `ship promotion`.

## Outside text is plain (2.0.0-alpha.28)

`review plain` (text on stdin) is the one check for everything written outside the kit: the pull request title and body, the release body, a review and a reply. It refuses kit words from the words table (the hyphenated command words and skill names, and `spec`, `SoT`, `handover`, `slice`), task handles such as `T3`, ids such as `task_...`, and the kit paths, built from `names`. Plain English compounds such as catch-up and go-ahead, and single-word skill names that are ordinary words (build, design, review), stay allowed.

## ship release (decision K)

From 2.0.0-alpha.30 the pair comes from the folded promotion lines in the log: the `promotion.lined` events `env map` (`/crav1-2-add-to-sot map-cicd`) writes from the pipeline YAML, for the repo (`repo` from the client repo record; none for the kit's own repo). The 1.x promotion file is no longer read. Plain branches only: a pattern such as `release/*`, a tag line and an unresolved value are not release pairs. The source is the branch of the environment just below the last one, the target the branch of the last one: with `develop` for dev and test and `main` for prod, `develop` is released into `main`. Environments rank by name through the guard's whole-word tokens (dev, test, stage, uat or qa, pre-prod, then prod, production, prd or live) when every name says a step, else by the stage order. With no promotion lines and the words not naming both branches, it says to map the pipelines first and the ending names `map-cicd`; with lines but no single pair it asks one plain question, "Which branch is released into which? Say `ship release <source> into <target>`."; both write nothing. Named branches are used as given; when they differ from the promotion lines, the preview says so.

The preview shows the commits the target lacks, the pull requests the log records as merged into the source since the target last moved (matched to the merge commits `git log <target>..<source> --merges` shows), the title `Release <source> into <target>`, and the body: one line per merged pull request (`#<n> <branch>`), then what changes by plain label (no task handles since 2.0.0-alpha.28), then a "nothing recorded" line for each merge the log does not know. It makes no host call. With `yes` it refuses a branch that does not exist, the same branch twice, a source with nothing the target lacks, and a source with no branch record and no recorded merge; it finds an open pull request from the source (one rule), refuses one that goes into another base, and updates it or opens one: never a duplicate. The body goes to the host as `ship pr` sends it. `pr.opened` carries the new optional field `release: true`, once per pull request; a re-run that updates appends nothing.

## After a merge: the pipeline runs (2.0.0-alpha.30)

After `ship merge ... yes` merges, and after it records a merge made on the host, the engine reads the runs on the base branch for the pipelines the promotion lines map to it, through the `ci-status branch` read (`gh run list` or `az pipelines runs list`), read-only. A run matches a pipeline by the workflow's `name:` or its path on GitHub, the file's stem, and for the default `azure-pipelines.yml` the repo name. The ending gets one line per mapped pipeline (pass, fail, pending, cancelled, or no run seen yet, with its link). When a run failed or was cancelled, the ending names `/crav1-2-build fix-bug <spec> "<what fails>" seen-in-ci` instead of `tidy-up`. With no pipeline mapped to the base, nothing is read and nothing is said. Nothing about the runs is written to the host, so no outside text is made.

## ship promotion <branch> (show-promotion, 2.0.0-alpha.30)

Read-only (C130). For each resolved promotion line of the repo, ranked as the release pair is, it says whether that environment's branch has the branch's head commit (`git merge-base --is-ancestor`), whether the environment is production (from the `env.marked` events; `yes (by name)` or `not marked` without one), and the latest run of its pipeline on that branch (one `ci-status branch` read per branch). Pattern and tag lines say which branches deploy; unresolved lines are listed as written. With no lines it names `map-cicd`; when the commits are in the release source but not the target, the ending names `release-pr`. It takes no `yes`.

## What is refused, and why

- **A base branch.** Implementation code is never committed or pushed on the default branch, `main`, `master`, `develop` or `release/*`, and no pull request comes from one. The answer is `ship branch <slug>`.
- **A detached head.** There is no branch to commit or push.
- **A path outside the repo, a folder, a glob, a file with no change.** Only named files are staged; never `add -A`.
- **A commit on a base branch** (`main`, `master`, `develop`, the default branch, `release/*`), named in the refusal, and **a task commit on `spec/<slug>`**.
- **Catch-up, or a push that needs one, with uncommitted changes.** A merge goes into a clean tree; only the kit's own logs may hold uncommitted lines.
- **A conflict outside the event logs and the generated views.** The push stops with the files listed and the merge left for the user; nothing is ever forced.
- **Outside text that is not plain** (see above).
- **Another person's open pull request.** It is never rewritten.
- **A pull request into a base the remote does not have, or before the branch is pushed as it is here.**
- **A merge while any check is pending, failing or cancelled**, listing them; **a host whose checks cannot be read** (never assumed green); a draft pull request (one merged or closed on the host is recorded instead); a changes-needed review without `merge-anyway`; two or more open pull requests and no `pr <n>` (it asks); **a head commit that moved** since the checks were read. A merge the host refuses (branch protection, a review, a policy) appends nothing and is not retried.
- **Tidy without a merge the log shows.** Tidy never deletes a branch git does not confirm is in the base branch.
- **A host that cannot be reached, or a CLI that is not signed in.** The word says so in plain words and writes nothing.

git runs only as argument lists, never through a shell, each with a timeout. There is no `--force`, no `--no-verify`, no amend, no rebase and no squash anywhere. The host is reached only through `crav1_2/host_write.py` (next to the read path in `crav1_2/host_read.py`), with its own short list of allowed commands; `--squash`, `--rebase`, `--admin`, `--auto` and policy bypass never run. Azure DevOps is told `--squash false` on completion so it never squashes.

## Two setups

- **The kit inside the source repo.** The ship words work in that repo. After a commit, the engine commits the one `commit.created` line in a record commit that holds only the events log, as `design commit` does. After a merge, `ship tidy` carries the log's newest lines (the pull request and the merge) to the base branch through the log's union merge; they go in with the next commit of the kit's files.
- **The kit in its own repo beside the code.** Add `repo <name>` (a name from `.crav1-2/repos.json`, see `repos list`) to every ship word. git and the host work in that repo; the specs and the log stay where the kit lives, and `branch.created` and `pr.opened` carry the repo name. `ship catch-up <slug>` without `repo` keeps the kit's own repo caught up. Pushing the kit's spec files stays the owner's choice: no ship word pushes them.

`repo <path>` as the last words still names the project folder, as for every word. Said once, `repo <x>` is a repo name when `.crav1-2/repos.json` here lists it; said twice, the last one is the project path.

## Not in this release

The ready check still reads merges from the log only (`pr.merged`); it does no live host lookup (decision 15; that opt-in lookup comes later). Refreshing the system notes after a merge comes later too.
