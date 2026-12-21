# Branch: parts

The invocation is `parts <slug>`. With no slug, stop and list the folders under `crav1/specs/`. Do not guess one.

Run:

```text
python -X utf8 -m crav1_2 parts <slug>
```

The text lists each part of each shipped flow with its state on that spec: not run yet, started, finished (with the time), or reopened (with the reason and the finding). The state comes from the event log only. A part the log names but the flow does not have is listed as a problem.
