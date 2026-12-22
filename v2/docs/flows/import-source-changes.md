# Import source changes (2.0.0-alpha.15)

`/crav1-2-add-to-sot import-changes` (its own skill until 2.0.0-alpha.27) brings in work committed by hand, outside the kit, so it can be discussed, viewed and worked on together. You start it; a timer or flow can call its scripts later. It sits between `/crav1-add-to-spec` (one named change) and the 1.x sweep of changes and pull requests since last time.

- **What is imported:** committed changes in the source, meaning the commits the event log does not name as kit work, with the files they changed.
- **How it is stored:** each imported change becomes one entry in the SoT, a note under `sot/<date>-manual-<commit>/`, with the commit, author, date, branch and files changed. The source files are not copied; the entry points at them in the repo by commit (`read_commit` on the note).

The scripts do the work and ask nothing. The skill asks the questions: confirming guesses, the disagreement choices, and the final yes. One preview, one yes. It never edits a spec and never commits.

## Words

| Word | What it does |
| --- | --- |
| `source scan` | Read-only JSON: every commit past the position, sorted into manual changes (with their files in scope and the files left out, and where each belongs), kit commits, merge commits, commits with no source change, and rewritten copies. Plus the questions and the skill's `load` list. |
| `source apply` | Reads an optional JSON object (`branches`, `links`, `disagreements`, `summaries`, `skip`) and prints the plan. Writes nothing. |
| `source apply yes` | Refuses while a guess has no answer. Writes one SoT note per manual change through the add-to-sot write path, then `change.imported`, `change.linked`, `question.opened` (and `question.answered` for an answered disagreement) and `scan.done`, then the views. When a disagreement is answered `spec`, its ending names `/crav1-2-build fix-item <slug>` for the code (2.0.0-alpha.29). |
| `source start` / `source start yes` | Shows, then records, the starting position when the starter did not. Imports nothing. |
| `source include <path>` / `... yes` | Checks that something at the path is committed, then adds it to the include list (`source.included`). |
| `source signal` / `source signal yes` | Says, then records with `repo.changed`, that commits the log does not name exist. Imports nothing; the same signal is not written twice. |
| `source commit-created [<commit>] [tasks <ref>...]` | Records a commit the kit made (`commit.created`), default `HEAD` on the current branch. |

## Scope

Every committed file in the source tree: code, build, test and CI/CD files, config and dependency files, documents inside the source tree such as READMEs, and binaries that are part of the product, such as icons and images. A generated file committed in the source tree is included.

Left out: files an ignore rule matches (a file added by force), untracked files, anything not in a commit, and the kit's own folders and files: `.crav1-2/`, `.crav1/`, `sot/`, `docs/specs/`, `docs/system/`, `docs/notes/`, `docs/sources/`, and kit skill files under `.claude/`, `.cursor/`, `.codex/` and `.agents/`. A binary is listed among the changed files like any other file: no warning, and no copy into `sot/`.

The include list adds a committed file or folder the scan left out, such as a tool folder added by force under an ignored `build/`. Each addition is one `source.included` event; later scans use every path in the log. A kit folder cannot be added, and a named path still adds committed files only.

## Manual or kit work

A commit is kit work only when a `commit.created` event names it. Every other commit is manual, including kit work the kit does not know about and commits made by hand on a kit branch. Kit work with no spec is manual too.

A commit cannot hold its own hash, so `commit.created` is written after the commit. The engine's own commit words (`design commit`, `import-1x yes`) write it right away and commit that one log line in a record commit (`crav1-2: record kit commit <hash>`). The record commit holds only the events log, a kit file, so it is never a source change. `source commit-created` records any other kit commit; that line goes in with the next commit.

A merge commit is listed, not imported: the commits it brings in are scanned one by one. A commit whose files are all kit or ignored files has no source change and is listed as such.

## Position and branches

One position per repo: the visible branch tips in `covered` of every `scan.done`, each covering its ancestors. The scan reads all visible branches, local heads and fetched remote refs (and a detached HEAD), and lists each commit once by hash. Your own commits that are not pushed yet are included, and so are anyone's pushed commits once fetched.

The starter does the first scan: its first yes in a git repo also writes `scan.done` with the tips, `imported` 0, so it is clear where new changes begin. A repo that started before 2.0.0-alpha.15 runs `source start yes` once.

When history was rewritten (a rebase or a force-push) and a recorded commit is no longer reachable, the scan compares by content (`git patch-id --stable`) with the recorded `content` of kit and imported commits and with the old commits still in the clone. A match is the same work: it is not imported again. A copy with nothing to match comes up as a new change; `skip` covers it without importing.

A commit's branch is the first that reaches it: a feature, fix or bug branch first, then another work branch, then a base branch (`main`, `master`, `develop`, `dev`, `trunk`, `release/*`), local before remote. A commit only a base branch reaches takes the branch its merge commit names (`Merge branch 'feature/x'`, `Merge pull request #12 from owner/feature/x`).

## Where a change belongs

| Case | What the scan does |
| --- | --- |
| A branch the log created (`branch.created`) | Its slice's spec is the main spec. |
| `feature/`, `feat/`, `fix/`, `bug/`, `bugfix/`, `hotfix/` | The longest spec slug the rest of the name starts with is the main spec. |
| Another branch with a recorded link (`change.linked` with the branch) | The recorded spec. |
| Another branch with none | A guess from the files and folders touched (the paths each spec, plan and task names) and the SoT (specs earlier imported changes to the same files were linked to). The skill asks with the best guess; on a work branch the answer is recorded for the branch. |
| A change that touches several specs | Linked to each one; disagreements are checked per spec. On a feature branch the branch decides the main spec and the others are extra links. |
| A spec planned with tasks | Linked to each task that names a touched file or folder, and to the spec. |
| A spec with no plan yet | Linked to the spec, with a note that there is no plan and the command that makes one. No plan is created. |
| No spec yet | The entry is written with no link. The plan names the branch, a spec name it suggests, and the SoT decisions and notes that probably govern it; the skill suggests creating a feature or spec from them, with links. |

## Comparing with specs

The skill reads each change and each linked spec and gives the disagreements. Each opens a `question.opened` that names the change's SoT entry and recommends that the implementation takes precedence. The choice and the warning are always shown: if the implementation wins, the spec is out of date until you change it; if the spec wins, the code must change. An answered choice also writes `question.answered`. The scan never edits a spec.

## Events

Field names, as built:

```text
{"type":"commit.created","commit":"4f2a9c1b7d3e","branch":"feature/login","tasks":["login/T3"],"content":"<patch id>"}
{"type":"repo.changed","repo":"app","branches":["feature/login"],"head":"7c0e2b8a1f00","unnamed":2}
{"type":"scan.done","repo":"app","covered":["<full hash>","<full hash>"],"imported":2}
{"type":"change.imported","commit":"7c0e2b8a1f00","note":"2026-12-11-manual-7c0e2b8a1f00","branch":"feature/login","content":"<patch id>"}
{"type":"change.linked","commit":"7c0e2b8a1f00","to":"spec:login","note":"2026-12-11-manual-7c0e2b8a1f00","role":"main"}
{"type":"change.linked","branch":"wip/payments","to":"spec:billing"}
{"type":"source.included","path":"build/tools"}
```

Shapes and rules: [events.md](events.md).

## Not in this build

Pull requests for manual development, text added outside the source tree, hooks, a shared check command, editor extensions and timers, and the separate skill for pull request comments and bugs that need a fix.
