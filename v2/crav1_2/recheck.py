"""``recheck``: the repos against the specs (2.0.0-alpha.42, C019, A10 D11).

``recheck [changed-since <ref>] [repo <name>]`` runs the walk's code-check part (the tighten-and-plan flow's
``code-check``: the sections it reads and writes) over every active 2.0 spec, against the committed code of the
kit's own repo or of a code repo beside it. It finds two things:

- code no spec covers: a tracked code file whose path, folder, file name or stem no spec or plan mentions;
- spec claims the code no longer bears out: a path, or a ``name()``, quoted in one of the code-check sections, that
  the code no longer has.

``changed-since <ref>`` limits both to the files changed since that commit (``git diff --name-only <ref>``); a
``name()`` claim is then checked only when its spec also names a changed file.

The findings are numbered and nothing is written. ``keep <n>...`` (or ``keep all``) records the picks, after a yes,
as one ``review.ran`` (check recheck since 2.0.0-alpha.47, target system, agent recheck-repos) and one ``finding.recorded`` each
with ``kind: recheck``, kept. ``dismiss <n|FN-xxxx> why "..."`` is the same record struck with its why: a shown
finding is recorded struck, a kept one is recorded again struck. ``bring-back [<FN-xxxx>...]`` lists the struck
recheck findings and keeps the picks again, as in 2.0.0-alpha.33. A finding already recorded (the same text and
place) is not shown as new again.

It writes no repo note: no ``landscape.md`` and no ``repos.md`` (``repos.md`` stays generated from ``repos.json``),
no spec and no plan. Only the events above, and only after a yes.
"""

from __future__ import annotations

import re
import subprocess
from pathlib import Path

from crav1_2 import ids
from crav1_2 import names as kit_names
from crav1_2.errors import EngineError

FLOW, PART = "tighten-and-plan", "code-check"
CHECK, TARGET, AGENT, KIND = "recheck", "system", "recheck-repos", "recheck"
# The check an earlier log (2.0.0-alpha.42 to .46) wrote for a recheck run, with its agent.
OLD_CHECK = ("carte-blanche", AGENT)


def is_recheck_run(run: dict) -> bool:
    """A ``review.ran`` of recheck-repos: check recheck (2.0.0-alpha.47), or the earlier carte-blanche pair."""
    return run.get("check") == CHECK or (run.get("check"), run.get("agent")) == OLD_CHECK
CAP = 40
GIT_TIMEOUT = 60
USAGE = ('recheck [changed-since <ref>] [keep <n>...|keep all] [dismiss <n|FN-xxxx> why "<why>"] '
         "[bring-back [<FN-xxxx>...]] [yes] [repo <name>]")
CODE_SUFFIXES = {
    ".py", ".js", ".mjs", ".cjs", ".ts", ".tsx", ".jsx", ".go", ".rs", ".java", ".kt", ".kts", ".cs", ".fs", ".rb",
    ".php", ".swift", ".scala", ".c", ".h", ".cc", ".cpp", ".hpp", ".m", ".sh", ".ps1", ".psm1", ".sql", ".vue",
    ".svelte", ".lua", ".pl", ".r", ".dart", ".ex", ".exs", ".erl", ".clj", ".tf", ".bicep",
}
# File stems too common to say a spec covers the file by naming them.
GENERIC = {"main", "index", "app", "init", "__init__", "__main__", "utils", "util", "helpers", "common", "setup",
           "config", "settings", "types", "constants", "base", "core", "models", "mod", "lib"}
TEST_PARTS = {"test", "tests", "__tests__", "testing"}
_TICK = re.compile(r"`([^`\n]{1,200})`")
_CALL = re.compile(r"^(?:[A-Za-z_][A-Za-z0-9_]*\.)*([A-Za-z_][A-Za-z0-9_]*)\(\)$")
_PATH = re.compile(r"^[A-Za-z0-9_.][A-Za-z0-9_./@+-]*$")
_LINE_SUFFIX = re.compile(r":\d+(?:-\d+)?$")
_REF = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._/~^-]{0,200}$")
_HEADING = re.compile(r"^(#{1,2})\s+(.*?)\s*#*\s*$")
_FN = re.compile(r"^FN-[0-9A-HJKMNP-TV-Z]{4}$")


