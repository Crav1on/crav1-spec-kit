# Read the environments

Use this path for `read-environment`. It lists the environments the hosts show and marks each one. It reads names only, and it never reads production data.

## What the engine reads

Run `env read` (add `repo <name>` when the code lives in a repo beside the kit, a name `repos list` prints). The engine runs only list and show forms, each asking the host for names alone:

- Azure: the signed-in subscription's name and its resource group names.
- Azure DevOps (when the repo is there): the pipeline environment names.
- GitHub (when the repo is there): the repository's environment names.

A key vault, app settings, storage keys, a variable group or any other secret store is never read; the engine refuses such a read even if asked.

## A request that names production

Pass the environment words of the user's own request after `for`, as they wrote them: `env read for test and prod`. When the request names production, prod or live, the engine stops before any host is asked: it lists no resource, reads nothing and writes nothing, even when the request also names a non-prod word such as test or dev. Print its text and its ending and stop. Do not run the read again without those words yourself. When the request names no environment, run `env read` without `for`.

## The production guard

The guard runs on every name as it arrives, before anything else is read. A name is split into whole words on `-`, `_`, `.`, `/` and spaces. `prod`, `production`, `prd` and `live` mark production, and prod wins: `test-prod` is production, `product-api` is not. A production environment is marked and nothing past its name is read. `env guard <name>` shows the verdict for any name and writes nothing.

## Preview, then one yes

Run `env read` without `yes` first. It prints each name, its host and kind, whether it is production, and the marks it would append. Show that, then ask one closing question: **Yes, do it (Recommended)**, **Change**, **Stop**. On yes, run the same words with `yes`. It appends one `env.marked` per environment that has no mark yet or a different one; a rerun with nothing new appends nothing.

## When a host cannot be read

A CLI that is missing or not signed in is said in plain words, one line per host. When nothing could be read at all, nothing is written, and the ending names the sign-in to run. Print it and stop.

Print the ending as `SKILL.md` says.
