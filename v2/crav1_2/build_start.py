"""``build start-branch``: where a spec's code goes, before any build worker starts (C089).

``build start-branch <slug> [fix] [new-branch | stay | stop | pick <name>] [headless] [repo <name>] [yes]``

Implementation code is never written or committed on a base branch. The base set is ``ship_git.is_base``: the
spec's into branch (its recorded base, the 1.x ``Merges into``), the default branch, ``main``, ``master``,
``develop``, ``development``, ``dev``, ``integration`` and ``release/*``; ``feat/``, ``fix/``, ``hotfix/``,
``chore/`` and ``spec/`` are work prefixes. Spec and doc commits, and the specs repo, are exempt
(``ship_git.doc_only``, ``ship_git.specs_repo``).

- On ``spec/<anything>`` it stops with no worker: a spec branch carries spec work only.
- A recommended branch (the spec's latest recorded work branch) that is a base is ``blocked: branch X is a base
  branch``; one recorded in another repo is ``blocked: branch X belongs to <repo>``.
- With no choice word it prints the build card: ``Create feat/<slug> from <into> (Recommended)`` (or ``Check out
  feat/<slug>`` when it exists; ``fix/<slug>`` for a fix, and on ``release/<x>``, into ``release/<x>``), ``Use an
  existing branch`` (the branches outside the base set, the spec's own first, never a ``spec/`` branch), ``Stay on
  <current>`` only on a non-base branch or a detached head, and ``Stop``. Headless on a base it stops with
  ``Stopped: on base branch <b>``; the word ``new-branch`` answers with option 1.
- A dirty tree (``agent-tools/`` and the kit's logs aside) means no checkout. ``git switch -c`` carries the changes
  only when the head is the into branch; otherwise the tree must be clean. Nothing is ever stashed.
- ``pick <name>`` refuses a base name, checks out a branch that exists, and creates a missing one from the into
  branch. A branch the spec has no record of is recorded with one ``branch.created`` (its into branch as base).

Without ``yes`` it writes nothing and switches nothing.
"""

from __future__ import annotations

from pathlib import Path

from crav1_2 import ship_git as sg
from crav1_2 import words as wt
from crav1_2.errors import EngineError
from crav1_2.event_types import BRANCH_NAME
from crav1_2.ids import new_id

USAGE = ("build start-branch <slug> [fix] [new-branch | stay | stop | pick <name>] [headless] [repo <name>] "
         "[yes]")
SPARE = ("agent-tools/",)


def _words(rest: list[str]) -> dict:
    words, out = list(rest), {"fix": False, "headless": False, "choice": None, "pick": None}
    if not words:
        raise EngineError(f"Refused: build start-branch takes the slug first. Words: {USAGE}.")
    out["slug"] = words.pop(0)
    while words:
        word = words.pop(0)
        if word in ("fix", "headless") and not out[word]:
            out[word] = True
        elif word in ("new-branch", "stay", "stop") and out["choice"] is None:
            out["choice"] = word
        elif word == "pick" and out["choice"] is None and words:
            out["choice"], out["pick"] = "pick", words.pop(0)
            if not BRANCH_NAME.fullmatch(out["pick"]) or ".." in out["pick"]:
                raise EngineError(f"Refused: {out['pick']} is not a branch name.")
        else:
            raise EngineError(f"Refused: build start-branch does not take {word} here. Words: {USAGE}.")
    return out


def _local(root: Path) -> list[str]:
    return [line.strip() for line in sg.out(root, "for-each-ref", "--format=%(refname:short)", "refs/heads")
            .splitlines() if line.strip()]


def _ending(slug: str, why: str) -> str:
    return wt.run_next(why, "build", "build-task", slug)