# The code-check part --------------------------------------------------------------------------------------------


def claim_sections() -> dict[str, dict]:
    """The sections the code-check part reads and writes, by file kind: ``{kind: {"path", "sections", "aliases"}}``."""
    from crav1_2 import flows  # noqa: PLC0415

    flow = flows.load_clean(FLOW)
    part = next(item for item in flow["parts"] if item["id"] == PART)
    out: dict[str, dict] = {}
    for ref in list(part["reads"]) + list(part["writes"]):
        spec = flow["files"].get(ref["kind"]) or {}
        if not spec.get("path"):
            continue
        row = out.setdefault(ref["kind"], {"path": spec["path"], "sections": set(),
                                           "aliases": dict(spec.get("aliases") or {})})
        row["sections"].add(ref["target"])
    return out


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", str(text or "").lower()).strip("-")


def _in_sections(text: str, wanted: set[str], aliases: dict[str, str]):
    """(line number, line) of every line inside a wanted ``##`` section, outside code fences."""
    current, fence = None, ""
    for number, line in enumerate(text.splitlines(), 1):
        mark = line.lstrip()[:3]
        if mark in ("```", "~~~"):
            fence = "" if fence == mark else (fence or mark)
            continue
        if fence:
            continue
        heading = _HEADING.match(line)
        if heading:
            key = _slug(heading.group(2))
            current = aliases.get(key, key) if len(heading.group(1)) == 2 else None
            continue
        if current in wanted:
            yield number, line


def _kit_path(token: str) -> bool:
    return any(token == root or token.startswith(root + "/")
               for root in (kit_names.CONTENT_ROOT, kit_names.PROJECT_DIR, kit_names.NEW_PROJECT_DIR))


def claim_of(token: str) -> tuple[str, str] | None:
    """A quoted token as a claim about code: ("path", path) or ("name", name), or None."""
    token = token.strip()
    called = _CALL.fullmatch(token)
    if called:
        return "name", called.group(1)
    if "://" in token or " " in token or token.startswith(("-", ".")) and "/" not in token:
        return None
    token = _LINE_SUFFIX.sub("", token.removeprefix("./")).rstrip("/")
    if not token or not _PATH.fullmatch(token) or _kit_path(token) or ".." in token.split("/"):
        return None
    if "/" in token or re.search(r"\.[A-Za-z][A-Za-z0-9]{0,5}$", token):
        return "path", token
    return None


def active_specs(project: Path, state: dict) -> list[str]:
    from crav1_2 import spec_lifecycle  # noqa: PLC0415
    from crav1_2 import view_model as vm  # noqa: PLC0415
    from crav1_2.paths import spec_rel  # noqa: PLC0415

    return [slug for slug in sorted(vm.slices_by_slug(state))
            if spec_lifecycle.is_active(state, slug) and (project / spec_rel(slug)).is_file()]


def spec_texts(project: Path, slugs: list[str]) -> list[tuple[str, str, str, str]]:
    """(slug, file kind, project path, text) of each spec's files the code-check part names."""
    from crav1_2.paths import spec_rel  # noqa: PLC0415

    out = []
    files = claim_sections()
    for slug in slugs:
        for kind in ("spec", "plan"):
            if kind not in files:
                continue
            rel = spec_rel(slug, files[kind]["path"])
            path = project / rel
            if path.is_file() and not path.is_symlink():
                out.append((slug, kind, rel, path.read_text(encoding="utf-8", errors="replace")))
    return out


def claims(texts: list[tuple[str, str, str, str]]) -> list[dict]:
    files = claim_sections()
    out = []
    for slug, kind, rel, text in texts:
        wanted, aliases = files[kind]["sections"], files[kind]["aliases"]
        for number, line in _in_sections(text, wanted, aliases):
            for token in _TICK.findall(line):
                found = claim_of(token)
                if found:
                    out.append({"spec": slug, "where": f"{rel}:{number}", "kind": found[0], "token": found[1]})
    return out


# The code ------------------------------------------------------------------------------------------------------


