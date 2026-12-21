# Capture one pull request

Use this path for `from-pr <pr>`. `<pr>` is the pull request's number or its URL, on GitHub or on Azure DevOps. With only a number, the engine reads the host from the project's git remote.

Run `add-to-sot from-pr <pr>`. Add `dry-run` to preview. Stdin is optional: one JSON object with `title`, `slug`, `added_by` or `at` when the user names them. Do not build passages yourself. The engine reads the pull request and builds them.

The engine reads the host only through its read-only calls: `gh api graphql` on GitHub, and `az devops invoke` with `--http-method GET` on Azure DevOps. It writes nothing to the host. It posts no comment, review or label.

The note uses the existing kinds. The description becomes `document` passages, one per paragraph. Each comment in the comment threads becomes a `chat` passage, with its author and time. A system comment is left out. There is no `pr` kind and no `code-change` kind. The pull request's state and each thread's status stay with the host and the `pr.*` events. `/crav1-2-review-pr pr-status <pr>` shows them.

The engine keeps a flat text copy, `pr-<number>.md`, beside `note.md`. It has the title, the description and the comments. Secret values are removed from it as from any original.

When the host cannot be read, the engine refuses in plain words and writes nothing. Pass `from-file <json>` to read a recorded result instead: `host`, `remote`, and the raw read under `pr` (and `threads` on Azure DevOps).

Print the ending as `SKILL.md` says.