def start_word(project: Path, rest: list[str], name: str | None, yes: bool) -> dict:
    opts = _words(rest)
    slug = opts["slug"]
    state, slice_rec = sg.slice_of(project, slug)
    root, repo_name = sg.code_root(project, name)
    default = sg.default_branch(root, sg.remote(root))
    here = sg.current(root)
    on_release = bool(here) and here.startswith("release/")
    into = here if on_release else sg.into_of(state, slice_rec, default)
    rec = sg.recommended_branch(state, slice_rec)

    def base(branch: str) -> bool:
        return sg.is_base(branch, default, into)

    changed = [path for path in sg.dirty_code(root) if not path.startswith(SPARE)]
    result = {"wrote": False, "slug": slug, "here": here, "into": into, "workers": 0, "dirty": changed}
    done = _ending(slug, "When the branch is right, build the first task:")

    if here and here.startswith("spec/"):
        text = (f"Stopped: {here} is a spec branch. It carries spec work only, so no build worker starts. Spec and "
                f"doc work goes on here; the code goes on a work branch from {into}.\n")
        return {**result, "status": "stopped",
                "text": text, "ending": sg.ending("Make the work branch for the code:", "branch", slug)}
    fix = opts["fix"] or on_release
    if rec and not fix:
        if base(rec["name"]):
            return {**result, "status": "blocked", "reason": f"blocked: branch {rec['name']} is a base branch",
                    "text": f"blocked: branch {rec['name']} is a base branch. No worker starts there.\n",
                    "ending": sg.ending("Make a work branch for the code:", "branch", slug)}
        if rec.get("repo") != repo_name:
            owner = rec.get("repo") or "the project repo"
            return {**result, "status": "blocked", "reason": f"blocked: branch {rec['name']} belongs to {owner}",
                    "text": f"blocked: branch {rec['name']} belongs to {owner}. Build it in that repo.\n",
                    "ending": done}
    target = f"fix/{slug}" if fix else (rec["name"] if rec else f"feat/{slug}")
    local = _local(root)
    if here == target:
        return {**result, "status": "ready", "branch": here,
                "text": f"Building on {here}; it merges into {into}.\n", "ending": done}
    on_base = here is not None and base(here)
    choice = opts["choice"]
    if choice is None:
        if opts["headless"] and on_base:
            return {**result, "status": "stopped", "text": f"Stopped: on base branch {here}. Wrote nothing.\n",
                    "ending": _ending(slug, "Say where the code goes; new-branch takes the first option:")}
        return {**result, "status": "ask", **_card(state, slice_rec, root, here, into, target, local, on_base,
                                                  changed, base), "ending": done}
    if choice == "stop":
        return {**result, "status": "stopped", "text": "Stopped. Wrote nothing and switched nothing.\n",
                "ending": done}
    if choice == "stay":
        if on_base:
            raise EngineError(f"Refused: {here} is a base branch; implementation code is never written there, so "
                              f"there is no stay. Make {target} from {into} instead.")
        if here is None:
            return {**result, "status": "ready", "branch": None,
                    "text": "Staying on the detached head. A commit needs a branch, so make one before it.\n",
                    "ending": done}
        branch = here
    else:
        branch = target if choice == "new-branch" else opts["pick"]
        if base(branch):
            raise EngineError(f"Refused: {branch} is a base branch; implementation code is never written there. "
                              f"Pick a work branch, or make {target} from {into}.")
        if branch.startswith("spec/"):
            raise EngineError(f"Refused: {branch} is a spec branch; it carries spec work only.")
    exists = branch in local
    if branch == here:
        action = None
    elif exists:
        if changed:
            raise EngineError(f"Refused: the work tree has uncommitted changes ({', '.join(changed[:3])}), so there "
                              f"is no checkout of {branch}. Commit them first; the kit never stashes.")
        action = ["switch", branch]
    else:
        if changed and here != into:
            raise EngineError(f"Refused: the work tree has uncommitted changes and the head is not {into}, so "
                              f"{branch} cannot be made from {into} with them. Commit them first; the kit never "
                              "stashes.")
        if into not in local:
            raise EngineError(f"Refused: there is no local {into} branch to make {branch} from.")
        action = ["switch", "-c", branch, into]
    known = {r.get("name") for r in (state.get("branches") or {}).values()
             if slice_rec and r.get("slice") == slice_rec["slice"] and not r.get("deleted")}
    record = branch not in known
    said = []
    if action:
        said.append(("Check out" if exists else "Make") + f" {branch}" + ("" if exists else f" from {into}")
                    + (", carrying the uncommitted changes" if changed and not exists else ""))
    if record:
        said.append(f"record {branch} for {slug} (into {into}) with one branch.created, not committed")
    plan = "; ".join(said) or f"Stay on {branch}; nothing to change"
    if not yes:
        return {**result, "status": "preview", "branch": branch, "record": record,
                "text": f"Would {plan[0].lower() + plan[1:]}. Wrote nothing.\n",
                "ending": _ending(slug, "Say yes to do exactly this; the skill adds yes to the same words:")}
    if action:
        sg.git(root, *action, check=True)
    appended = []
    if record:
        from crav1_2.repo import append_events  # noqa: PLC0415

        slice_id = slice_rec["slice"] if slice_rec else new_id("slice")
        events = []
        if not slice_rec:
            events.append(sg.event("slice.created", {"slice": slice_id, "slug": slug,
                                                     "label": slug.replace("-", " ")}))
        data = {"branch": new_id("branch"), "name": branch, "base": into, "slice": slice_id, "tasks": []}
        if repo_name:
            data["repo"] = repo_name
        events.append(sg.event("branch.created", data))
        append_events(project, events)
        appended = [event["type"] for event in events]
    return {**result, "wrote": bool(action or appended), "status": "ready", "branch": branch, "record": record,
            "appended": appended, "text": f"Did: {plan}.\n", "ending": done}


