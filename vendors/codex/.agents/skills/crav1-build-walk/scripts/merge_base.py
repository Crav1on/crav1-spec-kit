#!/usr/bin/env python3
"""Merge the base into a work branch, run the plan's checks, push (1.218.0).

    merge_base.py plan --root <spec folder> --branch <work branch> --code-repo <checkout> [--base <base>]
    merge_base.py run  --root <spec folder> --branch <work branch> --code-repo <checkout> [--base <base>]
                       [--skip-checks] --yes

`/crav1-build-walk merge-base <branch>`. One yes covers the whole step.

`plan` is read-only apart from a fetch: it lists the commits the base has
that the branch lacks (each by its subject, with the short hash at the end),
the checks the plan's `Checks:` line names, and the one card.

`run --yes` merges the base into the branch with a merge commit (`git merge
--no-ff`, never a rebase), runs the checks (default on; `--skip-checks` opts
out), stops before the push when a check fails and says what broke, pushes
the branch (a plain push, never a force push), records the `merge-base` step
in build-progress/<branch>.md, and says which branch the checkout is on. When
the run started on another branch, it offers to switch back.

A dirty checkout, a merge conflict (the merge is aborted), or a failed check
is a stop. The plan's `Checks:` line is `Checks: <command>[; in: <folder>]
[; setup: <notes>]`, written by /crav1-plan-from-spec. JSON on stdout; exit
0 for every answer, 2 for a usage error.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import re
import subprocess
import sys
from pathlib import Path

sys.dont_write_bytecode = True

CHECKS_LINE = re.compile(r"^Checks:\s*(?P<body>.+?)\s*$", re.M)
DEFAULT_BASE = "develop"


def _utf8_stdout() -> None:
    reconfigure = getattr(sys.stdout, "reconfigure", None)
    if callable(reconfigure):
        try:
            reconfigure(encoding="utf-8")
        except (OSError, ValueError):
            pass


def emit(payload: dict, status: int = 0) -> int:
    _utf8_stdout()
    print(json.dumps(payload, indent=2, ensure_ascii=False))
    return status


def _walk():
    path = Path(__file__).resolve().parent / "build_walk.py"
    spec = importlib.util.spec_from_file_location("build_walk_for_merge_base", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def git(repo: Path, *args: str, timeout: int = 120) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True,
                          encoding="utf-8", errors="replace", timeout=timeout)


def plan_checks(root: Path) -> dict | None:
    """The plan's `Checks:` line: command, where it runs, setup notes. None when absent."""
    plan = Path(root) / "plan.md"
    if not plan.is_file():
        return None
    match = CHECKS_LINE.search(plan.read_text(encoding="utf-8"))
    if not match:
        return None
    parts = [part.strip() for part in match.group("body").split(";") if part.strip()]
    command = parts[0].strip("`").strip() if parts else ""
    where, setup = "", ""
    for part in parts[1:]:
        low = part.lower()
        if low.startswith("in:"):
            where = part[3:].strip().strip("`")
        elif low.startswith("setup:"):
            setup = part[6:].strip()
    if not command or command.lower() in ("none", "-"):
        return None
    return {"command": command, "where": where, "setup": setup}


def base_ref(repo: Path, base: str) -> str | None:
    for ref in (f"origin/{base}", base):
        if git(repo, "rev-parse", "--verify", "-q", ref).returncode == 0:
            return ref
    return None


def incoming(repo: Path, branch: str, ref: str) -> list[str]:
    """`<subject> (<short hash>)`, newest first: what the base brings in."""
    head = branch if git(repo, "rev-parse", "--verify", "-q", branch).returncode == 0 else f"origin/{branch}"
    out = git(repo, "log", "--format=%s (%h)", f"{head}..{ref}")
    return [line for line in (out.stdout or "").splitlines() if line.strip()] if out.returncode == 0 else []


def current_branch(repo: Path) -> str:
    out = git(repo, "rev-parse", "--abbrev-ref", "HEAD")
    name = (out.stdout or "").strip()
    return "" if name == "HEAD" else name


