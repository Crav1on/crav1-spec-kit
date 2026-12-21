# Answering as the owner

This applies only when the run says to answer the yes yourself: a trial, or a scripted run with the owner's defaults. When nobody can answer and nobody is named to, use `import-repo-two-pass.md` instead. The two never apply to the same run.

Act as the owner for the one question, **Write this plan?**, and answer every numbered item in the same reply as the yes.

- **Recommended.** Where the preview recommends an answer, give it.
- **`secret?`.** Read the line. `secret` for a credential or key that could work; `not-secret` for a placeholder, a sample, or a word that only names a secret.
- **Personal data.** `not-personal` when the find is not about a person (a sample value, a role address); otherwise follow `import-repo-candidates.md`. When unsure, `redact`.
- **Addresses.** `keep once` by default; `allow address` or `allow range` only when the files show the address is the project's own; `redact` when it must not be written.

Leave an answer out only on purpose, and say which item and why. A file whose item has no answer is cited instead, which is safe.

Say in the summary that you answered as the owner.
