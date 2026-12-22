# Flow file format

A flow file is `crav1_2/flows/<name>.yaml`. The engine ships it and the installer copies it to `~/.crav1-2/engine/crav1_2/flows/`.

## Parsing

The engine has no YAML package and adds none. `crav1_2/flow_yaml.py` reads a small subset:

- block mappings and block lists, indented with spaces,
- `- key: value` that starts a mapping in a list,
- one-line flow lists of plain or quoted values: `[spec:Goals, sot]`,
- plain, single-quoted, and double-quoted values, kept as text,
- `#` comments, one leading `---`, CRLF or LF line ends, an optional BOM.

Anchors, aliases, tags, flow mappings, block text (`|` and `>`), tabs in the indent, a repeated key, and a second document are refused with the line number.

## Shape

```yaml
flow: tighten-and-plan
name: Tighten the spec and plan it
schema: 1
files:
  - kind: spec
    path: spec.md
    sections: [Goals, Constraints]
    aliases:
      Acceptance criteria: Acceptance checks
  - kind: tasks
    path: tasks.md
parts:
  - id: tighten-constraints
    name: Tighten the constraints
    step: crav1-tighten-spec
    reads: [spec:Goals, spec:Constraints, decisions, sot]
    writes: [spec:Constraints]
    after: []
```

- `files` lists the slice files the flow owns: `spec`, `plan`, and `tasks`. A spec or plan file lists its `##` sections. `aliases` maps an older heading to a section, so a 1.x `Acceptance criteria` reads as `Acceptance checks`.
- A part has an `id` (hyphen words), a plain `name`, `reads`, `writes`, and optional `after` and `step`. `step` is the kit skill that does the part today. It is shown, never run.

## Input kinds

| Kind | Means | Example |
| --- | --- | --- |
| `spec` | a spec section, by heading | `spec:Constraints` |
| `spec-id` | a labelled spec line or scenario | `spec-id:AC1` |
| `plan` | a plan section, by heading | `plan:Approach` |
| `tasks` | all task rows, or one row | `tasks`, `tasks:T3` |
| `questions` | the spec's open questions and their holds, on the event log (2.0.0-alpha.35) | `questions` |

`sot` (all notes, or one note id) and `decisions` (all, or `D-0001`) come from the event log. A part may read them and may not write them. `questions` comes from the event log too: `question.opened` minus `question.answered`, with the `question.held` holds. No flow file owns it, and a part may still write it (the question words append the events), so `settle-questions` reads and writes `questions` and the spec file has no Open questions section.

The code of an input is its kind and a slug of the heading: `spec:Acceptance checks` is `spec:acceptance-checks`. `questions` is `questions:all`. Text names it plain name first: `Acceptance checks (spec:acceptance-checks)`.

## The checker

`flow check <name|path>` lists every problem and exits with 1 when there is one:

- bad YAML, with its line,
- an empty flow (no file content, or no parts),
- an unknown key, kind, or file kind,
- a read or write of a section no file lists, and a write of `sot` or `decisions` ("no file in the flow owns it"),
- an `after` that names an unknown part, and a repeated part id,
- two parts that write the same input (or a group and one of its rows) with no order between them,
- a cycle, through `after` or through one part reading what another writes. A part may read what it writes itself.

The order of the parts is their dependency order. Ties keep the order of the file.
