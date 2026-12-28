"""``ship release``: the release pull request from one long-lived branch into the next (2.0.0-alpha.24, decision K).

``ship release [<source>] [into <target>] [repo <name>] [draft] [yes]`` is about branches, not a slice, so it
takes no slug. From 2.0.0-alpha.30 the pair comes from the folded promotion lines (``promotion.lined``, written by
``env map``, the map-cicd word) of the repo: the release source is the branch of the environment just below the
last one, the target the branch of the last one (``develop`` into ``main``). Environments rank by their name (dev,
test, stage, pre-prod, prod) when every name says one, else by the stage order. Patterns, tag lines and unresolved
values are not release pairs. With no lines it says to run map-cicd first; with no single pair, it asks one plain
question; either way it writes nothing unless the words name both branches.

Without ``yes`` it prints the source, the target, the commits and the recorded pull requests that would go in,
the title and the body, and writes nothing (no host call). With ``yes`` it finds an open pull request from the
source (one rule, ``host_write.find_pr``), checks its base, and updates it or opens one: never a duplicate. The
body comes from the record: the pull requests merged into the source since the target last moved, matched to the
merge commits ``git log <target>..<source> --merges`` shows, and the tasks they carried. Appends ``pr.opened`` with
``release: true`` once per pull request, and ``branch.created`` for the source when it has no record yet.
"""

from __future__ import annotations

from pathlib import Path

from crav1_2 import host_write
from crav1_2 import words as wt
from crav1_2 import ship_git as sg
from crav1_2 import view_model as vm
from crav1_2.env import ENV_WORDS
from crav1_2.errors import EngineError
from crav1_2.event_types import BRANCH_NAME
from crav1_2.ids import new_id

QUESTION = "Which branch is released into which? Say `ship release <source> into <target>`."
NO_LINES = ("There are no promotion lines for this repo yet, so the release pair is not known. Map the pipelines "
            "first, or name both branches: `ship release <source> into <target>`.")
# The environment chain: dev < test < stage, uat, qa < pre-prod < prod. Each step's words and aliases come from the
# one word table (``ENV_WORDS`` in env.py), so the rank and the guard read every shared word alike; qa is a release
# step only, not an environment word of the read. A name the guard calls production (prod, production, prd, live)
# ranks last; the pair `pre` then `prod` is pre-prod, as in the guard.
STEPS = {"dev": 0, "test": 1, "stage": 2, "uat": 2, "pre-prod": 3}
RANK = {alias: STEPS[word] for word, aliases in ENV_WORDS.items() if word in STEPS for alias in aliases} | {"qa": 2}
USAGE = "ship release [<source>] [into <target>] [draft], then optional repo <name> and yes"


def _words(rest: list[str]) -> tuple[str | None, str | None, bool]:
    source, target, draft = None, None, False
    words = list(rest)
    if "draft" in words:
        words.remove("draft")
        draft = True
    if "into" in words:
        at = words.index("into")
        if at + 1 >= len(words):
            raise EngineError(f"Refused: into takes the target branch. Words: {USAGE}.")
        target = words[at + 1]
        words = words[:at] + words[at + 2:]
    if len(words) > 1:
        raise EngineError(f"Refused: ship release takes one source branch. Words: {USAGE}.")
    source = words[0] if words else None
    for name in (source, target):
        if name is not None and (not BRANCH_NAME.fullmatch(name) or ".." in name):
            raise EngineError(f"Refused: {name} is not a branch name.")
    return source, target, draft


def name_rank(env: str) -> int | None:
    """The rank an environment's name says, by whole-word token; None when no token names a step of the chain.
    Production is the guard's own verdict (C126), so the two agree on every name: ``pre-prod`` is pre-prod, and
    ``pre-production`` and ``prod-pre`` are production. The other steps' words come from the same table (``RANK``)."""
    from crav1_2.env import is_production, says_pre_prod, tokens  # noqa: PLC0415  the guard's own rule

    if is_production(env):
        return 4
    found = [RANK[word] for word in tokens(env) if word in RANK]
    if says_pre_prod(env):
        found.append(RANK["preprod"])
    return max(found) if found else None


def usable(line: dict) -> bool:
    """A line that can give a release pair: a plain branch, no pattern, no tag line, nothing unresolved."""
    branch = line.get("branch") or ""
    return (not line.get("unresolved") and "*" not in branch and not branch.startswith("tag ")
            and bool(BRANCH_NAME.fullmatch(branch)) and ".." not in branch)


