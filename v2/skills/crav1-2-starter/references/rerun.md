# Rerun

An earlier run left `MANIFEST.tsv` in each originals folder, with each row's verdict and reason. The scan marks each file `new`, `changed` or `unchanged`, shows the earlier verdict as `was`, and lists what is `gone`.

An unchanged file keeps its earlier verdict and is not written again. A changed file starts from its earlier verdict: confirm it, or give a new one. A new file is cited unless you judge it. When a verdict changes, the verdict table shows `(was: ...)`.

Tell the user what changed in one line before the preview: how many files are new, changed and gone. Make notes only for new and changed sources. A note whose sources are all unchanged and whose passages are already in the log is skipped (`Unchanged, skipped`). When nothing is new or changed, the preview says so and the yes writes nothing.

A changed source goes into a new note, in a new dated folder; the older note and its originals stay as they were.

A file git does not track (one you or a run just wrote) is listed under `Untracked files` and never stored; to take it, add it to git and run again, or name the file in `paths`.

A decision that changed in a source is imported again with its new `original_date`; the engine marks the older one replaced.
