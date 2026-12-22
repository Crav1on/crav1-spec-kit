# carte-blanche

`/crav1-2-review carte-blanche [<target>]` is an open critic run with no checklist, on the system notes, a 2.0 spec, a design topic or a change. Follow `references/run.md` with the word `carte-blanche`. Engine: `critique target|packet|record carte-blanche`.

The packet carries no checklist and says so; the agent is `crav1-2-architecture-critic-agent` in carte blanche mode. It says what it sees, in findings of the same shape as every check. Its findings are recorded with the check `carte-blanche`, so they stay apart from the architecture critic's.

Carte blanche becomes the default review at the start of a walk in 2.0.0-alpha.34, and at a design topic's first run in 2.0.0-alpha.40. Until then it runs only when this word is typed.

Options: `strike` (`references/run.md`), `bring-back` and `keep-review`.
