# Include

The scan reads every committed file in the source tree. It leaves out files that an ignore rule matches, even when they were added by force and committed, and the kit's own folders. A committed file or folder it left out can be added by name.

Run `source include <path>`. It checks that something at that path is committed on a visible branch, refuses a kit folder, and writes nothing. Ask one card: **Add `<path>` to the include list?** `yes (Recommended)` runs `source include <path> yes`, which writes one `source.included` event; `stop` writes nothing.

A named path still adds committed files only, never untracked ones. Later scans use it, for everyone, once the log is pushed. Commits already covered by the position are not read again.

End with one line: `Next: /crav1-2-add-to-sot import-changes`.
