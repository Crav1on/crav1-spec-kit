# Acceptance with no task

An acceptance line has no task and should stay. The step (1.168.0): reason `A3 has no task.`, label `Plan a task for A3:`, command `/crav1-plan-from-spec <slug>`.

1.218.0: that is the gap path's spec-change option. Offer its **Add as work?** card first, as `crav1-docs/reference/gap-path.md` says (`decide --class real-gap --spec-added --text "<the A3 line>"`): the small fix writes one task row for A3 on yes, and its Run next builds it; the spec change keeps the step above.
