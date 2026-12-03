# Gap and fix path (1.218.0)

One shared flow for a gap, a bug or a missing piece that turns up in the middle of other work: `/crav1-build-walk` (and its branch runs), `/crav1-add-to-spec`, verify, `/crav1-fix-bug`, `/crav1-review-pr` and the ready check. Read this page only when such a gap turns up, never up front. The script is `scripts/gap_path.py` in skill `crav1-fix-bug`; run it as [running-scripts.md](running-scripts.md) says.

## 1. Is it real?

```text
<interpreter> -X utf8 <skill crav1-fix-bug>/scripts/gap_path.py check --root docs/specs/<slug> --text "<the gap in one line>"
```

Add `--file <path>` for each file the gap names, and `--task T<n>` when one is named. It is read-only. It suggests one class from the task rows, the spec and the gap's own words. Read only the lines it shows, then confirm one class with one short reason:

- `real-gap`: no task covers it and the spec does not rule it out.
- `covered`: task `T<n>` already covers it.
- `works-as-designed`: the spec says this behavior is intended.
- `not-ours`: the cause is outside the kit and the project (a host, the network, a tool).

## 2. Add as work?

```text
<interpreter> -X utf8 <skill crav1-fix-bug>/scripts/gap_path.py decide --root docs/specs/<slug> --text "<the gap>" --class <class> --why "<one reason>"
```

Pass `--task T<n>` with `covered`, `--branch <work branch>` when one is checked out, and `--spec-added` from `/crav1-add-to-spec` after it wrote the spec line. Say its `line`. Only `real-gap` has a `card`: **Add as work?**, recommended size first, outcome-worded options:

- **Small fix**: one or two task rows on the current slice and branch.
- **Spec change**: one acceptance line in `spec.md`, then `/crav1-plan-from-spec`.
- **Not now**: nothing is written.

Every other class prints its `ending` and stops. No card.

## 3. On yes

```text
<interpreter> -X utf8 <skill crav1-fix-bug>/scripts/gap_path.py add --root docs/specs/<slug> --size small --title "<task row>" --branch <work branch> --yes
<interpreter> -X utf8 <skill crav1-fix-bug>/scripts/gap_path.py add --root docs/specs/<slug> --size spec --line "<acceptance line>" --yes
```

The kit writes the rows or the line itself; never ask the user to edit a file. A second `--title` adds a second row after the first. Print its `line`, then its `ending`: one ready-to-copy Run next with one command, never a chain of skills. The written file is committed later with `/crav1-finalize-commit`, as usual.
