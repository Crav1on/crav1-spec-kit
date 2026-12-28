# Read the environments

Use this path for `read-environment`. It lists the environments the hosts show and marks each one. It reads names only, and it never reads production data. After one yes, pre-prod, shared and prod-only resources are read for shape and connections only.

## What the engine reads

Run `env read` (add `repo <name>` when the code lives in a repo beside the kit, a name `repos list` prints). The engine runs only list and show forms, each asking the host for names alone:

- Azure: the signed-in subscription's name and its resource group names.
- Azure DevOps (when the repo is there): the pipeline environment names, and, until the project has its Azure Boards lines, the done state of the work item type a task becomes (one GET, state names alone).
- GitHub (when the repo is there): the repository's environment names.
- Only after the shape yes, for a pre-prod, shared or prod-only Azure resource group: its resources and each one's shape fields (`az resource list` and `az resource show`, each with a `--query` projection), a web app's setting names and a key vault's secret names (`--query [].name`, names alone). An environment or a subscription shows only its name and kind.

A key vault, app settings, storage keys, a variable group or any other secret store is never read; the engine refuses such a read even if asked.

## A request that names production

Pass the environment words of the user's own request after `for`, as they wrote them: `env read for test and prod`. When the request names production, prod or live, the engine stops before any host is asked: it lists no resource, reads nothing and writes nothing, even when the request also names a non-prod word such as test or dev. Print its text and its ending and stop. Do not run the read again without those words yourself. When the request names no environment, run `env read` without `for`. Every line of the request counts: a request line that starts with `#` is still part of the request and still stops the read when it names production. The `#` line rule applies only to a list of environment words or marks lines that carries comments.

## The production guard

The guard runs on every name as it arrives, before anything else is read. A name is split into whole words on `-`, `_`, `.`, `/` and spaces. The environment words come from one table, each with its aliases: dev (`development`), test (`testing`), stage (`staging`), uat, pre-prod (`preprod`), prod (`production`, `prd`) and live. A word counts only whole: `device` is not dev. `prod`, `production`, `prd` and `live` mark production, and prod wins: `test-prod` is production, `product-api` is not. The pair `pre` then `prod` (`pre-prod`, `pre_prod`, `pre.prod`) is pre-prod, not production; `pre-production` and `prod-pre` are production. A production environment is marked and nothing past its name is read. `env guard <name>` shows the verdict for any name and writes nothing.

## Pre-prod, shared and prod-only: one yes or no card

Production data is never read. A pre-prod, shared-with-prod or prod-only resource is read for shape and connections only, and only after one yes. It is never read in full. A shared resource is one where one source says production and another says non-prod: the name says dev, and a marks line moved from 1.x says prod. Its line is labelled `shared with prod` and shows both sources. A prod-only resource has only production sources.

Every resource gets exactly one class, the stricter first: prod-only, shared with prod, pre-prod, taken or unmarked. Prod-only means only production marks and no non-prod twin. A twin is another source on this same resource (the same host, kind and name) that says non-prod or pre-prod; with one, the resource is shared with prod. A similar name elsewhere is not a twin. Taken means a source says a non-prod word and none says production or pre-prod. Unmarked means no source says an environment word. Each mark line shows its class.

When the preview lists any of them, it returns `card`: one yes or no card for all three classes together, with every pre-prod, shared and prod-only resource listed (a class with none says none). Ask it once, before the closing yes, with its two options:

- **Yes. Read these for shape and connections only.** Run the same words with `shape` first: `env read shape`.
- **No. List them as not read.** Run the same words with `no-shape` first: `env read no-shape`.

The card recommends neither: only the user can say whether these resources are read at all. Shape means names, types, setting keys, routes, timers, links and secret names. A value is shown only when it is a resource id or a hostname. Never data, never a secret value, never rows or blobs. A no lists those resources as not read, and a declined prod-only resource stays in Skipped. A prod-only line says `Seen in <host> prod.`, `prod only` and `Shape and connections only.` Print the lines as the engine gives them.

## Preview, then one yes

Run `env read` without `yes` first. It prints each name, its host and kind, whether it is production, and the marks it would append. Show that, then ask one closing question: **Yes, do it (Recommended)**, **Change**, **Stop**. On yes, run the same words with `yes`, keeping `shape` or `no-shape` when the card was answered. It appends one `env.marked` per environment that has no mark yet or a different one; a rerun with nothing new appends nothing.

On an Azure DevOps repo the read also prints and, on yes, appends the Azure Boards task type line and the done-state line once per project, as one `boards.lined`: the type a task becomes (the `child-type` that `boards where` recorded, User Story when none) and that type's done state read from the project. A later read prints the lines from the log and never appends them again. When the done state cannot be read, nothing is appended for Azure Boards until a read can see it.

## When a host cannot be read

A CLI that is missing or not signed in is said in plain words, one line per host. When nothing could be read at all, nothing is written, and the ending names the sign-in to run. Print it and stop.

Print the ending as `SKILL.md` says.
