# check-architecture

`/crav1-2-review check-architecture [<target>]` runs the independent architecture critic on the system notes, a 2.0 spec, a design topic or a change. Follow `references/run.md` with the word `check-architecture`. Engine: `critique target|packet|record check-architecture`.

The critic is the agent `crav1-2-architecture-critic-agent`. It reads only its packet and:

- separates requirements (what the system does, observable) from decisions (how) from hunches (a preference with no reason given), and quotes each hunch;
- holds a decision record to at least two real options at the same level;
- calls a diagram that does not match the text a finding;
- names risks and trade-offs in the structure: components, boundaries, data flow and failure.

It stays a critique of the structure and its hunches. The ending names where the kept findings go next: the spec's walk for a spec, the design session for the system notes or a topic, the pull request review for a pull request. It names no other review.

Options: `strike` (`references/run.md`), `bring-back` and `keep-review`.
