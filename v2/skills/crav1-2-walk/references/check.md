# Branch: check

The invocation is `check`, optionally followed by a flow name or a flow file path.

Run:

```text
python -X utf8 -m crav1_2 flow check tighten-and-plan
```

Use the name or path from the invocation in place of `tighten-and-plan` when there is one. A relative path resolves under the project.

The text says `no problems` and lists the parts in order, or lists every problem: bad YAML with its line, an empty flow, an unknown input kind, a write no file owns, an unknown part in `after`, two parts writing the same thing with no order, and a cycle. The engine exits with 1 when there is a problem. Print the text as it is.
