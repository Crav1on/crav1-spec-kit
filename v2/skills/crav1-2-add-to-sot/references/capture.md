# Capture one source

Use this path for `mail`, `chat`, `meeting`, `session`, `document`, and `fact`. Kind words in the invocation are the note's kinds. Do not ask.

A `fact` is the one sentence the user typed. Build the extractor JSON yourself: one passage, kind `fact`, speaker `user`, quote word for word.

For every other kind, hand the raw text to `crav1-2-source-extractor-agent` and use the JSON it returns. Do not assign passage ids. The engine does.

In this project's `sot/`, a quote stays word for word, including the names the source uses. Do not replace a name with person A, person B, or partner B. Do not write `[redacted: personal data]`. Remove only a secret value (a key, a token, or a password). The engine removes secret values and records the kind. The names in the example below are synthetic. A real source keeps its own names.

`date` is the source date. Leave it as the day the source is about. The engine sets the Added date from its own clock. Do not copy the source date into Added.

`added_by` is the person running the command. Read `git config user.name` and pass that name, unless the user names a different person. Do not use a speaker's name. Do not pass a placeholder such as person A, person B, or partner B. Leave `added_by` unset when you cannot know it; the engine reads git. The engine refuses a placeholder and a name that matches a speaker. A placeholder is not recorded. The git name is used when it is a real name.

A mail file is an original. Pass its path as `source`. A relative path is resolved under the project. An absolute path is used as given. If a relative path is not under the project, the engine stops and asks for a project path or an absolute path. It does not try another directory. The engine copies that file into the note and removes secret values. Do not skip the mail file, and do not leave the copy to the extractor. A `.eml` word on the command is the same path. Screenshots and other files still go in `originals`.

A mail passage's `when` is the date and time that message was sent, `YYYY-MM-DD HH:MM`, plus a zone when the mail has one (`2026-11-24 15:57+01:00`). Each message keeps its own date. Do not copy the import date, or the thread's first date, onto every passage. Do not drop the day. A same-day chat may use `HH:MM`. When the mail file is passed, the engine sets `when` from the message that contains the quote.

The engine drops a signature, a confidentiality boilerplate line, an empty quoted line, and a sign-off. Do not send those passages.

## Passage fields

| Field | On | Format |
| --- | --- | --- |
| `kind` | passage | `mail`, `chat`, `meeting`, `session`, `document`, or `fact` |
| `who` | passage | the speaker's name, one line |
| `when` | passage | `HH:MM`, or `YYYY-MM-DD HH:MM`, with an optional zone (`+01:00` or `Z`) |
| `quote` | passage | one line, the source's words |
| `label` | passage | `finding`, `answer`, `decision`, `open`, or `todo`. Session only |
| `answers` | passage | the open question's words, one line, on an answer |
| `path` | passage | a file under `docs/sources/<folder>/`, on `from-sources` |
| `lines` | passage | `L40-L42`, on `from-sources` |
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
      {"kind": "mail", "who": "Jordan Example", "when": "2026-11-24 15:57+01:00", "quote": "The channel is agreed long term."}
    ],
    "know": [
      {"heading": "Which options are realistic before go-live?", "body": "The channel is agreed long term.", "cites": [0]}
    ]
  },
  "originals": [
    {"name": "screenshot-1.png", "from": "/path/to/screenshot-1.png"}
  ]
}
```

`cites` are indexes into `passages`, starting at 0. A passage quote is one line.

`dry-run` shows the note and the events and writes nothing. Say `add-to-sot mail dry-run` when those words were given.
