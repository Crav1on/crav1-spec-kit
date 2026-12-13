# Write at the source (1.219.0)

The kit writes to the spec where the work happens, not later in a sweep. After a work commit (`/crav1-finalize-commit`) and after a merge (`/crav1-merge-pr`) it offers the spec lines that work earned on one card. `/crav1-merge-pr` and `/crav1-pr-status` also offer any new review thread as a Point in the PR record, and `/crav1-pr-status` offers the points marked `to spec`. Read this page only from those steps, never up front. The script is `scripts/spec_lines.py` in skill `crav1-add-to-spec`; run it as [running-scripts.md](running-scripts.md) says.

The kit writes every line itself after a yes. Never ask the user to edit a spec file.

## Spec lines after a commit or a merge

1. Collect. The script finds the candidates from what the work touched; it writes nothing.

```text
<interpreter> -X utf8 <skill crav1-add-to-spec>/scripts/spec_lines.py collect --root docs/specs/<slug> --repo <repo> --branch <branch> --sha <commit> --date <YYYY-MM-DD> --code-repo <code checkout> --from <base or previous commit> --to <commit>
```

After a commit, `--branch` is the work branch and `--sha` the new commit, with `--from` the commit before it. After a merge, `--branch` is the target and `--sha` the merge commit, with `--from` the merge's first parent. Pass `--protect <Merges into>` so a base branch is never added to Match. `--path <file>` (repeatable) replaces the git read when the paths are already known.

It prints `count` and the candidate `lines`: an **In the code** line per folder or new file the work touched that the spec does not name yet, the **Synced at** stamp for this branch and commit, the **Match** `Branch:` line for a work branch that is not listed, and one **Trace** line when the spec has `## Trace`.

2. `count` is 0: ask nothing and say nothing. Go on with the run.

3. Word the lines. Replace each `<...>` part with a few plain words from the diff and the commit message: what the code does now, and what the work added. Nothing else changes; the script owns which lines there are and where they go.

4. Print the lines and the card:

```text
<interpreter> -X utf8 <skill crav1-add-to-spec>/scripts/spec_lines.py card --root docs/specs/<slug> --line "<where>=<line>" --line "<where>=<line>"
```

Print its `text` as is: the lines under their headings, then **Add these N lines to the spec?** with **Yes, write them (Recommended)**, **Change something** and **Not now**. It refuses a line whose `<...>` part is not worded yet. On **Change something**, apply the typed change and print the card again.

5. On yes, the same lines with `write ... --yes`. Say its `line`. On **Not now**, write nothing; the sweep can still add them later.

The written spec is committed later with `/crav1-finalize-commit`, as usual. After a commit, the ending's `Uncommitted:` line names the spec. Only Match, In the code, Trace and Synced at lines change, so no walk step reopens.

The card counts as this run's one question only when it is asked. In a headless or bot run, print the lines as `Spec lines (not asked):` and write nothing.

## New review threads as Points

`/crav1-merge-pr` after the merge, and `/crav1-pr-status` in its closing prompt. Save the threads it read as a JSON list (`id`, `anchor`, `author`, `text`, and `host_status` when known; leave out system and bot threads), then:

```text
<interpreter> -X utf8 <skill crav1-add-to-spec>/scripts/spec_lines.py points-new --note <PR note> --threads <threads.json> --date <YYYY-MM-DD> --by <merge-pr | pr-status>
```

`count` 0: ask nothing. Otherwise print its `text`: the new `open` Points, then **Add these N review threads to the PR record?** with **Yes, write them (Recommended)** and **Not now**. On yes, run it again with `--yes` and say its `line`. A thread that already has a Point (its `thread <id>` tag) is never added twice.

## Points marked to spec

`/crav1-pr-status`, in its closing prompt, when the record has `to spec` Points not in a spec yet:

```text
<interpreter> -X utf8 <skill crav1-add-to-spec>/scripts/spec_lines.py points-spec --note <PR note> --root docs/specs/<slug> --slug <slug> --date <YYYY-MM-DD> --where <n>=<spec heading>
```

Name the heading each Point belongs under with `--where <point number>=<heading>`; `needs_where` lists the ones still missing. Print its `text`: the lines, then **Add these N points to the spec?** with **Yes, write them (Recommended)**, **Change something** and **Not now**. On yes, run it again with `--yes`: it writes each point as a `**New:**` quote with its source and sets `in spec <slug> <date>` on each Point. `to decision` Points are not on this card; they still go through `/crav1-add-to-spec pr<n> candidates`.
