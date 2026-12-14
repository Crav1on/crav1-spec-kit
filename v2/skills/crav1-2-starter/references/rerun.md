# Rerun

An earlier yes recorded each repo's commit (`repos list`) and its own record: the verdicts as given and each stored copy. The scan compares: in a git repo, against the commit recorded; in a folder with no git, against each file's hash. It marks each file `new`, `changed` or `unchanged`, shows the earlier verdict as `was`, and lists what is `gone`. A project from before this record has per-note manifests; the scan reads them as they are and never rewrites them.

An unchanged file keeps its earlier verdict and is not written again. A changed file starts from its earlier verdict: confirm it, or give a new one. A new file is cited unless you judge it, or its folder's earlier verdict says otherwise. When a verdict changes, the verdict table shows `(was: ...)`.

Tell the user what changed in one line before the preview: how many files are new, changed and gone. Write passages only for new and changed files. A note is skipped (`Unchanged, skipped`) when its passages are in the log already, the files it cites are unchanged and it has no copy to write. When nothing is new or changed, the preview says so and the yes writes nothing.

A changed stored file goes into a new note, in a new dated folder; the older note and its copy stay as they were.

Give each note the same slug as before. A note already in the log is added to, never planned twice: a new or changed `know` block (same heading replaces), or a copy stored now after a verdict change or a late answer, goes into that note (`in the log; the yes adds to it`). A file judged worth storing whose `secret?` item had no answer is asked again.

Nothing is dropped in silence. Give the same `decisions` again: one whose note is skipped is written against the note already in the log, or the preview says `Already recorded`. An answer with no item is listed under `Not applied`. Addresses in what earlier runs stored or quoted are asked again, so `keep once` comes back; answer them as on the first run. A copy holding an address now on the redact list is rewritten by the yes.

A file git does not track (one you or a run just wrote) is listed under `Untracked files` and never stored; to take it, add it to git and run again, or name the file in `paths`.

A decision that changed in a source is imported again with its new `original_date`; the engine marks the older one replaced.
