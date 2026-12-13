# crav1-tighten-spec: pull request follow-ups not in the spec (1.220.0)

Read only when the spec names a pull request (`(PR <n>)` on a `Branch:` line) or a PR note's front matter `used_by` names this slug.

Run `<interpreter> -X utf8 <skill crav1-add-to-spec>/scripts/pr_points.py pending --root <specs repo> --slug <slug>`, as `crav1-docs/reference/running-scripts.md` says. It is read-only: it lists the spec's PR notes and their `follow-up` Points that are not yet `in spec <slug>`.

When `count` is 0, say nothing.

When `count` is more than 0, print its `line` once, before the issue list, as a warning, for example:

> Warning: the notes for pull request 71 hold 2 follow-up points not yet in this spec. Take them in with `/crav1-add-to-spec pr71 candidates`.

It is a warning, not an issue: it gets no card and no option, and the tighten does not write those points itself. The spec takes them in only through `/crav1-add-to-spec pr<n> candidates`, which runs when the user types it. The run ending names that command once, in `Run next:` after this skill's own next step, one entry per pull request from `commands`.

A follow-up tagged `to spec` (its fix changes code, set by `/crav1-pr-status`) is a spec and plan change; one without the tag may only need a work item through `/crav1-ado-sync`. The warning counts both, so nothing agreed in a pull request is lost.