def _git(root: Path, *args: str) -> tuple[int, str]:
    try:
        done = subprocess.run(["git", "-C", str(root), *args], capture_output=True, timeout=GIT_TIMEOUT, check=False,
                              stdin=subprocess.DEVNULL)
    except (OSError, subprocess.SubprocessError):
        return 1, ""
    return done.returncode, done.stdout.decode("utf-8", "replace")


def tracked(root: Path, excludes: list[str]) -> list[str]:
    code, text = _git(root, "ls-files", "-z", "--", ".", *excludes)
    return sorted(path for path in text.split("\0") if path) if code == 0 else []


def changed_since(root: Path, ref: str, excludes: list[str]) -> set[str]:
    if not _REF.fullmatch(ref) or ".." in ref:
        raise EngineError(f"Refused: {ref} is not a ref; changed-since takes a commit, a tag or a branch.")
    code, _text = _git(root, "rev-parse", "--verify", "-q", f"{ref}^{{commit}}")
    if code != 0:
        raise EngineError(f"Refused: {ref} is not a commit in this repo; changed-since takes a commit, a tag or a "
                          "branch.")
    code, text = _git(root, "diff", "--name-only", "-z", ref, "--", ".", *excludes)
    return {path for path in text.split("\0") if path} if code == 0 else set()


def is_code(path: str) -> bool:
    parts = path.split("/")
    name = parts[-1]
    if any(part.startswith(".") for part in parts) or any(part.lower() in TEST_PARTS for part in parts[:-1]):
        return False
    low = name.lower()
    if low.startswith("test_") or ".test." in low or ".spec." in low or re.search(r"_test\.[a-z]+$", low):
        return False
    return Path(low).suffix in CODE_SUFFIXES


def covered(path: str, blob: str) -> bool:
    """A spec or plan mentions the file: its path, a folder it is in, its file name, or a stem that is not
    generic, as a whole word."""
    low = path.lower()
    if re.search(rf"(?<![\w/.-]){re.escape(low)}(?![\w-])", blob):
        return True
    parts = low.split("/")
    for depth in range(1, len(parts)):
        # A folder named on its own (``src/feed/``), not as the start of a longer path.
        folder = "/".join(parts[:depth]) + "/"
        if re.search(rf"(?<![\w/.-]){re.escape(folder)}(?![\w.-])", blob):
            return True
    name = parts[-1]
    stem = name.rsplit(".", 1)[0]
    if re.search(rf"(?<![\w/.-]){re.escape(name)}(?![\w-])", blob):
        return True
    if len(stem) >= 4 and stem not in GENERIC:
        spaced = stem.replace("_", " ").replace("-", " ")
        return any(re.search(rf"(?<![\w-]){re.escape(form)}(?![\w-])", blob) for form in {stem, spaced})
    return False


def _exists(token: str, files: list[str]) -> bool:
    return token in files or any(path.startswith(token + "/") for path in files)


def _named_in_code(root: Path, name: str, excludes: list[str]) -> bool:
    code, text = _git(root, "grep", "-q", "-I", "-F", "-w", "-e", name, "--", ".", *excludes)
    return code == 0


# The findings --------------------------------------------------------------------------------------------------


def scan(project: Path, state: dict, repo_name: str | None, since: str | None) -> dict:
    """Every finding of one recheck, in a stable order: stale claims first (by spec and line), then uncovered code
    (by path). Reads only."""
    from crav1_2.known import code_place  # noqa: PLC0415  the same code place as the shared read

    root, excludes, why = code_place(project, repo_name)
    if root is None:
        raise EngineError(f"Refused: {why}")
    slugs = active_specs(project, state)
    texts = spec_texts(project, slugs)
    files = tracked(root, excludes)
    scope = changed_since(root, since, excludes) if since else None
    in_repo = f" in {repo_name}" if repo_name else ""
    prefix = f"{repo_name}:" if repo_name else ""
    rows = []
    found = claims(texts)
    specs_touching = {row["spec"] for row in found if row["kind"] == "path" and scope is not None
                      and any(path == row["token"] or path.startswith(row["token"] + "/") for path in scope)}
    for row in found:
        if row["kind"] == "path":
            if scope is not None and not any(path == row["token"] or path.startswith(row["token"] + "/")
                                             for path in scope):
                continue
            if not _exists(row["token"], files):
                rows.append({"severity": "major", "where": row["where"], "spec": row["spec"], "what": "claim",
                             "text": f"The {row['spec']} spec names `{row['token']}`, which the code{in_repo} no "
                                     "longer has."})
        else:
            if scope is not None and row["spec"] not in specs_touching:
                continue
            if not _named_in_code(root, row["token"], excludes):
                rows.append({"severity": "major", "where": row["where"], "spec": row["spec"], "what": "claim",
                             "text": f"The {row['spec']} spec names `{row['token']}()`, which no code{in_repo} "
                                     "defines or calls any more."})
    blob = "\n".join(text for _slug, _kind, _rel, text in texts).lower()
    for path in files:
        if scope is not None and path not in scope:
            continue
        if is_code(path) and not covered(path, blob):
            rows.append({"severity": "minor", "where": f"{prefix}{path}", "what": "uncovered",
                         "text": f"`{path}` is code{in_repo} that no spec covers."})
    return {"rows": rows, "specs": slugs, "files": len(files), "scope": None if scope is None else sorted(scope),
            "root": root}


