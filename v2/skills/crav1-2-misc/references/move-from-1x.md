# move-from-1x

Read only when the word is `move-from-1x`.

Run `python -X utf8 -m crav1_2 import-1x`, with `with-designs` when the user asked for the design topics. Show its `text`: one preview of every event, carried file, note, setting, removal and file left as it is, with the reason for each. Ask once, with the card the text ends with. After the user's yes, run the same words with `yes`.

What it brings in, to its 2.0 place directly:

- the 1.x specs, plans and their `adr/`, `manual/` and `ui/` files into `crav1/specs/<slug>/`; tasks, claims, walk and build progress, verify rows, open questions with their `Blocks:` holds, approvals, `Synced at` lines and pull request notes as events. A 1.x task with no `(after:)` waited on the task before it; that wait is written as an explicit wait;
- notes, sources and research as notes under `crav1/sot/` with flat, secret-redacted text copies. A binary stays where it is;
- the system notes into `crav1/sot/system/`, and the environment marks and promotion lines as events where a line names what 2.0 needs;
- the design topics, only with `with-designs`;
- the 1.x kit, flag and chain files merged into the settings files and then cleared; the 1.x `kit2` flag is left out;
- the Markdown todos, converted into the JSONL files with their content.

Every event names you, the person who ran it. The 1.x files are removed once their content is in 2.0. The engine commits once, then makes the kit's record commit that names that commit: a commit cannot name its own hash. A second run finds nothing to do. Do not push.
