---
name: crav1-2-add-to-sot
description: >-
  Capture one source as one note under crav1/sot/. Use when the user runs
  /crav1-2-add-to-sot with from-mail, from-chat, from-meeting,
  from-session, from-document, add-fact, from-pr, or this-session (with
  dry-run), or with no word (the script picks it), or with import-file
  (an edited export comes back as a note),
  or with import-repo to start kit 2.0 in a repo or import-changes to
  import changes made outside the kit, or with read-environment or map-cicd
  to mark the environments and map the pipelines to them. Capture words
  combine. Writes the note and the event log. Does not commit.
---

# Add to SoT

One invocation writes one note under `crav1/sot/`. It does not commit. It does not link a spec. The same words apply in Cursor, Claude Code, and Codex.

## Words

Take a word that is already in the invocation. Do not ask which word it was. Read only the file for the word that was given:

| Word | Read |
| --- | --- |
| `from-mail`, `from-chat`, `from-meeting`, `from-session`, `from-document`, `add-fact` | `references/capture.md` |
| `this-session` | `references/this-session.md` |
| `from-pr` | `references/from-pr.md` |
| `pick-word` | This section: the script picks the word |
| `import-file <file>` | This section: an edited export comes back |
| `system-picture` | `references/system-picture.md` |
| `import-repo` | `references/import-repo.md`, and follow only it |
| `import-changes` | `references/import-changes.md`, and follow only it |
| `read-environment` | `references/read-environment.md`, and follow only it |
| `map-cicd` | `references/map-cicd.md`, and follow only it |

The capture words are the note's kinds: `from-mail` records `mail`, `add-fact` records `fact`, and each `from-` word records the kind it names. Several capture words are still one note. `dry-run` stays on the same path and is passed through to the engine. In a headless run, pass `headless` too: nobody can answer a card.

With no word, the script picks it. Do not pick it yourself and do not ask. Run `add-to-sot pick-word <source>` with what the user gave: a file, a folder, or a pull request URL or number, or the pasted text as `{"text": ...}` on stdin. It writes nothing and returns `word` and `reason`. An `.eml` file or mail headers are `from-mail`. Timestamped speaker lines are `from-chat`. Meeting notes or a transcript are `from-meeting`. This session is `from-session`. A document file type is `from-document`. One sentence is `add-fact`. A pull request URL or number is `from-pr`. A repo folder is `import-repo`. Then follow the row for that word. A capture run with no word does the same pick itself. Its preview and its ending carry the line `Captured as <word> (picked from the input).` Print it as it is.

`import-file <file>` brings back a filled or edited export (`.md`, `.docx`, or a known format). Run `add-to-sot import-file <file>` with nothing on stdin and print its preview; on the user's yes, run the same words with `yes`. It captures only the lines the export did not have, as one `from-document` note with a flat redacted text copy. A `.docx` or `.pdf` stays where it is, outside git. It never edits a spec: print its `link-notes` ending and stop.

When the input does not plainly show one word, the engine returns `card_text`: the words card. Print it once and stop. Do not show it a second time. Do this in chat and in a headless run. With a word that is not in this table, run `python -X utf8 -m crav1_2 words card add-to-sot plain`, print its text, and stop.

## Engine

Run `python -X utf8 -m crav1_2` with `~/{{PROJECT_DIR}}/engine` on `PYTHONPATH`. In this kit repo, put `v2` on `PYTHONPATH` instead. The project is the working directory. Add `repo <path>` only when the project is somewhere else.

Run `init` once when the engine says `Refused: run init first.` Then run `add-to-sot` and the words, with one JSON object on stdin.

Do not pipe or redirect the engine output (`| head`, `| python -c`, `>`). Read it directly. `plain` prints text instead of JSON. The default JSON is compact: it omits `note_markdown` and `events`. Pass `verbose` to keep them.

When this is the first kit 2.0 command in the session, run `todo reminders` first and print its `text` when it is not empty. The ending may carry reminders and one todo pickup card. Print them as they are. When the user answers that card, follow skill `crav1-2-misc` (`pickup-todos`).

Print the engine's `ending` first when it is present. It already starts with `Run next:`. Print `mail_text` after it when it is set. Do not add a `Next:` line. Do not add a second step. Do not ask a card about writing the event or the index. Do not tell the user to edit a file.

When that ending names `/crav1-2-spec link-notes`, print the command and stop. Do not run it.

A quote in `crav1/sot/` keeps the source's words, including people's names. Do not relabel a person as person A, person B, or partner B. Do not write `[redacted: personal data]` yourself. The engine removes a secret value. Under the data policy, on by default, it also replaces each phone number and mail address by `[redacted: personal data]`, in the quotes and in the copies. It replaces an IP address on the project's redact list the same way. Names stay. While the policy is on, every capture ending carries one line that says so, what it removed, and how to turn it off: `settings data-policy off`. Print it as it is. Run that word only when the user asks; it previews, and writes only with `yes`. The person labels are for kit examples. They are not a reason to rename people in this project.

A question the source asks of the user is marked `"asked": true` on its passage. The engine writes one `asked.opened`, and the SoT index lists it under Asked of you. When the user later answers it or says to skip it, run `append asked.closed --asked <id> --how answered` (or `skipped`) `--by engine`. A quote that contradicts a passage already in the SoT carries `"contradicts": "<note id>#p-NNN"`. The engine opens one question that names both passages. Note marks (`used_by`, `later_for`, `waiting_for`) go in the payload's `marks` and become events. See `references/capture.md`.

When `dry_run` is true, print the ending. Nothing was written. With `verbose`, then print `note_markdown` and `events`.

When `wrote` is false and `card_text` is set, print `proposal` and `card_text` and stop. The ending waits until the card is answered. When `addresses` is set, it is the address check in your path's reference. Otherwise pass `keep-all`, `pick-some`, or `stop` back as a word. `pick-some` takes line numbers, for example `pick-some 1 3`.