def promotion_pair(state: dict, repo_name: str | None) -> tuple[tuple[str, str] | None, bool]:
    """((source, target) or None, whether the repo has any promotion line) from the folded lines.

    The same rank rule as before: the branch of the environment just below the last is released into the last
    one's branch. Environments rank by name when every usable line's name says a step, else by the stage order.
    """
    from crav1_2.env import lines_of  # noqa: PLC0415

    lines = lines_of(state, repo_name)
    rows = [line for line in lines if usable(line)]
    by_name = all(name_rank(line["env"]) is not None for line in rows)
    by_env: dict[tuple, set[str]] = {}
    for line in rows:
        key = (name_rank(line["env"]), line["order"]) if by_name else (line["order"],)
        by_env.setdefault(key, set()).add(line["branch"])
    if len(by_env) < 2:
        return None, bool(lines)
    ranks = sorted(by_env)
    last, below = by_env[ranks[-1]], by_env[ranks[-2]]
    if len(last) != 1 or len(below) != 1 or last == below:
        return None, True
    return (next(iter(below)), next(iter(last))), True


def _ref(root: Path, remote_name: str | None, branch: str) -> str | None:
    """The ref the release reads for a branch: the remote one when it exists, else the local one."""
    for ref in ((f"refs/remotes/{remote_name}/{branch}",) if remote_name else ()) + (f"refs/heads/{branch}",):
        if sg.out(root, "rev-parse", "--verify", "-q", ref):
            return ref
    return None


def _ending(text: str, words: str) -> str:
    skill, word = sg.SKILL_WORDS["release"]
    return wt.run_next(text, skill, word, words)


def record(state: dict, root: Path, repo_name: str | None, source_ref: str, target_ref: str) -> dict:
    """The merged pull requests and tasks the release carries, from the log and git."""
    commits = sg.out(root, "log", "--format=%H", f"{target_ref}..{source_ref}").split()
    merges = []
    for line in sg.out(root, "log", "--merges", "--format=%H%x09%s", f"{target_ref}..{source_ref}").splitlines():
        sha, _, subject = line.partition("\t")
        merges.append((sha, subject))
    branches = state.get("branches") or {}
    handles = vm.task_handles(state)
    prs, matched = [], set()
    for rec in sorted((state.get("prs") or {}).values(), key=lambda rec: (rec.get("at", ""), rec["pr"])):
        merged = (rec.get("merged") or {}).get("commit")
        if rec.get("repo") != repo_name or rec.get("release") or not merged:
            continue
        hit = next((sha for sha in commits if sha.startswith(merged) or merged.startswith(sha)), None)
        if not hit:
            continue
        matched.add(hit)
        branch = branches.get(rec.get("branch")) or {}
        tasks = [task for task in branch.get("tasks") or [] if task in (state.get("tasks") or {})]
        prs.append({"number": rec["number"], "branch": branch.get("name") or "?", "slice": branch.get("slice"),
                    "tasks": tasks, "handles": [handles.get(task, task) for task in tasks], "commit": hit})
    loose = [(sha, subject) for sha, subject in merges if sha not in matched]
    tasks = []
    for pr in prs:
        tasks.extend(task for task in pr["tasks"] if task not in tasks)
    return {"commits": commits, "prs": prs, "loose": loose, "tasks": tasks}


def body(state: dict, found: dict) -> str:
    """The release body (2.0.0-alpha.28: plain; no task handles, no kit words): the pull requests that go in, what
    each feature changes by its plain label, and the merges with nothing recorded. A pull request is named by its
    number and its feature's plain label, never its branch (2.0.0-alpha.47: a spec/<slug> branch is a kit word)."""
    lines = ["Pull requests merged into the source since the target last moved:"]
    lines += [f"- #{pr['number']} {vm.label(state, pr['slice']) if pr.get('slice') else 'a change with no feature'}"
              for pr in found["prs"]] or ["- none recorded"]
    lines += ["", "What changes:"]
    lines += [f"- {vm.label(state, task)}" for task in found["tasks"]] or ["- none recorded"]
    if found["loose"]:
        lines += ["", "Merges with nothing recorded:"]
        lines += [f"- {sha[:12]} {subject}" for sha, subject in found["loose"]]
    return "\n".join(lines) + "\n"