def recheck_findings(state: dict) -> list[dict]:
    return sorted((rec for rec in (state.get("findings") or {}).values()
                   if rec.get("kind") == KIND and not rec.get("missing")),
                  key=lambda rec: (rec.get("first_at") or "", rec.get("position", 0), rec["finding"]))


def split(rows: list[dict], state: dict) -> tuple[list[dict], list[tuple[dict, dict]], int]:
    """The new findings, the ones kept already (row, record), and how many were dismissed already."""
    recorded = {(rec.get("text"), rec.get("where") or None): rec for rec in recheck_findings(state)}
    new, kept, struck = [], [], 0
    for row in rows:
        rec = recorded.get((row["text"], row.get("where") or None))
        if rec is None:
            new.append(row)
        elif rec.get("state") == "struck":
            struck += 1
        else:
            kept.append((row, rec))
    return new, kept, struck


def _numbered(rows: list[dict]) -> list[str]:
    return [f"{number}. [{row['severity']}] {row['text']} ({row['where']})" for number, row in enumerate(rows, 1)]


# The words -----------------------------------------------------------------------------------------------------


def _parse(words: list[str]) -> dict:
    from crav1_2.spec_lifecycle import take_why  # noqa: PLC0415

    words, why = take_why(list(words))
    yes = bool(words) and words[-1] == "yes"
    if yes:
        words = words[:-1]
    out = {"since": None, "mode": "show", "picks": [], "why": why, "yes": yes}
    index = 0
    while index < len(words):
        word = words[index]
        if word == "changed-since":
            if index + 1 >= len(words) or out["since"]:
                raise EngineError("Refused: changed-since takes one ref, as in `changed-since main`.")
            out["since"] = words[index + 1]
            index += 2
            continue
        if word in ("keep", "dismiss", "bring-back"):
            if out["mode"] != "show":
                raise EngineError("Refused: say one of keep, dismiss or bring-back.")
            out["mode"] = word
        elif out["mode"] != "show":
            out["picks"].append(word)
        else:
            raise EngineError(f"Refused: recheck does not take {word}. Words: {USAGE}.")
        index += 1
    if why and out["mode"] != "dismiss":
        raise EngineError('Refused: why goes with dismiss, as in `dismiss 2 why "Generated code"`.')
    if out["mode"] == "dismiss" and (len(out["picks"]) != 1 or not why):
        raise EngineError('Refused: dismiss takes one finding and why, as in `dismiss 2 why "Generated code"`.')
    if out["mode"] == "keep" and not out["picks"]:
        raise EngineError("Refused: keep takes the numbers of the findings to keep, or all.")
    if yes and out["mode"] == "show":
        raise EngineError("Refused: yes goes with keep, dismiss or bring-back.")
    return out


def _args(repo_name: str | None, since: str | None) -> list[str]:
    return ([repo_name] if repo_name else []) + (["changed-since", since] if since else [])


def _next(why: str, *args: str) -> str:
    from crav1_2 import words as wt  # noqa: PLC0415

    return wt.run_next(why, "what-do-we-know", "recheck-repos", *args)


