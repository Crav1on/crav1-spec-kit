# crav1-tasks-ready-to-build: waits that already merged (1.220.0)

Read only when the reply has a `Met:` line, which means the JSON `stale_waits` list is not empty.

A wait is only the task line's `(after: …)` mark or the phrase `after PR <n> merges`. A pull request or branch named anywhere else in a task's text is never a wait. When that pull request is recorded as merged (`(PR <n>, merged)` in `tasks.md` or `spec.md`, or the host says so), or the branch is already in the base (`git merge-base --is-ancestor`, with `--base <Merges into>`), the wait is met: since 1.221.0 `--code-repo` is optional, and the check finds the repo itself from the task's repo marks, the spec's Match line, a `Repo:` line, or the current repo. Ask for the repo only for an entry in `wait_repo_unknown`. Then the wait is met: the task is not held, and the reply says so on the `Met:` line.

The stale line stays in `tasks.md` until you say yes. For each entry, ask its `card` as it is: two options, the recommended one first, and the first names where it writes (`tasks.md` in the specs repo, only you until you push). Background, one sentence before the card: `T2 still says (after: PR 73), and PR 73 is merged.`

On yes, run `<interpreter> -X utf8 <skill crav1-tighten-and-plan-ready-to-build>/scripts/walk_progress.py clear-wait --root <spec folder> --task T2 --pr 73 --yes --vendor copilot` (a branch wait: `--branch <name>` instead of `--pr`), as `crav1-docs/reference/running-scripts.md` says. It drops only that wait from that task line and prints the line before and after. Show them. Without `--yes` it writes nothing. On **Not now**, write nothing; the next ready check still treats the wait as met.