def release_word(project: Path, rest: list[str], name: str | None, yes: bool) -> dict:
    from crav1_2.repo import append_events, require_init, show_state  # noqa: PLC0415

    source, target, draft = _words(rest)
    require_init(project)
    state = show_state(project)
    root, repo_name = sg.code_root(project, name)
    pair, has_lines = promotion_pair(state, repo_name)
    notes = []
    if source is None or target is None:
        if not has_lines:
            ending = wt.run_next("Map which branch each pipeline takes to which environment:", "add-to-sot",
                                 "map-cicd")
            return {"wrote": False, "question": QUESTION, "map_first": True, "text": NO_LINES + " Wrote nothing.\n",
                    "ending": ending}
        if pair is None or (source and source != pair[0]) or (target and target != pair[1]):
            return {"wrote": False, "question": QUESTION, "text": QUESTION + " Wrote nothing.\n",
                    "ending": _ending("Name both branches:", "<source> into <target>")}
        source, target = pair
    elif pair and pair != (source, target):
        notes.append(f"Note: the promotion lines give {pair[0]} into {pair[1]}; you named {source} into {target}.")
    if source == target:
        raise EngineError(f"Refused: {source} is both the source and the target. Name two branches.")
    remote_name = sg.remote(root)
    refs = {branch: _ref(root, remote_name, branch) for branch in (source, target)}
    missing = [branch for branch, ref in refs.items() if ref is None]
    if missing:
        raise EngineError(f"Refused: there is no branch {' or '.join(missing)} here. Fetch it, or name another: "
                          f"`ship release <source> into <target>`.")
    found = record(state, root, repo_name, refs[source], refs[target])
    if not found["commits"]:
        raise EngineError(f"Refused: {source} has nothing {target} lacks, so there is nothing to release.")
    branch_rec = sg.branch_record(state, source, repo_name)
    if branch_rec is None and not found["prs"]:
        raise EngineError(f"Refused: the log records no pull request merged into {source}; a release pull request "
                          "needs at least one recorded merge. Merge work through `ship merge <slug>` first.")
    title = f"Release {source} into {target}"
    text_body = body(state, found)
    from crav1_2.review_post import check_plain  # noqa: PLC0415  the shared posted-text check (2.0.0-alpha.28)

    check_plain(title, "the release pull request title")
    check_plain(text_body, "the release pull request body")
    where = f" in repo {repo_name}" if repo_name else ""
    appends = ([] if branch_rec else ["branch.created"]) + ["pr.opened (release: true, once per pull request)"]
    lines = [f"Release {source} into {target}{where}: {len(found['commits'])} commit"
             f"{'s' if len(found['commits']) != 1 else ''}, {len(found['prs'])} recorded pull request"
             f"{'s' if len(found['prs']) != 1 else ''}.", *notes, f"Title: {title}", "Body:",
             *("    " + line for line in text_body.rstrip("\n").split("\n"))]
    if not yes:
        return {"wrote": False, "source": source, "target": target, "title": title, "body": text_body,
                "commits": found["commits"], "prs": [pr["number"] for pr in found["prs"]],
                "text": "\n".join(lines) + f"\nWould open a {'draft ' if draft else ''}pull request from {source} "
                        f"into {target}, or update the open one, and append {', '.join(appends)}. Wrote nothing.\n",
                "ending": _ending("Say yes to do exactly this; the skill adds yes to the same words:",
                                  f"{source} into {target}")}
    if remote_name is None:
        raise EngineError("Refused: the repo has no remote, so there is no host for a pull request.")
    heads = sg.git(root, "ls-remote", "--heads", remote_name, timeout=sg.NET_TIMEOUT)
    if heads.returncode != 0:
        raise EngineError(f"Refused: the remote {remote_name} could not be read ({sg._first(heads.stderr)}).")
    on_remote = {line.split()[1][len("refs/heads/"):] for line in heads.stdout.splitlines() if len(line.split()) == 2}
    gone = [branch for branch in (source, target) if branch not in on_remote]
    if gone:
        raise EngineError(f"Refused: {remote_name} has no branch {' or '.join(gone)}. Push it first; nothing was "
                          "opened or recorded.")
    from crav1_2.ship_pr import _unreachable  # noqa: PLC0415

    open_pr = host_write.find_pr(root, source)
    if not open_pr.get("ok"):
        raise _unreachable(open_pr, "Nothing was opened or recorded.")
    if open_pr["found"] and open_pr.get("base") and open_pr["base"] != target:
        raise EngineError(f"Refused: the open pull request {open_pr['number']} from {source} goes into "
                          f"{open_pr['base']}, not {target}. Nothing was opened or recorded.")
    done = host_write.open_or_update(root, source, target, title, text_body, draft)
    if not done.get("ok"):
        raise _unreachable(done, "Nothing was opened or recorded.")
    events = []
    branch_id = branch_rec["branch"] if branch_rec else new_id("branch")
    if not branch_rec:
        data = {"branch": branch_id, "name": source, "base": target, "slice": found["prs"][-1]["slice"],
                "tasks": found["tasks"]}
        if repo_name:
            data["repo"] = repo_name
        events.append(sg.event("branch.created", data))
    known = [rec for rec in (state.get("prs") or {}).values()
             if rec.get("branch") == branch_id and rec.get("number") == done["number"]]
    if not known:
        data = {"pr": new_id("pr"), "number": done["number"], "branch": branch_id, "into": target, "release": True}
        if repo_name:
            data["repo"] = repo_name
        events.append(sg.event("pr.opened", data))
    if events:
        append_events(project, events, host_root=root)
    appended = [event["type"] for event in events]
    link = f" {done['url']}" if done.get("url") else ""
    return {"wrote": True, "action": done["action"], "number": done["number"], "url": done.get("url"),
            "source": source, "target": target, "appended": appended,
            "text": f"{done['action'].capitalize()} release pull request {done['number']}{link} from {source} into "
                    f"{target}{where}. Appended {', '.join(appended) if appended else 'nothing new'}.\n",
            "ending": _ending("Merge it on the host when every check is green; after more merges, the same words "
                              "update its body:", f"{source} into {target}")}