def _card(state: dict, slice_rec: dict | None, root: Path, here: str | None, into: str, target: str,
          local: list[str], on_base: bool, changed: list[str], base) -> dict:
    """The build card: option 1 makes or checks out the work branch; no stay on a base and no spec branch."""
    exists = target in local
    carry = " It carries your uncommitted changes with git switch -c." if changed and here == into and not exists \
        else ""
    first = (f"Check out {target}", f"Switch to the existing work branch {target}; the code goes there.") if exists \
        else (f"Create {target} from {into}", f"Make the work branch {target} from {into} and switch to it; the "
                                              f"code goes there.{carry}")
    own = [r.get("name") for r in (state.get("branches") or {}).values()
           if slice_rec and r.get("slice") == slice_rec["slice"] and not r.get("deleted")]
    others = [b for b in local if not base(b) and not b.startswith("spec/") and b != target]
    listed = [b for b in own if b in others] + sorted(b for b in others if b not in own)
    options = [{"label": first[0], "word": "new-branch", "does": first[1], "recommended": True},
               {"label": "Use an existing branch", "word": "pick <name>",
                "does": "Type the branch name: the code goes there. A base name is refused; a new name is made from "
                        f"{into}."}]
    if not on_base:
        current = here or "the detached head"
        options.append({"label": f"Stay on {current}", "word": "stay",
                        "does": f"Keep building on {current}; nothing is switched."})
    options.append({"label": "Stop", "word": "stop", "does": "Write nothing and switch nothing."})
    lines = ["Card: Where should the code for this spec go?"]
    for option in options:
        mark = " (Recommended)" if option.get("recommended") else ""
        lines.append(f"- **{option['label']}{mark}** (`{option['word']}`): {option['does']}")
    if listed:
        lines.append("Existing branches: " + ", ".join(listed) + ".")
    if changed and not (here == into):
        lines.append(f"The work tree has uncommitted changes ({', '.join(changed[:3])}): no checkout and no new "
                     "branch until they are committed. The kit never stashes.")
    return {"card": options, "existing": listed, "text": "\n".join(lines) + "\n"}