def describe(lines: list[str], limit: int = 5) -> str:
    shown = lines[:limit]
    more = len(lines) - len(shown)
    text = "; ".join(shown)
    return text + (f"; and {more} more" if more > 0 else "")


def cmd_plan(args) -> int:
    repo, root = Path(args.code_repo), Path(args.root)
    base = args.base or DEFAULT_BASE
    git(repo, "fetch", "--quiet", "origin")
    ref = base_ref(repo, base)
    if ref is None:
        return emit({"ok": False, "state": "no-base", "line": f"{base} is not in the code repo."})
    came = incoming(repo, args.branch, ref)
    checks = plan_checks(root)
    if not came:
        return emit({"ok": True, "state": "not-behind", "incoming": [], "card": None,
                     "line": f"{args.branch} already has everything on {base}; nothing to merge in."})
    check_text = (f"then runs the plan's checks (`{checks['command']}`" + (f" in {checks['where']}" if checks["where"] else "")
                  + ")" if checks else "then runs no checks, since the plan has no Checks line")
    card = {
        "question": f"Merge {base} into {args.branch}?",
        "options": [
            f"Merge {base} into the branch, check and push (Recommended)",
            "Not now, leave the branch as it is",
        ],
        "result": (f"Makes one merge commit on {args.branch} (never a rebase), {check_text}, "
                   "and pushes only when they pass."),
        "words": ["yes", "stop"],
    }
    return emit({"ok": True, "state": "behind", "base": base, "incoming": came, "checks": checks, "card": card,
                 "line": f"{base} has {len(came)} commit{'s' if len(came) != 1 else ''} the branch lacks: {describe(came)}."})


def run_checks(repo: Path, checks: dict | None) -> dict:
    if not checks:
        return {"ran": False, "passed": True, "line": "Checks: none named in the plan's Checks line."}
    where = repo / checks["where"] if checks.get("where") else repo
    try:
        done = subprocess.run(checks["command"], shell=True, cwd=str(where), capture_output=True, text=True,
                              encoding="utf-8", errors="replace", timeout=3600)
    except (OSError, subprocess.SubprocessError) as exc:
        return {"ran": True, "passed": False, "line": f"Checks could not run: {exc}", "tail": []}
    tail = ((done.stdout or "") + (done.stderr or "")).strip().splitlines()[-15:]
    if done.returncode == 0:
        return {"ran": True, "passed": True, "line": f"Checks passed: `{checks['command']}`."}
    return {"ran": True, "passed": False, "tail": tail, "exit": done.returncode,
            "line": f"Checks failed: `{checks['command']}` exited {done.returncode}."}


def record(root: Path, branch: str, result: str) -> str | None:
    walk = _walk()
    path = walk.progress_path(root, branch)
    if not path.is_file():
        return None
    text = walk.progress_record(path.read_text(encoding="utf-8"), root, "merge-base", result)
    path.write_text(text, encoding="utf-8", newline="\n")
    return str(path)


