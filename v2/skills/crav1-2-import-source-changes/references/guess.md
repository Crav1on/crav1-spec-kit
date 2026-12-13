# Guess

A branch named `feature/`, `feat/`, `fix/`, `bug/`, `bugfix/` or `hotfix/` names its spec, and a branch the kit created is known from the log. Any other branch has no spec by its name. The engine looks for a link recorded for the branch. With none, it guesses from the files and folders touched and from the SoT, and the plan lists one question per guess, with the best guess.

Ask each question in the yes card, best guess first:

- `<the guess> (Recommended)`: the work belongs to that spec
- another spec: the user types its slug
- `none`: no spec yet; `no-spec.md` then applies

Give the answer where the question says:

- On a work branch, in `branches`, keyed by the branch: `{"branches": {"wip/payments": "spec:billing"}}`. The answer is recorded as `change.linked` with the branch, so later scans of that branch use it and do not ask again. `none` is recorded too.
- On a base branch (`main`, `develop`, `release/*`) or a detached HEAD, each commit is asked on its own, in `links`, keyed by the commit: `{"links": {"7c0e2b8a1f00": ["spec:billing"]}}`. The first target is the main link; `[]` means no spec yet.

Links the files show for other specs stay as extra links. To change any change's links, give `links` for that commit; it replaces the engine's list.
