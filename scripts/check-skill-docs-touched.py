#!/usr/bin/env python3
"""Fail when a pull request changes a skill's SKILL.md without touching docs/ for it.

A skill counts as documented in the pull request when at least one changed file
under docs/, outside docs/reference/, is the skill's walkthrough (its
`walkthrough` in docs/reference/skills.yaml), or has a changed line that names
the skill (for example `crav1-review-pr` or `/crav1-review-pr`), such as a
concept or data layout entry. The reference pages do not count, because they
are generated from skills.yaml.

Opt-out: the `docs-not-needed` label, or a line in the pull request body that
starts with `Docs-not-needed:` followed by the reason.

Skill-files marker (1.227.0): a skill whose SKILL.md carries
`<!-- Skill files: <version> -->` must bump that marker when any file in its own
folder changed between base and head, and the marker must equal
`SKILL_VERSION` in the skill's scripts. The docs opt-out does not cover this.
The source folder is `.cursor/skills/crav1/<skill>/`; `plugins/crav1/skills/<skill>/`
is its mirror, so a change in either counts. `.claude/` and `vendors/` are
generated and are not read. With no base history (a shallow or local run), the
base comparison is skipped with one line; the SKILL_VERSION match still runs.

Usage: check-skill-docs-touched.py <base-ref> [<head-ref>]
Reads the pull request labels and body from $GITHUB_EVENT_PATH when it is set.
"""
import json
import os
import re
import subprocess
import sys

SKILL_PATHS = [
    re.compile(r"^\.cursor/skills/crav1/(?P<name>[^/]+)/SKILL\.md$"),
    re.compile(r"^plugins/crav1/skills/(?P<name>[^/]+)/SKILL\.md$"),
    re.compile(r"^\.claude/skills/(?P<name>[^/]+)/SKILL\.md$"),
]
OPT_OUT_LABEL = "docs-not-needed"
OPT_OUT_LINE = re.compile(r"^\s*Docs-not-needed:\s*\S", re.IGNORECASE | re.MULTILINE)


def opted_out():
    path = os.environ.get("GITHUB_EVENT_PATH")
    if not path or not os.path.exists(path):
        return False
    with open(path, encoding="utf-8") as f:
        pr = json.load(f).get("pull_request") or {}
    labels = {l.get("name") for l in pr.get("labels", [])}
    if OPT_OUT_LABEL in labels:
        print(f"Opt-out: the pull request has the `{OPT_OUT_LABEL}` label.")
        return True
    if OPT_OUT_LINE.search(pr.get("body") or ""):
        print("Opt-out: the pull request body has a `Docs-not-needed:` line.")
        return True
    return False


def load_walkthroughs():
    """Map skill name to walkthrough path from skills.yaml, without PyYAML."""
    out, name = {}, None
    try:
        with open("docs/reference/skills.yaml", encoding="utf-8") as f:
            for line in f:
                m = re.match(r"^- name:\s*(\S+)", line)
                if m:
                    name = m.group(1)
                    continue
                m = re.match(r"^\s+walkthrough:\s*(\S+)", line)
                if m and name and m.group(1) != "null":
                    out[name] = m.group(1)
    except FileNotFoundError:
        pass
    return out


MARKER_SOURCES = (".cursor/skills/crav1/", "plugins/crav1/skills/")
MARKER = re.compile(r"<!--\s*Skill files:\s*([0-9][0-9A-Za-z.\-]*)\s*-->")
SCRIPT_VERSION = re.compile(r'^SKILL_VERSION\s*=\s*["\']([^"\']+)["\']', re.MULTILINE)


def _git(cwd, *args):
    return subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True)


def _show(cwd, ref, path):
    out = _git(cwd, "show", f"{ref}:{path}")
    return out.stdout if out.returncode == 0 else None


def _version_key(text):
    return tuple(int(x) for x in re.findall(r"\d+", text or ""))


def base_available(base, head="HEAD", cwd=None):
    """True when base and head share history, so `base...head` can be read."""
    return _git(cwd, "merge-base", base, head).returncode == 0


