# update-kit, the vendors and the flags

Read only when the word is `update-kit`, `add-vendor`, `remove-vendor`, `list-flags`, `flag-on` or `flag-off`.

Each word prints what it would do and writes nothing. Show its `text`. After the user's yes, run the same engine words with `yes` at the end.

## update-kit [to-version <v>]

`python -X utf8 -m crav1_2 update kit [to-version <v>]`. The engine lists the `v2.0.0-*` release tags of the kit source the install record names, takes the newest or the version named, and says what it would install. With `yes` it clones that tag into a temporary folder outside every project, reruns its `install.py` at user level with the vendors you have, and writes `version_pin` into `{{PROJECT_DIR}}/settings.json` when run in a project. It is never a branch or an open pull request. It never fetches into, commits or pushes the project; the pin is not committed.

With no `to-version` the engine states the version it took (`Using <v> as the version`). When the install record and the pin already say that version, it prints one `Already settled:` line and no card; print it and ask nothing.

A project pinned to another version than the engine that runs gets one warning line here and in `/crav1-2-walk ready-check`.

## add-vendor codex, remove-vendor codex

`update add-vendor codex` and `update remove-vendor codex`. Codex gets the kit's skills at user level, with `$crav1-2-` commands until the swap-over; the preview lists them. Claude Code and Cursor are always installed. The install record lists the vendors, and a later update keeps them. Removing Codex removes only the files the install wrote; a file you changed stays.

## list-flags, flag-on <flag>, flag-off <flag>

`update flags` lists the early-access flags you turned on in this project. `update flag-on <flag>` and `update flag-off <flag>` set one, a hyphenated word, in your personal `{{PROJECT_DIR}}/settings.local.json`, which git ignores. The 1.x `kit2` flag is not set here.
