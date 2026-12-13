# Build walk: the next JSON

Read this only when you pass state to `build_walk.py next --json <file> --vendor copilot` instead of `--root` and `--branch`. The usual path builds it from the files ([state.md](state.md)).

First step: write one object to `<file>` with the fields below, then run `build_walk.py next --json <file> --vendor copilot`.

`<file>` is one object. `tasks` is a list. Each item is a string `"T3"` or `"T3 Apply the CI build policy"`, or an object `{"id": "T3", "title": "Apply the CI build policy"}`. `id` may be `T3` or `3`. Both are `T3`. A string that is not a T#, or an object with no `id`, is an error: `{"ok": false, "code": "tasks", "line": "..."}`. The command exits non-zero and prints no traceback.

| Field | Meaning |
| --- | --- |
| `phase` | The step the walk is on: `build`, `verify`, `commit`, `open-pr`, `merge-base`, `merge-pr`, `tick`, `next-task`, `comment`, `wait-merge`, `approval`, `live-dry`, `live-yes`, `permission-refused`, `confirm-owner`. Omitted: the script derives it |
| `owner` | `self` or `other` |
| `branch` | The work branch, for example `feat/orders-api-record` |
| `tasks` | The tasks on this branch. Strings or `{id, title}` objects: `"T3"` or `{"id": "T3", "title": "Apply the CI build policy"}`. `T3` and `3` are the same id |
| `base` | The branch this one merges back into. Default `develop` |
| `pr` | The pull request number, when one is open |
| `slug` | The slice, for example `orders-api`. On the command when the repo has more than one slice |
| `root` | The spec folder. When set, readiness `can_start` is grouped by build-map branch |
| `spec_count` | How many slices are under `docs/specs`. `1` omits the slug |
| `ready_branches` | Optional list of `{branch, tasks}` that can start now. Used when `root` is omitted |
| `branches` | Grouping mode only. One object per ready branch, same shape as `ready_branches` |
| `mode` | `walk` or `grouping` |
| `waiting` | Optional Waiting line |
| `catch_up` | Optional. The ready check's `catch_up` text, or `{"slug", "behind", "orphans", "ahead"}`; it leads Run next as the `**Catch up first**` block (1.167.0) |
| `uncommitted` | Optional Uncommitted line |
| `next_branch` | The next branch when `phase` is `next-task` and no ready list is present |
| `next_tasks` | Tasks on `next_branch` |
