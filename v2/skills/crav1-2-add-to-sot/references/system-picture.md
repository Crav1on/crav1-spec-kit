# Capture the system picture

Use this path for `system-picture`. The picture is the parts of the system and how they connect. It lives in one page, `crav1/sot/system/picture.md`, and nothing else writes there.

Build one JSON object from what the user told you or showed you. Do not invent a part:

```json
{
  "picture": {
    "components": [
      {"name": "Feed importer", "what": "reads the partner files"},
      {"name": "Reports", "what": "shows the daily totals"}
    ],
    "links": [{"from": "Feed importer", "to": "Reports", "how": "nightly table"}],
    "mermaid": "flowchart LR\n  Feed_importer --> Reports"
  }
}
```

When the page already exists, read it first and send the whole picture: the parts and links already there, plus what is new. Do not drop a part the user did not take out.

`components` needs at least one entry: `name` (one line) and an optional `what`. Each link's `from` and `to` name a component; `how` is optional. `mermaid` is optional diagram text, without the fence. `title`, `slug`, `date` and `added_by` may sit beside `picture`, as for any capture.

Run `add-to-sot system-picture dry-run` first. It writes nothing and returns `picture_markdown`. Show it, and confirm the write once with a single yes. Then run `add-to-sot system-picture` with the same JSON.

The engine writes the page through the system notes' one writer, and appends one note that points at the page. A path outside `crav1/sot/system/` is refused. A hand-written `## Confirmed` section in the page stays as it is: never write under it.

Print the ending as `SKILL.md` says.
