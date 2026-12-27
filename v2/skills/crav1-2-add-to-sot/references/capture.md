# Capture one source

Use this path for `from-mail`, `from-chat`, `from-meeting`, `from-session`, `from-document`, and `add-fact`. The capture words in the invocation are the note's kinds (`mail`, `chat`, `meeting`, `session`, `document`, `fact`). Do not ask.

An `add-fact` is the one sentence the user typed. Build the extractor JSON yourself: one passage, kind `fact`, speaker `user`, quote word for word.

For every other kind, hand the source to `crav1-2-source-extractor-agent` and use the JSON it returns. Do not assign passage ids. The engine does.

For a mail file, run `mail-messages <path>` first. It is read-only. It prints one object per message: `n`, `who`, `when`, and `paragraphs`, the message's own words with headers, signatures, boilerplate, quoted history, and secret values already left out. Hand the extractor that `messages` list, not the raw mail.

In this project's `crav1/sot/`, a quote stays word for word, including the names the source uses. Do not replace a name with person A, person B, or partner B. Do not write `[redacted: personal data]`, and do not remove anything yourself. The engine removes secret values (a key, a token, or a password) and records the kind, and replaces a redact-list address (see Addresses). Under the data policy, on by default, it also replaces each private phone number, mail address and postal address with `[redacted: personal data]` in the quotes, the know blocks and the copies. A work email, an office phone and an office address stay. One it cannot place as work or private is removed too; nothing is asked. A mail address on an example domain stays. The names in the example below are synthetic. A real source keeps its own names.

When the policy removes or keeps anything, the ending prints `Not legal advice.` once, with where the repo is hosted, above the lists `Removed, by kind and place:` and `Kept as work contact details:`. Print them as they are. The note page lists each copy that is no longer the untouched original, by kind, under `Changed copies`.

Text the source already blacked out is never copied: give the block characters as you read them, or write `[redacted in source]` where the box was. When your text of a file is a partial extract, give the skipped parts on that original as `left_out`: `[{"part": "page 3", "why": "a scan with no text layer"}]`. The note page and the ending list them. A part names no person and no value.

`date` is the source date. Leave it as the day the source is about. The engine sets the Added date from its own clock. Do not copy the source date into Added.

`added_by` is the person running the command. Read `git config user.name` and pass that name, unless the user names a different person. Do not use a speaker's name. Do not pass a placeholder such as person A, person B, or partner B. Leave `added_by` unset when you cannot know it; the engine reads git. The engine refuses a placeholder and a name that matches a speaker. A placeholder is not recorded. The git name is used when it is a real name.

A mail file is an original. Pass its path as `source`. A relative path is resolved under the project. An absolute path is used as given. If a relative path is not under the project, the engine stops and asks for a project path or an absolute path. It does not try another directory. The engine copies that file flat into the note's own folder, `crav1/sot/<note id>/`, beside the note, and removes secret values. Do not skip the mail file, and do not leave the copy to the extractor. A `.eml` word on the command is the same path. Other files go in `originals`.

Originals are text only, and no binary is stored. The engine turns a Word, spreadsheet, slide or (with a PDF tool) PDF file into text and stores that. It refuses any other binary, such as a screenshot or a photo: leave it out, and name the file with a short description in a passage or a know block. The description carries no personal data and no location.
Each message keeps its own date, and the engine sets it. A mail passage's `when` is the date and time of the message that holds the quote, `YYYY-MM-DD HH:MM`, plus a zone when the mail has one (`2026-11-24 15:57+01:00`). Leave `when` off mail passages; the engine's date wins over any value passed. A same-day chat may use `HH:MM`.

The engine drops a quote that is only a signature, a sign-off, a boilerplate line, or an empty quoted line. A quote in a message with no date gets no time, and a quote the engine cannot find in the mail keeps the time it was given but is not checked; `mail_text` names both. Print `mail_text` after the ending when it is set.

## Passage fields

| Field | On | Format |
| --- | --- | --- |
| `kind` | passage | `mail`, `chat`, `meeting`, `session`, `document`, or `fact` |
| `who` | passage | the speaker's name, one line |
| `when` | passage | `HH:MM`, or `YYYY-MM-DD HH:MM`, with an optional zone (`+01:00` or `Z`). The engine sets it on a mail passage |
| `quote` | passage | one line, the source's words |
| `label` | passage | `finding`, `answer`, `decision`, `open`, or `todo`. Session only |
| `answers` | passage | the open question's words, one line, on an answer |
| `contradicts` | passage | the existing passage this quote contradicts: note id, `#`, passage id (`2026-11-20-export-window#p-001`). The engine opens one question that names both passages |
| `marks` | note | a list of `{"mark": "used_by", "value": "..."}`; `mark` is `used_by`, `later_for` or `waiting_for`. Each becomes one `note.marked` event, shown on the note page |
| `asked` | passage | `true` on a question the source asks of the user. Leave it out otherwise. The engine writes one `asked.opened` and the SoT index lists it under Asked of you |
| `heading` | know | one line |
| `body` | know | one line |
| `cites` | know | indexes into `passages`, starting at 0 |
| `date` | note | `YYYY-MM-DD`, the source day. Not the Added day |
| `added_by` | note | the runner. Not a speaker. Not a placeholder |
| `source` | note | the mail file. A project path, or an absolute path |

Stdin shape:

```json
{
  "title": "Outbound messaging channel",
  "date": "2026-11-24",
  "added_by": "Alex Example",
  "slug": "outbound-channel",
  "source": "inbox/thread.eml",
  "extractor": {
    "passages": [
      {"kind": "mail", "who": "Jordan Example", "quote": "The channel is agreed long term."}
    ],
    "know": [
      {"heading": "Which options are realistic before go-live?", "body": "The channel is agreed long term.", "cites": [0]}
    ]
  },
  "originals": [
    {"name": "minutes.docx", "from": "/path/to/minutes.docx"}
  ]
}
```

`cites` are indexes into `passages`, starting at 0. A passage quote is one line.

## Addresses

Before writing, the engine checks quotes, know blocks and originals for IP addresses against the project's allow list and redact list. A redact-list address becomes `[redacted: personal data]`, prefix length included. Allowed, private and documentation addresses stay. A public address on neither list stops the write: `wrote` is false, `addresses` is set, and `card_text` lists each as `A1`, `A2` with its place. Ask, then run again with the same JSON plus `"ip_answers": {"A1": "allow address"}`. Answers: `keep once`, `allow address`, `allow range <range>` (as shown), `redact`. The lists change only when the note is written. With `headless`, addresses are kept and the ending says so. Never edit the settings file; `ip-list list` shows the lists.

`dry-run` shows the note and the events and writes nothing. Say `add-to-sot from-mail dry-run` when those words were given.
