# crav1-verify-build-against-spec: scoped verify

Read when a previous `verify.md` exists, before re-verifying. Pick the interpreter as `crav1-docs/reference/running-scripts.md` says.

## Re-verify only what moved (1.172.0)

With a previous `verify.md`, run `scripts/verify_rows.py scope --file docs/specs/<slug>/verify.md --repo <code repo>` first. Verify again only the `rerun` rows: a row whose branch or tip moved, a row with no recorded tip, or every row when spec.md, plan.md or tasks.md changed (a ticked checkbox does not count). Keep the `kept` rows as they are, and print its `kept_line` in the reply. Its `references` is the same list as `refs` (1.222.0): read only what it names. Do not rerun live checks for a kept row.

Since 1.221.0 the stamp ignores ticks, the kit's progress notes on a task line (`(PR n)`, `(done)`, `(live yes: …)`, `merged`) and the spec's `Synced at:` line, so those alone never rerun every row. When `stamp_moved` is true, `kept_line` names the line that moved it (`moved_by`), and the script's `card` asks before the full rerun: **Verify all N rows again (Recommended)**, or the scoped rerun of only the `scoped_rerun` rows. On the scoped answer, verify only those rows and leave out `--all-rows`, so the stamp stays and the next verify asks again.

Write each row with `scripts/verify_rows.py set --file <verify.md> --task T# --status "<status>" --evidence "<evidence>" --branch <branch> --tip <sha> --yes`. It recounts the TL;DR and records the tip under `## Row tips`. Do not edit rows one line at a time. Adding or rewriting one row does not move the whole-file `Spec stamp:` (1.182.0), so rows that were not verified again still rerun after a spec change. When `scope` said every row reruns, add `--all-rows` to the last row's `set`; that moves the stamp.

Several rows at once (1.218.0): write them in one write with `scripts/verify_rows.py rerun --file <verify.md> --plan <rows.json> --yes` (a JSON list of `{task, status, evidence, branch, tip}`; a header row is skipped; `--all-rows` for a full verify). For the `kept` rows, `scripts/verify_rows.py rerun-unchanged --file <verify.md> --repo <code repo> --yes` bumps only their recorded tips, and the `Date:` line only when no row is left to verify again. A row whose inputs changed is never re-dated without a real check.