def marker_check(base, head="HEAD", cwd=None, have_base=None):
    """Return (problems, lines) for the `Skill files:` markers (1.227.0)."""
    have_base = base_available(base, head, cwd) if have_base is None else have_base
    listed = _git(cwd, "ls-tree", "-r", "--name-only", head)
    files = listed.stdout.split() if listed.returncode == 0 else []
    skill_mds = [p for p in files if p.startswith(MARKER_SOURCES[0]) and p.endswith("/SKILL.md")
                 and p.count("/") == 4]
    changed, base_point = [], None
    if have_base:
        changed = _git(cwd, "diff", "--name-only", f"{base}...{head}").stdout.split()
        base_point = _git(cwd, "merge-base", base, head).stdout.strip()
    problems, lines = [], []
    if not have_base:
        lines.append(f"Skill files marker: no shared history with {base}; the base comparison is skipped.")
    for path in skill_mds:
        found = MARKER.search(_show(cwd, head, path) or "")
        if not found:
            continue
        name = path.split("/")[3]
        marker = found.group(1)
        folders = [f"{root}{name}/" for root in MARKER_SOURCES]
        for script in (p for p in files if p.startswith(folders[0]) and p.endswith(".py")):
            stated = SCRIPT_VERSION.search(_show(cwd, head, script) or "")
            if stated and stated.group(1) != marker:
                problems.append(name)
                lines.append(f"FAIL {name}: Skill files {marker}, but {script} has SKILL_VERSION {stated.group(1)}")
        if not have_base:
            continue
        touched = [p for p in changed if p.startswith(tuple(folders)) and "__pycache__" not in p]
        if not touched:
            continue
        old = MARKER.search(_show(cwd, base_point, path) or "")
        if old and _version_key(marker) <= _version_key(old.group(1)):
            problems.append(name)
            lines.append(f"FAIL {name}: its files changed ({touched[0]}), but Skill files stays {marker};"
                         " bump the marker and SKILL_VERSION to this release")
        else:
            was = f" (was {old.group(1)})" if old else ""
            lines.append(f"ok   {name}: Skill files {marker}{was}")
    return problems, lines


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    base = sys.argv[1]
    head = sys.argv[2] if len(sys.argv) > 2 else "HEAD"
    have_base = base_available(base, head)
    problems, lines = marker_check(base, head, have_base=have_base)
    for line in lines:
        print(line)
    if not have_base:
        print(f"Skill docs: no shared history with {base}; skipped.")
        return 1 if problems else 0
    if problems:
        print("\nA skill with a `Skill files:` marker changed its own files: bump the marker in its"
              " SKILL.md and SKILL_VERSION in its script to the release that ships the change.")
    docs_code = docs_check(base, head)
    return 1 if problems or docs_code else 0


def docs_check(base, head):
    changed = subprocess.run(
        ["git", "diff", "--name-only", f"{base}...{head}"],
        check=True, capture_output=True, text=True,
    ).stdout.split()

    skills = set()
    for p in changed:
        for rx in SKILL_PATHS:
            m = rx.match(p)
            if m:
                skills.add(m.group("name"))
    if not skills:
        print("No SKILL.md changed.")
        return 0
    if opted_out():
        return 0

    docs = [p for p in changed if p.startswith("docs/") and not p.startswith("docs/reference/")]
    walkthroughs = load_walkthroughs()
    missing = []
    for name in sorted(skills):
        hits = []
        for p in docs:
            if walkthroughs.get(name) == p:
                hits.append(p)
                continue
            diff = subprocess.run(
                ["git", "diff", "-U0", f"{base}...{head}", "--", p],
                check=True, capture_output=True, text=True,
            ).stdout
            lines = [l for l in diff.splitlines()
                     if l[:1] in "+-" and not l.startswith(("+++", "---"))]
            if any(name in l for l in lines):
                hits.append(p)
        if hits:
            print(f"ok   {name}: docs touched ({', '.join(hits)})")
        else:
            missing.append(name)
            print(f"FAIL {name}: SKILL.md changed, but no docs change outside docs/reference/ covers it")
    if missing:
        print(
            "\nUpdate the skill's walkthrough (docs/from-*.md) and its concept or data layout"
            " entries in docs/concepts/, as CONTRIBUTING.md says. If the change really needs no"
            f" docs, add the `{OPT_OUT_LABEL}` label or a `Docs-not-needed: <reason>` line to the"
            " pull request body."
        )
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
