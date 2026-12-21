# Signal

A check imports nothing. Run `source signal`. It says how many commits past the position the log does not name, and on which branches, and writes nothing.

When there are such commits, ask one card: **Record that there are changes to import?** `yes (Recommended)` runs `source signal yes`, which writes one `repo.changed` event (repo, branches, head, how many) and imports nothing; `stop` writes nothing. The same signal again is not written twice.

A timer or flow with nobody to answer runs `source signal yes` directly. The import itself always waits for a person's yes.

End with one line: `Next: /crav1-2-add-to-sot import-changes`.
