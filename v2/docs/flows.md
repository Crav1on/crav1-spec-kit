# Parts and flows

Kit 2.0.0-alpha.8. A flow is a list of small parts. Each part declares what it reads and what it writes. The engine reads a flow file, checks it, and prints the rerun plan for one slice: which parts must rerun, in order, and which are skipped, each with a one-line reason. In this alpha the flow is read-only. The engine does not write `spec.md`, `plan.md`, or `tasks.md`.

The first flow is `tighten-and-plan`, in `crav1_2/flows/tighten-and-plan.yaml`. It has six parts: tighten the goals and scope, tighten the acceptance checks, tighten the constraints, settle the open questions, plan the approach and risks, and cut the tasks.

Read one page for the topic you need:

- The flow file format and the checker: [flows/format.md](flows/format.md)
- The rerun planner and its rules: [flows/planner.md](flows/planner.md)
- The part events and the part states: [flows/events.md](flows/events.md)

The engine words:

```bash
PYTHONPATH=v2 python -m crav1_2 flow show tighten-and-plan
PYTHONPATH=v2 python -m crav1_2 flow check tighten-and-plan
PYTHONPATH=v2 python -m crav1_2 flow plan tighten-and-plan <slug>
PYTHONPATH=v2 python -m crav1_2 flow plan tighten-and-plan <slug> finding tighten-constraints Constraints
PYTHONPATH=v2 python -m crav1_2 flow plan tighten-and-plan <slug> changed Constraints AC1
PYTHONPATH=v2 python -m crav1_2 parts <slug>
```

They print text and write nothing. `part-finish` and `part-reopen` append one event each. They exist for the later phase 4 parts, and no skill runs them yet.
