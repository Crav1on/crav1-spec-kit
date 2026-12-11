# Rerun

An earlier run left `MANIFEST.tsv` in each originals folder. The scan marks each file `new`, `changed` or `unchanged`, and lists what is `gone`.

The preview leaves unchanged files out and counts them. Make notes only for new and changed sources. A changed source goes into a new note, in a new dated folder; the older note and its originals stay as they were.

Tell the user what changed in one line before the preview: how many files are new, changed and gone. When nothing is new or changed, say so and stop; nothing is written.

A file git does not track (one you or a run just wrote) is listed under `Untracked files` and never stored; to take it, add it to git and run again, or name the file in `paths`.

A decision that changed in a source is imported again with its new `original_date`; the engine marks the older one replaced.
