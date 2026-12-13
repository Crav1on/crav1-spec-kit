# Rewritten history

A rebase or a force-push replaced commits the log recorded. The engine compares by content (`git patch-id`): a new commit with the same content as recorded work is the same work. It is listed as rewritten and not imported again, and kit work stays kit work. A recorded commit that is only on a deleted branch is counted under `gone`; that alone is not a rewrite.

A squash merge is a new commit with the content of several: it matches none of them. When it repeats work already imported from its branch, offer `skip` for it.

When an old commit is gone from this clone altogether, its rewritten copy can come back as a new change with nothing to match. Tell the user which changes look like work already covered. Each one they confirm goes in `skip`: it is covered by the new position and not imported.

```json
{"skip": ["7c0e2b8a1f00"]}
```
