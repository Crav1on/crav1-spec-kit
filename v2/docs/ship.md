# Ship: from edited files to a merged pull request (2.0.0-alpha.22; release, 2.0.0-alpha.24)

`/crav1-2-ship` takes a change from "files edited" to "merged pull request". The engine does the exact work: git, the host, the log. The model drafts only the words: the commit message, the pull request title and body, task labels. The skill never runs `git`, `gh` or `az` itself and never edits a file the engine writes.

## Preview, then yes

Every word below, given without `yes`, prints a short plain preview of exactly what it would do and writes nothing: no file, no commit, no push, no host write, no event. The same words with `yes` at the end do it. The owner's one closing yes per write (commit, push, pull request, merge) is the approval, so no `approval.*` event is written. A refusal starts with `Refused:` and says what to do next. Every result ends with the engine's `Run next:` naming the next step. The result is short JSON; `plain` prints text.

## The words

| Word | What it does | Appends |
| --- | --- | --- |
| `task-add <slug> "<label>" [after <task>...]` | Adds one task to the slice and rebuilds its `tasks.md` from the log. `after` names tasks of the same slice by handle (`T1`) or id. | `slice.created` (new slice only), `task.created` |
| `ship branch <slug> [spec]` | Makes `feat/<slug>` (or `spec/<slug>`, specify only) from the base branch and switches to it. | `slice.created` (new slice only), `branch.created` |
| `ship commit <slug> files <path>... message "<text>" [item <id>] [tasks <task>...]` | Stages only the named files and commits them with the repo's own identity. Strips tool attribution lines (a tool's `Co-authored-by`, "Generated with"); a real person's lines stay. `item` adds the work item mention as the last line: `AB#<id>` on GitHub, `#<id>` on Azure DevOps. | `commit.created`, through the same record function as `source commit-created`, so the source-change import skips the commit |
| `ship push <slug>` | A plain push of the current branch; sets the upstream on the first push. | nothing |
| `ship catch-up <slug>` | Fetches, then merges the remote's copy of the branch and the base branch in. Never rebases, never squashes. Stops on a conflict and lists the files. | nothing |
| `ship pr <slug> title "<text>" body-file <path> [draft]` | Finds the pull request by branch on the repo's host; opens it when there is none, updates its title and body when there is one. A re-run never opens a second one. | `branch.created` (when the branch has no record), `pr.opened` (once per pull request) |
| `ship merge <slug>` | Reads the checks through the `ci-status` read; merges the slice's open pull request with a merge commit, the checked head commit pinned. The host deletes the source branch. | `pr.merged` (`seen: host`), `branch.deleted` when the host deleted the branch |
| `ship tidy <slug>` | Switches to the base branch, fast-forwards it from the remote, and deletes the merged local branch. | nothing |
| `ship release [<source>] [into <target>] [draft]` (2.0.0-alpha.24) | Opens the release pull request from one long-lived branch into the next, or updates the open one. No slug. | `branch.created` (the source, when it has no record), `pr.opened` with `release: true` |

The skill's first words map onto these: `commit` (with `push` and `catch-up`), `pr` and `release`, `merge` (with `tidy`), and `tasks`.

## ship release (decision K)

The pair comes from the repo's promotion lines, the 1.x file `docs/environments/promotion.md`, read only (2.0 writes no promotion lines yet): lines for the repo (its name, or `*`), plain branches only (a pattern such as `release/*` and a tag line are not release pairs). The source is the branch of the environment just below the last one, the target the branch of the last one: with `develop` for dev and test and `main` for prod, `develop` is released into `main`. When the file is missing or gives no single pair and the words do not name both branches, the engine asks one plain question, "Which branch is released into which? Say `ship release <source> into <target>`.", and writes nothing. Named branches are used as given; when they differ from the promotion lines, the preview says so.

The preview shows the commits the target lacks, the pull requests the log records as merged into the source since the target last moved (matched to the merge commits `git log <target>..<source> --merges` shows), the title `Release <source> into <target>`, and the body: one line per merged pull request (`#<n> <branch>: <task handles>`), then the tasks, then a "nothing recorded" line for each merge the log does not know. It makes no host call. With `yes` it refuses a branch that does not exist, the same branch twice, a source with nothing the target lacks, and a source with no branch record and no recorded merge; it finds an open pull request from the source (one rule), refuses one that goes into another base, and updates it or opens one: never a duplicate. The body goes to the host as `ship pr` sends it. `pr.opened` carries the new optional field `release: true`, once per pull request; a re-run that updates appends nothing.

## What is refused, and why

- **A base branch.** Implementation code is never committed or pushed on the default branch, `main`, `master`, `develop` or `release/*`, and no pull request comes from one. The answer is `ship branch <slug>`.
- **A detached head.** There is no branch to commit or push.
- **A path outside the repo, a folder, a glob, a file with no change.** Only named files are staged; never `add -A`.
- **A push when the remote branch has commits this one lacks.** The next step is `ship catch-up`; nothing is ever forced.
- **Catch-up with uncommitted changes.** A merge goes into a clean tree.
- **A pull request into a base the remote does not have, or before the branch is pushed as it is here.**
- **A merge while any check is pending, failing or cancelled**, listing them; **a host whose checks cannot be read** (never assumed green); a draft, closed or merged pull request; **a head commit that moved** since the checks were read. A merge the host refuses (branch protection, a review, a policy) appends nothing and is not retried.
- **Tidy without a merge the log shows.** Tidy never deletes a branch git does not confirm is in the base branch.
- **A host that cannot be reached, or a CLI that is not signed in.** The word says so in plain words and writes nothing.

git runs only as argument lists, never through a shell, each with a timeout. There is no `--force`, no `--no-verify`, no amend, no rebase and no squash anywhere. The host is reached only through `crav1_2/host_write.py` (next to the read path in `crav1_2/host_read.py`), with its own short list of allowed commands; `--squash`, `--rebase`, `--admin`, `--auto` and policy bypass never run. Azure DevOps is told `--squash false` on completion so it never squashes.

## Two setups

- **The kit inside the source repo.** The ship words work in that repo. After a commit, the engine commits the one `commit.created` line in a record commit that holds only the events log, as `design commit` does. After a merge, `ship tidy` carries the log's newest lines (the pull request and the merge) to the base branch through the log's union merge; they go in with the next commit of the kit's files.
- **The kit in its own repo beside the code.** Add `repo <name>` (a name from `.crav1-2/repos.json`, see `repos list`) to every ship word. git and the host work in that repo; the specs and the log stay where the kit lives, and `branch.created` and `pr.opened` carry the repo name. `ship catch-up <slug>` without `repo` keeps the kit's own repo caught up. Pushing the kit's spec files stays the owner's choice: no ship word pushes them.

`repo <path>` as the last words still names the project folder, as for every word. Said once, `repo <x>` is a repo name when `.crav1-2/repos.json` here lists it; said twice, the last one is the project path.

## Not in this release

The ready check still reads merges from the log only (`pr.merged`); it does no live host lookup (decision 15; that opt-in lookup comes later). Refreshing the system notes after a merge comes later too.