def _picked(new: list[dict], picks: list[str]) -> list[dict]:
    if picks == ["all"]:
        return list(new)
    chosen = []
    for pick in picks:
        if not pick.isdigit() or not 1 <= int(pick) <= len(new):
            raise EngineError(f"Refused: {pick} is not the number of a new finding (1 to {len(new)}).")
        row = new[int(pick) - 1]
        if row not in chosen:
            chosen.append(row)
    return chosen


def _record(project: Path, rows: list[dict], state_word: str, why: str | None = None) -> list[str]:
    from crav1_2.critique import _event  # noqa: PLC0415
    from crav1_2.repo import append_events  # noqa: PLC0415

    review = ids.new_id("review")
    events = [_event("review.ran", {"review": review, "check": CHECK, "target": TARGET, "agent": AGENT})]
    handles = []
    for row in rows:
        finding = ids.new_id("finding")
        handles.append(ids.handle(finding))
        data = {"finding": finding, "review": review, "severity": row["severity"], "text": row["text"],
                "where": row["where"], "state": state_word, "kind": KIND}
        if why:
            data["why"] = why
        events.append(_event("finding.recorded", data))
    append_events(project, events)
    return handles


def _find(state: dict, word: str) -> dict:
    from crav1_2.critique import _find as find_finding  # noqa: PLC0415

    rec = find_finding(state, word)
    if rec.get("kind") != KIND:
        raise EngineError(f"Refused: {ids.handle(rec['finding'])} is not a recheck finding; strike it with its own "
                          "review word.")
    return rec