def cmd_run(args) -> int:
    repo, root = Path(args.code_repo), Path(args.root)
    base = args.base or DEFAULT_BASE
    if not args.yes:
        return emit({"ok": True, "state": "needs-yes", "wrote": False,
                     "line": "Nothing done. Show the plan's card first; run again with --yes after the user's yes."})
    status = git(repo, "status", "--porcelain")
    if (status.stdout or "").strip():
        return emit({"ok": True, "state": "dirty", "stop": True,
                     "line": "The code checkout has uncommitted changes. Commit or put them aside, then merge the base in."})
    started_on = current_branch(repo)
    git(repo, "fetch", "--quiet", "origin")
    ref = base_ref(repo, base)
    if ref is None:
        return emit({"ok": False, "state": "no-base", "line": f"{base} is not in the code repo."})
    if started_on != args.branch:
        switched = git(repo, "checkout", "--quiet", args.branch)
        if switched.returncode != 0:
            return emit({"ok": True, "state": "checkout-failed", "stop": True,
                         "line": f"Could not check out {args.branch}: {(switched.stderr or '').strip()}"})
    came = incoming(repo, args.branch, ref)
    out = {"ok": True, "base": base, "branch": args.branch, "started_on": started_on, "incoming": came}
    if not came:
        out.update(state="not-behind", line=f"{args.branch} already has everything on {base}; nothing merged.")
        return emit(_with_checkout(out, repo))
    merged = git(repo, "merge", "--no-ff", "--no-edit", "-m", f"Merge {base} into {args.branch}", ref)
    if merged.returncode != 0:
        files = [l.strip() for l in (git(repo, "diff", "--name-only", "--diff-filter=U").stdout or "").splitlines() if l.strip()]
        git(repo, "merge", "--abort")
        out.update(state="conflict", stop=True, files=files,
                   line=f"Merging {base} into {args.branch} conflicts in {', '.join(files) or 'some files'}. "
                        "The merge was undone; nothing was pushed.")
        return emit(_with_checkout(out, repo))
    sha = (git(repo, "rev-parse", "--short=7", "HEAD").stdout or "").strip()
    out["merge_commit"] = sha
    said = [f"Merged {base} into the branch ({sha})."]
    checks = None if args.skip_checks else plan_checks(root)
    result = run_checks(repo, checks) if not args.skip_checks else {"ran": False, "passed": True,
                                                                      "line": "Checks skipped (--skip-checks)."}
    out["checks"] = result
    said.append(result["line"])
    if not result["passed"]:
        out.update(state="checks-failed", stop=True, pushed=False)
        said.append(f"Stopped before the push. The merge commit is only local on {args.branch}.")
        out["line"] = " ".join(said)
        return emit(_with_checkout(out, repo))
    pushed = git(repo, "push", "origin", args.branch, timeout=300)
    if pushed.returncode != 0:
        out.update(state="push-failed", stop=True, pushed=False)
        said.append(f"The push failed: {((pushed.stderr or '').strip().splitlines() or ['git push failed'])[-1]}")
        out["line"] = " ".join(said)
        return emit(_with_checkout(out, repo))
    out["pushed"] = True
    said.append(f"Pushed {args.branch}.")
    step_result = f"done, merged {base} into the branch ({sha})"
    if result.get("ran"):
        step_result += ", checks passed"
    out["recorded"] = record(root, args.branch, step_result)
    out["state"] = "merged"
    out["line"] = " ".join(said)
    return emit(_with_checkout(out, repo))


def _with_checkout(out: dict, repo: Path) -> dict:
    """Say which branch the checkout is on, and offer to switch back."""
    now = current_branch(repo)
    out["checkout"] = now
    started = out.get("started_on") or ""
    out["checkout_line"] = f"The checkout is on {now}." if now else "The checkout is on a detached commit."
    if started and now and started != now:
        out["checkout_line"] += f" You started on {started}."
        out["switch_card"] = {
            "question": f"Switch the checkout back to {started}?",
            "options": [f"Switch back to {started} (Recommended)", f"Stay on {now}"],
            "command": f"git checkout {started}",
        }
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = parser.add_subparsers(dest="cmd", required=True)
    for name in ("plan", "run"):
        p = sub.add_parser(name)
        p.add_argument("--root", required=True, help="the spec folder (reads plan.md, writes build-progress)")
        p.add_argument("--branch", required=True, help="the work branch")
        p.add_argument("--code-repo", required=True, help="the code checkout")
        p.add_argument("--base", help=f"the base branch (default {DEFAULT_BASE}, or the Merges into branch)")
        if name == "run":
            p.add_argument("--skip-checks", action="store_true", help="do not run the plan's checks")
            p.add_argument("--yes", action="store_true")
    args = parser.parse_args(argv)
    return cmd_plan(args) if args.cmd == "plan" else cmd_run(args)


if __name__ == "__main__":
    sys.exit(main())
