# Map the pipelines to environments

Use this path for `map-cicd`. It reads the pipeline files in the repo and records which branch each pipeline takes to which environment, in which order. It reads no host. The release pull request takes its pair from these lines.

## What the engine reads

Run `env map` (add `repo <name>` when the code lives in a repo beside the kit, a name `repos list` prints). The engine reads, with its own line parser:

- every workflow under `.github/workflows/` (`.yml` or `.yaml`), and a local reusable workflow a job calls;
- every `azure-pipelines*.yml` at the repo root, and the template files it names (a stage or job template, an `extends` template).

For each job that deploys to an environment it takes the environment (the plain `environment:` value or its `name:`), the branches that run it (the push or CI trigger, narrowed by a job or stage condition on a branch), and the stage order from `needs` or `dependsOn`.

## Unresolved values

A value given through an expression (`${{ }}`, `$( )`, `$[ ]`) is filled in only from a plain value the files themselves pass: a reusable workflow's `with:`, a template's parameters or their declared default. Anything else is kept as written and listed as unresolved, never guessed. Show those lines to the user as they are; do not fill them in yourself.

## Preview, then one yes

Run `env map` without `yes` first. It prints one line per pipeline, environment and branch, the unresolved values, and how many lines it would append. Show that, then ask one closing question: **Yes, do it (Recommended)**, **Change**, **Stop**. On yes, run the same words with `yes`. It appends one `promotion.lined` per new or changed line and rebuilds `crav1/sot/environments.md`: a table of environment, branch, pipeline, order, production and last seen, and one line per unresolved value. A rerun with nothing changed appends nothing.

A file that cannot be read as YAML is listed in plain words and skipped.

Print the ending as `SKILL.md` says.
