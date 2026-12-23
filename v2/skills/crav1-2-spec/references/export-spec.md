# export-spec

Only when the user asks for an export. Nothing is exported on its own, and the spec itself is never changed.

`export-spec <slug>` with one or more formats:

- `as-ears`, `as-openspec`, `as-yaml`, `as-json`, `as-bmad`: only the requirement lines of the spec's acceptance section, each with a stable id. A rule keeps the id it carries (`REQ-004`, `AC3`); a rule without one is `REQ-001`, `REQ-002` and on, in spec order. A scenario keeps its `AC` id, its Given, When and Then steps and its examples.
- `as-md`, `as-docx`, `as-pdf`: the whole spec as one document.

There is no BDD export: the scenarios are already Given/When/Then lines in the spec (`add-scenarios`). A request for BDD is refused; say so and name `add-scenarios`.

1. No format named: ask one card with the formats, EARS first, and take the user's pick. Do not ask when a format word is already typed.
2. Run `export spec <slug> <formats>`. Print its text: the files it would write. It writes nothing.
3. On the user's yes, run the same words with `yes` and print its text as is.

Every file goes to the user's Downloads folder, outside git: a spec folder has no exports folder. The closing note lists each file as a `file://` link and its plain path. The files say "feature", use no kit words, task handles or kit paths, and pass `review plain feature`; a requirement line that would not is left out, and the note names its id so the user can reword it in the spec.

A spec with no rule and no scenario is refused: name `add-scenarios <slug>`. Only a 2.0 spec is exported.
