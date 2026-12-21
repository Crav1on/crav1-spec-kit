# Start

There is no starting position yet: no `scan.done` in the log. Without it every commit in history would count as new, so nothing is imported.

The starter records the position on its first yes. Run `/crav1-2-add-to-sot import-repo` when the repo has not started on kit 2.0.

When the starter ran before 2.0.0-alpha.15, or will not run, run `source start`. It shows how many visible branch tips the position covers and writes nothing. Ask one card: **Record the starting position here?** `start (Recommended)` runs `source start yes`, which writes one `scan.done` and imports nothing; commits up to here stay out of later imports. `stop` writes nothing.

End with one line: `Next: /crav1-2-add-to-sot import-changes`.