def recheck(project: Path, words: list[str], repo_name: str | None = None) -> dict:
    from crav1_2.critique import _again  # noqa: PLC0415  the alpha.33 record again, struck or kept
    from crav1_2.repo import append_events, require_init, show_state  # noqa: PLC0415

    require_init(project)
    asked = _parse(words)
    state = show_state(project)
    mode, yes, since = asked["mode"], asked["yes"], asked["since"]
    args = _args(repo_name, since)
    if mode == "bring-back":
        struck = [rec for rec in recheck_findings(state) if rec.get("state") == "struck"]
        if not asked["picks"]:
            lines = [f"Dismissed recheck findings ({len(struck)}):"] if struck else ["No dismissed recheck finding."]
            lines += [f"- {ids.handle(rec['finding'])} [{rec['severity']}] {rec['text']} (dismissed: {rec.get('why')})"
                      for rec in struck]
            out = {"wrote": False, "struck": [ids.handle(rec["finding"]) for rec in struck],
                   "text": "\n".join(lines) + "\nWrote nothing.\n"}
            if struck:
                out["ending"] = _next("Pick the ones to keep again; type their handles after bring-back:",
                                      "bring-back", ids.handle(struck[0]["finding"]))
            return out
        chosen = []
        for word in asked["picks"]:
            rec = _find(state, word)
            if rec.get("state") != "struck":
                raise EngineError(f"Refused: {ids.handle(rec['finding'])} is not dismissed.")
            if rec not in chosen:
                chosen.append(rec)
        what = "".join(f"- {ids.handle(rec['finding'])} [{rec['severity']}] {rec['text']}\n" for rec in chosen)
        handles = [ids.handle(rec["finding"]) for rec in chosen]
        if not yes:
            return {"wrote": False, "picked": handles,
                    "text": f"Would keep again ({len(chosen)}), appending finding.recorded (kept) for each:\n{what}"
                            "Wrote nothing.\n",
                    "ending": _next("Say yes to keep them again; the skill adds yes to the same words:",
                                    "bring-back", *handles)}
        append_events(project, [_again(rec, "kept", None) for rec in chosen])
        return {"wrote": True, "picked": handles, "appended": ["finding.recorded"] * len(chosen),
                "text": f"Kept again ({len(chosen)}):\n{what}", "ending": "Run next: nothing needed now.\n"}
    if mode == "dismiss" and _FN.fullmatch(asked["picks"][0].upper()):
        rec = _find(state, asked["picks"][0])
        handle = ids.handle(rec["finding"])
        if rec.get("state") == "struck":
            raise EngineError(f"Refused: {handle} is dismissed already. Bring it back with bring-back.")
        what = f"dismiss {handle} [{rec['severity']}] {rec['text']}, because: {asked['why']}."
        if not yes:
            return {"wrote": False, "finding": rec["finding"],
                    "text": f"Would {what} append finding.recorded (struck).\nWrote nothing.\n",
                    "ending": _next("Say yes to dismiss it; the skill adds yes to the same words:", "dismiss",
                                    handle, f'why "{asked["why"]}"')}
        append_events(project, [_again(rec, "struck", asked["why"])])
        return {"wrote": True, "finding": rec["finding"], "appended": ["finding.recorded"],
                "text": f"Did: {what} Appended finding.recorded (struck).\n",
                "ending": _next("A dismissed finding comes back with bring-back:", "bring-back")}
    found = scan(project, state, repo_name, since)
    new, kept, struck = split(found["rows"], state)
    shown = new[:CAP]
    scope = (f"the {len(found['scope'])} file{'s' if len(found['scope']) != 1 else ''} changed since {since}"
             if since else f"{found['files']} tracked file{'s' if found['files'] != 1 else ''}")
    head = (f"Recheck of {scope}" + (f" in {repo_name}" if repo_name else "") + f" against {len(found['specs'])} "
            f"spec{'s' if len(found['specs']) != 1 else ''}, through the code-check part.")
    if mode == "show":
        lines = [head, ""]
        lines += (_numbered(shown) if shown else ["No new finding: the code and the specs agree."])
        if len(new) > CAP:
            lines.append(f"…and {len(new) - CAP} more; narrow with changed-since.")
        if kept:
            lines += ["", "Kept already:"] + [f"- {ids.handle(rec['finding'])} {row['text']} ({row['where']})"
                                              for row, rec in kept]
        if struck:
            lines += ["", f"{struck} dismissed earlier; bring-back lists them."]
        lines += ["", "Wrote nothing: no repo note, no spec and no plan."]
        out = {"wrote": False, "findings": shown, "kept": [ids.handle(rec["finding"]) for _row, rec in kept],
               "struck": struck, "specs": found["specs"], "scope": found["scope"], "text": "\n".join(lines) + "\n"}
        out["ending"] = (_next('Keep the findings that hold: type their numbers after keep, or dismiss one with why '
                               '"...":', *args, "keep", "1") if shown else "Run next: nothing needed now.\n")
        return out
    chosen = _picked(shown, asked["picks"])
    state_word = "kept" if mode == "keep" else "struck"
    listed = "\n".join(_numbered(chosen)) + "\n"
    if not yes:
        verb = "keep" if mode == "keep" else f"dismiss, because: {asked['why']},"
        return {"wrote": False, "findings": chosen,
                "text": f"{head}\nWould {verb} {len(chosen)} finding{'s' if len(chosen) != 1 else ''} (review.ran, "
                        f"finding.recorded kind recheck, {state_word}):\n{listed}Wrote nothing.\n",
                "ending": _next("Say yes to record exactly these; the skill adds yes to the same words:", *args, mode,
                                *asked["picks"], *([f'why "{asked["why"]}"'] if asked["why"] else []))}
    handles = _record(project, chosen, state_word, asked["why"])
    done = "Kept" if mode == "keep" else "Dismissed"
    return {"wrote": True, "handles": handles, "findings": chosen,
            "appended": ["review.ran"] + ["finding.recorded"] * len(chosen),
            "text": f"{done} {len(chosen)} finding{'s' if len(chosen) != 1 else ''} (kind recheck):\n"
                    + "".join(f"- {handle} {line.split('. ', 1)[1]}\n" for handle, line in
                              zip(handles, _numbered(chosen)))
                    + "No repo note was written: repos.md stays generated from the repo record.\n",
            "ending": (_next("A kept finding is fixed in the spec or in the code; dismiss one with why:", "dismiss",
                             handles[0], 'why "..."') if mode == "keep" else
                       _next("A dismissed finding comes back with bring-back:", "bring-back"))}


def recheck_word(project, args: list[str]) -> dict:
    """``recheck ...`` (2.0.0-alpha.42)."""
    from crav1_2.ship_git import take_repo  # noqa: PLC0415

    rest, name = take_repo(list(args))
    return recheck(Path(project), rest, name)
