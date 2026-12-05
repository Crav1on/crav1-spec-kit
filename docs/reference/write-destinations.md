# Write destinations

Every line, card and ending that writes or posts says three things: what changes, where it lands, and who sees it (1.220.0). One wording for every skill, so a reader never has to guess whether something stayed in chat, stayed on this machine, or reached the team.

A skill reads this page only when it is about to write, commit, push, or post. The wording helper is `scripts/destinations.py` in `crav1-finalize-commit`; the run ending's `Written:` line comes from it.

## The phrases

| Kind | Say | Who sees it |
|---|---|---|
| Chat only | `Shown here only, nothing is written.` | only you |
| A file in the specs repo | ``Writes to `docs/specs/orders-api/plan.md` (specs repo, only you until you push).`` | only you |
| A file in a code repo | ``Writes to `src/orders/retry.ts` (code repo contoso-orders, only you until you push).`` | only you |
| A local commit | `Committed locally on feature/some-feature (not pushed, only you).` | only you |
| A push | `Pushed feature/some-feature to origin (the team sees it).` | the team |
| A pull request | `Opens pull request "Add order notes" on contoso-orders (the team sees it).` | the team |
| A pull request comment | `Posts a comment on pull request 71 (the team sees it).` | the team |
| A pull request description | `Updates the description of pull request 71 (the team sees it).` | the team |
| A thread status | `Sets thread 98 on pull request 71 to fixed (the team sees it).` | the team |
| A work item | `Writes to Azure Boards work item 4521 (the team sees it).` | the team |
| Local git config | `Sets core.hooksPath in this repo's local git config (only you).` | only you |

`Committed locally` and `pushed to origin` are never the same line. A commit that is not pushed says `not pushed`.

## Cards

A write or post card names the destination on the option itself, for example **Yes, write to tasks.md (Recommended)**, not just **Yes**. Every confirm card has at least two options, for example **Yes, write to tasks.md** and **Change something** or **Not now** (`crav1-docs/reference/question-cards.md`). A card is never skipped because it would have one option.

## External posts

A post to a host (a pull request comment, a reply in a thread, a pull request description, a work item) shows the exact text in a fenced block first, then the card. Only a yes given after the latest text was shown posts it. `/crav1-open-pr` did this first; every command that posts does the same, and so does `/crav1-build-walk` when it opens a pull request inside a run.

## The end of a run

The ending lists every place the run wrote, one `Written:` line, for example:

`Written: docs/specs/orders-api/tasks.md (specs repo, only you until you push); a comment on pull request 71 (the team sees it).`

A run that wrote nothing says `Written: nothing; shown here only.` Build the line with:

`<interpreter> -X utf8 <skill crav1-finalize-commit>/scripts/destinations.py written --entry file:docs/specs/orders-api/tasks.md --entry comment:71`

Each `--entry` is `<kind>:<target>`; the kinds are `chat`, `file`, `code-file`, `commit`, `push`, `pr`, `comment`, `description`, `thread`, `work-item`, `git-config`. `line --kind <kind> --target <target>` prints one phrase from the table.

**Per repo (1.224.0).** The build walk's ending (`branch_run.py ending`) reads `Written:` and `Uncommitted:` from git when it runs and groups them per repo, one short group each, the repo named first, even when the run wrote in one repo only:

```text
Written:
- contoso-specs: `docs/specs/orders-api/plan.md`, `docs/specs/orders-api/spec.md` on origin/feature/some-feature (pushed, the team sees it).
- contoso-app: `docs/notes/2026-12/retry.md` in a local commit on feature/some-feature (not pushed, only you).

Uncommitted:
- contoso-specs: `docs/specs/orders-api/verify.md` (not committed, only you).
```

Places git cannot see (`--written comment:71`) follow as one `- Elsewhere:` group.

`scripts/kit-lint.py` fails a `Card:` block whose question or first option label writes or posts and whose first option does not name where it lands, and a confirm card with one option.
