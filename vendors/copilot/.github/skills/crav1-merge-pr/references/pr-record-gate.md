# crav1-merge-pr: PR record gate (1.97.0)

Read only when the pointer in `SKILL.md` sends you here.

## Find the record

Fetch the specs repo first (`git -C <specs repo> fetch --quiet`, read-only; 1.198.0), and when its branch is behind origin read the note as `git show origin/<branch>:<note path>`, so a record written from another machine is seen. Offline: read the local copy and say so once. Look for the pull request's PR note in the specs repo (found as **After it merged** says: this checkout with `docs/specs/`, else the workspace folder with `docs/specs/`, else a sibling `../*/docs/system/repos.md` with a row for this repo). Search the month `docs/notes/YYYY-MM/index.md` files, then the notes themselves, for `source: PR <n>` with this repo. Read its `## PR record` section, as `crav1-add-to-spec` `references/pr-record.md` says (skill `crav1-add-to-spec`, `references/pr-record.md`). Read-only.

## The Ready line

- **No PR note, no record, or no `Ready:` line:** go on. Say once: `No merge-readiness line for PR <n>; /crav1-pr-status writes one.`
- **`Ready: yes`:** go on. Show the line.
- **`Ready: no | <why> | …`:** stop before **Show, then merge**. Show the line, then each reason on its own line, then: `The PR record says this pull request is not ready. Run /crav1-pr-status to refresh it, or add the word anyway to merge regardless.` Do not merge.
- **`Ready: merged`:** the record says it is merged already; the host read in **Read it first** decides. When the host says open, say the record is wrong and go on as for `no`.
- **Stale** (a push or a comment on the host is newer than the line's date, from **Read it first**): add `(stale since <date>)` to the line. A stale `no` still stops; a stale `yes` goes on with the note.

## Approval gate (1.219.0)

After the Ready line, for each spec this pull request carries, run `<interpreter> -X utf8 <skill crav1-record-approval>/scripts/gate_skip.py check --root docs/specs/<slug> --gate merge --task T<n> --pr <n> --reviewers <a,b | -> --code-repo <checkout> --from <target> --to <source>` with the pull request's tasks, its reviewers (`-` when it has none) and `--approved-by <name>` for each host approval. `result: none` says nothing. Any other result: read `crav1-docs/reference/gate-skip.md` and follow it. It covers the reviewer rule, including a spec Constraint that names an approver: an empty reviewer list is not a pass, and the `empty_reviewers` line is said as it is. **Wait for the approval** stops before **Show, then merge**; implied or a skip with a typed reason goes on. `anyway` does not answer this card.

`anyway` in this turn skips only this gate: the line is shown with `Merging anyway, as asked.` and the run goes on. It never skips a required check, branch policy or review in **What must pass**. Headless or bot runs follow the same rule: without `anyway`, `Ready: no` stops.

## After the merge

Where **After it merged** writes the PR note, write the record instead of a `State on <date>` header line: `- State: merged | <date>` and `- Ready: merged | <merge short sha> | <date> by merge-pr`, with the gate notes after the short sha when `gate_skip.py merge-line --root docs/specs/<slug> --task T<n> --pr <n>` prints any (`<merge short sha>; Approval implied: test-only change (T69)`, 1.219.0), each replacing the existing line in place, or added in sorted place, as `references/pr-record.md` says. Add the `## PR record` section when the note has none. Points are left as they are.
