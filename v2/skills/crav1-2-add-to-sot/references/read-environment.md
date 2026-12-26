# Read the environments

Use this path for `read-environment`. It lists the environments the hosts show and marks each one. It reads names only, and it never reads production data.

## What the engine reads

Run `env read` (add `repo <name>` when the code lives in a repo beside the kit, a name `repos list` prints). The engine runs only list and show forms, each asking the host for names alone:

- Azure: the signed-in subscription's name and its resource group names.
- Azure DevOps (when the repo is there): the pipeline environment names.
- GitHub (when the repo is there): the repository's environment names.

A key vault, app settings, storage keys, a variable group or any other secret store is never read; the engine refuses such a read even if asked.

## The production guard

Production data is never read. When the user names production, prod or live, pass that word to `env read`: the read stops before it starts and lists no resource, even when a non-prod word is named beside it. A non-prod word (dev, test, qa, stage, uat, pre-prod, or an alias such as development or staging) keeps only the resources that say it.

The guard runs on every name as it arrives, before anything else is read. A name is split into whole words on `-`, `_`, `.`, `/` and spaces. `prod`, `production`, `prd` and `live` mark production, and prod wins: `test-prod` is production, `product-api` is not. `pre` then `prod` (`pre-prod`, `pre_prod`) and `preprod` are pre-prod, not production; `pre-production` and `prod-pre` are production. `env guard <name>` shows the verdict for any name and writes nothing.

Each resource gets one class across its sources (its name, and what an earlier mark of the same resource said): prod-only, shared with prod, pre-prod, taken or unmarked. A resource with a similar name is not a twin. Prod-only and shared trip the production guard: nothing past the name is read. Pre-prod does not trip it.

## Shape and connections only, after one yes

When any resource is pre-prod, shared or prod-only, the preview lists all three classes (a class with none says so) and prints one card. Show it as it is. Yes adds `read-shape` to the same words: those resources are read for shape and connections only (names, types, setting keys, routes, timers, links and secret names; a value only when it is a resource id or a hostname; never data or a secret value). No adds `skip-shape`: they are listed as not read, and a prod-only one stays in Skipped. A shared line says `shared with prod` and shows both sources; a prod-only line read for shape says `Seen in <host> prod.`, `prod only` and `Shape and connections only.`

## Preview, then one yes

Run `env read` without `yes` first. It prints each name, its host and kind, whether it is production, and the marks it would append. Show that, then ask one closing question: **Yes, do it (Recommended)**, **Change**, **Stop**. On yes, run the same words with `yes`. It appends one `env.marked` per environment that has no mark yet or a different one; a rerun with nothing new appends nothing.

## When a host cannot be read

A CLI that is missing or not signed in is said in plain words, one line per host. When nothing could be read at all, nothing is written, and the ending names the sign-in to run. Print it and stop.

Print the ending as `SKILL.md` says.
